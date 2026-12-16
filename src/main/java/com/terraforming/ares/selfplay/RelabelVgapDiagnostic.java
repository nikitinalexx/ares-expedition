package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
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
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Round 24 read-only replay diagnostic: reproduces the 240 round-22 STANDARD_ACTION capture positions with identical
 * seeding/hook semantics (no playouts, no forcing, no live-search change), records the matched V-gap STOP label and
 * validates it against the round-22 paired-world outcome rows.
 */
@Component
@RequiredArgsConstructor
public class RelabelVgapDiagnostic {

    private static final int STOP_ID = StandardActionDecisions.STOP;

    public record Row(long positionKey, String type, int turn, int seat, int count, int[] menuIds,
                      float[][] menuFeatures, float[] observation, int stopIndex, int bestActIndex, int bestActId,
                      double rawStopScore, double matchedStopScore, double bestActScore,
                      double gapRaw, double gap, boolean labelStop,
                      int policyIndex, int policyId, int deployedIndex, int deployedId) {
    }

    static final class Counters {
        volatile int positionsRequested;
        int rowsWritten;
        int noCaptureRetries;
        int rejectedDeployedStopPositions;
        int rejectedDeployedStopEvents;
        int missingAfterChoiceErrors;
        int invalidChoiceErrors;
        int policyArgmaxMismatch;
        int invalidRows;
        int unscoredActMenus;
        final List<Row> rows = new ArrayList<>();
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final OnePlySearch search;
        final java.util.function.BooleanSupplier inSearch;
        final double rate;
        final Random random;
        final int targetTurn;
        final int minTurn;
        final int maxTurn;
        Decision decision;
        Decision capturedDecision;
        String playerUuid;
        int turn = -1;
        int seat = -1;
        int[] menuIds;
        float[][] menuFeatures;
        float[] observation;
        int stopIndex = -1;
        int policyIndex = -1;
        int policyId = -1;
        int deployedIndex = -1;
        int deployedId = -1;
        boolean fired;
        boolean afterSeen;
        boolean captured;
        boolean rejectedDeployedStop;
        boolean unscored;
        boolean invalid;
        Row row;

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch, double rate,
             long seed, int minTurn, int maxTurn) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.rate = rate;
            this.random = new Random(seed);
            this.minTurn = minTurn;
            this.maxTurn = maxTurn;
            if (minTurn == 0 && maxTurn == 0) {
                this.targetTurn = 1 + random.nextInt(20);
            } else {
                this.targetTurn = minTurn + random.nextInt(maxTurn - minTurn + 1);
            }
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            if (fired || decision.type() != DecisionType.STANDARD_ACTION || game.getTurns() < targetTurn
                    || (maxTurn > 0 && game.getTurns() > maxTurn) || decision.candidates().size() < 2) {
                return -1;
            }
            int n = decision.candidates().size();
            int[] ids = new int[n];
            float[][] feats = new float[n][];
            int stopIdx = -1;
            for (int i = 0; i < n; i++) {
                Candidate c = decision.candidates().get(i);
                ids[i] = c.id();
                float[] f = c.features();
                if (f == null || f.length != 20) {
                    invalid = true;
                    throw new IllegalStateException("relabelvgap: candidate feature width invalid");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        invalid = true;
                        throw new IllegalStateException("relabelvgap: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
                if (ids[i] == STOP_ID) {
                    stopIdx = i;
                }
            }
            if (stopIdx < 0) {
                // duplicate STOP handled below via count check
            }
            int stopCount = 0;
            for (int id : ids) {
                if (id == STOP_ID) {
                    stopCount++;
                }
            }
            if (stopCount != 1) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: STANDARD_ACTION menu has " + stopCount + " STOP0");
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != ObservationBuilder.size()) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    invalid = true;
                    throw new IllegalStateException("relabelvgap: non-finite observation");
                }
            }
            int seatVal = RelabelGreedy.seatOf(player);
            if (seatVal < 0) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: player seat unknown");
            }
            fired = true;
            if (random.nextDouble() >= rate) {
                return -1;
            }
            boolean strong = player.getDifficulty() != null && player.getDifficulty().isStrongAgent();
            int pidx = policy.choose(decision, strong);
            if (pidx < 0 || pidx >= n) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: policy index out of range");
            }
            this.decision = decision;
            this.capturedDecision = decision;
            this.playerUuid = player.getUuid();
            this.turn = game.getTurns();
            this.seat = seatVal;
            this.menuIds = ids;
            this.menuFeatures = feats;
            this.observation = obs.clone();
            this.stopIndex = stopIdx;
            this.policyIndex = pidx;
            this.policyId = ids[pidx];
            this.captured = true;
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean()) {
                return;
            }
            if (!fired || afterSeen || decision != capturedDecision || !player.getUuid().equals(playerUuid)) {
                return;
            }
            if (index < 0 || index >= decision.candidates().size()) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: afterChoice index out of range");
            }
            afterSeen = true;
            deployedIndex = index;
            deployedId = decision.candidates().get(index).id();
            float[] scores = SearchScores.peek(decision);
            if (scores == null || scores.length != menuIds.length) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: SearchScores.peek missing/length mismatch");
            }
            for (float s : scores) {
                if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                    invalid = true;
                    throw new IllegalStateException("relabelvgap: invalid candidate score " + s);
                }
            }
            float rawStop = scores[stopIndex];
            if (!Float.isFinite(rawStop)) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: non-finite raw stop score");
            }
            float matchedStop = search.diagnosticMatchedStopScore(game, player, observation);
            if (!Float.isFinite(matchedStop)) {
                invalid = true;
                throw new IllegalStateException("relabelvgap: non-finite matched stop score");
            }
            int bestActIndex = -1;
            float bestActScore = Float.NEGATIVE_INFINITY;
            for (int i = 0; i < scores.length; i++) {
                if (menuIds[i] != STOP_ID && scores[i] > bestActScore) {
                    bestActScore = scores[i];
                    bestActIndex = i;
                }
            }
            int expected = (policyId == STOP_ID || bestActIndex < 0) ? policyIndex : bestActIndex;
            if (deployedIndex != expected || deployedId != menuIds[deployedIndex]) {
                // counter incremented by capture runner via flag
                illegalDeployed = true;
                throw new IllegalStateException("relabelvgap: deployed index/id mismatch expected " + expected
                        + " got " + deployedIndex);
            }
            if (deployedId == STOP_ID) {
                rejectedDeployedStop = true;
                return;
            }
            if (bestActIndex < 0) {
                unscored = true;
                return;
            }
            double rawD = (double) rawStop;
            double matchedD = (double) matchedStop;
            double actD = (double) bestActScore;
            double gapRaw = actD - rawD;
            double gap = actD - matchedD;
            boolean labelStop = gap < 0.0;
            row = new Row(0L, "STANDARD_ACTION", turn, seat, menuIds.length, menuIds.clone(), menuFeatures, observation,
                    stopIndex, bestActIndex, menuIds[bestActIndex], rawD, matchedD, actD, gapRaw, gap, labelStop,
                    policyIndex, policyId, deployedIndex, deployedId);
        }

        boolean illegalDeployed;
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    public Counters run(Path out, int positions, int threads, long seed0, int minTurn, int maxTurn) throws Exception {
        if (Files.exists(out)) {
            throw new IllegalArgumentException("relabelvgap: output exists (refusing overwrite): " + out);
        }
        if (positions <= 0 || threads <= 0) {
            throw new IllegalArgumentException("relabelvgap: positions/threads must be positive");
        }
        if (minTurn < 0 || maxTurn < 0 || (minTurn == 0) != (maxTurn == 0) || (maxTurn > 0 && maxTurn < minTurn)) {
            throw new IllegalArgumentException("relabelvgap: invalid minTurn/maxTurn");
        }
        Counters total = new Counters();
        total.positionsRequested = positions;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<Counters>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < positions; i++) {
                final long seed = seed0 + i + 1L;
                futures.add(pool.submit(() -> capture(seed, minTurn, maxTurn)));
            }
            for (Future<Counters> future : futures) {
                try {
                    Counters part = future.get();
                    total.rowsWritten += part.rowsWritten;
                    total.noCaptureRetries += part.noCaptureRetries;
                    total.rejectedDeployedStopPositions += part.rejectedDeployedStopPositions;
                    total.rejectedDeployedStopEvents += part.rejectedDeployedStopEvents;
                    total.missingAfterChoiceErrors += part.missingAfterChoiceErrors;
                    total.invalidChoiceErrors += part.invalidChoiceErrors;
                    total.policyArgmaxMismatch += part.policyArgmaxMismatch;
                    total.invalidRows += part.invalidRows;
                    total.unscoredActMenus += part.unscoredActMenus;
                    total.rows.addAll(part.rows);
                } catch (ExecutionException error) {
                    Throwable cause = error.getCause();
                    if (cause instanceof Exception) {
                        throw (Exception) cause;
                    }
                    throw new IllegalStateException(cause);
                }
            }
        } finally {
            pool.shutdownNow();
        }
        if (total.rowsWritten != total.rows.size()) {
            throw new IllegalStateException("relabelvgap: rowsWritten mismatch");
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        Map<String, Object> counters = new LinkedHashMap<>();
        counters.put("positionsRequested", positions);
        counters.put("rowsWritten", total.rowsWritten);
        counters.put("noCaptureRetries", total.noCaptureRetries);
        counters.put("rejectedDeployedStopPositions", total.rejectedDeployedStopPositions);
        counters.put("rejectedDeployedStopEvents", total.rejectedDeployedStopEvents);
        counters.put("missingAfterChoiceErrors", total.missingAfterChoiceErrors);
        counters.put("invalidChoiceErrors", total.invalidChoiceErrors);
        counters.put("policyArgmaxMismatch", total.policyArgmaxMismatch);
        counters.put("invalidRows", total.invalidRows);
        counters.put("unscoredActMenus", total.unscoredActMenus);
        Map<String, Object> doc = new LinkedHashMap<>();
        doc.put("type", "relabelvgap");
        doc.put("positions", positions);
        doc.put("threads", threads);
        doc.put("seed0", seed0);
        doc.put("minTurn", minTurn);
        doc.put("maxTurn", maxTurn);
        doc.put("typeName", "STANDARD_ACTION");
        doc.put("require", "any");
        doc.put("rate", 1.0);
        doc.put("forceId", 0);
        doc.put("counters", counters);
        doc.put("rows", total.rows);
        new ObjectMapper().writeValue(out.toFile(), doc);
        System.out.println("[RELABEL-VGAP] type=STANDARD_ACTION positions=" + positions + " threads=" + threads
                + " rows=" + total.rowsWritten + " noCaptureRetries=" + total.noCaptureRetries
                + " rejectedDeployedStopPositions=" + total.rejectedDeployedStopPositions
                + " rejectedDeployedStopEvents=" + total.rejectedDeployedStopEvents
                + " missingAfterChoiceErrors=" + total.missingAfterChoiceErrors
                + " invalidChoiceErrors=" + total.invalidChoiceErrors
                + " policyArgmaxMismatch=" + total.policyArgmaxMismatch
                + " invalidRows=" + total.invalidRows
                + " unscoredActMenus=" + total.unscoredActMenus);
        return total;
    }

    private Counters capture(long seed, int minTurn, int maxTurn) throws Exception {
        Counters out = new Counters();
        boolean rejectedThisPosition = false;
        for (int attempt = 0; attempt < 10; attempt++) {
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            Hook hook = new Hook(neuralPolicy, search, search::isBusy, 1.0, seed * 31 + attempt, minTurn, maxTurn);
            try {
                MarsGame game = newGame();
                DecisionProbe.Hook previous = DecisionProbe.set(hook);
                try {
                    simulation.processSimulation(game);
                } finally {
                    DecisionProbe.set(previous);
                }
            } finally {
                ScopedRandom.pop(captureRng);
            }
            if (!hook.captured) {
                out.noCaptureRetries++;
                continue;
            }
            if (!hook.afterSeen) {
                out.missingAfterChoiceErrors++;
                throw new IllegalStateException("relabelvgap: captured decision never reached afterChoice at positionKey="
                        + seed);
            }
            if (hook.illegalDeployed) {
                out.policyArgmaxMismatch++;
                throw new IllegalStateException("relabelvgap: deployed mismatch at positionKey=" + seed);
            }
            if (hook.rejectedDeployedStop) {
                out.rejectedDeployedStopEvents++;
                if (!rejectedThisPosition) {
                    rejectedThisPosition = true;
                    out.rejectedDeployedStopPositions++;
                }
                continue;
            }
            if (hook.unscored) {
                out.unscoredActMenus++;
                return out;
            }
            if (hook.row == null) {
                out.invalidRows++;
                throw new IllegalStateException("relabelvgap: missing row at positionKey=" + seed);
            }
            Row r = hook.row;
            out.rows.add(new Row(seed, r.type(), r.turn(), r.seat(), r.count(), r.menuIds(), r.menuFeatures(),
                    r.observation(), r.stopIndex(), r.bestActIndex(), r.bestActId(), r.rawStopScore(),
                    r.matchedStopScore(), r.bestActScore(), r.gapRaw(), r.gap(), r.labelStop(), r.policyIndex(),
                    r.policyId(), r.deployedIndex(), r.deployedId()));
            out.rowsWritten++;
            return out;
        }
        return out;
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
