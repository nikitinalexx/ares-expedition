package com.terraforming.ares.services.ai.advanced;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Planet;
import com.terraforming.ares.services.ai.advanced.features.table.TerraformingFeature;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/**
 * Pins the UNITS of the end-game window's predicate (the critic's residual, 14/12). The observation's first three
 * columns are {@code oxygen_left}, {@code temperature_left}, {@code oceans_left} as the fraction of the global still
 * REMAINING ({@code left / max}). This test pins the formula the encoder applies: a full global reads 1.0, a maxed
 * global reads 0.0 - so {@code max(*_left) <= 0.5} means "all three globals at least half-advanced" on the
 * observation's own scale, which the {@code terminalWindow} branch relies on.
 */
class TerraformingWindowUnitsTest {

    @Test
    void theLeftRatiosAreOneWhenFullAndZeroWhenMaxed() {
        MarsGame game = mock(MarsGame.class);
        Planet planet = mock(Planet.class);
        when(game.getPlanet()).thenReturn(planet);
        when(planet.oxygenLeft()).thenReturn(14);
        when(planet.oxygenMax()).thenReturn(14);
        when(planet.temperatureLeft()).thenReturn(38);
        when(planet.temperatureMax()).thenReturn(38);
        when(planet.oceansLeft()).thenReturn(9);
        when(planet.oceansMaxCount()).thenReturn(9);
        TableContext ctx = mock(TableContext.class);
        when(ctx.getGame()).thenReturn(game);

        FeatureWriter writer = new FeatureWriter(3);
        new TerraformingFeature().encode(ctx, writer);
        assertEquals(1.0f, writer.getData()[0], 1e-6f, "a full oxygen reads 1.0 left");
        assertEquals(1.0f, writer.getData()[1], 1e-6f, "a full temperature reads 1.0 left");
        assertEquals(1.0f, writer.getData()[2], 1e-6f, "full oceans read 1.0 left");

        when(planet.oxygenLeft()).thenReturn(0);
        when(planet.temperatureLeft()).thenReturn(0);
        when(planet.oceansLeft()).thenReturn(0);
        writer.reset();
        new TerraformingFeature().encode(ctx, writer);
        assertEquals(0.0f, writer.getData()[0], 1e-6f, "a maxed oxygen reads 0.0 left");
        assertEquals(0.0f, writer.getData()[1], 1e-6f, "a maxed temperature reads 0.0 left");
        assertEquals(0.0f, writer.getData()[2], 1e-6f, "maxed oceans read 0.0 left");
    }
}
