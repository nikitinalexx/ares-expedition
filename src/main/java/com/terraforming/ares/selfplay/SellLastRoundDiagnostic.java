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
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.SearchScores;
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
 * Read-only live mandatory-sale diagnostic for SELL_CARDS_LAST_ROUND (STOP absent, count>=2). Captures one live
 * non-search menu per game position by reservoir over turns [minTurn,maxTurn], records the live deployed card and a
 * selected distinct alternative (search second-ranked by default, or worst/median by score), then plays K paired
 * determinized worlds forcing each card and asserting exact menu identity/Force.uses==1. Never changes live choices,
 * logs, models or bundles.
 */
@Component
@RequiredArgsConstructor
public class SellLastRoundDiagnostic {

    static final int STOP_ID = com.terraforming.ares.services.agent.CardFeatures.STOP_ID;
    static final int OBS_SIZE = ObservationBuilder.size();
    static final int CAND_WIDTH = HandCardDecisions.SELL_FEATURES;
    static final long PLAYOUT_SALT = 0x5EEDF00DC0FFEEL;
    static final int MAX_ATTEMPTS = 10;
    static final String TYPE = DecisionType.SELL_CARDS_LAST_ROUND.name();
    static final String ESTIMAND = "E[deployedWorld - altWorld | live mandatory SELL_CARDS_LAST_ROUND count>=2 STOP-absent menus, "
            + "replay-safe across all K determinized worlds, captured under one-row-per-game reservoir sampling over turns minTurn..maxTurn]";

    static long worldSeed(long positionKey, int attempt, int world) {
        return 7919L * positionKey + attempt + world;
    }

    /**
     * Picks the distinct alternative for the selected mode. "second" and "worst" preserve the historical first-index
     * tie-break (strict max/min); "median" sorts eligible distinct alternatives by (score, index) and takes the lower
     * median at position (m-1)/2. Returns -1 if no finite distinct alternative exists.
     */
    static int selectAltIndex(double[] candidateScores, int[] menuIds, int deployedIndex, String altChoice) {
        List<Integer> eligible = new ArrayList<>();
        for (int i = 0; i < candidateScores.length; i++) {
            if (i == deployedIndex || menuIds[i] == menuIds[deployedIndex]
                    || !Double.isFinite(candidateScores[i])) {
                continue;
            }
            eligible.add(i);
        }
        if (eligible.isEmpty()) {
            return -1;
        }
        switch (altChoice) {
            case "second": {
                int best = eligible.get(0);
                for (int i : eligible) {
                    if (candidateScores[i] > candidateScores[best]) {
                        best = i;
                    }
                }
                return best;
            }
            case "worst": {
                int worst = eligible.get(0);
                for (int i : eligible) {
                    if (candidateScores[i] < candidateScores[worst]) {
                        worst = i;
                    }
                }
                return worst;
            }
            case "median": {
                eligible.sort(Comparator.comparingDouble((Integer i) -> candidateScores[i])
                        .thenComparingInt(i -> i));
                return eligible.get((eligible.size() - 1) / 2);
            }
            default:
                throw new IllegalArgumentException("selllast: unknown altChoice " + altChoice);
        }
    }

    static final List<String> COUNTER_KEYS = List.of(
            "positionsRequested", "rowsWritten", "attemptsTotal", "captureAttemptsNoMatch", "captureAttemptsFailed",
            "positionsWithoutCapture", "saleMenusSeen", "outOfWindowMenusSeen", "emptyMenus", "singleCandidateMenus",
            "stopPresentMenus", "eligibleMenusSeen", "matchingMenusSeen", "noAlternativeMenus",
            "deployedNotTopMenus", "malformedMenus", "missingScores", "invalidRows", "invalidChoiceErrors",
            "missingAfterChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors");

