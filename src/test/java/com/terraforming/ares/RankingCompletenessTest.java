package com.terraforming.ares;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.BuildDto;
import com.terraforming.ares.model.BuildType;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BlueInputDecisions;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionFile;
import com.terraforming.ares.services.agent.DecisionLogs;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.agent.SearchScores;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Review 49/49b: RANKING must contain policy-STOP decisions (SearchScores.put before rankThis early returns) and carry
 * seat provenance. No Assumptions skip: this fixture always runs and fails loudly if the local value model is absent.
 */
class RankingCompletenessTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
            "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.pairs", "ares.agent.search.symmetric", "ares.agent.search.phasePlayout",
            "ares.agent.search.rank", "ares.agent.search.determinize", "ares.agent.search.junkGate",
            "ares.agent.explore.stop"};

    @TempDir
    Path dir;

    @Autowired GameService gameService;
    @Autowired MarsContextProvider marsContextProvider;
    @Autowired SimulationProcessorService simulation;
    @Autowired WinPointsService winPointsService;
    @Autowired CardService cardService;
    @Autowired BuildCardDecisions buildCardDecisions;
    @Autowired DecisionLogs decisionLogs;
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
    @Autowired com.terraforming.ares.services.CardResourceService cardResourceService;
    @Autowired PickPhaseDecisions pickPhaseDecisions;
    @Autowired AgentDecisionService agentDecisionService;

    private static final class StopPolicy extends NeuralPolicy {
        private final int stopIndex;

        StopPolicy(int stopIndex) {
            super();
            this.stopIndex = stopIndex;
        }

        @Override
        public int choose(Decision decision, boolean strongAnswer) {
            return stopIndex;
        }
    }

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

    @Test
    void policyStopMenuPublishesRankingWithSeatAndChosenStop() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "BUILD_CARD");
            System.setProperty("ares.agent.search.rank", "true");

            MarsGame game = phaseOne();
            Player player = named(game, "A");
            player.setMc(60);
            player.setHeat(20);
            player.setPlants(20);
            List<Integer> cards = cardService.dealCards(game, 8);
            player.getHand().addCards(cards);
            Decision decision = buildCardDecisions.build(game, player);
            assertEquals(DecisionType.BUILD_CARD, decision.type());
            int stopIndex = -1;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == BuildCardDecisions.STOP) {
                    stopIndex = i;
                    break;
                }
            }
            assertTrue(stopIndex >= 0, "BUILD_CARD menu carries STOP");
            assertTrue(decision.candidates().size() > 1, "fixture offers at least one card so the policy-STOP branch is live");

            OnePlySearch search = searchWith(new StopPolicy(stopIndex));
            int chosen = search.choose(decision, game, player);
            assertEquals(stopIndex, chosen, "the stub policy STOP wins the rankThis stop gate");
            float[] scores = SearchScores.take(decision);
            assertNotNull(scores, "a policy-STOP decision must publish SearchScores before the rankThis early return");
            assertEquals(decision.candidates().size(), scores.length);

            // Writer half: recording this decision must emit a RANKING line with seat and chosen STOP index.
            decisionLogs.startRecording(dir);
            try {
                SearchScores.put(decision, scores);
                decisionLogs.record(game, player, decision, stopIndex);
                decisionLogs.finish(game);
            } finally {
                decisionLogs.stopRecording();
            }
            Path ranking = null;
            try (var files = Files.list(dir)) {
                ranking = files.filter(f -> f.getFileName().toString().startsWith("RANKING."))
                        .filter(f -> f.getFileName().toString().endsWith(".jsonl")).findFirst().orElse(null);
            }
            assertNotNull(ranking, "RANKING sidecar written");
            List<String> lines = Files.readAllLines(ranking, StandardCharsets.UTF_8);
            assertTrue(lines.size() >= 2, "header + scored line");
            ObjectMapper mapper = new ObjectMapper();
            JsonNode header = mapper.readTree(lines.get(0));
            assertTrue(header.has("breakdown"), "first line is the per-game breakdown header");
            JsonNode scored = null;
            for (String line : lines) {
                JsonNode node = mapper.readTree(line);
                if (node.has("step")) {
                    scored = node;
                    break;
                }
            }
            assertNotNull(scored, "one scored RANKING line for the recorded policy-STOP decision");
            assertEquals(0, scored.get("seat").asInt(), "seat provenance present");
            assertEquals(stopIndex, scored.get("chosen").asInt(), "RANKING records the policy-STOP choice");
            assertEquals("BUILD_CARD", scored.get("type").asText());
            assertEquals(decision.candidates().size(), scored.get("scores").size());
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

    @Test
    void stopExploreFlagForcesStopReturnsEmptyAndRecordsBinaryStop() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "BUILD_CARD");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.explore.stop", "BUILD_CARD:1.0");

            MarsGame game = phaseOne();
            Player player = named(game, "A");
            player.setMc(60);
            player.setHeat(20);
            player.setPlants(20);
            player.getHand().addCards(cardService.dealCards(game, 8));

            // AgentDecisionService is a Spring singleton constructed at startup with the default properties: swap its
            // OnePlySearch for a fresh instance constructed under the flag (no mocked dependency, real buildCard path).
            Field searchField = AgentDecisionService.class.getDeclaredField("onePlySearch");
            searchField.setAccessible(true);
            Object originalSearch = searchField.get(agentDecisionService);
            OnePlySearch flagged = searchWith(new StopPolicy(0));
            searchField.set(agentDecisionService, flagged);
            decisionLogs.startRecording(dir);
            boolean empty;
            try {
                empty = agentDecisionService.buildCard(game, player).isEmpty();
                decisionLogs.finish(game);
            } finally {
                decisionLogs.stopRecording();
                searchField.set(agentDecisionService, originalSearch);
            }
            assertTrue(empty, "forced STOP must make buildCard return Optional.empty()");
            Path chunk = null;
            try (var files = Files.list(dir)) {
                chunk = files.filter(f -> f.getFileName().toString().matches("BUILD_CARD\\.\\d+\\.ares"))
                        .sorted().findFirst().orElse(null);
            }
            assertNotNull(chunk, "binary BUILD_CARD chunk written");
            DecisionFile.Content content = DecisionFile.read(chunk);
            boolean sawStop = false;
            for (DecisionFile.Row row : content.rows()) {
                int[] ids = row.candidateIds();
                assertTrue(row.chosen() >= 0 && row.chosen() < ids.length);
                if (ids[row.chosen()] == BuildCardDecisions.STOP) {
                    sawStop = true;
                }
            }
            assertTrue(sawStop, "binary row chosen index must point at STOP (65535)");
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

    @Test
    void nonStopPolicyArgmaxReturnsTheValueRankedBestCardNotThePolicyIndex() {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture is required, no silent skip: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "BUILD_CARD");
            System.setProperty("ares.agent.search.rank", "true");
            MarsGame game = phaseOne();
            Player player = named(game, "A");
            player.setMc(60);
            player.setHeat(20);
            player.setPlants(20);
            player.getHand().addCards(cardService.dealCards(game, 8));
            Decision base = buildCardDecisions.build(game, player);
            java.util.List<com.terraforming.ares.services.agent.Candidate> realCards = new ArrayList<>();
            com.terraforming.ares.services.agent.Candidate stop = null;
            for (com.terraforming.ares.services.agent.Candidate c : base.candidates()) {
                if (c.id() == BuildCardDecisions.STOP) {
                    stop = c;
                } else {
                    realCards.add(c);
                }
            }
            assertTrue(realCards.size() >= 1 && stop != null, "fixture must offer a card and STOP");
            int nonStopIndex = 0;
            for (int i = 0; i < base.candidates().size(); i++) {
                if (base.candidates().get(i).id() != BuildCardDecisions.STOP) {
                    nonStopIndex = i;
                    break;
                }
            }
            int chosen = searchWith(new FixedPolicy(nonStopIndex)).choose(base, game, player);
            assertTrue(chosen >= 0 && chosen < base.candidates().size(),
                    "rankThis returns a legal menu index");
            assertTrue(base.candidates().get(chosen).id() != BuildCardDecisions.STOP,
                    "non-STOP policy argmax must return a non-STOP bestCard under the live rankThis gate");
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

    private MarsGame phaseOne() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        game.setStateType(StateType.BUILD_GREEN_PROJECTS, marsContextProvider.provide(game));
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            while (player.getNextTurn() != null) {
                player.removeNextTurn();
            }
            player.getBuilds().clear();
            player.getBuilds().add(new BuildDto(BuildType.GREEN));
        }
        return game;
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals(name)).findFirst().orElseThrow();
    }
}
