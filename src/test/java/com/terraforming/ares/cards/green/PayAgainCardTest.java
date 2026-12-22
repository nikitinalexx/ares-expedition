package com.terraforming.ares.cards.green;

import com.terraforming.ares.model.Player;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** Phase-4 double-produce must repeat a card's production income (DiversifiedInterests produced 1 plant). */
class PayAgainCardTest {

    @Test
    void diversifiedInterestsPaysItsPlantIncomeAgain() {
        DiversifiedInterests card = new DiversifiedInterests(128);
        Player player = Player.builder().plants(0).build();
        card.payAgain(null, null, player);
        assertEquals(1, player.getPlants(), "payAgain must repeat the 1-plant production income");
    }
}
