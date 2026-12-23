package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 22: rankThis STOP gate uses the type-specific stopId; STANDARD_ACTION STOP id 0 is live, other types unchanged. */
class StandardActionStopGateTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
            "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.pairs", "ares.agent.search.symmetric", "ares.agent.search.phasePlayout",
            "ares.agent.search.rank", "ares.agent.search.determinize", "ares.agent.search.junkGate",
            "ares.agent.search.explore.stop", "ares.agent.search.mustBuild", "ares.agent.search.stopMargin",
            "ares.agent.search.policyChoice", "ares.agent.search.fullTypes"
    };

    @Autowired GameService gameService;
    @Autowired MarsContextProvider marsContextProvider;
    @Autowired SimulationProcessorService simulation;
    @Autowired WinPointsService winPointsService;
    @Autowired CardService cardService;
    @Autowired ObservationBuilder observationBuilder;
    @Autowired BuildInputDecisions buildInputDecisions;
    @Autowired BuildPaymentDecisions buildPaymentDecisions;
    @Autowired BlueInputDecisions blueInputDecisions;
    @Autowired BlueActionDecisions blueActionDecisions;
    @Autowired HandCardDecisions handCardDecisions;
    @Autowired AiTurnService aiTurnService;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired PickCorporationProcessor pickCorporationProcessor;
    @Autowired CorporationDecisions corporationDecisions;
    @Autowired CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    @Autowired AiCardBuildParamsService buildParamsService;
    @Autowired AiCardActionHelper actionHelper;
    @Autowired CardResourceService cardResourceService;
    @Autowired PickPhaseDecisions pickPhaseDecisions;
    @Autowired StandardActionDecisions standardActionDecisions;
    @Autowired AgentDecisionService agentDecisionService;

    private static final class FixedPolicy extends NeuralPolicy {
        private final int index;

        FixedPolicy(int index) {
            super();
            this.index = index;
        }

        @Override
        public int choose(Decision decision, boolean strongAnswer) {
            return index;
        }
    }

    private OnePlySearch searchWith(NeuralPolicy policy) {
        return new OnePlySearch(observationBuilder, policy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, blueActionDecisions, handCardDecisions, aiTurnService, cardService,
                stateTransitionService, pickPhaseProcessor, pickCorporationProcessor, corporationDecisions,
                collectIncomeTurnProcessor, simulation, winPointsService, buildParamsService, actionHelper,
                cardResourceService, pickPhaseDecisions);
    }

    private MarsGame phaseThree() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            while (player.getNextTurn() != null) {
                player.removeNextTurn();
            }
            player.getBuilds().clear();
        }
        return game;
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals(name)).findFirst().orElseThrow();
    }

    private <T> void withProps(ThrowingRunnable body) throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.junkGate", "MULLIGAN");
            System.setProperty("ares.agent.search.junkMargin", "117");
            body.run();
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, before.get(name));
                }
            }
        }
    }

    @FunctionalInterface
    private interface ThrowingRunnable {
        void run() throws Exception;
    }

    @Test
    void stopIdMappingIsTypeSpecificAndOtherTypesKeepOldStopId() {
        assertEquals(0, OnePlySearch.stopIdOf(DecisionType.STANDARD_ACTION));
        assertEquals(StandardActionDecisions.STOP, OnePlySearch.stopIdOf(DecisionType.STANDARD_ACTION));
        for (DecisionType type : DecisionType.values()) {
            if (type != DecisionType.STANDARD_ACTION) {
                assertEquals(65535, OnePlySearch.stopIdOf(type), "non-STANDARD_ACTION type " + type);
            }
        }
        assertTrue(OnePlySearch.isStopId(DecisionType.STANDARD_ACTION, 0));
        assertFalse(OnePlySearch.isStopId(DecisionType.STANDARD_ACTION, 65535));
        assertFalse(OnePlySearch.isStopId(DecisionType.BUILD_CARD, 0));
        assertTrue(OnePlySearch.isStopId(DecisionType.BUILD_CARD, 65535));
        assertFalse(OnePlySearch.isStopId(DecisionType.PICK_PHASE, 0));
    }

    @Test
    void standardActionPolicyStop0ReturnsStopAndNonStopPolicyReturnsValueBestCard() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        withProps(() -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            player.setMc(40);
            player.setHeat(20);
            player.setPlants(20);
            List<TurnType> possible = gameService.getPossibleTurns(game, player.getUuid());
            List<StandardActionChoice> choices = standardActionDecisions.options(game, player, possible);
            Decision decision = standardActionDecisions.decision(game, player, choices);
            assertEquals(DecisionType.STANDARD_ACTION, decision.type());
            assertTrue(decision.candidates().size() >= 2, "menu must offer STOP and at least one action");
            int stopIndex = -1;
            int nonStopIndex = -1;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == StandardActionDecisions.STOP) {
                    stopIndex = i;
                } else if (nonStopIndex < 0) {
                    nonStopIndex = i;
                }
            }
            assertTrue(stopIndex >= 0 && nonStopIndex >= 0);

            OnePlySearch stopSearch = searchWith(new FixedPolicy(stopIndex));
            int chosenStop = stopSearch.choose(decision, game, player);
            assertEquals(stopIndex, chosenStop,
                    "STANDARD_ACTION policy STOP id0 must win the rankThis stop gate");
            assertNotNull(SearchScores.take(decision), "scores published before the STOP early return");

            OnePlySearch actSearch = searchWith(new FixedPolicy(nonStopIndex));
            int chosenAct = actSearch.choose(decision, game, player);
            assertTrue(chosenAct >= 0 && chosenAct < decision.candidates().size());
            assertTrue(decision.candidates().get(chosenAct).id() != StandardActionDecisions.STOP,
                    "non-STOP policy argmax must return the V-best non-STOP action");
        });
    }

    @Test
    void standardActionCountOneStopOnlyMenuIsUnchanged() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        withProps(() -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            Decision decision = new Decision(DecisionType.STANDARD_ACTION, player.getUuid(), new float[ObservationBuilder.size()],
                    List.of(new Candidate(StandardActionDecisions.STOP, new float[20])));
            int chosen = searchWith(new FixedPolicy(0)).choose(decision, game, player);
            assertEquals(0, chosen, "a count==1 STOP-only STANDARD_ACTION menu stays STOP");
        });
    }

    @Test
    void agentDecisionServiceStandardActionReturnsEmptyForPolicyStopAndSpendsForNonStop() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        withProps(() -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            player.setMc(40);
            player.setHeat(20);
            player.setPlants(20);
            List<TurnType> possible = gameService.getPossibleTurns(game, player.getUuid());
            Decision decision = standardActionDecisions.decision(game, player,
                    standardActionDecisions.options(game, player, possible));
            int stopIndex = -1;
            int nonStopIndex = -1;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == StandardActionDecisions.STOP) {
                    stopIndex = i;
                } else if (nonStopIndex < 0) {
                    nonStopIndex = i;
                }
            }
            assertTrue(stopIndex >= 0 && nonStopIndex >= 0);
            java.lang.reflect.Field searchField = AgentDecisionService.class.getDeclaredField("onePlySearch");
            searchField.setAccessible(true);
            Object original = searchField.get(agentDecisionService);
            try {
                searchField.set(agentDecisionService, searchWith(new FixedPolicy(stopIndex)));
                assertTrue(agentDecisionService.standardAction(game, player, possible).isEmpty(),
                        "policy-STOP on STANDARD_ACTION must reach the consumer as Optional.empty()");
                searchField.set(agentDecisionService, searchWith(new FixedPolicy(nonStopIndex)));
                assertTrue(agentDecisionService.standardAction(game, player, possible).isPresent(),
                        "non-STOP policy must yield an actual standard action");
            } finally {
                searchField.set(agentDecisionService, original);
            }
        });
    }
}
