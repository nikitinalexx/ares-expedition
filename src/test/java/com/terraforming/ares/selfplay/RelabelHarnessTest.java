package com.terraforming.ares.selfplay;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The counterfactual tools must not fool themselves (29/11 review): the probe sees the decisions the search simulates,
 * and a menu is rebuilt from the state, so an index is not a name for an action.
 * <p>
 * A wrong force does not crash - it silently produces a row whose two "arms" are the same game, i.e. a zero effect.
 * These tests make that impossible: the force is by candidate id, it never fires inside a search, and a missing id is
 * an error instead of a zero.
 */
class RelabelHarnessTest {

    private static Decision decision(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[]{0f}));
        }
        return new Decision(DecisionType.BUILD_CARD, "p", new float[0], candidates);
    }

    private static Decision phaseDecision(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[]{0f}));
        }
        return new Decision(DecisionType.PICK_PHASE, "p", new float[0], candidates);
    }

    private static Player player(String uuid) {
        return Player.builder().uuid(uuid).build();
    }

    @Test
    void theForceUsesTheCandidateIdNotItsIndex() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 11, "p", () -> false);
        assertEquals(2, force.beforeChoice(decision(7, 9, 11), null, player("p")),
                "the id 11 sits at index 2 here; a force by index would pick 9 after a menu reorder");
        assertTrue(force.used);
        assertEquals(1, force.uses, "a fired force is used exactly once");
        assertEquals(-1, force.beforeChoice(decision(7, 9, 11), null, player("p")),
                "the force is one shot: every later decision must be the deployed player's");
        assertEquals(1, force.uses, "a later decision cannot consume the one-shot force again");
    }

    @Test
    void theForceFindsTheIdAtAnyIndex() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 11, "p", () -> false);
        assertEquals(0, force.beforeChoice(decision(11, 7, 9), null, player("p")),
                "the same action must be forced when the menu order changed");
    }

    @Test
    void theForceNeverFiresInsideTheSearch() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 11, "p", () -> true);
        assertEquals(-1, force.beforeChoice(decision(7, 11), null, player("p")),
                "a rollout's inner decision must not consume the one-shot force");
        assertFalse(force.used);
    }

    @Test
    void theForceIgnoresTheOtherSeat() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 11, "somebody-else", () -> false);
        assertEquals(-1, force.beforeChoice(decision(7, 11), null, player("p")));
        assertFalse(force.used);
    }

    @Test
    void aMenuWithoutTheCandidateIsAnErrorNotAZeroRow() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 99, "p", () -> false);
        assertThrows(IllegalStateException.class,
                () -> force.beforeChoice(decision(7, 11), null, player("p")),
                "a snapshot that cannot reproduce the menu must fail the position, not write a fake zero");
    }

    @Test
    void theCaptureHooksDoNotCaptureInsideTheSearch() {
        RelabelGreedy.ExploreCapture greedy =
                new RelabelGreedy.ExploreCapture(DecisionType.BUILD_CARD, 1.0, 1L, () -> true,
                        0, (decision, game, player) -> true);
        assertEquals(-1, greedy.beforeChoice(decision(7, 11), null, player("p")));
        assertNull(greedy.snapshot);

        RelabelQ.Capture q = new RelabelQ.Capture(DecisionType.BUILD_CARD, 1L, () -> true, 0);
        assertEquals(-1, q.beforeChoice(decision(7, 11), null, player("p")));
        assertNull(q.snapshot);
    }

}
