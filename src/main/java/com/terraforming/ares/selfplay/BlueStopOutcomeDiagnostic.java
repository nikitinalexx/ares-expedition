package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.GuaranteedActions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.SearchScores;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Round 29 C.5/C.6 read-only paired-world outcome diagnostic for blue STOP vs best non-STOP ACT on live count&gt;=2
 * PERFORM_BLUE_ACTION menus. It captures one eligible menu per position, then plays the same snapshot in K paired
 * determinized worlds with Force menu-identity assertions (STOP arm vs bestActId arm). Deployed STOP is accepted,
 * never rejected. No live behavior change, no DecisionLogs.
 */
@Component
@RequiredArgsConstructor
public class BlueStopOutcomeDiagnostic {

    static final int STOP_ID = BlueActionDecisions.STOP;
    static final int OBS_SIZE = ObservationBuilder.size();
    static final int CAND_WIDTH = BlueActionDecisions.CANDIDATE_FEATURES;
    static final long PLAYOUT_SALT = 0x5EEDF00DC0FFEEL;
    static final int MAX_ATTEMPTS = 10;

    public record Row(long positionKey, long gameKey, String type, int turn, int seat, int count,
                      int[] menuIds, float[][] menuFeatures, float[] observation,
                      int stopIndex, double rawStopScore, double matchedStopScore,
                      int bestActIndex, int bestActId, double bestActScore,
                      double gapRaw, double gap, boolean labelStop,
                      int policyIndex, int policyId, int deployedIndex, int deployedId,
                      boolean deployedIsStop, boolean freeBlueActionEmpty,
                      double[] stopWorlds, double[] actWorlds, long[] worldSeeds) {
    }

    static final class Stats {
        int positionsRequested;
        int rowsWritten;
        int captureAttemptsFailed;
        int positionsWithoutCapture;
        int malformedStopMenus;
        int unscoredActMenus;
        int policyStopMenus;
        int missingAfterChoiceErrors;
        int invalidChoiceErrors;
        int forceUseFailures;
        int forceMenuMismatchErrors;
        int policyArgmaxMismatch;
        int deployedLabelMismatch;
        int invalidRows;
        int freeBlueActionRows;
        Row row;

        void mergeCounters(Stats o) {
            malformedStopMenus += o.malformedStopMenus;
            unscoredActMenus += o.unscoredActMenus;
            policyStopMenus += o.policyStopMenus;
            missingAfterChoiceErrors += o.missingAfterChoiceErrors;
            invalidChoiceErrors += o.invalidChoiceErrors;
            forceUseFailures += o.forceUseFailures;
            forceMenuMismatchErrors += o.forceMenuMismatchErrors;
            policyArgmaxMismatch += o.policyArgmaxMismatch;
            deployedLabelMismatch += o.deployedLabelMismatch;
            invalidRows += o.invalidRows;
            freeBlueActionRows += o.freeBlueActionRows;
        }

        Map<String, Object> toMap() {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("positionsRequested", positionsRequested);
            m.put("rowsWritten", rowsWritten);
            m.put("captureAttemptsFailed", captureAttemptsFailed);
            m.put("positionsWithoutCapture", positionsWithoutCapture);
            m.put("malformedStopMenus", malformedStopMenus);
            m.put("unscoredActMenus", unscoredActMenus);
            m.put("policyStopMenus", policyStopMenus);
            m.put("missingAfterChoiceErrors", missingAfterChoiceErrors);
            m.put("invalidChoiceErrors", invalidChoiceErrors);
            m.put("forceUseFailures", forceUseFailures);
            m.put("forceMenuMismatchErrors", forceMenuMismatchErrors);
            m.put("policyArgmaxMismatch", policyArgmaxMismatch);
            m.put("deployedLabelMismatch", deployedLabelMismatch);
            m.put("invalidRows", invalidRows);
            m.put("freeBlueActionRows", freeBlueActionRows);
            return m;
        }
    }

    /** Captured row without worlds, filled after the paired playouts. */
    static final class Capture {
        long positionKey;
        long gameKey;
        int turn;
        int seat;
        int count;
        int[] menuIds;
        float[][] menuFeatures;
        float[] observation;
        int stopIndex;
        double rawStopScore;
        double matchedStopScore;
        int bestActIndex;
        int bestActId;
        double bestActScore;
        double gapRaw;
        double gap;
        boolean labelStop;
        int policyIndex;
        int policyId;
        int deployedIndex;
        int deployedId;
        boolean deployedIsStop;
        boolean freeBlueActionEmpty;
    }

