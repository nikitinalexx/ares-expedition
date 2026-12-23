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
import com.terraforming.ares.services.agent.SearchScores;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 25 live decision-profile diagnostic tests. */
class DecisionProfileDiagnosticTest extends EngineTestBase {
    @Autowired GameService gameService;

    private static final class FixedPolicy extends NeuralPolicy {
        private final int index;
        FixedPolicy(int index) { super(); this.index = index; }
        @Override public int choose(Decision decision, boolean strongAnswer) { return index; }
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
        for (int id : ids) candidates.add(new Candidate(id, new float[1]));
        return new Decision(type, "u", new float[0], candidates);
    }

    @Test
    void hookBucketsIdentitiesStopCountersAndErrors() {
        MarsGame game = game();
        Player pA = named(game, "A");
        Player pB = named(game, "B");
        DecisionProfileDiagnostic.Hook h = new DecisionProfileDiagnostic.Hook(new FixedPolicy(1), () -> false);
        // non-profile type increments otherMenus only
        Decision io = menu(DecisionType.UNMI_RT, 1, 2);
        h.beforeChoice(io, game, pA);
        h.afterChoice(io, game, pA, 0);
        assertEquals(1, h.stats.otherMenus);
        assertEquals(0, h.stats.totalMenus);
        // STANDARD_ACTION menu [STOP0, 10]; policy non-stop index1; scores top1 id10 gap to stop 50 -> bucket 0_50 inclusive
        Decision sa = menu(DecisionType.STANDARD_ACTION, 0, 10);
        SearchScores.put(sa, new float[]{0f, 50f});
        assertEquals(-1, h.beforeChoice(sa, game, pA));
        h.afterChoice(sa, game, pA, 1);
        DecisionProfileDiagnostic.TypeStats ts = h.stats.byType.get(DecisionType.STANDARD_ACTION);
        assertEquals(1, ts.menus);
        assertEquals(1, ts.countGe2Menus);
        assertEquals(1, ts.rankedMenus);
        assertEquals(1, ts.stopIdMenus);
        assertEquals(0, ts.policyStopMenus);
        assertEquals(0, ts.deployedStopMenus);
        assertEquals(0, ts.top1StopMenus);
        assertEquals(1, ts.top1EqualsDeployedMenus);
        assertEquals(1, ts.gapMenus);
        assertEquals(1, ts.gapBuckets[1]);
        assertEquals(1, ts.lowConfMenus());
        assertEquals(50.0, ts.gapMin);
        assertEquals(50.0, ts.gapMax);
        assertEquals(1, ts.seats[0]);
        assertEquals(1, ts.turnBands[0]);
        assertEquals(Map.of(10, 1), ts.policyArgmaxIdHistogram);
        // tie strict first-max: both scores 10 -> top1 index0 (STOP0), gap 0, deployed matches if index0; policy index1
        Decision tie = menu(DecisionType.STANDARD_ACTION, 0, 10);
        SearchScores.put(tie, new float[]{10f, 10f});
        h.beforeChoice(tie, game, pA);
        h.afterChoice(tie, game, pA, 1);
        assertEquals(2, ts.menus);
        assertEquals(2, ts.gapBuckets[1]);
        assertEquals(1, ts.top1StopMenus);
        // all -Infinity -> noFinite, unranked null scores -> unranked
        Decision nofin = menu(DecisionType.STANDARD_ACTION, 0, 10);
        SearchScores.put(nofin, new float[]{Float.NEGATIVE_INFINITY, Float.NEGATIVE_INFINITY});
        h.beforeChoice(nofin, game, pA);
        h.afterChoice(nofin, game, pA, 1);
        assertEquals(3, ts.rankedMenus);
        assertEquals(1, ts.noFiniteMenus);
        Decision unranked = menu(DecisionType.STANDARD_ACTION, 0, 10);
        // no SearchScores.put for this decision object -> unranked
        h.beforeChoice(unranked, game, pA);
        h.afterChoice(unranked, game, pA, 1);
        assertEquals(4, ts.menus);
        assertEquals(4, ts.countGe2Menus);
        assertEquals(1, ts.unrankedMenus);
        // single finite -> singleFinite no gap
        Decision single = menu(DecisionType.STANDARD_ACTION, 0, 10);
        SearchScores.put(single, new float[]{20f, Float.NEGATIVE_INFINITY});
        h.beforeChoice(single, game, pB);
        h.afterChoice(single, game, pB, 0); // deployed STOP? policy index1 non-STOP, index0 STOP mismatch; but profile only records
        assertEquals(1, ts.singleFiniteMenus);
        assertEquals(5, ts.menus);
        // policy STOP0 with deployed STOP0 on non-stop menu
        Decision pstop = menu(DecisionType.STANDARD_ACTION, 0, 10);
        SearchScores.put(pstop, new float[]{100f, 0f});
        DecisionProfileDiagnostic.Hook h2 = new DecisionProfileDiagnostic.Hook(new FixedPolicy(0), () -> false);
        h2.beforeChoice(pstop, game, pA);
        h2.afterChoice(pstop, game, pA, 0);
        assertEquals(1, h2.stats.byType.get(DecisionType.STANDARD_ACTION).policyStopMenus);
        assertEquals(1, h2.stats.byType.get(DecisionType.STANDARD_ACTION).deployedStopMenus);
        assertEquals(1, h2.stats.byType.get(DecisionType.STANDARD_ACTION).top1StopMenus);
        // duplicate/non-pending/missing/inSearch loud semantics
        DecisionProfileDiagnostic.Hook err = new DecisionProfileDiagnostic.Hook(new FixedPolicy(1), () -> false);
        assertThrows(IllegalStateException.class, () -> err.afterChoice(menu(DecisionType.BUILD_CARD, 1, 2), game, pA, 0));
        Decision d = menu(DecisionType.BUILD_CARD, 1, 2);
        err.beforeChoice(d, game, pA);
        assertThrows(IllegalStateException.class, () -> err.beforeChoice(menu(DecisionType.BUILD_CARD, 1, 2), game, pA));
        DecisionProfileDiagnostic.Hook busy = new DecisionProfileDiagnostic.Hook(new FixedPolicy(1), () -> true);
        assertEquals(-1, busy.beforeChoice(d, game, pA));
        busy.afterChoice(d, game, pA, 0);
        assertEquals(0, busy.stats.totalMenus);
        // map null gap fields when no gaps
        Map<String, Object> tm = DecisionProfileDiagnostic.typeMap(DecisionType.BUILD_CARD,
                new DecisionProfileDiagnostic.TypeStats());
        assertNull(tm.get("gapMin"));
        assertNull(tm.get("gapMax"));
        assertNull(tm.get("gapSum"));
        assertFalse(tm.containsKey("policyArgmaxIdHistogram"));
    }

