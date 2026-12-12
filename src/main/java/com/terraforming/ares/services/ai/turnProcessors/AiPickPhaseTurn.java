package com.terraforming.ares.services.ai.turnProcessors;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.cards.CardMetadata;
import com.terraforming.ares.cards.blue.*;
import com.terraforming.ares.dto.DraftCardsDto;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.*;
import com.terraforming.ares.model.ai.AiExperimentalTurn;
import com.terraforming.ares.model.ai.AiTurnChoice;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.DraftCardsService;
import com.terraforming.ares.services.SpecialEffectsService;
import com.terraforming.ares.services.ai.AiCardValidationService;
import com.terraforming.ares.services.ai.DeepNetwork;
import com.terraforming.ares.services.ai.ICardValueService;
import com.terraforming.ares.services.ai.TestAiService;
import com.terraforming.ares.services.ai.dto.BuildProjectPrediction;
import com.terraforming.ares.services.ai.dto.PhaseChoiceProjection;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.network2.Network2PickPhaseService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.Collectors;

/**
 * Created by oleksii.nikitin
 * Creation date 23.11.2022
 */
@Component
@RequiredArgsConstructor
public class AiPickPhaseTurn implements AiTurnProcessor {
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final AiCardActionHelper aiCardActionHelper;
    private final SpecialEffectsService specialEffectsService;
    private final DraftCardsService draftCardsService;
    private final ICardValueService cardValueService;
    private final TestAiService testAiService;
    private final DeepNetwork deepNetwork;
    private final AiThirdPhaseProjectionService aiThirdPhaseProjectionService;
    private final AiCardValidationService aiCardValidationService;
    private final Network2PickPhaseService network2PickPhaseService;
    private final com.terraforming.ares.services.agent.AgentDecisionService agentDecisionService;
    /** The activatable-card count of the owner's phase-3 gate (24/11), the same test the agent heuristics use. */
    private final com.terraforming.ares.services.agent.BlueInputDecisions blueInputDecisions;
    /** Records the phase decision of a NON-agent seat (NETWORK / NETWORK_V2) into the same corpus (owner, 23/11). */
    private final com.terraforming.ares.services.agent.PickPhaseDecisions opponentPickPhaseDecisions;
    private final com.terraforming.ares.services.agent.DecisionLogs opponentDecisionLogs;

    @Override
    public TurnType getType() {
        return TurnType.PICK_PHASE;
    }

