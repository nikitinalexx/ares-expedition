package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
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

    public record Row(String type, int chosen, float[] observation, double originalMargin, double greedyMargin) {
    }

    public record Report(int positions, int attempts, double meanOriginal, double meanGreedy, double meanDifference,
                         String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final WinPointsService winPointsService;

    /**
     * At the first decision of the type, with probability {@code rate}, snapshot the state and answer a random
     * candidate. The rest of the game is the deployed player's own play, so the original label is the outcome of a game
     * whose only difference from greedy is that one action.
     */
    private static final class ExploreCapture implements DecisionProbe.Hook {
        final DecisionType type;
        final double rate;
        final Random random;
        final int targetTurn;
        MarsGame snapshot;
        Decision decision;
        String playerUuid;
        int chosen = -1;
        boolean fired;

        ExploreCapture(DecisionType type, double rate, long seed) {
            this.type = type;
            this.rate = rate;
            this.random = new Random(seed);
            // Spread the captured states across the game: the first decision of a type is always the opening, and a
            // corpus of openings cannot teach the mid-game. Each game captures at or after a random turn.
            this.targetTurn = 1 + random.nextInt(20);
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (fired || decision.type() != type || game.getTurns() < targetTurn
                    || decision.candidates().size() < 2) {
                return -1;
            }
            fired = true;
            if (random.nextDouble() >= rate) {
                return -1;   // no exploration at this game: nothing to capture
            }
            this.snapshot = new MarsGame(game);
            this.decision = decision;
            this.playerUuid = player.getUuid();
            this.chosen = random.nextInt(decision.candidates().size());
            return chosen;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
        }
    }

    public Report run(Path out, int positions, DecisionType type, double rate, int worlds, int threads)
            throws Exception {
        int k = Math.max(1, worlds);
        int n = Math.max(1, threads);
        java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(n);
        List<java.util.concurrent.Future<List<Row>>> futures = new ArrayList<>();
        for (int i = 0; i < positions; i++) {
            long seed = i + 1L;
            futures.add(pool.submit(() -> captureWithRetry(type, rate, k, seed)));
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
        Report report = new Report(rows.size(), positions, meanOriginal, meanGreedy,
                meanGreedy - meanOriginal, out.toString());
        System.out.printf("[RELABEL] %s: %d positions in %d threads, original %+.2f, greedy %+.2f, difference %+.2f%n",
                type, report.positions(), n, report.meanOriginal(), report.meanGreedy(),
                report.meanDifference());
        return report;
    }

    private List<Row> captureWithRetry(DecisionType type, double rate, int worlds, long seed) {
        for (int attempt = 0; attempt < 10; attempt++) {
            ExploreCapture hook = new ExploreCapture(type, rate, seed * 31 + attempt);
            MarsGame game = newGame();
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                simulation.processSimulation(game);
            } finally {
                DecisionProbe.set(previous);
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
            for (int world = 0; world < worlds; world++) {
                long worldSeed = baseSeed + world;
                originalSum += playOut(new MarsGame(hook.snapshot), hook.playerUuid,
                        new Force(type, hook.chosen, hook.playerUuid), worldSeed, true);
                greedySum += playOut(new MarsGame(hook.snapshot), hook.playerUuid, null, worldSeed, true);
            }
            return List.of(new Row(type.name(), hook.chosen, hook.decision.observation(),
                    originalSum / worlds, greedySum / worlds));
        }
        return List.of();
    }

    private double playOut(MarsGame sim, String uuid, DecisionProbe.Hook hook, long seed, boolean shuffle) {
        // The two arms share the seed: same determinized world, same actual deck order, same opponent hand. The action
        // changes WHEN and HOW MANY cards are drawn, so the draw sequence shifts - that shift is the causal effect of the
        // action, not noise. What must not differ between the arms is the world they are played in.
        if (shuffle) {
            com.terraforming.ares.services.agent.Determinizer.shuffle(sim, uuid, seed);
        }
        DecisionProbe.Hook previous = DecisionProbe.set(hook);
        try {
            simulation.processSimulation(sim);
        } finally {
            DecisionProbe.set(previous);
        }
        Player me = sim.getPlayerByUuid(uuid);
        Player other = sim.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(uuid)).findFirst().orElseThrow();
        return winPointsService.countWinPoints(me, sim) - winPointsService.countWinPoints(other, sim);
    }

    /** Forces one candidate at the captured decision, so the exploratory arm applies the SAME action in every world. */
    private static final class Force implements DecisionProbe.Hook {
        final DecisionType type;
        final int index;
        final String playerUuid;
        boolean used;

        Force(DecisionType type, int index, String playerUuid) {
            this.type = type;
            this.index = index;
            this.playerUuid = playerUuid;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (!used && decision.type() == type && player.getUuid().equals(playerUuid)
                    && index < decision.candidates().size()) {
                used = true;
                return index;
            }
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int chosen) {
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
