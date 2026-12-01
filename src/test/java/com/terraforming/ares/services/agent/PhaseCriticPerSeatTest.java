package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Test;

import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertSame;

/**
 * A plan IS a phase policy, so a bundle-versus-bundle cell must not judge the candidate's plan with the champion's phase
 * critic (owner, 01/12: "по итогу нужен также критик"). The engine now reads
 * {@code -Dares.agent.valueModel.phase2} for the strong seat; this test pins the rule, because a per-seat property that is
 * silently ignored is the class of defect that has cost this project whole nights (L410, L412, L416).
 */
class PhaseCriticPerSeatTest {

    private static final List<MlpValueModel> SHARED = Collections.singletonList((MlpValueModel) null);
    private static final List<MlpValueModel> SECOND = Collections.singletonList((MlpValueModel) null);

    @Test
    void theStrongSeatUsesItsOwnPhaseCritic() {
        assertSame(SECOND, SeatCritics.pick(SHARED, SECOND, true));
    }

    @Test
    void theOrdinarySeatKeepsTheSharedOne() {
        assertSame(SHARED, SeatCritics.pick(SHARED, SECOND, false));
    }

    @Test
    void withoutAPhase2BothSeatsShareOne() {
        assertSame(SHARED, SeatCritics.pick(SHARED, List.of(), true),
                "an unset phase2 must not silently change the old contract");
    }
}