    @Override
    public boolean processTurn(MarsGame game, Player player) {
        if (player.getDifficulty().isAgent()) {
            submit(game, player, agentDecisionService.pickPhase(game, player));
            return true;
        }
        if (player.getDifficulty().EXPERIMENTAL_TURN == AiExperimentalTurn.EXPERIMENT) {
            int phaseId = network2PickPhaseService.pickPhase(game, player);
            if (player.isFirstBot()) {
                Constants.FIRST_PLAYER_PHASES.compute(phaseId, (key, value) -> {
                    if (value == null) {
                        value = 0;
                    }
                    return value + 1;
                });
            }
            if (player.isSecondBot()) {
                Constants.SECOND_PLAYER_PHASES.compute(phaseId, (key, value) -> {
                    if (value == null) {
                        value = 0;
                    }
                    return value + 1;
                });
            }
            submit(game, player, phaseId);
            return true;
        }

        if (Constants.LOG_NET_COMPARISON) {
            System.out.println("======================New Round========================");
        }
        Integer previousChosenPhase = player.getPreviousChosenPhase();

        List<Integer> possiblePhases = new ArrayList<>();

        if (player.getDifficulty().PICK_PHASE == AiTurnChoice.NETWORK) {
            PhaseChoiceProjection projection = PhaseChoiceProjection.SKIP_PHASE;
            if (previousChosenPhase == null || previousChosenPhase != 1 && previousChosenPhase != 2) {
                projection = projection.applyIfBetter(chooseBetweenFirstAndSecondPhaseAi(game, player));
            } else {
                projection = projection.applyIfBetter(mayPlayPhaseOneAi(game, player));
                projection = projection.applyIfBetter(mayPlayPhaseTwoAi(game, player));
            }

            PhaseChoiceProjection phase3Projection = mayPlayPhaseThree(game, player);
            projection = projection.applyIfBetter(phase3Projection);

            PhaseChoiceProjection phase4Projection = mayPlayPhaseFourAi(game, player);
            projection = projection.applyIfBetter(phase4Projection);

            PhaseChoiceProjection phase5Projection = mayPlayPhaseFiveAi(game, player);
            projection = projection.applyIfBetter(phase5Projection);

            if (projection.isPickPhase()) {
                possiblePhases.add(projection.getPhase());
                if (Constants.LOG_NET_COMPARISON) {
                    System.out.println("Playing " + projection.getPhase());
                }
            } else {
                PhaseChoiceProjection theBestOfTheWorst = phase3Projection.bestOfTheWorst(phase4Projection).bestOfTheWorst(phase5Projection);
                if (theBestOfTheWorst.getPhase() != 0) {
                    possiblePhases.add(theBestOfTheWorst.getPhase());
                }
            }
        } else {
            if (!(player.getDifficulty().PICK_PHASE == AiTurnChoice.RANDOM) && (previousChosenPhase == null || previousChosenPhase != 1 && previousChosenPhase != 2)) {
                int phase = chooseBetweenFirstAndSecondPhase(game, player);
                if (phase != 0) {
                    possiblePhases.add(phase);
                }
            } else {
                if (mayPlayPhaseOne(game, player)) {
                    possiblePhases.add(1);
                }

                if (mayPlayPhaseTwo(game, player)) {
                    possiblePhases.add(2);
                }
            }

            boolean phaseThreeGate = mayPlayPhaseThree(game, player).isPickPhase();
            if (com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.applies(player)
                    && com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.PHASE3_MIN_ACTIVE > 0
                    && activatableCount(game, player)
                    < com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.PHASE3_MIN_ACTIVE) {
                // The owner's constraint (24/11): a random seat does not play phase 3 without enough activatable cards.
                phaseThreeGate = false;
            }
            // The game forbids the SAME phase two rounds in a row ("This phase already picked in previous round"), and
            // mayPlayPhaseThree enforces that; the exploration must respect it too or it produces failed games (measured:
            // 69 of 100 with the guard missing).
            boolean notPrevious = player.getPreviousChosenPhase() == null || player.getPreviousChosenPhase() != 3;
            // -Dares.gen.phase3NoHeuristics=true removes the isUsablePlayAction filter for the RANDOM difficulty: phase 3
            // enters the pool every round it is allowed, exactly like our own random agent, so the owner's flow and ours
            // are trained on the SAME phase distribution. This is the controlled test of "does the drift come from the
            // generator's heuristics or from the value".
            boolean phaseThreeExplore = phaseThreeNoHeuristics()
                    ? notPrevious
                    : (notPrevious && ScopedRandom.nextDouble() < phaseThreeExploration());
            if (com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.applies(player)
                    && com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.PHASE3_MIN_ACTIVE > 0
                    && activatableCount(game, player)
                    < com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints.PHASE3_MIN_ACTIVE) {
                phaseThreeExplore = false;
            }
            if (phaseThreeGate || phaseThreeExplore) {
                possiblePhases.add(3);
            }

            if (mayPlayPhaseFour(game, player)) {
                possiblePhases.add(4);
            }

            if (mayPlayPhaseFive(game, player)) {
                possiblePhases.add(5);
            }
        }


        int chosenPhase;

        java.util.Random random = ScopedRandom.current();
        if (possiblePhases.isEmpty()) {
            if (previousChosenPhase == null) {
                chosenPhase = 5;
            } else {
                if (previousChosenPhase != 4 && previousChosenPhase != 5) {
                    int ratio = random.nextInt(100);
                    if (ratio < 40) {
                        chosenPhase = 4;
                    } else {
                        chosenPhase = 5;
                    }
                } else {
                    chosenPhase = (previousChosenPhase == 4) ? 5 : 4;
                }
            }
        } else {
            if (possiblePhases.contains(5) && possiblePhases.contains(4)) {
                possiblePhases.remove((Integer) 4);
            }
            chosenPhase = possiblePhases.get(random.nextInt(possiblePhases.size()));
        }

        if (player.isFirstBot()) {
            Constants.FIRST_PLAYER_PHASES.compute(chosenPhase, (key, value) -> {
                if (value == null) {
                    value = 0;
                }
                return value + 1;
            });
        }
        if (player.isSecondBot()) {
            Constants.SECOND_PLAYER_PHASES.compute(chosenPhase, (key, value) -> {
                if (value == null) {
                    value = 0;
                }
                return value + 1;
            });
        }

        submit(game, player, chosenPhase);

        return true;
    }

