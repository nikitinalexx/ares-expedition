package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

/**
 * Cheap diagnostic for clean-room paradigm 2 (belief state): does a PICK_PHASE policy reading the true hand assign a
 * higher probability to its actual chosen phase than the same policy reading a uniform reshuffle of the unseen
 * hand+deck? Positive log-probability gain means opponent's past phase action carries information about their hidden
 * hand, so a posterior could matter; ~zero means uniform determinization is already enough at this decision. Diagnostic
 * only; no policy/game change.
 */
@Component
@RequiredArgsConstructor
public class PhaseBeliefProbe {
    public record Row(int game, int turn, String seat, int chosenIndex, int chosenId,
                      double trueProb, double shuffledProb, double logGain, double entropy) {
    }

    public record Report(int states, int games, int capturedGames, double meanTrueProb,
                         double meanShuffledProb, double meanLogGain, double positiveShare,
                         double meanEntropy, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final NeuralPolicy neuralPolicy;
    private final ObservationBuilder observationBuilder;

    public Report run(Path out, int statesWanted, int maxGames, int maxPerGame, int shuffles) throws Exception {
        List<Row> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int[] capturedGames = {0};
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            MarsGame game = newGame();
            int[] perGame = {0};
            Decision[] pendingDecision = {null};
            MarsGame[] pendingGame = {null};
            Player[] pendingPlayer = {null};
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || decision.type() != DecisionType.PICK_PHASE
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted
                            || perGame[0] >= maxPerGame) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return -1;
                    }
                    pendingDecision[0] = decision;
                    pendingGame[0] = current;
                    pendingPlayer[0] = player;
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
                    if (pendingDecision[0] != decision || pendingGame[0] != current || pendingPlayer[0] != player) {
                        return;
                    }
                    pendingDecision[0] = null;
                    pendingGame[0] = null;
                    pendingPlayer[0] = null;
                    if (agent.inSearch() || decision.type() != DecisionType.PICK_PHASE
                            || rows.size() >= statesWanted || perGame[0] >= maxPerGame) {
                        return;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key + ":row")) {
                        // beforeChoice already added key; row dedupe not needed (same decision twice impossible)
                    }
                    try {
                        boolean strong = player.getDifficulty() != null && player.getDifficulty().isStrongAgent();
                        float[] trueProb = neuralPolicy.probabilities(decision, strong);
                        if (trueProb == null || index < 0 || index >= trueProb.length) {
                            return;
                        }
                        Player other = current.getPlayerUuidToPlayer().values().stream()
                                .filter(p -> !p.getUuid().equals(player.getUuid())).findFirst().orElseThrow();
                        double shuffledSum = 0;
                        int ok = 0;
                        for (int k = 0; k < shuffles; k++) {
                            MarsGame copy = new MarsGame(current);
                            long seed = 0x42454C4945463236L ^ (current.getTurns() * 31L)
                                    ^ player.getUuid().hashCode() ^ k;
                            Random rng = new Random(seed);
                            ScopedRandom.push(rng);
                            try {
                                Determinizer.shuffle(copy, other.getUuid(), seed);
                            } finally {
                                ScopedRandom.pop(rng);
                            }
                            Player copyPlayer = copy.getPlayerByUuid(player.getUuid());
                            float[] observation = observationBuilder.build(copy, copyPlayer);
                            Decision shuffled = new Decision(decision.type(), player.getUuid(), observation,
                                    decision.candidates());
                            float[] probs = neuralPolicy.probabilities(shuffled, strong);
                            if (probs != null && index < probs.length) {
                                shuffledSum += probs[index];
                                ok++;
                            }
                        }
                        if (ok == 0) {
                            return;
                        }
                        double pTrue = trueProb[index];
                        double pShuf = shuffledSum / ok;
                        double logGain = Math.log(Math.max(1e-6, pTrue)) - Math.log(Math.max(1e-6, pShuf));
                        double entropy = 0;
                        for (float p : trueProb) {
                            if (p > 0) {
                                entropy -= p * Math.log(p);
                            }
                        }
                        rows.add(new Row(gameIndex, current.getTurns(), player.getUuid(), index,
                                decision.candidates().get(index).id(), pTrue, pShuf, logGain, entropy));
                        perGame[0]++;
                        if (perGame[0] == 1) {
                            capturedGames[0]++;
                        }
                    } catch (RuntimeException ignored) {
                        // diagnostic must not alter the game
                    }
                }
            };
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                simulation.processSimulation(game);
            } finally {
                DecisionProbe.set(previous);
            }
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        Report report = summarize(rows, games, capturedGames[0], out);
        System.out.printf(java.util.Locale.ROOT,
                "[PHASEBELIEF] states=%d games=%d trueProb=%.4f shuffledProb=%.4f logGain=%+.4f "
                        + "positive=%.2f entropy=%.3f%n",
                report.states(), report.games(), report.meanTrueProb(), report.meanShuffledProb(),
                report.meanLogGain(), report.positiveShare(), report.meanEntropy());
        return report;
    }

    static Report summarize(List<Row> rows, int games, int capturedGames, Path out) {
        int n = rows.size();
        double trueP = rows.stream().mapToDouble(Row::trueProb).average().orElse(0);
        double shufP = rows.stream().mapToDouble(Row::shuffledProb).average().orElse(0);
        double logGain = rows.stream().mapToDouble(Row::logGain).average().orElse(0);
        double positive = n == 0 ? 0 : rows.stream().filter(r -> r.logGain() > 0).count() / (double) n;
        double entropy = rows.stream().mapToDouble(Row::entropy).average().orElse(0);
        return new Report(n, games, capturedGames, trueP, shufP, logGain, positive, entropy, out.toString());
    }

    private static String ids(Decision decision) {
        StringBuilder sb = new StringBuilder();
        for (var c : decision.candidates()) {
            sb.append(c.id()).append(',');
        }
        return sb.toString();
    }

    private MarsGame newGame() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }
}
