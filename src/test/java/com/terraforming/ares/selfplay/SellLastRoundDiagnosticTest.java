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
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.ObservationBuilder;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** SellLastRoundDiagnostic tests: pre-Spring args refusal, paired seeds, Force use/identity, STOP-present exclusion. */
class SellLastRoundDiagnosticTest extends EngineTestBase {
    @Autowired GameService gameService;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private static void setTurns(MarsGame game, int turns) throws Exception {
        Field field = MarsGame.class.getDeclaredField("turns");
        field.setAccessible(true);
        field.setInt(game, turns);
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static Decision saleMenu(Player player, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[HandCardDecisions.SELL_FEATURES];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.SELL_CARDS_LAST_ROUND, player.getUuid(),
                new float[ObservationBuilder.size()], candidates);
    }

    @Test
    void preSpringArgsAndExistingOutputRefusal() throws Exception {
        Path dir = Path.of("C:/ares/tmp/coplan38/tests");
        Files.createDirectories(dir);
        Path fresh = dir.resolve("fresh_sell.json");
        Path existing = dir.resolve("existing_sell.json");
        Path tmp = dir.resolve("fresh_sell.json.tmp");
        Files.writeString(existing, "precious");
        try {
            for (Path p : new Path[]{fresh, tmp}) {
                Files.deleteIfExists(p);
            }
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "selllast", "--out", existing.toString(), "--positions", "1", "--worlds", "1",
                    "--seed0", "1", "--minTurn", "1", "--maxTurn", "20", "--threads", "1"}));
            assertEquals("precious", Files.readString(existing));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "selllast", "--out", fresh.toString(), "--positions", "0", "--worlds", "1",
                    "--seed0", "1", "--minTurn", "1", "--maxTurn", "20", "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "selllast", "--out", fresh.toString(), "--positions", "1", "--worlds", "1",
                    "--seed0", "1", "--minTurn", "21", "--maxTurn", "20", "--threads", "1"}));
            Files.writeString(tmp, "tmp");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "selllast", "--out", fresh.toString(), "--positions", "1", "--worlds", "1",
                    "--seed0", "1", "--minTurn", "1", "--maxTurn", "20", "--threads", "1"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(tmp);
            Files.deleteIfExists(fresh);
            try {
                if (Files.isDirectory(dir)) {
                    try (var stream = Files.list(dir)) {
                        if (stream.findAny().isEmpty()) {
                            Files.deleteIfExists(dir);
                        }
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }

    @Test
    void pairedWorldSeedsAreDeterministicAndSharedByArms() {
        long seed = SellLastRoundDiagnostic.worldSeed(5000001L, 0, 0);
        assertEquals(7919L * 5000001L, seed);
        assertEquals(seed, SellLastRoundDiagnostic.worldSeed(5000001L, 0, 0));
        assertEquals(seed + 7, SellLastRoundDiagnostic.worldSeed(5000001L, 3, 4));
        assertTrue(SellLastRoundDiagnostic.worldSeed(5000002L, 0, 0) != seed);
    }

    @Test
    void forceUsesOnceAndRejectsMenuIdentityOrMissingCard() throws Exception {
        MarsGame game = game();
        setTurns(game, 5);
        Player player = named(game, "A");
        Decision menu = saleMenu(player, 10, 11);
        SellLastRoundDiagnostic.Force force = new SellLastRoundDiagnostic.Force(
                11, player.getUuid(), 5, 0, new int[]{10, 11}, () -> false);
        assertEquals(1, force.beforeChoice(menu, game, player));
        assertEquals(1, force.uses);
        assertEquals(-1, force.beforeChoice(menu, game, player), "Force.uses must stay exactly one");
        assertEquals(1, force.uses);

        SellLastRoundDiagnostic.Force missing = new SellLastRoundDiagnostic.Force(
                99, player.getUuid(), 5, 0, new int[]{10, 11}, () -> false);
        assertThrows(IllegalStateException.class, () -> missing.beforeChoice(menu, game, player));
        assertEquals(1, missing.missingCandidateErrors);

        SellLastRoundDiagnostic.Force mismatch = new SellLastRoundDiagnostic.Force(
                11, player.getUuid(), 5, 0, new int[]{10, 12}, () -> false);
        assertThrows(IllegalStateException.class, () -> mismatch.beforeChoice(menu, game, player));
        assertEquals(1, mismatch.menuMismatchErrors);
    }

    @Test
    void selectAltIndexModesAndMedianTieBreak() {
        double[] scores = {10.0, 5.0, 5.0, 1.0, 20.0, 20.0};
        int[] ids = {100, 101, 102, 103, 104, 100};
        // deployed index 0 (id 100 score 10): distinct eligible indices 1..4 (5,5,1,20); 5 is duplicate id 100
        assertEquals(4, SellLastRoundDiagnostic.selectAltIndex(scores, ids, 0, "second"));
        assertEquals(3, SellLastRoundDiagnostic.selectAltIndex(scores, ids, 0, "worst"));
        // sorted eligible: 3(1), 1(5), 2(5), 4(20); lower median position 1 -> index 1
        assertEquals(1, SellLastRoundDiagnostic.selectAltIndex(scores, ids, 0, "median"));
        assertEquals(-1, SellLastRoundDiagnostic.selectAltIndex(
                new double[]{Double.NaN, 1.0}, new int[]{7, 7}, 0, "median"));
        assertThrows(IllegalArgumentException.class,
                () -> SellLastRoundDiagnostic.selectAltIndex(scores, ids, 0, "bogus"));
    }

    @Test
    void hookExcludesStopPresentSingleAndOutOfWindowMenusWithoutChangingChoice() throws Exception {
        MarsGame game = game();
        setTurns(game, 5);
        Player player = named(game, "A");
        SellLastRoundDiagnostic.Hook hook = new SellLastRoundDiagnostic.Hook(
                null, null, () -> false, 5000001L, 0, 1, 20, "second");
        Decision stopMenu = saleMenu(player, 10, 11, 65535);
        assertEquals(-1, hook.beforeChoice(stopMenu, game, player));
        assertEquals(1, hook.stats.stopPresentMenus);
        assertEquals(1, hook.stats.saleMenusSeen);
        Decision single = saleMenu(player, 10);
        assertEquals(-1, hook.beforeChoice(single, game, player));
        assertEquals(1, hook.stats.singleCandidateMenus);
        SellLastRoundDiagnostic.Hook window = new SellLastRoundDiagnostic.Hook(
                null, null, () -> false, 5000001L, 0, 6, 20, "second");
        assertEquals(-1, window.beforeChoice(saleMenu(player, 10, 11), game, player));
        assertEquals(1, window.stats.outOfWindowMenusSeen);
        SellLastRoundDiagnostic.Hook busy = new SellLastRoundDiagnostic.Hook(
                null, null, () -> true, 5000001L, 0, 1, 20, "second");
        assertEquals(-1, busy.beforeChoice(saleMenu(player, 10, 11), game, player));
        assertEquals(0, busy.stats.saleMenusSeen);
    }
}
