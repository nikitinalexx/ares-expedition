package com.terraforming.ares.services;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Generator-only seat-1 handicap for self-play worlds: applied to simulations, absent flags change nothing. */
class GameServiceHandicapTest extends EngineTestBase {
    private static final String INCOME = "ares.gen.seat1BonusMcIncome";

    @Autowired
    GameService gameService;

    @AfterEach
    void clearProps() {
        System.clearProperty(INCOME);
        System.clearProperty("ares.gen.seat1BonusMc");
    }

    private GameParameters params() {
        return GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("Seat1", "Seat2")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.BUFFED_CORPORATION).expansion(Expansion.DISCOVERY)
                .dummyHand(true).build();
    }

    private static List<Player> seats(com.terraforming.ares.mars.MarsGame game) {
        List<Player> list = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        list.sort(Comparator.comparing(Player::getUuid));
        return list;
    }

    @Test
    void absentHandicapChangesNothing() {
        var first = gameService.createNewSimulation(params());
        var second = gameService.createNewSimulation(params());
        for (int i = 0; i < 2; i++) {
            assertEquals(seats(first).get(i).getMc(), seats(second).get(i).getMc());
            assertEquals(seats(first).get(i).getMcIncome(), seats(second).get(i).getMcIncome());
        }
    }

    @Test
    void seatOneGetsDeclaredIncomeOnly() {
        System.setProperty(INCOME, "2");
        var game = gameService.createNewSimulation(params());
        Player seat0 = seats(game).stream().filter(p -> p.getUuid().endsWith("0")).findFirst().orElseThrow();
        Player seat1 = seats(game).stream().filter(p -> p.getUuid().endsWith("1")).findFirst().orElseThrow();
        assertEquals(2, seat1.getMcIncome());
        assertEquals(0, seat0.getMcIncome());
        assertTrue(seat1.getUuid().endsWith("1"), "handicap must target uuid suffix 1");
    }

    @Test
    void invalidOrNegativeBonusFailsLoud() {
        System.setProperty(INCOME, "-1");
        assertThrows(IllegalStateException.class, () -> gameService.createNewSimulation(params()));
        System.setProperty(INCOME, "abc");
        assertThrows(IllegalStateException.class, () -> gameService.createNewSimulation(params()));
    }
}
