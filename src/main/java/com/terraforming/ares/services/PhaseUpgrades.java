package com.terraforming.ares.services;

import com.terraforming.ares.model.Player;

/**
 * The phase-upgrade legality rule (owner, 29/11): each phase has two upgrades. Choosing the EXACT upgrade a phase
 * already owns is a no-op - it spends the card and buys nothing - and is a bug whenever at least one phase still has no
 * upgrade. Switching to the OTHER upgrade of the same phase is a real change and stays legal. When every phase is
 * upgraded the duplicate is not forbidden here (the card may only offer that pair), but the agent's menu no longer
 * prefers it.
 */
public final class PhaseUpgrades {

    public static final int PHASES = 5;

    private PhaseUpgrades() {
    }

    /** At least one of the five phases has no upgrade at all. */
    public static boolean hasUnupgradedPhase(Player player) {
        for (int phase = 1; phase <= PHASES; phase++) {
            if (!player.isPhaseUpgraded(phase)) {
                return true;
            }
        }
        return false;
    }

    /** The upgrade is exactly the one this phase already owns (the no-op case). */
    public static boolean isDuplicate(Player player, int upgrade) {
        // The input encodes phase = upgrade / 2 and type = upgrade % 2 + 1; hasPhaseUpgrade expects phase * 3 + type.
        int phase = upgrade / 2;
        int type = upgrade % 2 + 1;
        return player.hasPhaseUpgrade(phase * 3 + type);
    }

    /** Allowed unless it is the exact duplicate while another phase still has no upgrade. */
    public static boolean isAllowed(Player player, int upgrade) {
        return !(isDuplicate(player, upgrade) && hasUnupgradedPhase(player));
    }
}
