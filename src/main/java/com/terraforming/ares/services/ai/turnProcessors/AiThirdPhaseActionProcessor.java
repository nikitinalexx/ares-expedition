package com.terraforming.ares.services.ai.turnProcessors;

import com.terraforming.ares.cards.blue.*;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.*;
import com.terraforming.ares.model.ai.AiExperimentalTurn;
import com.terraforming.ares.model.ai.AiTurnChoice;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.CardValidationService;
import com.terraforming.ares.services.StandardProjectService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.ai.*;
import com.terraforming.ares.services.ai.dto.ActionInputParamsResponse;
import com.terraforming.ares.services.ai.dto.BuildProjectPrediction;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.helpers.AiPaymentService;
import com.terraforming.ares.services.ai.network2.Network2ThirdPhaseActionProcessor;
import com.terraforming.ares.services.ai.turnProcessors.random.AiRandomThirdPhaseActionProcessor;
import org.springframework.stereotype.Component;

import java.util.*;
import java.util.stream.Collectors;

/**
 * Created by oleksii.nikitin
 * Creation date 23.11.2022
 */
@Component
public class AiThirdPhaseActionProcessor {
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final AiPaymentService aiPaymentHelper;
    private final AiCardActionHelper aiCardActionHelper;
    private final StandardProjectService standardProjectService;
    private final AiCardBuildParamsService aiCardBuildParamsService;
    private final TestAiService testAiService;
    private final AiCardValidationService aiCardValidationService;
    private final AiBuildProjectService aiBuildProjectService;
    private final DeepNetwork deepNetwork;
    private final CardValidationService cardValidationService;
    private final AiEndgameService aiEndgameService;
    private final AiRandomThirdPhaseActionProcessor aiRandomThirdPhaseActionProcessor;
    private final Network2ThirdPhaseActionProcessor network2ThirdPhaseActionProcessor;
    private final AgentDecisionService agentDecisionService;

    public AiThirdPhaseActionProcessor(AiTurnService aiTurnService,
                                       CardService cardService,
                                       AiPaymentService aiPaymentHelper,
                                       AiCardActionHelper aiCardActionHelper,
                                       StandardProjectService standardProjectService,
                                       AiCardBuildParamsService aiCardBuildParamsService,
                                       TestAiService testAiService,
                                       AiCardValidationService aiCardValidationService, AiBuildProjectService aiBuildProjectService, DeepNetwork deepNetwork, CardValidationService cardValidationService,
                                       AiEndgameService aiEndgameService,
                                       AiRandomThirdPhaseActionProcessor aiRandomThirdPhaseActionProcessor, Network2ThirdPhaseActionProcessor network2ThirdPhaseActionProcessor,
                                       AgentDecisionService agentDecisionService) {
        this.aiTurnService = aiTurnService;
        this.cardService = cardService;
        this.aiPaymentHelper = aiPaymentHelper;
        this.aiCardActionHelper = aiCardActionHelper;
        this.standardProjectService = standardProjectService;
        this.aiCardBuildParamsService = aiCardBuildParamsService;
        this.testAiService = testAiService;
        this.aiCardValidationService = aiCardValidationService;
        this.aiBuildProjectService = aiBuildProjectService;
        this.deepNetwork = deepNetwork;
        this.cardValidationService = cardValidationService;
        this.aiEndgameService = aiEndgameService;
        this.aiRandomThirdPhaseActionProcessor = aiRandomThirdPhaseActionProcessor;
        this.network2ThirdPhaseActionProcessor = network2ThirdPhaseActionProcessor;
        this.agentDecisionService = agentDecisionService;
    }

