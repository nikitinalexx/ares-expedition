package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The line tree must answer on real states, and its two silent bugs must stay fixed (08/12).
 *
 * <p>The champion of 2026-11-29 was first credited to a "depth-2 line tree"; the line turned out to be dead code:
 * `treeTurnChoice` returned -1 on every decision because `backup` cleared the path `root()` read, and a new driver was built
 * per line so visits never accumulated (L279). A flag that is a no-op must fail a test, not a 4 000-game measurement - and
 * this test builds the search from SYSTEM properties (`@TestPropertySource` never reached `System.getProperty`, which is why
 * the first version of this check measured a search with no critics at all).
 */
class TreeFlagLivenessTest extends EngineTestBase {

    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_new_s1");

    private static final String[] TOUCHED = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2", "ares.agent.search.types",
            "ares.agent.search.rank", "ares.agent.search.tree", "ares.agent.search.tree.turn",
            "ares.agent.search.tree.depth", "ares.agent.search.tree.breadth", "ares.agent.search.tree.iterations",
            "ares.agent.search.debug"};

    @Autowired ObservationBuilder observationBuilder;
    @Autowired NeuralPolicy neuralPolicy;
    @Autowired BuildInputDecisions buildInputDecisions;
    @Autowired BuildPaymentDecisions buildPaymentDecisions;
    @Autowired BlueInputDecisions blueInputDecisions;
    @Autowired HandCardDecisions handCardDecisions;
    @Autowired AiTurnService aiTurnService;
    @Autowired CardService cardService;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired PickCorporationProcessor pickCorporationProcessor;
    @Autowired CorporationDecisions corporationDecisions;
    @Autowired CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    @Autowired SimulationProcessorService simulation;
    @Autowired WinPointsService winPointsService;
    @Autowired AiCardBuildParamsService buildParamsService;
    @Autowired AiCardActionHelper actionHelper;
    @Autowired GameService gameService;

    private OnePlySearch make() {
        return new OnePlySearch(observationBuilder, neuralPolicy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, handCardDecisions, aiTurnService, cardService, stateTransitionService,
                pickPhaseProcessor, pickCorporationProcessor, corporationDecisions, collectIncomeTurnProcessor,
                simulation, winPointsService, buildParamsService, actionHelper);
    }

    /** Runs {@code body} with the given agent properties, restoring the previous values afterwards. */
    private void withProps(Map<String, String> props, Runnable body) {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : TOUCHED) {
            before.put(name, System.getProperty(name));
        }
        try {
            for (String name : TOUCHED) {
                System.clearProperty(name);
            }
            props.forEach(System::setProperty);
            body.run();
        } finally {
            for (String name : TOUCHED) {
                String value = before.get(name);
                if (value == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, value);
                }
            }
        }
    }

    private static Map<String, String> base(boolean lineTurn) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", MODEL.toString());
        props.put("ares.agent.search.types", "BUILD_CARD");
        props.put("ares.agent.search.rank", "false");
        props.put("ares.agent.search.tree", "BUILD_CARD");
        props.put("ares.agent.search.tree.turn", Boolean.toString(lineTurn));
        props.put("ares.agent.search.tree.depth", "2");
        props.put("ares.agent.search.tree.breadth", "3");
        props.put("ares.agent.search.tree.iterations", "8");
        return props;
    }

    @Test
    void theLineAnswersOnEverySampledMenuAndCanDifferFromTheFlatPuct() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT_R, PlayerDifficulty.AGENT_R))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());

        List<Decision> decisions = new ArrayList<>();
        List<MarsGame> states = new ArrayList<>();
        List<Player> seats = new ArrayList<>();
        DecisionProbe.Hook hook = new DecisionProbe.Hook() {
            @Override
            public int beforeChoice(Decision decision, MarsGame current, Player player) {
                if (decisions.size() < 8 && decision.type() == DecisionType.BUILD_CARD
                        && decision.candidates().size() > 1) {
                    MarsGame copy = new MarsGame(current);
                    decisions.add(decision);
                    states.add(copy);
                    seats.add(copy.getPlayerByUuid(player.getUuid()));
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
        Assumptions.assumeTrue(!decisions.isEmpty(), "no BUILD_CARD decision in the game");

        int[] answers = new int[decisions.size()];
        int[] flat = new int[decisions.size()];
        withProps(base(true), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < decisions.size(); i++) {
                answers[i] = search.treeTurnChoice(decisions.get(i), states.get(i), seats.get(i));
            }
        });
        withProps(base(false), () -> {
            OnePlySearch flatSearch = make();
            for (int i = 0; i < decisions.size(); i++) {
                flat[i] = flatSearch.choose(decisions.get(i), states.get(i), seats.get(i));
            }
        });
        int answered = 0;
        int differ = 0;
        for (int i = 0; i < decisions.size(); i++) {
            if (answers[i] >= 0) {
                answered++;
                if (answers[i] != flat[i]) {
                    differ++;
                }
            }
        }
        System.out.println("[TREE-LIVE] " + decisions.size() + " menus, the line answered " + answered
                + ", differed from the flat PUCT on " + differ);
        assertTrue(answered == decisions.size(),
                "the depth-2 line answered " + answered + " of " + decisions.size() + ": a -1 is the dead code of L279, "
                        + "and this test is the only thing that can tell a repaired line from a silent no-op");
    }
}
