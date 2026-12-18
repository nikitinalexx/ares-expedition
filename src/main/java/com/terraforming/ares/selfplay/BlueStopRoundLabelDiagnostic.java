package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.services.agent.CardFeatures;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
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
import com.terraforming.ares.services.agent.StandardActionDecisions;
import com.terraforming.ares.services.agent.UnmiRtDecisions;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Round 45 read-only fresh-state blue STOP terminal + round-end label comparator diagnostic.
 * <p>
 * Exact estimand: E[delta | labelStopCurrent=stratum, replay-safe across all K determinized worlds, captured under
 * one-row-per-game reservoir sampling over turns 1..20], delta = mean_w(stopWorlds[w] - actWorlds[w]), positive STOP
 * better. Records terminal paired-world outcome and next-round-boundary win-point margin for both STOP and best ACT.
 * Read-only; never changes live search/decision/model behavior.
 */
@Component
@RequiredArgsConstructor
public class BlueStopRoundLabelDiagnostic {

    static final int STOP_ID = BlueActionDecisions.STOP;
    static final int OBS_SIZE = ObservationBuilder.size();
    static final int CAND_WIDTH = BlueActionDecisions.CANDIDATE_FEATURES;
    static final long PLAYOUT_SALT = 0x5EEDF00DC0FFEEL;
    static final int MAX_ATTEMPTS = 10;
    static final int MIN_TURN = 1;
    static final int MAX_TURN = 20;
    static final String TYPE = DecisionType.PERFORM_BLUE_ACTION.name();
    static final String ESTIMAND = "For each labelStopCurrent stratum, paired-world terminal delta and paired next-round-"
            + "boundary win-point delta between forced STOP and forced best ACT, replay-safe across K determinized worlds, "
            + "one row per game under turns 1..20 reservoir sampling";
    static final List<String> COUNTER_KEYS = List.of(
            "positionsRequested", "rowsWritten", "stopRowsWritten", "actRowsWritten", "attemptsTotal",
            "captureAttemptsNoMatch", "captureAttemptsFreeBlueUnsafe", "captureAttemptsFailed",
            "positionsWithoutCapture", "countGe2MenusSeen", "unscoredActMenus", "outOfWindowMenusSeen",
            "count1StopOnlyMenus", "count1NonStopMalformedMenus", "count0BlueMenus", "malformedStopMenus",
            "missingScores", "invalidRows", "skippedNonMatchingMenusTarget", "matchingMenusSeen",
            "policyStopMenus", "policyArgmaxMismatch", "deployedLabelMismatch", "invalidChoiceErrors",
            "missingAfterChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors", "freeBlueActionRows",
            "freeBlueCheckErrors");

    static final class Stats {
        int positionsRequested;
        int rowsWritten;
        int stopRowsWritten;
        int actRowsWritten;
        int attemptsTotal;
        int captureAttemptsNoMatch;
        int captureAttemptsFreeBlueUnsafe;
        int captureAttemptsFailed;
        int positionsWithoutCapture;
        int countGe2MenusSeen;
        int unscoredActMenus;
        int outOfWindowMenusSeen;
        int count1StopOnlyMenus;
        int count1NonStopMalformedMenus;
        int count0BlueMenus;
        int malformedStopMenus;
        int missingScores;
        int invalidRows;
        int skippedNonMatchingMenusTarget;
        int matchingMenusSeen;
        int policyStopMenus;
        int policyArgmaxMismatch;
        int deployedLabelMismatch;
        int invalidChoiceErrors;
        int missingAfterChoiceErrors;
        int forceUseFailures;
        int forceMenuMismatchErrors;
        int freeBlueActionRows;
        int freeBlueCheckErrors;

        void merge(Stats o) {
            positionsRequested += o.positionsRequested;
            rowsWritten += o.rowsWritten;
            stopRowsWritten += o.stopRowsWritten;
            actRowsWritten += o.actRowsWritten;
            attemptsTotal += o.attemptsTotal;
            captureAttemptsNoMatch += o.captureAttemptsNoMatch;
            captureAttemptsFreeBlueUnsafe += o.captureAttemptsFreeBlueUnsafe;
            captureAttemptsFailed += o.captureAttemptsFailed;
            positionsWithoutCapture += o.positionsWithoutCapture;
            countGe2MenusSeen += o.countGe2MenusSeen;
            unscoredActMenus += o.unscoredActMenus;
            outOfWindowMenusSeen += o.outOfWindowMenusSeen;
            count1StopOnlyMenus += o.count1StopOnlyMenus;
            count1NonStopMalformedMenus += o.count1NonStopMalformedMenus;
            count0BlueMenus += o.count0BlueMenus;
            malformedStopMenus += o.malformedStopMenus;
            missingScores += o.missingScores;
            invalidRows += o.invalidRows;
            skippedNonMatchingMenusTarget += o.skippedNonMatchingMenusTarget;
            matchingMenusSeen += o.matchingMenusSeen;
            policyStopMenus += o.policyStopMenus;
            policyArgmaxMismatch += o.policyArgmaxMismatch;
            deployedLabelMismatch += o.deployedLabelMismatch;
            invalidChoiceErrors += o.invalidChoiceErrors;
            missingAfterChoiceErrors += o.missingAfterChoiceErrors;
            forceUseFailures += o.forceUseFailures;
            forceMenuMismatchErrors += o.forceMenuMismatchErrors;
            freeBlueActionRows += o.freeBlueActionRows;
            freeBlueCheckErrors += o.freeBlueCheckErrors;
        }

