package com.terraforming.ares.selfplay;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * L661: the yield file had no game key (the player uuid was mislabelled `seat`), so the only leak-free split - by game - was
 * impossible. The key is the player uuid without the seat suffix the engine appends, and it must be the SAME for both seats of
 * one game and DIFFERENT across games. A plain uuid (a real online game, not self-play) must not lose a character.
 */
class CardYieldWriterKeyTest {

    @Test
    void bothSeatsOfOneGameShareTheGameKey() {
        String uuid = "8f14e45f-ceea-467f-a1b2-0123456789ab";
        assertEquals(uuid, CardYieldWriter.gameOf(uuid + "0"));
        assertEquals(uuid, CardYieldWriter.gameOf(uuid + "1"));
        assertEquals("0", CardYieldWriter.seatOf(uuid + "0"));
        assertEquals("1", CardYieldWriter.seatOf(uuid + "1"));
    }

    @Test
    void differentGamesGetDifferentKeys() {
        String first = "8f14e45f-ceea-467f-a1b2-0123456789ab";
        String second = "3c59dc04-8e5e-4f0b-9a1c-aab123456789";
        assertEquals(false, CardYieldWriter.gameOf(first + "0").equals(CardYieldWriter.gameOf(second + "1")));
    }

    @Test
    void aPlainUuidIsNotTruncated() {
        String uuid = "8f14e45f-ceea-467f-a1b2-0123456789ab";
        assertEquals(uuid, CardYieldWriter.gameOf(uuid));
        assertEquals("", CardYieldWriter.seatOf(uuid));
    }
}
