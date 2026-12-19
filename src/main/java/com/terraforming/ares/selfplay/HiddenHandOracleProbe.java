package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.OnePlySearch;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Hidden-hand oracle headroom probe at the search determinization layer (independent critic L943).
 * For a real decision state, compares candidate scores/choices with a uniform determinized hidden hand and
 * with the opponent's true hand multiset restored after the same determinization (deck/oceans/corporations
 * remain randomized), then evaluates both chosen actions under a fresh uniform determinized evaluation seed.
 * Diagnostic only; no serving change, no training.
 */
@Component
@RequiredArgsConstructor
public class HiddenHandOracleProbe {
    public record Row(int game, int turn, String seat, DecisionType type,
                      int uniformId, int oracleId, boolean disagree,
                      double uniformTop, double oracleTop,
                      double pairedEvalGain, int candidates) {
    }

    public record Report(int states, int games, int capturedGames, double disagreement,
                         double meanUniformTop, double meanOracleTop, double meanPairedEvalGain,
                         double sePairedEvalGain, double positiveShare, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final OnePlySearch search;
    private static final ThreadLocal<Boolean> IN_EVAL = ThreadLocal.withInitial(() -> false);

    public Report run(Path out, DecisionType type, int statesWanted, int maxGames, int maxPerGame) throws Exception {
        List<Row> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int[] capturedGames = {0};
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            MarsGame game = newGame();
            int[] perGame = {0};
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || IN_EVAL.get() || decision.type() != type
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted
                            || perGame[0] >= maxPerGame) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return -1;
                    }
                    IN_EVAL.set(true);
                    try {
                        List<Integer> ids = new ArrayList<>();
                        for (var c : decision.candidates()) {
                            if (type == DecisionType.BUILD_CARD && c.id() == BuildCardDecisions.STOP) {
                                continue;
                            }
                            ids.add(c.id());
                        }
                        if (ids.size() < 2) {
                            return -1;
                        }
                        Player other = current.getPlayerUuidToPlayer().values().stream()
                                .filter(p -> !p.getUuid().equals(player.getUuid())).findFirst().orElseThrow();
                        long seed = 0x48494444454E4F52L ^ (current.getTurns() * 0x9E3779B97F4A7C15L)
                                ^ (player.getUuid().hashCode() * 31L) ^ type.ordinal();
                        MarsGame uniform = new MarsGame(current);
                        Determinizer.shuffle(uniform, player.getUuid(), seed);
                        MarsGame oracle = new MarsGame(uniform);
                        oracleRestoreTrueHand(current, oracle, other.getUuid(), seed);
                        double[] u = new double[ids.size()];
                        double[] o = new double[ids.size()];
                        int uBest = -1, oBest = -1;
                        for (int i = 0; i < ids.size(); i++) {
                            u[i] = search.evaluatePreparedCandidate(new MarsGame(uniform), player, ids.get(i), type, seed);
                            o[i] = search.evaluatePreparedCandidate(new MarsGame(oracle), player, ids.get(i), type, seed);
                            if (!Double.isFinite(u[i]) || !Double.isFinite(o[i])) {
                                continue;
                            }
                            if (uBest < 0 || u[i] > u[uBest]) uBest = i;
                            if (oBest < 0 || o[i] > o[oBest]) oBest = i;
                        }
                        if (uBest < 0 || oBest < 0) {
                            return -1;
                        }
                        int uId = ids.get(uBest);
                        int oId = ids.get(oBest);
                        double paired = 0;
                        if (uId != oId) {
                            long evalSeed = seed ^ 0xA5A5_5A5A_1234_5678L;
                            MarsGame evalUniform = new MarsGame(current);
                            Determinizer.shuffle(evalUniform, player.getUuid(), evalSeed);
                            double vu = search.evaluatePreparedCandidate(new MarsGame(evalUniform), player, uId, type, evalSeed);
                            double vo = search.evaluatePreparedCandidate(new MarsGame(evalUniform), player, oId, type, evalSeed);
                            if (Double.isFinite(vu) && Double.isFinite(vo)) {
                                paired = vo - vu;
                            }
                        }
                        rows.add(new Row(gameIndex, current.getTurns(), player.getUuid(), type,
                                uId, oId, uId != oId, u[uBest], o[oBest], paired, ids.size()));
                        perGame[0]++;
                        if (perGame[0] == 1) {
                            capturedGames[0]++;
                        }
                    } catch (RuntimeException ignored) {
                        // diagnostic must not alter the game
                    } finally {
                        IN_EVAL.set(false);
                    }
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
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
                "[HIDDENHAND] type=%s states=%d games=%d disagree=%.2f topUniform=%.4f topOracle=%.4f "
                        + "pairedGain=%+.4f se=%.4f positive=%.2f%n",
                type, report.states(), report.games(), report.disagreement(), report.meanUniformTop(),
                report.meanOracleTop(), report.meanPairedEvalGain(), report.sePairedEvalGain(),
                report.positiveShare());
        return report;
    }

    static Report summarize(List<Row> rows, int games, int capturedGames, Path out) {
        int n = rows.size();
        double disagree = n == 0 ? 0 : rows.stream().filter(Row::disagree).count() / (double) n;
        double uTop = rows.stream().mapToDouble(Row::uniformTop).average().orElse(0);
        double oTop = rows.stream().mapToDouble(Row::oracleTop).average().orElse(0);
        List<Row> paired = rows.stream().filter(Row::disagree).toList();
        double mean = paired.stream().mapToDouble(Row::pairedEvalGain).average().orElse(0);
        double sd = paired.size() < 2 ? 0 : Math.sqrt(paired.stream()
                .mapToDouble(r -> (r.pairedEvalGain() - mean) * (r.pairedEvalGain() - mean)).sum() / (paired.size() - 1));
        double se = paired.isEmpty() ? 0 : sd / Math.sqrt(paired.size());
        double pos = paired.isEmpty() ? 0 : paired.stream().filter(r -> r.pairedEvalGain() > 0).count() / (double) paired.size();
        return new Report(n, games, capturedGames, disagree, uTop, oTop, mean, se, pos, out.toString());
    }

    /**
     * Restores the true opponent hand while preserving the uniform world's shared random priority order for every
     * remaining unseen card: the oracle deck is the uniform pool (hand + deck in shuffled order) with the true hand
     * removed, never re-shuffled. That couples uniform and oracle on the same permutation P so the comparison isolates
     * hidden-hand information instead of independent deck draws. Package-private for regression testing.
     */
    static void oracleRestoreTrueHand(MarsGame original, MarsGame prepared, String oppUuid, long seed) {
        // The seed is kept in the signature for the regression harness; the coupling uses the uniform pool order P
        // itself and must not draw another shuffle.
        Player origOpp = original.getPlayerByUuid(oppUuid);
        Player prepOpp = prepared.getPlayerByUuid(oppUuid);
        List<Integer> trueHand = new ArrayList<>(origOpp.getHand().getCards());
        List<Integer> pool = new ArrayList<>(prepOpp.getHand().getCards());
        pool.addAll(prepared.getProjectsDeck().getCards());
        for (Integer id : trueHand) {
            if (!pool.remove(id)) {
                throw new IllegalStateException("true hand card " + id + " missing from determinized unseen pool");
            }
        }
        prepOpp.getHand().getCards().clear();
        prepOpp.getHand().getCards().addAll(trueHand);
        prepared.getProjectsDeck().getCards().clear();
        prepared.getProjectsDeck().getCards().addAll(pool);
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
