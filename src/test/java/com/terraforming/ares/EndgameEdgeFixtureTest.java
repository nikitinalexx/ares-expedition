package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Planet;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.processors.turn.MulliganTurnProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ShuffleService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.model.turn.MulliganTurn;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Workstream A / A6 endgame-edge fixtures (L1552): mechanically pins the engine's endgame and boundary rules the
 * agent/search relies on. Each test asserts a rule read from the engine code:
 * - game end reached during phase 1 ends at the next phase boundary (GAME_END, no final cleanup, later picked phases skipped);
 * - game end reached during phase 3 keeps PERFORM_BLUE_ACTION and offers GAME_END_CONFIRM instead of SKIP_TURN;
 * - end-of-round hand limit (>10) triggers SELL_EXTRA_CARDS, but a finished game goes straight to GAME_END;
 * - dummy hand draws a without-replacement permutation of 1..5 per cycle and its phase joins the picked set;
 * - the previous round's phase is excluded from the legal menu and recorded by PickPhaseProcessor;
 * - mulligan is one-shot (MulliganTurnProcessor clears the flag and replaces the discarded count from deck).
 */
class EndgameEdgeFixtureTest extends EngineTestBase {

    @Autowired GameService gameService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired ShuffleService shuffleService;
    @Autowired MulliganTurnProcessor mulliganTurnProcessor;
    @Autowired AgentDecisionService agentDecisionService;

    private MarsGame newGame(boolean dummyHand) {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(dummyHand)
                .beginner(true)
                .build());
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

    private static void pick(MarsGame game, PickPhaseProcessor processor, Player player, int phase) {
        processor.processTurn(new PhaseChoiceTurn(player.getUuid(), phase), game);
    }

    private static void maxPlanet(MarsGame game) {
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
        assertTrue(game.gameEndCondition(), "fixture must satisfy gameEndCondition");
    }

