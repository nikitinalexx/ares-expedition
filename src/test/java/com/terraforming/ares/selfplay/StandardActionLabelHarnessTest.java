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
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.StandardActionDecisions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 22: STANDARD_ACTION label harness (STOP id 0, width 20, paired forced arms, rejection counters, Row JSON). */
class StandardActionLabelHarnessTest extends EngineTestBase {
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

    private static Decision standardMenu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[20];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.STANDARD_ACTION, "p", new float[ObservationBuilder.size()], candidates);
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static RelabelGreedy.ExploreCapture capture(int targetTurn, int forceId) {
        return new RelabelGreedy.ExploreCapture(DecisionType.STANDARD_ACTION, 1.0, 7L, () -> false, forceId,
                (d, g, p) -> true, targetTurn);
    }

    @Test
    void captureRecordsStandardActionMetadataStopZeroAndDeployedChoice() {
        MarsGame game = game();
        Player player = named(game, "A");
        Decision decision = standardMenu(2, 3, StandardActionDecisions.STOP);
        RelabelGreedy.ExploreCapture hook = capture(0, 0);
        assertEquals(-1, hook.beforeChoice(decision, game, player));
        assertNotNull(hook.snapshot);
        assertEquals(3, hook.menuIds.length);
        assertEquals(2, hook.stopIndex);
        assertEquals(0, hook.chosenId, "label target chosenId is the type STOP id 0, never random");
        assertEquals(0, hook.seat);
        assertEquals(20, hook.menuFeatures[0].length);
        assertEquals(ObservationBuilder.size(), hook.decision.observation().length);
        hook.afterChoice(decision, game, player, 0);
        assertTrue(hook.afterSeen);
        assertEquals(0, hook.deployedChosenIndex);
        assertEquals(2, hook.deployedChosenId);
        // a different decision object after capture must not overwrite the deployed choice
        hook.afterChoice(standardMenu(4, 0), game, player, 1);
        assertEquals(2, hook.deployedChosenId);
    }

    @Test
    void standardActionMenuValidationIsLoud() {
        MarsGame game = game();
        Player player = named(game, "A");
        assertThrows(IllegalStateException.class,
                () -> capture(0, 0).beforeChoice(standardMenu(2, 3), game, player));
        assertThrows(IllegalStateException.class,
                () -> capture(0, 0).beforeChoice(standardMenu(2, 0, 0), game, player));
        Decision badWidth = new Decision(DecisionType.STANDARD_ACTION, "p", new float[ObservationBuilder.size()],
                List.of(new Candidate(2, new float[3]), new Candidate(0, new float[3])));
        assertThrows(IllegalStateException.class, () -> capture(0, 0).beforeChoice(badWidth, game, player));
        float[] nan = new float[20];
        nan[0] = Float.NaN;
        Decision badFinite = new Decision(DecisionType.STANDARD_ACTION, "p", new float[ObservationBuilder.size()],
                List.of(new Candidate(2, nan), new Candidate(0, new float[20])));
        assertThrows(IllegalStateException.class, () -> capture(0, 0).beforeChoice(badFinite, game, player));
        Decision badObs = new Decision(DecisionType.STANDARD_ACTION, "p", new float[ObservationBuilder.size() - 1],
                List.of(new Candidate(2, new float[20]), new Candidate(0, new float[20])));
        assertThrows(IllegalStateException.class, () -> capture(0, 0).beforeChoice(badObs, game, player));
        assertThrows(IllegalArgumentException.class,
                () -> capture(0, 1).beforeChoice(standardMenu(2, 0), game, player));
        assertEquals(65535, RelabelGreedy.labelStopId(DecisionType.BUILD_CARD));
        assertEquals(0, RelabelGreedy.labelStopId(DecisionType.STANDARD_ACTION));
        assertNull(RelabelGreedy.labelStopId(DecisionType.PICK_PHASE));
        assertEquals(269, RelabelGreedy.labelWidth(DecisionType.BUILD_CARD));
        assertEquals(20, RelabelGreedy.labelWidth(DecisionType.STANDARD_ACTION));
        assertEquals(-1, RelabelGreedy.labelWidth(DecisionType.PICK_PHASE));
    }

    @Test
    void nonStandardTypeForceDoesNotFireOnStandardActionMenu() {
        MarsGame game = game();
        Player player = named(game, "A");
        Decision decision = standardMenu(2, 3, 0);
        RelabelGreedy.Force wrongType = new RelabelGreedy.Force(DecisionType.BUILD_CARD, 65535, player.getUuid(), () -> false);
        assertEquals(-1, wrongType.beforeChoice(decision, game, player));
        assertFalse(wrongType.used);
    }

    @Test
    void deployedStopIsRejectedAndCountedWhileMissingOrInvalidChoiceIsLoud() {
        MarsGame game = game();
        Player player = named(game, "A");
        Decision decision = standardMenu(2, 0);
        RelabelGreedy.ExploreCapture stopHook = capture(0, 0);
        stopHook.beforeChoice(decision, game, player);
        stopHook.afterChoice(decision, game, player, 1); // deployed STOP 0
        RelabelGreedy.Counters counters = new RelabelGreedy.Counters();
        assertEquals(1, RelabelGreedy.checkDeployedChoice(stopHook, 0, 11L, counters));
        assertEquals(1, counters.rejectedDeployedStopEvents.get());

        RelabelGreedy.ExploreCapture missing = capture(0, 0);
        missing.beforeChoice(decision, game, player);
        RelabelGreedy.Counters missingCounters = new RelabelGreedy.Counters();
        assertThrows(IllegalStateException.class,
                () -> RelabelGreedy.checkDeployedChoice(missing, 0, 12L, missingCounters));
        assertEquals(1, missingCounters.missingAfterChoiceErrors.get());

        RelabelGreedy.ExploreCapture invalid = capture(0, 0);
        invalid.beforeChoice(decision, game, player);
        invalid.afterSeen = true;
        invalid.deployedChosenIndex = 0;
        invalid.deployedChosenId = 99;
        invalid.menuIds = new int[]{2, 0};
        RelabelGreedy.Counters invalidCounters = new RelabelGreedy.Counters();
        assertThrows(IllegalStateException.class,
                () -> RelabelGreedy.checkDeployedChoice(invalid, 0, 13L, invalidCounters));
        assertEquals(1, invalidCounters.invalidChoiceErrors.get());
    }

    @Test
    void forcePinsStopZeroAndDeployedActBySameMenuId() {
        MarsGame game = game();
        Player player = named(game, "A");
        Decision decision = standardMenu(2, 3, 0);
        RelabelGreedy.Force stop = new RelabelGreedy.Force(DecisionType.STANDARD_ACTION, 0, player.getUuid(), () -> false);
        assertEquals(2, stop.beforeChoice(decision, game, player));
        RelabelGreedy.requireForceUse(stop, "STOP", 7L, 0);
        assertEquals(-1, stop.beforeChoice(decision, game, player), "one-shot force");
        assertEquals(1, stop.uses);
        RelabelGreedy.Force act = new RelabelGreedy.Force(DecisionType.STANDARD_ACTION, 2, player.getUuid(), () -> false);
        assertEquals(0, act.beforeChoice(decision, game, player));
        RelabelGreedy.requireForceUse(act, "ACT", 7L, 0);
        RelabelGreedy.Force unused = new RelabelGreedy.Force(DecisionType.STANDARD_ACTION, 0, player.getUuid(), () -> false);
        assertThrows(IllegalStateException.class, () -> RelabelGreedy.requireForceUse(unused, "ACT", 7L, 0));
    }

    @Test
    void runValidatesExplicitForceIdPerLabelType() {
        Path out = Path.of("C:/ares/tmp/coplan22/should_not_exist_advlabel_unit.json");
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.STANDARD_ACTION, 1.0, 2, 1, 1, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.STANDARD_ACTION, 1.0, 2, 1, 65535, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.BUILD_CARD, 1.0, 2, 1, 0, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.PICK_PHASE, 1.0, 2, 1, 0, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.STANDARD_ACTION, 1.0, 2, 0, 0, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.STANDARD_ACTION, 1.0, 0, 1, 0, "any"));
        assertThrows(IllegalArgumentException.class,
                () -> relabel.run(out, 1, DecisionType.STANDARD_ACTION, 0.0, 2, 1, 0, "bad", 0L, 0, 0));
    }

    @Test
    void labelSummaryLineHasExactFieldsAndZeroAndNonzeroCounters() {
        RelabelGreedy.Counters zero = new RelabelGreedy.Counters();
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        PrintStream old = System.out;
        try {
            System.setOut(new PrintStream(buffer, true, StandardCharsets.UTF_8));
            RelabelGreedy.printLabelSummary(DecisionType.STANDARD_ACTION, 240, 240, zero);
        } finally {
            System.setOut(old);
        }
        String line = buffer.toString(StandardCharsets.UTF_8).trim();
        assertEquals("[ADV-LABEL] type=STANDARD_ACTION rows=240 requested=240 rejectedDeployedStop=0 "
                + "rejectedDeployedStopEvents=0 rejectedDeployedStopPositions=0 noCaptureRetries=0 "
                + "missingAfterChoiceErrors=0 invalidChoiceErrors=0 forceUseFailures=0", line);
        zero.rejectedDeployedStopEvents.incrementAndGet();
        zero.rejectedDeployedStopPositions.incrementAndGet();
        zero.noCaptureRetries.incrementAndGet();
        zero.forceUseFailures.incrementAndGet();
        assertTrue(RelabelGreedy.printLabelSummaryString(DecisionType.STANDARD_ACTION, 10, 12, zero)
                .contains("rejectedDeployedStop=1 rejectedDeployedStopEvents=1 rejectedDeployedStopPositions=1 "
                        + "noCaptureRetries=1 missingAfterChoiceErrors=0 invalidChoiceErrors=0 forceUseFailures=1"));
    }

    @Test
    void rowJsonRoundTripCarriesStandardActionLegacyAndNewFields() throws Exception {
        RelabelGreedy.Row row = new RelabelGreedy.Row(4120001L, 9, 1, 3,
                new int[]{2, 5, 0}, new float[][]{new float[20], new float[20], new float[20]},
                0, 2, 2, new double[]{2.0, 1.0}, new double[]{1.0, 1.0}, new long[]{7L, 8L},
                (int) 4120001L, "STANDARD_ACTION", 0, -1, false, new float[1282], 1.5, 1.0);
        ObjectMapper mapper = new ObjectMapper();
        JsonNode node = mapper.readTree(mapper.writeValueAsString(row));
        assertEquals(4120001L, node.get("positionKey").asLong());
        assertEquals(4120001, node.get("position").asInt());
        assertEquals("STANDARD_ACTION", node.get("type").asText());
        assertEquals(0, node.get("chosen").asInt());
        assertEquals(-1, node.get("forcedBuild").asInt());
        assertFalse(node.get("forcedBuiltGreen").asBoolean());
        assertEquals(3, node.get("count").asInt());
        assertEquals(3, node.get("menuIds").size());
        assertEquals(20, node.get("menuFeatures").get(0).size());
        assertEquals(2, node.get("stopIndex").asInt());
        assertEquals(0, node.get("deployedChosenIndex").asInt());
        assertEquals(2, node.get("deployedChosenId").asInt());
        assertEquals(2, node.get("stopWorlds").size());
        assertEquals(2, node.get("actWorlds").size());
        assertEquals(2, node.get("worldSeeds").size());
        assertEquals(1282, node.get("observation").size());
    }
}
