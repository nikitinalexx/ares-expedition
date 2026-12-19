package com.terraforming.ares;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.turn.DiscardCardsTurn;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.ObservationBuilder;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The agent must never see a card it has not been shown. The owner's report (12/13) is the reason this exists: the opponent
 * "draws great cards more often" - so the vector and the projections are checked for the one thing a human cannot know, the
 * ORDER of the deck.
 * <p>
 * Two properties, both executable:
 * <ol>
 *   <li>The observation is INVARIANT to the order of every unseen pile. Permuting the projects deck, the corporations deck
 *       and the opponent's hand (the same multiset, another order) must not change one bit of the vector - for either seat.</li>
 *   <li>{@link Determinizer} really permutes those piles (so the search's projections cannot read the real next card) and
 *       leaves the MOVING player's own hand and the revealed oceans untouched.</li>
 * </ol>
 * The search's ranking path applies the determinizer before every candidate ({@code prepare}/{@code score} with
 * {@code ares.agent.search.determinize}, on in the served bundle); this test pins the two halves the vector cannot show.
 */
class DeckBlindnessTest extends EngineTestBase {

    @Autowired
    GameService gameService;
    @Autowired
    SimulationProcessorService simulation;
    @Autowired
    ObservationBuilder observationBuilder;

    private MarsGame gameAtSomeStep(int steps, PlayerDifficulty difficulty) {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(difficulty, difficulty))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true)
                .build());
        int[] counter = {0};
        simulation.processSimulation(game, current -> counter[0]++);
        return game;
    }

    private void permuteUnseen(MarsGame game, Player me) {
        // Reverse is the cheapest permutation that changes the order: if any feature reads a position in these piles, the
        // reversed pile puts a different card there.
        Collections.reverse(game.getProjectsDeck().getCards());
        if (game.getCorporationsDeck() != null) {
            Collections.reverse(game.getCorporationsDeck().getCards());
        }
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            if (!player.getUuid().equals(me.getUuid())) {
                Collections.reverse(player.getHand().getCards());
            }
        }
    }

    @Test
    void theObservationIsInvariantToTheOrderOfEveryUnseenPile() {
        for (PlayerDifficulty difficulty : List.of(PlayerDifficulty.RANDOM, PlayerDifficulty.SMART)) {
            MarsGame game = gameAtSomeStep(40, difficulty);
            for (Player me : game.getPlayerUuidToPlayer().values()) {
                float[] before = observationBuilder.build(game, me);
                permuteUnseen(game, me);
                float[] after = observationBuilder.build(game, me);
                assertEquals(before.length, after.length);
                for (int i = 0; i < before.length; i++) {
                    if (Float.floatToIntBits(before[i]) != Float.floatToIntBits(after[i])) {
                        throw new AssertionError("observation column " + i + " (" + ObservationBuilder.names().get(i)
                                + ") changed when only the ORDER of unseen piles changed: " + before[i] + " -> " + after[i]
                                + " - the vector can see the future");
                    }
                }
            }
        }
    }

    @Test
    void thePublicViewIsInvariantToMyOwnHandOrderToo() {
        MarsGame game = gameAtSomeStep(30, PlayerDifficulty.SMART);
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        Player me = players.get(0);
        Player other = players.get(1);
        float[] before = observationBuilder.buildPublic(game, other);
        Collections.reverse(me.getHand().getCards());
        Collections.reverse(other.getHand().getCards());
        float[] after = observationBuilder.buildPublic(game, other);
        for (int i = 0; i < before.length; i++) {
            assertEquals(Float.floatToIntBits(before[i]), Float.floatToIntBits(after[i]),
                    "public column " + i + " (" + ObservationBuilder.names().get(i) + ") follows a hand's order");
        }
    }

    @Test
    void theDeterminizerPermutesTheHiddenPilesAndKeepsMine() {
        MarsGame game = gameAtSomeStep(25, PlayerDifficulty.SMART);
        Player me = new ArrayList<>(game.getPlayerUuidToPlayer().values()).get(0);
        Player other = new ArrayList<>(game.getPlayerUuidToPlayer().values()).get(1);

        List<Integer> myHand = new ArrayList<>(me.getHand().getCards());
        List<Integer> hiddenProjects = new ArrayList<>(game.getProjectsDeck().getCards());
        hiddenProjects.addAll(other.getHand().getCards());
        Collections.sort(hiddenProjects);
        int hiddenSize = hiddenProjects.size();

        MarsGame copy = new MarsGame(game);
        Player copyMe = copy.getPlayerByUuid(me.getUuid());
        Player copyOther = copy.getPlayerByUuid(other.getUuid());
        Determinizer.shuffle(copy, me.getUuid(), 12345L);

        List<Integer> afterHidden = new ArrayList<>(copy.getProjectsDeck().getCards());
        afterHidden.addAll(copyOther.getHand().getCards());
        Collections.sort(afterHidden);
        assertEquals(hiddenProjects, afterHidden, "the determinizer changed WHICH cards are hidden, not their order");
        assertEquals(hiddenSize, afterHidden.size());
        assertEquals(myHand, copyMe.getHand().getCards(), "the determinizer must not touch the moving player's own hand");
        assertTrue(!new ArrayList<>(copy.getProjectsDeck().getCards()).equals(new ArrayList<>(game.getProjectsDeck().getCards()))
                        || !new ArrayList<>(copyOther.getHand().getCards()).equals(other.getHand().getCards()),
                "the determinizer did not change any order - the search would read the real next card");
    }

    @Test
    void determinizerPreservingPendingDiscardKeepsDraftedCardsInHand() {
        MarsGame game = gameAtSomeStep(25, PlayerDifficulty.SMART);
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        Player me = players.get(0);
        Player other = players.get(1);
        List<Integer> hand = new ArrayList<>(other.getHand().getCards());
        while (hand.size() < 2) {
            List<Integer> deck = game.getProjectsDeck().getCards();
            assertTrue(deck.size() >= 2, "fixture needs cards in the projects deck");
            int id = deck.remove(deck.size() - 1);
            other.getHand().addCards(List.of(id));
            hand.add(id);
        }
        List<Integer> drafted = new ArrayList<>(hand.subList(0, 2));
        other.addNextTurn(new DiscardCardsTurn(other.getUuid(), new ArrayList<>(drafted), drafted.size(),
                true, true, List.of()));
        List<Integer> beforeHidden = new ArrayList<>(game.getProjectsDeck().getCards());
        beforeHidden.addAll(hand);
        Collections.sort(beforeHidden);

        MarsGame copy = new MarsGame(game);
        Determinizer.shufflePreservingPendingDiscard(copy, me.getUuid(), 12345L);
        Player copyOther = copy.getPlayerByUuid(other.getUuid());
        assertTrue(copyOther.getHand().getCards().containsAll(drafted),
                "pending draft cards must stay in hand for DiscardCardsTurn validation");
        List<Integer> afterHidden = new ArrayList<>(copy.getProjectsDeck().getCards());
        afterHidden.addAll(copyOther.getHand().getCards());
        Collections.sort(afterHidden);
        assertEquals(beforeHidden, afterHidden, "the hidden card multiset must be unchanged");
    }
}
