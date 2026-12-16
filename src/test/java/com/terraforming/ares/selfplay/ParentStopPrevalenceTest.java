package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 22: parent STOP0 prevalence hook counts per type, stopId mapping, loud errors, JSON/line contract. */
class ParentStopPrevalenceTest extends EngineTestBase {

    @Autowired GameService gameService;

    private MarsGame game() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        return game;
    }

    private static final class ChoicePolicy extends NeuralPolicy {
        final Map<DecisionType, Integer> choice;

        ChoicePolicy(Map<DecisionType, Integer> choice) {
            super();
            this.choice = choice;
        }

        @Override
        public int choose(Decision decision, boolean strongAnswer) {
            return choice.getOrDefault(decision.type(), -1);
        }
    }

    private static Decision decision(DecisionType type, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[20]));
        }
        return new Decision(type, "p", new float[1282], candidates);
    }

    private static Player player(String name, int seat) {
        return Player.builder().uuid("u" + seat).name(name).difficulty(PlayerDifficulty.AGENT).build();
    }

    @Test
    void stopIdsAreTypeSpecificForTheFiveStopBearingTypes() {
        assertEquals(0, ParentStopPrevalence.stopId(DecisionType.STANDARD_ACTION));
        assertEquals(65535, ParentStopPrevalence.stopId(DecisionType.BUILD_CARD));
        assertEquals(65535, ParentStopPrevalence.stopId(DecisionType.PERFORM_BLUE_ACTION));
        assertEquals(65535, ParentStopPrevalence.stopId(DecisionType.SELL_CARDS_LAST_ROUND));
        assertEquals(65535, ParentStopPrevalence.stopId(DecisionType.MULLIGAN));
        assertEquals(5, ParentStopPrevalence.STOP_TYPES.length);
    }

    @Test
    void hookCountsPerTypeParentStopAndDeployedStopAndHistograms() {
        Map<DecisionType, Integer> choice = new EnumMap<>(DecisionType.class);
        choice.put(DecisionType.STANDARD_ACTION, 1); // menu [2, 0] -> STOP0
        choice.put(DecisionType.BUILD_CARD, 2);      // menu [10, 11, 65535] -> STOP
        choice.put(DecisionType.PERFORM_BLUE_ACTION, 0);
        choice.put(DecisionType.SELL_CARDS_LAST_ROUND, 0);
        choice.put(DecisionType.MULLIGAN, 1);
        MarsGame game = game();
        ParentStopPrevalence.Hook hook = new ParentStopPrevalence.Hook(new ChoicePolicy(choice), () -> false);
        Player p = player("A", 0);

        Decision sa = decision(DecisionType.STANDARD_ACTION, 2, 0);
        hook.beforeChoice(sa, game, p);
        hook.afterChoice(sa, game, p, 0); // deployed action 2 non-stop
        Decision bc = decision(DecisionType.BUILD_CARD, 10, 11, 65535);
        hook.beforeChoice(bc, game, p);
        hook.afterChoice(bc, game, p, 0); // deployed non-stop card
        Decision blue = decision(DecisionType.PERFORM_BLUE_ACTION, 5, 65535);
        hook.beforeChoice(blue, game, p);
        hook.afterChoice(blue, game, p, 0);
        Decision sell = decision(DecisionType.SELL_CARDS_LAST_ROUND, 7, 65535);
        hook.beforeChoice(sell, game, p);
        hook.afterChoice(sell, game, p, 1); // deployed STOP
        Decision mull = decision(DecisionType.MULLIGAN, 3, 65535);
        hook.beforeChoice(mull, game, p);
        hook.afterChoice(mull, game, p, 0);
        hook.finish();

        assertEquals(1, hook.stats.eligibleMenus);
        assertEquals(1, hook.stats.parentStop0Menus);
        assertEquals(0, hook.stats.deployedStop0Menus);
        assertEquals(1, hook.stats.byType.get(DecisionType.STANDARD_ACTION).parentStopArgmaxMenus);
        assertEquals(1, hook.stats.byType.get(DecisionType.BUILD_CARD).parentStopArgmaxMenus);
        assertEquals(0, hook.stats.byType.get(DecisionType.BUILD_CARD).deployedStopChosenMenus);
        assertEquals(0, hook.stats.byType.get(DecisionType.PERFORM_BLUE_ACTION).parentStopArgmaxMenus);
        assertEquals(1, hook.stats.byType.get(DecisionType.SELL_CARDS_LAST_ROUND).deployedStopChosenMenus);
        assertEquals(1, hook.stats.byType.get(DecisionType.MULLIGAN).parentStopArgmaxMenus);
        assertEquals(Map.of(0, 1), hook.stats.parentArgmaxKindHistogram);
        assertEquals(Map.of(2, 1), hook.stats.deployedChosenKindHistogram);
        assertEquals(Map.of("turn_le_8", 1), hook.stats.turnBands);
        assertEquals(Map.of("0", 1), hook.stats.seats);
    }

    @Test
    void countOneStopOnlyMenusAreSeparateAndSearchBusyDecisionsAreIgnored() {
        ParentStopPrevalence.Hook hook = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 0)), () -> false);
        Player p = player("B", 1);
        Decision single = decision(DecisionType.STANDARD_ACTION, 0);
        hook.beforeChoice(single, game(), p);
        hook.afterChoice(single, null, p, 0);
        hook.finish();
        assertEquals(1, hook.stats.count1StopOnlyMenus);
        assertEquals(0, hook.stats.eligibleMenus);
        assertEquals(0, hook.stats.parentStop0Menus);
        assertEquals(1, hook.stats.byType.get(DecisionType.STANDARD_ACTION).count1Menus);

        ParentStopPrevalence.Hook busy = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 0)), () -> true);
        Decision sa = decision(DecisionType.STANDARD_ACTION, 2, 0);
        assertEquals(-1, busy.beforeChoice(sa, game(), p));
        busy.afterChoice(sa, null, p, 1);
        busy.finish();
        assertEquals(0, busy.stats.eligibleMenus);
        assertEquals(0, busy.stats.byType.get(DecisionType.STANDARD_ACTION).menus);
    }

    @Test
    void missingDuplicateAndInvalidAfterChoiceAreLoud() {
        ParentStopPrevalence.Hook hook = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 1)), () -> false);
        Player p = player("A", 0);
        Decision d1 = decision(DecisionType.STANDARD_ACTION, 2, 0);
        Decision d2 = decision(DecisionType.STANDARD_ACTION, 2, 0);
        hook.beforeChoice(d1, game(), p);
        assertThrows(IllegalStateException.class, () -> hook.beforeChoice(d2, game(), p));
        hook.afterChoice(d1, null, p, 0);
        assertThrows(IllegalStateException.class, () -> hook.afterChoice(d1, null, p, 0));
        hook.finish();

        ParentStopPrevalence.Hook missing = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 1)), () -> false);
        missing.beforeChoice(d1, game(), p);
        assertThrows(IllegalStateException.class, missing::finish);

        ParentStopPrevalence.Hook wrongDecision = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 1)), () -> false);
        wrongDecision.beforeChoice(d1, game(), p);
        assertThrows(IllegalStateException.class, () -> wrongDecision.afterChoice(d2, null, p, 0));

        ParentStopPrevalence.Hook badPolicy = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of()), () -> false);
        assertThrows(IllegalStateException.class, () -> badPolicy.beforeChoice(d1, game(), p));
    }

    @Test
    void summarizeAndLineFieldsAndUpperBoundAndInvalidArgs() {
        ParentStopPrevalence.Hook hook = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 1)), () -> false);
        Player p = player("A", 0);
        Decision d = decision(DecisionType.STANDARD_ACTION, 2, 0);
        hook.beforeChoice(d, game(), p);
        hook.afterChoice(d, null, p, 1);
        hook.finish();
        Map<String, Object> doc = ParentStopPrevalence.summarize(hook.stats, 500, 42000L, 14);
        assertEquals("parentstop", doc.get("type"));
        assertEquals(500, doc.get("games"));
        assertEquals(42000L, doc.get("seed"));
        assertEquals(14, doc.get("threads"));
        assertEquals(1, doc.get("eligibleMenus"));
        assertEquals(1, doc.get("parentStop0Menus"));
        assertEquals(1, doc.get("deployedStop0Menus"));
        assertEquals(1.0, (Double) doc.get("parentStopRate"), 1e-12);
        assertEquals("shared_parity_baseline_change", doc.get("baseline_mode"));
        double expectedUpper = 1.0 - Math.pow(0.05, 1.0 / 1);
        assertEquals(expectedUpper, ParentStopPrevalence.clopperPearsonUpper95(0, 1), 1e-12);
        assertEquals(1.0, ParentStopPrevalence.clopperPearsonUpper95(0, 0), 1e-12);
        assertEquals(1.0, ParentStopPrevalence.clopperPearsonUpper95(1, 1), 1e-12);
        double upper2 = ParentStopPrevalence.clopperPearsonUpper95(1, 10);
        assertTrue(upper2 > 0.1 && upper2 < 1.0);
        assertFalse(doc.get("byType") == null);
        String line = ParentStopPrevalence.parentStopLine(500, 42000L, hook.stats,
                ParentStopPrevalence.byTypeLine(hook.stats));
        assertTrue(line.startsWith("[PARENT-STOP] games=500 seed=42000 eligibleMenus=1 parentStop0Menus=1 deployedStop0Menus=1 byType="));
        assertTrue(line.contains("STANDARD_ACTION{menus=1,countGe2=1,parentStop=1,deployedStop=1}"));
        assertTrue(line.contains("BUILD_CARD{menus=0,countGe2=0,parentStop=0,deployedStop=0}"));

        ParentStopPrevalence.Hook zeroHook = new ParentStopPrevalence.Hook(
                new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 0)), () -> false);
        Decision dNonStop = decision(DecisionType.STANDARD_ACTION, 2, 0);
        ChoicePolicy idx0 = new ChoicePolicy(Map.of(DecisionType.STANDARD_ACTION, 0));
        ParentStopPrevalence.Hook zeroParent = new ParentStopPrevalence.Hook(idx0, () -> false);
        zeroParent.beforeChoice(dNonStop, game(), p);
        zeroParent.afterChoice(dNonStop, null, p, 0);
        Map<String, Object> zeroDoc = ParentStopPrevalence.summarize(zeroParent.stats, 500, 42000L, 14);
        assertEquals("preflight_zero_consistency", zeroDoc.get("baseline_mode"));
        assertEquals(0.0, (Double) zeroDoc.get("parentStopRate"), 1e-12);
        double zeroUpper = ParentStopPrevalence.clopperPearsonUpper95(0, 1);
        assertEquals(zeroUpper, (Double) zeroDoc.get("parentStop0Upper95"), 1e-12);

        java.nio.file.Path out = java.nio.file.Path.of("C:/ares/tmp/coplan22/should_not_exist_parentstop_unit.json");
        assertThrows(IllegalArgumentException.class, () -> new ParentStopPrevalence(null, null, null, null)
                .run(out, 0, 1, 1L));
        assertThrows(IllegalArgumentException.class, () -> new ParentStopPrevalence(null, null, null, null)
                .run(out, 1, 0, 1L));
        assertThrows(IllegalArgumentException.class, () -> new ParentStopPrevalence(null, null, null, null)
                .run(null, 1, 1, 1L));
        assertFalse(zeroHook.stats.eligibleMenus > 0);
    }
}
