package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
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
 * Cheap diagnostic for the clean-room paradigm-1 question: is PICK_PHASE a simultaneous matrix interaction
 * the current picker ignores? Captures real PICK_PHASE states from baseline self-play and, for every legal
 * own/opponent phase pair, applies both picks through the engine and reads the baseline critic's own value
 * on the resulting setup state. Reports how much the chosen deterministic pick loses against a best-responding
 * opponent versus the maximin row (in critic units, not claimed points). Diagnostic only; no training/cell.
 */
@Component
@RequiredArgsConstructor
public class PhaseMatrixProbe {
    public record Row(int game, int turn, String seat, int chosenId, int bestWorstCaseId,
                      double chosenWorstCase, double chosenUniformMean, double maximin,
                      double uniformBestMean, double exploitGap, double uniformRegret,
                      int ownCandidates, int oppCandidates) {
    }

    public record Report(int states, int games, int capturedGames, double meanChosenWorstCase,
                         double meanMaximin, double meanExploitGap, double meanUniformRegret,
                         double argmaxDisagreement, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final OnePlySearch search;
    private final PickPhaseDecisions pickPhaseDecisions;
    private final PickPhaseProcessor pickPhaseProcessor;
    private final StateTransitionService stateTransitionService;

    private record Pending(Decision decision, List<Integer> own, List<Integer> opp, float[][] matrix, int key) {
    }
    private static final int[] failureCount = {0};

    public Report run(Path out, int statesWanted, int maxGames, int maxPerGame, boolean roundPayoff) throws Exception {
        List<Row> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int[] capturedGames = {0};
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            MarsGame game = newGame();
            int[] perGame = {0};
            Pending[] pending = {null};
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
                    try {
                        Player other = other(current, player);
                        List<Integer> own = new ArrayList<>();
                        for (var candidate : decision.candidates()) {
                            own.add(candidate.id());
                        }
                        List<Integer> opp = PickPhaseDecisions.legalPhases(other);
                        if (opp.isEmpty()) {
                            return -1;
                        }
                        float[][] matrix = new float[own.size()][opp.size()];
                        Random rng = new Random(0x50A5E_2026L ^ current.getTurns() * 31L ^ player.getUuid().hashCode());
                        ScopedRandom.push(rng);
                        try {
                            for (int i = 0; i < own.size(); i++) {
                                for (int j = 0; j < opp.size(); j++) {
                                    if (roundPayoff) {
                                        long seed = 0x50484153454D4154L ^ (current.getTurns() * 0x9E3779B97F4A7C15L)
                                                ^ (player.getUuid().hashCode() * 31L) ^ (own.get(i) * 17L) ^ j;
                                        matrix[i][j] = search.phasePairRoundScore(current, player, own.get(i), opp.get(j), seed);
                                        if (Float.isNaN(matrix[i][j])) {
                                            throw new IllegalStateException("round payoff rejected pair " + own.get(i) + "/" + opp.get(j));
                                        }
                                    } else {
                                        MarsGame copy = new MarsGame(current);
                                        Player me = copy.getPlayerByUuid(player.getUuid());
                                        Player them = other(copy, me);
                                        pickPhaseProcessor.processTurn(new PhaseChoiceTurn(me.getUuid(), own.get(i)), copy);
                                        pickPhaseProcessor.processTurn(new PhaseChoiceTurn(them.getUuid(), opp.get(j)), copy);
                                        stateTransitionService.performStateTransferFromPhase(copy, 0);
                                        Player meAfter = copy.getPlayerByUuid(player.getUuid());
                                        matrix[i][j] = search.stateValue(copy, meAfter);
                                    }
                                }
                            }
                        } finally {
                            ScopedRandom.pop(rng);
                        }
                        pending[0] = new Pending(decision, own, opp, matrix,
                                System.identityHashCode(decision));
                    } catch (RuntimeException e) {
                        if (failureCount[0]++ == 0) {
                            System.out.println("[PHASEMATRIX-FAIL] " + e);
                            e.printStackTrace(System.out);
                        }
                    }
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
                    Pending p = pending[0];
                    if (p == null || p.key() != System.identityHashCode(decision) || p.matrix() == null) {
                        return;
                    }
                    pending[0] = null;
                    int chosenId = decision.candidates().get(index).id();
                    int chosen = p.own().indexOf(chosenId);
                    if (chosen < 0) {
                        return;
                    }
                    int ownN = p.own().size();
                    int oppN = p.opp().size();
                    double chosenWorst = Double.POSITIVE_INFINITY;
                    double chosenMean = 0;
                    for (int j = 0; j < oppN; j++) {
                        chosenWorst = Math.min(chosenWorst, p.matrix()[chosen][j]);
                        chosenMean += p.matrix()[chosen][j];
                    }
                    chosenMean /= oppN;
                    double maximin = Double.NEGATIVE_INFINITY;
                    double bestUniform = Double.NEGATIVE_INFINITY;
                    int bestWorstId = chosenId;
                    for (int i = 0; i < ownN; i++) {
                        double worst = Double.POSITIVE_INFINITY;
                        double mean = 0;
                        for (int j = 0; j < oppN; j++) {
                            worst = Math.min(worst, p.matrix()[i][j]);
                            mean += p.matrix()[i][j];
                        }
                        mean /= oppN;
                        if (worst > maximin || (worst == maximin && mean > 0)) {
                            maximin = worst;
                            bestWorstId = p.own().get(i);
                        }
                        bestUniform = Math.max(bestUniform, mean);
                    }
                    Row row = new Row(gameIndex, current.getTurns(),
                            player.getUuid(), chosenId, bestWorstId, chosenWorst, chosenMean,
                            maximin, bestUniform, maximin - chosenWorst, bestUniform - chosenMean,
                            ownN, oppN);
                    rows.add(row);
                    perGame[0]++;
                    if (perGame[0] == 1) {
                        capturedGames[0]++;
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
                "[PHASEMATRIX] states=%d games=%d meanChosenWorst=%.4f meanMaximin=%.4f exploitGap=%.4f "
                        + "uniformRegret=%.4f argmaxDisagree=%.2f%n",
                report.states(), report.games(), report.meanChosenWorstCase(), report.meanMaximin(),
                report.meanExploitGap(), report.meanUniformRegret(), report.argmaxDisagreement());
        return report;
    }

    static Report summarize(List<Row> rows, int games, int capturedGames, Path out) {
        int n = rows.size();
        double chosenWorst = rows.stream().mapToDouble(Row::chosenWorstCase).average().orElse(0);
        double maximin = rows.stream().mapToDouble(Row::maximin).average().orElse(0);
        double exploit = rows.stream().mapToDouble(Row::exploitGap).average().orElse(0);
        double regret = rows.stream().mapToDouble(Row::uniformRegret).average().orElse(0);
        double disagree = n == 0 ? 0 : rows.stream().filter(r -> r.chosenId() != r.bestWorstCaseId()).count() / (double) n;
        return new Report(n, games, capturedGames, chosenWorst, maximin, exploit, regret, disagree, out.toString());
    }

    private static Player other(MarsGame game, Player me) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(me.getUuid())).findFirst().orElseThrow();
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
