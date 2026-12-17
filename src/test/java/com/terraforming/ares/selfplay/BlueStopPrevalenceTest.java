package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 29 C.1: count>=2-scoped blue STOP prevalence hook, count==1 exclusion, loud failure, pre-Spring refusal. */
class BlueStopPrevalenceTest extends EngineTestBase {

    @Autowired GameService gameService;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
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

    private static Decision menu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[BlueActionDecisions.CANDIDATE_FEATURES]));
        }
        return new Decision(DecisionType.PERFORM_BLUE_ACTION, "u",
                new float[ObservationBuilder.size()], candidates);
    }

    private static Player player(String name, int seat) {
        return Player.builder().uuid("u" + seat).name(name).difficulty(PlayerDifficulty.AGENT).build();
    }

    @Test
    void countOneStopOnlyNeverEntersGe2PolicyOrDeployedCounters() {
        BlueStopPrevalence.Hook hook = new BlueStopPrevalence.Hook(new FixedPolicy(0), () -> false);
        Decision single = menu(BlueActionDecisions.STOP);
        assertEquals(-1, hook.beforeChoice(single, game(), player("A", 0)));
        hook.afterChoice(single, null, player("A", 0), 0);
        hook.finish();
        assertEquals(1, hook.stats.count1Menus);
        assertEquals(1, hook.stats.menus);
        assertEquals(0, hook.stats.countGe2Menus);
        assertEquals(0, hook.stats.policyStopGe2Menus);
        assertEquals(0, hook.stats.deployedStopGe2Menus);
        Map<String, Object> map = hook.stats.toMap();
        assertEquals(0, map.get("parentStopArgmaxGe2Menus"));
        assertEquals(0, map.get("policyStopGe2Menus"));
        assertEquals(0, map.get("deployedStopGe2Menus"));
    }

    @Test
    void scopedPrevalenceCountsPolicyAndDeployedGe2StopSeparately() {
        BlueStopPrevalence.Hook hook = new BlueStopPrevalence.Hook(new FixedPolicy(0), () -> false);
        Decision d = menu(5, BlueActionDecisions.STOP);
        MarsGame game = game();
        Player p = player("A", 0);
        hook.beforeChoice(d, game, p);
        hook.afterChoice(d, game, p, 1); // deployed STOP while policy argmax is card 5
        hook.finish();
        assertEquals(1, hook.stats.countGe2Menus);
        assertEquals(1, hook.stats.countGe2StopPresentMenus);
        assertEquals(0, hook.stats.policyStopGe2Menus);
        assertEquals(1, hook.stats.deployedStopGe2Menus);

        BlueStopPrevalence.Hook stopPolicy = new BlueStopPrevalence.Hook(
                new FixedPolicy(1), () -> false);
        Decision d2 = menu(5, BlueActionDecisions.STOP);
        stopPolicy.beforeChoice(d2, game, p);
        stopPolicy.afterChoice(d2, game, p, 0);
        stopPolicy.finish();
        assertEquals(1, stopPolicy.stats.policyStopGe2Menus);
        assertEquals(0, stopPolicy.stats.deployedStopGe2Menus);
    }

    @Test
    void malformedStopMissingDuplicateAndInvalidPolicyAreLoudSearchBusyIgnored() {
        BlueStopPrevalence.Hook noStop = new BlueStopPrevalence.Hook(new FixedPolicy(0), () -> false);
        assertThrows(IllegalStateException.class, () -> noStop.beforeChoice(menu(5, 6), game(), player("A", 0)));
        assertEquals(1, noStop.stats.malformedStopMenus);
        BlueStopPrevalence.Hook dupStop = new BlueStopPrevalence.Hook(new FixedPolicy(0), () -> false);
        assertThrows(IllegalStateException.class, () -> dupStop.beforeChoice(
                menu(5, BlueActionDecisions.STOP, BlueActionDecisions.STOP), game(), player("A", 0)));
        assertEquals(1, dupStop.stats.malformedStopMenus);
        BlueStopPrevalence.Hook invalid = new BlueStopPrevalence.Hook(new FixedPolicy(99), () -> false);
        assertThrows(IllegalStateException.class, () -> invalid.beforeChoice(
                menu(5, BlueActionDecisions.STOP), game(), player("A", 0)));
        assertEquals(1, invalid.stats.invalidChoiceErrors);
        BlueStopPrevalence.Hook busy = new BlueStopPrevalence.Hook(new FixedPolicy(0), () -> true);
        Decision d = menu(5, BlueActionDecisions.STOP, BlueActionDecisions.STOP);
        assertEquals(-1, busy.beforeChoice(d, game(), player("A", 0)));
        busy.finish();
        assertEquals(0, busy.stats.menus);
        assertEquals(0, busy.stats.malformedStopMenus);
    }

    @Test
    void newModeArgumentsAreValidatedBeforeSpringAndExistingOutputRefused() throws Exception {
        Path dir = Files.createTempDirectory("bluestopprevalence_test");
        Path existing = dir.resolve("precious.json");
        Files.writeString(existing, "precious");
        try {
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopprevalence", "--out", existing.toString(),
                    "--games", "1", "--threads", "1", "--seed", "1"}));
            assertEquals("precious", Files.readString(existing));
            Path fresh = dir.resolve("fresh.json");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopprevalence", "--out", fresh.toString(),
                    "--games", "0", "--threads", "1", "--seed", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopprevalence", "--out", fresh.toString(),
                    "--games", "1", "--threads", "1", "--seed", "1", "--extra", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopprevalence", "--out", fresh.toString(),
                    "--games", "1", "--threads", "1"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(existing.getParent());
        }
    }
}
