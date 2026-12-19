package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Planet;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Endgame cleanup rules for the learned agent (Helion heat conversion). */
class EndgameRulesTest extends EngineTestBase {
    private static final int HELION_ID = 10000;

    @Autowired
    GameService gameService;
    @Autowired
    AgentDecisionService agentDecisionService;

    @Test
    void helionConvertsHeatToMcAtEndgameWhenHandIsEmpty() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        Planet planet = game.getPlanet();
        while (!planet.isOceansMax()) {
            planet.revealOcean();
        }
        while (!planet.isTemperatureMax()) {
            planet.increaseTemperature();
        }
        while (!planet.isOxygenMax()) {
            planet.increaseOxygen();
        }
        assertTrue(game.gameEndCondition(), "fixture must be in game-end condition");
        Player player = game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals("A")).findFirst().orElseThrow();
        player.setSelectedCorporationCard(HELION_ID);
        player.getHand().getCards().clear();
        player.setMc(0);
        player.setHeat(5);
        int trBefore = player.getTerraformingRating();
        assertTrue(agentDecisionService.endgame(game, player, List.of(TurnType.STANDARD_PROJECT, TurnType.GAME_END_CONFIRM)));
        assertEquals(5, player.getMc(), "Helion's 5 heat must become 5 MC even with empty hand");
        assertEquals(0, player.getHeat(), "heat must be converted at endgame");
        assertEquals(trBefore, player.getTerraformingRating(), "conversion does not change TR");
        assertEquals(TurnType.GAME_END_CONFIRM, player.getNextTurn().getType(),
                "after conversion with MC below cheapest SP, confirm end");
    }
}
