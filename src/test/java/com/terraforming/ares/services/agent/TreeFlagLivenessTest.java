package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.TestPropertySource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The champion of 2026-11-29 was first credited to a "depth-2 line tree"; the line turned out to be dead code:
 * `treeTurnChoice` returns -1 every decision and `search()` silently falls through to the flat PUCT (L279). A flag that
 * is a no-op must fail a test, not a 4 000-game measurement.
 */
@TestPropertySource(properties = {
        "ares.agent.search=oneply",
        "ares.agent.search.types=BUILD_CARD",
        "ares.agent.search.tree=BUILD_CARD",
        "ares.agent.search.tree.turn=true",
        "ares.agent.search.tree.depth=2",
        "ares.agent.search.tree.breadth=4",
        "ares.agent.search.tree.iterations=16",
        "ares.agent.search.rank=false",
        "ares.agent.valueModel=C:/ares/runs/value/v_cycle3_new_s1"
})
class TreeFlagLivenessTest extends EngineTestBase {

    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_new_s1");

    @Autowired
    GameService gameService;

    @Autowired
    OnePlySearch search;

    @Autowired
    SimulationProcessorService simulation;

    @Test
    void treeTurnChoiceIsNotDead() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT_R, PlayerDifficulty.AGENT_R))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        final Decision[] captured = new Decision[1];
        final MarsGame[] capturedGame = new MarsGame[1];
        final Player[] capturedPlayer = new Player[1];
        DecisionProbe.Hook hook = new DecisionProbe.Hook() {
            @Override
            public int beforeChoice(Decision decision, MarsGame current, Player player) {
                if (captured[0] == null && decision.type() == DecisionType.BUILD_CARD
                        && decision.candidates().size() > 1) {
                    captured[0] = decision;
                    capturedGame[0] = new MarsGame(current);
                    capturedPlayer[0] = capturedGame[0].getPlayerByUuid(player.getUuid());
                }
                return -1;
            }

            @Override
            public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
            }
        };
        DecisionProbe.Hook previous = DecisionProbe.set(hook);
        try {
            simulation.processSimulation(game);
        } finally {
            DecisionProbe.set(previous);
        }
        Assumptions.assumeTrue(captured[0] != null, "no BUILD_CARD decision in the game");
        int choice = search.treeTurnChoice(captured[0], capturedGame[0], capturedPlayer[0]);
        assertTrue(choice >= 0,
                "tree.turn returned " + choice + ": the depth-2 line is DEAD CODE and the flag is a silent no-op "
                        + "(L279). Either repair the line or remove the flag; do not credit it with a win.");
    }
}
