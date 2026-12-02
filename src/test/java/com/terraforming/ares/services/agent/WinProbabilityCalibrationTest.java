package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * Why: the win probability the UI shows is not the critics' logit - the critics are margin models, and showing {@code sigmoid(logit)} calls a
 * predicted margin of -20 a 27% chance while the measured rate there is 7%. The DEFAULT pair must already be the fitted one (this project's critics are
 * margin models); a probability-trained critic can opt back into the raw sigmoid with the properties.
 */
class WinProbabilityCalibrationTest {

    @Test
    void theDefaultIsTheFittedMarginCalibration() {
        // Refitted 02/12 (ml/win_probability.py, split by GAME) on 200 champion-vs-champion games and on 20 000 self-play games, which agree to
        // about 0.05 in each coefficient: (1.91, -0.26) and (1.79, -0.31), so the default is their middle (1.83, -0.29). The pair it replaced
        // (1.76, -0.83) was biased low by 7-13 points: it showed 50% where 62.7% actually won.
        assertEquals(0.4280f, OnePlySearch.defaultWinProbability(0f), 1e-3);
        assertEquals(0.1072f, OnePlySearch.defaultWinProbability(-1f), 1e-3);
    }

    @Test
    void aDedicatedDisplayCriticIsAMonotoneProbability() {
        // An outcome-trained critic is already a log-odds, so the display must NOT apply the margin calibration to it.
        assertEquals(0.5f, OnePlySearch.displayProbability(0f), 1e-6);
        assertEquals(0.26894143f, OnePlySearch.displayProbability(-1f), 1e-6);
        assertEquals(0.7310586f, OnePlySearch.displayProbability(1f), 1e-6);
        // and it must differ from the margin mapping, or the two properties would be indistinguishable
        assertEquals(true, OnePlySearch.displayProbability(0f) != OnePlySearch.defaultWinProbability(0f));
    }

    @Test
    void theRawSigmoidIsStillAvailable() {
        assertEquals(0.5f, OnePlySearch.calibratedProbability(0f, 1.0, 0.0), 1e-6);
        assertEquals(0.26894143f, OnePlySearch.calibratedProbability(-1f, 1.0, 0.0), 1e-6);
    }
}
