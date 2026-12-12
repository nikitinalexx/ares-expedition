package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * L661: the yield file had no game key. The first attempt derived it by stripping the seat suffix from the player uuid - and that
 * was wrong, because the engine draws an INDEPENDENT uuid per player, so the two seats of one game share no prefix and the split
 * would have separated seats of the same game into different halves (a leak that looks like a game-disjoint split). The key must
 * be assigned per GAME and must not be shared with a simulated copy.
 */
class CardYieldWriterKeyTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @TempDir
    Path directory;

    @AfterEach
    void tearDown() {
        CardYieldWriter.clearCurrent();
        CardYieldWriter.endRealGame();
    }

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("Seat1", "Seat2")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE)
                .dummyHand(true)
                .build());
    }

    @Test
    void seatIsParsedAndAPlainUuidIsNotTruncated() {
        String uuid = "8f14e45f-ceea-467f-a1b2-0123456789ab";
        assertEquals("0", CardYieldWriter.seatOf(uuid + "0"));
        assertEquals("1", CardYieldWriter.seatOf(uuid + "1"));
        assertEquals("", CardYieldWriter.seatOf(uuid));
        assertEquals(uuid, CardYieldWriter.gameOf(uuid));
    }

    @Test
    void eachGameGetsItsOwnKeyAndASimulatedCopyIsNotTheRealGame() {
        MarsGame first = game();
        CardYieldWriter.setCurrent(new CardYieldWriter(directory, null, null));
        CardYieldWriter.beginRealGame(first);
        String key = CardYieldWriter.currentGameToken(first);
        assertFalse(key.isEmpty(), "a real game must get a key");
        assertEquals(key, CardYieldWriter.currentGameToken(first), "the key of one game must not change while it is played");
        assertTrue(CardYieldWriter.countsHooks(first), "the real game must be counted");

        MarsGame copy = new MarsGame(first);
        assertFalse(CardYieldWriter.countsHooks(copy), "a simulated copy must NOT be counted (the 90-collections defect)");

        MarsGame second = game();
        CardYieldWriter.beginRealGame(second);
        assertNotEquals(key, CardYieldWriter.currentGameToken(second), "two games must not share a key");
        assertFalse(CardYieldWriter.countsHooks(first), "the previous game is no longer the real one");
    }

    @Test
    void theDecisionLogGameIdCanBeTheKey() {
        MarsGame game = game();
        CardYieldWriter.setCurrent(new CardYieldWriter(directory, null, null));
        CardYieldWriter.beginRealGame(game, 4608230579798802432L);
        assertEquals("4608230579798802432", CardYieldWriter.currentGameToken(game),
                "the yields must be joinable to the decision rows by the decision log's own game id");
    }
}