    static final class Stats {
        int positionsRequested;
        int rowsWritten;
        int attemptsTotal;
        int captureAttemptsNoMatch;
        int captureAttemptsFailed;
        int positionsWithoutCapture;
        int saleMenusSeen;
        int outOfWindowMenusSeen;
        int emptyMenus;
        int singleCandidateMenus;
        int stopPresentMenus;
        int eligibleMenusSeen;
        int matchingMenusSeen;
        int noAlternativeMenus;
        int deployedNotTopMenus;
        int malformedMenus;
        int missingScores;
        int invalidRows;
        int invalidChoiceErrors;
        int missingAfterChoiceErrors;
        int forceUseFailures;
        int forceMenuMismatchErrors;

        void merge(Stats o) {
            positionsRequested += o.positionsRequested;
            rowsWritten += o.rowsWritten;
            attemptsTotal += o.attemptsTotal;
            captureAttemptsNoMatch += o.captureAttemptsNoMatch;
            captureAttemptsFailed += o.captureAttemptsFailed;
            positionsWithoutCapture += o.positionsWithoutCapture;
            saleMenusSeen += o.saleMenusSeen;
            outOfWindowMenusSeen += o.outOfWindowMenusSeen;
            emptyMenus += o.emptyMenus;
            singleCandidateMenus += o.singleCandidateMenus;
            stopPresentMenus += o.stopPresentMenus;
            eligibleMenusSeen += o.eligibleMenusSeen;
            matchingMenusSeen += o.matchingMenusSeen;
            noAlternativeMenus += o.noAlternativeMenus;
            deployedNotTopMenus += o.deployedNotTopMenus;
            malformedMenus += o.malformedMenus;
            missingScores += o.missingScores;
            invalidRows += o.invalidRows;
            invalidChoiceErrors += o.invalidChoiceErrors;
            missingAfterChoiceErrors += o.missingAfterChoiceErrors;
            forceUseFailures += o.forceUseFailures;
            forceMenuMismatchErrors += o.forceMenuMismatchErrors;
        }

        Map<String, Object> toMap() {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("positionsRequested", positionsRequested);
            m.put("rowsWritten", rowsWritten);
            m.put("attemptsTotal", attemptsTotal);
            m.put("captureAttemptsNoMatch", captureAttemptsNoMatch);
            m.put("captureAttemptsFailed", captureAttemptsFailed);
            m.put("positionsWithoutCapture", positionsWithoutCapture);
            m.put("saleMenusSeen", saleMenusSeen);
            m.put("outOfWindowMenusSeen", outOfWindowMenusSeen);
            m.put("emptyMenus", emptyMenus);
            m.put("singleCandidateMenus", singleCandidateMenus);
            m.put("stopPresentMenus", stopPresentMenus);
            m.put("eligibleMenusSeen", eligibleMenusSeen);
            m.put("matchingMenusSeen", matchingMenusSeen);
            m.put("noAlternativeMenus", noAlternativeMenus);
            m.put("deployedNotTopMenus", deployedNotTopMenus);
            m.put("malformedMenus", malformedMenus);
            m.put("missingScores", missingScores);
            m.put("invalidRows", invalidRows);
            m.put("invalidChoiceErrors", invalidChoiceErrors);
            m.put("missingAfterChoiceErrors", missingAfterChoiceErrors);
            m.put("forceUseFailures", forceUseFailures);
            m.put("forceMenuMismatchErrors", forceMenuMismatchErrors);
            return m;
        }
    }

    public record Row(long positionKey, long gameKey, String type, int turn, int seat, int count,
                      int[] menuIds, float[][] menuFeatures, float[] observation,
                      int deployedIndex, int deployedId, double deployedScore,
                      int altIndex, int altId, double altScore, double gapMilli, boolean deployedWasTop,
                      double[] candidateScores, double[] deployedWorlds, double[] altWorlds, long[] worldSeeds) {
    }

