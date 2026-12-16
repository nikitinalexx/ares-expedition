package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.CardColor;
import com.terraforming.ares.model.Constants;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.ObservationBuilder;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Paired counterfactual labels: one state, two forced arms.
 * <p>
 * Round 21/22: on a live decision of a supported label type ({@code BUILD_CARD} stop id 65535, width 269;
 * {@code STANDARD_ACTION} stop id 0, width 20) capture the snapshot, continue the capture game with the deployed
 * player, record the actual returned choice via {@code afterChoice}, then replay the SAME snapshot in K shared
 * determinized worlds with one-shot {@code Force} hooks: STOP arm = type stop id, ACT arm = the recorded deployed
 * non-STOP id. Both arms must consume the force exactly once. Legacy callers/tests outside the supported label types
 * keep the old unforced-greedy branch and random/force chosen id behavior.
 */
@Component
@RequiredArgsConstructor
public class RelabelGreedy {

    public record Row(long positionKey, int turn, int seat, int count, int[] menuIds, float[][] menuFeatures,
                      int deployedChosenIndex, int deployedChosenId, int stopIndex,
                      double[] stopWorlds, double[] actWorlds, long[] worldSeeds,
                      int position, String type, int chosen, int forcedBuild, boolean forcedBuiltGreen,
                      float[] observation, double originalMargin, double greedyMargin) {
    }

    public record Report(int positions, int attempts, double meanOriginal, double meanGreedy, double meanDifference,
                         double forcedGreenShare, String out) {
    }

    static final int BUILD_CARD_WIDTH = 269;
    static final int STANDARD_ACTION_WIDTH = 20;

    /** Explicit target stop id for a supported label type, or null for a legacy non-label decision type. */
    static Integer labelStopId(DecisionType type) {
        if (type == DecisionType.BUILD_CARD) {
            return 65535;
        }
        if (type == DecisionType.STANDARD_ACTION) {
            return 0;
        }
        return null;
    }

    static int labelWidth(DecisionType type) {
        if (type == DecisionType.BUILD_CARD) {
            return BUILD_CARD_WIDTH;
        }
        if (type == DecisionType.STANDARD_ACTION) {
            return STANDARD_ACTION_WIDTH;
        }
        return -1;
    }

    static final class Counters {
        final AtomicInteger rejectedDeployedStopEvents = new AtomicInteger();
        final AtomicInteger rejectedDeployedStopPositions = new AtomicInteger();
        final AtomicInteger noCaptureRetries = new AtomicInteger();
        final AtomicInteger missingAfterChoiceErrors = new AtomicInteger();
        final AtomicInteger invalidChoiceErrors = new AtomicInteger();
        final AtomicInteger forceUseFailures = new AtomicInteger();
    }

    /** What a fork may require of the captured state: the forced id is in the menu plus a cheap eligibility rule. */
    interface Eligibility {
        boolean eligible(Decision decision, MarsGame game, Player player);
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final WinPointsService winPointsService;
    private final OnePlySearch search;
    private final CardService cardService;
    private final BlueActionDecisions blueActionDecisions;

    /**
     * At the first decision of the type, with probability {@code rate}, snapshot the state. For a supported label
     * type the forced id is the type's own STOP id (65535 for BUILD_CARD, 0 for STANDARD_ACTION); legacy test hooks
     * outside the label types keep the old random/force choice.
     */
    static final class ExploreCapture implements DecisionProbe.Hook {
        final DecisionType type;
        final double rate;
        final Random random;
        final int targetTurn;
        final int minTurn;
        final int maxTurn;
        final java.util.function.BooleanSupplier inSearch;
        final int forceId;
        final Eligibility eligibility;
        final boolean labelTarget;
        final int targetStopId;
        final int candidateWidth;
        MarsGame snapshot;
        Decision decision;
        String playerUuid;
        int chosenId = -1;
        boolean fired;
        int turn = -1;
        int seat = -1;
        int[] menuIds;
        float[][] menuFeatures;
        int stopIndex = -1;
        int deployedChosenIndex = -1;
        int deployedChosenId = -1;
        boolean afterSeen;

        ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                       int forceId, Eligibility eligibility) {
            this(type, rate, seed, inSearch, forceId, eligibility, 1 + new Random(seed).nextInt(20), 0, 0);
        }