    public boolean processTurn(List<TurnType> possibleTurns, MarsGame game, Player player) {
        if (player.getDifficulty().isAgent()) {
            return processAgentTurn(possibleTurns, game, player);
        }
        if (player.getDifficulty().EXPERIMENTAL_TURN == AiExperimentalTurn.EXPERIMENT) {
            return network2ThirdPhaseActionProcessor.processTurn(game, player, possibleTurns);
        }
        if (player.getDifficulty().THIRD_PHASE_ACTION == AiTurnChoice.RANDOM) {
            return aiRandomThirdPhaseActionProcessor.processTurn(game, player, possibleTurns);
        }
        boolean played = playBlueCards(possibleTurns, game, player);
        if (played) {
            return true;
        } else if (doMandatoryResourceIntoTerraformingActions(possibleTurns, game, player)) {
            return true;
        }

        if (player.getSelectedCorporationCard() == 10000 || player.getSelectedCorporationCard() == 10100) {
            if (game.getPlanetAtTheStartOfThePhase().isTemperatureMax() && player.getHeat() > 0) {
                player.setMc(player.getMc() + player.getHeat());
                player.setHeat(0);
                return true;
            }
        }

        if (game.getPlanetAtTheStartOfThePhase().isTemperatureMax() && player.getHeat() > 0) {
            Deck activatedBlueCards = player.getActivatedBlueCards();

            Boolean madeTurn = player.getPlayed().getCards().stream()
                    .map(cardService::getCard)
                    .filter(card -> card.getCardMetadata() != null && card.getCardMetadata().getCardAction() == CardAction.POWER_INFRASTRUCTURE)
                    .filter(c -> !activatedBlueCards.containsCard(c.getId()))
                    .findAny()
                    .map(powerInfrastructureCard -> {
                        aiTurnService.performBlueAction(
                                game,
                                player,
                                powerInfrastructureCard.getId(),
                                Map.of(InputFlag.DISCARD_HEAT.getId(), List.of(player.getHeat()))
                        );
                        return true;
                    }).orElse(false);

            if (madeTurn) {
                return true;
            }
        }

        if (aiEndgameService.doFinalActionsIfGameFinished(game, player)) {
            return true;
        }

        aiTurnService.skipTurn(player);
        return true;
    }

    /**
     * Agent spends (standard project / conversion / Helion heat), then activates blues one at a time, or stops.
     * After a standard-action stop the agent still chooses blues; after a blue stop it must not fall back to SMART
     * blue heuristics, but may still finish leftover builds and endgame.
     */
    private boolean processAgentTurn(List<TurnType> possibleTurns, MarsGame game, Player player) {
        if (agentDecisionService.unmiRt(game, player, possibleTurns).isPresent()) {
            agentDecisionService.playUnmiRt(game, player);
            return true;
        }
        var spend = agentDecisionService.standardAction(game, player, possibleTurns);
        if (spend.isPresent()) {
            agentDecisionService.playStandardAction(game, player, spend.get());
            return true;
        }
        var blue = agentDecisionService.blueAction(game, player);
        if (blue.isPresent()) {
            agentDecisionService.playBlueAction(game, player, blue.get());
            return true;
        }
        if (buildProjectsIfPossible(game, player, possibleTurns)) {
            return true;
        }
        if (agentDecisionService.endgame(game, player, possibleTurns)) {
            return true;
        }
        if (doMandatoryResourceIntoTerraformingActions(possibleTurns, game, player)) {
            return true;
        }
        aiTurnService.skipTurn(player);
        return true;
    }

    private boolean playBlueCards(List<TurnType> possibleTurns, MarsGame game, Player player) {
        Deck activatedBlueCards = player.getActivatedBlueCards();
        Deck activatedBlueCardsTwice = player.getActivatedBlueCardsTwice();

        List<Card> notUsedBlueCards = player.getPlayed().getCards().stream()
                .map(cardService::getCard)
                .filter(Card::isActiveCard)
                .filter(c -> !activatedBlueCards.containsCard(c.getId()))
                .collect(Collectors.toList());

        boolean actionPerformed = performCardActionOrStandardProject(game, player, notUsedBlueCards);

        if (actionPerformed) {
            return true;
        }

        if (player.getBlueActionExtraActivationsLeft() > 0) {
            List<Card> actionBlueCards = player.getPlayed().getCards().stream()
                    .map(cardService::getCard)
                    .filter(Card::isActiveCard)
                    .filter(c -> !activatedBlueCardsTwice.containsCard(c.getId()))
                    .collect(Collectors.toList());

            actionPerformed = performCardActionOrStandardProject(game, player, actionBlueCards);
        }

        if (actionPerformed) {
            return true;
        }

        if (!game.gameEndCondition() && aiEndgameService.canFinishGame(game, player) && (player.getDifficulty().THIRD_PHASE_ACTION != AiTurnChoice.NETWORK || deepNetwork.testState(game, player) >= 0.6)) {
            if (!player.getHand().isEmpty()) {
                aiTurnService.sellCards(player, game, new ArrayList<>(player.getHand().getCards()));
                return true;
            }
            if (game.getPlanet().temperatureLeft() > 0) {
                aiTurnService.standardProjectTurn(game, player, StandardProjectType.TEMPERATURE);
                return true;
            }
            if (game.getPlanet().oxygenLeft() > 0) {
                aiTurnService.standardProjectTurn(game, player, StandardProjectType.FOREST);
                return true;
            }
            if (game.getPlanet().oceansLeft() > 0) {
                aiTurnService.standardProjectTurn(game, player, StandardProjectType.OCEAN);
                return true;
            }
            if (game.getPlanet().infrastructureLeft() > 0) {
                aiTurnService.standardProjectTurn(game, player, StandardProjectType.INFRASTRUCTURE);
                return true;
            }
        }

        boolean buildProjects = buildProjectsIfPossible(game, player, possibleTurns);

        if (buildProjects) {
            return true;
        }

        return false;
    }

