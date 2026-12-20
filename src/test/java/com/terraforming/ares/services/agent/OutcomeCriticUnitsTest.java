package com.terraforming.ares.services.agent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.IOException;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Audit L903/L906: target-aware search utilities. Margin critics stay on the existing margin/20 scale; outcome
 * critics are trained with BCE and must produce bounded probability advantages for players, terminal states, playout
 * leaves and the displayed win probability. A mixed-target ensemble or an outcome critic in non-symmetric raw-logit
 * mode is refused at construction.
 */
class OutcomeCriticUnitsTest extends EngineTestBase {
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.valueModel.leaf", "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
            "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2",
            "ares.agent.valueModel.types", "ares.agent.valueModel.display",
            "ares.agent.search.types", "ares.agent.search.symmetric", "ares.agent.search.rank",
            "ares.agent.search.junkGate", "ares.agent.search.batch", "ares.agent.search.types2"
    };

    @Autowired GameService gameService;
    @Autowired SimulationProcessorService simulation;
    @Autowired WinPointsService winPointsService;
    @Autowired CardService cardService;
    @Autowired ObservationBuilder observationBuilder;
    @Autowired BuildInputDecisions buildInputDecisions;
    @Autowired BuildPaymentDecisions buildPaymentDecisions;
    @Autowired BlueInputDecisions blueInputDecisions;
    @Autowired BlueActionDecisions blueActionDecisions;
    @Autowired HandCardDecisions handCardDecisions;
    @Autowired AiTurnService aiTurnService;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired PickCorporationProcessor pickCorporationProcessor;
    @Autowired CorporationDecisions corporationDecisions;
    @Autowired CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    @Autowired AiCardBuildParamsService buildParamsService;
    @Autowired AiCardActionHelper actionHelper;
    @Autowired CardResourceService cardResourceService;
    @Autowired PickPhaseDecisions pickPhaseDecisions;

    private static final class FixedPolicy extends NeuralPolicy {
        FixedPolicy() {
            super();
        }

        @Override
        public int choose(Decision decision, boolean strongAnswer) {
            return 0;
        }
    }

    private OnePlySearch search() {
        return new OnePlySearch(observationBuilder, new FixedPolicy(), buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, blueActionDecisions, handCardDecisions, aiTurnService, cardService,
                stateTransitionService, pickPhaseProcessor, pickCorporationProcessor, corporationDecisions,
                collectIncomeTurnProcessor, simulation, winPointsService, buildParamsService, actionHelper,
                cardResourceService, pickPhaseDecisions);
    }

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals(name)).findFirst().orElseThrow();
    }

    /** Offered Helion/Credicor do not draw cards on founding, so the empty-queue hand-size assertion is deterministic. */
    private static void fixNonDrawingCorporations(MarsGame game) {
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            p.getCorporations().getCards().clear();
            p.getCorporations().addCards(List.of(10000, 10007));
        }
    }

    /** Writes a value_mlp in the trainer's export format; target null writes a legacy model without target metadata. */
    private static Path writeModel(Path directory, String target, long seed) throws IOException {
        int obs = ObservationBuilder.size();
        int h1 = 4;
        int h2 = 3;
        Random random = new Random(seed);
        ByteBuffer buffer = ByteBuffer.allocate(4 * (2 * obs + h1 * obs + h1 + h2 * h1 + h2 + h2 + 1))
                .order(ByteOrder.LITTLE_ENDIAN);
        for (int i = 0; i < obs; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 2f);
        }
        for (int i = 0; i < obs; i++) {
            buffer.putFloat(0.2f + random.nextFloat() * 2f);
        }
        for (int i = 0; i < h1 * obs; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 0.2f);
        }
        for (int i = 0; i < h1; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        }
        for (int i = 0; i < h2 * h1; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 0.2f);
        }
        for (int i = 0; i < h2; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        }
        for (int i = 0; i < h2; i++) {
            buffer.putFloat((random.nextFloat() - 0.5f) * 0.2f);
        }
        buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        byte[] weights = buffer.array();
        ObjectMapper mapper = new ObjectMapper();
        ObjectNode meta = mapper.createObjectNode();
        meta.put("kind", "value_mlp");
        meta.put("version", 1);
        meta.put("obsSize", obs);
        ArrayNode hidden = meta.putArray("hidden");
        hidden.add(h1);
        hidden.add(h2);
        meta.put("clip", 40.0);
        if (target != null) {
            meta.put("target", target);
        }
        meta.put("weightsCount", weights.length / 4);
        meta.put("weightsSha256", sha256(weights));
        meta.put("observationHash", "outcome-units-test");
        Files.createDirectories(directory);
        Files.write(directory.resolve("weights.bin"), weights);
        mapper.writerWithDefaultPrettyPrinter().writeValue(directory.resolve("model.json").toFile(), meta);
        return directory;
    }

    private static String sha256(byte[] bytes) {
        try {
            return java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withProps(String valueSpec, boolean symmetric, Body body) throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", valueSpec);
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.symmetric", Boolean.toString(symmetric));
            body.run(search());
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, before.get(name));
                }
            }
        }
    }

    @Test
    void outcomeCriticUsesBoundedProbabilityAdvantageEverywhere(@TempDir Path temp) throws Exception {
        Path outcomeDir = writeModel(temp.resolve("outcome"), "outcome", 11L);
        MlpValueModel outcome = MlpValueModel.load(outcomeDir);
        withProps(outcomeDir.toString(), true, search -> {
            Method terminal = OnePlySearch.class.getDeclaredMethod("terminalUtility", float.class);
            terminal.setAccessible(true);
            assertEquals(0.5f, (Float) terminal.invoke(search, 20f), 1e-6f, "terminal win is +0.5 probability advantage");
            assertEquals(-0.5f, (Float) terminal.invoke(search, -20f), 1e-6f, "terminal loss is -0.5");
            assertEquals(0f, (Float) terminal.invoke(search, 0f), 1e-6f, "terminal draw is 0");

            float[] mine = new float[ObservationBuilder.size()];
            float[] opponent = new float[ObservationBuilder.size()];
            mine[0] = 1.5f;
            opponent[1] = -0.75f;
            Method symmetric = OnePlySearch.class.getDeclaredMethod("symmetricScore", float[].class, float[].class);
            symmetric.setAccessible(true);
            float actual = (Float) symmetric.invoke(search, mine, opponent);
            float expected = (sigmoid(outcome.logit(mine)) - sigmoid(outcome.logit(opponent))) * 0.5f;
            assertEquals(expected, actual, 1e-5f);
            assertTrue(actual >= -0.5f && actual <= 0.5f, "outcome symmetric advantage is bounded to [-0.5, 0.5]");

            Method terminalValue = OnePlySearch.class.getDeclaredMethod("terminalValue", MarsGame.class, Player.class, long.class);
            terminalValue.setAccessible(true);
            MarsGame game = game();
            Player a = named(game, "A");
            Player b = named(game, "B");
            a.setTerraformingRating(25);
            b.setTerraformingRating(5);
            assertEquals(0.5f, (Float) terminalValue.invoke(search, game, a, 4242L), 1e-6f,
                    "terminalValue must use outcome units for an outcome critic, not margin/20=1.0");

            float[] observation = observationBuilder.build(game, a);
            float raw = outcome.logit(observation);
            assertEquals(sigmoid(raw), search.winProbability(game, a), 1e-5f,
                    "an outcome critic is already log-odds; the UI probability must not apply the margin calibration");
        });
    }

    @Test
    void marginCriticKeepsMarginUnits(@TempDir Path temp) throws Exception {
        Path legacyDir = writeModel(temp.resolve("legacy"), null, 21L);
        MlpValueModel legacy = MlpValueModel.load(legacyDir);
        assertEquals("margin", legacy.target(), "legacy model.json without target defaults to margin");
        withProps(legacyDir.toString(), true, search -> {
            Method terminal = OnePlySearch.class.getDeclaredMethod("terminalUtility", float.class);
            terminal.setAccessible(true);
            assertEquals(1.0f, (Float) terminal.invoke(search, 20f), 1e-6f, "margin terminal remains margin/20");
            assertEquals(-1.0f, (Float) terminal.invoke(search, -20f), 1e-6f);
            float[] mine = new float[ObservationBuilder.size()];
            float[] opponent = new float[ObservationBuilder.size()];
            mine[0] = 1.5f;
            opponent[1] = -0.75f;
            Method symmetric = OnePlySearch.class.getDeclaredMethod("symmetricScore", float[].class, float[].class);
            symmetric.setAccessible(true);
            float actual = (Float) symmetric.invoke(search, mine, opponent);
            float expected = (legacy.logit(mine) - legacy.logit(opponent)) * 0.5f;
            assertEquals(expected, actual, 1e-5f);
        });
    }

    @Test
    void perSeatTypesOverrideStrongSeatOnly(@TempDir Path temp) throws Exception {
        Path marginDir = writeModel(temp.resolve("margin"), "margin", 52L);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", marginDir.toString());
            System.setProperty("ares.agent.search.types", "BUILD_CARD");
            System.setProperty("ares.agent.search.types2", "PICK_PHASE");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.symmetric", "true");
            OnePlySearch search = search();
            MarsGame mixed = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player weak = mixed.getPlayerUuidToPlayer().values().stream()
                    .filter(p -> p.getDifficulty() == PlayerDifficulty.AGENT).findFirst().orElseThrow();
            Player strong = mixed.getPlayerUuidToPlayer().values().stream()
                    .filter(p -> p.getDifficulty() == PlayerDifficulty.AGENT_V2).findFirst().orElseThrow();
            assertTrue(search.typesForSeat(weak).contains(DecisionType.BUILD_CARD));
            assertFalse(search.typesForSeat(weak).contains(DecisionType.PICK_PHASE));
            assertTrue(search.typesForSeat(strong).contains(DecisionType.PICK_PHASE));
            assertFalse(search.typesForSeat(strong).contains(DecisionType.BUILD_CARD));
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, before.get(name));
                }
            }
        }
    }

    @Test
    void mixedTargetEnsembleIsRefused(@TempDir Path temp) throws Exception {
        Path outcomeDir = writeModel(temp.resolve("outcome"), "outcome", 31L);
        Path marginDir = writeModel(temp.resolve("margin"), "margin", 32L);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", outcomeDir + "," + marginDir);
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            System.setProperty("ares.agent.search.symmetric", "true");
            IllegalStateException error = assertThrows(IllegalStateException.class, this::search);
            assertTrue(error.getMessage().contains("mixed critic targets"), error.getMessage());
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, before.get(name));
                }
            }
        }
    }

    @Test
    void outcomeCriticRequiresSymmetricUnits(@TempDir Path temp) throws Exception {
        Path outcomeDir = writeModel(temp.resolve("outcome"), "outcome", 41L);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", outcomeDir.toString());
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            System.setProperty("ares.agent.search.symmetric", "false");
            IllegalStateException error = assertThrows(IllegalStateException.class, this::search);
            assertTrue(error.getMessage().contains("symmetric=true"), error.getMessage());
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, before.get(name));
                }
            }
        }
    }

    @Test
    void mulliganStopBaselineAppliesQueuedDiscardsAndOfferedCorporations(@TempDir Path temp) throws Exception {
        Path marginDir = writeModel(temp.resolve("margin"), "margin", 51L);
        withProps(marginDir.toString(), true, search -> {
            Method stopGame = OnePlySearch.class.getDeclaredMethod("mulliganStopGame", MarsGame.class, Player.class);
            stopGame.setAccessible(true);
            java.lang.reflect.Field drawsField = OnePlySearch.class.getDeclaredField("mulliganDraws");
            drawsField.setAccessible(true);
            @SuppressWarnings("unchecked")
            java.lang.ThreadLocal<List<Integer>> draws = (java.lang.ThreadLocal<List<Integer>>) drawsField.get(search);

            // First decision: empty queue still founds the offered corporations for the stop baseline.
            MarsGame first = game();
            fixNonDrawingCorporations(first);
            Player firstMe = named(first, "A");
            int firstSize = firstMe.getHand().getCards().size();
            search.mulliganContext(List.of());
            draws.set(List.of());
            MarsGame firstStop = (MarsGame) stopGame.invoke(search, first, firstMe);
            Player firstStopMe = firstStop.getPlayerByUuid(firstMe.getUuid());
            assertEquals(firstSize, firstStopMe.getHand().getCards().size(), "stop must not change an empty-queue hand");
            org.junit.jupiter.api.Assertions.assertNotNull(firstStopMe.getSelectedCorporationCard(),
                    "stop baseline must found an offered corporation (otherwise every discard looks free)");
            org.junit.jupiter.api.Assertions.assertNotNull(
                    firstStop.getPlayerUuidToPlayer().values().stream()
                            .filter(p -> !p.getUuid().equals(firstMe.getUuid())).findFirst().orElseThrow()
                            .getSelectedCorporationCard(),
                    "the other seat also needs its corporation for a playable baseline");

            // After queued discards: stop removes the queued card, adds the sampled replacement, and founds a corporation.
            MarsGame game = game();
            fixNonDrawingCorporations(game);
            Player me = named(game, "A");
            List<Integer> hand = new ArrayList<>(me.getHand().getCards());
            int queuedCard = hand.get(0);
            int replacement = game.getProjectsDeck().getCards().stream()
                    .filter(id -> !hand.contains(id)).findFirst().orElseThrow();
            long queuedBefore = hand.stream().filter(id -> id == queuedCard).count();
            search.mulliganContext(List.of(queuedCard));
            draws.set(List.of(replacement));
            MarsGame stop = (MarsGame) stopGame.invoke(search, game, me);
            Player stopMe = stop.getPlayerByUuid(me.getUuid());
            List<Integer> stopHand = stopMe.getHand().getCards();
            assertEquals(hand.size(), stopHand.size(), "one discard is replaced by one draw");
            assertEquals(queuedBefore - 1, stopHand.stream().filter(id -> id == queuedCard).count(),
                    "the queued discard leaves the stop hand");
            assertTrue(stopHand.contains(replacement), "the sampled replacement must enter the stop hand");
            org.junit.jupiter.api.Assertions.assertNotNull(stopMe.getSelectedCorporationCard());
        });
    }

    private static float sigmoid(float logit) {
        return (float) (1.0 / (1.0 + Math.exp(-logit)));
    }
}
