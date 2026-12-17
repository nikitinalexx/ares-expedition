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
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.SearchScores;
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
 * Round 29 C.2/C.5 read-only corrected matched-milli STOP labels for live non-search PERFORM_BLUE_ACTION count&gt;=2
 * menus. Free-blue menus never reach choose/the probe hook (vacuous freeBlueActionRows invariant). The score contract
 * pins rawStopScore == matchedStopScore == SearchScores[stopIndex], and gapRaw == gap.
 */
@Component
@RequiredArgsConstructor
public class BlueStopLabelCollector {

    static final int STOP_ID = BlueActionDecisions.STOP;
    static final int OBS_SIZE = ObservationBuilder.size();
    static final int CAND_WIDTH = BlueActionDecisions.CANDIDATE_FEATURES;

    public record Row(long positionKey, long gameKey, String type, int turn, int seat, int count,
                      int[] menuIds, float[][] menuFeatures, float[] observation,
                      int stopIndex, double rawStopScore, double matchedStopScore,
                      int bestActIndex, int bestActId, double bestActScore,
                      double gapRaw, double gap, boolean labelStop,
                      int policyIndex, int policyId, int deployedIndex, int deployedId,
                      boolean deployedIsStop, boolean freeBlueActionEmpty) {
    }

    static final class Stats {
        int count1StopOnlyMenus;
        int countGe2Menus;
        int eligibleMenus;
        int rowsWritten;
        int unscoredActMenus;
        int malformedStopMenus;
        int policyStopMenus;
        int deployedStopMenus;
        int freeBlueActionRows;
        int stopLabels;
        int actLabels;
        int missingScores;
        int invalidRows;
        int policyArgmaxMismatch;
        int deployedLabelMismatch;
        final List<Row> rows = new ArrayList<>();

