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
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.SearchScores;
import com.terraforming.ares.services.agent.StandardActionDecisions;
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
 * Round 23 read-only V-STOP diagnostic: plays zero_world self-play games, reads the search scores already published by
 * OnePlySearch (SearchScores.peek), computes the matched symmetric STOP score through the diagnostic accessor, and emits
 * dense STOP-vs-best-ACT labels for live STANDARD_ACTION count>=2 menus. Never forces, never logs decisions, no flag.
 */
@Component
@RequiredArgsConstructor
public class VStopLabelCollector {

    private static final int STOP_ID = StandardActionDecisions.STOP;
    private static final int BLUE_STOP_ID = BlueActionDecisions.STOP;
    private static final int BUILD_CARD_STOP_ID = 65535;

    public record Row(long positionKey, long gameKey, String type, int turn, int seat, int count,
                      int[] menuIds, float[][] menuFeatures, float[] observation,
                      int stopIndex, int bestActIndex, int bestActId,
                      double rawStopScore, double matchedStopScore, double bestActScore,
                      double gapRaw, double gap, boolean labelStop,
                      int policyIndex, int policyId, int deployedIndex, int deployedId) {
    }

    static final class Stats {
        int count1StopOnlyMenus;
        int eligibleMenus;
        int rowsWritten;
        int unscoredActMenus;
        int deployedStop0Menus;
        int excludedDeployedStop0Menus;
        int stopLabels;
        int actLabels;
        int missingScores;
        int invalidRows;
        int policyArgmaxMismatch;
        int blueMenus;
        int blueRankedMenus;
        int blueStopGapMenus;
        int blueScoresMissing;
        int blueRawStopGapMenus;
        double blueRawSum;
        double blueRawMin = Double.POSITIVE_INFINITY;
        double blueRawMax = Double.NEGATIVE_INFINITY;
        double blueMatchedSum;
        double blueMatchedMin = Double.POSITIVE_INFINITY;
        double blueMatchedMax = Double.NEGATIVE_INFINITY;
        final List<Row> rows = new ArrayList<>();

