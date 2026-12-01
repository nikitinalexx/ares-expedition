package com.terraforming.ares.services;

import com.terraforming.ares.dto.ActionsDto;
import com.terraforming.ares.factories.GameFactory;
import com.terraforming.ares.factories.StateFactory;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.repositories.caching.CachingGameRepository;
import com.terraforming.ares.states.State;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * Created by oleksii.nikitin
 * Creation date 25.04.2022
 */
@Service
@RequiredArgsConstructor
public class GameService {
    private final GameFactory gameFactory;
    private final CachingGameRepository gameRepository;
    private final StateFactory stateFactory;
    private final StateContextProvider stateContextProvider;

    public MarsGame startNewGame(GameParameters gameParameters) {
        MarsGame game = gameFactory.createMarsGame(gameParameters);

        gameRepository.newGame(game);

        return game;
    }

    public MarsGame createNewSimulation(GameParameters gameParameters) {
        MarsGame game = gameFactory.createMarsGame(gameParameters);
        // Data generation with latent plans: every computer seat gets a random code, which switches its exploration
        // profile and is visible to its own policy (private). Off by default; a deployed game keeps code 0.
        if (com.terraforming.ares.services.agent.PlanCodes.randomGeneration()) {
            for (Player player : game.getPlayerUuidToPlayer().values()) {
                if (player.isComputer()) {
                    player.setPlanCode(com.terraforming.ares.services.agent.PlanCodes.random());
                }
            }
        } else {
            // A fixed code for every computer seat: how a candidate style is measured against another (same model, one
            // bit pattern) and how a chosen style is deployed in a real game. The SECOND model set can carry its own code
            // (`ares.agent.planCode2`), so a plan cell does not force our plan onto the opponent as well - without this,
            // "our code 5 against the champion's code 0" is impossible and every plan comparison is confounded.
            int fixed = com.terraforming.ares.services.agent.PlanCodes.fixed();
            int second = com.terraforming.ares.services.agent.PlanCodes.fixedSecond();
            for (Player player : game.getPlayerUuidToPlayer().values()) {
                if (!player.isComputer()) {
                    continue;
                }
                int code = second != com.terraforming.ares.services.agent.PlanCodes.NO_FIXED_CODE
                        && player.getDifficulty() == PlayerDifficulty.AGENT_V2
                        ? second : fixed;
                if (code != com.terraforming.ares.services.agent.PlanCodes.NO_FIXED_CODE) {
                    player.setPlanCode(code);
                }
            }
        }
        return game;
    }

    public MarsGame getGame(String playerUuid) {
        return gameRepository.getGameByPlayerUuid(playerUuid);
    }

    public ActionsDto getNextActions(String playerUuid) {
        MarsGame game = gameRepository.getGameByPlayerUuid(playerUuid);
        State currentState = stateFactory.getCurrentState(game);

        ActionsDto.ActionsDtoBuilder builder = ActionsDto.builder();

        builder.playersToNextAction(playerUuid, currentState.nextAction(stateContextProvider.createStateContext(playerUuid)).name());

        game.getPlayerUuidToPlayer()
                .values()
                .stream()
                .map(Player::getUuid)
                .filter(uuid -> !uuid.equals(playerUuid))
                .forEach(uuid -> builder.playersToNextAction(uuid, currentState.nextAction(stateContextProvider.createStateContext(uuid)).name()));

        return builder.build();
    }

    public ActionsDto getNextActions(MarsGame game, String playerUuid) {
        State currentState = stateFactory.getCurrentState(game);

        ActionsDto.ActionsDtoBuilder builder = ActionsDto.builder();

        builder.playersToNextAction(playerUuid, currentState.nextAction(stateContextProvider.createStateContext(playerUuid)).name());

        game.getPlayerUuidToPlayer()
                .values()
                .stream()
                .map(Player::getUuid)
                .filter(uuid -> !uuid.equals(playerUuid))
                .forEach(uuid -> builder.playersToNextAction(uuid, currentState.nextAction(stateContextProvider.createStateContext(uuid)).name()));

        return builder.build();
    }

    public List<TurnType> getPossibleTurns(String playerUuid) {
        MarsGame game = gameRepository.getGameByPlayerUuid(playerUuid);

        return stateFactory.getCurrentState(game).getPossibleTurns(stateContextProvider.createStateContext(playerUuid));
    }

    public List<TurnType> getPossibleTurns(MarsGame game, String playerUuid) {
        return stateFactory.getCurrentState(game).getPossibleTurns(stateContextProvider.createStateContext(playerUuid));
    }

}