    static final class Capture {
        long positionKey;
        long gameKey;
        int turn;
        int seat;
        int count;
        int[] menuIds;
        float[][] menuFeatures;
        float[] observation;
        int deployedIndex;
        int deployedId;
        double deployedScore;
        int altIndex;
        int altId;
        double altScore;
        double gapMilli;
        boolean deployedWasTop;
        double[] candidateScores;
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
        final int minTurn;
        final int maxTurn;
        final String altChoice;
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
        MarsGame pendingSnapshot;
        long matchCount;
        Capture bestCapture;

        Hook(NeuralPolicy policy, OnePlySearch search, java.util.function.BooleanSupplier inSearch,
             long seed, int attempt, int minTurn, int maxTurn, String altChoice) {
            this.policy = policy;
            this.search = search;
            this.inSearch = inSearch;
            this.seed = seed;
            this.attempt = attempt;
            this.minTurn = minTurn;
            this.maxTurn = maxTurn;
            this.altChoice = altChoice;
            this.reservoirRng = new Random(seed * 1_000_003L + attempt * 31L + 17L);
        }

        private static boolean hasStop(Decision decision) {
            for (Candidate c : decision.candidates()) {
                if (c.id() == STOP_ID) {
                    return true;
                }
            }
            return false;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.SELL_CARDS_LAST_ROUND) {
                return -1;
            }
            if (pending != null) {
                stats.missingAfterChoiceErrors++;
                throw new IllegalStateException("selllast: missing afterChoice before next decision");
            }
            stats.saleMenusSeen++;
            int count = decision.candidates().size();
            int turn = game.getTurns();
            int seat = RelabelGreedy.seatOf(player);
            if (turn < minTurn || turn > maxTurn) {
                stats.outOfWindowMenusSeen++;
                return -1;
            }
            if (count == 0) {
                stats.emptyMenus++;
                return -1;
            }
            if (count == 1) {
                stats.singleCandidateMenus++;
                return -1;
            }
            if (hasStop(decision)) {
                stats.stopPresentMenus++;
                return -1;
            }
            stats.eligibleMenusSeen++;
            if (turn < 0 || seat < 0 || seat > 1) {
                stats.invalidRows++;
                throw new IllegalStateException("selllast: invalid turn/seat " + turn + "/" + seat);
            }
            int[] ids = new int[count];
            float[][] feats = new float[count][];
            for (int i = 0; i < count; i++) {
                Candidate c = decision.candidates().get(i);
                ids[i] = c.id();
                float[] f = c.features();
                if (f == null || f.length != CAND_WIDTH) {
                    stats.malformedMenus++;
                    throw new IllegalStateException("selllast: candidate feature width invalid for sale menu");
                }
                for (float x : f) {
                    if (!Float.isFinite(x)) {
                        stats.malformedMenus++;
                        throw new IllegalStateException("selllast: non-finite candidate feature");
                    }
                }
                feats[i] = f.clone();
            }
            float[] obs = decision.observation();
            if (obs == null || obs.length != OBS_SIZE) {
                stats.malformedMenus++;
                throw new IllegalStateException("selllast: bad observation length");
            }
            for (float x : obs) {
                if (!Float.isFinite(x)) {
                    stats.malformedMenus++;
                    throw new IllegalStateException("selllast: non-finite observation");
                }
            }
            pending = decision;
            pendingUuid = player.getUuid();
            pendingTurn = turn;
            pendingSeat = seat;
            pendingCount = count;
            pendingIds = ids;
            pendingFeatures = feats;
            pendingObs = obs.clone();
            pendingSnapshot = new MarsGame(game);
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean() || decision.type() != DecisionType.SELL_CARDS_LAST_ROUND) {
                return;
            }
            if (pending == null) {
                return;
            }
            try {
                if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("selllast: afterChoice for different decision");
                }
                int count = pendingCount;
                int[] idsNow = new int[count];
                for (int i = 0; i < count; i++) {
                    Candidate c = decision.candidates().get(i);
                    idsNow[i] = c.id();
                    float[] f = c.features();
                    if (f == null || f.length != CAND_WIDTH || !Arrays.equals(f, pendingFeatures[i])) {
                        stats.malformedMenus++;
                        throw new IllegalStateException("selllast: candidate menu changed before afterChoice");
                    }
                }
                if (game.getTurns() != pendingTurn || RelabelGreedy.seatOf(player) != pendingSeat
                        || !Arrays.equals(idsNow, pendingIds)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("selllast: pre-action identity mismatch");
                }
                float[] obsNow = decision.observation();
                if (obsNow == null || obsNow.length != OBS_SIZE || !Arrays.equals(obsNow, pendingObs)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("selllast: observation changed before afterChoice");
                }
                if (index < 0 || index >= count) {
                    stats.invalidChoiceErrors++;
                    throw new IllegalStateException("selllast: deployed index " + index + " out of range");
                }
                int deployedId = pendingIds[index];
                if (deployedId == STOP_ID) {
                    stats.invalidChoiceErrors++;
                    throw new IllegalStateException("selllast: deployed STOP on STOP-absent menu");
                }
                float[] scores = SearchScores.peek(decision);
                if (scores == null || scores.length != count) {
                    stats.missingScores++;
                    throw new IllegalStateException("selllast: SearchScores.peek missing/length mismatch");
                }
                double[] candidateScores = new double[count];
                for (int i = 0; i < count; i++) {
                    float s = scores[i];
                    if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                        stats.invalidRows++;
                        throw new IllegalStateException("selllast: invalid candidate score " + s);
                    }
                    candidateScores[i] = (double) s;
                }
                double deployedScore = (double) scores[index];
                if (!Double.isFinite(deployedScore)) {
                    stats.invalidRows++;
                    throw new IllegalStateException("selllast: non-finite deployed score");
                }
                int altIndex = selectAltIndex(candidateScores, pendingIds, index, altChoice);
                if (altIndex < 0) {
                    stats.noAlternativeMenus++;
                    return;
                }
                double altScore = candidateScores[altIndex];
                double maxScore = Double.NEGATIVE_INFINITY;
                for (double s : candidateScores) {
                    if (Double.isFinite(s) && s > maxScore) {
                        maxScore = s;
                    }
                }
                boolean deployedWasTop = deployedScore >= maxScore;
                if (!deployedWasTop) {
                    stats.deployedNotTopMenus++;
                }
                double gapMilli = deployedScore - altScore;
                stats.matchingMenusSeen++;
                matchCount++;
                int draw = reservoirRng.nextInt((int) matchCount);
                if (draw == 0) {
                    Capture c = new Capture();
                    c.positionKey = seed;
                    c.gameKey = seed * 1_000_003L + attempt;
                    c.turn = pendingTurn;
                    c.seat = pendingSeat;
                    c.count = pendingCount;
                    c.menuIds = pendingIds.clone();
                    c.menuFeatures = pendingFeatures;
                    c.observation = pendingObs;
                    c.deployedIndex = index;
                    c.deployedId = deployedId;
                    c.deployedScore = deployedScore;
                    c.altIndex = altIndex;
                    c.altId = pendingIds[altIndex];
                    c.altScore = altScore;
                    c.gapMilli = gapMilli;
                    c.deployedWasTop = deployedWasTop;
                    c.candidateScores = candidateScores;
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
                throw new IllegalStateException("selllast: counted decision never reached afterChoice");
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

        int[] sortedIds(Decision decision) {
            int count = decision.candidates().size();
            int[] ids = new int[count];
            for (int i = 0; i < count; i++) {
                ids[i] = decision.candidates().get(i).id();
            }
            Arrays.sort(ids);
            return ids;
        }

        private static Map<Integer, Integer> counts(int[] ids) {
            Map<Integer, Integer> out = new LinkedHashMap<>();
            for (int id : ids) {
                out.merge(id, 1, Integer::sum);
            }
            return out;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (used || inSearch.getAsBoolean() || !player.getUuid().equals(uuid)) {
                return -1;
            }
            if (decision.type() != DecisionType.SELL_CARDS_LAST_ROUND) {
                return -1;
            }
            if (game.getTurns() != turn || RelabelGreedy.seatOf(player) != seat) {
                menuMismatchErrors++;
                throw new IllegalStateException("selllast: forced sale turn/seat mismatch (expected turn="
                        + turn + " seat=" + seat + ", got turn=" + game.getTurns() + " seat="
                        + RelabelGreedy.seatOf(player) + ")");
            }
            int count = decision.candidates().size();
            int[] ids = new int[count];
            for (int i = 0; i < count; i++) {
                ids[i] = decision.candidates().get(i).id();
            }
            int[] sortedCurrent = Arrays.copyOf(ids, ids.length);
            Arrays.sort(sortedCurrent);
            int[] sortedExpected = Arrays.copyOf(menuIds, menuIds.length);
            Arrays.sort(sortedExpected);
            if (!Arrays.equals(sortedCurrent, sortedExpected)) {
                // The live takeUntilStop loop makes several sale menus on one unchanged game snapshot, removing earlier
                // chosen cards from its local pool only. Replay must first remove the same excess cards to reach the
                // captured menu identity. If the current menu is not a multisets superset of the target, the snapshot
                // is not replayable: fail loud.
                Map<Integer, Integer> cur = counts(sortedCurrent);
                Map<Integer, Integer> want = counts(sortedExpected);
                for (Map.Entry<Integer, Integer> e : want.entrySet()) {
                    if (cur.getOrDefault(e.getKey(), 0) < e.getValue()) {
                        menuMismatchErrors++;
                        throw new IllegalStateException("selllast: earlier sale menu lost an expected card id "
                                + e.getKey() + " (expected " + Arrays.toString(menuIds) + ", got "
                                + Arrays.toString(ids) + ")");
                    }
                }
                int excessId = Integer.MIN_VALUE;
                for (Map.Entry<Integer, Integer> e : cur.entrySet()) {
                    if (e.getValue() > want.getOrDefault(e.getKey(), 0)) {
                        excessId = e.getKey();
                        break;
                    }
                }
                if (excessId == Integer.MIN_VALUE) {
                    menuMismatchErrors++;
                    throw new IllegalStateException("selllast: non-superset earlier sale menu (expected "
                            + Arrays.toString(menuIds) + ", got " + Arrays.toString(ids) + ")");
                }
                for (int i = 0; i < count; i++) {
                    if (ids[i] == excessId) {
                        return i; // earlier same-loop sale removal; target forced choice comes at exact menu
                    }
                }
                menuMismatchErrors++;
                throw new IllegalStateException("selllast: excess id " + excessId + " absent from menu");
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
                throw new IllegalStateException("selllast: forced id " + forcedId + " not in menu");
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

    private static final class PositionResult {
        final Stats stats = new Stats();
        Row row;
    }

    public Map<String, Object> run(Path out, int positions, int worlds, long seed0, int minTurn, int maxTurn,
                                   int threads, String altChoice) throws Exception {
        if (!"second".equals(altChoice) && !"worst".equals(altChoice) && !"median".equals(altChoice)) {
            throw new IllegalArgumentException(
                    "selllast: altChoice must be second, worst or median, got " + altChoice);
        }
        if (positions <= 0 || worlds <= 0 || threads <= 0 || seed0 <= 0) {
            throw new IllegalArgumentException("selllast: positions/worlds/threads/seed0 must be positive");
        }
        if (minTurn < 0 || maxTurn < minTurn) {
            throw new IllegalArgumentException("selllast: invalid minTurn/maxTurn " + minTurn + "/" + maxTurn);
        }
        if (out == null || out.toString().isBlank() || out.getFileName() == null) {
            throw new IllegalArgumentException("selllast: --out must be non-empty");
        }
        if (Files.exists(out)) {
            throw new IllegalArgumentException("selllast: output exists (refusing overwrite): " + out);
        }
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("selllast: tmp output exists (refusing overwrite): " + tmp);
        }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        try {
            List<Future<PositionResult>> futures = new ArrayList<>();
            for (int i = 0; i < positions; i++) {
                final long seed = seed0 + i + 1L;
                futures.add(pool.submit(() -> capturePosition(seed, worlds, minTurn, maxTurn, altChoice)));
            }
            Stats global = new Stats();
            List<Row> rows = new ArrayList<>();
            for (Future<PositionResult> future : futures) {
                try {
                    PositionResult part = future.get();
                    global.merge(part.stats);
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
            if (global.positionsWithoutCapture != 0) {
                throw new IllegalStateException("selllast: positionsWithoutCapture=" + global.positionsWithoutCapture);
            }
            if (global.rowsWritten != positions || global.positionsRequested != positions) {
                throw new IllegalStateException("selllast: row counts mismatch rows=" + global.rowsWritten
                        + " requested=" + global.positionsRequested);
            }
            for (String key : List.of("malformedMenus", "missingScores", "invalidRows", "invalidChoiceErrors",
                    "missingAfterChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors")) {
                int v = counter(global, key);
                if (v != 0) {
                    throw new IllegalStateException("selllast: required-zero counter " + key + "=" + v);
                }
            }
            if (global.attemptsTotal != global.positionsRequested + global.captureAttemptsFailed
                    || global.captureAttemptsFailed != global.captureAttemptsNoMatch) {
                throw new IllegalStateException("selllast: attempt identity violated: " + global.toMap());
            }
            if (global.saleMenusSeen != global.outOfWindowMenusSeen + global.emptyMenus
                    + global.singleCandidateMenus + global.stopPresentMenus + global.eligibleMenusSeen) {
                throw new IllegalStateException("selllast: sale menu identity violated: " + global.toMap());
            }
            if (global.eligibleMenusSeen != global.noAlternativeMenus + global.matchingMenusSeen) {
                throw new IllegalStateException("selllast: eligible menu identity violated: " + global.toMap());
            }
            Map<String, Object> counters = global.toMap();
            Map<String, Object> doc = new LinkedHashMap<>();
            doc.put("type", "selllast");
            doc.put("schema", "selllast_v1");
            doc.put("positions", positions);
            doc.put("worlds", worlds);
            doc.put("seed0", seed0);
            doc.put("minTurn", minTurn);
            doc.put("maxTurn", maxTurn);
            doc.put("threads", threads);
            doc.put("altChoice", altChoice);
            doc.put("estimand", ESTIMAND);
            doc.put("counters", counters);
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
            System.out.println("[SELLLAST-DIAG] mode=selllast positions=" + positions + " worlds=" + worlds
                    + " seed0=" + seed0 + " minTurn=" + minTurn + " maxTurn=" + maxTurn + " threads=" + threads
                    + " altChoice=" + altChoice + " rowsWritten=" + global.rowsWritten + " attemptsTotal=" + global.attemptsTotal
                    + " captureAttemptsNoMatch=" + global.captureAttemptsNoMatch
                    + " captureAttemptsFailed=" + global.captureAttemptsFailed
                    + " positionsWithoutCapture=" + global.positionsWithoutCapture
                    + " saleMenusSeen=" + global.saleMenusSeen
                    + " outOfWindowMenusSeen=" + global.outOfWindowMenusSeen
                    + " emptyMenus=" + global.emptyMenus
                    + " singleCandidateMenus=" + global.singleCandidateMenus
                    + " stopPresentMenus=" + global.stopPresentMenus
                    + " eligibleMenusSeen=" + global.eligibleMenusSeen
                    + " matchingMenusSeen=" + global.matchingMenusSeen
                    + " noAlternativeMenus=" + global.noAlternativeMenus
                    + " deployedNotTopMenus=" + global.deployedNotTopMenus
                    + " malformedMenus=" + global.malformedMenus
                    + " missingScores=" + global.missingScores
                    + " invalidRows=" + global.invalidRows
                    + " invalidChoiceErrors=" + global.invalidChoiceErrors
                    + " missingAfterChoiceErrors=" + global.missingAfterChoiceErrors
                    + " forceUseFailures=" + global.forceUseFailures
                    + " forceMenuMismatchErrors=" + global.forceMenuMismatchErrors);
            return doc;
        } finally {
            pool.shutdownNow();
        }
    }

    private static int counter(Stats s, String key) {
        return switch (key) {
            case "malformedMenus" -> s.malformedMenus;
            case "missingScores" -> s.missingScores;
            case "invalidRows" -> s.invalidRows;
            case "invalidChoiceErrors" -> s.invalidChoiceErrors;
            case "missingAfterChoiceErrors" -> s.missingAfterChoiceErrors;
            case "forceUseFailures" -> s.forceUseFailures;
            case "forceMenuMismatchErrors" -> s.forceMenuMismatchErrors;
            default -> throw new IllegalArgumentException("unknown counter " + key);
        };
    }

    private PositionResult capturePosition(long seed, int worlds, int minTurn, int maxTurn, String altChoice) throws Exception {
        PositionResult result = new PositionResult();
        result.stats.positionsRequested = 1;
        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            result.stats.attemptsTotal++;
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            Hook hook = new Hook(neuralPolicy, search, search::isBusy, seed, attempt, minTurn, maxTurn, altChoice);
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
            c.positionKey = seed;
            c.gameKey = seed * 1_000_003L + attempt;
            double[] deployedWorlds = new double[worlds];
            double[] altWorlds = new double[worlds];
            long[] worldSeeds = new long[worlds];
            for (int w = 0; w < worlds; w++) {
                long worldSeed = worldSeed(seed, attempt, w);
                worldSeeds[w] = worldSeed;
                Force depForce = new Force(c.deployedId, c.capturedUuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double depMargin = playOut(new MarsGame(c.snapshot), c.capturedUuid, depForce, worldSeed, true);
                verifyForce(depForce, "deployed", result.stats, seed, w);
                Force altForce = new Force(c.altId, c.capturedUuid, c.turn, c.seat, c.menuIds, search::isBusy);
                double altMargin = playOut(new MarsGame(c.snapshot), c.capturedUuid, altForce, worldSeed, true);
                verifyForce(altForce, "alt", result.stats, seed, w);
                deployedWorlds[w] = depMargin;
                altWorlds[w] = altMargin;
            }
            result.row = new Row(c.positionKey, c.gameKey, TYPE, c.turn, c.seat, c.count, c.menuIds,
                    c.menuFeatures, c.observation, c.deployedIndex, c.deployedId, c.deployedScore,
                    c.altIndex, c.altId, c.altScore, c.gapMilli, c.deployedWasTop, c.candidateScores,
                    deployedWorlds, altWorlds, worldSeeds);
            result.stats.rowsWritten = 1;
            return result;
        }
        result.stats.positionsWithoutCapture = 1;
        return result;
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

    private static void verifyForce(Force force, String arm, Stats stats, long positionKey, int world) {
        if (force.menuMismatchErrors > 0) {
            stats.forceMenuMismatchErrors += force.menuMismatchErrors;
            throw new IllegalStateException("selllast: " + arm + " menu identity mismatch at " + positionKey
                    + " world=" + world);
        }
        if (force.missingCandidateErrors > 0) {
            stats.forceUseFailures += force.missingCandidateErrors;
            throw new IllegalStateException("selllast: " + arm + " missing forced candidate at " + positionKey
                    + " world=" + world);
        }
        if (force.uses != 1) {
            stats.forceUseFailures++;
            throw new IllegalStateException("selllast: " + arm + " Force.uses=" + force.uses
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
