package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.Constants;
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
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The phase fork (E1 of the phase-style line): the capture must force the NAMED phase, only in states the question is
 * about, and never a random candidate. A wrong force would compare the policy with itself and report a zero - the same
 * class of silent no-op the 29/11 reviews closed.
 */
class PhaseForkCaptureTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @Autowired
    RelabelGreedy relabel;

    @Autowired
    RelabelQ relabelQ;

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

    @Test
    void thePredicateUsesTheActualPhaseOneDiscount() {
        Player player = player("p");
        assertEquals(3, RelabelGreedy.phase1Discount(player), "the base pick is a -3 discount");
        player.updatePhaseCard(0, Constants.PHASE_1_UPGRADE_DISCOUNT);
        assertEquals(6, RelabelGreedy.phase1Discount(player), "the discount upgrade is -6");
        player.updatePhaseCard(0, Constants.PHASE_1_UPGRADE_BUILD_EXTRA);
        assertEquals(3, RelabelGreedy.phase1Discount(player),
                "the build-extra upgrade keeps the -3 first build and buys a second at -12");
    }

    @Test
    void theForceRecordsTheFirstBuildAfterTheForcedPhase() {
        RelabelGreedy.Force force = new RelabelGreedy.Force(
                DecisionType.PICK_PHASE, 1, "p", () -> false);
        assertEquals(0, force.beforeChoice(phaseDecision(1, 2, 3), game(), player("p")), "the force returns the index it takes");
        Decision build = new Decision(DecisionType.BUILD_CARD, "p", new float[0],
                List.of(new Candidate(41, new float[]{0f}), new Candidate(42, new float[]{0f})));
        force.afterChoice(build, game(), player("p"), 1);
        assertEquals(42, force.firstBuildId, "the conversion must be recorded, not guessed");
    }

    @Test
    void theStopArmIsTheStateItself() {
        MarsGame game = game();
        Player me = game.getPlayerUuidToPlayer().values().iterator().next();
        MarsGame copy = new MarsGame(game);
        Player mine = copy.getPlayerByUuid(me.getUuid());
        int mc = mine.getMc();
        int hand = mine.getHand().getCards().size();
        // The BUILD_CARD menu can offer stop ("build nothing"), and it carries no card id - the reason applyOn throws on it.
        assertTrue(relabelQ.applyCandidate(copy, mine, com.terraforming.ares.services.agent.CardFeatures.STOP_ID,
                        DecisionType.BUILD_CARD, 7L),
                "the stop arm must be a legal candidate; a thrown NPE here is an arm with no label");
        assertEquals(mc, mine.getMc(), "build nothing must not move money");
        assertEquals(hand, mine.getHand().getCards().size(), "build nothing must not move the hand");
    }
    @Test
    void theRelabelQPlayoutIsDeterministicAtAFixedSeed() {
        MarsGame game = game();
        String uuid = game.getPlayerUuidToPlayer().keySet().iterator().next();
        double first = relabelQ.playOut(new MarsGame(game), uuid, 99L);
        double second = relabelQ.playOut(new MarsGame(game), uuid, 99L);
        assertEquals(first, second, 0.0,
                "the paired Q labels need the same world and the same pinned continuation; a difference is unpaired noise");
    }

    @Test
    void thePlayoutIsDeterministicAtAFixedSeed() {
        MarsGame game = game();
        String uuid = game.getPlayerUuidToPlayer().keySet().iterator().next();
        double first = relabel.playOut(new MarsGame(game), uuid, null, 99L, true);
        double second = relabel.playOut(new MarsGame(game), uuid, null, 99L, true);
        assertEquals(first, second, 0.0,
                "the same state and seed must replay the same continuation; otherwise the fork is only root-paired");
    }
}
