package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BlueInputDecisions;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.agent.SearchScores;
import com.terraforming.ares.services.agent.StandardActionDecisions;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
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
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 24 replay diagnostic tests: hook semantics, matched gap/tie, all-unscored, deployed STOP, args/out refusal. */
class RelabelVgapDiagnosticTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.pairs", "ares.agent.search.symmetric", "ares.agent.search.phasePlayout",
            "ares.agent.search.rank", "ares.agent.search.determinize", "ares.agent.search.junkGate",
            "ares.agent.search.fullTypes", "ares.agent.search.policyChoice", "ares.agent.search.stopMargin",
            "ares.agent.search.mustBuild"
    };

    @Autowired GameService gameService;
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

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static Decision menu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[20];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.STANDARD_ACTION, "u", new float[ObservationBuilder.size()], candidates);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withSearch(NeuralPolicy policy, Body body) throws Exception {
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
            System.setProperty("ares.agent.search.symmetric", "true");
            System.setProperty("ares.agent.search.junkGate", "MULLIGAN");
            body.run(searchWith(policy));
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
    void hookTargetTurnMatchesRelabelGreedySeeding() {
        for (long seed : new long[]{7L, 12345L, 999999L}) {
            RelabelVgapDiagnostic.Hook hook = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), null, () -> false,
                    1.0, seed, 1, 20);
            RelabelGreedy.ExploreCapture cap = new RelabelGreedy.ExploreCapture(DecisionType.STANDARD_ACTION, 1.0,
                    seed, () -> false, 0, (d, g, p) -> true, 1, 20, true);
            assertEquals(cap.targetTurn, hook.targetTurn);
        }
    }

    @Test
    void hookCapturesMatchedGapStrictTieUnscoredAndRejectedStop() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        withSearch(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            // STOP label row: menu [STOP0, ACT10]; policy non-stop index1; scores bestAct=matched-1 -> gap<0
            Decision d = menu(StandardActionDecisions.STOP, 10);
            float matched = search.diagnosticMatchedStopScore(game, player, d.observation());
            float raw = matched + 1000f;
            SearchScores.put(d, new float[]{raw, matched - 1f});
            RelabelVgapDiagnostic.Hook hook = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), search, () -> false,
                    1.0, 7L, 1, 20);
            // bypass turn gate by setting captured fields via beforeChoice? use game turns 0 and targetTurn 1..20 may not match;
            // construct with minTurn=0,maxTurn=0 and rely on captured decision state? safer set target through constructor with same seed
            // and call beforeChoice only when game.getTurns()>=targetTurn; set turns via reflection not available: use minTurn=0,maxTurn=0
            RelabelVgapDiagnostic.Hook h = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), search, () -> false,
                    1.0, 7L, 0, 0);
            // game turns 0; targetTurn >=1; advance game turns via simulation state? use direct hook fields for unit logic:
            h.decision = d;
            h.capturedDecision = d;
            h.playerUuid = player.getUuid();
            h.turn = 5;
            h.seat = 0;
            h.menuIds = new int[]{0, 10};
            h.menuFeatures = new float[][]{new float[20], new float[20]};
            h.observation = d.observation().clone();
            h.stopIndex = 0;
            h.policyIndex = 1;
            h.policyId = 10;
            h.fired = true;
            h.captured = true;
            String uuid = player.getUuid();
            h.afterChoice(d, game, player, 1);
            assertTrue(h.afterSeen);
            assertNotNull(h.row);
            assertTrue(h.row.labelStop());
            assertEquals((double) raw, h.row.rawStopScore(), 1e-4);
            assertEquals((double) matched, h.row.matchedStopScore(), 1e-4);
            assertTrue(h.row.gap() < 0.0);
            // strict tie -> ACT
            Decision d2 = menu(StandardActionDecisions.STOP, 10);
            float matched2 = search.diagnosticMatchedStopScore(game, player, d2.observation());
            SearchScores.put(d2, new float[]{matched2 + 500f, matched2});
            RelabelVgapDiagnostic.Hook tie = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), search, () -> false,
                    1.0, 7L, 0, 0);
            tie.decision = d2; tie.capturedDecision = d2; tie.playerUuid = player.getUuid(); tie.turn = 5;
            tie.seat = 0; tie.menuIds = new int[]{0, 10};
            tie.menuFeatures = new float[][]{new float[20], new float[20]};
            tie.observation = d2.observation().clone(); tie.stopIndex = 0; tie.policyIndex = 1; tie.policyId = 10;
            tie.fired = true; tie.captured = true;
            tie.afterChoice(d2, game, player, 1);
            assertFalse(tie.row.labelStop());
            assertEquals(0.0, tie.row.gap());
            // all non-stop -Infinity with policy non-stop -> unscored, expected deployed=policyIndex
            Decision d3 = menu(StandardActionDecisions.STOP, 10);
            float matched3 = search.diagnosticMatchedStopScore(game, player, d3.observation());
            SearchScores.put(d3, new float[]{matched3, Float.NEGATIVE_INFINITY});
            RelabelVgapDiagnostic.Hook unscored = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), search, () -> false,
                    1.0, 7L, 0, 0);
            unscored.decision = d3; unscored.capturedDecision = d3; unscored.playerUuid = player.getUuid();
            unscored.turn = 5; unscored.seat = 0; unscored.menuIds = new int[]{0, 10};
            unscored.menuFeatures = new float[][]{new float[20], new float[20]};
            unscored.observation = d3.observation().clone(); unscored.stopIndex = 0; unscored.policyIndex = 1;
            unscored.policyId = 10; unscored.fired = true; unscored.captured = true;
            unscored.afterChoice(d3, game, player, 1);
            assertTrue(unscored.unscored);
            assertNull(unscored.row);
            // policy STOP0 -> deployed STOP0 rejected status
            Decision d4 = menu(StandardActionDecisions.STOP, 10);
            float matched4 = search.diagnosticMatchedStopScore(game, player, d4.observation());
            SearchScores.put(d4, new float[]{matched4 + 10f, matched4 - 2f});
            RelabelVgapDiagnostic.Hook rejected = new RelabelVgapDiagnostic.Hook(new FixedPolicy(0), search, () -> false,
                    1.0, 7L, 0, 0);
            rejected.decision = d4; rejected.capturedDecision = d4; rejected.playerUuid = player.getUuid();
            rejected.turn = 5; rejected.seat = 0; rejected.menuIds = new int[]{0, 10};
            rejected.menuFeatures = new float[][]{new float[20], new float[20]};
            rejected.observation = d4.observation().clone(); rejected.stopIndex = 0; rejected.policyIndex = 0;
            rejected.policyId = 0; rejected.fired = true; rejected.captured = true;
            rejected.afterChoice(d4, game, player, 0);
            assertTrue(rejected.rejectedDeployedStop);
            assertNull(rejected.row);
            // NaN loud
            Decision d5 = menu(StandardActionDecisions.STOP, 10);
            SearchScores.put(d5, new float[]{Float.NaN, 1f});
            RelabelVgapDiagnostic.Hook nan = new RelabelVgapDiagnostic.Hook(new FixedPolicy(1), search, () -> false,
                    1.0, 7L, 0, 0);
            nan.decision = d5; nan.capturedDecision = d5; nan.playerUuid = player.getUuid();
            nan.turn = 5; nan.seat = 0; nan.menuIds = new int[]{0, 10};
            nan.menuFeatures = new float[][]{new float[20], new float[20]};
            nan.observation = d5.observation().clone(); nan.stopIndex = 0; nan.policyIndex = 1; nan.policyId = 10;
            nan.fired = true; nan.captured = true;
            assertThrows(IllegalStateException.class, () -> nan.afterChoice(d5, game, player, 1));
        });
    }

    @Test
    void runRefusesExistingOutputAndBadArgs() throws Exception {
        Path dir = Path.of("C:/ares/tmp/coplan24");
        Files.createDirectories(dir);
        Path existing = dir.resolve("should_not_exist_vgap_test.json");
        Files.writeString(existing, "precious");
        try {
            RelabelVgapDiagnostic diag = new RelabelVgapDiagnostic(gameService, simulation, null, null);
            assertThrows(IllegalArgumentException.class, () -> diag.run(existing, 1, 1, 4110000L, 1, 20));
            assertEquals("precious", Files.readString(existing));
            Path fresh = dir.resolve("should_not_exist_vgap_args.json");
            if (Files.exists(fresh)) Files.delete(fresh);
            assertThrows(IllegalArgumentException.class, () -> diag.run(fresh, 0, 1, 4110000L, 1, 20));
            assertThrows(IllegalArgumentException.class, () -> diag.run(fresh, 1, 0, 4110000L, 1, 20));
            assertThrows(IllegalArgumentException.class, () -> diag.run(fresh, 1, 1, 4110000L, 20, 10));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
        }
    }
}
