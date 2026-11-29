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
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

/**
 * The phase fork (E1 of the phase-style line): the capture must force the NAMED phase, only in states the question is
 * about, and never a random candidate. A wrong force would compare the policy with itself and report a zero - the same
 * class of silent no-op the 29/11 reviews closed.
 */
class PhaseForkCaptureTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE)
                .expansion(Expansion.DISCOVERY)
                .expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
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
    void theForkCapturesTheForcedPhaseNotARandomOne() {
        RelabelGreedy.ExploreCapture fork = new RelabelGreedy.ExploreCapture(
                DecisionType.PICK_PHASE, 1.0, 5L, () -> false, 1,
                (decision, g, p) -> true, 0);
        assertEquals(-1, fork.beforeChoice(phaseDecision(1, 2, 3), game(), player("p")));
        assertEquals(1, fork.chosenId, "the fork must force the named phase, not a random candidate");
        assertNotNull(fork.snapshot);
    }

    @Test
    void anIneligibleStateIsNotCaptured() {
        RelabelGreedy.ExploreCapture fork = new RelabelGreedy.ExploreCapture(
                DecisionType.PICK_PHASE, 1.0, 5L, () -> false, 1,
                (decision, g, p) -> false, 0);
        assertEquals(-1, fork.beforeChoice(phaseDecision(1, 2, 3), game(), player("p")));
        assertNull(fork.snapshot, "a state outside the fork's condition must not become a row");
        assertFalse(fork.fired);
    }

    @Test
    void theForcedPhaseMustBeInTheCapturedMenu() {
        RelabelGreedy.ExploreCapture fork = new RelabelGreedy.ExploreCapture(
                DecisionType.PICK_PHASE, 1.0, 5L, () -> false, 1,
                (decision, g, p) -> decision.candidates().stream().anyMatch(c -> c.id() == 1), 0);
        assertEquals(-1, fork.beforeChoice(phaseDecision(2, 3, 4), game(), player("p")));
        assertNull(fork.snapshot);
    }
}
