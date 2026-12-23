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
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 29 C.2/C.5: corrected blue labels, raw==matched milli identity, malformed STOP/premise/refusal. */
class BlueStopLabelCollectorTest extends EngineTestBase {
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

    @Test
    void actStopTieUnscoredRowsPinRawMatchedIdentityAndKeys() throws Exception {
        withSearch(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            float matched = search.diagnosticMatchedStopScore(game, player, new float[ObservationBuilder.size()]);
            assertTrue(Float.isFinite(matched));

            // ACT row: bestAct = matched + 10, policy non-stop, deployed ACT index 0.
            Decision act = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(act, new float[]{matched + 10f, matched});
            BlueStopLabelCollector.Hook hook = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            assertEquals(-1, hook.beforeChoice(act, game, player));
            hook.afterChoice(act, game, player, 0);
            assertEquals(1, hook.stats.rowsWritten);
            assertEquals(1, hook.stats.actLabels);
            assertEquals(0, hook.stats.stopLabels);
            assertEquals(0, hook.stats.unscoredActMenus);
            BlueStopLabelCollector.Row row = hook.stats.rows.get(0);
            assertEquals(49100L * 1_000_003L, row.gameKey());
            assertEquals(row.gameKey() * 100000L, row.positionKey());
            assertEquals(65535, row.menuIds()[1]);
            assertEquals(1, row.stopIndex());
            assertEquals((double) matched, row.rawStopScore(), 0.0);
            assertEquals((double) matched, row.matchedStopScore(), 0.0);
            assertEquals(row.gapRaw(), row.gap(), 0.0);
            assertEquals((float) (matched + 10f), (float) row.bestActScore(), 0.0);
            assertFalse(row.labelStop());
            assertFalse(row.deployedIsStop());
            assertTrue(row.freeBlueActionEmpty());
            assertEquals(0, row.bestActIndex());
            assertEquals(5, row.bestActId());

            // STOP row: bestAct = matched - 1, deployed STOP index 1 (policy still non-stop).
            Decision stop = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(stop, new float[]{matched - 1f, matched});
            hook.stats.rows.clear();
            hook.stats.rowsWritten = 0;
            hook.stats.actLabels = 0;
            hook.stats.stopLabels = 0;
            hook.stats.deployedStopMenus = 0;
            assertEquals(-1, hook.beforeChoice(stop, game, player));
            hook.afterChoice(stop, game, player, 1);
            BlueStopLabelCollector.Row stopRow = hook.stats.rows.get(0);
            assertEquals(row.positionKey() + 1, stopRow.positionKey(), "rowOrdinal advanced per eligible menu");
            assertTrue(stopRow.labelStop());
            assertTrue(stopRow.deployedIsStop());
            assertEquals(1, hook.stats.stopLabels);
            assertEquals(1, hook.stats.deployedStopMenus);
            assertTrue(stopRow.gap() < 0.0);

            // Tie -> strict tie ACT, deployed index 0, gap exactly 0.
            Decision tie = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(tie, new float[]{matched, matched});
            BlueStopLabelCollector.Hook tieHook = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            tieHook.beforeChoice(tie, game, player);
            tieHook.afterChoice(tie, game, player, 0);
            BlueStopLabelCollector.Row tieRow = tieHook.stats.rows.get(0);
            assertFalse(tieRow.labelStop());
            assertEquals(0.0, tieRow.gap(), 0.0);
            assertEquals(0.0, tieRow.gapRaw(), 0.0);
            assertEquals(1, tieHook.stats.actLabels);

            // All non-STOP -Infinity -> unscoredActMenus, no row, no stop label.
            Decision unscored = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(unscored, new float[]{Float.NEGATIVE_INFINITY, matched});
            BlueStopLabelCollector.Hook un = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            un.beforeChoice(unscored, game, player);
            un.afterChoice(unscored, game, player, 0);
            assertEquals(1, un.stats.eligibleMenus);
            assertEquals(1, un.stats.unscoredActMenus);
            assertEquals(0, un.stats.rowsWritten);
            assertEquals(0, un.stats.deployedStopMenus);
            assertEquals(0, un.stats.freeBlueActionRows);
            hook.finish();
        });
    }

    @Test
    void malformedStopInvalidScoresPremiseAndCountOneAreLoudOrSeparate() throws Exception {
        withSearch(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            BlueStopLabelCollector.Hook h = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            assertThrows(IllegalStateException.class, () -> h.beforeChoice(menu(5, 6), game, player));
            assertEquals(1, h.stats.malformedStopMenus);
            BlueStopLabelCollector.Hook h2 = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            assertThrows(IllegalStateException.class, () -> h2.beforeChoice(
                    menu(5, BlueActionDecisions.STOP, BlueActionDecisions.STOP), game, player));
            assertEquals(1, h2.stats.malformedStopMenus);

            Decision single = menu(BlueActionDecisions.STOP);
            BlueStopLabelCollector.Hook singleHook = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            assertEquals(-1, singleHook.beforeChoice(single, game, player));
            singleHook.afterChoice(single, game, player, 0);
            singleHook.finish();
            assertEquals(1, singleHook.stats.count1StopOnlyMenus);
            assertEquals(0, singleHook.stats.rowsWritten);
            assertEquals(0, singleHook.stats.policyStopMenus);

            // C.2 rawStop != matchedStop must fail loud.
            Decision mismatch = menu(5, BlueActionDecisions.STOP);
            float matched = search.diagnosticMatchedStopScore(game, player, mismatch.observation());
            SearchScores.put(mismatch, new float[]{matched + 10f, matched + 1f});
            BlueStopLabelCollector.Hook bad = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            bad.beforeChoice(mismatch, game, player);
            assertThrows(IllegalStateException.class, () -> bad.afterChoice(mismatch, game, player, 0));
            assertEquals(1, bad.stats.invalidRows);

            // Missing SearchScores is loud.
            Decision missing = menu(5, BlueActionDecisions.STOP);
            BlueStopLabelCollector.Hook miss = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            miss.beforeChoice(missing, game, player);
            assertThrows(IllegalStateException.class, () -> miss.afterChoice(missing, game, player, 0));
            assertEquals(1, miss.stats.missingScores);

            // Deployed choice mismatch vs label/expected is loud.
            Decision exp = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(exp, new float[]{matched + 10f, matched});
            BlueStopLabelCollector.Hook wrong = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(0), search, () -> false, 49100L, 0);
            wrong.beforeChoice(exp, game, player);
            assertThrows(IllegalStateException.class, () -> wrong.afterChoice(exp, game, player, 1));
            assertEquals(1, wrong.stats.policyArgmaxMismatch);

            // Policy STOP counted; deployedLabelMismatch counter exercised under policyStopMenus=0.
            Decision pstop = menu(5, BlueActionDecisions.STOP);
            SearchScores.put(pstop, new float[]{matched + 10f, matched});
            BlueStopLabelCollector.Hook ps = new BlueStopLabelCollector.Hook(
                    new FixedPolicy(1), search, () -> false, 49100L, 0);
            ps.beforeChoice(pstop, game, player);
            assertEquals(1, ps.stats.policyStopMenus);
            ps.stats.policyStopMenus = 0; // exercise deployedLabelMismatch premise branch directly
            ps.afterChoice(pstop, game, player, 1);
            assertEquals(1, ps.stats.deployedLabelMismatch);
        });
    }

    @Test
    void newModeArgumentsAreValidatedBeforeSpringAndExistingOutputRefused() throws Exception {
        Path dir = Files.createTempDirectory("bluestop_test");
        Path existing = dir.resolve("precious.json");
        Files.writeString(existing, "precious");
        try {
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestop", "--out", existing.toString(),
                    "--games", "1", "--threads", "1", "--seed", "1"}));
            assertEquals("precious", Files.readString(existing));
            Path fresh = dir.resolve("fresh.json");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestop", "--out", fresh.toString(),
                    "--games", "1", "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestop", "--out", fresh.toString(),
                    "--games", "1", "--threads", "1", "--seed", "1", "--extra", "x"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(existing.getParent());
        }
    }
}