    private static final class StopPlayout extends RuntimeException {
        StopPlayout() {
            super(null, null, false, false);
        }
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final OnePlySearch search;
        final java.util.function.BooleanSupplier inSearch;
        final Stats stats = new Stats();
        final int targetTurn;
        final int minTurn;
        final int maxTurn;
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
        MarsGame snapshot;
        Capture capture;
        boolean captured;
        String capturedUuid;

        String capturedUuid() {
            return capturedUuid;
        }

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch,
             long hookSeed, int minTurn, int maxTurn) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.minTurn = minTurn;
            this.maxTurn = maxTurn;
            Random random = new Random(hookSeed);
            if (minTurn == 0 && maxTurn == 0) {
                this.targetTurn = 1 + random.nextInt(20);
            } else {
                this.targetTurn = minTurn + random.nextInt(maxTurn - minTurn + 1);
            }
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.PERFORM_BLUE_ACTION || captured) {
                return -1;
            }
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                throw new IllegalStateException("bluestopoutcome: missing afterChoice before next decision");
            }
            int count = decision.candidates().size();
            if (count == 1) {
                if (decision.candidates().get(0).id() != STOP_ID) {
                    stats.malformedStopMenus++;
                    throw new IllegalStateException("bluestopoutcome: count==1 blue menu is not STOP-only");
                }
                return -1;
            }
            int turn = game.getTurns();
            if (count < 2 || turn < targetTurn || (maxTurn > 0 && turn > maxTurn)) {
                return -1;
            }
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
                    throw new IllegalStateException("bluestopoutcome: candidate feature width invalid for blue menu");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestopoutcome: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
            }
            if (stopCount != 1) {
                stats.malformedStopMenus++;
                throw new IllegalStateException("bluestopoutcome: PERFORM_BLUE_ACTION count>=2 menu has "
                        + stopCount + " STOP candidates");
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != OBS_SIZE) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestopoutcome: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestopoutcome: non-finite observation");
                }
            }
            int seat = RelabelGreedy.seatOf(player);
            if (seat < 0 || seat > 1 || turn < 0) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestopoutcome: invalid turn/seat " + turn + "/" + seat);
            }
            boolean strong = player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent();
            int pidx = policy.choose(decision, strong);
            if (pidx < 0 || pidx >= count) {
                stats.invalidChoiceErrors++;
                throw new IllegalStateException("bluestopoutcome: policy index " + pidx + " out of range");
            }
            int policyId = ids[pidx];
            if (policyId == STOP_ID) {
                stats.policyStopMenus++;
            }
            pending = decision;
            pendingUuid = player.getUuid();
            pendingTurn = turn;
            pendingSeat = seat;
            pendingCount = count;
            pendingIds = ids;
            pendingFeatures = feats;
            pendingObs = obs.clone();
            pendingStopIndex = stopIndex;
            pendingPolicyIndex = pidx;
            pendingPolicyId = policyId;
            snapshot = new MarsGame(game);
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
                stats.missingAfterChoiceErrors++;
                clearPending();
                throw new IllegalStateException("bluestopoutcome: afterChoice for a different decision while pending");
            }
            try {
                int count = pendingCount;
                if (index < 0 || index >= count) {
                    stats.invalidChoiceErrors++;
                    throw new IllegalStateException("bluestopoutcome: deployed index " + index + " out of range");
                }
                float[] scores = SearchScores.peek(decision);
                if (scores == null || scores.length != count) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestopoutcome: SearchScores.peek missing/length mismatch");
                }
                for (float s : scores) {
                    if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestopoutcome: invalid candidate score " + s);
                    }
                }
                int stopIndex = pendingStopIndex;
                float rawStopFloat = scores[stopIndex];
                if (!Float.isFinite(rawStopFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestopoutcome: non-finite STOP score " + rawStopFloat);
                }
                float matchedStopFloat = search.diagnosticMatchedStopScore(game, player, pendingObs);
                if (!Float.isFinite(matchedStopFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestopoutcome: non-finite matched STOP score");
                }
                if (rawStopFloat != matchedStopFloat) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestopoutcome: rawStopScore != matchedStopScore: "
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
                if (bestActIndex < 0 || !Float.isFinite(bestActScore)) {
                    stats.unscoredActMenus++;
                    return;
                }
                int deployedId = decision.candidates().get(index).id();
                boolean deployedIsStop = deployedId == STOP_ID;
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
                    throw new IllegalStateException("bluestopoutcome: deployed index " + index + " != expected "
                            + expectedIndex + " (policyId=" + pendingPolicyId + ", labelStop=" + labelStop + ")");
                }
                if (stats.policyStopMenus == 0 && deployedIsStop != labelStop) {
                    stats.deployedLabelMismatch++;
                    throw new IllegalStateException("bluestopoutcome: deployedIsStop != labelStop with policyStopMenus=0");
                }
                Capture c = new Capture();
                c.turn = pendingTurn;
                c.seat = pendingSeat;
                c.count = count;
                c.menuIds = pendingIds.clone();
                c.menuFeatures = pendingFeatures;
                c.observation = pendingObs;
                c.stopIndex = stopIndex;
                c.rawStopScore = rawStop;
                c.matchedStopScore = matchedStop;
                c.bestActIndex = bestActIndex;
                c.bestActId = pendingIds[bestActIndex];
                c.bestActScore = actScore;
                c.gapRaw = gapRaw;
                c.gap = gap;
                c.labelStop = labelStop;
                c.policyIndex = pendingPolicyIndex;
                c.policyId = pendingPolicyId;
                c.deployedIndex = index;
                c.deployedId = deployedId;
                c.deployedIsStop = deployedIsStop;
                c.freeBlueActionEmpty = true;
                capture = c;
                captured = true;
                capturedUuid = pendingUuid;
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
                stats.missingAfterChoiceErrors++;
                clearPending();
                throw new IllegalStateException("bluestopoutcome: counted decision never reached afterChoice");
            }
        }
    }

    static final class Force implements DecisionProbe.Hook {
        final int id;
        final String uuid;
        final int turn;
        final int seat;
        final int[] menuIds;
        final java.util.function.BooleanSupplier inSearch;
        boolean used;
        int uses;
        int menuMismatchErrors;
        int missingCandidateErrors;

        Force(int id, String uuid, int turn, int seat, int[] menuIds,
              java.util.function.BooleanSupplier inSearch) {
            this.id = id;
            this.uuid = uuid;
            this.turn = turn;
            this.seat = seat;
            this.menuIds = menuIds.clone();
            this.inSearch = inSearch;
        }

        private static int indexOf(Decision decision, int wanted) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == wanted) {
                    return i;
                }
            }
            return -1;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (used || inSearch.getAsBoolean() || !player.getUuid().equals(uuid)) {
                return -1;
            }
            // Earlier decisions inside the same turn attempt are re-decided when processSimulation restarts from
            // the captured pre-blue snapshot. They must be replayed as no-ops (the original capture reached the blue
            // menu after stopping them), otherwise they could change the state/menu before the forced arm.
            if (decision.type() == DecisionType.STANDARD_ACTION) {
                int idx = indexOf(decision, 0);
                return idx;
            }
            if (decision.type() == DecisionType.SELL_CARDS
                    || decision.type() == DecisionType.UNMI_RT) {
                int idx = indexOf(decision, 65535);
                return idx;
            }
            if (decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                return -1;
            }
            int seatNow = RelabelGreedy.seatOf(player);
            int count = decision.candidates().size();
            int[] ids = new int[count];
            for (int i = 0; i < count; i++) {
                ids[i] = decision.candidates().get(i).id();
            }
            if (game.getTurns() != turn || seatNow != seat || !Arrays.equals(ids, menuIds)) {
                menuMismatchErrors++;
                throw new IllegalStateException("bluestopoutcome: forced menu identity mismatch (expected turn="
                        + turn + " seat=" + seat + " ids=" + Arrays.toString(menuIds) + ", got turn="
                        + game.getTurns() + " seat=" + seatNow + " ids=" + Arrays.toString(ids) + ")");
            }
            int idx = -1;
            for (int i = 0; i < count; i++) {
                if (ids[i] == id) {
                    idx = i;
                    break;
                }
            }
            if (idx < 0) {
                missingCandidateErrors++;
                throw new IllegalStateException("bluestopoutcome: forced id " + id + " not in captured menu");
            }
            used = true;
            uses++;
            return idx;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;
    private final WinPointsService winPointsService;
    private final GuaranteedActions guaranteedActions;

    public Map<String, Object> run(Path out, int positions, int worlds, long seed0, int minTurn, int maxTurn,
                                   int threads) throws Exception {
        if (positions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopoutcome: positions/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("bluestopoutcome: seed0 must be positive");
        }
        if (minTurn < 0 || maxTurn < 0 || (maxTurn > 0 && maxTurn < minTurn)) {
            throw new IllegalArgumentException("bluestopoutcome: invalid minTurn/maxTurn");
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("bluestopoutcome requires a non-empty --out file path");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestopoutcome refuses existing output: " + out);
        }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<Stats>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < positions; i++) {
                final long seed = seed0 + i + 1L;
                futures.add(pool.submit(() -> capturePosition(seed, positions, worlds, minTurn, maxTurn)));
            }
            Stats total = new Stats();
            total.positionsRequested = positions;
            List<Row> rows = new ArrayList<>();
            for (int i = 0; i < futures.size(); i++) {
                try {
                    Stats part = futures.get(i).get();
                    total.mergeCounters(part);
                    total.captureAttemptsFailed += part.captureAttemptsFailed;
                    total.positionsWithoutCapture += part.positionsWithoutCapture;
                    if (part.row != null) {
                        rows.add(part.row);
                    }
                } catch (ExecutionException error) {
                    Throwable cause = error.getCause();
                    if (cause instanceof Exception) {
                        throw (Exception) cause;
                    }
                    throw new IllegalStateException(cause);
                }
            }
            total.rowsWritten = rows.size();
            if (total.rowsWritten != positions) {
                throw new IllegalStateException("bluestopoutcome: rowsWritten " + total.rowsWritten
                        + " != positions " + positions + " (positionsWithoutCapture="
                        + total.positionsWithoutCapture + ")");
            }
            if (total.positionsWithoutCapture != 0 || total.malformedStopMenus != 0 || total.policyStopMenus != 0
                    || total.missingAfterChoiceErrors != 0 || total.invalidChoiceErrors != 0
                    || total.forceUseFailures != 0 || total.forceMenuMismatchErrors != 0
                    || total.policyArgmaxMismatch != 0 || total.deployedLabelMismatch != 0
                    || total.invalidRows != 0 || total.freeBlueActionRows != 0) {
                throw new IllegalStateException("bluestopoutcome: invalid counters: " + total.toMap());
            }
            Map<String, Object> counters = total.toMap();
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "bluestopoutcome");
            doc.put("schema", "bluestopoutcome_v1");
            doc.put("positions", positions);
            doc.put("worlds", worlds);
            doc.put("seed0", seed0);
            doc.put("minTurn", minTurn);
            doc.put("maxTurn", maxTurn);
            doc.put("threads", threads);
            doc.put("counters", counters);
            doc.put("rows", rows);
            if (out.getParent() != null) {
                Files.createDirectories(out.getParent());
            }
            new ObjectMapper().writeValue(out.toFile(), doc);
            System.out.println("[BLUESTOP-OUTCOME] mode=bluestopoutcome positions=" + positions + " worlds=" + worlds
                    + " seed0=" + seed0 + " minTurn=" + minTurn + " maxTurn=" + maxTurn + " threads=" + threads
                    + " positionsRequested=" + total.positionsRequested
                    + " rowsWritten=" + total.rowsWritten
                    + " captureAttemptsFailed=" + total.captureAttemptsFailed
                    + " positionsWithoutCapture=" + total.positionsWithoutCapture
                    + " malformedStopMenus=" + total.malformedStopMenus
                    + " unscoredActMenus=" + total.unscoredActMenus
                    + " policyStopMenus=" + total.policyStopMenus
                    + " missingAfterChoiceErrors=" + total.missingAfterChoiceErrors
                    + " invalidChoiceErrors=" + total.invalidChoiceErrors
                    + " forceUseFailures=" + total.forceUseFailures
                    + " forceMenuMismatchErrors=" + total.forceMenuMismatchErrors
                    + " policyArgmaxMismatch=" + total.policyArgmaxMismatch
                    + " deployedLabelMismatch=" + total.deployedLabelMismatch
                    + " invalidRows=" + total.invalidRows
                    + " freeBlueActionRows=" + total.freeBlueActionRows);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    private Stats capturePosition(long seed, int positions, int worlds, int minTurn, int maxTurn) throws Exception {
        Stats result = new Stats();
        result.positionsRequested = 0;
        long positionKey = seed;
        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            Hook hook = new Hook(neuralPolicy, search, search::isBusy, seed * 31 + attempt, minTurn, maxTurn);
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                MarsGame game = newGame();
                try {
                    simulation.processSimulation(game, current -> {
                        if (hook.captured) {
                            throw new StopPlayout();
                        }
                    });
                } catch (StopPlayout stop) {
                    // captured; paired worlds below
                }
                hook.finish();
            } finally {
                DecisionProbe.set(previous);
                ScopedRandom.pop(captureRng);
            }
            result.mergeCounters(hook.stats);
            if (!hook.captured || hook.capture == null) {
                result.captureAttemptsFailed++;
                continue;
            }
            Capture c = hook.capture;
            String capturedUuid = hook.capturedUuid();
            if (!freeBlueActionSafe(hook.snapshot, capturedUuid, seed, attempt, worlds)) {
                // The determinized hidden deck makes guaranteedActions.freeBlueAction fire before choose, which
                // would intercept this snapshot and force a later menu (C.5). Reject this capture attempt before
                // replay; Force still asserts the exact captured menu identity on accepted attempts.
                result.captureAttemptsFailed++;
                continue;
            }
            c.positionKey = positionKey;
            c.gameKey = seed * 1_000_003L + attempt;
            double[] stopWorlds = new double[worlds];
            double[] actWorlds = new double[worlds];
            long[] worldSeeds = new long[worlds];
            for (int w = 0; w < worlds; w++) {
                long worldSeed = 7919L * seed + attempt + w;
                worldSeeds[w] = worldSeed;
                String uuid = capturedUuid;
                Force stopForce = new Force(STOP_ID, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double stopMargin = playOut(new MarsGame(hook.snapshot), uuid, stopForce, worldSeed, true);
                verifyForce(stopForce, "stop", positionKey, w, result);
                Force actForce = new Force(c.bestActId, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double actMargin = playOut(new MarsGame(hook.snapshot), uuid, actForce, worldSeed, true);
                verifyForce(actForce, "act", positionKey, w, result);
                stopWorlds[w] = stopMargin;
                actWorlds[w] = actMargin;
            }
            Row row = new Row(c.positionKey, c.gameKey, "PERFORM_BLUE_ACTION", c.turn, c.seat, c.count,
                    c.menuIds, c.menuFeatures, c.observation, c.stopIndex, c.rawStopScore, c.matchedStopScore,
                    c.bestActIndex, c.bestActId, c.bestActScore, c.gapRaw, c.gap, c.labelStop,
                    c.policyIndex, c.policyId, c.deployedIndex, c.deployedId, c.deployedIsStop,
                    c.freeBlueActionEmpty, stopWorlds, actWorlds, worldSeeds);
            result.row = row;
            result.rowsWritten = 1;
            result.positionsWithoutCapture = 0;
            return result;
        }
        result.positionsWithoutCapture = 1;
        result.rowsWritten = 0;
        return result;
    }

    private boolean freeBlueActionSafe(MarsGame snapshot, String uuid, long seed, int attempt, int worlds) {
        for (int w = 0; w < worlds; w++) {
            long worldSeed = 7919L * seed + attempt + w;
            try {
                MarsGame check = new MarsGame(snapshot);
                Determinizer.shuffle(check, uuid, worldSeed);
                Player player = check.getPlayerByUuid(uuid);
                if (player == null) {
                    return false;
                }
                if (guaranteedActions.freeBlueAction(check, player).isPresent()) {
                    return false;
                }
            } catch (RuntimeException error) {
                return false;
            }
        }
        return true;
    }

    private double playOut(MarsGame sim, String uuid, Force force, long seed, boolean shuffle) {
        Random rng = ScopedRandom.push(new Random(seed ^ PLAYOUT_SALT));
        DecisionProbe.Hook previous = DecisionProbe.current();
        try {
            if (shuffle) {
                Determinizer.shuffle(sim, uuid, seed);
            }
            DecisionProbe.set(force);
            simulation.processSimulation(sim);
        } finally {
            DecisionProbe.set(previous);
            ScopedRandom.pop(rng);
        }
        Player me = sim.getPlayerByUuid(uuid);
        Player other = sim.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(uuid)).findFirst().orElseThrow();
        return winPointsService.countWinPoints(me, sim) - winPointsService.countWinPoints(other, sim);
    }

    private static void verifyForce(Force force, String arm, long positionKey, int world, Stats stats) {
        if (force.menuMismatchErrors > 0) {
            stats.forceMenuMismatchErrors += force.menuMismatchErrors;
            throw new IllegalStateException("bluestopoutcome: " + arm + " arm menu identity mismatch at positionKey="
                    + positionKey + " world=" + world);
        }
        if (force.missingCandidateErrors > 0) {
            stats.forceUseFailures += force.missingCandidateErrors;
            throw new IllegalStateException("bluestopoutcome: " + arm + " arm forced id missing at positionKey="
                    + positionKey + " world=" + world);
        }
        if (force.uses != 1) {
            stats.forceUseFailures++;
            throw new IllegalStateException("bluestopoutcome: " + arm + " arm Force.uses=" + force.uses
                    + " (must be 1) at positionKey=" + positionKey + " world=" + world);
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