    @Test
    void endingInPhaseOneReachesGameEndAtBoundaryAndSkipsLaterPickedPhasesWithoutCleanup() {
        MarsGame game = newGame(false);
        List<Player> p = seats(game);
        pick(game, pickPhaseProcessor, p.get(0), 1);
        pick(game, pickPhaseProcessor, p.get(1), 2);
        stateTransitionService.performStateTransferFromPhase(game, 0);
        assertEquals(StateType.BUILD_GREEN_PROJECTS, game.getStateType());

        int handBefore = p.get(0).getHand().size();
        maxPlanet(game);
        // BuildGreenProjectsState.updateState calls the transition with the NEXT boundary (2) once both seats cannot build.
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.GAME_END, game.getStateType(),
                "game end is checked at the top of the phase boundary: phase 2 of the same round is not entered");
        assertEquals(handBefore, p.get(0).getHand().size(),
                "the phase-1 ending path has no phase-3 endgame hand sale");
    }

    @Test
    void endingInPhaseThreeStaysInPerformBlueActionAndOffersConfirmInsteadOfSkip() {
        MarsGame game = newGame(false);
        List<Player> p = seats(game);
        pick(game, pickPhaseProcessor, p.get(0), 3);
        pick(game, pickPhaseProcessor, p.get(1), 1);
        stateTransitionService.performStateTransferFromPhase(game, 2);
        assertEquals(StateType.PERFORM_BLUE_ACTION, game.getStateType());

        maxPlanet(game);
        List<TurnType> turns = gameService.getPossibleTurns(game, p.get(0).getUuid());
        assertTrue(turns.contains(TurnType.GAME_END_CONFIRM),
                "phase 3 endgame asks each seat to confirm the end");
        assertFalse(turns.contains(TurnType.SKIP_TURN),
                "SKIP_TURN is withdrawn once terraforming is complete in phase 3");
        assertEquals(StateType.PERFORM_BLUE_ACTION, game.getStateType(),
                "phase 3 does not jump straight to GAME_END before confirmations");
    }

    @Test
    void handLimitTriggersSellExtraCardsAtRoundBoundaryButNotWhenGameEnded() {
        MarsGame game = newGame(false);
        List<Player> p = seats(game);
        // No player phase picks: every picked-phase branch is false, so boundary 6 reaches the hand-limit check.
        while (p.get(0).getHand().size() <= 10) {
            p.get(0).getHand().addCard(1);
        }
        stateTransitionService.performStateTransferFromPhase(game, 6);
        assertEquals(StateType.SELL_EXTRA_CARDS, game.getStateType(),
                "hand above MAX_HAND_SIZE_LAST_ROUND (10) must enter SELL_EXTRA_CARDS at end of round");
        List<TurnType> sellTurns = gameService.getPossibleTurns(game, p.get(0).getUuid());
        assertEquals(List.of(TurnType.SELL_CARDS_LAST_ROUND), sellTurns);

        MarsGame ended = newGame(false);
        List<Player> q = seats(ended);
        while (q.get(0).getHand().size() <= 10) {
            q.get(0).getHand().addCard(1);
        }
        maxPlanet(ended);
        stateTransitionService.performStateTransferFromPhase(ended, 6);
        assertEquals(StateType.GAME_END, ended.getStateType(),
                "the game-end check at the top of the boundary runs before the hand-limit sale");
    }

    @Test
    void dummyHandDrawsWithoutReplacementAndItsPhaseJoinsThePickedSet() {
        MarsGame game = newGame(true);
        Set<Integer> seen = new HashSet<>();
        for (int i = 0; i < 5; i++) {
            game.updateDummyHand(shuffleService);
            int phase = game.getCurrentDummyHand();
            assertTrue(phase >= 1 && phase <= 5);
            assertTrue(seen.add(phase), "dummy phase must not repeat within a 5-round cycle: seen=" + seen);
        }
        assertEquals(5, seen.size());
        // Sixth round refills the pool: still a legal phase 1..5 (new shuffled cycle starts).
        game.updateDummyHand(shuffleService);
        int next = game.getCurrentDummyHand();
        assertTrue(next >= 1 && next <= 5);

        MarsGame live = newGame(true);
        List<Player> p = seats(live);
        p.get(0).setChosenPhase(5);
        p.get(1).setChosenPhase(5);
        stateTransitionService.performStateTransferFromPhase(live, 0);
        int dummy = live.getCurrentDummyHand();
        StateType expected = switch (dummy) {
            case 1 -> StateType.BUILD_GREEN_PROJECTS;
            case 2 -> StateType.BUILD_BLUE_RED_PROJECTS;
            case 3 -> StateType.PERFORM_BLUE_ACTION;
            case 4 -> StateType.COLLECT_INCOME;
            default -> StateType.DRAFT_CARDS;
        };
        assertEquals(expected, live.getStateType(),
                "the dummy hand's phase executes in the same ascending order as the picked set (dummy=" + dummy + ")");
    }

    @Test
    void previousPhaseIsExcludedFromTheMenuAndRecordedByPickPhaseProcessor() {
        MarsGame game = newGame(false);
        Player player = seats(game).get(0);
        player.setPreviousChosenPhase(2);
        List<Integer> legal = PickPhaseDecisions.legalPhases(player);
        assertFalse(legal.contains(2), "previous phase 2 must not be offered");
        assertEquals(4, legal.size());
        assertTrue(legal.containsAll(List.of(1, 3, 4, 5)));

        player.setPreviousChosenPhase(null);
        pick(game, pickPhaseProcessor, player, 3);
        assertEquals(3, player.getPreviousChosenPhase());
        assertEquals(3, player.getChosenPhase());
        assertFalse(PickPhaseDecisions.legalPhases(player).contains(3));
    }

    @Test
    void mulliganIsOneShotReplacesTheDiscardedCountFromDeckAndClearsTheFlag() {
        MarsGame game = newGame(false);
        Player player = seats(game).get(0);
        assertTrue(player.isMulligan());
        int handBefore = player.getHand().size();
        List<Integer> discard = new ArrayList<>(player.getHand().getCards().subList(0, 2));
        int deckBefore = game.getProjectsDeck().size();
        mulliganTurnProcessor.processTurn(new MulliganTurn(player.getUuid(), discard), game);
        assertFalse(player.isMulligan(), "MulliganTurnProcessor clears the one-shot mulligan flag");
        assertEquals(handBefore, player.getHand().size(), "discarded count is replaced from the projects deck");
        assertEquals(deckBefore - discard.size(), game.getProjectsDeck().size(),
                "each discarded card draws one replacement from the deck");
        for (int card : discard) {
            assertFalse(player.getHand().getCards().contains(card),
                    "discarded cards are removed from hand (not returned to the deck)");
        }
    }
}
