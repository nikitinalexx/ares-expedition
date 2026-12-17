package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.OnePlySearch;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Round 29 C.1 read-only count&gt;=2-scoped PERFORM_BLUE_ACTION STOP prevalence instrument.
 * <p>
 * Count==1 STOP-only blue menus are counted separately and never enter the count&gt;=2 policy/deployed STOP counters.
 * No playouts, no DecisionLogs, no forcing, no RNG change.
 */
@Component
@RequiredArgsConstructor
public class BlueStopPrevalence {

    static final int STOP_ID = BlueActionDecisions.STOP;

    static final class Stats {
        int menus;
        int count1Menus;
        int countGe2Menus;
        int countGe2StopPresentMenus;
        int malformedStopMenus;
        int policyStopGe2Menus;
        int deployedStopGe2Menus;
        int policyArgmaxMismatch;
        int invalidChoiceErrors;
        int missingAfterChoiceErrors;

        void merge(Stats o) {
            menus += o.menus;
            count1Menus += o.count1Menus;
            countGe2Menus += o.countGe2Menus;
            countGe2StopPresentMenus += o.countGe2StopPresentMenus;
            malformedStopMenus += o.malformedStopMenus;
            policyStopGe2Menus += o.policyStopGe2Menus;
            deployedStopGe2Menus += o.deployedStopGe2Menus;
            policyArgmaxMismatch += o.policyArgmaxMismatch;
            invalidChoiceErrors += o.invalidChoiceErrors;
            missingAfterChoiceErrors += o.missingAfterChoiceErrors;
        }

        Map<String, Object> toMap() {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("menus", menus);
            m.put("count1Menus", count1Menus);
            m.put("countGe2Menus", countGe2Menus);
            m.put("countGe2StopPresentMenus", countGe2StopPresentMenus);
            m.put("malformedStopMenus", malformedStopMenus);
            m.put("policyStopGe2Menus", policyStopGe2Menus);
            // C.1 explicit alias: the scoped parent-STOP counter the preflight/trainer name.
            m.put("parentStopArgmaxGe2Menus", policyStopGe2Menus);
            m.put("deployedStopGe2Menus", deployedStopGe2Menus);
            m.put("policyArgmaxMismatch", policyArgmaxMismatch);
            m.put("invalidChoiceErrors", invalidChoiceErrors);
            m.put("missingAfterChoiceErrors", missingAfterChoiceErrors);
            return m;
        }
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final java.util.function.BooleanSupplier inSearch;
        final Stats stats = new Stats();
        Decision pending;
        String pendingUuid;
        boolean pendingGe2;
        boolean pendingPolicyStop;

