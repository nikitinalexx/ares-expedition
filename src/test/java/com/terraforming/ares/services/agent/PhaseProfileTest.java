package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * A plan is a DISTRIBUTION over phases, and the generator must be able to say one.
 * <p>
 * Why: the critic of 01/12 (docs/archive/CRITIC_3011.md, section 3.1) showed that `preferPhase=5,1,2` is a priority list - at rate
 * 1 it cycles 5-&gt;1-&gt;2, never touches phase 4 (income) and starves the economy, so the corpus is not the plan the owner
 * described. `phaseProfile=5:0.4,1:0.25,2:0.2,4:0.15` is the distribution form. The pick is pure and testable; a weighted
 * nudge that silently returns -1 would be the defect class of L410/L412/L416 all over again.
 */
class PhaseProfileTest {

    @Test
    void aWeightedRollLandsInTheRightBucket() {
        List<Double> weights = List.of(0.40, 0.25, 0.20, 0.15);
        assertEquals(0, AgentDecisionService.weightedIndex(weights, 0.00));
        assertEquals(0, AgentDecisionService.weightedIndex(weights, 0.39));
        assertEquals(1, AgentDecisionService.weightedIndex(weights, 0.40));
        assertEquals(1, AgentDecisionService.weightedIndex(weights, 0.64));
        assertEquals(2, AgentDecisionService.weightedIndex(weights, 0.65));
        assertEquals(3, AgentDecisionService.weightedIndex(weights, 0.99));
    }

    @Test
    void aZeroWeightPhaseIsNeverPicked() {
        List<Double> weights = List.of(0.0, 1.0);
        assertEquals(1, AgentDecisionService.weightedIndex(weights, 0.0));
        assertEquals(1, AgentDecisionService.weightedIndex(weights, 0.999));
    }

    @Test
    void aRollOutsideTheMassFallsThroughInsteadOfGuessing() {
        assertEquals(-1, AgentDecisionService.weightedIndex(List.of(0.5, 0.5), 1.0));
        assertEquals(-1, AgentDecisionService.weightedIndex(List.of(0.0, 0.0), 0.1));
    }
}
