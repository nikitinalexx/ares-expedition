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
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Counterfactual relabeling: one state, two labels.
 * <p>
 * The loop's failure (measured 28/11, L257) is that a corpus labels a state with the outcome of the EXPLORATION policy,
 * while the search uses the value to rank the DEPLOYED player's moves. This tool builds the control that separates the
 * two: at the first decision of the chosen type it takes a snapshot of the state, forces a RANDOM candidate (the
 * exploration), lets the game finish, and records the exploratory game's margin; then it forks the SAME snapshot and
 * plays the deployed player greedily to the end, recording that margin. The two rows share the observation and differ
 * only in the label, so training on them is one variable.
 * <p>
 * Usage: {@code --mode relabel --out FILE.json --positions N --type BUILD_CARD --rate 1.0}.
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
     * At the first decision of the type, with probability {@code rate}, snapshot the state and answer a random
     * candidate. The rest of the game is the deployed player's own play, so the original label is the outcome of a game
     * whose only difference from greedy is that one action.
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
            if (type == DecisionType.BUILD_CARD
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
            boolean buildCard = type == DecisionType.BUILD_CARD;
            int count = decision.candidates().size();
            int[] ids = new int[count];
            float[][] features = new float[count][];
            int stopIdx = -1;
            for (int i = 0; i < count; i++) {
                Candidate candidate = decision.candidates().get(i);
                ids[i] = candidate.id();
                float[] f = candidate.features();
                if (f == null) {
                    throw new IllegalStateException("captured candidate " + candidate.id() + " has null features");
                }
                features[i] = f.clone();
                if (buildCard) {
                    if (features[i].length != 269) {
                        throw new IllegalStateException("BUILD_CARD candidate features width " + features[i].length
                                + " != 269 at turn " + currentTurn);
                    }
                    for (float x : features[i]) {
                        if (!Float.isFinite(x)) {
                            throw new IllegalStateException("non-finite BUILD_CARD candidate feature at turn "
                                    + currentTurn);
                        }
                    }
                }
                if (candidate.id() == 65535) {
                    if (stopIdx >= 0) {
                        throw new IllegalStateException("BUILD_CARD menu has duplicate STOP 65535 at turn " + currentTurn);
                    }
                    stopIdx = i;
                }
            }
            if (buildCard && stopIdx < 0) {
                throw new IllegalStateException("BUILD_CARD card-offering menu has no STOP 65535 at turn " + currentTurn);
            }
            if (buildCard && forceId > 0 && java.util.Arrays.stream(ids).noneMatch(id -> id == forceId)) {
                throw new IllegalStateException("forced id " + forceId + " is not in the captured BUILD_CARD menu");
            }
            int playerSeat = seatOf(player);
            if (buildCard && playerSeat < 0) {
                throw new IllegalStateException("captured BUILD_CARD player name is neither A nor B: " + player.getName());
            }
            this.snapshot = new MarsGame(game);
            this.decision = decision;
            this.playerUuid = player.getUuid();
            this.turn = currentTurn;
            this.seat = buildCard ? playerSeat : Math.max(0, playerSeat);
            this.menuIds = ids;
            this.menuFeatures = features;
            this.stopIndex = stopIdx;
            this.chosenId = forceId > 0 ? forceId : ids[random.nextInt(count)];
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
        if (type == DecisionType.BUILD_CARD && forceId != 65535) {
            throw new IllegalArgumentException("BUILD_CARD stop-label pilot requires forceId=65535, got " + forceId);
        }
        int k = worlds;
        int n = threads;
        Eligibility eligibility = eligibility(forceId, require);
        java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(n);
        List<java.util.concurrent.Future<List<Row>>> futures = new ArrayList<>();
        for (int i = 0; i < positions; i++) {
            long seed = seed0 + i + 1L;
            futures.add(pool.submit(() -> captureWithRetry(type, rate, k, seed, forceId, eligibility,
                    minTurn, maxTurn)));
        }
        List<Row> rows = new ArrayList<>();
        for (java.util.concurrent.Future<List<Row>> future : futures) {
            rows.addAll(future.get());
        }
        pool.shutdown();
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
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

    private List<Row> captureWithRetry(DecisionType type, double rate, int worlds, long seed, int forceId,
                                       Eligibility eligibility, int minTurn, int maxTurn) {
        boolean buildCard = type == DecisionType.BUILD_CARD;
        for (int attempt = 0; attempt < 10; attempt++) {
            // The captured game is seeded too: otherwise the 300 positions are not reproducible (METHOD 20) and the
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
                continue;
            }
            if (buildCard) {
                if (!hook.afterSeen || hook.deployedChosenIndex < 0 || hook.deployedChosenId <= 0) {
                    continue;   // captured decision was never finalized; retry
                }
                if (hook.deployedChosenId == 65535) {
                    System.out.println("[STOP-LABEL] positionKey=" + seed + " deployed STOP on count>=2: ineligible, retry");
                    continue;
                }
            }
            // COMMON RANDOM NUMBERS: both arms are replayed in the SAME k determinized worlds, and the arms are averaged.
            // One fork per state is a single sample of the deck; with a deck that shifts after every draw, that sample is
            // dominated by the luck of the order, not by the action. Pairing the seeds removes the world-to-world luck;
            // averaging over k worlds estimates the expectation the value is supposed to learn.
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
                if (buildCard) {
                    Force stopForce = new Force(type, 65535, hook.playerUuid, search::isBusy);
                    double stopMargin = playOut(new MarsGame(hook.snapshot), hook.playerUuid, stopForce, worldSeed, true);
                    requireForceUse(stopForce, "STOP", seed, world);
                    Force actForce = new Force(type, hook.deployedChosenId, hook.playerUuid, search::isBusy);
                    double actMargin = playOut(new MarsGame(hook.snapshot), hook.playerUuid, actForce, worldSeed, true);
                    requireForceUse(actForce, "ACT", seed, world);
                    stopWorlds[world] = stopMargin;
                    actWorlds[world] = actMargin;
                    originalSum += stopMargin;
                    greedySum += actMargin;
                    if (world == 0) {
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
            // The conversion: did the forced phase-1 pick actually build a green? Without it "the pick is bad" and "the
            // continuation wasted it" are indistinguishable (29/11 review).
            boolean builtGreen = false;
            if (forcedBuild > 0) {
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

    /**
     * Plays the continuation in a pinned RNG scope: the two arms share the world seed AND the same scoped stream, so
     * "the same action twice" is exactly the same game, not merely the same deck. Without the scope the deployed
     * player's own draws (ties, exploration, the opponent's phase) differ between the arms (29/11 review).
     */
    double playOut(MarsGame sim, String uuid, DecisionProbe.Hook hook, long seed, boolean shuffle) {
        java.util.Random rng = ScopedRandom.push(new java.util.Random(seed ^ PLAYOUT_SALT));
        DecisionProbe.Hook previous = DecisionProbe.current();
        try {
            // The two arms share the seed: same determinized world, same actual deck order, same opponent hand. The action
            // changes WHEN and HOW MANY cards are drawn, so the draw sequence shifts - that shift is the causal effect of
            // the action, not noise. What must not differ between the arms is the world they are played in.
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

    /** Forces one candidate at the captured decision, so the exploratory arm applies the SAME action in every world. */
    static final class Force implements DecisionProbe.Hook {
        final DecisionType type;
        final int id;
        final String playerUuid;
        final java.util.function.BooleanSupplier inSearch;
        boolean used;
        int uses;
        /** The first BUILD_CARD the continuation takes after the forced decision: the conversion check. */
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
            // Not inside a search simulation: the probe is installed for the whole continuation, and a rollout's inner
            // decision must not consume the one-shot force (29/11 review).
            if (used || inSearch.getAsBoolean() || decision.type() != type
                    || !player.getUuid().equals(playerUuid)) {
                return -1;
            }
            // By ID, not by index: the menu is rebuilt from the state, and an index is not a stable name for the action.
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
            // The first build after the forced phase tells whether the pick was converted or wasted.
            if (used && !buildSeen && decision.type() == DecisionType.BUILD_CARD
                    && player.getUuid().equals(playerUuid)) {
                buildSeen = true;
                firstBuildId = decision.candidates().get(chosen).id();
            }
        }
    }

    /**
     * The fork's eligibility. The forced id must be in the menu, and the named condition selects the states the
     * question is about:
     * <ul>
     *   <li>{@code any} - no extra condition;</li>
     *   <li>{@code green-6} - at least one green card in hand is affordable at the phase-1 discount of 6
     *       ({@code mc >= price - 6}; other discounts and Helion heat are ignored, so this is a stratum, not a legality
     *       test);</li>
     *   <li>{@code activatable} - at least one blue action can be pressed, the analogue for phase 3.</li>
     * </ul>
     */
    private Eligibility eligibility(int forceId, String require) {
        String rule = require == null || require.isBlank() ? "any" : require.trim();
        if (!rule.equals("any") && !rule.equals("green-6") && !rule.equals("activatable")) {
            throw new IllegalArgumentException("unknown --require " + rule);
        }
        return (decision, game, player) -> {
            if (forceId > 0 && decision.candidates().stream().noneMatch(c -> c.id() == forceId)) {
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
            // The build-extra upgrade buys a second green at -12; the first build is still the -3 discount above.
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