    private boolean buildProjectsIfPossible(MarsGame game, Player player, List<TurnType> possibleTurns) {
        if (!player.getBuilds().isEmpty()) {

            Card cardToBuild = null;

            switch (player.getDifficulty().THIRD_PHASE_ACTION) {
                case NETWORK:
                    BuildProjectPrediction bestProjectToBuild = aiBuildProjectService.getBestProjectToBuild(
                            game, player, null, ProjectionStrategy.FROM_PHASE
                    );
                    if (bestProjectToBuild.isCanBuild()) {
                        cardToBuild = bestProjectToBuild.getCard();
                        break;
                    } else {
                        //go to RANDOM switch case
                    }
                case RANDOM:
                case SMART:
                    List<Card> availableCards = player.getHand()
                            .getCards()
                            .stream()
                            .map(cardService::getCard)
                            .filter(card -> (possibleTurns.contains(TurnType.BUILD_BLUE_RED_PROJECT) && card.getColor() != CardColor.GREEN)
                                    || (possibleTurns.contains(TurnType.BUILD_GREEN_PROJECT) && card.getColor() == CardColor.GREEN))
                            .filter(card -> aiCardValidationService.isValid(game, player, card))
                            .collect(Collectors.toList());

                    if (!availableCards.isEmpty()) {
                        cardToBuild = availableCards.stream().max(Comparator.comparingInt(Card::getPrice)).orElseThrow();
                    }
            }

            if (cardToBuild != null) {
                Map<Integer, List<Integer>> inputParams = aiCardBuildParamsService.getInputParamsForBuild(game, player, cardToBuild);
                aiTurnService.buildProject(
                        game, player, cardToBuild.getId(), aiPaymentHelper.getCardPayments(game, player, cardToBuild, inputParams),
                        inputParams
                );
                return true;
            }
        }

        return false;
    }

    private boolean doMandatoryResourceIntoTerraformingActions(List<TurnType> possibleTurns, MarsGame game, Player player) {
        if (possibleTurns.contains(TurnType.INCREASE_INFRASTRUCTURE)) {
            aiTurnService.increaseInfrastructure(player, game, Map.of());
            return true;
        }
        if (possibleTurns.contains(TurnType.INCREASE_TEMPERATURE)) {
            aiTurnService.increaseTemperature(game, player);
            return true;
        }
        if (possibleTurns.contains(TurnType.PLANT_FOREST)) {
            aiTurnService.plantForest(game, player);
            return true;
        }
        return false;
    }

    private final Set<Class<?>> ACTIONS_THAT_REQUIRE_NETWORK_VALIDATION = Set.of(
            AquiferPumping.class,
            DevelopedInfrastructure.class,
            SolarPunk.class,
            VolcanicPools.class,
            WaterImportFromEuropa.class,
            ProgressivePolicies.class,
            ExperimentalTechnology.class,
            CommunityAfforestation.class,
            GasCooledReactors.class
    );