        Hook(NeuralPolicy policy, java.util.function.BooleanSupplier inSearch) {
            this.policy = policy;
            this.inSearch = inSearch;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                return -1;
            }
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                throw new IllegalStateException("bluestopprevalence: missing afterChoice before next decision");
            }
            int count = decision.candidates().size();
            stats.menus++;
            if (count == 1) {
                stats.count1Menus++;
                // Count==1 STOP-only menus are counted here only; they never enter any Ge2 STOP counter (C.1).
                return -1;
            }
            if (count < 2) {
                return -1;
            }
            stats.countGe2Menus++;
            int stopCount = 0;
            for (Candidate c : decision.candidates()) {
                if (c.id() == STOP_ID) {
                    stopCount++;
                }
            }
            if (stopCount != 1) {
                stats.malformedStopMenus++;
                throw new IllegalStateException("bluestopprevalence: PERFORM_BLUE_ACTION count>=2 menu has "
                        + stopCount + " STOP candidates");
            }
            stats.countGe2StopPresentMenus++;
            boolean strong = player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent();
            int idx = policy.choose(decision, strong);
            if (idx < 0 || idx >= count) {
                stats.invalidChoiceErrors++;
                throw new IllegalStateException("bluestopprevalence: policy index " + idx
                        + " out of range for PERFORM_BLUE_ACTION");
            }
            int argId = decision.candidates().get(idx).id();
            boolean policyStop = argId == STOP_ID;
            if (policyStop) {
                stats.policyStopGe2Menus++;
            }
            pending = decision;
            pendingUuid = player.getUuid();
            pendingGe2 = true;
            pendingPolicyStop = policyStop;
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                return;
            }
            if (pending == null) {
                return;
            }
            if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                stats.policyArgmaxMismatch++;
                pending = null;
                pendingGe2 = false;
                throw new IllegalStateException("bluestopprevalence: afterChoice for a different decision while one is pending");
            }
            if (index < 0 || index >= decision.candidates().size()) {
                stats.invalidChoiceErrors++;
                pending = null;
                pendingGe2 = false;
                throw new IllegalStateException("bluestopprevalence: deployed index " + index + " out of range");
            }
            boolean chosenStop = decision.candidates().get(index).id() == STOP_ID;
            if (chosenStop) {
                stats.deployedStopGe2Menus++;
            }
            boolean hadPending = pendingGe2;
            pending = null;
            pendingUuid = null;
            pendingGe2 = false;
            pendingPolicyStop = false;
            if (!hadPending) {
                stats.missingAfterChoiceErrors++;
            }
        }

        void finish() {
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                pending = null;
                throw new IllegalStateException("bluestopprevalence: counted decision never reached afterChoice");
            }
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    public Map<String, Object> run(Path out, int games, int threads, long seed) throws Exception {
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopprevalence games/threads must be positive, got "
                    + games + "/" + threads);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("bluestopprevalence requires a non-empty --out file path");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestopprevalence refuses existing output: " + out);
        }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<Stats>> futures = new ArrayList<>();
        try {
            for (int g = 0; g < games; g++) {
                final int gameIndex = g;
                futures.add(pool.submit(() -> playGame(seed, gameIndex)));
            }
            Stats total = new Stats();
            for (Future<Stats> future : futures) {
                try {
                    total.merge(future.get());
                } catch (ExecutionException error) {
                    Throwable cause = error.getCause();
                    if (cause instanceof Exception) {
                        throw (Exception) cause;
                    }
                    throw new IllegalStateException(cause);
                }
            }
            if (total.menus != total.count1Menus + total.countGe2Menus) {
                throw new IllegalStateException("bluestopprevalence: menus != count1Menus + countGe2Menus");
            }
            if (total.countGe2StopPresentMenus + total.malformedStopMenus != total.countGe2Menus) {
                throw new IllegalStateException("bluestopprevalence: countGe2StopPresent + malformed != countGe2Menus");
            }
            if (total.policyStopGe2Menus + total.policyArgmaxMismatch > total.countGe2Menus) {
                throw new IllegalStateException("bluestopprevalence: policy stop counter exceeds countGe2Menus");
            }
            Map<String, Object> counters = total.toMap();
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "bluestopprevalence");
            doc.put("schema", "bluestopprevalence_v1");
            doc.put("games", games);
            doc.put("seed", seed);
            doc.put("threads", threads);
            doc.put("counters", counters);
            Map<String, Object> byType = new LinkedHashMap<>();
            byType.put("PERFORM_BLUE_ACTION", counters);
            doc.put("byType", byType);
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            new ObjectMapper().writeValue(out.toFile(), doc);
            System.out.println("[BLUE-STOP-PREVALENCE] mode=bluestopprevalence games=" + games + " seed=" + seed
                    + " menus=" + total.menus + " count1Menus=" + total.count1Menus
                    + " countGe2Menus=" + total.countGe2Menus
                    + " countGe2StopPresentMenus=" + total.countGe2StopPresentMenus
                    + " malformedStopMenus=" + total.malformedStopMenus
                    + " policyStopGe2Menus=" + total.policyStopGe2Menus
                    + " parentStopArgmaxGe2Menus=" + total.policyStopGe2Menus
                    + " deployedStopGe2Menus=" + total.deployedStopGe2Menus
                    + " policyArgmaxMismatch=" + total.policyArgmaxMismatch
                    + " invalidChoiceErrors=" + total.invalidChoiceErrors
                    + " missingAfterChoiceErrors=" + total.missingAfterChoiceErrors);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    private Stats playGame(long seed, int gameIndex) throws Exception {
        long gameSeed = seed * 1_000_003L + gameIndex;
        java.util.Random rng = ScopedRandom.push(new java.util.Random(gameSeed));
        Hook hook = new Hook(neuralPolicy, search::isBusy);
        DecisionProbe.Hook previous = DecisionProbe.set(hook);
        try {
            MarsGame game = newGame();
            simulation.processSimulation(game);
            hook.finish();
            return hook.stats;
        } finally {
            DecisionProbe.set(previous);
            ScopedRandom.pop(rng);
        }
    }

    private MarsGame newGame() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(com.terraforming.ares.model.Expansion.BASE)
                .expansion(com.terraforming.ares.model.Expansion.DISCOVERY)
                .expansion(com.terraforming.ares.model.Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }
}
