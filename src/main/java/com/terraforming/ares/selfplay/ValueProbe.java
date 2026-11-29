package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.MlpValueModel;
import com.terraforming.ares.services.agent.ObservationBuilder;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Offline property (0) of the hand-visible value: the ENGINE-built toggle.
 * <p>
 * The pack-based probes set the `cards:in_my_hand_*` bit but leave the hand aggregates stale, which is an input the net
 * never saw. This tool captures real states and adds a card THROUGH THE ENGINE (hand, tags, colours, prices, affordability
 * all rebuilt by {@code ObservationBuilder}), then reads V. It also prices the sell floor (+3 MC) in the same state and
 * swaps the card for another, which is the identity-specific test a level-only probe cannot give.
 * <p>
 * Usage: {@code --mode valueprobe --type PICK_PHASE --states 300 --cards 6,4 --model <value dir>}.
 */
@Component
@RequiredArgsConstructor
public class ValueProbe {

    public record Row(int game, String type, int turns, double dCardA, double dCardB, double dMc,
                      String cardA, String cardB) {
    }

    public record Report(int states, String type, double meanA, double meanB, double meanMc, double meanSwap,
                         String out) {
    }

    private static final ThreadLocal<Boolean> IN_EVAL = ThreadLocal.withInitial(() -> false);

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final ObservationBuilder observationBuilder;
    private final CardService cardService;

    public Report run(Path out, DecisionType type, int statesWanted, int cardA, int cardB, String modelDir,
                      int maxGames, int perGame) throws Exception {
        MlpValueModel model = MlpValueModel.load(Path.of(modelDir));
        if (model.obsSize() != ObservationBuilder.size()) {
            throw new IllegalStateException("the model expects " + model.obsSize() + " values, the encoder builds "
                    + ObservationBuilder.size());
        }
        Set<String> seen = new HashSet<>();
        List<Row> rows = new ArrayList<>();
        int games = 0;
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            // One state per game by default, at a random turn: 300 states inside 8 games is an 8-sample estimate.
            final int targetTurn = 1 + new java.util.Random(gameIndex * 31L).nextInt(20);
            final int[] perGameCount = {0};
            final boolean[] done = {false};
            MarsGame game = newGame();
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || IN_EVAL.get() || decision.type() != type
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted
                            || current.getTurns() < targetTurn || perGameCount[0] >= perGame) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation());
                    if (!seen.add(key)) {
                        return -1;
                    }
                    MarsGame copy = new MarsGame(current);
                    Player me = copy.getPlayerByUuid(player.getUuid());
                    if (me == null || me.getHand().getCards().contains(cardA) || me.getHand().getCards().contains(cardB)) {
                        return -1;
                    }
                    IN_EVAL.set(true);
                    try {
                        double base = model.logit(observationBuilder.build(copy, me));
                        double a = withCard(current, player.getUuid(), cardA, model) - base;
                        double b = withCard(current, player.getUuid(), cardB, model) - base;
                        double m = withMc(current, player.getUuid(), 3, model) - base;
                        rows.add(new Row(gameIndex, type.name(), current.getTurns(), a, b, m,
                                name(cardA), name(cardB)));
                        perGameCount[0]++;
                        done[0] = true;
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
                simulation.processSimulation(game, g -> {
                    if (done[0]) {
                        throw new StopPlayout();
                    }
                });
            } catch (StopPlayout stop) {
                // the state is captured; the rest of the game is not needed
            } finally {
                DecisionProbe.set(previous);
            }
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        double a = rows.stream().mapToDouble(Row::dCardA).average().orElse(0);
        double b = rows.stream().mapToDouble(Row::dCardB).average().orElse(0);
        double m = rows.stream().mapToDouble(Row::dMc).average().orElse(0);
        Report report = new Report(rows.size(), type.name(), a, b, m, b - a, out.toString());
        System.out.printf(java.util.Locale.ROOT,
                "[VALUEPROBE] %s: %d states, dV(%s) %+.5f, dV(%s) %+.5f, dV(+3 MC) %+.5f, swap %+.5f%n",
                type, rows.size(), name(cardA), a, name(cardB), b, m, b - a);
        return report;
    }

    private double withCard(MarsGame game, String uuid, int card, MlpValueModel model) {
        MarsGame copy = new MarsGame(game);
        Player me = copy.getPlayerByUuid(uuid);
        me.getHand().addCard(card);
        return model.logit(observationBuilder.build(copy, me));
    }

    private double withMc(MarsGame game, String uuid, int delta, MlpValueModel model) {
        MarsGame copy = new MarsGame(game);
        Player me = copy.getPlayerByUuid(uuid);
        me.setMc(me.getMc() + delta);
        return model.logit(observationBuilder.build(copy, me));
    }

    private String name(int id) {
        var card = cardService.getCard(id);
        return card == null ? String.valueOf(id) : card.getClass().getSimpleName();
    }

    /** A single-state capture stops the game after the row: 300 states inside 8 games is not an estimate. */
    private static final class StopPlayout extends RuntimeException {
        StopPlayout() {
            super(null, null, false, false);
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
