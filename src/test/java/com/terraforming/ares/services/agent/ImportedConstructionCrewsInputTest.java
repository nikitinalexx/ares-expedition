package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.cards.green.ImportedConstructionCrews;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.InputFlag;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The owner's question (30/11) about the least-practised card: Imported Construction Crews upgrades TWO phase cards, and
 * the two must be DIFFERENT phases, neither wasted on an upgrade the player already owns while another phase is empty.
 * <p>
 * The engine has a hard guard (`UpgradePhaseHelper` throws on a duplicate upgrade while an unupgraded phase exists) and the
 * validator rejects two upgrades of the same phase. This test pins the AGENT half - the menu it offers for the second
 * upgrade must exclude the phase already used, and must not offer an upgrade the player already owns while another phase is
 * unupgraded. Without it the card would silently waste one of its two upgrades (or abort the build).
 */
class ImportedConstructionCrewsInputTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @Autowired
    BuildInputDecisions decisions;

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

    private static Set<Integer> ids(BuildInputDecisions.Slot slot) {
        return slot.choices().stream().map(BuildInputChoice::id).collect(Collectors.toSet());
    }

    @Test
    void theSecondUpgradeMustBeADifferentPhase() {
        MarsGame game = game();
        Player player = game.getPlayerUuidToPlayer().values().iterator().next();
        ImportedConstructionCrews crews = new ImportedConstructionCrews(1);
        Map<Integer, List<Integer>> input = new HashMap<>();

        BuildInputDecisions.Slot first = decisions.nextSlot(game, player, crews, input).orElseThrow();
        Set<Integer> firstIds = ids(first);
        assertTrue(firstIds.contains(0) && firstIds.contains(1),
                "a fresh player can take either upgrade of phase 1, got " + firstIds);

        input.put(InputFlag.PHASE_UPGRADE_CARD.getId(), List.of(0));   // phase 1, first upgrade
        BuildInputDecisions.Slot second = decisions.nextSlot(game, player, crews, input).orElseThrow();
        Set<Integer> secondIds = ids(second);
        assertFalse(secondIds.contains(0) || secondIds.contains(1),
                "the second upgrade may not stay in phase 1 (the validator would reject the build), got " + secondIds);
        assertTrue(secondIds.contains(2),
                "phase 2 must still be offered, got " + secondIds);
    }

    @Test
    void anOwnedUpgradeIsNotOfferedWhileAnotherPhaseIsEmpty() {
        MarsGame game = game();
        Player player = game.getPlayerUuidToPlayer().values().iterator().next();
        // A phase holds ONE upgrade (0 = default, 1 or 2). Phase 2 already owns type 2 (the index-3 option), so that exact
        // option is a duplicate and must not be offered while another phase is still empty. The OTHER option of the same
        // phase (index 2) is a different upgrade and is legal - it is not a wasted repeat.
        player.updatePhaseCard(1, 2);
        ImportedConstructionCrews crews = new ImportedConstructionCrews(1);
        BuildInputDecisions.Slot slot = decisions.nextSlot(game, player, crews, new HashMap<>()).orElseThrow();
        Set<Integer> ids = ids(slot);
        assertFalse(ids.contains(3),
                "the exact upgrade phase 2 already owns must be excluded, got " + ids);
        assertTrue(ids.contains(2),
                "the other upgrade of the same phase is a different choice and stays legal, got " + ids);
        assertTrue(ids.contains(0) && ids.contains(1),
                "phase 1 is empty and must stay available, got " + ids);
    }
}
