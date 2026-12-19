package com.terraforming.ares.services.agent;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.parameters.Ocean;
import com.terraforming.ares.model.turn.DiscardCardsTurn;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/**
 * Hidden-information determinization: shuffle the cards the moving player cannot see (the opponent's hand and
 * corporations, both decks) over all slots that hold them. The observable position is untouched, so a rollout started
 * from a determinized copy is a legal sample of "what the hidden part might be".
 * <p>
 * Two uses: the one-ply search samples it to make candidate comparisons fair (common random numbers per decision), and the
 * rollout audits sample it to get independent noise for out-of-sample evaluation - a candidate selected on one
 * determinization is evaluated on another, which is what removes the winner's curse of picking the best of several noisy
 * rollouts.
 */
public final class Determinizer {

    private Determinizer() {
    }

    public static void shuffle(MarsGame game, String myUuid, long seed) {
        shuffle(game, myUuid, seed, false);
    }

    /**
     * Determinization for game continuations (rollout audits): keep the cards referenced by a pending draft/discard
     * turn of the opponent in their hand, because {@code TurnService.discardCards} verifies that the revealed draft
     * cards are still in hand; shuffling them into the projects deck produced an illegal replay state
     * ("Can't discard cards that you don't have", RolloutImprovement DRAFT_CARDS crash 19/12). All other hidden
     * project cards are still shuffled, and for positions without a pending reveal this is identical to {@link #shuffle}.
     */
    public static void shufflePreservingPendingDiscard(MarsGame game, String myUuid, long seed) {
        shuffle(game, myUuid, seed, true);
    }

    private static void shuffle(MarsGame game, String myUuid, long seed, boolean preservePendingDiscard) {
        Player me = game.getPlayerByUuid(myUuid);
        if (me == null) {
            return;
        }
        Player other = null;
        for (Player candidate : game.getPlayerUuidToPlayer().values()) {
            if (!candidate.getUuid().equals(me.getUuid())) {
                other = candidate;
                break;
            }
        }
        if (other == null) {
            return;
        }
        // Two pools, one per CARD KIND: the project cards (the opponent's hand + the projects deck) and the corporations
        // (the opponent's offers + the corporations deck). Cards of one kind are exchangeable among the slots of that kind;
        // cards of different kinds are not, and mixing them produced illegal positions - a project card sitting in the
        // "offered corporations" slot, which any rollout that then asks that seat for a corporation dies on
        // ("Corporation <a project> applies an on-built effect to itself, but the legal inputs are not described").
        List<List<Integer>> projects = new ArrayList<>();
        projects.add(other.getHand().getCards());
        projects.add(game.getProjectsDeck().getCards());
        List<Integer> protectedCards = new ArrayList<>();
        if (preservePendingDiscard && other.getNextTurn() instanceof DiscardCardsTurn pending
                && pending.isOnlyFromSelectedCards() && pending.getCards() != null) {
            for (Integer id : pending.getCards()) {
                if (id != null && other.getHand().getCards().remove(Integer.valueOf(id))) {
                    protectedCards.add(id);
                }
            }
        }
        List<List<Integer>> corporations = new ArrayList<>();
        corporations.add(other.getCorporations().getCards());
        if (game.getCorporationsDeck() != null) {
            corporations.add(game.getCorporationsDeck().getCards());
        }
        shuffleWithinKind(projects, seed);
        if (!protectedCards.isEmpty()) {
            other.getHand().addCards(protectedCards);
        }
        shuffleWithinKind(corporations, seed + 1);
        shuffleOceans(game, seed + 2);
    }

    /**
     * The third kind of hidden information: an unrevealed ocean spot's reward (cards / MC / plants) is face down. The
     * search applies a placement to a copy, so without this it reads the reward of every candidate spot and picks the
     * best one - exactly the peek that {@code -Dares.agent.search.determinize} removed for the card deck (owner,
     * 26/11). Revealed spots keep their reward: that part the player has already seen.
     */
    private static void shuffleOceans(MarsGame game, long seed) {
        if (game.getPlanet() == null || game.getPlanet().getOceans() == null) {
            return;
        }
        List<Ocean> hidden = new ArrayList<>();
        for (Ocean ocean : game.getPlanet().getOceans()) {
            if (!ocean.isRevealed()) {
                hidden.add(ocean);
            }
        }
        if (hidden.size() < 2) {
            return;
        }
        List<int[]> rewards = new ArrayList<>(hidden.size());
        for (Ocean ocean : hidden) {
            rewards.add(new int[]{ocean.getCards(), ocean.getMc(), ocean.getPlants()});
        }
        Random random = new Random(seed);
        for (int i = rewards.size() - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int[] tmp = rewards.get(i);
            rewards.set(i, rewards.get(j));
            rewards.set(j, tmp);
        }
        for (int i = 0; i < hidden.size(); i++) {
            int[] reward = rewards.get(i);
            hidden.get(i).setReward(reward[0], reward[1], reward[2]);
        }
    }

    /** Shuffles the cards of one kind across the slots of that kind, keeping every slot's size. */
    private static void shuffleWithinKind(List<List<Integer>> slots, long seed) {
        int total = 0;
        for (List<Integer> slot : slots) {
            total += slot.size();
        }
        if (total < 2) {
            return;
        }
        List<Integer> pool = new ArrayList<>(total);
        for (List<Integer> slot : slots) {
            pool.addAll(slot);
        }
        Collections.shuffle(pool, new Random(seed));
        int offset = 0;
        for (List<Integer> slot : slots) {
            int size = slot.size();
            slot.clear();
            slot.addAll(pool.subList(offset, offset + size));
            offset += size;
        }
    }
}
