package com.terraforming.ares.services;

import com.terraforming.ares.model.Player;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The owner's hard phase-upgrade rule (29/11): each phase has two upgrades. Buying the EXACT upgrade a phase already
 * owns is a wasted card and must never happen while another phase has no upgrade. Switching to the other upgrade of the
 * same phase is a real change and stays legal. The engine guard is the fail-fast; the agent menus drop the option.
 */
class PhaseUpgradeSanityTest {

    private static Player player() {
        return Player.builder().uuid("p")
                .phaseCards(new java.util.ArrayList<>(java.util.List.of(0, 0, 0, 0, 0))).build();
    }

    @Test
    void theDuplicateUpgradeWithAnotherUnupgradedPhaseIsRejected() {
        Player player = player();
        player.updatePhaseCard(0, 1); // phase 1 already has upgrade 1
        IllegalStateException e = assertThrows(IllegalStateException.class,
                () -> UpgradePhaseHelper.upgradePhase(player, 0),
                "buying the same phase-1 upgrade again while phases 2-5 are empty must fail loudly");
        assertTrue(e.getMessage().contains("already has upgrade"), e.getMessage());
    }

    @Test
    void switchingToTheOtherUpgradeOfTheSamePhaseIsAllowed() {
        Player player = player();
        player.updatePhaseCard(0, 1);
        UpgradePhaseHelper.upgradePhase(player, 1); // phase 1, the other upgrade
        assertTrue(player.hasPhaseUpgrade(2), "the switch must go through (phase 1, type 2)");
    }

    @Test
    void upgradingAnotherEmptyPhaseIsAllowed() {
        Player player = player();
        player.updatePhaseCard(0, 1);
        UpgradePhaseHelper.upgradePhase(player, 2); // phase 2, upgrade 1
        assertTrue(player.hasPhaseUpgrade(4), "phase 2, type 1");
    }

    @Test
    void whenEveryPhaseIsUpgradedTheDuplicateIsNotForbidden() {
        Player player = player();
        for (int phase = 0; phase < 5; phase++) {
            player.updatePhaseCard(phase, 1);
        }
        UpgradePhaseHelper.upgradePhase(player, 0); // no phase is empty; the card may only offer this pair
        assertTrue(player.hasPhaseUpgrade(1), "phase 1, type 1");
    }

    @Test
    void theMenuRuleDropsExactlyTheOwnedUpgrade() {
        Player player = player();
        player.updatePhaseCard(0, 1);
        assertFalse(PhaseUpgrades.isAllowed(player, 0), "phase 1, upgrade 1: owned, another phase is empty");
        assertTrue(PhaseUpgrades.isAllowed(player, 1), "phase 1, the other upgrade: a switch");
        assertTrue(PhaseUpgrades.isAllowed(player, 2), "phase 2, upgrade 1: an empty phase");
        assertTrue(PhaseUpgrades.hasUnupgradedPhase(player));
    }

    @Test
    void aFullyUpgradedPlayerHasNoEmptyPhase() {
        Player player = player();
        for (int phase = 0; phase < 5; phase++) {
            player.updatePhaseCard(phase, 1);
        }
        assertFalse(PhaseUpgrades.hasUnupgradedPhase(player));
    }
}
