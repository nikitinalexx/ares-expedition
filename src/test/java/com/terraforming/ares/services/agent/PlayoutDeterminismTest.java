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

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The acceptance the critic set for the next PhaseGap run: with the playout RNG pinned, the same candidate at the same
 * seed must price EXACTLY the same, not merely on average. This is the leaf the PICK_PHASE tree actually consumes (a
 * round playout), so a non-zero control here means the instrument is still unpaired.
 */
@TestPropertySource(properties = {
        "ares.agent.search=oneply",
        "ares.agent.search.types=PICK_PHASE",
        "ares.agent.search.phasePlayout=true",
        "ares.agent.search.rank=false",
        "ares.agent.valueModel=C:/ares/runs/value/v_cycle3_synth_1256",
        "ares.agent.valueModel.phase=D:/ares/bundles/2026-11-27_five_it1/models/phase"
})
class PlayoutDeterminismTest extends EngineTestBase {

    private static final Path VALUE = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final Path PHASE = Path.of("D:/ares/bundles/2026-11-27_five_it1/models/phase");

    @Autowired GameService gameService;
    @Autowired SimulationProcessorService simulation;
    @Autowired OnePlySearch search;

    @Test
    void theSameCandidateAtTheSameSeedIsPricedExactlyTheSame() {
        Assumptions.assumeTrue(Files.isDirectory(VALUE) && Files.isDirectory(PHASE),
                "the local value and phase critics are needed for this instrument check");

        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());

        final Decision[] captured = new Decision[1];
        final MarsGame[] capturedGame = new MarsGame[1];
        final Player[] capturedPlayer = new Player[1];
        DecisionProbe.Hook hook = new DecisionProbe.Hook() {
            @Override
            public int beforeChoice(Decision decision, MarsGame current, Player player) {
                if (captured[0] == null && decision.type() == DecisionType.PICK_PHASE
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
        Assumptions.assumeTrue(captured[0] != null, "no PICK_PHASE decision in the game");

        int id = captured[0].candidates().get(0).id();
        double first = search.evaluateCandidate(new MarsGame(capturedGame[0]), capturedPlayer[0],
                id, DecisionType.PICK_PHASE, 20261129L);
        double second = search.evaluateCandidate(new MarsGame(capturedGame[0]), capturedPlayer[0],
                id, DecisionType.PICK_PHASE, 20261129L);
        assertTrue(Double.isFinite(first), "the round playout must produce a finite value");
        assertEquals(first, second, 0.0,
                "the round playout must be deterministic at a fixed seed; a difference is the unpinned RNG, which "
                        + "makes the same-action control noise");
    }
}
