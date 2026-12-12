package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.Tag;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A tagged draw must not delete the cards it passed. `CardService.dealCardWithTag` (ProcessingPlant, BuffedEcoline,
 * BuffedMiningGuild) used to deal one card at a time until it found the tag and DROP every revealed card: the deck is a
 * finite, fully accounted set, so each such build silently removed cards from the game. Found during the future-card audit
 * (12/13) - the deck is the one pile the audit reads card by card.
 */
class TaggedDrawKeepsTheDeckTest extends EngineTestBase {

    @Autowired
    GameService gameService;
    @Autowired
    CardService cardService;

    @Test
    void theCardsPassedOnTheWayGoToTheBottom() {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true)
                .build());

        List<Integer> before = new ArrayList<>(game.getProjectsDeck().getCards());
        assertTrue(before.size() > 10, "the deck must be worth measuring");

        // A tag the FIRST card does not have, so the effect really passes over cards.
        int passedOver = 0;
        Tag tag = null;
        for (Tag candidate : Tag.values()) {
            boolean firstHas = cardService.getCard(before.get(0)).getTags().contains(candidate);
            long inDeck = before.stream().filter(id -> cardService.getCard(id).getTags().contains(candidate)).count();
            if (!firstHas && inDeck > 2) {
                tag = candidate;
                break;
            }
        }
        assertNotNull(tag, "the deck must contain a tag the top card does not carry");
        for (int i = 0; i < before.size(); i++) {
            if (cardService.getCard(before.get(i)).getTags().contains(tag)) {
                passedOver = i;
                break;
            }
        }
        assertTrue(passedOver > 0, "the chosen tag must sit below the top card");

        Integer taken = cardService.dealCardWithTag(tag, game);

        assertTrue(cardService.getCard(taken).getTags().contains(tag), "the dealt card must carry the requested tag");
        List<Integer> after = game.getProjectsDeck().getCards();
        assertEquals(before.size() - 1, after.size(),
                "a tagged draw removes exactly ONE card (the taken one): the passed cards must return to the deck");
        // The passed cards are the BOTTOM of the deck, in the order they were revealed.
        List<Integer> bottom = after.subList(after.size() - passedOver, after.size());
        assertEquals(before.subList(0, passedOver), bottom,
                "the passed cards must be at the bottom in reveal order, not gone");
    }
}
