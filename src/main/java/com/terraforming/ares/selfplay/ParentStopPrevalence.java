package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.StandardActionDecisions;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Round 22: read-only parent-STOP prevalence measurement on real zero_world self-play decisions.
 * <p>
 * Counts, for the five stop-bearing decision types, how often the parent deterministic policy argmax is the type's
 * STOP id (0 for STANDARD_ACTION, 65535 for the others) and what the deployed player actually chose, with separate
 * per-type counters. It plays no playouts, records no DecisionLogs, and never forces a choice.
 */
@Component
@RequiredArgsConstructor
public class ParentStopPrevalence {

    static final DecisionType[] STOP_TYPES = {
            DecisionType.STANDARD_ACTION, DecisionType.BUILD_CARD, DecisionType.PERFORM_BLUE_ACTION,
            DecisionType.SELL_CARDS_LAST_ROUND, DecisionType.MULLIGAN
    };
    static final Set<DecisionType> STOP_TYPE_SET = EnumSet.copyOf(List.of(STOP_TYPES));

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    static int stopId(DecisionType type) {
        return type == DecisionType.STANDARD_ACTION ? StandardActionDecisions.STOP : BuildCardDecisions.STOP;
    }

    static final class TypeStats {
        int menus;
        int count1Menus;
        int countGe2Menus;
        int parentStopArgmaxMenus;
        int deployedStopChosenMenus;

        void add(TypeStats other) {
            menus += other.menus;
            count1Menus += other.count1Menus;
            countGe2Menus += other.countGe2Menus;
            parentStopArgmaxMenus += other.parentStopArgmaxMenus;
            deployedStopChosenMenus += other.deployedStopChosenMenus;
        }

        Map<String, Object> toMap() {
            Map<String, Object> map = new LinkedHashMap<>();
            map.put("menus", menus);
            map.put("count1Menus", count1Menus);
            map.put("countGe2Menus", countGe2Menus);
            map.put("parentStopArgmaxMenus", parentStopArgmaxMenus);
            map.put("deployedStopChosenMenus", deployedStopChosenMenus);
            return map;
        }
    }

    static final class GameStats {
        final Map<DecisionType, TypeStats> byType = new EnumMap<>(DecisionType.class);
        int eligibleMenus;
        int count1StopOnlyMenus;
        int parentStop0Menus;
        int deployedStop0Menus;
        final Map<Integer, Integer> parentArgmaxKindHistogram = new TreeMap<>();
        final Map<Integer, Integer> deployedChosenKindHistogram = new TreeMap<>();
        final Map<String, Integer> turnBands = new TreeMap<>();
        final Map<String, Integer> seats = new TreeMap<>();

        GameStats() {
            for (DecisionType type : STOP_TYPES) {
                byType.put(type, new TypeStats());
            }
        }

        void merge(GameStats other) {
            for (DecisionType type : STOP_TYPES) {
                byType.get(type).add(other.byType.get(type));
            }
            eligibleMenus += other.eligibleMenus;
            count1StopOnlyMenus += other.count1StopOnlyMenus;
            parentStop0Menus += other.parentStop0Menus;
            deployedStop0Menus += other.deployedStop0Menus;
            other.parentArgmaxKindHistogram.forEach((k, v) -> parentArgmaxKindHistogram.merge(k, v, Integer::sum));
            other.deployedChosenKindHistogram.forEach((k, v) -> deployedChosenKindHistogram.merge(k, v, Integer::sum));
            other.turnBands.forEach((k, v) -> turnBands.merge(k, v, Integer::sum));
            other.seats.forEach((k, v) -> seats.merge(k, v, Integer::sum));
        }
    }

    /** Per-game hook: counts parent argmax and deployed choice for the five stop-bearing types. */
    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final java.util.function.BooleanSupplier inSearch;
        final GameStats stats = new GameStats();
        Decision pending;
        String pendingUuid;
        Decision lastCompleted;
        int missingAfterChoice;
        int invalidChoice;