    private boolean performCardActionOrStandardProject(MarsGame game, Player player, List<Card> cards) {
        if (cards.isEmpty()) {
            return doStandardTurnIfBetterThanChance(deepNetwork.testState(game, player), game, player);
        }
        cards = new ArrayList<>(cards);

        List<Card> cardsThatDontRequireNetworkValidation = List.of();
        List<Card> cardsThatRequireNetworkValidation = List.of();

        switch (player.getDifficulty().THIRD_PHASE_ACTION) {
            case RANDOM:
            case SMART:
                cardsThatDontRequireNetworkValidation = cards;
                break;
            case NETWORK:
                cardsThatDontRequireNetworkValidation = cards.stream()
                        .filter(card -> !ACTIONS_THAT_REQUIRE_NETWORK_VALIDATION.contains(card.getClass()))
                        .collect(Collectors.toList());
                cardsThatRequireNetworkValidation = cards.stream()
                        .filter(card -> ACTIONS_THAT_REQUIRE_NETWORK_VALIDATION.contains(card.getClass()))
                        .collect(Collectors.toList());
                break;
        }

        while (!cardsThatDontRequireNetworkValidation.isEmpty()) {
            Card selectedCard = cardsThatDontRequireNetworkValidation.get(0);

            if (aiCardActionHelper.isUsablePlayAction(game, player, selectedCard)) {
                ActionInputParamsResponse inputParams = aiCardActionHelper.getActionInputParamsForSmart(game, player, selectedCard);

                if (inputParams.isMakeAction()) {
                    aiTurnService.performBlueAction(
                            game,
                            player,
                            selectedCard.getId(),
                            inputParams.getInputParams()
                    );
                    return true;
                }
            }

            cardsThatDontRequireNetworkValidation.remove(0);
        }

        if (!cardsThatRequireNetworkValidation.isEmpty()) {
            Integer bestCard = null;
            float bestChance = deepNetwork.testState(game, player);

            for (Card card : cardsThatRequireNetworkValidation) {
                ActionInputParamsResponse paramsResponse = aiCardActionHelper.getActionInputParamsForSmart(game, player, card);

                if (!paramsResponse.isMakeAction()) {
                    continue;
                }
                String validationResult = cardValidationService.validateBlueAction(player, game, card.getId(), paramsResponse.getInputParams());

                if (validationResult == null) {
                    MarsGame gameCopy = new MarsGame(game);
                    Player playerCopy = gameCopy.getPlayerByUuid(player.getUuid());
                    aiTurnService.performBlueAction(
                            gameCopy,
                            playerCopy,
                            card.getId(),
                            paramsResponse.getInputParams()
                    );
                    int handDifference = playerCopy.getHand().size() - player.getHand().size();
                    if (handDifference > 0) {
                        playerCopy.setHand(player.getHand());
                        playerCopy.setMc(playerCopy.getMc() + 3 * handDifference);
                    }
                    float newChance = deepNetwork.testState(gameCopy, playerCopy);
                    if (newChance > bestChance) {
                        bestChance = newChance;
                        bestCard = card.getId();
                    }
                }
            }

            if (doStandardTurnIfBetterThanChance(bestChance, game, player)) {
                return true;
            }

            if (bestCard != null) {
                ActionInputParamsResponse paramsResponse = aiCardActionHelper.getActionInputParamsForSmart(game, player, cardService.getCard(bestCard));
                aiTurnService.performBlueAction(
                        game,
                        player,
                        bestCard,
                        paramsResponse.getInputParams()
                );
                return true;
            }
        }

        return false;
    }

    private boolean doStandardTurnIfBetterThanChance(float bestChance, MarsGame game, Player player) {
        StandardProjectType bestStandardProject = null;

        for (StandardProjectType standardProjectType : List.of(StandardProjectType.FOREST, StandardProjectType.OCEAN, StandardProjectType.TEMPERATURE)) {
            String validationResult = standardProjectService.validateStandardProject(game, player, standardProjectType);
            if (validationResult != null) {
                continue;
            }
            float nextState = testAiService.projectPlayStandardAction(game, player.getUuid(), standardProjectType);
            if (nextState > bestChance) {
                bestChance = nextState;
                bestStandardProject = standardProjectType;
            }
        }

        if (bestStandardProject != null) {
            aiTurnService.standardProjectTurn(game, player, bestStandardProject);
            return true;
        }
        return false;
    }

}