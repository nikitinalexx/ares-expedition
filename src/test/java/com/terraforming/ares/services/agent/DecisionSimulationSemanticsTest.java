package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * What every decision actually does to the state.
 * <p>
 * Each check is a fact of the ENGINE, read from its own processor, and the search's simulation
 * ({@link OnePlySearch#applyOn}) must reproduce it exactly. If it does not, the value is asked about a position the
 * game never reaches — which is how the line spent a day concluding that "cards do not pay" while the simulation was
 * throwing the card away without paying for it.
 */
class DecisionSimulationSemanticsTest extends EngineTestBase {

    private static final long SEED = 7L;

    @Autowired
    GameService gameService;

    @Autowired
    OnePlySearch search;

    private MarsGame newGame() {
        GameParameters parameters = GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT_R, PlayerDifficulty.AGENT_R))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true)
                .build();
        return gameService.createNewSimulation(parameters);
    }

    private static Player firstPlayer(MarsGame game) {
        return game.getPlayerUuidToPlayer().values().iterator().next();
    }

    /** Selling pays its price: 3 MC per card (SellCardsGenericTurnProcessor), and the card leaves the hand. */
    @Test
    void sellingPaysThreeMoneyAndRemovesTheCard() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        int before = me.getHand().getCards().size();
        int mc = me.getMc();
        assertTrue(before > 0, "a new game must deal an opening hand");

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerByUuid(me.getUuid());
        int card = simulated.getHand().getCards().get(0);

        assertTrue(search.applyOn(copy, simulated, card, DecisionType.SELL_CARDS, SEED));

        assertEquals(before - 1, simulated.getHand().getCards().size(), "the sold card must leave the hand");
        assertEquals(mc + 3, simulated.getMc(), "a sold card pays 3 MC");
    }

    /** The end-of-round sale is the same exchange: the card leaves, 3 MC arrive. */
    @Test
    void theEndOfRoundSalePaysThreeMoney() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        int mc = me.getMc();

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerByUuid(me.getUuid());
        int card = simulated.getHand().getCards().get(0);

        assertTrue(search.applyOn(copy, simulated, card, DecisionType.SELL_CARDS_LAST_ROUND, SEED));

        assertEquals(mc + 3, simulated.getMc(), "a card sold at the end of the round pays 3 MC");
    }

    /** The mulligan is a one-for-one swap with the deck: the hand keeps its size and no money moves. */
    @Test
    void theMulliganSwapsOneCardForOneAndCostsNothing() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        int before = me.getHand().getCards().size();
        int mc = me.getMc();

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerByUuid(me.getUuid());
        int card = simulated.getHand().getCards().get(0);

        assertTrue(search.applyOn(copy, simulated, card, DecisionType.MULLIGAN, SEED));

        assertEquals(before, simulated.getHand().getCards().size(), "the mulligan replaces the card, it does not shrink the hand");
        assertEquals(mc, simulated.getMc(), "the mulligan is free");
    }

    /** A discard (and a draft) removes the card and pays nothing. */
    @Test
    void discardingRemovesTheCardAndPaysNothing() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        int before = me.getHand().getCards().size();
        int mc = me.getMc();

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerByUuid(me.getUuid());
        int card = simulated.getHand().getCards().get(0);

        assertTrue(search.applyOn(copy, simulated, card, DecisionType.DISCARD_CARDS, SEED));

        assertEquals(before - 1, simulated.getHand().getCards().size());
        assertEquals(mc, simulated.getMc(), "a discard is not a sale");
    }

    /** UNMI trades 6 MC for one terraforming rating (UnmiRtTurnProcessor). */
    @Test
    void unmiPaysSixMoneyForOneTerraformingRating() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        me.setMc(20);
        int tr = me.getTerraformingRating();

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerUuidToPlayer().get(me.getUuid());

        assertTrue(search.applyOn(copy, simulated, 0, DecisionType.UNMI_RT, SEED));

        assertEquals(20 - 6, simulated.getMc(), "UNMI costs 6 MC");
        assertEquals(tr + 1, simulated.getTerraformingRating(), "UNMI gives one TR");
    }

    /** A standard project is applied with its full effect: 8 heat buy one terraforming rating. */
    @Test
    void raisingTheTemperatureSpendsEightHeatForOneTr() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        me.setHeat(8);
        int tr = me.getTerraformingRating();

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerUuidToPlayer().get(me.getUuid());

        assertTrue(search.applyOn(copy, simulated, StandardActionDecisions.INCREASE_TEMPERATURE,
                DecisionType.STANDARD_ACTION, SEED));

        assertEquals(0, simulated.getHeat(), "the temperature step spends 8 heat");
        assertEquals(tr + 1, simulated.getTerraformingRating(), "the temperature step gives one TR");
    }

    /** A phase candidate is applied to the state: the chosen phase is the one the candidate names. */
    @Test
    void pickingAPhaseSetsTheChosenPhase() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);

        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerUuidToPlayer().get(me.getUuid());

        assertTrue(search.applyOn(copy, simulated, 1, DecisionType.PICK_PHASE, SEED));
        assertEquals(Integer.valueOf(1), simulated.getChosenPhase(),
                "the afterstate of a phase pick must carry the picked phase");

        MarsGame second = new MarsGame(game);
        Player simulatedSecond = second.getPlayerUuidToPlayer().get(me.getUuid());
        assertTrue(search.applyOn(second, simulatedSecond, 2, DecisionType.PICK_PHASE, SEED));
        assertEquals(Integer.valueOf(2), simulatedSecond.getChosenPhase());
    }

    /** A type the simulation does not model must say so instead of silently returning an unchanged copy. */
    @Test
    void anUnknownDecisionIsNotSimulated() {
        MarsGame game = newGame();
        Player me = firstPlayer(game);
        MarsGame copy = new MarsGame(game);
        Player simulated = copy.getPlayerUuidToPlayer().get(me.getUuid());

        assertFalse(search.applyOn(copy, simulated, 0, DecisionType.AFTERSTATE, SEED),
                "AFTERSTATE is a training row, not an action; the simulation must refuse it");
    }
}