        Map<String, Object> toMap() {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("positionsRequested", positionsRequested);
            m.put("rowsWritten", rowsWritten);
            m.put("stopRowsWritten", stopRowsWritten);
            m.put("actRowsWritten", actRowsWritten);
            m.put("attemptsTotal", attemptsTotal);
            m.put("captureAttemptsNoMatch", captureAttemptsNoMatch);
            m.put("captureAttemptsFreeBlueUnsafe", captureAttemptsFreeBlueUnsafe);
            m.put("captureAttemptsFailed", captureAttemptsFailed);
            m.put("positionsWithoutCapture", positionsWithoutCapture);
            m.put("countGe2MenusSeen", countGe2MenusSeen);
            m.put("unscoredActMenus", unscoredActMenus);
            m.put("outOfWindowMenusSeen", outOfWindowMenusSeen);
            m.put("count1StopOnlyMenus", count1StopOnlyMenus);
            m.put("count1NonStopMalformedMenus", count1NonStopMalformedMenus);
            m.put("count0BlueMenus", count0BlueMenus);
            m.put("malformedStopMenus", malformedStopMenus);
            m.put("missingScores", missingScores);
            m.put("invalidRows", invalidRows);
            m.put("skippedNonMatchingMenusTarget", skippedNonMatchingMenusTarget);
            m.put("matchingMenusSeen", matchingMenusSeen);
            m.put("policyStopMenus", policyStopMenus);
            m.put("policyArgmaxMismatch", policyArgmaxMismatch);
            m.put("deployedLabelMismatch", deployedLabelMismatch);
            m.put("invalidChoiceErrors", invalidChoiceErrors);
            m.put("missingAfterChoiceErrors", missingAfterChoiceErrors);
            m.put("forceUseFailures", forceUseFailures);
            m.put("forceMenuMismatchErrors", forceMenuMismatchErrors);
            m.put("freeBlueActionRows", freeBlueActionRows);
            m.put("freeBlueCheckErrors", freeBlueCheckErrors);
            return m;
        }
    }

    public record RejectedCapture(long positionKey, long gameKey, int attempt, String stratum, int turn, int seat,
                                  int count, int stopIndex, int bestActIndex, double gapCurrent,
                                  boolean labelStopCurrent, String reason, int failingWorld) {
    }

    public record Row(long positionKey, long gameKey, String stratum, String type, int turn, int seat, int count,
                      int[] menuIds, float[][] menuFeatures, float[] observation,
                      int stopIndex, double stopCurrentScore, double stopAlignedScore,
                      int bestActIndex, int bestActId, double bestActScore,
                      double gapCurrent, double gapAligned, boolean labelStopCurrent, boolean labelStopAligned,
                      int policyIndex, int policyId, int deployedIndex, int deployedId,
                      boolean deployedIsStop, boolean freeBlueActionEmpty, float[] candidateScores,
                      double[] stopWorlds, double[] actWorlds, double[] stopRoundWorlds, double[] actRoundWorlds,
                      long[] worldSeeds) {
    }

