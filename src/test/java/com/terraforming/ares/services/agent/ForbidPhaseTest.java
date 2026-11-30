package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * The "forbid a phase" arm (L401): the owner's observation is that a player forbidden phase 4 beats itself, and the mean
 * margin by picked phase puts phase 4 at the bottom. The arm is a MENU change, so it must be exact - it removes only the
 * named phase, and it never leaves an empty menu (the engine needs a choice).
 */
class ForbidPhaseTest {

    @Test
    void theNamedPhaseIsRemoved() {
        assertEquals(List.of(1, 2, 3, 5), PickPhaseDecisions.withoutForbidden(List.of(1, 2, 3, 4, 5), 4));
    }

    @Test
    void zeroMeansOff() {
        assertEquals(List.of(1, 2, 3, 4, 5), PickPhaseDecisions.withoutForbidden(List.of(1, 2, 3, 4, 5), 0));
    }

    @Test
    void anOutOfRangePhaseChangesNothing() {
        assertEquals(List.of(1, 2, 3), PickPhaseDecisions.withoutForbidden(List.of(1, 2, 3), 7));
        assertEquals(List.of(1, 2, 3), PickPhaseDecisions.withoutForbidden(List.of(1, 2, 3), -1));
    }

    @Test
    void theMenuNeverBecomesEmpty() {
        assertEquals(List.of(4), PickPhaseDecisions.withoutForbidden(List.of(4), 4),
                "a one-phase menu must stay one-phase: the engine has no empty menu");
    }
}
