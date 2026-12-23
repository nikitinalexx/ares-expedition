package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.cards.blue.ResearchOutpost;
import com.terraforming.ares.cards.green.BuildingIndustries;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Planet;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.BuildGreenProjectTurn;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.model.turn.SkipTurn;
import com.terraforming.ares.processors.turn.BuildGreenProjectProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Locked structural bet owner-case correctness fixtures (REVIEW_PLAN §0a, L1557/L1558): the full sequential one-round
 * planner must find the real cross-phase plans through the actual engine, not just an afterstate heuristic.
 */
class FullRoundPlanProbeFixtureTest extends EngineTestBase {

    @Autowired GameService gameService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired CardService cardService;
    @Autowired BuildCardDecisions buildCardDecisions;
    @Autowired BuildPaymentDecisions buildPaymentDecisions;
    @Autowired BuildGreenProjectProcessor buildGreenProjectProcessor;
    @Autowired AiTurnService aiTurnService;
    @Autowired AiCardBuildParamsService aiCardBuildParamsService;
    @Autowired OnePlySearch onePlySearch;
    @Autowired FullRoundPlanProbe probe;

    private MarsGame newGame() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(false)
                .beginner(true).build());
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            p.setNextTurns(null);
            p.setPreviousChosenPhase(null);
            p.getBuilds().clear();
        }
        return game;
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals(name)).findFirst().orElseThrow();
    }

    private Card byClass(Class<? extends Card> type) {
        for (int id = 1; id < 900; id++) {
            Card card = cardService.getCard(id);
            if (card != null && card.getClass() == type) return card;
        }
        throw new IllegalStateException("no card " + type.getSimpleName());
    }

    private static void pick(PickPhaseProcessor processor, MarsGame game, Player p, int phase) {
        processor.processTurn(new PhaseChoiceTurn(p.getUuid(), phase), game);
    }

    @Test
    void plannerBuildsPhaseOneGreenCardToEnablePhaseTwoBlueCardInSameRound() {
        MarsGame game = newGame();
        List<Player> p = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);   // I chose phase 2
        pick(pickPhaseProcessor, game, opp, 1);  // opponent triggered phase 1 first
        Card green = byClass(BuildingIndustries.class);
        Card blue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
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
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            return a.getPlayed().getCards().size() * 100.0 - a.getMc() * 0.01;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1557L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + green.getId())),
                    "planner must play the phase-1 green card: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + blue.getId())),
                    "planner must continue into the same-round phase-2 blue card opened by the phase-1 discount: "
                            + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(green.getId()));
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(blue.getId()));
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerSkipsEarlierTriggeredPhaseToKeepMoneyForBetterLaterPhaseCard() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);   // I chose phase 2 (caller bonus goes to phase 2, not phase 1)
        pick(pickPhaseProcessor, game, opp, 1);  // opponent triggers full-price phase 1 first
        Card weakGreen = byClass(BuildingIndustries.class);
        Card strongBlue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
        me.getHand().addCard(weakGreen.getId());
        me.getHand().addCard(strongBlue.getId());
        me.setMc(6);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            double v = a.getMc() * 0.1 + a.getPlayed().getCards().size() * 10.0;
            if (a.getPlayed().getCards().contains(strongBlue.getId())) v += 1000.0;
            return v;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1558L, 2);
            FullRoundPlanProbe.RoundOut myopic = probe.diagnosticMyopic(game, uuid, 1558L, 2);
            assertNotNull(plan);
            assertNotNull(myopic);
            assertFalse(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + weakGreen.getId())),
                    "planner must skip the weak phase-1 card to keep the money for phase 2: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + strongBlue.getId())),
                    "planner must build the better phase-2 card: " + plan.actions());
            assertTrue(plan.score() > myopic.score(),
                    "planner must beat immediate-greedy here: planner=" + plan.score() + " myopic=" + myopic.score());
            assertTrue(myopic.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + weakGreen.getId())),
                    "myopic baseline takes the immediately improving weak card: " + myopic.actions());
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerWithOwnPhaseOneStillActsInOpponentTriggeredPhaseTwo() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 1);   // I chose phase 1
        pick(pickPhaseProcessor, game, opp, 2);  // opponent triggers phase 2 after phase 1
        Card strongBlue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
        me.getHand().addCard(strongBlue.getId());
        me.setMc(6);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            double v = a.getMc() * 0.1 + a.getPlayed().getCards().size() * 10.0;
            if (a.getPlayed().getCards().contains(strongBlue.getId())) v += 1000.0;
            return v;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1579L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("ADV:BUILD_GREEN_PROJECTS")),
                    "phase 1 has no green card, so planner must leave it for the phase-2 card: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + strongBlue.getId())),
                    "planner must still act in the opponent-triggered phase 2: " + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(strongBlue.getId()));
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    @Timeout(value = 30, unit = TimeUnit.SECONDS)
    void rerankLiveRoundPlannerSimulationDoesNotReenterPlannerRecursively() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(false)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(false).beginner(true).build());
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            p.setNextTurns(null);
            p.setPreviousChosenPhase(null);
            p.getBuilds().clear();
        }
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);
        pick(pickPhaseProcessor, game, opp, 1);
        Card green = byClass(BuildingIndustries.class);
        Card blue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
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
        Decision decision = buildCardDecisions.build(game, me);
        assertTrue(decision.candidates().size() >= 2, "need a real BUILD_CARD menu");

        String prevRoundPlanner = System.getProperty("ares.agent.search.roundPlanner");
        String prevSeat = System.getProperty("ares.agent.search.seat");
        String prevTypes = System.getProperty("ares.agent.search.roundPlannerTypes");
        String prevLiveRound = System.getProperty("ares.fullround.rerankLiveRound");
        System.setProperty("ares.agent.search.roundPlanner", "true");
        System.setProperty("ares.agent.search.seat", "AGENT");
        System.setProperty("ares.agent.search.roundPlannerTypes", "BUILD_CARD");
        System.setProperty("ares.fullround.rerankLiveRound", "true");
        long before = FullRoundPlanProbe.reentrantBlocksForTest();
        probe.setLeafEvaluator(g -> 0.0);
        try {
            int idx = probe.chooseIndex(game, me, decision);
            assertTrue(idx == -1 || (idx >= 0 && idx < decision.candidates().size()),
                    "planner must either choose a valid candidate or fail safe to -1");
            assertTrue(FullRoundPlanProbe.reentrantBlocksForTest() > before,
                    "live-round leaf simulation must attempt a nested planner call and the reentrancy guard must block it");
        } finally {
            probe.setLeafEvaluator(null);
            restoreProperty("ares.agent.search.roundPlanner", prevRoundPlanner);
            restoreProperty("ares.agent.search.seat", prevSeat);
            restoreProperty("ares.agent.search.roundPlannerTypes", prevTypes);
            restoreProperty("ares.fullround.rerankLiveRound", prevLiveRound);
        }
    }

    private static void restoreProperty(String key, String value) {
        if (value == null) System.clearProperty(key);
        else System.setProperty(key, value);
    }

    @Test
    void plannerUsesCardDrawnByEarlierPhaseActionInLaterPhase() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);   // phases {1,2}; I act first in phase1? opponent triggered phase1 first
        pick(pickPhaseProcessor, game, opp, 1);
        Card drawGreen = byClass(com.terraforming.ares.cards.green.SolarTrapping.class);
        Card strongBlue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
        me.getHand().addCard(drawGreen.getId());
        me.setMc(16);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        // Put the target blue card on top of the projects deck: SolarTrapping draws it on build.
        game.getProjectsDeck().getCards().removeIf(id -> id.equals(drawGreen.getId()) || id.equals(strongBlue.getId()));
        game.getProjectsDeck().getCards().add(0, strongBlue.getId());
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            double v = a.getMc() * 0.1 + a.getPlayed().getCards().size() * 10.0;
            if (a.getPlayed().getCards().contains(strongBlue.getId())) v += 1000.0;
            return v;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1595L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + drawGreen.getId())),
                    "planner must play the draw card in phase 1: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + strongBlue.getId())),
                    "planner must use the drawn card in phase 2: " + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(strongBlue.getId()));
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerReactsPhaseThreeActiveCardWhenExtraActivationIsAvailable() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        me.getPhaseCards().set(2, 1);           // PHASE_3_UPGRADE_DOUBLE_REPEAT (7 -> index2 value1)
        pick(pickPhaseProcessor, game, me, 3);
        pick(pickPhaseProcessor, game, opp, 4);
        Card council = byClass(com.terraforming.ares.cards.blue.CityCouncil.class);
        me.getPlayed().getCards().clear();
        me.getPlayed().getCards().add(council.getId());
        me.getHand().getCards().clear();
        me.setMc(0);
        me.setHeat(0);
        me.setPlants(0);
        me.getActivatedBlueCards().getCards().clear();
        me.getActivatedBlueCardsTwice().getCards().clear();
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.PERFORM_BLUE_ACTION, game.getStateType());
        assertEquals(2, me.getBlueActionExtraActivationsLeft());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> g.getPlayerByUuid(uuid).getHand().size() * 100.0);
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1596L, 2);
            assertNotNull(plan);
            long blueCouncil = plan.actions().stream().filter(x -> x.startsWith("BLUE:" + council.getId())).count();
            assertEquals(2, blueCouncil, "planner must use both phase-3 activations of CityCouncil: " + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getHand().size() >= 2,
                    "two CityCouncil activations must draw two cards: " + plan.actions());
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerNormalizesOpponentPendingNextTurnOutOfVisiblePlanningWorld() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        me.setDifficulty(PlayerDifficulty.AGENT);
        opp.setDifficulty(PlayerDifficulty.AGENT);
        pick(pickPhaseProcessor, game, me, 2);
        pick(pickPhaseProcessor, game, opp, 1);
        Card green = byClass(BuildingIndustries.class);
        Card blue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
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
        Decision decision = buildCardDecisions.build(game, me);
        assertTrue(decision.candidates().size() >= 2);
        // Hidden async state: opponent has already queued a SkipTurn; planner must not see/apply it.
        opp.addNextTurn(new SkipTurn(opp.getUuid()));
        assertNotNull(opp.getNextTurn());

        String prevRoundPlanner = System.getProperty("ares.agent.search.roundPlanner");
        String prevSeat = System.getProperty("ares.agent.search.seat");
        String prevTypes = System.getProperty("ares.agent.search.roundPlannerTypes");
        System.setProperty("ares.agent.search.roundPlanner", "true");
        System.setProperty("ares.agent.search.seat", "AGENT");
        System.setProperty("ares.agent.search.roundPlannerTypes", "BUILD_CARD");
        boolean[] sawWorld = {false};
        probe.setLeafEvaluator(g -> 0.0);
        probe.setPlannerWorldObserverForTest(w -> {
            sawWorld[0] = true;
            for (Player p : w.getPlayerUuidToPlayer().values()) {
                assertTrue(p.getNextTurn() == null, "planner world must have all nextTurns cleared");
            }
        });
        try {
            probe.chooseIndex(game, me, decision);
            assertTrue(sawWorld[0], "planner world observer must have been invoked");
            assertNotNull(opp.getNextTurn(), "observing/planning must not mutate the live game pending turn");
        } finally {
            probe.setPlannerWorldObserverForTest(null);
            probe.setLeafEvaluator(null);
            restoreProperty("ares.agent.search.roundPlanner", prevRoundPlanner);
            restoreProperty("ares.agent.search.seat", prevSeat);
            restoreProperty("ares.agent.search.roundPlannerTypes", prevTypes);
        }
    }

    @Test
    void plannerActsInDummyTriggeredPhaseEvenWhenNeitherPlayerChoseIt() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        game.setDummyHandMode(true);
        game.getDummyHand().clear();
        game.getDummyHand().add(2);             // dummy triggers phase 2
        game.getUsedDummyHand().clear();
        pick(pickPhaseProcessor, game, me, 4);   // players chose phases 4 and 5 only
        pick(pickPhaseProcessor, game, opp, 5);
        Card strongBlue = byClass(ResearchOutpost.class);
        me.getHand().getCards().clear();
        me.getHand().addCard(strongBlue.getId());
        me.setMc(6);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType(),
                "dummy phase 2 must be the first triggered action phase");
        assertEquals(2, game.getCurrentDummyHand());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            double v = a.getPlayed().getCards().size() * 10.0;
            if (a.getPlayed().getCards().contains(strongBlue.getId())) v += 1000.0;
            return v;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1597L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + strongBlue.getId())),
                    "planner must act in dummy-triggered phase 2: " + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(strongBlue.getId()));
            // The round continues through phase 4 income and phase 5 draft (me chose phase 4 -> keep 1 of 2), so the
            // planner must not abort on the draft discard menu; the kept draft card ends up in hand.
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getHand().size() >= 1,
                    "planner must complete phase 4 income and phase 5 draft: " + plan.actions());
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerDraftDiscardMenuUsesFixedRevealedPoolAndKeepsExpectedCounts() {
        // Regression for L1607: a phase-5 draft with multiple discards (the seat that chose phase 5 sees 5 / keeps 2
        // -> 3 discards) used to call HandCardDecisions.build with a pool already mutated by earlier picks and throw
        // "DRAFT_CARDS picks X which is no longer in the pool", making diagnosticPlan return null for the whole round.
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 4);    // phase 4 income + phase 5 draft; me sees 2 keeps 1 (discard 1)
        pick(pickPhaseProcessor, game, opp, 5);   // opponent chose phase 5 -> sees 5 keeps 2 (discard 3, the crash path)
        me.getHand().getCards().clear();
        opp.getHand().getCards().clear();
        me.setCardIncome(0);
        opp.setCardIncome(0);
        me.getPlayed().getCards().clear();
        opp.getPlayed().getCards().clear();
        int deckBefore = game.getProjectsDeck().getCards().size();
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.COLLECT_INCOME, game.getStateType());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            Player b = otherPlayer(g, uuid);
            return a.getHand().size() + b.getHand().size() + 1.0;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1600L, 2);
            assertNotNull(plan, "multi-discard phase-5 draft must not throw inside planner advancePhase");
            Player finalMe = plan.finalState().getPlayerByUuid(uuid);
            Player finalOpp = otherPlayer(plan.finalState(), uuid);
            assertEquals(1, finalMe.getHand().size(), "phase-4 chooser drafts 2/keeps 1");
            assertEquals(2, finalOpp.getHand().size(), "phase-5 chooser drafts 5/keeps 2 after 3 discards");
            assertEquals(deckBefore - 7, plan.finalState().getProjectsDeck().getCards().size(),
                    "draft deals 2 + 5 cards from the projects deck");
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    private static Player otherPlayer(MarsGame game, String uuid) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(uuid)).findFirst().orElseThrow();
    }

    @Test
    void plannerRecomputesDiscountAffordabilityAfterEarlierPhaseBuild() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);    // phase 2 (blue/red) and phase 1 (green) -> 1 then 2
        pick(pickPhaseProcessor, game, opp, 1);
        Card discountGreen = byClass(BuildingIndustries.class);            // price 6, costs 4 heat, +2 steel income
        Card buildingBlue = byClass(com.terraforming.ares.cards.blue.DevelopmentCenter.class); // price 7, BUILDING tag
        me.getHand().getCards().clear();
        me.getHand().addCard(discountGreen.getId());
        me.getHand().addCard(buildingBlue.getId());
        me.setMc(9);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        String uuid = me.getUuid();

        // Leaf prefers more played cards: phase1 BuildingIndustries (6 MC) leaves 3 MC and +2 steel income -> 4 MC off
        // Building-tag cards, so DevelopmentCenter (7 - 4 = 3) becomes affordable only because of that earlier build;
        // a stale affordability/discount check would miss the combo (direct DevelopmentCenter costs 7 of the initial 9).
        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            return a.getPlayed().getCards().size() * 5000.0 + a.getMc() * 0.01;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1598L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + discountGreen.getId())),
                    "planner must build the discount enabler in phase 1: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + buildingBlue.getId())),
                    "planner must build the discounted blue card in phase 2: " + plan.actions());
            Player finalMe = plan.finalState().getPlayerByUuid(uuid);
            assertTrue(finalMe.getPlayed().getCards().contains(discountGreen.getId()));
            assertTrue(finalMe.getPlayed().getCards().contains(buildingBlue.getId()));
            assertEquals(0, finalMe.getMc(), "6 + (7 - 4) = 9 MC spent exactly");
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerEndsGameAtPhaseBoundaryWithoutIncomeDraftOrHandCleanup() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 3);    // phase 3 + opponent phase 4
        pick(pickPhaseProcessor, game, opp, 4);
        Planet planet = game.getPlanet();
        while (!planet.isOceansMax()) planet.revealOcean();
        while (!planet.isOxygenMax()) planet.increaseOxygen();
        while (planet.temperatureLeft() > 1) planet.increaseTemperature();
        assertFalse(game.gameEndCondition(), "one temperature step must remain before game end");
        int tempBefore = planet.getCurrentLevel(com.terraforming.ares.model.GlobalParameter.TEMPERATURE);

        me.getHand().getCards().clear();
        int added = 0;
        for (int id = 1; id < 900 && me.getHand().getCards().size() < 13; id++) {
            Card card = cardService.getCard(id);
            if (card != null) {
                me.getHand().addCard(id);
                added++;
            }
        }
        assertTrue(added >= 10, "fixture needs enough cards to exceed the end-of-round hand limit");
        me.setMc(20);
        me.setHeat(0);
        me.setPlants(0);
        me.setMcIncome(10);
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        me.getPlayed().getCards().clear();
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.PERFORM_BLUE_ACTION, game.getStateType());
        String uuid = me.getUuid();

        // Ending the game must win over continuing: only GAME_END gets the positive leaf; the non-ending continuation
        // runs phase 4 income (+10 MC income), then phase 5/hand-limit cleanup on the 13-card hand.
        probe.setLeafEvaluator(g -> g.getStateType() == StateType.GAME_END ? 100.0 : 0.0);
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1599L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch("STD:8"::equals),
                    "planner must take SP_TEMPERATURE to end the game: " + plan.actions());
            assertEquals(StateType.GAME_END, plan.finalState().getStateType(),
                    "game end must short-circuit the next phase boundary: " + plan.actions());
            assertEquals(tempBefore + 1, plan.finalState().getPlanet().getCurrentLevel(
                    com.terraforming.ares.model.GlobalParameter.TEMPERATURE));
            Player finalMe = plan.finalState().getPlayerByUuid(uuid);
            assertEquals(6, finalMe.getMc(), "20 - 14 = 6 MC, no phase-4 income collected after game end");
            assertEquals(13, finalMe.getHand().size(),
                    "ended game skips the end-of-round hand-limit cleanup (hand untouched)");
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerFirstActionMatchesLiveSelectionAndEngineExecutionAfterstate() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        me.setDifficulty(PlayerDifficulty.AGENT);
        opp.setDifficulty(PlayerDifficulty.AGENT);
        pick(pickPhaseProcessor, game, me, 2);
        pick(pickPhaseProcessor, game, opp, 1);
        Card green = byClass(BuildingIndustries.class);   // price 6, requires 4 heat, +2 steel income; no draws/inputs
        Card blue = byClass(ResearchOutpost.class);       // blue, not buildable in phase 1
        me.getHand().getCards().clear();
        me.getHand().addCard(green.getId());
        me.getHand().addCard(blue.getId());
        me.setMc(9);
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        String uuid = me.getUuid();
        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            return a.getPlayed().getCards().size() * 5000.0 + a.getMc() * 0.01;
        });
        String prevRoundPlanner = System.getProperty("ares.agent.search.roundPlanner");
        String prevSeat = System.getProperty("ares.agent.search.seat");
        String prevTypes = System.getProperty("ares.agent.search.roundPlannerTypes");
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1599L, 2);
            assertNotNull(plan);
            assertFalse(plan.actions().isEmpty());
            assertTrue(plan.actions().get(0).startsWith("BUILD:" + green.getId() + ":"),
                    "fixture expects BuildingIndustries as the first planned action: " + plan.actions());

            // 1) Live selection path: roundPlanner chooses the menu index whose candidate is the planned first action.
            System.setProperty("ares.agent.search.roundPlanner", "true");
            System.setProperty("ares.agent.search.seat", "AGENT");
            System.setProperty("ares.agent.search.roundPlannerTypes", "BUILD_CARD");
            Decision decision = buildCardDecisions.build(game, me);
            int chosen = probe.chooseIndex(game, me, decision);
            assertTrue(chosen >= 0 && chosen < decision.candidates().size(),
                    "planner must select a live menu candidate: " + chosen);
            assertEquals(green.getId(), decision.candidates().get(chosen).id(),
                    "live planner index must point at the planned first action");

            // 2) Planner simulation path: the same candidate applied through OnePlySearch.applyOn on a state copy.
            MarsGame planCopy = new MarsGame(game);
            for (Player p : planCopy.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) p.removeNextTurn();
            }
            Player planPlayer = planCopy.getPlayerByUuid(uuid);
            assertTrue(onePlySearch.applyOn(planCopy, planPlayer, green.getId(), DecisionType.BUILD_CARD, 1599L),
                    "planner applyOn must apply the card build");

            // 3) Live engine path: AgentDecisionService.playBuildCard queues the async turn via AiTurnService, and the
            //    turn processor resolves it; compare the resulting player state with the planner's simulated afterstate.
            MarsGame live = new MarsGame(game);
            for (Player p : live.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) p.removeNextTurn();
            }
            Player livePlayer = live.getPlayerByUuid(uuid);
            Card liveCard = cardService.getCard(green.getId());
            java.util.Map<Integer, List<Integer>> input;
            try {
                input = aiCardBuildParamsService.getInputParamsForBuild(live, livePlayer, liveCard);
            } catch (RuntimeException e) {
                input = new java.util.HashMap<>();
            }
            if (input == null) input = new java.util.HashMap<>();
            var payments = buildPaymentDecisions.options(live, livePlayer, liveCard, input);
            aiTurnService.buildProject(live, livePlayer, green.getId(), payments.get(0).payments(), input);
            assertNotNull(livePlayer.getNextTurn(), "phase 1/2 build is queued as an async turn");
            assertTrue(livePlayer.getNextTurn() instanceof BuildGreenProjectTurn,
                    "live build must queue BuildGreenProjectTurn: " + livePlayer.getNextTurn().getType());
            buildGreenProjectProcessor.processTurn((BuildGreenProjectTurn) livePlayer.getNextTurn(), live);
            for (Player p : live.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) p.removeNextTurn();
            }

            assertEquals(planPlayer.getMc(), livePlayer.getMc(), "mc afterstate must match");
            assertEquals(3, livePlayer.getMc(), "9 - 6 = 3 MC");
            assertEquals(planPlayer.getHeat(), livePlayer.getHeat(), "heat afterstate must match");
            assertEquals(6, livePlayer.getHeat(), "10 - 4 heat cost = 6");
            assertEquals(planPlayer.getSteelIncome(), livePlayer.getSteelIncome(), "steel income afterstate must match");
            assertEquals(2, livePlayer.getSteelIncome());
            assertEquals(planPlayer.getPlayed().getCards(), livePlayer.getPlayed().getCards(),
                    "played card set must match");
            assertTrue(livePlayer.getPlayed().getCards().contains(green.getId()));
            assertEquals(planPlayer.getHand().getCards(), livePlayer.getHand().getCards(),
                    "hand afterstate must match (built card removed, other card kept)");
            assertEquals(List.of(blue.getId()), livePlayer.getHand().getCards());
        } finally {
            probe.setLeafEvaluator(null);
            restoreProperty("ares.agent.search.roundPlanner", prevRoundPlanner);
            restoreProperty("ares.agent.search.seat", prevSeat);
            restoreProperty("ares.agent.search.roundPlannerTypes", prevTypes);
        }
    }

    @Test
    void plannerPlansThreeOwnActionsAcrossDummyTriggeredPhasesWhenBudgetAllows() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        game.setDummyHandMode(true);
        game.getDummyHand().clear();
        game.getDummyHand().add(1);               // dummy triggers phase 1
        game.getUsedDummyHand().clear();
        pick(pickPhaseProcessor, game, me, 2);    // own phase 2
        pick(pickPhaseProcessor, game, opp, 3);   // opp phase 3 -> triggered {1,2,3}
        Card green = byClass(BuildingIndustries.class); // phase 1 build
        Card blue = byClass(com.terraforming.ares.cards.blue.DevelopmentCenter.class); // phase 2 build
        me.getHand().getCards().clear();
        me.getHand().addCard(green.getId());
        me.getHand().addCard(blue.getId());
        me.setMc(30);
        me.setHeat(10);
        me.setPlants(0);
        me.setMcIncome(0);
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        me.getPlayed().getCards().clear();
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());
        assertEquals(1, game.getCurrentDummyHand());
        int tempBefore = game.getPlanet().getCurrentLevel(com.terraforming.ares.model.GlobalParameter.TEMPERATURE);
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            return a.getPlayed().getCards().size() * 1000.0
                    + g.getPlanet().getCurrentLevel(com.terraforming.ares.model.GlobalParameter.TEMPERATURE) * 100.0;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1601L, 4);
            assertNotNull(plan);
            long own = plan.actions().stream().filter(a -> a.startsWith("BUILD:") || a.startsWith("BLUE:")
                    || a.startsWith("STD:") || a.equals("BONUS") || a.equals("UNMI")).count();
            assertTrue(own >= 3, "planner with budget 4 must plan all three own actions (phase1 build, "
                    + "phase2 build, phase3 standard project): " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + green.getId() + ":")),
                    "phase 1 green build missing: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + blue.getId() + ":")),
                    "phase 2 blue build missing: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch("STD:8"::equals),
                    "phase 3 SP_TEMPERATURE missing: " + plan.actions());
            Player finalMe = plan.finalState().getPlayerByUuid(uuid);
            assertTrue(finalMe.getPlayed().getCards().contains(green.getId()));
            assertTrue(finalMe.getPlayed().getCards().contains(blue.getId()));
            assertEquals(tempBefore + 1, plan.finalState().getPlanet().getCurrentLevel(
                    com.terraforming.ares.model.GlobalParameter.TEMPERATURE));

            // Branch-budget pruning (L1618) must preserve the 3-action plan when branchK=2 limits recursion; root
            // exhaustive/rootK override (L1623) keeps all first-decision candidates at the root.
            String prevK = System.getProperty("ares.fullround.branchK");
            String prevKR = System.getProperty("ares.fullround.branchKRoot");
            System.setProperty("ares.fullround.branchK", "2");
            try {
                for (String rootK : new String[]{"-1", "0"}) {
                    System.setProperty("ares.fullround.branchKRoot", rootK);
                    FullRoundPlanProbe.RoundOut pruned = probe.diagnosticPlan(game, uuid, 1601L, 4);
                    assertNotNull(pruned);
                    long prunedOwn = pruned.actions().stream().filter(a -> a.startsWith("BUILD:")
                            || a.startsWith("BLUE:") || a.startsWith("STD:")
                            || a.equals("BONUS") || a.equals("UNMI")).count();
                    assertTrue(prunedOwn >= 3, "branchK=2/rootK=" + rootK
                            + " must still reach the three-action plan: " + pruned.actions());
                    assertTrue(pruned.actions().stream().anyMatch("STD:8"::equals),
                            "branchK=2/rootK=" + rootK + " must keep phase-3 SP_TEMPERATURE: " + pruned.actions());
                }
            } finally {
                restoreProperty("ares.fullround.branchK", prevK);
                restoreProperty("ares.fullround.branchKRoot", prevKR);
            }

            // The old default ares.fullround.maxActions=2 caps the planner at two own actions; it cannot include
            // the third phase-3 action in the planned trail (the rest of the round is policy continuation).
            FullRoundPlanProbe.RoundOut capped = probe.diagnosticPlan(game, uuid, 1601L, 2);
            assertNotNull(capped);
            long cappedOwn = capped.actions().stream().filter(a -> a.startsWith("BUILD:") || a.startsWith("BLUE:")
                    || a.startsWith("STD:") || a.equals("BONUS") || a.equals("UNMI")).count();
            assertTrue(cappedOwn <= 2, "maxActions=2 must cap recorded own actions: " + capped.actions());
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerEnforcesEndOfRoundHandLimit() {

        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 4);
        pick(pickPhaseProcessor, game, opp, 4);
        me.getHand().getCards().clear();
        int added = 0;
        for (int id = 1; id < 900 && me.getHand().getCards().size() < 13; id++) {
            Card card = cardService.getCard(id);
            if (card != null) {
                me.getHand().addCard(id);
                added++;
            }
        }
        assertTrue(added >= 10, "fixture needs enough cards");
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.COLLECT_INCOME, game.getStateType());
        String uuid = me.getUuid();
        probe.setLeafEvaluator(g -> g.getPlayerByUuid(uuid).getHand().size());
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1582L, 1);
            assertNotNull(plan);
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getHand().size()
                            <= com.terraforming.ares.model.Constants.MAX_HAND_SIZE_LAST_ROUND,
                    "planner must sell down to the end-of-round hand limit: "
                            + plan.finalState().getPlayerByUuid(uuid).getHand().size());
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerTakesPhaseTwoBonusMcThenBuildsRegularSlotInSamePhase() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);   // phase-2 caller with project+MC upgrade
        pick(pickPhaseProcessor, game, opp, 3);  // phase 2 and phase 3
        Card strongBlue = byClass(ResearchOutpost.class);
        me.getPhaseCards().set(1, 1);            // PHASE_2_UPGRADE_PROJECT_AND_MC (4 -> index1 value1)
        me.getHand().getCards().clear();
        me.getHand().addCard(strongBlue.getId());
        me.setMc(4);                             // not enough for Research Outpost (6) without the +6 MC bonus
        me.setHeat(10);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        me.setSteelIncome(0);
        me.setTitaniumIncome(0);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType());
        String uuid = me.getUuid();

        probe.setLeafEvaluator(g -> {
            Player a = g.getPlayerByUuid(uuid);
            double v = a.getMc() * 0.1 + a.getPlayed().getCards().size() * 10.0;
            if (a.getPlayed().getCards().contains(strongBlue.getId())) v += 1000.0;
            return v;
        });
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1580L, 2);
            assertNotNull(plan);
            assertTrue(plan.actions().stream().anyMatch(x -> x.equals("BONUS")),
                    "planner must take the phase-2 bonus MC action before building: " + plan.actions());
            assertTrue(plan.actions().stream().anyMatch(x -> x.startsWith("BUILD:" + strongBlue.getId())),
                    "planner must still build in the regular slot after taking bonus: " + plan.actions());
            assertTrue(plan.finalState().getPlayerByUuid(uuid).getPlayed().getCards().contains(strongBlue.getId()));
        } finally {
            probe.setLeafEvaluator(null);
        }
    }

    @Test
    void plannerReceivesConvertedPhaseTwoBonusCardWhenLeavingPhase() {
        MarsGame game = newGame();
        Player me = named(game, "A");
        Player opp = named(game, "B");
        pick(pickPhaseProcessor, game, me, 2);   // phase-2 caller
        pick(pickPhaseProcessor, game, opp, 3);  // phases {2,3}, no phase1 and no phase5 draft
        me.getHand().getCards().clear();
        me.setMc(0);
        me.setHeat(0);
        me.setPlants(0);
        me.getPlayed().getCards().clear();
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_BLUE_RED_PROJECTS, game.getStateType());
        int handBefore = me.getHand().size();
        String uuid = me.getUuid();
        probe.setLeafEvaluator(g -> g.getPlayerByUuid(uuid).getHand().size() * 10.0
                + g.getPlayerByUuid(uuid).getMc() * 0.01);
        try {
            FullRoundPlanProbe.RoundOut plan = probe.diagnosticPlan(game, uuid, 1559L, 2);
            assertNotNull(plan);
            assertEquals(handBefore + 1, plan.finalState().getPlayerByUuid(uuid).getHand().size(),
                    "leaving phase 2 must convert the caller BLUE_RED_OR_CARD bonus slot to a dealt card");
        } finally {
            probe.setLeafEvaluator(null);
        }
    }
}
