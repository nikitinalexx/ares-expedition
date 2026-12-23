package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.BuildDto;
import com.terraforming.ares.model.BuildType;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.CollectIncomeTurn;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.model.turn.SkipTurn;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.processors.turn.SkipTurnProcessor;
import com.terraforming.ares.cards.green.BuildingIndustries;
import com.terraforming.ares.cards.blue.EarthCatapult;
import com.terraforming.ares.cards.blue.ResearchOutpost;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.DiscountService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.ai.turnProcessors.AiBuildProjectService;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.helpers.AiPaymentService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Workstream A executable fixtures (REVIEW_PLAN §1 / L1528-L1529): the round is an ordered multi-phase sequence
 * over the SET of phases picked by both seats (plus dummy), every seat acts in every triggered phase, and the caller
 * gets the phase bonus/upgrade while the non-caller still gets the baseline action.
 */
class PhaseSequenceFixtureTest extends EngineTestBase {

    @Autowired GameService gameService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    @Autowired SkipTurnProcessor skipTurnProcessor;
    @Autowired CardService cardService;
    @Autowired DiscountService discountService;
    @Autowired AiTurnService aiTurnService;
    @Autowired AiPaymentService aiPaymentService;
    @Autowired AiCardBuildParamsService aiCardBuildParamsService;
    @Autowired AiBuildProjectService aiBuildProjectService;

