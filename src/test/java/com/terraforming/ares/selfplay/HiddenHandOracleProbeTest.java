package com.terraforming.ares.selfplay;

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

/**
 * L948: the hidden-hand oracle must couple uniform and oracle worlds on the same shuffled unseen pool P. Restoring the
 * true hand removes its cards from P; the remaining deck keeps P's order and is never re-shuffled with a new RNG.
 */
class HiddenHandOracleProbeTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @Test
    void oracleRestorePreservesUniformPermutationOrderAndOnlyReplacesTheHand() {
        MarsGame original = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE)
                .dummyHand(true).build());
        Player origA = original.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals("A")).findFirst().orElseThrow();
        Player origB = original.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals("B")).findFirst().orElseThrow();
        origB.getHand().getCards().clear();
        origB.getHand().getCards().addAll(List.of(1, 2, 3));

        MarsGame prepared = new MarsGame(original);
        Player prepB = prepared.getPlayerByUuid(origB.getUuid());
        // Uniform deferred sample P = [4,1,5 | 2,6,3,7,8,9]; true hand [1,2,3] removes its cards from P.
        prepB.getHand().getCards().clear();
        prepB.getHand().getCards().addAll(List.of(4, 1, 5));
        prepared.getProjectsDeck().getCards().clear();
        prepared.getProjectsDeck().getCards().addAll(List.of(2, 6, 3, 7, 8, 9));

        HiddenHandOracleProbe.oracleRestoreTrueHand(original, prepared, origB.getUuid(), 12345L);

        assertEquals(List.of(1, 2, 3), new ArrayList<>(prepB.getHand().getCards()),
                "oracle must restore the true opponent hand");
        assertEquals(List.of(4, 5, 6, 7, 8, 9), new ArrayList<>(prepared.getProjectsDeck().getCards()),
                "oracle deck must keep the uniform pool order P with true-hand cards removed (no extra shuffle)");
        assertEquals(List.of(1, 2, 3), new ArrayList<>(origB.getHand().getCards()),
                "oracle restore must not mutate the original game");
    }
}
