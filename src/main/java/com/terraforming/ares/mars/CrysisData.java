package com.terraforming.ares.mars;

import com.terraforming.ares.model.CrisisDummyCard;
import com.terraforming.ares.model.Deck;
import com.terraforming.ares.model.DetrimentToken;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.util.*;

/**
 * Created by oleksii.nikitin
 * Creation date 03.03.2023
 */
@NoArgsConstructor
@Getter
@Setter
public class CrysisData {
    private Set<DetrimentToken> detrimentTokens;
    private Deck crysisCards;
    private Map<String, Integer> forbiddenPhases = new HashMap<>();

    private List<Integer> openedCards = new ArrayList<>();
    private Map<Integer, Integer> cardToTokensCount = new HashMap<>();
    private int crisisVp = 0;
    private List<CrisisDummyCard> usedDummyCards = new ArrayList<>();
    private List<CrisisDummyCard> currentDummyCards;
    private List<Integer> chosenDummyPhases;
    private boolean wonGame;
    private int easyModeTurnsLeft;
    private boolean easyMode;

    /** Deep copy: candidate/search projections run on {@code new MarsGame(game)} and must not share crysis state. */
    public CrysisData(CrysisData copy) {
        this.detrimentTokens = copy.detrimentTokens == null
                ? null : new HashSet<>(copy.detrimentTokens);
        this.crysisCards = copy.crysisCards == null ? null : new Deck(copy.crysisCards);
        this.forbiddenPhases = copy.forbiddenPhases == null ? null : new HashMap<>(copy.forbiddenPhases);
        this.openedCards = copy.openedCards == null ? null : new ArrayList<>(copy.openedCards);
        this.cardToTokensCount = copy.cardToTokensCount == null ? null : new HashMap<>(copy.cardToTokensCount);
        this.crisisVp = copy.crisisVp;
        this.usedDummyCards = copy.usedDummyCards == null ? null : new ArrayList<>(copy.usedDummyCards);
        this.currentDummyCards = copy.currentDummyCards == null ? null : new ArrayList<>(copy.currentDummyCards);
        this.chosenDummyPhases = copy.chosenDummyPhases == null ? null : new ArrayList<>(copy.chosenDummyPhases);
        this.wonGame = copy.wonGame;
        this.easyModeTurnsLeft = copy.easyModeTurnsLeft;
        this.easyMode = copy.easyMode;
    }
}
