package com.terraforming.ares.selfplay;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** The scorecard win metric must agree with the cells' aScore (draw worth half), not wins/games. */
class ScorecardMetricTest {
    @Test
    void drawsAreHalfAWin() {
        assertEquals(0.5, Scorecard.aScore(10, 0, 20), 1e-12);
        assertEquals(0.6, Scorecard.aScore(10, 4, 20), 1e-12, "10 wins + 4 draws = 12/20, not 10/20");
        assertEquals(0.55, Scorecard.aScore(9, 4, 20), 1e-12);
    }

    @Test
    void emptyGamesReturnsZeroNotNaN() {
        assertEquals(0.0, Scorecard.aScore(0, 0, 0), 1e-12);
    }
}