    /**
     * Every phase decision of every non-human difficulty passes here exactly once (the turn processor sees a turn twice,
     * so it is the wrong funnel for counting). {@link com.terraforming.ares.services.PhaseCensus} is off unless
     * {@code --mode phasedist} turns it on.
     */
    private void submit(MarsGame game, Player player, int phaseId) {
        com.terraforming.ares.services.PhaseCensus.record(player, player.getPreviousChosenPhase(), phaseId);
        // The owner's mix (23/11): the agent corpus only contained the AGENT seat, so a phase plan of the OPPONENT could
        // never teach our policy. This is the single funnel of every non-human phase pick (old NETWORK and NETWORK_V2
        // included), and it runs BEFORE the choice is applied, so the observation is the real pre-decision state.
        if (!player.getDifficulty().isAgent()
                && !agentDecisionService.inSearch()
                && Boolean.parseBoolean(System.getProperty("ares.agent.logs.opponent", "false"))) {
            try {
                com.terraforming.ares.services.agent.Decision decision =
                        opponentPickPhaseDecisions.build(game, player);
                int index = -1;
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() == phaseId) {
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
        aiTurnService.choosePhaseTurn(player, phaseId);
    }

    private int activatableCount(MarsGame game, Player player) {
        int count = 0;
        for (Integer id : player.getPlayed().getCards()) {
            Card card = cardService.getCard(id);
            if (card != null && card.isActiveCard() && blueInputDecisions.canActivate(game, player, card)) {
                count++;
            }
        }
        return count;
    }

    private PhaseChoiceProjection chooseBetweenFirstAndSecondPhaseAi(MarsGame game, Player player) {
        BuildProjectPrediction prediction = testAiService.getBestCardToBuild(game, player, Set.of(CardColor.GREEN, CardColor.RED, CardColor.BLUE));
        if (!prediction.isCanBuild()) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }
        return PhaseChoiceProjection.builder().pickPhase(true).phase(prediction.getCard() == null ? 2 : prediction.getCard().getColor() == CardColor.GREEN ? 1 : 2).chance(prediction.getExpectedValue()).build();
    }

    private int chooseBetweenFirstAndSecondPhase(MarsGame game, Player player) {
        Player copy = new Player(player);

        List<Card> playableCards = player.getHand()
                .getCards()
                .stream()
                .map(cardService::getCard)
                .filter(card ->
                {
                    if (card.getColor() == CardColor.GREEN) {
                        copy.setBuilds(List.of(new BuildDto(BuildType.GREEN, 3)));
                    } else {
                        copy.setBuilds(List.of(new BuildDto(BuildType.BLUE_RED)));
                    }
                    return aiCardValidationService.isValid(game, copy, card);
                }).collect(Collectors.toList());

        if (playableCards.isEmpty()) {
            return 0;
        }

        Card bestCard = cardValueService.getBestCardToBuild(game, player, playableCards, game.getTurns(), true);
        if (bestCard == null) {
            return 0;
        }

        return (bestCard.getColor() == CardColor.GREEN ? 1 : 2);
    }

    private PhaseChoiceProjection mayPlayPhaseOneAi(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 1) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }

        BuildProjectPrediction prediction = testAiService.getBestCardToBuild(game, player, Set.of(CardColor.GREEN));