        /** The explicit-turn variant: tests pin the turn so the eligibility and the force can be exercised. */
        ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                       int forceId, Eligibility eligibility, int targetTurn) {
            this(type, rate, seed, inSearch, forceId, eligibility, targetTurn, 0, 0);
        }

        /** Explicit [minTurn, maxTurn] range: target turn drawn deterministically from the same seeded RNG. */
        ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                       int forceId, Eligibility eligibility, int minTurn, int maxTurn, boolean explicitRange) {
            this(type, rate, seed, inSearch, forceId, eligibility,
                    drawTargetTurn(seed, minTurn, maxTurn), minTurn, maxTurn);
        }

        static int drawTargetTurn(long seed, int minTurn, int maxTurn) {
            Random rng = new Random(seed);
            if (minTurn == 0 && maxTurn == 0) {
                return 1 + rng.nextInt(20);
            }
            if (minTurn <= 0 || maxTurn < minTurn) {
                throw new IllegalArgumentException("minTurn/maxTurn must both be 0 or 0 < minTurn <= maxTurn, got "
                        + minTurn + "/" + maxTurn);
            }
            return minTurn + rng.nextInt(maxTurn - minTurn + 1);
        }

        private ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                               int forceId, Eligibility eligibility, int targetTurn, int minTurn, int maxTurn) {
            this.type = type;
            this.rate = rate;
            this.random = new Random(seed);
            this.inSearch = inSearch;
            this.forceId = forceId;
            this.eligibility = eligibility;
            Integer stop = labelStopId(type);
            this.labelTarget = stop != null;
            this.targetStopId = stop != null ? stop : -1;
            this.candidateWidth = stop != null ? labelWidth(type) : -1;
            // Spread the captured states across the game: the first decision of a type is always the opening, and a
            // corpus of openings cannot teach the mid-game. Each game captures at or after a random turn.
            this.targetTurn = targetTurn;
            this.minTurn = minTurn;
            this.maxTurn = maxTurn;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            // The probe sees the decisions the SEARCH simulates on this thread as well. Capturing one of those would
            // record a hypothetical state and then "continue" from it (29/11 review).
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            int currentTurn = game.getTurns();
            if (fired || decision.type() != type || currentTurn < targetTurn
                    || (maxTurn > 0 && currentTurn > maxTurn)
                    || decision.candidates().size() < 2) {
                return -1;
            }
            int[] ids = null;
            float[][] features = null;
            int stopIdx = -1;
            if (labelTarget) {
                if (forceId != targetStopId) {
                    throw new IllegalArgumentException("forceId " + forceId + " != target stopId " + targetStopId
                            + " for " + type);
                }
                float[] obs = decision.observation();
                if (obs == null || obs.length != ObservationBuilder.size()) {
                    throw new IllegalStateException("captured " + type + " observation length "
                            + (obs == null ? -1 : obs.length) + " != " + ObservationBuilder.size());
                }
                for (float x : obs) {
                    if (!Float.isFinite(x)) {
                        throw new IllegalStateException("non-finite " + type + " observation at turn " + currentTurn);
                    }
                }
                int count = decision.candidates().size();
                ids = new int[count];
                features = new float[count][];
                for (int i = 0; i < count; i++) {
                    Candidate candidate = decision.candidates().get(i);
                    ids[i] = candidate.id();
                    float[] f = candidate.features();
                    if (f == null) {
                        throw new IllegalStateException("captured candidate " + candidate.id() + " has null features");
                    }
                    if (f.length != candidateWidth) {
                        throw new IllegalStateException(type + " candidate features width " + f.length
                                + " != " + candidateWidth + " at turn " + currentTurn);
                    }
                    for (float x : f) {
                        if (!Float.isFinite(x)) {
                            throw new IllegalStateException("non-finite " + type + " candidate feature at turn "
                                    + currentTurn);
                        }
                    }
                    features[i] = f.clone();
                    if (candidate.id() == targetStopId) {
                        if (stopIdx >= 0) {
                            throw new IllegalStateException(type + " menu has duplicate STOP " + targetStopId
                                    + " at turn " + currentTurn);
                        }
                        stopIdx = i;
                    }
                }
                if (stopIdx < 0) {
                    throw new IllegalStateException(type + " menu has no STOP " + targetStopId
                            + " at turn " + currentTurn);
                }
            } else if (type == DecisionType.BUILD_CARD
                    && decision.candidates().stream().noneMatch(c -> c.id() == 65535)) {
                throw new IllegalStateException("captured BUILD_CARD card-offering menu has no STOP 65535");
            }
            if (!eligibility.eligible(decision, game, player)) {
                return -1;   // not a state this fork is about; a later one may be
            }
            fired = true;
            if (random.nextDouble() >= rate) {
                return -1;   // no capture at this game
            }
            if (!labelTarget) {
                int count = decision.candidates().size();
                ids = new int[count];
                features = new float[count][];
                for (int i = 0; i < count; i++) {
                    Candidate candidate = decision.candidates().get(i);
                    ids[i] = candidate.id();
                    float[] f = candidate.features();
                    if (f == null) {
                        throw new IllegalStateException("captured candidate " + candidate.id() + " has null features");
                    }
                    features[i] = f.clone();
                    if (candidate.id() == 65535) {
                        stopIdx = i;
                    }
                }
            }
            int playerSeat = seatOf(player);
            if (labelTarget && playerSeat < 0) {
                throw new IllegalStateException("captured " + type + " player name is neither A nor B: "
                        + (player == null ? null : player.getName()));
            }
            this.snapshot = new MarsGame(game);
            this.decision = decision;
            this.playerUuid = player.getUuid();
            this.turn = currentTurn;
            this.seat = labelTarget ? playerSeat : Math.max(0, playerSeat);
            this.menuIds = ids;
            this.menuFeatures = features;
            this.stopIndex = stopIdx;
            this.chosenId = labelTarget ? targetStopId : (forceId > 0 ? forceId : ids[random.nextInt(ids.length)]);
            return -1;   // the candidate is forced by id in the fork, not by an index here
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (!fired || afterSeen || decision != this.decision || !player.getUuid().equals(playerUuid)) {
                return;
            }
            if (index < 0 || index >= decision.candidates().size()) {
                throw new IllegalStateException("captured decision afterChoice index out of range: " + index);
            }
            afterSeen = true;
            deployedChosenIndex = index;
            deployedChosenId = decision.candidates().get(index).id();
        }
    }

    static int seatOf(Player player) {
        String name = player == null ? null : player.getName();
        if ("A".equals(name)) {
            return 0;
        }
        if ("B".equals(name)) {
            return 1;
        }
        return -1;
    }

    public Report run(Path out, int positions, DecisionType type, double rate, int worlds, int threads,
                      int forceId, String require) throws Exception {
        return run(out, positions, type, rate, worlds, threads, forceId, require, 0L, 0, 0);
    }

    public Report run(Path out, int positions, DecisionType type, double rate, int worlds, int threads,
                      int forceId, String require, long seed0, int minTurn, int maxTurn) throws Exception {
        if (positions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("positions/worlds/threads must be positive, got " + positions + "/"
                    + worlds + "/" + threads);
        }
        if (!Double.isFinite(rate) || rate <= 0.0 || rate > 1.0) {
            throw new IllegalArgumentException("rate must be finite in (0,1], got " + rate);
        }
        if (minTurn < 0 || maxTurn < 0 || (minTurn == 0) != (maxTurn == 0)
                || (minTurn > 0 && maxTurn < minTurn)) {
            throw new IllegalArgumentException("minTurn/maxTurn must both be 0 or 0 < minTurn <= maxTurn, got "
                    + minTurn + "/" + maxTurn);
        }
        Integer stop = labelStopId(type);
        if (stop == null) {
            throw new IllegalArgumentException("unsupported label type " + type + " (supported: BUILD_CARD, STANDARD_ACTION)");
        }
        if (forceId != stop) {
            throw new IllegalArgumentException(type + " stop-label pilot requires forceId=" + stop + ", got " + forceId);
        }
        int k = worlds;
        int n = threads;
        Eligibility eligibility = eligibility(type, forceId, require);
        Counters counters = new Counters();
        ExecutorService pool = Executors.newFixedThreadPool(n);
        List<Future<List<Row>>> futures = new ArrayList<>();
        List<Row> rows = new ArrayList<>();
        try {
            for (int i = 0; i < positions; i++) {
                long seed = seed0 + i + 1L;
                futures.add(pool.submit(() -> captureWithRetry(type, rate, k, seed, forceId, eligibility,
                        minTurn, maxTurn, counters)));
            }
            for (Future<List<Row>> future : futures) {
                try {
                    rows.addAll(future.get());
                } catch (ExecutionException error) {
                    printLabelSummary(type, rows.size(), positions, counters);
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
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        printLabelSummary(type, rows.size(), positions, counters);
        double meanOriginal = rows.stream().mapToDouble(Row::originalMargin).average().orElse(0);
        double meanGreedy = rows.stream().mapToDouble(Row::greedyMargin).average().orElse(0);
        double greenShare = rows.isEmpty() ? 0
                : rows.stream().filter(Row::forcedBuiltGreen).count() / (double) rows.size();
        Report report = new Report(rows.size(), positions, meanOriginal, meanGreedy,
                meanGreedy - meanOriginal, greenShare, out.toString());
        System.out.printf("[RELABEL] %s: %d positions in %d threads, original %+.2f, greedy %+.2f, difference "
                        + "%+.2f, forced green built %.1f %% %n",
                type, report.positions(), n, report.meanOriginal(), report.meanGreedy(),
                report.meanDifference(), 100 * report.forcedGreenShare());
        return report;
    }

    static void printLabelSummary(DecisionType type, int rows, int requested, Counters counters) {
        System.out.println(printLabelSummaryString(type, rows, requested, counters));
    }

    static String printLabelSummaryString(DecisionType type, int rows, int requested, Counters counters) {
        int rejected = counters.rejectedDeployedStopPositions.get();
        return "[ADV-LABEL] type=" + type.name()
                + " rows=" + rows
                + " requested=" + requested
                + " rejectedDeployedStop=" + rejected
                + " rejectedDeployedStopEvents=" + counters.rejectedDeployedStopEvents.get()
                + " rejectedDeployedStopPositions=" + rejected
                + " noCaptureRetries=" + counters.noCaptureRetries.get()
                + " missingAfterChoiceErrors=" + counters.missingAfterChoiceErrors.get()
                + " invalidChoiceErrors=" + counters.invalidChoiceErrors.get()
                + " forceUseFailures=" + counters.forceUseFailures.get();
    }

    private List<Row> captureWithRetry(DecisionType type, double rate, int worlds, long seed, int forceId,
                                       Eligibility eligibility, int minTurn, int maxTurn, Counters counters) {
        boolean labelTarget = labelStopId(type) != null;
        int targetStopId = labelTarget ? labelStopId(type) : -1;
        boolean rejectedThisPosition = false;
        for (int attempt = 0; attempt < 10; attempt++) {
            // The captured game is seeded too: otherwise the positions are not reproducible (METHOD 20) and the
            // same command yields a different dossier.
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            ExploreCapture hook = new ExploreCapture(type, rate, seed * 31 + attempt, search::isBusy,
                    forceId, eligibility, minTurn, maxTurn, true);
            MarsGame game;
            try {
                game = newGame();
                DecisionProbe.Hook previous = DecisionProbe.set(hook);
                try {
                    simulation.processSimulation(game);
                } finally {
                    DecisionProbe.set(previous);
                }
            } finally {
                ScopedRandom.pop(captureRng);
            }
            if (hook.snapshot == null) {
                counters.noCaptureRetries.incrementAndGet();
                continue;
            }
            if (labelTarget) {
                int status = checkDeployedChoice(hook, targetStopId, seed, counters);
                if (status == 1) {
                    if (!rejectedThisPosition) {
                        rejectedThisPosition = true;
                        counters.rejectedDeployedStopPositions.incrementAndGet();
                    }
                    System.out.println("[ADV-LABEL] positionKey=" + seed + " deployed STOP " + targetStopId
                            + " on count>=2: ineligible, retry");
                    continue;
                }
            }
            // COMMON RANDOM NUMBERS: both arms are replayed in the SAME k determinized worlds, and the arms are averaged.
            long baseSeed = 7919L * seed + attempt;
            double originalSum = 0;
            double greedySum = 0;
            int forcedBuild = -1;
            double[] stopWorlds = new double[worlds];
            double[] actWorlds = new double[worlds];
            long[] worldSeeds = new long[worlds];
            for (int world = 0; world < worlds; world++) {
                long worldSeed = baseSeed + world;
                worldSeeds[world] = worldSeed;
                if (labelTarget) {
                    Force stopForce = new Force(type, targetStopId, hook.playerUuid, search::isBusy);
                    double stopMargin = playOut(new MarsGame(hook.snapshot), hook.playerUuid, stopForce, worldSeed, true);
                    requireForceUseCounted(stopForce, "STOP", seed, world, counters);
                    Force actForce = new Force(type, hook.deployedChosenId, hook.playerUuid, search::isBusy);
                    double actMargin = playOut(new MarsGame(hook.snapshot), hook.playerUuid, actForce, worldSeed, true);
                    requireForceUseCounted(actForce, "ACT", seed, world, counters);
                    stopWorlds[world] = stopMargin;
                    actWorlds[world] = actMargin;
                    originalSum += stopMargin;
                    greedySum += actMargin;
                    if (world == 0 && type == DecisionType.BUILD_CARD) {
                        forcedBuild = stopForce.firstBuildId;
                    }
                } else {
                    Force force = new Force(type, hook.chosenId, hook.playerUuid, search::isBusy);
                    double original = playOut(new MarsGame(hook.snapshot), hook.playerUuid, force, worldSeed, true);
                    if (world == 0) {
                        forcedBuild = force.firstBuildId;
                    }
                    double greedy = playOut(new MarsGame(hook.snapshot), hook.playerUuid, null, worldSeed, true);
                    originalSum += original;
                    greedySum += greedy;
                    stopWorlds[world] = original;
                    actWorlds[world] = greedy;
                }
            }
            boolean builtGreen = false;
            if (type == DecisionType.BUILD_CARD && forcedBuild > 0) {
                Card forcedCard = cardService.getCard(forcedBuild);
                builtGreen = forcedCard != null && forcedCard.getColor() == CardColor.GREEN;
            }
            return List.of(new Row(seed, hook.turn, hook.seat, hook.menuIds == null ? 0 : hook.menuIds.length,
                    hook.menuIds, hook.menuFeatures, hook.deployedChosenIndex, hook.deployedChosenId,
                    hook.stopIndex, stopWorlds, actWorlds, worldSeeds,
                    (int) seed, type.name(), hook.chosenId, forcedBuild, builtGreen,
                    hook.decision.observation(), originalSum / worlds, greedySum / worlds));
        }
        return List.of();
    }

    /** Validates the captured deployed choice; returns 1 when it is the type STOP (rejected), 0 when valid. */
    static int checkDeployedChoice(ExploreCapture hook, int targetStopId, long seed, Counters counters) {
        if (!hook.afterSeen || hook.deployedChosenIndex < 0
                || hook.deployedChosenIndex >= hook.menuIds.length) {
            counters.missingAfterChoiceErrors.incrementAndGet();
            throw new IllegalStateException("captured decision was never finalized (afterSeen=" + hook.afterSeen
                    + ") at positionKey=" + seed);
        }
        if (hook.deployedChosenId != hook.menuIds[hook.deployedChosenIndex]) {
            counters.invalidChoiceErrors.incrementAndGet();
            throw new IllegalStateException("captured deployed choice id " + hook.deployedChosenId
                    + " does not match menu at positionKey=" + seed);
        }
        if (hook.deployedChosenId == targetStopId) {
            counters.rejectedDeployedStopEvents.incrementAndGet();
            return 1;
        }
        return 0;
    }

    private static void requireForceUseCounted(Force force, String arm, long positionKey, int world,
                                               Counters counters) {
        try {
            requireForceUse(force, arm, positionKey, world);
        } catch (IllegalStateException error) {
            counters.forceUseFailures.incrementAndGet();
            throw error;
        }
    }

    /**
     * Plays the continuation in a pinned RNG scope: the two arms share the world seed AND the same scoped stream, so
     * "the same action twice" is exactly the same game, not merely the same deck.
     */
    double playOut(MarsGame sim, String uuid, DecisionProbe.Hook hook, long seed, boolean shuffle) {
        java.util.Random rng = ScopedRandom.push(new java.util.Random(seed ^ PLAYOUT_SALT));
        DecisionProbe.Hook previous = DecisionProbe.current();
        try {
            if (shuffle) {
                com.terraforming.ares.services.agent.Determinizer.shuffle(sim, uuid, seed);
            }
            DecisionProbe.set(hook);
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

    static void requireForceUse(Force force, String arm, long positionKey, int world) {
        if (force == null || force.uses != 1) {
            throw new IllegalStateException(arm + " arm Force.uses=" + (force == null ? -1 : force.uses)
                    + " (must be 1) at positionKey=" + positionKey + " world=" + world);
        }
    }

    /** The playout namespace; a fixed salt keeps the two arms on the same stream. */
    private static final long PLAYOUT_SALT = 0x5EEDF00DC0FFEEL;

    /** Forces one candidate at the captured decision, so each arm applies the SAME action in every world. */
    static final class Force implements DecisionProbe.Hook {
        final DecisionType type;
        final int id;
        final String playerUuid;
        final java.util.function.BooleanSupplier inSearch;
        boolean used;
        int uses;
        int firstBuildId = -1;
        boolean buildSeen;

        Force(DecisionType type, int id, String playerUuid, java.util.function.BooleanSupplier inSearch) {
            this.type = type;
            this.id = id;
            this.playerUuid = playerUuid;
            this.inSearch = inSearch;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (used || inSearch.getAsBoolean() || decision.type() != type
                    || !player.getUuid().equals(playerUuid)) {
                return -1;
            }
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == id) {
                    used = true;
                    uses++;
                    return i;
                }
            }
            throw new IllegalStateException("the forced candidate " + id + " of " + type
                    + " is not in the replayed menu: the snapshot is not replayable, do not write a row for it");
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int chosen) {
            if (used && !buildSeen && decision.type() == DecisionType.BUILD_CARD
                    && player.getUuid().equals(playerUuid)) {
                buildSeen = true;
                firstBuildId = decision.candidates().get(chosen).id();
            }
        }
    }

    private Eligibility eligibility(DecisionType type, int forceId, String require) {
        String rule = require == null || require.isBlank() ? "any" : require.trim();
        if (!rule.equals("any") && !rule.equals("green-6") && !rule.equals("activatable")) {
            throw new IllegalArgumentException("unknown --require " + rule);
        }
        Integer labelStop = labelStopId(type);
        return (decision, game, player) -> {
            int wanted = labelStop != null ? labelStop : forceId;
            if ((labelStop != null || forceId > 0)
                    && decision.candidates().stream().noneMatch(c -> c.id() == wanted)) {
                return false;
            }
            return switch (rule) {
                case "green-6" -> greenAffordable(player);
                case "activatable" -> activatable(game, player);
                default -> true;
            };
        };
    }

    /** The phase-1 first-build discount: 6 with the discount upgrade, 3 otherwise (the base pick and the build-extra). */
    static int phase1Discount(Player player) {
        return player.hasPhaseUpgrade(Constants.PHASE_1_UPGRADE_DISCOUNT) ? 6 : 3;
    }

    private boolean greenAffordable(Player player) {
        int discount = phase1Discount(player);
        boolean second = player.hasPhaseUpgrade(Constants.PHASE_1_UPGRADE_BUILD_EXTRA);
        for (Integer id : player.getHand().getCards()) {
            Card card = cardService.getCard(id);
            if (card == null || card.getColor() != CardColor.GREEN) {
                continue;
            }
            int price = card.getPrice();
            if (player.getMc() >= price - discount) {
                return true;
            }
            if (second && player.getMc() >= price - 12) {
                return true;
            }
        }
        return false;
    }

    private boolean activatable(MarsGame game, Player player) {
        return blueActionDecisions.build(game, player).candidates().stream()
                .anyMatch(candidate -> candidate.id() != BlueActionDecisions.STOP);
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
