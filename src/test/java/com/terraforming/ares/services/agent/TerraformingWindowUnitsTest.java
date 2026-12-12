package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Pins the UNITS of the end-game window's predicate (the critic's residual, 14/12). The observation's first three
 * columns are {@code oxygen_left}, {@code temperature_left}, {@code oceans_left} as the fraction of the global still
 * REMAINING ({@code left / max}, {@code TerraformingFeature}). At the game's start all three read ~1.0; the encoder's
 * formula {@code (max - current) / max} reads 0.0 when the global is maxed (the arithmetic the predicate relies on).
 * This is what makes {@code max(*_left) <= 0.5} mean "all three globals at least half-advanced".
 */
class TerraformingWindowUnitsTest extends EngineTestBase {

    @Autowired
    ObservationBuilder observationBuilder;
    @Autowired
    GameService gameService;

    @Test
    void theWindowColumnsReadOneAtTheStart() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE)
                .expansion(Expansion.DISCOVERY)
                .expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        Player me = game.getPlayerUuidToPlayer().values().iterator().next();
        float[] start = observationBuilder.build(game, me);
        assertTrue(start[0] > 0.9f, "oxygen_left must read ~1.0 at the start, got " + start[0]);
        assertTrue(start[1] > 0.9f, "temperature_left must read ~1.0 at the start, got " + start[1]);
        assertTrue(start[2] > 0.9f, "oceans_left must read ~1.0 at the start, got " + start[2]);
    }
}