    @Test
    void bucketBoundariesAndSelfPlayMainOutRefusal() throws Exception {
        assertEquals(0, DecisionProfileDiagnostic.bucket(-0.001));
        assertEquals(1, DecisionProfileDiagnostic.bucket(0.0));
        assertEquals(1, DecisionProfileDiagnostic.bucket(50.0));
        assertEquals(2, DecisionProfileDiagnostic.bucket(50.0001));
        assertEquals(2, DecisionProfileDiagnostic.bucket(100.0));
        assertEquals(3, DecisionProfileDiagnostic.bucket(100.0001));
        assertEquals(3, DecisionProfileDiagnostic.bucket(250.0));
        assertEquals(4, DecisionProfileDiagnostic.bucket(250.0001));
        assertEquals(4, DecisionProfileDiagnostic.bucket(500.0));
        assertEquals(5, DecisionProfileDiagnostic.bucket(500.0001));
        assertEquals(5, DecisionProfileDiagnostic.bucket(1000.0));
        assertEquals(6, DecisionProfileDiagnostic.bucket(1000.0001));
        assertEquals(SetCheck.six(), 6);
        Path dir = Path.of(System.getProperty("java.io.tmpdir"), "ares_decprofile_test");
        Files.createDirectories(dir);
        Path existing = dir.resolve("decprofile_should_not_exist_test.json");
        Files.writeString(existing, "precious");
        try {
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "decprofile", "--out", existing.toString(), "--games", "1", "--threads", "1", "--seed", "1"}));
            assertEquals("precious", Files.readString(existing));
            Path fresh = dir.resolve("decprofile_missing_arg.json");
            if (Files.exists(fresh)) Files.delete(fresh);
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "decprofile", "--out", fresh.toString(), "--games", "1", "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "decprofile", "--out", fresh.toString(), "--games", "0", "--threads", "1", "--seed", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "decprofile", "--out", fresh.toString(), "--games", "1", "--threads", "1", "--seed", "1",
                    "--extra", "1"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
        }
    }

    private static final class SetCheck {
        static int six() { return 6; }
    }
}