        void merge(Stats o) {
            count1StopOnlyMenus += o.count1StopOnlyMenus;
            countGe2Menus += o.countGe2Menus;
            eligibleMenus += o.eligibleMenus;
            rowsWritten += o.rowsWritten;
            unscoredActMenus += o.unscoredActMenus;
            malformedStopMenus += o.malformedStopMenus;
            policyStopMenus += o.policyStopMenus;
            deployedStopMenus += o.deployedStopMenus;
            freeBlueActionRows += o.freeBlueActionRows;
            stopLabels += o.stopLabels;
            actLabels += o.actLabels;
            missingScores += o.missingScores;
            invalidRows += o.invalidRows;
            policyArgmaxMismatch += o.policyArgmaxMismatch;
            deployedLabelMismatch += o.deployedLabelMismatch;
            rows.addAll(o.rows);
        }
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final OnePlySearch search;
        final java.util.function.BooleanSupplier inSearch;
        final long seed;
        final int gameIndex;
        final Stats stats = new Stats();
        int rowOrdinal;
        Decision pending;
        String pendingUuid;
        int pendingTurn;
        int pendingSeat;
        int pendingCount;
        int[] pendingIds;
        float[][] pendingFeatures;
        float[] pendingObs;
        int pendingStopIndex;
        int pendingPolicyIndex;
        int pendingPolicyId;
        long pendingTurnSeed;

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch,
             long seed, int gameIndex) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.seed = seed;
            this.gameIndex = gameIndex;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                return -1;
            }
            if (pending != null) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: missing afterChoice before next decision");
            }
            int count = decision.candidates().size();
            if (count == 1) {
                if (decision.candidates().get(0).id() != STOP_ID) {
                    stats.malformedStopMenus++;
                    throw new IllegalStateException("bluestop: count==1 blue menu is not STOP-only");
                }
                stats.count1StopOnlyMenus++;
                return -1;
            }
            if (count < 1) {
                stats.malformedStopMenus++;
                throw new IllegalStateException("bluestop: empty blue menu");
            }
            stats.countGe2Menus++;
            int stopIndex = -1;
            int stopCount = 0;
            int[] ids = new int[count];
            float[][] feats = new float[count][];
            for (int i = 0; i < count; i++) {
                Candidate c = decision.candidates().get(i);
                ids[i] = c.id();
                if (ids[i] == STOP_ID) {
                    stopCount++;
                    stopIndex = i;
                }
                float[] f = c.features();
                if (f == null || f.length != CAND_WIDTH) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: candidate feature width invalid for blue menu");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestop: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
            }
            if (stopCount != 1) {
                stats.malformedStopMenus++;
                throw new IllegalStateException("bluestop: PERFORM_BLUE_ACTION count>=2 menu has " + stopCount
                        + " STOP candidates");
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != OBS_SIZE) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: non-finite observation");
                }
            }
            int seat = RelabelGreedy.seatOf(player);
            if (seat < 0 || seat > 1 || game.getTurns() < 0) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: invalid turn/seat " + game.getTurns() + "/" + seat);
            }
            if (rowOrdinal < 0 || rowOrdinal >= 100000) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: rowOrdinal out of range: " + rowOrdinal);
            }
            long gameKey = seed * 1_000_003L + gameIndex;
            if (gameKey <= 0) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: non-positive gameKey");
            }
            long positionKey;
            try {
                positionKey = Math.addExact(Math.multiplyExact(gameKey, 100000L), (long) rowOrdinal);
            } catch (ArithmeticException error) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: positionKey overflow", error);
            }
            if (positionKey <= 0) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: non-positive positionKey");
            }
            boolean strong = player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent();
            int pidx = policy.choose(decision, strong);
            if (pidx < 0 || pidx >= count) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestop: policy index " + pidx + " out of range");
            }
            int policyId = ids[pidx];
            if (policyId == STOP_ID) {
                stats.policyStopMenus++;
            }
            pending = decision;
            pendingUuid = player.getUuid();
            pendingTurn = game.getTurns();
            pendingSeat = seat;
            pendingCount = count;
            pendingIds = ids;
            pendingFeatures = feats;
            pendingObs = obs.clone();
            pendingStopIndex = stopIndex;
            pendingPolicyIndex = pidx;
            pendingPolicyId = policyId;
            pendingTurnSeed = positionKey;
            rowOrdinal++;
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
                clearPending();
                throw new IllegalStateException("bluestop: afterChoice for a different decision while one is pending");
            }
            try {
                int count = pendingCount;
                if (index < 0 || index >= count) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: deployed index " + index + " out of range");
                }
                float[] scores = SearchScores.peek(decision);
                if (scores == null || scores.length != count) {
                    stats.missingScores++;
                    throw new IllegalStateException("bluestop: SearchScores.peek missing/length mismatch");
                }
                for (float s : scores) {
                    if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                        stats.missingScores++;
                        throw new IllegalStateException("bluestop: invalid candidate score " + s);
                    }
                }
                int stopIndex = pendingStopIndex;
                float rawStopFloat = scores[stopIndex];
                if (!Float.isFinite(rawStopFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: non-finite STOP score " + rawStopFloat);
                }
                float matchedStopFloat = search.diagnosticMatchedStopScore(game, player, pendingObs);
                if (!Float.isFinite(matchedStopFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: non-finite matched STOP score");
                }
                if (rawStopFloat != matchedStopFloat) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestop: rawStopScore != matchedStopScore (C.2 contract): "
                            + rawStopFloat + " vs " + matchedStopFloat);
                }
                int bestActIndex = -1;
                float bestActScore = Float.NEGATIVE_INFINITY;
                for (int i = 0; i < count; i++) {
                    if (pendingIds[i] != STOP_ID && scores[i] > bestActScore) {
                        bestActScore = scores[i];
                        bestActIndex = i;
                    }
                }
                int deployedId = decision.candidates().get(index).id();
                boolean deployedIsStop = deployedId == STOP_ID;
                stats.eligibleMenus++;
                if (bestActIndex < 0 || !Float.isFinite(bestActScore)) {
                    // No finite non-STOP candidate score: skip/count, no row (C.5 permitted, not silent).
                    stats.unscoredActMenus++;
                    return;
                }
                double rawStop = (double) rawStopFloat;
                double matchedStop = (double) matchedStopFloat;
                double actScore = (double) bestActScore;
                double gapRaw = actScore - rawStop;
                double gap = actScore - matchedStop;
                boolean labelStop = gap < 0.0;
                int expectedIndex;
                if (pendingPolicyId == STOP_ID) {
                    expectedIndex = pendingPolicyIndex;
                } else if (labelStop) {
                    expectedIndex = stopIndex;
                } else {
                    expectedIndex = bestActIndex;
                }
                if (index != expectedIndex) {
                    stats.policyArgmaxMismatch++;
                    throw new IllegalStateException("bluestop: deployed index " + index + " != expected "
                            + expectedIndex + " (policyId=" + pendingPolicyId + ", labelStop=" + labelStop + ")");
                }
                if (stats.policyStopMenus == 0 && deployedIsStop != labelStop) {
                    stats.deployedLabelMismatch++;
                }
                Row row = new Row(pendingTurnSeed, seed * 1_000_003L + gameIndex, "PERFORM_BLUE_ACTION",
                        pendingTurn, pendingSeat, pendingCount, pendingIds.clone(), pendingFeatures, pendingObs,
                        stopIndex, rawStop, matchedStop, bestActIndex, pendingIds[bestActIndex], actScore,
                        gapRaw, gap, labelStop, pendingPolicyIndex, pendingPolicyId, index, deployedId,
                        deployedIsStop, true);
                stats.rows.add(row);
                stats.rowsWritten++;
                if (labelStop) {
                    stats.stopLabels++;
                } else {
                    stats.actLabels++;
                }
                if (deployedIsStop) {
                    stats.deployedStopMenus++;
                }
            } finally {
                clearPending();
            }
        }

        private void clearPending() {
            pending = null;
            pendingUuid = null;
            pendingIds = null;
            pendingFeatures = null;
            pendingObs = null;
        }

        void finish() {
            if (pending != null) {
                stats.invalidRows++;
                clearPending();
                throw new IllegalStateException("bluestop: counted decision never reached afterChoice");
            }
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    public Map<String, Object> run(Path out, int games, int threads, long seed) throws Exception {
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestop games/threads must be positive, got " + games + "/" + threads);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("bluestop requires a non-empty --out file path");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestop refuses existing output: " + out);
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
            if (total.malformedStopMenus > 0 || total.missingScores > 0 || total.invalidRows > 0
                    || total.policyArgmaxMismatch > 0) {
                throw new IllegalStateException("bluestop: instrument integrity failure: "
                        + countersMap(total));
            }
            if (total.deployedLabelMismatch > 0 && total.policyStopMenus == 0) {
                throw new IllegalStateException("bluestop: deployedLabelMismatch=" + total.deployedLabelMismatch
                        + " with policyStopMenus=0 -> premise/instrument bug");
            }
            if (total.eligibleMenus != total.rowsWritten + total.unscoredActMenus) {
                throw new IllegalStateException("bluestop: eligibleMenus != rowsWritten + unscoredActMenus");
            }
            if (total.rowsWritten != total.stopLabels + total.actLabels) {
                throw new IllegalStateException("bluestop: rowsWritten != stopLabels + actLabels");
            }
            if (total.policyStopMenus == 0 && total.stopLabels != total.deployedStopMenus) {
                throw new IllegalStateException("bluestop: stopLabels != deployedStopMenus");
            }
            if (total.freeBlueActionRows != 0) {
                throw new IllegalStateException("bluestop: freeBlueActionRows != 0");
            }
            Map<String, Object> counters = countersMap(total);
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "bluestop");
            doc.put("schema", "bluestop_v1");
            doc.put("games", games);
            doc.put("seed", seed);
            doc.put("threads", threads);
            doc.put("counters", counters);
            doc.put("rows", total.rows);
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            new ObjectMapper().writeValue(out.toFile(), doc);
            System.out.println("[BLUESTOP-LABEL] mode=bluestop games=" + games + " seed=" + seed
                    + " count1StopOnlyMenus=" + total.count1StopOnlyMenus
                    + " countGe2Menus=" + total.countGe2Menus
                    + " eligibleMenus=" + total.eligibleMenus
                    + " rowsWritten=" + total.rowsWritten
                    + " unscoredActMenus=" + total.unscoredActMenus
                    + " malformedStopMenus=" + total.malformedStopMenus
                    + " policyStopMenus=" + total.policyStopMenus
                    + " deployedStopMenus=" + total.deployedStopMenus
                    + " freeBlueActionRows=" + total.freeBlueActionRows
                    + " stopLabels=" + total.stopLabels
                    + " actLabels=" + total.actLabels
                    + " missingScores=" + total.missingScores
                    + " invalidRows=" + total.invalidRows
                    + " policyArgmaxMismatch=" + total.policyArgmaxMismatch
                    + " deployedLabelMismatch=" + total.deployedLabelMismatch);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Object> countersMap(Stats total) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("count1StopOnlyMenus", total.count1StopOnlyMenus);
        m.put("countGe2Menus", total.countGe2Menus);
        m.put("eligibleMenus", total.eligibleMenus);
        m.put("rowsWritten", total.rowsWritten);
        m.put("unscoredActMenus", total.unscoredActMenus);
        m.put("malformedStopMenus", total.malformedStopMenus);
        m.put("policyStopMenus", total.policyStopMenus);
        m.put("deployedStopMenus", total.deployedStopMenus);
        m.put("freeBlueActionRows", total.freeBlueActionRows);
        m.put("stopLabels", total.stopLabels);
        m.put("actLabels", total.actLabels);
        m.put("missingScores", total.missingScores);
        m.put("invalidRows", total.invalidRows);
        m.put("policyArgmaxMismatch", total.policyArgmaxMismatch);
        m.put("deployedLabelMismatch", total.deployedLabelMismatch);
        return m;
    }

    private Stats playGame(long seed, int gameIndex) throws Exception {
        long gameSeed = seed * 1_000_003L + gameIndex;
        java.util.Random rng = ScopedRandom.push(new java.util.Random(gameSeed));
        Hook hook = new Hook(neuralPolicy, search, search::isBusy, seed, gameIndex);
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
