package com.terraforming.ares.services.ai.advanced;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Planet;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.DraftCardsService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SpecialEffectsService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.advanced.features.table.TerraformingFeature;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * Pins the UNITS of the end-game window's predicate (the critic's residual, 14/12). The observation's first three
 * columns are {@code oxygen_left}, {@code temperature_left}, {@code oceans_left} as the fraction of the global still
 * REMAINING ({@code left / max}). This test pins the formula the encoder applies: a full global reads 1.0, a maxed
 * global reads 0.0 - so {@code max(*_left) <= 0.5} means "all three globals at least half-advanced" on the
 * observation's own scale, which the {@code terminalWindow} branch relies on.
 * <p>
 * Uses a real engine game/planet via Spring instead of Mockito mocks: the inline Mockito agent cannot instrument
 * classes on this JDK 25 host (L1553 portability fix).
 */
class TerraformingWindowUnitsTest extends EngineTestBase {

    @Autowired GameService gameService;
    @Autowired CardService cardService;
    @Autowired WinPointsService winPointsService;
    @Autowired DraftCardsService draftCardsService;
    @Autowired SpecialEffectsService specialEffectsService;

    @Test
    void theLeftRatiosAreOneWhenFullAndZeroWhenMaxed() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        TableContext ctx = new TableContext(game, players.get(0), players.get(1),
                cardService, winPointsService, draftCardsService, specialEffectsService);
        FeatureWriter writer = new FeatureWriter(3);

        // At game start no global is advanced: all three read 1.0 left.
        new TerraformingFeature().encode(ctx, writer);
        assertEquals(1.0f, writer.getData()[0], 1e-6f, "a full oxygen reads 1.0 left");
        assertEquals(1.0f, writer.getData()[1], 1e-6f, "a full temperature reads 1.0 left");
        assertEquals(1.0f, writer.getData()[2], 1e-6f, "full oceans read 1.0 left");

        Planet planet = game.getPlanet();
        while (!planet.isOxygenMax()) {
            planet.increaseOxygen();
        }
        while (!planet.isTemperatureMax()) {
            planet.increaseTemperature();
        }
        while (!planet.isOceansMax()) {
            planet.revealOcean();
        }
        writer.reset();
        new TerraformingFeature().encode(ctx, writer);
        assertEquals(0.0f, writer.getData()[0], 1e-6f, "a maxed oxygen reads 0.0 left");
        assertEquals(0.0f, writer.getData()[1], 1e-6f, "a maxed temperature reads 0.0 left");
        assertEquals(0.0f, writer.getData()[2], 1e-6f, "maxed oceans read 0.0 left");
    }
}
