package com.terraforming.ares.services.ai.turnProcessors;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.*;
import com.terraforming.ares.model.payments.Payment;
import com.terraforming.ares.model.payments.HeatPayment;
import com.terraforming.ares.model.payments.RestructuredResourcesPayment;
import com.terraforming.ares.model.payments.AnaerobicMicroorganismsPayment;
import com.terraforming.ares.services.agent.BuildPaymentChoice;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.CorporationChoice;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.MulliganDecisions;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BuildInputChoice;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.model.request.ChooseCorporationRequest;
import com.terraforming.ares.model.turn.*;
import com.terraforming.ares.processors.turn.TurnProcessor;
import com.terraforming.ares.services.*;
import com.terraforming.ares.services.ai.AiCardValidationService;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionLogs;
import com.terraforming.ares.services.agent.OnePlySearch;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Created by oleksii.nikitin
 * Creation date 24.11.2022
 */
@Component
public class AiTurnService {
    private final CardValidationService cardValidationService;
    private final Map<TurnType, TurnProcessor<?>> turnProcessors;
    private final PaymentValidationService paymentValidationService;
    private final TerraformingService terraformingService;
    private final TurnTypeService turnTypeService;
    private final StandardProjectService standardProjectService;
    private final CardService cardService;
    private final AiCardValidationService aiCardValidationService;
    /** Lazy because BuildCardDecisions depends on AiBuildProjectService, which depends on this bean (cycle). */
    private final ObjectProvider<BuildCardDecisions> buildCardDecisions;
    private final DecisionLogs opponentDecisionLogs;
    private final BuildPaymentDecisions buildPaymentDecisions;
    private final CorporationDecisions corporationDecisions;
    private final MulliganDecisions mulliganDecisions;
    private final BlueActionDecisions blueActionDecisions;
    private final BuildInputDecisions buildInputDecisions;

    public AiTurnService(List<TurnProcessor<?>> turnProcessor,
                         CardValidationService cardValidationService,
                         PaymentValidationService paymentValidationService,
                         TerraformingService terraformingService,
                         TurnTypeService turnTypeService,
                         StandardProjectService standardProjectService,
                         CardService cardService,
                         AiCardValidationService aiCardValidationService,
                         ObjectProvider<BuildCardDecisions> buildCardDecisions,
                         DecisionLogs opponentDecisionLogs,
                         BuildPaymentDecisions buildPaymentDecisions,
                         CorporationDecisions corporationDecisions,
                         MulliganDecisions mulliganDecisions,
                         BlueActionDecisions blueActionDecisions,
                         BuildInputDecisions buildInputDecisions) {
        this.cardValidationService = cardValidationService;
        this.paymentValidationService = paymentValidationService;

        turnProcessors = turnProcessor.stream().collect(Collectors.toMap(
                TurnProcessor::getType, Function.identity()
        ));
        this.terraformingService = terraformingService;
        this.turnTypeService = turnTypeService;
        this.standardProjectService = standardProjectService;
        this.cardService = cardService;
        this.aiCardValidationService = aiCardValidationService;
        this.buildCardDecisions = buildCardDecisions;
        this.opponentDecisionLogs = opponentDecisionLogs;
        this.buildPaymentDecisions = buildPaymentDecisions;
        this.corporationDecisions = corporationDecisions;
        this.mulliganDecisions = mulliganDecisions;
        this.blueActionDecisions = blueActionDecisions;
        this.buildInputDecisions = buildInputDecisions;
    }

    public void chooseCorporationTurn(MarsGame game, ChooseCorporationRequest chooseCorporationRequest) {
        String playerUuid = chooseCorporationRequest.getPlayerUuid();
        Player player = game.getPlayerUuidToPlayer().get(playerUuid);
        Integer corporationCardId = chooseCorporationRequest.getCorporationId();

        if (!game.getPlayerByUuid(playerUuid).getCorporations().containsCard(corporationCardId)) {
            throw new IllegalStateException("Can't pick corporation that is not in your choice deck");
        }
        recordOpponentCorporation(game, player, corporationCardId, chooseCorporationRequest.getInputParams());

        makeAsyncTurn(player, new CorporationChoiceTurn(playerUuid, corporationCardId, chooseCorporationRequest.getInputParams()));
    }

