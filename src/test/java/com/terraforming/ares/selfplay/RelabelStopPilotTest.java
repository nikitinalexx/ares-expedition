package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 21: paired STOP/ACT metadata, min/max turn range, force-use requirements and Row JSON contract. */
class RelabelStopPilotTest extends EngineTestBase {
    @Autowired GameService gameService;
    @Autowired RelabelGreedy relabel;

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private static Decision buildMenu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[269];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.BUILD_CARD, "p", new float[com.terraforming.ares.services.agent.ObservationBuilder.size()], candidates);
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static RelabelGreedy.ExploreCapture capture(int targetTurn, int forceId) {
        return new RelabelGreedy.ExploreCapture(DecisionType.BUILD_CARD, 1.0, 7L, () -> false, forceId,
                (d, g, p) -> true, targetTurn);
    }

    @Test
    void captureRecordsMetadataStopIndexAndDeployedChoiceAfterChoice() {
        MarsGame game = game();
        Player player = named(game, "A");
        Decision decision = buildMenu(10, 11, 65535);
        RelabelGreedy.ExploreCapture hook = capture(0, 65535);
        assertEquals(-1, hook.beforeChoice(decision, game, player));
        assertNotNull(hook.snapshot);
        assertEquals(3, hook.menuIds.length);
        assertEquals(2, hook.stopIndex);
        assertEquals(0, hook.seat);
        assertEquals(game.getTurns(), hook.turn);
        assertTrue(hook.menuFeatures.length == 3 && hook.menuFeatures[0].length == 269);
        hook.afterChoice(decision, game, player, 1);
        assertTrue(hook.afterSeen);
        assertEquals(1, hook.deployedChosenIndex);
        assertEquals(11, hook.deployedChosenId);
        // another decision object after capture must not overwrite the deployed choice
        hook.afterChoice(buildMenu(20, 21, 65535), game, player, 0);
        assertEquals(1, hook.deployedChosenIndex);
    }

    @Test
    void missingOrDuplicateStopAndBadFeaturesAreRejectedLoudly() {
        MarsGame game = game();
        Player player = named(game, "A");
        RelabelGreedy.ExploreCapture noStop = capture(0, 65535);
        assertThrows(IllegalStateException.class, () -> noStop.beforeChoice(buildMenu(10, 11), game, player));
        RelabelGreedy.ExploreCapture dupStop = capture(0, 65535);
        assertThrows(IllegalStateException.class, () -> dupStop.beforeChoice(buildMenu(10, 65535, 65535), game, player));
        Decision badWidth = new Decision(DecisionType.BUILD_CARD, "p", new float[com.terraforming.ares.services.agent.ObservationBuilder.size()],
                List.of(new Candidate(10, new float[3]), new Candidate(65535, new float[3])));
        RelabelGreedy.ExploreCapture width = capture(0, 65535);
        assertThrows(IllegalStateException.class, () -> width.beforeChoice(badWidth, game, player));
        float[] nan = new float[269];
        nan[0] = Float.NaN;
        Decision badFinite = new Decision(DecisionType.BUILD_CARD, "p", new float[com.terraforming.ares.services.agent.ObservationBuilder.size()],
                List.of(new Candidate(10, nan), new Candidate(65535, new float[269])));
        RelabelGreedy.ExploreCapture finite = capture(0, 65535);
        assertThrows(IllegalStateException.class, () -> finite.beforeChoice(badFinite, game, player));
    }

    @Test
    void turnRangeDrawIsDeterministicAndValidated() {
        for (int i = 0; i < 20; i++) {
            int t = RelabelGreedy.ExploreCapture.drawTargetTurn(1234L + i, 1, 20);
            assertTrue(t >= 1 && t <= 20);
            assertEquals(t, RelabelGreedy.ExploreCapture.drawTargetTurn(1234L + i, 1, 20));
        }
        assertEquals(8, RelabelGreedy.ExploreCapture.drawTargetTurn(99L, 8, 8));
        assertThrows(IllegalArgumentException.class,
                () -> RelabelGreedy.ExploreCapture.drawTargetTurn(1L, 0, 5));
        assertThrows(IllegalArgumentException.class,
                () -> RelabelGreedy.ExploreCapture.drawTargetTurn(1L, 5, 4));
        // an explicit target outside [min,max] window is not captured
        MarsGame game = game();
        Player player = named(game, "A");
        RelabelGreedy.ExploreCapture withMax = new RelabelGreedy.ExploreCapture(DecisionType.BUILD_CARD, 1.0, 7L,
                () -> false, 65535, (d, g, p) -> true, 0);
        // targetTurn=0 captures; maxTurn=0 legacy path has no upper bound
        assertEquals(-1, withMax.beforeChoice(buildMenu(10, 65535), game, player));
        assertNotNull(withMax.snapshot);
    }

    @Test
    void forceUseRequirementDetectsAnUnusedForce() {
        RelabelGreedy.Force unused = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 65535, "p", () -> false);
        assertThrows(IllegalStateException.class, () -> RelabelGreedy.requireForceUse(unused, "STOP", 7L, 0));
        MarsGame game = game();
        Player player = named(game, "A");
        RelabelGreedy.Force used = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 65535, player.getUuid(), () -> false);
        assertEquals(1, used.beforeChoice(buildMenu(10, 65535), game, player));
        assertEquals(1, used.uses);
        RelabelGreedy.requireForceUse(used, "STOP", 7L, 0);
        assertEquals(-1, used.beforeChoice(buildMenu(10, 65535), game, player));
        assertEquals(1, used.uses, "one-shot force cannot be used twice");
    }

    @Test
    void runValidatesArgumentsBeforeTouchingOutput() {
        Path out = Path.of("C:/ares/tmp/coplan21/should_not_exist_test.json");
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 0, DecisionType.BUILD_CARD, 1.0, 2, 1, 65535, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 1.0, 0, 1, 65535, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 0.0, 2, 1, 65535, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 1.0, 2, 1, 11, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 1.0, 2, 1, 65535, "any", 0L, 1, 0));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 1.0, 2, 1, 65535, "any", 0L, 0, 5));
    }

    @Test
    void rowJsonRoundTripCarriesAllMetadata() throws Exception {
        RelabelGreedy.Row row = new RelabelGreedy.Row(3910001L, 7, 0, 2,
                new int[]{10, 65535}, new float[][]{new float[269], new float[269]},
                0, 10, 1, new double[]{2.0, 3.0}, new double[]{1.0, 1.5}, new long[]{7L, 8L},
                3910001, "BUILD_CARD", 65535, -1, false, new float[1282], 2.5, 1.25);
        ObjectMapper mapper = new ObjectMapper();
        String text = mapper.writeValueAsString(row);
        JsonNode node = mapper.readTree(text);
        assertEquals(3910001L, node.get("positionKey").asLong());
        assertEquals(7, node.get("turn").asInt());
        assertEquals(0, node.get("seat").asInt());
        assertEquals(2, node.get("count").asInt());
        assertEquals(2, node.get("menuIds").size());
        assertEquals(2, node.get("menuFeatures").size());
        assertEquals(269, node.get("menuFeatures").get(0).size());
        assertEquals(0, node.get("deployedChosenIndex").asInt());
        assertEquals(10, node.get("deployedChosenId").asInt());
        assertEquals(1, node.get("stopIndex").asInt());
        assertEquals(2, node.get("stopWorlds").size());
        assertEquals(2, node.get("actWorlds").size());
        assertEquals(2, node.get("worldSeeds").size());
        assertEquals(1282, node.get("observation").size());
    }
}
