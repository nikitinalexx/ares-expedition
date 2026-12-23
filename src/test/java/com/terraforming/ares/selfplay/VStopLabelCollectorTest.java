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
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.agent.StandardActionDecisions;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Method;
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

/** Round 23 V-STOP diagnostic tests: matched symmetric stop score, hook accounting/identity, failures loud. */
class VStopLabelCollectorTest extends EngineTestBase {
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

    private static Decision menu(DecisionType type, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[20];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(type, "u", new float[ObservationBuilder.size()], candidates);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withSearch(NeuralPolicy policy, boolean symmetric, Body body) throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION,PERFORM_BLUE_ACTION");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.symmetric", String.valueOf(symmetric));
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
    void diagnosticMatchedStopScoreUsesSymmetricFormulaAndRawFallback() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        withSearch(new FixedPolicy(0), true, search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            float[] obs = new float[ObservationBuilder.size()];
            float matched = search.diagnosticMatchedStopScore(game, player, obs);
            assertTrue(Float.isFinite(matched));
            // expected formula via the same private helpers used by valueAt
            Method logit = OnePlySearch.class.getDeclaredMethod("logit", float[].class);
            logit.setAccessible(true);
            Method symmetric = OnePlySearch.class.getDeclaredMethod("symmetricScore", float[].class, float[].class);
            symmetric.setAccessible(true);
            Player other = game.getPlayerUuidToPlayer().values().stream()
                    .filter(p -> !p.getUuid().equals(player.getUuid())).findFirst().orElseThrow();
            float[] oppObs = observationBuilder.buildPublic(game, other);
            float expected = (Float) symmetric.invoke(search, obs, oppObs);
            assertEquals((float) Math.round(expected * 1000f), matched, 1e-5f);
        });
        withSearch(new FixedPolicy(0), false, search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            float[] obs = new float[ObservationBuilder.size()];
            Method logit = OnePlySearch.class.getDeclaredMethod("logit", float[].class);
            logit.setAccessible(true);
            float expected = (Float) logit.invoke(search, obs);
            assertEquals((float) Math.round(expected * 1000f), search.diagnosticMatchedStopScore(game, player, obs), 1e-6f);
        });
    }

    @Test
    void hookRowsAccountingTieFailuresAndBlueAggregate() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        withSearch(new FixedPolicy(0), true, search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            Decision d = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float[] obs = d.observation();
            float matched = search.diagnosticMatchedStopScore(game, player, obs);
            float rawStop = matched + 1000f;

            // STOP label: menu [STOP0, ACT10]; best ACT score matched - 1 -> gap < 0; policy non-stop index1.
            SearchScores.put(d, new float[]{rawStop, matched - 1f});
            VStopLabelCollector.Hook hook = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            assertEquals(-1, hook.beforeChoice(d, game, player));
            hook.afterChoice(d, game, player, 1);
            hook.finish();
            assertEquals(1, hook.stats.eligibleMenus);
            assertEquals(1, hook.stats.rowsWritten);
            assertEquals(1, hook.stats.stopLabels);
            assertEquals(0, hook.stats.actLabels);
            VStopLabelCollector.Row row = hook.stats.rows.get(0);
            assertEquals(2, row.count());
            assertEquals(0, row.stopIndex());
            assertEquals(1, row.bestActIndex());
            assertEquals(10, row.bestActId());
            assertEquals((double) rawStop, row.rawStopScore(), 1e-6);
            assertEquals((double) matched, row.matchedStopScore(), 1e-5);
            assertEquals((double) (matched - 1f), row.bestActScore(), 1e-5);
            assertTrue(row.gap() < 0f);
            assertTrue(row.labelStop());
            assertEquals(43100L * 1_000_000_000L, row.positionKey());
            assertEquals(43100L * 1_000_003L, row.gameKey());

            // ACT tie: best ACT == matched -> gap 0 -> ACT (strict tie).
            Decision d2 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float matched2 = search.diagnosticMatchedStopScore(game, player, d2.observation());
            SearchScores.put(d2, new float[]{matched2 + 500f, matched2});
            VStopLabelCollector.Hook tie = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            tie.beforeChoice(d2, game, player);
            tie.afterChoice(d2, game, player, 1);
            assertEquals(1, tie.stats.actLabels);
            assertFalse(tie.stats.rows.get(0).labelStop());
            assertEquals(0f, tie.stats.rows.get(0).gap());

            // Partial -Infinity: non-stop index2 finite wins strict->
            Decision d3 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10, 11);
            float matched3 = search.diagnosticMatchedStopScore(game, player, d3.observation());
            SearchScores.put(d3, new float[]{matched3 + 100f, Float.NEGATIVE_INFINITY, 5f});
            VStopLabelCollector.Hook partial = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            partial.beforeChoice(d3, game, player);
            partial.afterChoice(d3, game, player, 2);
            assertEquals(2, partial.stats.rows.get(0).bestActIndex(), "index2 is V-best finite ACT");
            // tie first-max: scores 5 and 5 -> index1 wins
            Decision d4 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10, 11);
            SearchScores.put(d4, new float[]{matched3 + 100f, 5f, 5f});
            VStopLabelCollector.Hook firstMax = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            firstMax.beforeChoice(d4, game, player);
            firstMax.afterChoice(d4, game, player, 1);
            assertEquals(1, firstMax.stats.rows.get(0).bestActIndex());

            // All non-stop -Infinity -> unscoredActMenus, no row, no VOID
            Decision d5 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float matched5 = search.diagnosticMatchedStopScore(game, player, d5.observation());
            SearchScores.put(d5, new float[]{matched5, Float.NEGATIVE_INFINITY});
            VStopLabelCollector.Hook unscored = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            unscored.beforeChoice(d5, game, player);
            unscored.afterChoice(d5, game, player, 1);
            assertEquals(1, unscored.stats.eligibleMenus);
            assertEquals(1, unscored.stats.unscoredActMenus);
            assertEquals(0, unscored.stats.rowsWritten);

            // Policy STOP0 deployed -> excluded/counted
            Decision d6 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float matched6 = search.diagnosticMatchedStopScore(game, player, d6.observation());
            SearchScores.put(d6, new float[]{matched6 + 100f, matched6 - 2f});
            VStopLabelCollector.Hook excluded = new VStopLabelCollector.Hook(new FixedPolicy(0), search, () -> false,
                    43100L, 0);
            excluded.beforeChoice(d6, game, player);
            excluded.afterChoice(d6, game, player, 0);
            assertEquals(1, excluded.stats.deployedStop0Menus);
            assertEquals(1, excluded.stats.excludedDeployedStop0Menus);
            assertEquals(0, excluded.stats.rowsWritten);
            assertEquals(1, excluded.stats.eligibleMenus);

            // Mismatch loud: policy non-stop index1, best ACT index1 but actual deployed index0
            Decision d7 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float matched7 = search.diagnosticMatchedStopScore(game, player, d7.observation());
            SearchScores.put(d7, new float[]{matched7 + 100f, matched7 - 1f});
            VStopLabelCollector.Hook mismatch = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            mismatch.beforeChoice(d7, game, player);
            assertThrows(IllegalStateException.class, () -> mismatch.afterChoice(d7, game, player, 0));
            assertEquals(1, mismatch.stats.policyArgmaxMismatch);

            Decision d8 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            float matched8 = search.diagnosticMatchedStopScore(game, player, d8.observation());
            SearchScores.put(d8, new float[]{matched8 + 100f, Float.NaN});
            VStopLabelCollector.Hook nan = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            nan.beforeChoice(d8, game, player);
            assertThrows(IllegalStateException.class, () -> nan.afterChoice(d8, game, player, 1));
            assertEquals(1, nan.stats.invalidRows);

            Decision d9 = menu(DecisionType.STANDARD_ACTION, StandardActionDecisions.STOP, 10);
            VStopLabelCollector.Hook missing = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            missing.beforeChoice(d9, game, player);
            assertThrows(IllegalStateException.class, () -> missing.afterChoice(d9, game, player, 1));
            assertEquals(1, missing.stats.missingScores);

            // Duplicate/missing STOP0 loud
            VStopLabelCollector.Hook dup = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            assertThrows(IllegalStateException.class,
                    () -> dup.beforeChoice(menu(DecisionType.STANDARD_ACTION, 0, 0), game, player));
            VStopLabelCollector.Hook nostop = new VStopLabelCollector.Hook(new FixedPolicy(1), search, () -> false,
                    43100L, 0);
            assertThrows(IllegalStateException.class,
                    () -> nostop.beforeChoice(menu(DecisionType.STANDARD_ACTION, 10, 11), game, player));

            // Blue aggregate: ranked nonzero; zero-ranked has available=false/null
            Decision blue = menu(DecisionType.PERFORM_BLUE_ACTION, BlueActionDecisions.STOP, 5);
            float bmatched = search.diagnosticMatchedStopScore(game, player, blue.observation());
            SearchScores.put(blue, new float[]{bmatched + 100f, bmatched - 3f});
            VStopLabelCollector.Hook bh = new VStopLabelCollector.Hook(new FixedPolicy(0), search, () -> false,
                    43100L, 0);
            bh.beforeChoice(blue, game, player);
            bh.afterChoice(blue, game, player, 0);
            assertEquals(1, bh.stats.blueMenus);
            assertEquals(1, bh.stats.blueRankedMenus);
            assertEquals(1, bh.stats.blueStopGapMenus);
            Map<String, Object> bg = VStopLabelCollector.blueGapMap(bh.stats);
            assertEquals(Boolean.TRUE, bg.get("available"));
            assertNotNull(bg.get("matched"));
            Map<String, Object> empty = VStopLabelCollector.blueGapMap(new VStopLabelCollector.Stats());
            assertEquals(Boolean.FALSE, empty.get("available"));
            assertNull(empty.get("raw"));
            assertNull(empty.get("matched"));
            assertEquals(0, empty.get("rankedMenus"));
        });
    }
}
