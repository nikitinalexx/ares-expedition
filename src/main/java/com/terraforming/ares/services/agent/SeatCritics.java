package com.terraforming.ares.services.agent;

import java.util.List;

/**
 * Which critic a seat uses for a menu that has a per-seat twin.
 * <p>
 * A plan IS a phase policy, so a bundle-versus-bundle cell must not judge the candidate's plan with the champion's phase
 * critic (owner, 01/12: "по итогу нужен также критик"). The rule lives here, outside {@link OnePlySearch}, because the
 * search's static initialiser reads a dozen system properties and cannot be loaded in a plain unit test - a rule that is
 * only exercised by a 5 000-game cell is a rule that can break silently.
 */
final class SeatCritics {

    private SeatCritics() {
    }

    /** The strong seat's critic when it has one; otherwise the shared critic both seats use. */
    static List<MlpValueModel> pick(List<MlpValueModel> shared, List<MlpValueModel> strong, boolean strongSeat) {
        return !strong.isEmpty() && strongSeat ? strong : shared;
    }
}
