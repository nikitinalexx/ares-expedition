package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.Tag;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A tagged draw (ProcessingPlant, BuffedEcoline, BuffedMiningGuild) DISCARDS every card it passes - the owner's rule
 * (13/12), pinned here because a well-meaning "fix" would return them and change the composition of every later refill.
 * <p>
 * The deck is not a queue that must account for every card: when it runs short, `CardService.dealCards` merges a NEW deck
 * (`MarsGame.mergeDeck`) built from the unused cards - the ones not in the deck, not on the tables and not in the hands. Both
 * halves are asserted: the discard shrinks the deck by the whole reveal, and a refill never re-issues a card that is on a
 * table or in a hand. A DYNAMIC card counts as the requested tag (the engine's wildcard), so the assertions accept it.
 */
class TaggedDrawDiscardsThePassedCardsTest extends EngineTestBase {

    @Autowired
    GameService gameService;
    @Autowired
    CardService cardService;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true)
                .build());
    }

    private boolean matches(Tag tag, int cardId) {
        if (tag == null) {
            return false;
        }
        Set<Tag> tags = new HashSet<>(cardService.getCard(cardId).getTags());
        return tags.contains(tag) || tags.contains(Tag.DYNAMIC);
    }

    @Test
    void thePassedCardsAreDiscardedAndTheDeckShrinksByTheWholeReveal() {
        MarsGame game = game();
        List<Integer> before = new ArrayList<>(game.getProjectsDeck().getCards());
        assertTrue(before.size() > 10, "the deck must be worth measuring");

        Tag tag = null;
        int passedOver = -1;
        for (Tag candidate : Tag.values()) {
            if (candidate == Tag.DYNAMIC) {
                continue;
            }
            long inDeck = before.stream().filter(id -> cardService.getCard(id).getTags().contains(candidate)).count();
            if (inDeck > 2 && !matches(candidate, before.get(0))) {
                Tag chosen = candidate;
                int index = 0;
                while (index < before.size() && !matches(chosen, before.get(index))) {
                    index++;
                }
                if (index > 0 && index < before.size()) {
                    tag = chosen;
                    passedOver = index;
                    break;
                }
            }
        }
        assertNotNull(tag, "the deck must contain a tag the top card does not carry");
        assertTrue(passedOver > 0, "the chosen tag must sit below the top card");

        Integer taken = cardService.dealCardWithTag(tag, game);

        assertTrue(matches(tag, taken), "the dealt card must carry the requested tag (or be a DYNAMIC wildcard)");
        List<Integer> after = game.getProjectsDeck().getCards();
        assertEquals(before.size() - passedOver - 1, after.size(),
                "the passed cards are DISCARDED by rule (owner, 13/12): the deck shrinks by the reveal plus the taken card");
        for (int i = 0; i < passedOver; i++) {
            assertTrue(!after.contains(before.get(i)), "a card passed on the way must not be back in the deck");
        }
    }

    @Test
    void aRefillNeverReissuesACardThatIsOnATableOrInAHand() {
        MarsGame game = game();
        // Give the players some cards so the exclusion has something to exclude, then refill from the full deck.
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            player.getHand().addCard(cardService.dealCards(game, 1).get(0));
        }
        Set<Integer> held = new HashSet<>();
        game.getPlayerUuidToPlayer().values().forEach(player -> {
            held.addAll(player.getHand().getCards());
            held.addAll(player.getPlayed().getCards());
        });
        assertTrue(!held.isEmpty(), "the hands must hold cards for this test to mean anything");

        game.mergeDeck(cardService.createProjectsDeck(game.getExpansions()));

        List<Integer> refilled = game.getProjectsDeck().getCards();
        assertEquals(refilled.size(), new HashSet<>(refilled).size(), "a refill must not contain a card twice");
        Set<Integer> overlap = new HashSet<>(refilled);
        overlap.retainAll(held);
        assertTrue(overlap.isEmpty(), "a refill re-issued cards already in a hand or on a table: " + overlap);
    }
}