        void merge(Stats o) {
            count1StopOnlyMenus += o.count1StopOnlyMenus;
            eligibleMenus += o.eligibleMenus;
            rowsWritten += o.rowsWritten;
            unscoredActMenus += o.unscoredActMenus;
            deployedStop0Menus += o.deployedStop0Menus;
            excludedDeployedStop0Menus += o.excludedDeployedStop0Menus;
            stopLabels += o.stopLabels;
            actLabels += o.actLabels;
            missingScores += o.missingScores;
            invalidRows += o.invalidRows;
            policyArgmaxMismatch += o.policyArgmaxMismatch;
            blueMenus += o.blueMenus;
            blueRankedMenus += o.blueRankedMenus;
            blueStopGapMenus += o.blueStopGapMenus;
            blueScoresMissing += o.blueScoresMissing;
            blueRawStopGapMenus += o.blueRawStopGapMenus;
            blueRawSum += o.blueRawSum;
            blueRawMin = Math.min(blueRawMin, o.blueRawMin);
            blueRawMax = Math.max(blueRawMax, o.blueRawMax);
            blueMatchedSum += o.blueMatchedSum;
            blueMatchedMin = Math.min(blueMatchedMin, o.blueMatchedMin);
            blueMatchedMax = Math.max(blueMatchedMax, o.blueMatchedMax);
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
        Decision pending;
        String pendingUuid;
        String pendingKind;
        int pendingPolicyIndex = -1;
        int pendingPolicyId = -1;
        int rowOrdinal = 0;

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch, long seed,
             int gameIndex) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.seed = seed;
            this.gameIndex = gameIndex;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            DecisionType type = decision.type();
            if (type == DecisionType.STANDARD_ACTION) {
                int n = decision.candidates().size();
                if (n == 1 && decision.candidates().get(0).id() == STOP_ID) {
                    stats.count1StopOnlyMenus++;
                    return -1;
                }
                if (n < 2) {
                    return -1;
                }
                int stopCount = 0;
                for (com.terraforming.ares.services.agent.Candidate c : decision.candidates()) {
                    if (c.id() == STOP_ID) {
                        stopCount++;
                    }
                }
                if (stopCount != 1) {
                    stats.invalidRows++;
                    throw new IllegalStateException("vstop: STANDARD_ACTION count>=2 menu has " + stopCount
                            + " STOP0 candidates");
                }
                if (pending != null) {
                    throw new IllegalStateException("vstop: missing afterChoice before next decision");
                }
                boolean strong = player != null && player.getDifficulty() != null
                        && player.getDifficulty().isStrongAgent();
                int pidx = policy.choose(decision, strong);
                if (pidx < 0 || pidx >= n) {
                    stats.invalidRows++;
                    throw new IllegalStateException("vstop: policy index " + pidx + " out of range");
                }
                pending = decision;
                pendingUuid = player.getUuid();
                pendingKind = "STANDARD_ACTION";
                pendingPolicyIndex = pidx;
                pendingPolicyId = decision.candidates().get(pidx).id();
                return -1;
            }
            if (type == DecisionType.PERFORM_BLUE_ACTION && decision.candidates().size() >= 2) {
                int stopCount = 0;
                for (com.terraforming.ares.services.agent.Candidate c : decision.candidates()) {
                    if (c.id() == BLUE_STOP_ID) {
                        stopCount++;
                    }
                }
                if (stopCount == 1) {
                    if (pending != null) {
                        throw new IllegalStateException("vstop: missing afterChoice before next decision");
                    }
                    stats.blueMenus++;
                    pending = decision;
                    pendingUuid = player.getUuid();
                    pendingKind = "BLUE";
                    pendingPolicyIndex = -1;
                    pendingPolicyId = -1;
                }
            }
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean()) {
                return;
            }
            if (pending == null) {
                return;
            }
            if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                throw new IllegalStateException("vstop: afterChoice for a different decision while one is pending");
            }
            try {
                if ("STANDARD_ACTION".equals(pendingKind)) {
                    afterStandard(decision, game, player, index);
                } else {
                    afterBlue(decision, game, player);
                }
            } finally {
                pending = null;
                pendingUuid = null;
                pendingKind = null;
                pendingPolicyIndex = -1;
                pendingPolicyId = -1;
            }
        }

        private void afterStandard(Decision decision, MarsGame game, Player player, int index) {
            int count = decision.candidates().size();
            float[] scores = SearchScores.peek(decision);
            if (scores == null || scores.length != count) {
                stats.missingScores++;
                throw new IllegalStateException("vstop: SearchScores.peek missing/length mismatch for STANDARD_ACTION");
            }
            for (float s : scores) {
                if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                    stats.invalidRows++;
                    throw new IllegalStateException("vstop: invalid candidate score " + s + " in STANDARD_ACTION");
                }
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != com.terraforming.ares.services.agent.ObservationBuilder.size()) {
                stats.invalidRows++;
                throw new IllegalStateException("vstop: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("vstop: non-finite observation");
                }
            }
            int[] ids = new int[count];
            float[][] feats = new float[count][];
            int stopIndex = -1;
            for (int i = 0; i < count; i++) {
                com.terraforming.ares.services.agent.Candidate c = decision.candidates().get(i);
                ids[i] = c.id();
                float[] f = c.features();
                if (f == null || f.length != 20) {
                    stats.invalidRows++;
                    throw new IllegalStateException("vstop: candidate feature width invalid");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        stats.invalidRows++;
                        throw new IllegalStateException("vstop: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
                if (ids[i] == STOP_ID) {
                    stopIndex = i;
                }
            }
            if (stopIndex < 0) {
                stats.invalidRows++;
                throw new IllegalStateException("vstop: no STOP0");
            }
            float rawStop = scores[stopIndex];
            if (!Float.isFinite(rawStop)) {
                stats.invalidRows++;
                throw new IllegalStateException("vstop: non-finite raw stop score");
            }
            float matchedStop = search.diagnosticMatchedStopScore(game, player, obs);
            if (!Float.isFinite(matchedStop)) {
                stats.invalidRows++;
                throw new IllegalStateException("vstop: non-finite matched stop score");
            }
            int bestActIndex = -1;
            float bestActScore = Float.NEGATIVE_INFINITY;
            for (int i = 0; i < count; i++) {
                if (ids[i] != STOP_ID && scores[i] > bestActScore) {
                    bestActScore = scores[i];
                    bestActIndex = i;
                }
            }
            int expectedDeployed = (pendingPolicyId == STOP_ID || bestActIndex < 0) ? pendingPolicyIndex : bestActIndex;
            if (index < 0 || index >= count || index != expectedDeployed) {
                stats.policyArgmaxMismatch++;
                throw new IllegalStateException("vstop: deployed index " + index + " != expected " + expectedDeployed
                        + " (policyId=" + pendingPolicyId + ", bestActIndex=" + bestActIndex + ")");
            }
            int deployedId = ids[index];
            stats.eligibleMenus++;
            if (deployedId == STOP_ID) {
                stats.deployedStop0Menus++;
                stats.excludedDeployedStop0Menus++;
                return;
            }
            if (bestActIndex < 0) {
                stats.unscoredActMenus++;
                return;
            }
            int turn = game.getTurns();
            int seat = RelabelGreedy.seatOf(player);
            if (turn < 0 || seat < 0 || seat > 1) {
                stats.invalidRows++;
                throw new IllegalStateException("vstop: invalid turn/seat " + turn + "/" + seat);
            }
            long gameKey = seed * 1_000_003L + gameIndex;
            long positionKey = seed * 1_000_000_000L + (long) gameIndex * 1_000_000L + rowOrdinal;
            if (positionKey <= 0 || gameKey <= 0) {
                throw new IllegalStateException("vstop: non-positive positionKey/gameKey");
            }
            double gapRaw = (double) bestActScore - (double) rawStop;
            double gap = (double) bestActScore - (double) matchedStop;
            boolean labelStop = gap < 0.0;
            Row row = new Row(positionKey, gameKey, "STANDARD_ACTION", turn, seat, count, ids, feats, obs.clone(),
                    stopIndex, bestActIndex, ids[bestActIndex], (double) rawStop, (double) matchedStop,
                    (double) bestActScore, gapRaw, gap,
                    labelStop, pendingPolicyIndex, pendingPolicyId, index, deployedId);
            stats.rows.add(row);
            stats.rowsWritten++;
            rowOrdinal++;
            if (labelStop) {
                stats.stopLabels++;
            } else {
                stats.actLabels++;
            }
        }

        private void afterBlue(Decision decision, MarsGame game, Player player) {
            int count = decision.candidates().size();
            float[] scores = SearchScores.peek(decision);
            if (scores == null || scores.length != count) {
                stats.blueScoresMissing++;
                return;
            }
            for (float s : scores) {
                if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                    stats.blueScoresMissing++;
                    return;
                }
            }
            int stopIndex = -1;
            for (int i = 0; i < count; i++) {
                if (decision.candidates().get(i).id() == BLUE_STOP_ID) {
                    stopIndex = i;
                }
            }
            if (stopIndex < 0) {
                return;
            }
            float rawStop = scores[stopIndex];
            if (!Float.isFinite(rawStop)) {
                stats.blueScoresMissing++;
                return;
            }
            int bestActIndex = -1;
            float bestActScore = Float.NEGATIVE_INFINITY;
            for (int i = 0; i < count; i++) {
                if (decision.candidates().get(i).id() != BLUE_STOP_ID && scores[i] > bestActScore) {
                    bestActScore = scores[i];
                    bestActIndex = i;
                }
            }
            if (bestActIndex < 0 || !Float.isFinite(bestActScore)) {
                return;
            }
            float matchedStop = search.diagnosticMatchedStopScore(game, player, decision.observation());
            if (!Float.isFinite(matchedStop)) {
                stats.blueScoresMissing++;
                return;
            }
            float gapRaw = bestActScore - rawStop;
            float gap = bestActScore - matchedStop;
            stats.blueRankedMenus++;
            stats.blueRawSum += gapRaw;
            stats.blueRawMin = Math.min(stats.blueRawMin, gapRaw);
            stats.blueRawMax = Math.max(stats.blueRawMax, gapRaw);
            stats.blueMatchedSum += gap;
            stats.blueMatchedMin = Math.min(stats.blueMatchedMin, gap);
            stats.blueMatchedMax = Math.max(stats.blueMatchedMax, gap);
            if (gapRaw < 0f) {
                stats.blueRawStopGapMenus++;
            }
            if (gap < 0f) {
                stats.blueStopGapMenus++;
            }
        }

        void finish() {
            if (pending != null) {
                throw new IllegalStateException("vstop: counted decision never reached afterChoice");
            }
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    public Map<String, Object> run(Path out, int games, int threads, long seed) throws Exception {
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("vstop games/threads must be positive, got " + games + "/" + threads);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("vstop requires a non-empty --out file path");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("vstop refuses existing output: " + out);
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
            // Deterministic rows in game-index order: each game already returns its rows in decision order and
            // futures are merged in index order.
            if (total.eligibleMenus != total.rowsWritten + total.unscoredActMenus + total.excludedDeployedStop0Menus) {
                throw new IllegalStateException("vstop: eligible identity violated: " + total.eligibleMenus + " != "
                        + total.rowsWritten + "+" + total.unscoredActMenus + "+" + total.excludedDeployedStop0Menus);
            }
            if (total.deployedStop0Menus != total.excludedDeployedStop0Menus) {
                throw new IllegalStateException("vstop: deployedStop0 != excludedDeployedStop0");
            }
            if (total.stopLabels + total.actLabels != total.rowsWritten) {
                throw new IllegalStateException("vstop: stop/act label sum != rowsWritten");
            }
            Map<String, Object> counters = countersMap(total);
            Map<String, Object> blueGap = blueGapMap(total);
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "vstop");
            doc.put("games", games);
            doc.put("seed", seed);
            doc.put("threads", threads);
            doc.put("counters", counters);
            doc.put("blueGap", blueGap);
            doc.put("rows", total.rows);
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            new ObjectMapper().writeValue(out.toFile(), doc);
            System.out.println("[VSTOP-LABEL] mode=vstop games=" + games + " seed=" + seed
                    + " count1StopOnlyMenus=" + total.count1StopOnlyMenus
                    + " eligibleMenus=" + total.eligibleMenus
                    + " rowsWritten=" + total.rowsWritten
                    + " unscoredActMenus=" + total.unscoredActMenus
                    + " deployedStop0Menus=" + total.deployedStop0Menus
                    + " excludedDeployedStop0Menus=" + total.excludedDeployedStop0Menus
                    + " stopLabels=" + total.stopLabels
                    + " actLabels=" + total.actLabels
                    + " missingScores=" + total.missingScores
                    + " invalidRows=" + total.invalidRows
                    + " policyArgmaxMismatch=" + total.policyArgmaxMismatch
                    + " blueMenus=" + total.blueMenus
                    + " blueRankedMenus=" + total.blueRankedMenus
                    + " blueStopGapMenus=" + total.blueStopGapMenus
                    + " blueScoresMissing=" + total.blueScoresMissing);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Object> countersMap(Stats total) {
        Map<String, Object> counters = new LinkedHashMap<>();
        counters.put("count1StopOnlyMenus", total.count1StopOnlyMenus);
        counters.put("eligibleMenus", total.eligibleMenus);
        counters.put("rowsWritten", total.rowsWritten);
        counters.put("unscoredActMenus", total.unscoredActMenus);
        counters.put("deployedStop0Menus", total.deployedStop0Menus);
        counters.put("excludedDeployedStop0Menus", total.excludedDeployedStop0Menus);
        counters.put("stopLabels", total.stopLabels);
        counters.put("actLabels", total.actLabels);
        counters.put("missingScores", total.missingScores);
        counters.put("invalidRows", total.invalidRows);
        counters.put("policyArgmaxMismatch", total.policyArgmaxMismatch);
        counters.put("blueMenus", total.blueMenus);
        counters.put("blueRankedMenus", total.blueRankedMenus);
        counters.put("blueStopGapMenus", total.blueStopGapMenus);
        counters.put("blueScoresMissing", total.blueScoresMissing);
        return counters;
    }

    static Map<String, Object> blueGapMap(Stats total) {
        boolean available = total.blueRankedMenus > 0;
        Map<String, Object> blueGap = new LinkedHashMap<>();
        blueGap.put("available", available);
        blueGap.put("rankedMenus", total.blueRankedMenus);
        blueGap.put("rawStopGapMenus", total.blueRawStopGapMenus);
        blueGap.put("matchedStopGapMenus", total.blueStopGapMenus);
        if (available) {
            Map<String, Object> raw = new LinkedHashMap<>();
            raw.put("mean", total.blueRawSum / total.blueRankedMenus);
            raw.put("min", total.blueRawMin);
            raw.put("max", total.blueRawMax);
            Map<String, Object> matched = new LinkedHashMap<>();
            matched.put("mean", total.blueMatchedSum / total.blueRankedMenus);
            matched.put("min", total.blueMatchedMin);
            matched.put("max", total.blueMatchedMax);
            blueGap.put("raw", raw);
            blueGap.put("matched", matched);
        } else {
            blueGap.put("raw", null);
            blueGap.put("matched", null);
        }
        return blueGap;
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