        return PhaseChoiceProjection.builder().pickPhase(prediction.isCanBuild()).phase(1).chance(prediction.getExpectedValue()).build();
    }

    private PhaseChoiceProjection mayPlayPhaseTwoAi(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 2) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }

        BuildProjectPrediction prediction = testAiService.getBestCardToBuild(game, player, Set.of(CardColor.RED, CardColor.BLUE));

        return PhaseChoiceProjection.builder().pickPhase(prediction.isCanBuild()).phase(2).chance(prediction.getExpectedValue()).build();
    }

    private boolean mayPlayPhaseOne(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 1) {
            return false;
        }

        List<Card> playableCards = player.getHand()
                .getCards()
                .stream()
                .map(cardService::getCard)
                .filter(card -> card.getColor() == CardColor.GREEN)
                .filter(card ->
                {
                    Player copy = new Player(player);
                    copy.setBuilds(List.of(new BuildDto(BuildType.GREEN, 3)));
                    return aiCardValidationService.isValid(game, copy, card);
                })
                .collect(Collectors.toList());

        if (player.getDifficulty().PICK_PHASE == AiTurnChoice.RANDOM) {
            return !playableCards.isEmpty();
        }

        return cardValueService.getBestCardToBuild(game, player, playableCards, game.getTurns(), true) != null;
    }

    private boolean mayPlayPhaseTwo(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 2) {
            return false;
        }

        List<Card> playableCards = player.getHand()
                .getCards()
                .stream()
                .map(cardService::getCard)
                .filter(card -> card.getColor() == CardColor.BLUE || card.getColor() == CardColor.RED)
                .filter(card ->
                {
                    Player copy = new Player(player);
                    copy.setBuilds(List.of(new BuildDto(BuildType.BLUE_RED)));
                    return aiCardValidationService.isValid(game, copy, card);
                })
                .collect(Collectors.toList());

        if (player.getDifficulty().PICK_PHASE == AiTurnChoice.RANDOM) {
            return !playableCards.isEmpty();
        }

        return cardValueService.getBestCardToBuild(game, player, playableCards, game.getTurns(), true) != null;
    }

    private PhaseChoiceProjection mayPlayPhaseFourAi(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 4) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }

        float stateBeforeIncome = deepNetwork.testState(game, player);
        float stateAfterIncome = testAiService.projectPlayPhase4(game, player);

        if (Constants.LOG_NET_COMPARISON) {
            System.out.println("Deep network state income before " + stateBeforeIncome + ". After " + stateAfterIncome);
        }

        return PhaseChoiceProjection.builder().pickPhase(stateAfterIncome > stateBeforeIncome).phase(4).chance(stateAfterIncome).build();
    }

    private PhaseChoiceProjection mayPlayPhaseFiveAi(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 5) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }

        float stateBeforePhase = deepNetwork.testState(game, player);
        float stateAfterPhase = testAiService.projectPlayPhase5(game, player);

        if (Constants.LOG_NET_COMPARISON) {
            System.out.println("Deep network state phase 5 before " + stateBeforePhase + ". After " + stateAfterPhase);
        }

        return PhaseChoiceProjection.builder().pickPhase(stateAfterPhase > stateBeforePhase).phase(5).chance(stateAfterPhase).build();
    }

    private boolean mayPlayPhaseFour(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 4) {
            return false;
        }

        if (player.getDifficulty().PICK_PHASE == AiTurnChoice.RANDOM) {
            return true;
        }

        if (player.getMc() <= 5 && player.getCardIncome() >= 3) {//when running really low unable to do anything
            return true;
        }

        //when have a good income
        if (player.getMcIncome() > 20 || (player.getHeatIncome() > 15 && !game.getPlanet().isTemperatureMax()) || player.getPlantsIncome() > 5) {
            return true;
        }

        //when need and can fill restructured resources
        if (specialEffectsService.ownsSpecialEffect(player, SpecialEffect.RESTRUCTURED_RESOURCES)
                && player.getPlantsIncome() > 0
                && player.getPlants() == 0) {
            return true;
        }

        List<Player> otherPlayers = getOtherPlayers(game, player);

        if (calcTotalIncome(game, player) / 2 > getPlayerMaxIncome(game, otherPlayers)) {
            return true;
        }

        return false;
    }

    private int getPlayerMaxIncome(MarsGame game, List<Player> players) {
        return players.stream().mapToInt(p -> calcTotalIncome(game, p)).max().orElse(Integer.MAX_VALUE);
    }

    private List<Player> getOtherPlayers(MarsGame game, Player player) {
        return game.getPlayerUuidToPlayer()
                .values()
                .stream()
                .filter(p -> !p.getUuid().equals(player.getUuid()))
                .collect(Collectors.toList());
    }

    private int calcTotalIncome(MarsGame game, Player player) {
        return player.getMcIncome() + player.getTerraformingRating() +
                player.getSteelIncome() * 2 +
                player.getTitaniumIncome() * 3 +
                player.getPlantsIncome() * (game.getPlanet().isOxygenMax() ? 1 : 2) +
                player.getCardIncome() * 4 +
                player.getHeatIncome() * (game.getPlanet().isTemperatureMax() ? 1 : 2);
    }

    private boolean mayPlayPhaseThreeSmart(MarsGame game, Player player) {
        List<Card> activeCards = player.getPlayed().getCards().stream()
                .map(cardService::getCard)
                .filter(Card::isActiveCard).collect(Collectors.toList());

        Set<CardAction> cardActions = activeCards.stream()
                .map(Card::getCardMetadata)
                .filter(Objects::nonNull)
                .map(CardMetadata::getCardAction)
                .filter(Objects::nonNull)
                .collect(Collectors.toSet());

        if (cardActions.contains(CardAction.AI_CENTRAL)) {
            return true;
        }

        int requiredActiveCardsCount = 5;
        if (cardActions.contains(CardAction.SCREENING_TECHNOLOGY)) {
            requiredActiveCardsCount--;
        }
        if (cardActions.contains(CardAction.CIRCUIT_BOARD)) {
            requiredActiveCardsCount--;
        }

        if ((cardActions.contains(CardAction.EXTREME_COLD_FUNGUS) || cardActions.contains(CardAction.SYMBIOTIC_FUNGUD))
                && (cardActions.contains(CardAction.GHG_PRODUCTION)
                || cardActions.contains(CardAction.NITRITE_REDUCTING)
                || cardActions.contains(CardAction.REGOLITH_EATERS)
                || cardActions.contains(CardAction.SELF_REPLICATING_BACTERIA))) {
            requiredActiveCardsCount--;
        }

        if (cardActions.contains(CardAction.ASSET_LIQUIDATION)) {
            requiredActiveCardsCount++;
        }

        if (cardActions.contains(CardAction.PROGRESSIVE_POLICIES)
                && cardService.countPlayedTags(player, Set.of(Tag.EVENT)) >= 4
                && player.getMc() >= 15) {
            requiredActiveCardsCount--;
        }

        if (cardActions.contains(CardAction.DEVELOPED_INFRASTRUCTURE)
                && cardService.countPlayedCards(player, Set.of(CardColor.BLUE)) >= 5
                && player.getMc() >= 15) {
            requiredActiveCardsCount--;
        }

        if ((cardActions.contains(CardAction.STEELWORKS) && player.getHeat() >= 8 || cardActions.contains(CardAction.IRON_WORKS) && player.getHeat() >= 12)
                && !game.getPlanet().isOxygenMax()) {
            requiredActiveCardsCount--;
        }

        if (cardActions.contains(CardAction.CARETAKER_CONTRACT) && player.getHeat() >= 16) {
            requiredActiveCardsCount--;
        }

        if (cardActions.contains(CardAction.SOLAR_PUNK)) {
            if (player.getTitaniumIncome() < 3) {
                requiredActiveCardsCount++;
            } else {
                int solarpunkCost = Math.max(0, 15 - player.getTitaniumIncome() * 2) * 2;
                if (player.getMc() - 5 < solarpunkCost) {
                    requiredActiveCardsCount++;
                } else {
                    requiredActiveCardsCount--;
                }
            }
        }

        if (player.getHeat() >= 40 && !game.getPlanet().isTemperatureMax() || player.getPlants() >= 32 && !game.getPlanet().isOxygenMax()) {
            return true;
        }

        if (player.getMc() > 200) {
            return true;
        }

        requiredActiveCardsCount = Math.max(0, requiredActiveCardsCount);

        return activeCards
                .stream()
                .filter(card -> aiCardActionHelper.isUsablePlayAction(game, player, card))
                .limit(requiredActiveCardsCount)
                .count() == requiredActiveCardsCount;
    }

    /**
     * The random generator's phase-3 gate is a heuristic FILTER ({@code mayPlayPhaseThreeRandom} + {@code isUsablePlayAction}),
     * so the games it creates contain phase 3 only where the filter allows it - never an empty phase 3. The owner's case:
     * with an upgraded third phase a player may play it just for the upgrade cards, which his NETWORK calls empty and never
     * picks, while a value trained on the filtered corpus cannot price that move. Setting {@code -Dares.gen.phase3Rate=P}
     * adds phase 3 to the random pool with probability P even when the filter says no, so the corpus contains those
     * positions. 0 (default) leaves the generator unchanged.
     */
    private static final double PHASE_THREE_EXPLORATION =
            Double.parseDouble(System.getProperty("ares.gen.phase3Rate", "0"));

    private static double phaseThreeExploration() {
        return PHASE_THREE_EXPLORATION;
    }

    private static final boolean PHASE_THREE_NO_HEURISTICS =
            Boolean.parseBoolean(System.getProperty("ares.gen.phase3NoHeuristics", "false"));

    private static boolean phaseThreeNoHeuristics() {
        return PHASE_THREE_NO_HEURISTICS;
    }

    private boolean mayPlayPhaseThreeRandom(MarsGame game, Player player) {
        return player.getPlayed().getCards().stream()
                .map(cardService::getCard)
                .filter(Card::isActiveCard)
                .filter(card -> card.getClass() != RedraftedContracts.class)
                .filter(card -> card.getClass() != SoftwareStreamlining.class)
                .filter(card -> card.getClass() != ResearchGrant.class)
                .filter(card -> card.getClass() != ExperimentalTechnology.class)
                .filter(card -> {
                    if (card.getClass() == AssetLiquidation.class) {
                        return player.getTerraformingRating() >= 6
                                && player.getHand().size() <= 6;
                    }
                    return true;
                })
                .anyMatch(card -> aiCardActionHelper.isUsablePlayAction(game, player, card));
    }


    private PhaseChoiceProjection mayPlayPhaseThreeAi(MarsGame game, Player player) {
        return aiThirdPhaseProjectionService.projectThirdPhase(game, player);
    }

    private PhaseChoiceProjection mayPlayPhaseThree(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 3) {
            return PhaseChoiceProjection.SKIP_PHASE;
        }

        switch (player.getDifficulty().THIRD_PHASE_ACTION) {
            case RANDOM:
                return PhaseChoiceProjection.builder().pickPhase(mayPlayPhaseThreeRandom(game, player)).phase(3).build();
            case SMART:
                return PhaseChoiceProjection.builder().pickPhase(mayPlayPhaseThreeSmart(game, player)).phase(3).build();
            case NETWORK:
                return mayPlayPhaseThreeAi(game, player);
            default:
                throw new IllegalStateException("AI can't do third phase");
        }
    }

    private boolean mayPlayPhaseFive(MarsGame game, Player player) {
        if (player.getPreviousChosenPhase() != null && player.getPreviousChosenPhase() == 5) {
            return false;
        }

        if (player.getDifficulty().PICK_PHASE == AiTurnChoice.RANDOM) {
            return true;
        }

        DraftCardsDto draftCardsDto = draftCardsService.countExtraCardsToTakeAndDraft(player);

        if (draftCardsDto.getCardsToTake() >= 2 || draftCardsDto.getCardsToSee() >= 2) {
            return true;
        }

        boolean hasCardsToBuild = player.getHand()
                .getCards()
                .stream()
                .map(cardService::getCard)
                .filter(card -> card.getColor() == CardColor.GREEN)
                .filter(card ->
                {
                    Player copy = new Player(player);
                    copy.setBuilds(List.of(new BuildDto(BuildType.GREEN, 3)));
                    return aiCardValidationService.isValid(game, copy, card);
                })
                .limit(2)
                .count() == 2;

        if (!hasCardsToBuild) {
            hasCardsToBuild = player.getHand()
                    .getCards()
                    .stream()
                    .map(cardService::getCard)
                    .filter(card -> card.getColor() == CardColor.BLUE || card.getColor() == CardColor.RED)
                    .filter(card ->
                    {
                        Player copy = new Player(player);
                        copy.setBuilds(List.of(new BuildDto(BuildType.BLUE_RED, 0)));
                        return aiCardValidationService.isValid(game, copy, card);
                    })
                    .limit(2)
                    .count() == 2;
        }

        if (!hasCardsToBuild) {
            return true;
        }

        return false;
    }


}
