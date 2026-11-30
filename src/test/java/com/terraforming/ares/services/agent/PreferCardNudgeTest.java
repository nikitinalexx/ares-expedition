package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Test;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The gate of the decision-gap arm (L374): the preference fires ONLY for a game whose plan code carries the bit, so the same
 * run contains the treated games and their control without needing a game seed. A bit of 0 (the default) must be a no-op:
 * a silent arm that fires everywhere would turn the corpus into one style and the comparison into noise.
 */
class PreferCardNudgeTest {

    @Test
    void theArmFiresOnlyWhenThePlanCarriesItsBit() {
        Set<Integer> cards = Set.of(10, 11);
        assertTrue(AgentDecisionService.prefersCards(1, 1, cards), "code 1 with bit 1");
        assertTrue(AgentDecisionService.prefersCards(3, 1, cards), "bit set among others");
        assertFalse(AgentDecisionService.prefersCards(2, 1, cards), "bit not set");
        assertFalse(AgentDecisionService.prefersCards(1, 0, cards), "bit 0 means the arm is off");
        assertFalse(AgentDecisionService.prefersCards(1, 1, Set.of()), "no cards configured, no arm");
    }

    @Test
    void theBitIsAGameStyleNotADecisionCoin() {
        // The same code must give the same answer every time it is asked: the arm is fixed at game start, which is what
        // makes the treated games a style rather than per-decision noise (the review's requirement).
        for (int i = 0; i < 100; i++) {
            assertTrue(AgentDecisionService.prefersCards(4, 4, Set.of(7)));
        }
    }
}