    public void choosePhaseTurn(Player player, int phaseId) {
        if (phaseId < 1 || phaseId > 5) {
            throw new IllegalStateException("Phase is not within [1..5] range");
        }

        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == phaseId) {
            throw new IllegalStateException("This phase already picked in previous round");
        }

        makeAsyncTurn(player, new PhaseChoiceTurn(player.getUuid(), phaseId));
    }

    public void buildProject(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProject(
                game, player, projectId, payments, inputParams,
                cardService.getCard(projectId).getColor() == CardColor.GREEN
                        ? new BuildGreenProjectTurn(player.getUuid(), projectId, payments, inputParams, false)
                        : new BuildBlueRedProjectTurn(player.getUuid(), projectId, payments, inputParams, false),
                game.getCurrentPhase() == 3
        );
    }

    public void buildGreenProjectSync(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProject(
                game, player, projectId, payments, inputParams,
                new BuildGreenProjectTurn(player.getUuid(), projectId, payments, inputParams, true),
                true
        );
    }

    public void buildGreenProjectSyncNoRequirements(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProjectWithoutRequirements(
                game,
                player,
                new BuildGreenProjectTurn(player.getUuid(), projectId, payments, inputParams, true),
                true
        );
    }

    public void buildGreenProject(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProject(
                game, player, projectId, payments, inputParams,
                new BuildGreenProjectTurn(player.getUuid(), projectId, payments, inputParams, false),
                game.getCurrentPhase() == 3
        );
    }

    public void buildBlueRedProjectSync(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProject(
                game, player, projectId, payments, inputParams,
                new BuildBlueRedProjectTurn(player.getUuid(), projectId, payments, inputParams, true),
                true
        );
    }

    public void buildBlueRedProjectSyncNoRequirements(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams) {
        buildProjectWithoutRequirements(
                game,
                player,
                new BuildBlueRedProjectTurn(player.getUuid(), projectId, payments, inputParams, true),
                true
        );
    }

    /**
     * The owner's full style mix (23/11): records the OPPONENT's card choice as a BUILD_CARD decision with the same
     * pre-decision menu the agent uses, marked seat=2, so the policy can learn its card style together with its plan.
     * Only BUILDS are captured - a decline is not a buildProject call, so the stop rows still come from the agent corpus.
     */
    private void recordOpponentBuild(MarsGame game, Player player, int projectId, List<Payment> payments,
                                     Map<Integer, List<Integer>> inputParams) {
        if (player.getDifficulty().isAgent() || OnePlySearch.anySearch()
                || !Boolean.parseBoolean(System.getProperty("ares.agent.logs.opponent", "false"))) {
            return;
        }
        try {
            BuildCardDecisions builder = buildCardDecisions.getIfAvailable();
            if (builder == null) {
                return;
            }
            Decision decision = builder.build(game, player);
            int index = -1;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == projectId) {
                    index = i;
                    break;
                }
            }
            if (index >= 0) {
                opponentDecisionLogs.record(game, player, decision, index, true);
            }
            Card card = cardService.getCard(projectId);
            if (card != null) {
                recordOpponentPayment(game, player, card, payments, inputParams);
                recordOpponentBuildInputs(game, player, card, inputParams);
            }
        } catch (RuntimeException ignored) {
            // a diagnostic must never stop a game
        }
    }

    /**
     * The opponent's on-built input slots (tag, phase upgrade, resource target, triggered blues). The AI gives the final
     * input map, so the slots are replayed with the same builder and each row's chosen candidate is matched by applying it
     * to the partial map and comparing with the final one.
     */
    private void recordOpponentBuildInputs(MarsGame game, Player player, Card card,
                                           Map<Integer, List<Integer>> input) {
        if (input == null || input.isEmpty()) {
            return;
        }
        try {
            Map<Integer, List<Integer>> partial = new java.util.HashMap<>();
            while (true) {
                java.util.Optional<com.terraforming.ares.services.agent.BuildInputDecisions.Slot> slot =
                        buildInputDecisions.nextSlot(game, player, card, partial);
                if (slot.isEmpty()) {
                    return;
                }
                List<BuildInputChoice> choices = slot.get().choices();
                Decision decision = buildInputDecisions.decision(game, player, choices);
                int index = -1;
                for (int i = 0; i < choices.size(); i++) {
                    Map<Integer, List<Integer>> probe = new java.util.HashMap<>(partial);
                    buildInputDecisions.apply(probe, choices.get(i), card);
                    if (consistent(probe, input)) {
                        index = i;
                        break;
                    }
                }
                if (index < 0) {
                    return;
                }
                opponentDecisionLogs.record(game, player, decision, index, true);
                buildInputDecisions.apply(partial, choices.get(index), card);
            }
        } catch (RuntimeException ignored) {
            // a diagnostic must never stop a game
        }
    }

    private static boolean consistent(Map<Integer, List<Integer>> probe, Map<Integer, List<Integer>> finalInput) {
        for (Map.Entry<Integer, List<Integer>> entry : probe.entrySet()) {
            if (!java.util.Objects.equals(finalInput.get(entry.getKey()), entry.getValue())) {
                return false;
            }
        }
        return true;
    }

    /** The opponent's blue action choice (which active card to use), the same menu the agent records. */
    private void recordOpponentBlueAction(MarsGame game, Player player, int projectId) {
        if (player.getDifficulty().isAgent() || OnePlySearch.anySearch()
                || !Boolean.parseBoolean(System.getProperty("ares.agent.logs.opponent", "false"))) {
            return;
        }
        try {
            Decision decision = blueActionDecisions.build(game, player);
            int index = -1;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == projectId) {
                    index = i;
                    break;
                }
            }
            if (index >= 0) {
                opponentDecisionLogs.record(game, player, decision, index, true);
            }
        } catch (RuntimeException ignored) {
            // a diagnostic must never stop a game
        }
    }

    /** The opponent's corporation choice (with its on-built input), the same menu the agent records. */
    private void recordOpponentCorporation(MarsGame game, Player player, int corporationId,
                                           Map<Integer, List<Integer>> input) {
        if (player.getDifficulty().isAgent() || OnePlySearch.anySearch()
                || !Boolean.parseBoolean(System.getProperty("ares.agent.logs.opponent", "false"))) {
            return;
        }
        try {
            List<CorporationChoice> choices = corporationDecisions.options(game, player);
            Decision decision = corporationDecisions.decision(game, player, choices);
            int index = -1;
            for (int i = 0; i < choices.size(); i++) {
                CorporationChoice choice = choices.get(i);
                if (choice.corporationId() == corporationId
                        && java.util.Objects.equals(choice.input(), input)) {
                    index = i;
                    break;
                }
            }
            if (index >= 0) {
                opponentDecisionLogs.record(game, player, decision, index, true);
            }
        } catch (RuntimeException ignored) {
            // a diagnostic must never stop a game
        }
    }

    /** The opponent's payment choice: the candidate id is (heat<<2)|(anaerobic?2:0)|(restructured?1:0). */
    private void recordOpponentPayment(MarsGame game, Player player, Card card, List<Payment> payments,
                                       Map<Integer, List<Integer>> inputParams) {
        boolean restructured = payments.stream().anyMatch(p -> p instanceof RestructuredResourcesPayment);
        boolean anaerobic = payments.stream().anyMatch(p -> p instanceof AnaerobicMicroorganismsPayment);
        int heat = payments.stream().filter(p -> p instanceof HeatPayment).mapToInt(Payment::getValue).sum();
        int chosenId = BuildPaymentDecisions.packId(restructured, anaerobic, heat);
        List<BuildPaymentChoice> choices = buildPaymentDecisions.options(game, player, card, inputParams);
        Decision decision = buildPaymentDecisions.decision(game, player, card, choices);
        int index = -1;
        for (int i = 0; i < choices.size(); i++) {
            if (choices.get(i).id() == chosenId) {
                index = i;
                break;
            }
        }
        if (index >= 0) {
            opponentDecisionLogs.record(game, player, decision, index, true);
        }
    }

    private void buildProject(MarsGame game, Player player, int projectId, List<Payment> payments, Map<Integer, List<Integer>> inputParams, Turn turn, boolean syncTurn) {
        recordOpponentBuild(game, player, projectId, payments, inputParams);
        String errorMessage = cardValidationService.validateCard(player, game, projectId, payments, inputParams);
        if (errorMessage != null) {
            throw new IllegalStateException(errorMessage);
        }

        if (syncTurn) {
            makeSyncTurn(player, game, turn);
        } else {
            makeAsyncTurn(player, turn);
        }
    }

    private void buildProjectWithoutRequirements(MarsGame game, Player player, Turn turn, boolean syncTurn) {
        if (syncTurn) {
            makeSyncTurn(player, game, turn);
        } else {
            makeAsyncTurn(player, turn);
        }
    }

    public void pickExtraCardTurnAsync(Player player) {
        makeAsyncTurn(player, new PickExtraBonusSecondPhase(player.getUuid()));
    }

    public void pickExtraCardTurnSync(Player player, MarsGame game) {
        makeSyncTurn(player, game, new PickExtraBonusSecondPhase(player.getUuid()));
    }

    public void collectIncomeTurn(Player player, Integer doubleCollectCardId) {
        if (doubleCollectCardId != null && (player.getChosenPhase() != 4 || !player.hasPhaseUpgrade(Constants.PHASE_4_UPGRADE_DOUBLE_PRODUCE))) {
            throw new IllegalStateException("Not allowed to collect income twice");
        }

        makeAsyncTurn(player, new CollectIncomeTurn(player.getUuid(), doubleCollectCardId));
    }

    public void skipTurn(Player player) {
        makeAsyncTurn(player, new SkipTurn(player.getUuid()));
    }

    public void plantForest(MarsGame game, Player player) {
        if (player.getPlants() < paymentValidationService.forestPriceInPlants(player)) {
            throw new IllegalStateException("Not enough plants to create a forest");
        }

        makeSyncTurn(player, game, new PlantForestTurn(player.getUuid()));
    }

    public void increaseTemperature(MarsGame game, Player player) {
        if (player.getHeat() < Constants.TEMPERATURE_HEAT_COST) {
            throw new IllegalStateException("Not enough heat to raise temperature");
        }

        if (!terraformingService.canIncreaseTemperature(game)) {
            throw new IllegalStateException("Can't increase temperature anymore, already max");
        }

        makeSyncTurn(player, game, new IncreaseTemperatureTurn(player.getUuid()));
    }

    public void exchangeHeat(MarsGame game, Player player, int value) {
        if (value <= 0) {
            throw new IllegalStateException("Incorrect heat value provided");
        }
        if (player.getHeat() < value) {
            throw new IllegalStateException("Not enough heat to exchange");
        }
        Integer corporationId = player.getSelectedCorporationCard();
        if (corporationId == null) {
            throw new IllegalStateException("Only Helion may perform heat exchange");
        }
        Card corporation = cardService.getCard(corporationId);
        if (corporation.getCardMetadata() == null
                || corporation.getCardMetadata().getCardAction() != CardAction.HELION_CORPORATION) {
            throw new IllegalStateException("Only Helion may perform heat exchange");
        }
        makeSyncTurn(player, game, new ExchangeHeatTurn(player.getUuid(), value));
    }

    public void discardCards(MarsGame game, Player player, Turn turn, List<Integer> cards) {
        if (player.getNextTurn().getType() != TurnType.DISCARD_CARDS) {
            throw new IllegalStateException("Invalid next turn. Expected " + player.getNextTurn().getType());
        }

        DiscardCardsTurn expectedTurn = (DiscardCardsTurn) player.getNextTurn();
        if (expectedTurn.getSize() != cards.size()) {
            throw new IllegalStateException("Incorrect number of cards to discard, expected: " + expectedTurn.getSize());
        }

        if (!player.getHand().getCards().containsAll(cards)) {
            throw new IllegalStateException("Can't discard cards that you don't have");
        }

        if (expectedTurn.isOnlyFromSelectedCards()) {
            List<Integer> expectedCardsToBeRemovedFrom = expectedTurn.getCards();
            for (Integer card : cards) {
                if (!expectedCardsToBeRemovedFrom.contains(card)) {
                    throw new IllegalStateException("You can't discard cards other than from those that you received");
                }
            }
        }
        if (!(game.getCurrentPhase() == Constants.PICK_CORPORATIONS_PHASE ||
                game.getCurrentPhase() == Constants.DRAFT_CARDS_PHASE)) {
            makeSyncTurn(player, game, turn);
        } else {
            makeAsyncTurn(player, turn);
        }

    }

    public void unmiRtCorporationTurnSync(MarsGame game, Player player) {
        if (player.getMc() < 6) {
            throw new IllegalArgumentException("Not enough MC to perform the action");
        }

        makeSyncTurn(player, game, new UnmiRtTurn(player.getUuid()));
    }

    public void unmiRtCorporationTurn(MarsGame game, Player player) {
        if (player.getMc() < 6) {
            throw new IllegalArgumentException("Not enough MC to perform the action");
        }
        if (!turnTypeService.isTerminal(TurnType.UNMI_RT, game)) {
            makeSyncTurn(player, game, new UnmiRtTurn(player.getUuid()));
        } else {
            makeAsyncTurn(player, new UnmiRtTurn(player.getUuid()));
        }
    }

    public void sellCardsLastRoundTurn(Player player, List<Integer> cards) {
        if (!player.getHand().getCards().containsAll(cards)) {
            throw new IllegalStateException("Can't sell cards that you don't have");
        }

        if (player.getHand().size() - cards.size() > Constants.MAX_HAND_SIZE_LAST_ROUND) {
            throw new IllegalStateException("You need to discard at least "
                    + (player.getHand().size() - Constants.MAX_HAND_SIZE_LAST_ROUND)
                    + " cards");
        }

        makeAsyncTurn(player, new SellCardsLastRoundTurn(player.getUuid(), cards));
    }

    public void mulliganCards(MarsGame game, Player player, List<Integer> cards) {
        if (!player.getHand().getCards().containsAll(cards)) {
            throw new IllegalStateException("Can't mulligan cards that you don't have");
        }
        recordOpponentMulligan(game, player, cards);
        makeSyncTurn(player, game, new MulliganTurn(player.getUuid(), cards));
    }

    /**
     * The AI discards a LIST in one call; the agent's MULLIGAN decision is one card per step plus a stop. The replay uses
     * the same builder with the growing `alreadyDiscarding` list, so every row is the real menu of that step.
     */
    private void recordOpponentMulligan(MarsGame game, Player player, List<Integer> cards) {
        if (player.getDifficulty().isAgent() || OnePlySearch.anySearch()
                || !Boolean.parseBoolean(System.getProperty("ares.agent.logs.opponent", "false"))) {
            return;
        }
        try {
            List<Integer> discarded = new java.util.ArrayList<>();
            for (int card : cards) {
                Decision decision = mulliganDecisions.build(game, player, discarded);
                int index = -1;
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() == card) {
                        index = i;
                        break;
                    }
                }
                if (index < 0) {
                    return;
                }
                opponentDecisionLogs.record(game, player, decision, index, true);
                discarded.add(card);
            }
            Decision stop = mulliganDecisions.build(game, player, discarded);
            for (int i = 0; i < stop.candidates().size(); i++) {
                if (stop.candidates().get(i).id() == MulliganDecisions.STOP) {
                    opponentDecisionLogs.record(game, player, stop, i, true);
                    break;
                }
            }
        } catch (RuntimeException ignored) {
            // a diagnostic must never stop a game
        }
    }

    public void performBlueAction(MarsGame game, Player player, int projectId, Map<Integer, List<Integer>> inputParams) {
        String errorMessage = cardValidationService.validateBlueAction(player, game, projectId, inputParams);

        if (errorMessage != null) {
            throw new IllegalStateException(errorMessage);
        }
        recordOpponentBlueAction(game, player, projectId);

        makeSyncTurn(player, game, new PerformBlueActionTurn(player.getUuid(), projectId, inputParams));
    }

    public void sellCards(Player player, MarsGame game, List<Integer> cards) {
        if (!player.getHand().getCards().containsAll(cards)) {
            throw new IllegalStateException("Can't sell cards that you don't have");
        }
        makeSyncTurn(player, game, new SellCardsTurn(player.getUuid(), cards));
    }

    public void standardProjectTurn(MarsGame game, Player player, StandardProjectType type) {
        standardProjectTurn(game, player, type, Map.of());
    }

    public void standardProjectTurn(MarsGame game, Player player, StandardProjectType type, Map<Integer, List<Integer>> inputParams) {
        String validationResult = standardProjectService.validateStandardProject(game, player, type);
        if (validationResult != null) {
            throw new IllegalStateException(validationResult);
        }
        makeSyncTurn(player, game, new StandardProjectTurn(player.getUuid(), type, inputParams));
    }


    public void increaseInfrastructure(Player player, MarsGame game, Map<Integer, List<Integer>> inputParams) {
        if (player.getHeat() < Constants.INFRASTRUCTURE_HEAT_COST) {
            throw new IllegalStateException("Not enough heat to increase infrastructure");
        }

        if (player.getPlants() < Constants.INFRASTRUCTURE_PLANT_COST) {
            throw new IllegalStateException("Not enough plants to increase infrastructure");
        }

        makeSyncTurn(player, game, new IncreaseInfrastructureTurn(player.getUuid(), inputParams));
    }

    public void confirmGameEnd(MarsGame game, Player player) {
        if (player.getHand().size() != 0) {
            throw new IllegalStateException("This is the last turn, sell all cards");
        }
        String validationResult = standardProjectService.validateStandardProjectAvailability(game, player);
        if (validationResult != null) {
            throw new IllegalStateException(validationResult);
        }

        makeAsyncTurn(player, new GameEndConfirmTurn(player.getUuid()));
    }

    private void makeAsyncTurn(Player player, Turn turn) {
        if (player.getNextTurn() != null && player.getNextTurn().expectedAsNextTurn()) {
            player.removeNextTurn();
        }
        player.addFirstTurn(turn);
    }

    private void makeSyncTurn(Player player, MarsGame game, Turn turn) {
        //sync update
        if (player.getNextTurn() != null && player.getNextTurn().expectedAsNextTurn()) {
            player.removeNextTurn();
        }

        boolean oxygenMaxBefore = game.getPlanet().isOxygenMax();
        boolean temperatureMaxBefore = game.getPlanet().isTemperatureMax();
        boolean oceansMaxBefore = game.getPlanet().isOceansMax();

        processTurn(turn, game);

        boolean oxygenMaxAfter = game.getPlanet().isOxygenMax();
        boolean temperatureMaxAfter = game.getPlanet().isTemperatureMax();
        boolean oceansMaxAfter = game.getPlanet().isOceansMax();

        if (game.getCurrentPhase() == 3 &&
                (!oxygenMaxBefore && oxygenMaxAfter
                        || !temperatureMaxBefore && temperatureMaxAfter
                        || !oceansMaxBefore && oceansMaxAfter)) {
            game.getPlayerUuidToPlayer()
                    .values()
                    .stream().filter(p -> !p.getUuid().equals(turn.getPlayerUuid()))
                    .filter(p -> p.getNextTurn() != null && p.getNextTurn().getType() == TurnType.SKIP_TURN)
                    .forEach(Player::removeNextTurn);
        }
    }

    private TurnResponse processTurn(Turn turn, MarsGame game) {
        if (turn == null) {
            return null;
        }

        TurnProcessor<Turn> turnProcessor = (TurnProcessor<Turn>) turnProcessors.get(turn.getType());

        return turnProcessor.processTurn(turn, game);
    }

}
