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

    public record Row(int position, String type, int chosen, int forcedBuild, boolean forcedBuiltGreen,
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
        final java.util.function.BooleanSupplier inSearch;
        final int forceId;
        final Eligibility eligibility;
        MarsGame snapshot;
        Decision decision;
        String playerUuid;
        int chosenId = -1;
        boolean fired;

        ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                       int forceId, Eligibility eligibility) {
            this(type, rate, seed, inSearch, forceId, eligibility, 1 + new Random(seed).nextInt(20));
        }

        /** The explicit-turn variant: tests pin the turn so the eligibility and the force can be exercised. */
        ExploreCapture(DecisionType type, double rate, long seed, java.util.function.BooleanSupplier inSearch,
                       int forceId, Eligibility eligibility, int targetTurn) {
            this.type = type;
            this.rate = rate;
            this.random = new Random(seed);
            this.inSearch = inSearch;
            this.forceId = forceId;
            this.eligibility = eligibility;
            // Spread the captured states across the game: the first decision of a type is always the opening, and a
            // corpus of openings cannot teach the mid-game. Each game captures at or after a random turn.
            this.targetTurn = targetTurn;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            // The probe sees the decisions the SEARCH simulates on this thread as well. Capturing one of those would
            // record a hypothetical state and then "continue" from it (29/11 review).
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            if (fired || decision.type() != type || game.getTurns() < targetTurn
                    || decision.candidates().size() < 2) {
                return -1;
            }
            if (!eligibility.eligible(decision, game, player)) {
                return -1;   // not a state this fork is about; a later one may be
            }
            fired = true;
            if (random.nextDouble() >= rate) {
                return -1;   // no capture at this game
            }
            this.snapshot = new MarsGame(game);
            this.decision = decision;
            this.playerUuid = player.getUuid();
            this.chosenId = forceId > 0
                    ? forceId
                    : decision.candidates().get(random.nextInt(decision.candidates().size())).id();
            return -1;   // the candidate is forced by id in the fork, not by an index here
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
        }
    }

    public Report run(Path out, int positions, DecisionType type, double rate, int worlds, int threads,
                      int forceId, String require) throws Exception {
        int k = Math.max(1, worlds);
        int n = Math.max(1, threads);
        Eligibility eligibility = eligibility(forceId, require);
        java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(n);
        List<java.util.concurrent.Future<List<Row>>> futures = new ArrayList<>();
        for (int i = 0; i < positions; i++) {
            long seed = i + 1L;
            futures.add(pool.submit(() -> captureWithRetry(type, rate, k, seed, forceId, eligibility)));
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
                                       Eligibility eligibility) {
        for (int attempt = 0; attempt < 10; attempt++) {
            // The captured game is seeded too: otherwise the 300 positions are not reproducible (METHOD 20) and the
            // same command yields a different dossier.
            java.util.Random captureRng = ScopedRandom.push(new java.util.Random(seed * 1_000_003L + attempt));
            ExploreCapture hook = new ExploreCapture(type, rate, seed * 31 + attempt, search::isBusy,
                    forceId, eligibility);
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
            // COMMON RANDOM NUMBERS: both arms are replayed in the SAME k determinized worlds, and the arms are averaged.
            // One fork per state is a single sample of the deck; with a deck that shifts after every draw, that sample is
            // dominated by the luck of the order, not by the action. Pairing the seeds removes the world-to-world luck;
            // averaging over k worlds estimates the expectation the value is supposed to learn.
            long baseSeed = 7919L * seed + attempt;
            double originalSum = 0;
            double greedySum = 0;
            int forcedBuild = -1;
            for (int world = 0; world < worlds; world++) {
                long worldSeed = baseSeed + world;
                Force force = new Force(type, hook.chosenId, hook.playerUuid, search::isBusy);
                originalSum += playOut(new MarsGame(hook.snapshot), hook.playerUuid, force, worldSeed, true);
                if (world == 0) {
                    forcedBuild = force.firstBuildId;
                }
                greedySum += playOut(new MarsGame(hook.snapshot), hook.playerUuid, null, worldSeed, true);
            }
            // The conversion: did the forced phase-1 pick actually build a green? Without it "the pick is bad" and "the
            // continuation wasted it" are indistinguishable (29/11 review).
            boolean builtGreen = false;
            if (forcedBuild > 0) {
                Card forcedCard = cardService.getCard(forcedBuild);
                builtGreen = forcedCard != null && forcedCard.getColor() == CardColor.GREEN;
            }
            return List.of(new Row((int) seed, type.name(), hook.chosenId, forcedBuild, builtGreen,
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

    /** The playout namespace; a fixed salt keeps the two arms on the same stream. */
    private static final long PLAYOUT_SALT = 0x5EEDF00DC0FFEEL;

    /** Forces one candidate at the captured decision, so the exploratory arm applies the SAME action in every world. */
    static final class Force implements DecisionProbe.Hook {
        final DecisionType type;
        final int id;
        final String playerUuid;
        final java.util.function.BooleanSupplier inSearch;
        boolean used;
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
