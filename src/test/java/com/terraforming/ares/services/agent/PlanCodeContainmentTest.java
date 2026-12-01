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

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

/**
 * The 29/11 representation review named the four `plan:*` bits as the one defect that could overturn the card evidence:
 * they are a GENERATOR label (which exploration profile wrote the game), not a property of the position. A corpus
 * generated with `-Dares.agent.planRandom=true` carries the style in the state, so a card signal measured on it is
 * `the code caused the margin`, and a model trained on it can be handed a code at play time that flatters its own value.
 * <p>
 * This test pins the contract the corpora rely on: the code is OFF by default, a real game's code is 0, the public view
 * has no code, and the bits are the LAST four columns (the python pack audit `ml/action_coverage.py --plan` reads them by
 * position because the pack does not carry the names).
 */
class PlanCodeContainmentTest extends EngineTestBase {

    @Autowired
    GameService gameService;

    @Autowired
    ObservationBuilder observationBuilder;

    @Test
    void thePlanBitsAreTheLastFourColumns() {
        List<String> names = ObservationBuilder.names();
        assertEquals(ObservationBuilder.PLAN_SIZE, PlanCodes.BITS);
        for (int bit = 0; bit < PlanCodes.BITS; bit++) {
            assertEquals("plan:my_code_bit_" + bit, names.get(names.size() - PlanCodes.BITS + bit),
                    "the python pack audit reads the plan bits at the tail of the row; a reordering must update it");
        }
    }

    @Test
    void aGameWithoutPlanRandomHasAZeroCode() {
        assertFalse(PlanCodes.randomGeneration(),
                "a corpus run must opt IN to generator plan codes; if this is true by default every pack carries the style");
        assertFalse(PlanCodes.nudges(), "the nudges ride with the generation switch and must also be opt-in");
        MarsGame game = game();
        for (Player player : game.getPlayerUuidToPlayer().values()) {
            assertEquals(0, player.getPlanCode(), "no game may invent a code unless asked");
        }
    }

    @Test
    void theObservationCarriesNoCodeForAFreshGame() {
        MarsGame game = game();
        Player player = game.getPlayerUuidToPlayer().values().iterator().next();
        ObservationBuilder builder = observationBuilder;
        float[] observation = builder.build(game, player);
        assertEquals(ObservationBuilder.size(), observation.length);
        float[] tail = java.util.Arrays.copyOfRange(observation, observation.length - PlanCodes.BITS, observation.length);
        assertArrayEquals(new float[PlanCodes.BITS], tail,
                "the phase-1/5 value reads this row; a nonzero code here is a generator label, not a position");
    }

    @Test
    void thePublicViewHasNoCodeEither() {
        MarsGame game = game();
        Player me = game.getPlayerUuidToPlayer().values().iterator().next();
        ObservationBuilder builder = observationBuilder;
        float[] mine = builder.build(game, me);
        float[] theirs = builder.buildPublic(game, me);
        assertEquals(mine.length, theirs.length);
        for (int i = theirs.length - PlanCodes.BITS; i < theirs.length; i++) {
            assertEquals(0f, theirs[i], "the opponent's value must not see my code");
        }
    }

    @Test
    void theSecondModelSetCanCarryItsOwnCode() {
        // The plan rotation measures "our code c against the champion's code 0". `planCode` alone applies to EVERY
        // computer seat, so the champion would be forced to play our plan and the comparison would be confounded.
        System.setProperty("ares.agent.planCode", "5");
        System.setProperty("ares.agent.planCode2", "9");
        try {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE)
                    .dummyHand(true)
                    .build());
            int first = -1;
            int second = -1;
            for (Player player : game.getPlayerUuidToPlayer().values()) {
                if (player.getDifficulty() == PlayerDifficulty.AGENT_V2) {
                    second = player.getPlanCode();
                } else if (player.isComputer()) {
                    first = player.getPlanCode();
                }
            }
            assertEquals(5, first, "the ordinary seat keeps planCode");
            assertEquals(9, second, "the second model set plays its own plan, not ours");
        } finally {
            System.clearProperty("ares.agent.planCode");
            System.clearProperty("ares.agent.planCode2");
        }
    }

    @Test
    void withoutASecondCodeBothSeatsShareOne() {
        System.setProperty("ares.agent.planCode", "3");
        try {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE)
                    .dummyHand(true)
                    .build());
            for (Player player : game.getPlayerUuidToPlayer().values()) {
                if (player.isComputer()) {
                    assertEquals(3, player.getPlanCode(), "an unset planCode2 must not silently change the old contract");
                }
            }
        } finally {
            System.clearProperty("ares.agent.planCode");
        }
    }

    private MarsGame game() {
        List<String> names = new ArrayList<>(List.of("A", "B"));
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(names)
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE)
                .dummyHand(true)
                .build());
    }
}