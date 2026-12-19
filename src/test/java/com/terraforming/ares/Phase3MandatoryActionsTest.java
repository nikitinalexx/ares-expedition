package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.ai.AiService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Phase 3 mandatory conversion fallback and legal-turn consistency for the learned agent. */
class Phase3MandatoryActionsTest extends EngineTestBase {
    @Autowired GameService gameService;
    @Autowired MarsContextProvider marsContextProvider;
    @Autowired AgentDecisionService agentDecisionService;
    @Autowired AiService aiService;

    private static final class StopPolicy extends NeuralPolicy {
        StopPolicy() { super(); }
        @Override public int choose(Decision decision, boolean strongAnswer) {
            return decision.candidates().size() - 1;
        }
    }

    @Test
    void agentDoesNotSkipWhenMandatoryTerraformingActionIsTheOnlyLegalChoice() throws Exception {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
        Player player = game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals("A")).findFirst().orElseThrow();
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            while (p.getNextTurn() != null) p.removeNextTurn();
            p.getBuilds().clear();
        }
        player.setPlants(20);
        player.setHeat(0);
        player.setMc(0);
        List<TurnType> possible = gameService.getPossibleTurns(game, player.getUuid());
        assertTrue(possible.contains(TurnType.PLANT_FOREST), "fixture must have a legal plant->forest conversion");
        assertFalse(possible.contains(TurnType.SKIP_TURN),
                "engine must not offer skip while a mandatory terraforming conversion is possible, got " + possible);
        int forestsBefore = player.getForests();

        Field policyField = AgentDecisionService.class.getDeclaredField("neuralPolicy");
        policyField.setAccessible(true);
        Object originalPolicy = policyField.get(agentDecisionService);
        try {
            policyField.set(agentDecisionService, new StopPolicy());
            aiService.processAiTurn(game, player);
        } finally {
            policyField.set(agentDecisionService, originalPolicy);
        }
        assertTrue(player.getForests() > forestsBefore,
                "agent must take the mandatory conversion instead of an illegal skip");
        assertTrue(player.getNextTurn() == null || player.getNextTurn().getType() != TurnType.SKIP_TURN,
                "an illegal SKIP_TURN must not be queued");
    }
}