    static final class Capture {
        long positionKey;
        long gameKey;
        String stratum;
        int turn;
        int seat;
        int count;
        int[] menuIds;
        float[][] menuFeatures;
        float[] observation;
        int stopIndex;
        double stopCurrentScore;
        double stopAlignedScore;
        int bestActIndex;
        int bestActId;
        double bestActScore;
        double gapCurrent;
        double gapAligned;
        boolean labelStopCurrent;
        boolean labelStopAligned;
        float[] candidateScores;
        int policyIndex;
        int policyId;
        int deployedIndex;
        int deployedId;
        boolean deployedIsStop;
        boolean freeBlueActionEmpty = true;
        int attempt;
        String capturedUuid;
        MarsGame snapshot;
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final OnePlySearch search;
        final java.util.function.BooleanSupplier inSearch;
        final long seed;
        final int attempt;
        final int targetPositions;
        final boolean wantStop;
        final String stratum;
        final Random reservoirRng;
        final Stats stats = new Stats();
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
        MarsGame pendingSnapshot;
        long matchCount;
        Capture bestCapture;

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch,
             long seed, int attempt, boolean wantStop) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.seed = seed;
            this.attempt = attempt;
            this.wantStop = wantStop;
            this.stratum = wantStop ? "STOP" : "ACT";
            this.targetPositions = wantStop ? 1200 : 400;
            this.reservoirRng = new Random(seed * 1_000_003L + attempt * 31L + 17L);
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                return -1;
            }
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                throw new IllegalStateException("bluestoproundlabel: missing afterChoice before next decision");
            }
            int count = decision.candidates().size();
            if (count == 0) {
                stats.count0BlueMenus++;
                throw new IllegalStateException("bluestoproundlabel: empty blue menu (count==0)");
            }
            if (count == 1) {
                int onlyId = decision.candidates().get(0).id();
                if (onlyId == STOP_ID) {
                    stats.count1StopOnlyMenus++;
                    return -1;
                }
                stats.count1NonStopMalformedMenus++;
                throw new IllegalStateException("bluestoproundlabel: count==1 blue menu is not STOP-only: " + onlyId);
            }
            int stopCount = 0;
            int stopIndex = -1;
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
                    throw new IllegalStateException("bluestoproundlabel: candidate feature width invalid");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestoproundlabel: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
            }
            if (stopCount != 1) {
                stats.malformedStopMenus++;
                throw new IllegalStateException("bluestoproundlabel: count>=2 blue menu has " + stopCount + " STOP");
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != OBS_SIZE) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestoproundlabel: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: non-finite observation");
                }
            }
            int turn = game.getTurns();
            int seat = RelabelGreedy.seatOf(player);
            if (turn < 0 || seat < 0 || seat > 1) {
                stats.invalidRows++;
                throw new IllegalStateException("bluestoproundlabel: invalid turn/seat " + turn + "/" + seat);
            }
            if (turn < MIN_TURN || turn > MAX_TURN) {
                stats.outOfWindowMenusSeen++;
                return -1;
            }
            stats.countGe2MenusSeen++;
            boolean strong = player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent();
            int pidx = policy.choose(decision, strong);
            if (pidx < 0 || pidx >= count) {
                stats.invalidChoiceErrors++;
                throw new IllegalStateException("bluestoproundlabel: policy index " + pidx + " out of range");
            }
            int policyId = ids[pidx];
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
            pendingSnapshot = new MarsGame(game);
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
            try {
                if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                    stats.missingAfterChoiceErrors++;
                    throw new IllegalStateException("bluestoproundlabel: afterChoice for different decision");
                }
                int count = pendingCount;
                int[] idsNow = new int[count];
                for (int i = 0; i < count; i++) {
                    Candidate c = decision.candidates().get(i);
                    idsNow[i] = c.id();
                    float[] f = c.features();
                    if (f == null || f.length != CAND_WIDTH || !Arrays.equals(f, pendingFeatures[i])) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestoproundlabel: candidate menu changed before afterChoice");
                    }
                }
                if (game.getTurns() != pendingTurn || RelabelGreedy.seatOf(player) != pendingSeat
                        || !Arrays.equals(idsNow, pendingIds)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: pre-action identity mismatch");
                }
                float[] obsNow = decision.observation();
                if (obsNow == null || obsNow.length != OBS_SIZE || !Arrays.equals(obsNow, pendingObs)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: observation changed before afterChoice");
                }
                if (index < 0 || index >= count) {
                    stats.invalidChoiceErrors++;
                    throw new IllegalStateException("bluestoproundlabel: deployed index " + index + " out of range");
                }
                int deployedId = decision.candidates().get(index).id();
                if (deployedId != pendingIds[index]) {
                    stats.invalidChoiceErrors++;
                    throw new IllegalStateException("bluestoproundlabel: deployed id mismatch");
                }
                float[] scores = SearchScores.peek(decision);
                if (scores == null || scores.length != count) {
                    stats.missingScores++;
                    throw new IllegalStateException("bluestoproundlabel: SearchScores.peek missing/length mismatch");
                }
                for (float s : scores) {
                    if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                        stats.invalidRows++;
                        throw new IllegalStateException("bluestoproundlabel: invalid candidate score " + s);
                    }
                }
                float stopCurrentFloat = scores[pendingStopIndex];
                if (!Float.isFinite(stopCurrentFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: non-finite current STOP score");
                }
                float stopMatchedFloat = search.diagnosticMatchedStopScore(game, player, pendingObs);
                if (!Float.isFinite(stopMatchedFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: non-finite matched STOP score");
                }
                if (stopCurrentFloat != stopMatchedFloat) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: candidate score STOP != current-path matched STOP");
                }
                float stopAlignedFloat = search.diagnosticRefreshAlignedStopScore(game, player);
                if (!Float.isFinite(stopAlignedFloat)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("bluestoproundlabel: non-finite refresh-aligned STOP score");
                }
                int bestActIndex = -1;
                float bestActScoreF = Float.NEGATIVE_INFINITY;
                for (int i = 0; i < count; i++) {
                    if (pendingIds[i] != STOP_ID && scores[i] > bestActScoreF) {
                        bestActScoreF = scores[i];
                        bestActIndex = i;
                    }
                }
                if (bestActIndex < 0 || !Float.isFinite(bestActScoreF)) {
                    stats.unscoredActMenus++;
                    return;
                }
                double stopCurrent = (double) stopCurrentFloat;
                double stopAligned = (double) stopAlignedFloat;
                double bestActScore = (double) bestActScoreF;
                double gapCurrent = bestActScore - stopCurrent;
                double gapAligned = bestActScore - stopAligned;
                boolean labelStopCurrent = gapCurrent < 0.0;
                boolean labelStopAligned = gapAligned < 0.0;
                boolean deployedIsStop = deployedId == STOP_ID;
                if (pendingPolicyId == STOP_ID) {
                    stats.policyStopMenus++;
                }
                if (labelStopCurrent != wantStop) {
                    stats.skippedNonMatchingMenusTarget++;
                    return;
                }
                stats.matchingMenusSeen++;
                matchCount++;
                int draw = reservoirRng.nextInt((int) matchCount);
                if (draw == 0) {
                    Capture c = new Capture();
                    c.positionKey = seed;
                    c.gameKey = seed * 1_000_003L + attempt;
                    c.stratum = stratum;
                    c.turn = pendingTurn;
                    c.seat = pendingSeat;
                    c.count = pendingCount;
                    c.menuIds = pendingIds.clone();
                    c.menuFeatures = pendingFeatures;
                    c.observation = pendingObs;
                    c.stopIndex = pendingStopIndex;
                    c.stopCurrentScore = stopCurrent;
                    c.stopAlignedScore = stopAligned;
                    c.bestActIndex = bestActIndex;
                    c.bestActId = pendingIds[bestActIndex];
                    c.bestActScore = bestActScore;
                    c.gapCurrent = gapCurrent;
                    c.gapAligned = gapAligned;
                    c.labelStopCurrent = labelStopCurrent;
                    c.labelStopAligned = labelStopAligned;
                    c.candidateScores = scores.clone();
                    c.policyIndex = pendingPolicyIndex;
                    c.policyId = pendingPolicyId;
                    c.deployedIndex = index;
                    c.deployedId = deployedId;
                    c.deployedIsStop = deployedIsStop;
                    c.attempt = attempt;
                    c.capturedUuid = pendingUuid;
                    c.snapshot = pendingSnapshot;
                    bestCapture = c;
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
            pendingSnapshot = null;
        }

        void finish() {
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                clearPending();
                throw new IllegalStateException("bluestoproundlabel: counted decision never reached afterChoice");
            }
        }
    }

    static final class Force implements DecisionProbe.Hook {
        final int forcedId;
        final String uuid;
        final int turn;
        final int seat;
        final int[] menuIds;
        final java.util.function.BooleanSupplier inSearch;
        boolean used;
        int uses;
        int menuMismatchErrors;
        int missingCandidateErrors;

        Force(int forcedId, String uuid, int turn, int seat, int[] menuIds,
              java.util.function.BooleanSupplier inSearch) {
            this.forcedId = forcedId;
            this.uuid = uuid;
            this.turn = turn;
            this.seat = seat;
            this.menuIds = menuIds.clone();
            this.inSearch = inSearch;
        }

        private static Integer earlierStopId(DecisionType type) {
            return switch (type) {
                case UNMI_RT, STANDARD_ACTION -> UnmiRtDecisions.STOP; // both are 0
                case SELL_CARDS, SELL_CARDS_LAST_ROUND, BUILD_CARD, COLLECT_INCOME, MULLIGAN ->
                        CardFeatures.STOP_ID; // 65535
                default -> null;
            };
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (used || inSearch.getAsBoolean() || !player.getUuid().equals(uuid)) {
                return -1;
            }
            if (decision.type() != DecisionType.PERFORM_BLUE_ACTION) {
                Integer stopId = earlierStopId(decision.type());
                if (stopId == null) {
                    return -1;
                }
                int idx = -1;
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() == stopId) {
                        idx = i;
                        break;
                    }
                }
                if (idx < 0) {
                    missingCandidateErrors++;
                    throw new IllegalStateException("bluestoproundlabel: earlier " + decision.type()
                            + " menu lacks STOP id " + stopId + " (index=-1 is not allowed)");
                }
                return idx;
            }
            int count = decision.candidates().size();
            int[] ids = new int[count];
            for (int i = 0; i < count; i++) {
                ids[i] = decision.candidates().get(i).id();
            }
            if (game.getTurns() != turn || RelabelGreedy.seatOf(player) != seat || !Arrays.equals(ids, menuIds)) {
                menuMismatchErrors++;
                throw new IllegalStateException("bluestoproundlabel: forced menu identity mismatch (expected turn="
                        + turn + " seat=" + seat + " ids=" + Arrays.toString(menuIds) + ", got turn="
                        + game.getTurns() + " seat=" + RelabelGreedy.seatOf(player) + " ids="
                        + Arrays.toString(ids) + ")");
            }
            int idx = -1;
            for (int i = 0; i < count; i++) {
                if (ids[i] == forcedId) {
                    idx = i;
                    break;
                }
            }
            if (idx < 0) {
                missingCandidateErrors++;
                throw new IllegalStateException("bluestoproundlabel: forced id " + forcedId + " not in menu");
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

    private static final class PositionResult {
        final Stats stats = new Stats();
        final List<RejectedCapture> rejected = new ArrayList<>();
        Row row;
    }

    private static final class FreeBlueCheck {
        final boolean freeBlue;
        final int failingWorld;
        final RuntimeException error;

        FreeBlueCheck(boolean freeBlue, int failingWorld, RuntimeException error) {
            this.freeBlue = freeBlue;
            this.failingWorld = failingWorld;
            this.error = error;
        }

        static FreeBlueCheck safe() {
            return new FreeBlueCheck(false, -1, null);
        }

        static FreeBlueCheck free(int world) {
            return new FreeBlueCheck(true, world, null);
        }

        static FreeBlueCheck error(RuntimeException error) {
            return new FreeBlueCheck(false, -1, error);
        }
    }

    public Map<String, Object> run(Path out, int stopPositions, int actPositions, int worlds, long seed0,
                                   int minTurn, int maxTurn, int threads) throws Exception {
        if (stopPositions <= 0 || actPositions <= 0 || worlds <= 0 || threads <= 0 || seed0 <= 0) {
            throw new IllegalArgumentException("bluestoproundlabel: must have positive sizes/seed0/threads");
        }
        if (minTurn != MIN_TURN || maxTurn != MAX_TURN) {
            throw new IllegalArgumentException("bluestoproundlabel: locked minTurn=1 maxTurn=20, got "
                    + minTurn + "/" + maxTurn);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("bluestoproundlabel: --out must be non-empty");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestoproundlabel: output exists: " + out);
        }
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("bluestoproundlabel: tmp output exists: " + tmp);
        }
        int positions = stopPositions + actPositions;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<PositionResult>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < positions; i++) {
                final int index = i;
                final boolean wantStop = i < stopPositions;
                final long seed = seed0 + i + 1L;
                futures.add(pool.submit(() -> capturePosition(seed, index, wantStop, worlds, minTurn, maxTurn)));
            }
            Stats stopStats = new Stats();
            Stats actStats = new Stats();
            List<Row> rows = new ArrayList<>();
            List<RejectedCapture> rejects = new ArrayList<>();
            for (int i = 0; i < futures.size(); i++) {
                try {
                    PositionResult part = futures.get(i).get();
                    if (i < stopPositions) {
                        stopStats.merge(part.stats);
                    } else {
                        actStats.merge(part.stats);
                    }
                    rejects.addAll(part.rejected);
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
            rows.sort(Comparator.comparingLong(Row::positionKey));
            rejects.sort(Comparator.comparingLong(RejectedCapture::positionKey)
                    .thenComparingInt(RejectedCapture::attempt));
            Stats global = new Stats();
            global.merge(stopStats);
            global.merge(actStats);
            // Required counters are zero on a valid document; fail loud before writing.
            if (global.policyStopMenus > 0) {
                throw new IllegalStateException("bluestoproundlabel: premise violation policyStopMenus="
                        + global.policyStopMenus);
            }
            for (String key : List.of("malformedStopMenus", "missingScores", "invalidRows", "policyArgmaxMismatch",
                    "deployedLabelMismatch", "invalidChoiceErrors", "missingAfterChoiceErrors",
                    "forceUseFailures", "forceMenuMismatchErrors", "freeBlueActionRows", "freeBlueCheckErrors",
                    "count0BlueMenus", "count1NonStopMalformedMenus")) {
                if (counter(global, key) != 0) {
                    throw new IllegalStateException("bluestoproundlabel: required-zero counter " + key + "="
                            + counter(global, key));
                }
            }
            if (global.positionsWithoutCapture != 0) {
                throw new IllegalStateException("bluestoproundlabel: positionsWithoutCapture="
                        + global.positionsWithoutCapture);
            }
            if (global.rowsWritten != positions || global.stopRowsWritten != stopPositions
                    || global.actRowsWritten != actPositions) {
                throw new IllegalStateException("bluestoproundlabel: row counts mismatch rows=" + global.rowsWritten
                        + " stop=" + global.stopRowsWritten + " act=" + global.actRowsWritten);
            }
            if (global.attemptsTotal != global.positionsRequested + global.captureAttemptsFailed
                    || global.captureAttemptsFailed != global.captureAttemptsNoMatch
                    + global.captureAttemptsFreeBlueUnsafe
                    || global.captureAttemptsFreeBlueUnsafe != rejects.size()
                    || global.countGe2MenusSeen != global.unscoredActMenus
                    + global.skippedNonMatchingMenusTarget + global.matchingMenusSeen
                    || global.matchingMenusSeen < global.rowsWritten) {
                throw new IllegalStateException("bluestoproundlabel: counter identity violated: "
                        + global.toMap() + " rejects=" + rejects.size());
            }
            Map<String, Object> counters = global.toMap();
            Map<String, Object> byStratum = new LinkedHashMap<>();
            byStratum.put("STOP", stopStats.toMap());
            byStratum.put("ACT", actStats.toMap());
            counters.put("byStratum", byStratum);
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "bluestoproundlabel");
            doc.put("schema", "bluestoproundlabel_v1");
            doc.put("stopPositions", stopPositions);
            doc.put("actPositions", actPositions);
            doc.put("positions", positions);
            doc.put("worlds", worlds);
            doc.put("seed0", seed0);
            doc.put("minTurn", minTurn);
            doc.put("maxTurn", maxTurn);
            doc.put("threads", threads);
            doc.put("estimand", ESTIMAND);
            doc.put("counters", counters);
            doc.put("rejectedCaptures", rejects);
            doc.put("rows", rows);
            if (out.toAbsolutePath().getParent() != null) {
                Files.createDirectories(out.toAbsolutePath().getParent());
            }
            try {
                new ObjectMapper().writeValue(tmp.toFile(), doc);
                Files.move(tmp, out, StandardCopyOption.ATOMIC_MOVE);
            } finally {
                Files.deleteIfExists(tmp);
            }
            System.out.println("[BLUESTOP-ROUNDLABEL] mode=bluestoproundlabel positions=" + positions
                    + " stopPositions=" + stopPositions + " actPositions=" + actPositions
                    + " worlds=" + worlds + " seed0=" + seed0 + " minTurn=" + minTurn
                    + " maxTurn=" + maxTurn + " threads=" + threads
                    + " rowsWritten=" + global.rowsWritten
                    + " stopRowsWritten=" + global.stopRowsWritten
                    + " actRowsWritten=" + global.actRowsWritten
                    + " attemptsTotal=" + global.attemptsTotal
                    + " captureAttemptsNoMatch=" + global.captureAttemptsNoMatch
                    + " captureAttemptsFreeBlueUnsafe=" + global.captureAttemptsFreeBlueUnsafe
                    + " captureAttemptsFailed=" + global.captureAttemptsFailed
                    + " positionsWithoutCapture=" + global.positionsWithoutCapture
                    + " countGe2MenusSeen=" + global.countGe2MenusSeen
                    + " unscoredActMenus=" + global.unscoredActMenus
                    + " outOfWindowMenusSeen=" + global.outOfWindowMenusSeen
                    + " count1StopOnlyMenus=" + global.count1StopOnlyMenus
                    + " count1NonStopMalformedMenus=" + global.count1NonStopMalformedMenus
                    + " count0BlueMenus=" + global.count0BlueMenus
                    + " malformedStopMenus=" + global.malformedStopMenus
                    + " missingScores=" + global.missingScores
                    + " invalidRows=" + global.invalidRows
                    + " skippedNonMatchingMenusTarget=" + global.skippedNonMatchingMenusTarget
                    + " matchingMenusSeen=" + global.matchingMenusSeen
                    + " policyStopMenus=" + global.policyStopMenus
                    + " policyArgmaxMismatch=" + global.policyArgmaxMismatch
                    + " deployedLabelMismatch=" + global.deployedLabelMismatch
                    + " invalidChoiceErrors=" + global.invalidChoiceErrors
                    + " missingAfterChoiceErrors=" + global.missingAfterChoiceErrors
                    + " forceUseFailures=" + global.forceUseFailures
                    + " forceMenuMismatchErrors=" + global.forceMenuMismatchErrors
                    + " freeBlueActionRows=" + global.freeBlueActionRows
                    + " freeBlueCheckErrors=" + global.freeBlueCheckErrors);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    private static int counter(Stats s, String key) {
        return switch (key) {
            case "malformedStopMenus" -> s.malformedStopMenus;
            case "missingScores" -> s.missingScores;
            case "invalidRows" -> s.invalidRows;
            case "policyArgmaxMismatch" -> s.policyArgmaxMismatch;
            case "deployedLabelMismatch" -> s.deployedLabelMismatch;
            case "invalidChoiceErrors" -> s.invalidChoiceErrors;
            case "missingAfterChoiceErrors" -> s.missingAfterChoiceErrors;
            case "forceUseFailures" -> s.forceUseFailures;
            case "forceMenuMismatchErrors" -> s.forceMenuMismatchErrors;
            case "freeBlueActionRows" -> s.freeBlueActionRows;
            case "freeBlueCheckErrors" -> s.freeBlueCheckErrors;
            case "count0BlueMenus" -> s.count0BlueMenus;
            case "count1NonStopMalformedMenus" -> s.count1NonStopMalformedMenus;
            default -> throw new IllegalArgumentException("unknown counter " + key);
        };
    }

    private PositionResult capturePosition(long seed, int positionIndex, boolean wantStop, int worlds,
                                           int minTurn, int maxTurn) throws Exception {
        PositionResult result = new PositionResult();
        result.stats.positionsRequested = 1;
        long positionKey = seed;
        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            result.stats.attemptsTotal++;
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            Hook hook = new Hook(neuralPolicy, search, search::isBusy, seed, attempt, wantStop);
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                MarsGame game = newGame();
                simulation.processSimulation(game);
                hook.finish();
            } finally {
                DecisionProbe.set(previous);
                ScopedRandom.pop(captureRng);
            }
            result.stats.merge(hook.stats);
            Capture c = hook.bestCapture;
            if (c == null) {
                result.stats.captureAttemptsNoMatch++;
                result.stats.captureAttemptsFailed++;
                continue;
            }
            FreeBlueCheck check = freeBlueActionSafe(c.snapshot, c.capturedUuid, seed, attempt, worlds);
            if (check.error != null) {
                result.stats.freeBlueCheckErrors++;
                throw new IllegalStateException("bluestoproundlabel: free-blue safety check unexpected exception", check.error);
            }
            if (check.freeBlue) {
                result.stats.captureAttemptsFreeBlueUnsafe++;
                result.stats.captureAttemptsFailed++;
                result.rejected.add(new RejectedCapture(c.positionKey, c.gameKey, attempt, c.stratum, c.turn,
                        c.seat, c.count, c.stopIndex, c.bestActIndex, c.gapCurrent, c.labelStopCurrent,
                        "free_blue_unsafe", check.failingWorld));
                continue;
            }
            // uuid is stored on the capture (pre-action player uuid).
            String uuid = c.capturedUuid;
            c.positionKey = positionKey;
            c.gameKey = seed * 1_000_003L + attempt;
            double[] stopWorlds = new double[worlds];
            double[] actWorlds = new double[worlds];
            double[] stopRoundWorlds = new double[worlds];
            double[] actRoundWorlds = new double[worlds];
            long[] worldSeeds = new long[worlds];
            for (int w = 0; w < worlds; w++) {
                long worldSeed = 7919L * positionKey + attempt + w;
                worldSeeds[w] = worldSeed;
                Force stopForce = new Force(STOP_ID, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double stopMargin = playOut(new MarsGame(c.snapshot), uuid, stopForce, worldSeed, true);
                verifyForce(stopForce, "stop", result.stats, positionKey, w);
                Force actForce = new Force(c.bestActId, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double actMargin = playOut(new MarsGame(c.snapshot), uuid, actForce, worldSeed, true);
                verifyForce(actForce, "act", result.stats, positionKey, w);
                Force stopRoundForce = new Force(STOP_ID, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double stopRoundMargin = playOutRoundEnd(new MarsGame(c.snapshot), uuid, stopRoundForce,
                        worldSeed, true, c.turn);
                verifyForce(stopRoundForce, "stop_round", result.stats, positionKey, w);
                Force actRoundForce = new Force(c.bestActId, uuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double actRoundMargin = playOutRoundEnd(new MarsGame(c.snapshot), uuid, actRoundForce,
                        worldSeed, true, c.turn);
                verifyForce(actRoundForce, "act_round", result.stats, positionKey, w);
                stopWorlds[w] = stopMargin;
                actWorlds[w] = actMargin;
                stopRoundWorlds[w] = stopRoundMargin;
                actRoundWorlds[w] = actRoundMargin;
            }
            Row row = new Row(c.positionKey, c.gameKey, c.stratum, TYPE, c.turn, c.seat, c.count, c.menuIds,
                    c.menuFeatures, c.observation, c.stopIndex, c.stopCurrentScore, c.stopAlignedScore,
                    c.bestActIndex, c.bestActId, c.bestActScore, c.gapCurrent, c.gapAligned,
                    c.labelStopCurrent, c.labelStopAligned,
                    c.policyIndex, c.policyId, c.deployedIndex, c.deployedId, c.deployedIsStop,
                    c.freeBlueActionEmpty, c.candidateScores, stopWorlds, actWorlds,
                    stopRoundWorlds, actRoundWorlds, worldSeeds);
            result.row = row;
            result.stats.rowsWritten = 1;
            if (c.labelStopCurrent) {
                result.stats.stopRowsWritten = 1;
            } else {
                result.stats.actRowsWritten = 1;
            }
            return result;
        }
        result.stats.positionsWithoutCapture = 1;
        return result;
    }

    private FreeBlueCheck freeBlueActionSafe(MarsGame snapshot, String uuid, long seed, int attempt, int worlds) {
        for (int w = 0; w < worlds; w++) {
            long worldSeed = 7919L * seed + attempt + w;
            try {
                MarsGame check = new MarsGame(snapshot);
                Determinizer.shuffle(check, uuid, worldSeed);
                Player player = check.getPlayerByUuid(uuid);
                if (player == null) {
                    return FreeBlueCheck.error(new IllegalStateException("free-blue check player missing"));
                }
                if (guaranteedActions.freeBlueAction(check, player).isPresent()) {
                    return FreeBlueCheck.free(w);
                }
            } catch (RuntimeException error) {
                return FreeBlueCheck.error(error);
            }
        }
        return FreeBlueCheck.safe();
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

    /**
     * Plays the forced action and stops at the next round boundary (turns > captureTurn) or GAME_END, returning the
     * player's win-point margin at that non-terminal boundary. This is a lower-variance label probe, not a live change.
     */
    private double playOutRoundEnd(MarsGame sim, String uuid, Force force, long seed, boolean shuffle,
                                   int captureTurn) {
        Random rng = ScopedRandom.push(new Random(seed ^ PLAYOUT_SALT));
        DecisionProbe.Hook previous = DecisionProbe.current();
        try {
            if (shuffle) {
                Determinizer.shuffle(sim, uuid, seed);
            }
            DecisionProbe.set(force);
            try {
                simulation.processSimulation(sim, g -> {
                    if (g.getTurns() > captureTurn || g.getStateType() == StateType.GAME_END) {
                        throw new RoundBoundary();
                    }
                });
            } catch (RoundBoundary reached) {
                // expected control-flow exit at the next round boundary or game end
            }
        } finally {
            DecisionProbe.set(previous);
            ScopedRandom.pop(rng);
        }
        Player me = sim.getPlayerByUuid(uuid);
        Player other = sim.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(uuid)).findFirst().orElseThrow();
        return winPointsService.countWinPoints(me, sim) - winPointsService.countWinPoints(other, sim);
    }

    private static final class RoundBoundary extends RuntimeException {
    }

    private static void verifyForce(Force force, String arm, Stats stats, long positionKey, int world) {
        if (force.menuMismatchErrors > 0) {
            stats.forceMenuMismatchErrors += force.menuMismatchErrors;
            throw new IllegalStateException("bluestoproundlabel: " + arm + " menu identity mismatch at "
                    + positionKey + " world=" + world);
        }
        if (force.missingCandidateErrors > 0) {
            stats.forceUseFailures += force.missingCandidateErrors;
            throw new IllegalStateException("bluestoproundlabel: " + arm + " missing forced candidate at "
                    + positionKey + " world=" + world);
        }
        if (force.uses != 1) {
            stats.forceUseFailures++;
            throw new IllegalStateException("bluestoproundlabel: " + arm + " Force.uses=" + force.uses
                    + " (must be 1) at " + positionKey + " world=" + world);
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
