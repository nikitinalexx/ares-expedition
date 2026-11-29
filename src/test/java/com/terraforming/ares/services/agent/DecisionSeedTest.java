package com.terraforming.ares.services.agent;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

/**
 * A counterfactual pair is only paired if both arms run the same continuation at the same decision. A sequential
 * thread RNG cannot give that: the arms consume it in different orders. `-Dares.agent.search.seed` derives the seed
 * from the decision itself (turn, seat, type, observation, menu), so the same decision gets the same seed in both arms
 * while a state the action genuinely changed gets its own (29/11 review, METHOD 26).
 */
class DecisionSeedTest {

    private static Decision decision(float[] observation, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[]{0f}));
        }
        return new Decision(DecisionType.BUILD_CARD, "p", observation, candidates);
    }

    private static final Player PLAYER = Player.builder().uuid("p").build();
    private static final MarsGame GAME = new MarsGame();

    @Test
    void theSameDecisionGetsTheSameSeed() {
        Decision d = decision(new float[]{0.5f, 1f}, 7, 11);
        assertEquals(OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, d),
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, d),
                "the same decision must replay the same continuation");
    }

    @Test
    void theBaseSeedChangesTheSeed() {
        Decision d = decision(new float[]{0.5f}, 7);
        assertNotEquals(OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, d),
                OnePlySearch.decisionSeed(43L, 1L, GAME, PLAYER, d));
    }

    @Test
    void theObservationChangesTheSeed() {
        assertNotEquals(
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, decision(new float[]{0.5f}, 7)),
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, decision(new float[]{0.75f}, 7)));
    }

    @Test
    void theMenuChangesTheSeed() {
        float[] observation = {0.5f};
        assertNotEquals(
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, decision(observation, 7, 9)),
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, decision(observation, 7, 11)));
    }

    @Test
    void theSeatChangesTheSeed() {
        Decision d = decision(new float[]{0.5f}, 7);
        assertNotEquals(
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, d),
                OnePlySearch.decisionSeed(42L, 1L, GAME, Player.builder().uuid("q").build(), d));
    }

    @Test
    void theSaltSeparatesTheAllocationStreamFromTheEvaluationStream() {
        Decision d = decision(new float[]{0.5f}, 7);
        assertNotEquals(
                OnePlySearch.decisionSeed(42L, 1L, GAME, PLAYER, d),
                OnePlySearch.decisionSeed(42L, OnePlySearch.SEED_SALT_EVAL, GAME, PLAYER, d),
                "an evaluation must not replay the worlds the pick was selected on");
    }

    @Test
    void anAllocationSeedRequiresAConfiguredSearchSeed() {
        Decision d = decision(new float[]{0.5f}, 7);
        assertThrows(IllegalStateException.class, () -> OnePlySearch.allocationSeed(GAME, PLAYER, d),
                "without ares.agent.search.seed the allocation worlds are not reproducible, so no disjoint evaluation");
    }
}