    private MarsGame newGame() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(false)
                .beginner(true)
                .build());
        // The fixture drives only the phase layer; clear queued setup turns so nothing else intercepts.
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            player.setNextTurns(null);
            player.setPreviousChosenPhase(null);
            player.getBuilds().clear();
        }
        return game;
    }

    private static List<Player> seats(MarsGame game) {
        return new ArrayList<>(game.getPlayerUuidToPlayer().values());
    }

    private void pick(MarsGame game, Player player, int phase) {
        pickPhaseProcessor.processTurn(new PhaseChoiceTurn(player.getUuid(), phase), game);
    }

    @Test
    void pickedPhasesExecuteInOrderAndEverySeatGetsTheBaselineActionWhileCallerGetsBonus() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player two = p.get(0);
        Player one = p.get(1);
        pick(game, two, 2);
        pick(game, one, 1);
        assertEquals(2, two.getChosenPhase());
        assertEquals(1, one.getChosenPhase());

        // Both picked {1,2}: phase 1 executes first even though the first seat picked 2.
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType(),
                "phase 1 executes before phase 2 when the picked set contains both");
        List<BuildDto> callerBuilds = one.getBuilds();
        List<BuildDto> nonCallerBuilds = two.getBuilds();
        assertEquals(1, nonCallerBuilds.size(), "non-caller still gets the baseline phase-1 green slot");
        assertEquals(BuildType.GREEN, nonCallerBuilds.get(0).getType());
        assertEquals(0, nonCallerBuilds.get(0).getExtraDiscount());
        assertEquals(1, callerBuilds.size());
        assertEquals(BuildType.GREEN, callerBuilds.get(0).getType());
        assertEquals(3, callerBuilds.get(0).getExtraDiscount(),
                "phase-1 caller gets the phase-1 discount bonus");

        // After phase 1, the same round continues to phase 2 because the set still contains 2.
        // The state machine passes the NEXT phase boundary (BuildGreenProjectsState calls 2).
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType(),
                "phase 2 follows phase 1 in the same round");
        assertEquals(1, one.getBuilds().size(), "non-caller still gets one baseline blue/red slot");
        assertEquals(BuildType.BLUE_RED, one.getBuilds().get(0).getType());
        assertEquals(2, two.getBuilds().size(), "phase-2 caller gets the baseline slot plus the bonus slot");
        assertEquals(BuildType.BLUE_RED, two.getBuilds().get(0).getType());
        assertEquals(BuildType.BLUE_RED_OR_CARD, two.getBuilds().get(1).getType());
    }

    @Test
    void phase3CallerGetsExtraActivationsWhileNonCallerKeepsZeroExtra() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player three = p.get(0);
        Player one = p.get(1);
        pick(game, three, 3);
        pick(game, one, 1);

        stateTransitionService.performStateTransferFromPhase(game, 2); // fromState<=3 and picked contains 3
        assertEquals(StateType.PERFORM_BLUE_ACTION, game.getStateType());
        assertEquals(1, three.getBlueActionExtraActivationsLeft(),
                "phase-3 caller gets one repeat activation");
        assertEquals(0, one.getBlueActionExtraActivationsLeft(),
                "non-caller gets normal card activations but no repeat activation");
    }

    @Test
    void phase4CallerGetsBonusMcWhileNonCallerCollectsOnlyBaseIncome() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player four = p.get(0);
        Player one = p.get(1);
        pick(game, four, 4);
        pick(game, one, 1);

        for (Player pl : p) {
            pl.setTerraformingRating(0);
            pl.setMc(0);
            pl.setMcIncome(0);
            pl.setHeat(0);
            pl.setHeatIncome(0);
            pl.setPlants(0);
            pl.setPlantsIncome(0);
            pl.setCardIncome(0);
        }
        stateTransitionService.performStateTransferFromPhase(game, 3); // -> COLLECT_INCOME because picked contains 4
        assertEquals(StateType.COLLECT_INCOME, game.getStateType());

        collectIncomeTurnProcessor.processTurn(new CollectIncomeTurn(one.getUuid(), null), game);
        collectIncomeTurnProcessor.processTurn(new CollectIncomeTurn(four.getUuid(), null), game);
        assertEquals(0, one.getMc(), "phase-4 non-caller collects base income only (all incomes zeroed here)");
        assertEquals(4, four.getMc(), "phase-4 caller gets the +4 MC phase bonus");
    }

    private com.terraforming.ares.model.Card byClass(Class<? extends com.terraforming.ares.model.Card> type) {
        for (int id = 1; id < 700; id++) {
            com.terraforming.ares.model.Card card = cardService.getCard(id);
            if (card != null && card.getClass() == type) {
                return card;
            }
        }
        throw new IllegalStateException("no card of class " + type.getSimpleName());
    }

    @Test
    void phaseOneGreenDiscountCardOpensAnOtherwiseUnaffordablePhaseTwoCardInTheSameRound() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player me = p.get(0);
        Player opponent = p.get(1);
        // I chose phase 2; opponent chose phase 1, so I still get the baseline phase-1 slot and then my phase-2 slots.
        pick(game, me, 2);
        pick(game, opponent, 1);
        com.terraforming.ares.model.Card green = byClass(BuildingIndustries.class);
        com.terraforming.ares.model.Card blue = byClass(ResearchOutpost.class);
        me.getHand().addCard(green.getId());
        me.getHand().addCard(blue.getId());
        me.setMc(8);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        assertEquals(1, me.getBuilds().size(), "non-caller baseline green slot");
        assertEquals(0, me.getBuilds().get(0).getExtraDiscount());

        // Building Industries costs 6 MC, spends 4 heat and gives +2 steel income: a BUILDING card is now 4 MC cheaper.
        Map<Integer, List<Integer>> greenInput = aiCardBuildParamsService.getInputParamsForBuild(game, me, green);
        var greenPayments = aiPaymentService.getCardPayments(game, me, green, greenInput);
        aiTurnService.buildGreenProjectSync(game, me, green.getId(), greenPayments, greenInput);
        assertTrue(me.getPlayed().getCards().contains(green.getId()), "green card built in the opponent-triggered phase 1");
        assertEquals(2, me.getMc(), "8 - 6 = 2 MC left");
        assertEquals(2, me.getSteelIncome(), "Building Industries granted +2 steel income");
        assertEquals(4, discountService.getDiscount(game, blue, me, Map.of()),
                "2 steel income gives 4 MC discount on a BUILDING-tag card");

        // Same round continues to phase 2 (chosen by me): baseline blue/red slot + caller extra slot.
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType());
        assertEquals(2, me.getBuilds().size(), "phase-2 caller has baseline + bonus slot");
        assertTrue(aiBuildProjectService.getAvailableCardsToBuild(game, me).stream()
                        .anyMatch(card -> card.getId() == blue.getId()),
                "Research Outpost (price 6) is now affordable with 2 MC thanks to the 4 MC discount from phase 1");
        Map<Integer, List<Integer>> blueInput = aiCardBuildParamsService.getInputParamsForBuild(game, me, blue);
        var bluePayments = aiPaymentService.getCardPayments(game, me, blue, blueInput);
        aiTurnService.buildBlueRedProjectSync(game, me, blue.getId(), bluePayments, blueInput);
        assertTrue(me.getPlayed().getCards().contains(blue.getId()), "phase-2 card built after the phase-1 discount");
    }

    @Test
    void phaseTwoCallerBuildsTwoBlueCardsAndFirstDiscountAppliesToSecond() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player me = p.get(0);
        Player opponent = p.get(1);
        pick(game, me, 2);
        pick(game, opponent, 1);
        com.terraforming.ares.model.Card first = byClass(ResearchOutpost.class);
        com.terraforming.ares.model.Card second = byClass(EarthCatapult.class);
        me.getHand().addCard(first.getId());
        me.getHand().addCard(second.getId());
        me.setMc(100);
        me.setHeat(10);
        me.getPlayed().getCards().clear();
        stateTransitionService.performStateTransferFromPhase(game, 0); // phase 1
        // Advance past phase 1 to the caller's phase 2 with its two slots (BLUE_RED + BLUE_RED_OR_CARD).
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType());
        assertEquals(2, me.getBuilds().size());
        Map<Integer, List<Integer>> in1 = aiCardBuildParamsService.getInputParamsForBuild(game, me, first);
        aiTurnService.buildBlueRedProjectSync(game, me, first.getId(),
                aiPaymentService.getCardPayments(game, me, first, in1), in1);
        assertEquals(1, me.getBuilds().size(), "first blue build consumes one phase-2 slot");
        assertTrue(me.getPlayed().getCards().contains(first.getId()));
        // Research Outpost gives a 1 MC discount; Earth Catapult's effective price is 23 and the 2nd slot still works.
        assertEquals(1, discountService.getDiscount(game, second, me, Map.of()));
        Map<Integer, List<Integer>> in2 = aiCardBuildParamsService.getInputParamsForBuild(game, me, second);
        aiTurnService.buildBlueRedProjectSync(game, me, second.getId(),
                aiPaymentService.getCardPayments(game, me, second, in2), in2);
        assertTrue(me.getBuilds().isEmpty(), "second blue build consumes the caller's bonus slot");
        assertTrue(me.getPlayed().getCards().contains(second.getId()), "both blue cards built in one phase 2");
        assertEquals(94 - 23, me.getMc(), "100 - 6 - 23 = 71 MC after sequential same-phase builds");
    }

    @Test
    void skippingChosenPhaseLeavesLaterTriggeredPhaseActionIntactAndSecondPhaseSkipConvertsBonus() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player one = p.get(0);
        Player two = p.get(1);
        pick(game, one, 1);
        pick(game, two, 2);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());

        // I chose phase 1, skip it; opponent chose phase 2, so phase 2 still executes in the same round for both.
        skipTurnProcessor.processTurn(new SkipTurn(one.getUuid()), game);
        assertTrue(one.getBuilds().isEmpty(), "skip clears the current phase's builds");
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType(),
                "skipping my chosen phase does not cancel the opponent-triggered phase 2");
        assertEquals(1, one.getBuilds().size(), "after skipping phase 1 I still get the baseline blue/red slot in phase 2");
        assertEquals(BuildType.BLUE_RED, one.getBuilds().get(0).getType());
        assertEquals(2, two.getBuilds().size(), "phase-2 caller has 2 slots");
        assertEquals(BuildType.BLUE_RED_OR_CARD, two.getBuilds().get(1).getType());

        // Skipping the phase-2 upgraded BLUE_RED_OR_CARD bonus converts it into a dealt card (SkipTurnProcessor).
        int handBefore = two.getHand().size();
        skipTurnProcessor.processTurn(new SkipTurn(two.getUuid()), game);
        assertEquals(handBefore + 1, two.getHand().size(),
                "skipping phase-2 caller's extra bonus slot deals the card instead of losing it");
    }

    @Test
    void phase3TriggerWithoutPhase4Or5ReturnsToNextRoundPickPhase() {
        MarsGame game = newGame();
        List<Player> p = seats(game);
        Player three = p.get(0);
        Player two = p.get(1);
        pick(game, three, 3);
        pick(game, two, 2);
        // After BuildBlueRedProjects completes the engine passes 3 -> phase 3; after phase 3 completes it passes 4.
        stateTransitionService.performStateTransferFromPhase(game, 4); // no 4/5 in picked set
        assertEquals(StateType.PICK_PHASE, game.getStateType(),
                "after the last triggered phase the round returns to PICK_PHASE");
        assertTrue(game.getPlayerUuidToPlayer().size() == 2);
    }
}
