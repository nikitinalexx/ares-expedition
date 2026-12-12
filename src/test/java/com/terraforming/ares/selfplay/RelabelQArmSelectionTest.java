package com.terraforming.ares.selfplay;

import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.CardFeatures;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Which arms a capped menu is labelled on. The candidates arrive in id order, so "the first N" would mean "the N
 * lowest-numbered cards" - a bias in the LABEL that no amount of data can undo. The stop arm must survive the cap: it is
 * the only arm that says what doing nothing is worth, and the search's whole "build or not" question is that comparison.
 */
class RelabelQArmSelectionTest {

    private static Decision menu(int cards, boolean stop) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id = 0; id < cards; id++) {
            candidates.add(new Candidate(id, new float[]{0f}));
        }
        if (stop) {
            candidates.add(new Candidate(CardFeatures.STOP_ID, new float[]{1f}));
        }
        return new Decision(DecisionType.BUILD_CARD, "uuid", new float[4], candidates);
    }

    @Test
    void aMenuFitsUnderTheCapAndIsReturnedWhole() {
        List<Integer> arms = RelabelQ.selectArms(menu(3, true), 10, 7L);
        assertEquals(List.of(0, 1, 2, 3), arms);
    }

    @Test
    void theCapIsNeverTheLowestIds() {
        Set<Integer> shown = new HashSet<>();
        int biased = 0;
        for (long seed = 1; seed <= 40; seed++) {
            List<Integer> arms = RelabelQ.selectArms(menu(20, false), 4, seed);
            assertEquals(4, arms.size());
            if (arms.equals(List.of(0, 1, 2, 3))) {
                biased++;
            }
            shown.addAll(arms);
        }
        assertTrue(biased < 4, "the draw took the four lowest ids " + biased + " times in 40 - it is not a draw");
        assertEquals(20, shown.size(), "over 40 states every card must be reachable, or the cap is a filter on the catalogue");
    }

    @Test
    void theSelectionIsReproducibleForOneState() {
        List<Integer> first = RelabelQ.selectArms(menu(20, false), 4, 99L);
        List<Integer> second = RelabelQ.selectArms(menu(20, false), 4, 99L);
        assertEquals(first, second, "METHOD 26: the arms of one state must not change between runs");
        assertFalse(first.equals(RelabelQ.selectArms(menu(20, false), 4, 100L)),
                "a different state should draw a different sample (else the seed is ignored)");
    }

    @Test
    void theStopArmAlwaysSurvivesTheCap() {
        for (long seed = 1; seed <= 20; seed++) {
            Decision decision = menu(20, true);
            List<Integer> arms = RelabelQ.selectArms(decision, 3, seed);
            assertEquals(3, arms.size());
            boolean hasStop = arms.stream().anyMatch(i -> decision.candidates().get(i).id() == CardFeatures.STOP_ID);
            assertTrue(hasStop, "seed " + seed + " dropped the stop arm: 'do nothing' would have no label");
        }
    }
}
