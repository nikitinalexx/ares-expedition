package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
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
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 29 C.5: blue paired outcome capture/Force identity/free-blue interception/pre-Spring refusals. */
class BlueStopOutcomeDiagnosticTest extends EngineTestBase {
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
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        return game;
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static Decision menu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[BlueActionDecisions.CANDIDATE_FEATURES];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.PERFORM_BLUE_ACTION, "u",
                new float[ObservationBuilder.size()], candidates);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withSearch(NeuralPolicy policy, Body body) throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION");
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

    private static void setTurns(MarsGame game, int turns) throws Exception {
        java.lang.reflect.Field field = MarsGame.class.getDeclaredField("turns");
        field.setAccessible(true);
        field.setInt(game, turns);
    }

    @Test
    void deployedStopAcceptedAndUnscoredMenuSkippedToNextEligible() throws Exception {
        withSearch(new FixedPolicy(0), search -> {
            MarsGame game = game();
            setTurns(game, 5);
            Player player = named(game, "A");
            int turn = game.getTurns();
            int seat = RelabelGreedy.seatOf(player);
            float matched = search.diagnosticMatchedStopScore(game, player, new float[ObservationBuilder.size()]);
            Decision d = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(d, new float[]{matched - 1f, matched});
            BlueStopOutcomeDiagnostic.Hook hook = new BlueStopOutcomeDiagnostic.Hook(
                    new FixedPolicy(0), search, () -> false, 4910001L * 31, 1, 20);
            BlueStopOutcomeDiagnostic.Hook direct = new BlueStopOutcomeDiagnostic.Hook(
                    new FixedPolicy(0), search, () -> false, 4910001L * 31, turn, turn);
            direct.beforeChoice(d, game, player);
            direct.afterChoice(d, game, player, 1); // deployed STOP is accepted, never rejected
            assertTrue(direct.captured);
            assertNotNull(direct.snapshot);
            assertEquals(turn, direct.capture.turn);
            assertEquals(seat, direct.capture.seat);
            assertTrue(direct.capture.labelStop);
            assertTrue(direct.capture.deployedIsStop);
            assertEquals(0, direct.stats.deployedLabelMismatch);
            assertEquals((double) matched, direct.capture.rawStopScore, 0.0);
            assertEquals(direct.capture.gapRaw, direct.capture.gap, 0.0);
            assertEquals(0, direct.stats.policyStopMenus);
            assertTrue(direct.capture.freeBlueActionEmpty);
            direct.finish();

            // Unscored menu (all non-STOP -Inf) is skipped; a later eligible menu in the same game can capture.
            BlueStopOutcomeDiagnostic.Hook skip = new BlueStopOutcomeDiagnostic.Hook(
                    new FixedPolicy(0), search, () -> false, 4910002L * 31, turn, turn);
            Decision un = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(un, new float[]{Float.NEGATIVE_INFINITY, matched});
            skip.beforeChoice(un, game, player);
            skip.afterChoice(un, game, player, 0);
            assertFalse(skip.captured);
            assertEquals(1, skip.stats.unscoredActMenus);
            Decision ok = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(ok, new float[]{matched + 5f, matched});
            skip.beforeChoice(ok, game, player);
            skip.afterChoice(ok, game, player, 0);
            assertTrue(skip.captured);
            assertFalse(skip.capture.labelStop);
            assertFalse(skip.capture.deployedIsStop);
            assertEquals(1, skip.stats.unscoredActMenus);
            skip.finish();
            hook.finish();
        });
    }

    @Test
    void forceMenuIdentityAndFreeBlueInterceptionFailLoud() {
        MarsGame game = game();
        Player player = named(game, "A");
        String uuid = player.getUuid();
        int turn = game.getTurns();
        int seat = RelabelGreedy.seatOf(player);
        int[] ids = {5, BlueActionDecisions.STOP};
        Decision good = menu(ids);
        BlueStopOutcomeDiagnostic.Force force = new BlueStopOutcomeDiagnostic.Force(
                BlueActionDecisions.STOP, uuid, turn, seat, ids, () -> false);
        assertEquals(1, force.beforeChoice(good, game, player));
        assertEquals(1, force.uses);
        assertEquals(0, force.menuMismatchErrors);

        BlueStopOutcomeDiagnostic.Force mismatch = new BlueStopOutcomeDiagnostic.Force(
                BlueActionDecisions.STOP, uuid, turn, seat, new int[]{6, BlueActionDecisions.STOP}, () -> false);
        assertThrows(IllegalStateException.class, () -> mismatch.beforeChoice(good, game, player));
        assertEquals(1, mismatch.menuMismatchErrors);
        assertEquals(0, mismatch.uses);

        // A free-blue intercept means choose/the hook is skipped and a later menu has different identity: caught.
        BlueStopOutcomeDiagnostic.Force later = new BlueStopOutcomeDiagnostic.Force(
                BlueActionDecisions.STOP, uuid, turn + 1, seat, ids, () -> false);
        assertThrows(IllegalStateException.class, () -> later.beforeChoice(good, game, player));
        assertEquals(1, later.menuMismatchErrors);

        BlueStopOutcomeDiagnostic.Force missing = new BlueStopOutcomeDiagnostic.Force(
                999, uuid, turn, seat, ids, () -> false);
        assertThrows(IllegalStateException.class, () -> missing.beforeChoice(good, game, player));
        assertEquals(1, missing.missingCandidateErrors);
        assertEquals(0, missing.uses);

        BlueStopOutcomeDiagnostic.Force busy = new BlueStopOutcomeDiagnostic.Force(
                BlueActionDecisions.STOP, uuid, turn, seat, ids, () -> true);
        assertEquals(-1, busy.beforeChoice(good, game, player));
        assertEquals(0, busy.uses);

        // Earlier decisions in the same turn attempt are replayed as no-ops so the captured blue menu is reached.
        BlueStopOutcomeDiagnostic.Force earlier = new BlueStopOutcomeDiagnostic.Force(
                BlueActionDecisions.STOP, uuid, turn, seat, ids, () -> false);
        Decision standard = new Decision(DecisionType.STANDARD_ACTION, uuid,
                new float[ObservationBuilder.size()],
                List.of(new Candidate(10, new float[20]), new Candidate(0, new float[20])));
        assertEquals(1, earlier.beforeChoice(standard, game, player));
        Decision sell = new Decision(DecisionType.SELL_CARDS, uuid, new float[ObservationBuilder.size()],
                List.of(new Candidate(5, new float[20]), new Candidate(65535, new float[20])));
        assertEquals(1, earlier.beforeChoice(sell, game, player));
        assertEquals(0, earlier.uses);
        assertEquals(1, earlier.beforeChoice(good, game, player));
        assertEquals(1, earlier.uses);
    }

    @Test
    void newModeArgumentsAreValidatedBeforeSpringAndExistingOutputRefused() throws Exception {
        Path dir = Files.createTempDirectory("bluestopoutcome_test");
        Path existing = dir.resolve("precious.json");
        Files.writeString(existing, "precious");
        try {
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome", "--out", existing.toString(), "--positions", "1",
                    "--worlds", "1", "--seed0", "4910001", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertEquals("precious", Files.readString(existing));
            Path fresh = dir.resolve("fresh.json");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome", "--out", fresh.toString(), "--positions", "0",
                    "--worlds", "1", "--seed0", "4910001", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome", "--out", fresh.toString(), "--positions", "1",
                    "--worlds", "1", "--seed0", "4910001", "--minTurn", "20", "--maxTurn", "1",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome", "--out", fresh.toString(), "--positions", "1",
                    "--worlds", "1", "--seed0", "4910001", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1", "--extra", "x"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(existing.getParent());
        }
    }
}
