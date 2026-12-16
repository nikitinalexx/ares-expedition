package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BlueInputDecisions;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * The fastest falsifier of "the line adds to this pipeline": how often does the line's chosen candidate differ from the
 * 1-ply choice on the SAME BUILD_CARD state? If the two agree on >=90 % of the states, the line cannot change the
 * result and a long match is not worth running (the review of 29/11).
 * <p>
 * The 1-ply and the line are two {@link OnePlySearch} instances over the same value/policy/critics, differing only in
 * the tree flags; the state comes from a product-vs-product game. Usage:
 * {@code --mode agreement --decisions 500 --games 200 --type BUILD_CARD --out FILE.json}.
 */
@Component
@RequiredArgsConstructor
public class ChoiceAgreement {

    public record Row(int flatId, int lineId, boolean same) {
    }

    public record Report(int captured, int same, double agreement, int games, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final ObservationBuilder observationBuilder;
    private final NeuralPolicy neuralPolicy;
    private final BuildInputDecisions buildInputDecisions;
    private final BuildPaymentDecisions buildPaymentDecisions;
    private final BlueInputDecisions blueInputDecisions;
    private final BlueActionDecisions blueActionDecisions;
    private final HandCardDecisions handCardDecisions;
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final StateTransitionService stateTransitionService;
    private final PickPhaseProcessor pickPhaseProcessor;
    private final PickCorporationProcessor pickCorporationProcessor;
    private final CorporationDecisions corporationDecisions;
    private final CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    private final WinPointsService winPointsService;
    private final AiCardBuildParamsService buildParamsService;
    private final com.terraforming.ares.services.CardResourceService cardResourceService;
    private final AiCardActionHelper actionHelper;

    /** True while the tool is evaluating the two searches: the hook must not capture THEIR simulated decisions. */
    private static final ThreadLocal<Boolean> IN_EVAL = ThreadLocal.withInitial(() -> false);

    public Report run(Path out, int decisions, int maxGames, DecisionType type, boolean flatTree,
                      com.terraforming.ares.services.agent.AgentDecisionService agent) throws Exception {
        // The two instances differ only in the tree flags; the properties are restored afterwards, because a leaked
        // `tree.turn=true` silently turns every LATER search in this JVM into the line (29/11 review).
        java.util.Map<String, String> before = new java.util.LinkedHashMap<>();
        for (String name : new String[]{"ares.agent.search.tree", "ares.agent.search.tree.turn",
                "ares.agent.search.tree.depth", "ares.agent.search.tree.breadth",
                "ares.agent.search.tree.iterations"}) {
            before.put(name, System.getProperty(name));
        }
        OnePlySearch flat;
        OnePlySearch line;
        try {
            System.setProperty("ares.agent.search.tree", flatTree ? "BUILD_CARD,PICK_PHASE" : "");
            System.setProperty("ares.agent.search.tree.turn", "false");
            flat = make();
            System.setProperty("ares.agent.search.tree", "BUILD_CARD,PICK_PHASE");
            System.setProperty("ares.agent.search.tree.turn", "true");
            System.setProperty("ares.agent.search.tree.depth", "2");
            System.setProperty("ares.agent.search.tree.breadth", "4");
            System.setProperty("ares.agent.search.tree.iterations", "16");
            line = make();
        } finally {
            before.forEach((name, value) -> {
                if (value == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, value);
                }
            });
        }

        List<Row> rows = new ArrayList<>();
        int games = 0;
        while (rows.size() < decisions && games < maxGames) {
            games++;
            MarsGame game = newGame();
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    // Only the product's OWN decisions: skip the product search's internal simulations and the
                    // flat/line searches' rollouts (which run through the same probe on this thread).
                    if (agent.inSearch() || IN_EVAL.get()) {
                        return -1;
                    }
                    if (decision.type() == type && rows.size() < decisions) {
                        IN_EVAL.set(true);
                        try {
                            int flatIndex = flat.choose(decision, current, player);
                            int lineIndex = line.choose(decision, current, player);
                            if (flatIndex >= 0 && lineIndex >= 0
                                    && flatIndex < decision.candidates().size()
                                    && lineIndex < decision.candidates().size()) {
                                int flatId = decision.candidates().get(flatIndex).id();
                                int lineId = decision.candidates().get(lineIndex).id();
                                rows.add(new Row(flatId, lineId, flatId == lineId));
                            }
                        } finally {
                            IN_EVAL.set(false);
                        }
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
        int same = (int) rows.stream().filter(Row::same).count();
        double agreement = rows.isEmpty() ? 0 : (double) same / rows.size();
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        Report report = new Report(rows.size(), same, agreement, games, out.toString());
        System.out.printf("[AGREEMENT] %s: %d states, %d same, %.1f %% agreement over %d games%n",
                type, report.captured(), report.same(), 100.0 * report.agreement(), report.games());
        return report;
    }

    private final PickPhaseDecisions pickPhaseDecisions;

    private OnePlySearch make() {
        return new OnePlySearch(observationBuilder, neuralPolicy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, blueActionDecisions, handCardDecisions, aiTurnService, cardService, stateTransitionService,
                pickPhaseProcessor, pickCorporationProcessor, corporationDecisions, collectIncomeTurnProcessor,
                simulation, winPointsService, buildParamsService, actionHelper, cardResourceService, pickPhaseDecisions);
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
