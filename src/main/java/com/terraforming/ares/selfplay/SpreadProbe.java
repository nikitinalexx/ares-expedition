package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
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
 * Offline property (a) of the hand-visible value: can the critic tell the candidates of a menu apart?
 * <p>
 * On real decisions it prices EVERY candidate twice (two determinisation seeds) and reports the spread across the
 * candidates against the noise of the same candidate between the seeds. The spread is what a ranking needs; the noise is
 * what the determinisation contributes. For the card menus the spread must exceed the noise on the unmasked value; the
 * masked value can only see the hand aggregates, not the card identity.
 * <p>
 * Usage: {@code -Dares.agent.valueModel=<dir> --mode spread --type DRAFT_CARDS --states 200}.
 */
@Component
@RequiredArgsConstructor
public class SpreadProbe {

    public record Row(int position, String type, int candidates, double spread, double noise) {
    }

    public record Report(int states, int typeStates, String type, double meanSpread, double meanNoise,
                         double discriminatingShare, String out) {
    }

    private static final long SEED_A = 20261129L;
    private static final long SEED_B = 20261130L;
    private static final ThreadLocal<Boolean> IN_EVAL = ThreadLocal.withInitial(() -> false);

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final OnePlySearch search;

    public Report run(Path out, int statesWanted, DecisionType type, int maxGames) throws Exception {
        Set<String> seen = new HashSet<>();
        List<Row> rows = new ArrayList<>();
        int games = 0;
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            MarsGame game = newGame();
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || IN_EVAL.get() || decision.type() != type
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return -1;
                    }
                    IN_EVAL.set(true);
                    try {
                        double min = Double.POSITIVE_INFINITY;
                        double max = Double.NEGATIVE_INFINITY;
                        double noise = 0;
                        for (var candidate : decision.candidates()) {
                            MarsGame copy = new MarsGame(current);
                            Player me = copy.getPlayerByUuid(player.getUuid());
                            double a = search.evaluateCandidate(new MarsGame(copy), me, candidate.id(), type, SEED_A);
                            double b = search.evaluateCandidate(new MarsGame(copy), me, candidate.id(), type, SEED_B);
                            if (!Double.isFinite(a) || !Double.isFinite(b)) {
                                continue;
                            }
                            min = Math.min(min, a);
                            max = Math.max(max, a);
                            noise = Math.max(noise, Math.abs(a - b));
                        }
                        if (Double.isFinite(min) && Double.isFinite(max)) {
                            rows.add(new Row(rows.size() + 1, type.name(), decision.candidates().size(),
                                    max - min, noise));
                        }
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
        double spread = rows.stream().mapToDouble(Row::spread).average().orElse(0);
        double noise = rows.stream().mapToDouble(Row::noise).average().orElse(0);
        double share = rows.isEmpty() ? 0
                : rows.stream().filter(r -> r.spread() > 2 * Math.max(r.noise(), 1e-9)).count() / (double) rows.size();
        Report report = new Report(rows.size(), rows.size(), type.name(), spread, noise, share, out.toString());
        System.out.printf(java.util.Locale.ROOT,
                "[SPREAD] %s: %d states, mean spread %.4f, mean noise %.4f, spread > 2x noise on %.0f %% %n",
                type, rows.size(), spread, noise, 100 * share);
        return report;
    }

    private static String ids(Decision decision) {
        StringBuilder sb = new StringBuilder();
        for (var candidate : decision.candidates()) {
            sb.append(candidate.id()).append(',');
        }
        return sb.toString();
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
