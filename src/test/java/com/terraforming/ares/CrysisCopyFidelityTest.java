package com.terraforming.ares;

import com.terraforming.ares.mars.CrysisData;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.CrisisDummyCard;
import com.terraforming.ares.model.DetrimentToken;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Workstream B copy-fidelity audit (L1554): the engine copy constructor must preserve and deep-copy the crysis
 * state too. Before the fix {@code new MarsGame(crysisGame)} left {@code crysisData == null}, so the copy reported
 * {@code isCrysis() == false} and - because the crysis planet starts with all globals maxed - reported
 * {@code gameEndCondition() == true} on every search candidate, while also skipping every crysis card effect.
 */
class CrysisCopyFidelityTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @Test
    void crysisCopyPreservesIsCrysisAndDeepCopiesCrysisData() {
        // Crisis cards are solo-only (crysis cards playerCount()==1), like the crisis mode in the engine.
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A")))
                .computers(List.of(PlayerDifficulty.RANDOM))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.CRYSIS)
                .dummyHand(true).build());
        assertTrue(game.isCrysis(), "fixture must be a crysis game");
        CrysisData original = game.getCrysisData();
        original.setDetrimentTokens(new HashSet<>(Set.of(DetrimentToken.OXYGEN_RED)));
        original.setCurrentDummyCards(new ArrayList<>(List.of(CrisisDummyCard.SOLO_3_4)));
        original.setChosenDummyPhases(new ArrayList<>(List.of(1, 2)));
        original.getOpenedCards().add(42);
        original.getCardToTokensCount().put(42, 2);
        original.getForbiddenPhases().put("playerA", 3);
        original.setCrisisVp(4);
        original.setWonGame(false);
        original.setEasyModeTurnsLeft(2);
        original.setEasyMode(true);
        int originalCrysisDeckSize = original.getCrysisCards().size();
        int originalProjectsDeckSize = game.getProjectsDeck().size();

        MarsGame copy = new MarsGame(game);
        assertTrue(copy.isCrysis(), "a copy of a crysis game must stay a crysis game");
        assertFalse(copy.gameEndCondition(), "a crysis game never ends via the base gameEndCondition");
        CrysisData copied = copy.getCrysisData();
        assertNotSame(original, copied, "crysis data must not be shared with the original");
        assertEquals(original.getDetrimentTokens(), copied.getDetrimentTokens());
        assertEquals(original.getCrysisCards().getCards(), copied.getCrysisCards().getCards());
        assertEquals(original.getForbiddenPhases(), copied.getForbiddenPhases());
        assertEquals(original.getOpenedCards(), copied.getOpenedCards());
        assertEquals(original.getCardToTokensCount(), copied.getCardToTokensCount());
        assertEquals(original.getUsedDummyCards(), copied.getUsedDummyCards());
        assertEquals(original.getCurrentDummyCards(), copied.getCurrentDummyCards());
        assertEquals(original.getChosenDummyPhases(), copied.getChosenDummyPhases());
        assertEquals(original.getCrisisVp(), copied.getCrisisVp());
        assertEquals(original.getEasyModeTurnsLeft(), copied.getEasyModeTurnsLeft());
        assertEquals(original.isEasyMode(), copied.isEasyMode());
        assertEquals(original.isWonGame(), copied.isWonGame());

        // Mutating the copy's nested collections and decks must not touch the original.
        copied.getOpenedCards().add(99);
        copied.getCardToTokensCount().put(99, 5);
        copied.getForbiddenPhases().put("playerB", 4);
        copied.getDetrimentTokens().add(DetrimentToken.TEMPERATURE_RED);
        copied.getCurrentDummyCards().add(CrisisDummyCard.SOLO_4_2);
        copied.getChosenDummyPhases().add(5);
        copied.getUsedDummyCards().add(CrisisDummyCard.SOLO_4_1);
        copied.getCrysisCards().addCard(9999);
        assertEquals(original.getOpenedCards(), new ArrayList<>(List.of(42)));
        assertEquals(original.getCardToTokensCount().get(99), null);
        assertFalse(original.getForbiddenPhases().containsKey("playerB"));
        assertFalse(original.getDetrimentTokens().contains(DetrimentToken.TEMPERATURE_RED));
        assertEquals(original.getCurrentDummyCards(), new ArrayList<>(List.of(CrisisDummyCard.SOLO_3_4)));
        assertEquals(original.getChosenDummyPhases(), new ArrayList<>(List.of(1, 2)));
        assertTrue(original.getUsedDummyCards().isEmpty());
        assertEquals(originalCrysisDeckSize, original.getCrysisCards().size());
        assertEquals(originalProjectsDeckSize, game.getProjectsDeck().size());
    }
}
