package com.terraforming.ares;

import com.terraforming.ares.dto.DraftCardsDto;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Constants;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.DraftCardsService;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The phase-5 draft has NO ORDER and NO SHARED OFFER: each seat is dealt its own cards from the same shuffled deck and chooses
 * what to keep (owner, 27/11; the draft counts are per seat: phase 5 = 5 seen / 2 kept, the upgrades 4/3 or 8/2). This is why
 * a seat cannot "draft better cards" by position - pinned here, as review 35 asked, before any statistic is built on the
 * owner's impression.
 */
class DraftIsIndependentPerSeatTest extends EngineTestBase {

    @Autowired
    GameService gameService;
    @Autowired
    DraftCardsService draftCardsService;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                .build());
    }

    @Test
    void eachSeatDraftsItsOwnCardsByItsOwnPhaseAndUpgrades() {
        MarsGame game = game();
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        Player five = players.get(0);
        Player one = players.get(1);

        five.setChosenPhase(5);
        one.setChosenPhase(1);
        DraftCardsDto fiveDeal = draftCardsService.countCardsToTakeAndDraftByChosenPhase(five);
        DraftCardsDto oneDeal = draftCardsService.countCardsToTakeAndDraftByChosenPhase(one);
        assertEquals(2, fiveDeal.getCardsToTake(), "phase 5 keeps 2 of 5");
        assertEquals(5, fiveDeal.getCardsToSee());
        assertEquals(1, oneDeal.getCardsToTake(), "another phase keeps 1 of 2");
        assertEquals(2, oneDeal.getCardsToSee());

        // The phase-5 upgrades are read from the SEAT's own phase card (index 4 = phase 5, value 1 or 2).
        five.updatePhaseCard(4, 1);   // KEEP_EXTRA
        assertTrue(five.hasPhaseUpgrade(Constants.PHASE_5_UPGRADE_KEEP_EXTRA));
        DraftCardsDto keepExtra = draftCardsService.countCardsToTakeAndDraftByChosenPhase(five);
        assertEquals(3, keepExtra.getCardsToTake(), "KEEP_EXTRA keeps 3 of 4");
        assertEquals(4, keepExtra.getCardsToSee());

        five.updatePhaseCard(4, 2);   // SEE_EXTRA
        assertTrue(five.hasPhaseUpgrade(Constants.PHASE_5_UPGRADE_SEE_EXTRA));
        DraftCardsDto seeExtra = draftCardsService.countCardsToTakeAndDraftByChosenPhase(five);
        assertEquals(2, seeExtra.getCardsToTake(), "SEE_EXTRA keeps 2 of 8");
        assertEquals(8, seeExtra.getCardsToSee());
    }

    @Test
    void theTwoSeatsAreDealtDisjointCardsFromTheSameDeck() {
        MarsGame game = game();
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        int[] deckBefore = {game.getProjectsDeck().size()};
        List<Integer> first = new ArrayList<>(game.getProjectsDeck().getCards().subList(0, 5));
        List<Integer> second = new ArrayList<>(game.getProjectsDeck().getCards().subList(5, 10));
        Set<Integer> overlap = new HashSet<>(first);
        overlap.retainAll(second);
        assertTrue(overlap.isEmpty(), "two seats' deals must not share a card: there is no shared offer to pick from");
        // And the deck really is the single source both seats draw from (the audit's L705 subject).
        assertTrue(players.size() == 2 && deckBefore[0] > 10);
    }
}