        Hook(NeuralPolicy policy, java.util.function.BooleanSupplier inSearch) {
            this.policy = policy;
            this.inSearch = inSearch;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            DecisionType type = decision.type();
            if (!STOP_TYPE_SET.contains(type)) {
                return -1;
            }
            if (pending != null) {
                missingAfterChoice++;
                throw new IllegalStateException("parentstop: missing afterChoice before next decision");
            }
            boolean strong = player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent();
            int idx = policy.choose(decision, strong);
            if (idx < 0 || idx >= decision.candidates().size()) {
                invalidChoice++;
                throw new IllegalStateException("parentstop: policy index " + idx + " out of range for " + type);
            }
            int argId = decision.candidates().get(idx).id();
            int stop = stopId(type);
            TypeStats ts = stats.byType.get(type);
            int count = decision.candidates().size();
            ts.menus++;
            if (count == 1) {
                ts.count1Menus++;
            }
            if (count >= 2) {
                ts.countGe2Menus++;
            }
            if (argId == stop) {
                ts.parentStopArgmaxMenus++;
            }
            if (type == DecisionType.STANDARD_ACTION && count >= 2) {
                stats.eligibleMenus++;
                if (argId == stop) {
                    stats.parentStop0Menus++;
                }
                stats.parentArgmaxKindHistogram.merge(argId, 1, Integer::sum);
                int turn = game.getTurns();
                String band = turn <= 8 ? "turn_le_8" : (turn <= 14 ? "turn_9_14" : "turn_ge_15");
                stats.turnBands.merge(band, 1, Integer::sum);
                stats.seats.merge(String.valueOf(RelabelGreedy.seatOf(player)), 1, Integer::sum);
            } else if (type == DecisionType.STANDARD_ACTION && count == 1
                    && decision.candidates().get(0).id() == stop) {
                stats.count1StopOnlyMenus++;
            }
            pending = decision;
            pendingUuid = player.getUuid();
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean()) {
                return;
            }
            if (pending == null) {
                if (decision == lastCompleted) {
                    throw new IllegalStateException("parentstop: duplicate afterChoice for a completed decision");
                }
                return;
            }
            if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                missingAfterChoice++;
                pending = null;
                throw new IllegalStateException("parentstop: afterChoice for a different decision while one is pending");
            }
            if (index < 0 || index >= decision.candidates().size()) {
                invalidChoice++;
                pending = null;
                throw new IllegalStateException("parentstop: deployed index " + index + " out of range");
            }
            int chosenId = decision.candidates().get(index).id();
            DecisionType type = decision.type();
            int stop = stopId(type);
            TypeStats ts = stats.byType.get(type);
            if (chosenId == stop) {
                ts.deployedStopChosenMenus++;
            }
            if (type == DecisionType.STANDARD_ACTION && decision.candidates().size() >= 2) {
                if (chosenId == stop) {
                    stats.deployedStop0Menus++;
                }
                stats.deployedChosenKindHistogram.merge(chosenId, 1, Integer::sum);
            }
            lastCompleted = pending;
            pending = null;
        }

        void finish() {
            if (pending != null) {
                missingAfterChoice++;
                throw new IllegalStateException("parentstop: counted decision never reached afterChoice");
            }
        }
    }

    public Map<String, Object> run(Path out, int games, int threads, long seed) throws Exception {
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("parentstop games/threads must be positive, got " + games + "/" + threads);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("parentstop requires a non-empty --out file path");
        }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<GameStats>> futures = new ArrayList<>();
        try {
            for (int g = 0; g < games; g++) {
                final int gameIndex = g;
                futures.add(pool.submit(() -> playGame(seed, gameIndex)));
            }
            GameStats total = new GameStats();
            for (Future<GameStats> future : futures) {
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
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            Map<String, Object> result = summarize(total, games, seed, threads);
            new ObjectMapper().writeValue(out.toFile(), result);
            System.out.println(parentStopLine(games, seed, total, byTypeLine(total)));
            return result;
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Object> summarize(GameStats total, int games, long seed, int threads) {
            double pHat = total.eligibleMenus > 0 ? total.parentStop0Menus / (double) total.eligibleMenus : 0.0;
            double upper95 = total.eligibleMenus > 0
                    ? clopperPearsonUpper95(total.parentStop0Menus, total.eligibleMenus) : 1.0;
            String baselineMode = total.parentStop0Menus == 0
                    ? "preflight_zero_consistency" : "shared_parity_baseline_change";
            Map<String, Object> byType = new LinkedHashMap<>();
            for (DecisionType type : STOP_TYPES) {
                byType.put(type.name(), total.byType.get(type).toMap());
            }
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("type", "parentstop");
            result.put("games", games);
            result.put("seed", seed);
            result.put("threads", threads);
            result.put("eligibleMenus", total.eligibleMenus);
            result.put("count1StopOnlyMenus", total.count1StopOnlyMenus);
            result.put("parentStop0Menus", total.parentStop0Menus);
            result.put("deployedStop0Menus", total.deployedStop0Menus);
            result.put("parentStopRate", pHat);
            result.put("parentStop0Upper95", upper95);
            result.put("baseline_mode", baselineMode);
            result.put("byType", byType);
            result.put("parentArgmaxKindHistogram", total.parentArgmaxKindHistogram);
            result.put("deployedChosenKindHistogram", total.deployedChosenKindHistogram);
            result.put("turnBands", total.turnBands);
            result.put("seats", total.seats);
            result.put("missingAfterChoiceErrors", 0);
            result.put("invalidChoiceErrors", 0);
            return result;
    }

    static String byTypeLine(GameStats total) {
        StringBuilder compact = new StringBuilder();
        for (DecisionType type : STOP_TYPES) {
            TypeStats ts = total.byType.get(type);
            if (compact.length() > 0) {
                compact.append(",");
            }
            compact.append(type.name()).append("{menus=").append(ts.menus)
                    .append(",countGe2=").append(ts.countGe2Menus)
                    .append(",parentStop=").append(ts.parentStopArgmaxMenus)
                    .append(",deployedStop=").append(ts.deployedStopChosenMenus).append("}");
        }
        return compact.toString();
    }

    static String parentStopLine(int games, long seed, GameStats total, String byTypeCompact) {
        return "[PARENT-STOP] games=" + games + " seed=" + seed
                + " eligibleMenus=" + total.eligibleMenus
                + " parentStop0Menus=" + total.parentStop0Menus
                + " deployedStop0Menus=" + total.deployedStop0Menus
                + " byType=" + byTypeCompact;
    }

    private GameStats playGame(long seed, int gameIndex) throws Exception {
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

    /** One-sided 95% Clopper-Pearson upper bound for k successes out of n trials. */
    static double clopperPearsonUpper95(int k, int n) {
        if (n <= 0) {
            return 1.0;
        }
        if (k >= n) {
            return 1.0;
        }
        if (k == 0) {
            return 1.0 - Math.pow(0.05, 1.0 / n);
        }
        double low = k / (double) n;
        double high = 1.0;
        for (int iter = 0; iter < 100; iter++) {
            double mid = 0.5 * (low + high);
            double cdf = binomialCdf(k, n, mid);
            if (cdf > 0.05) {
                low = mid;
            } else {
                high = mid;
            }
        }
        return high;
    }

    private static double binomialCdf(int k, int n, double p) {
        if (p <= 0.0) {
            return 1.0;
        }
        if (p >= 1.0) {
            return 0.0;
        }
        double logP = Math.log(p);
        double logQ = Math.log1p(-p);
        double logC = 0.0;
        double sum = 0.0;
        for (int i = 0; i <= k; i++) {
            if (i > 0) {
                logC += Math.log(n - i + 1.0) - Math.log(i);
            }
            sum += Math.exp(logC + i * logP + (n - i) * logQ);
        }
        return Math.min(1.0, sum);
    }
}
