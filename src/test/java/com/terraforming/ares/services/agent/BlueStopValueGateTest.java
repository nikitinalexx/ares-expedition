package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

/**
 * Round 31: fail-loud gating of the unvalidated live blue value-STOP override.
 * Default absent/false = rollback (policy decides STOP; VALUE ranks legal non-STOP actions); explicit true = historical
 * strict bestOfStop > bestCardScore gate scoped by treatedSeat/search.seat/treatPolicy; invalid values and dead
 * configurations fail loudly before any search/game; counters/report line are liveness-only.
 */
class BlueStopValueGateTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String FLAG = "ares.agent.search.blueStopValueGate";
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.rank", "ares.agent.search.symmetric", "ares.agent.search.junkGate",
            "ares.agent.search.junkMargin", "ares.agent.search.fullTypes", "ares.agent.search.tree",
            "ares.agent.search.seat", "ares.agent.search.treatPolicy", "ares.agent.search.pairs",
            "ares.agent.search.determinize", "ares.agent.search.determinizeSamples",
            "ares.agent.search.shuffle", "ares.agent.search.policyChoice",
            "ares.agent.search.mustBuild", "ares.agent.search.stopMargin",
            FLAG
    };

    @Autowired GameService gameService;
    @Autowired MarsContextProvider marsContextProvider;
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
        private final int index;

        FixedPolicy(int index) {
            super();
            this.index = index;
        }

        @Override
        public int choose(Decision decision, boolean strongAnswer) {
            return index;
        }
    }

    private OnePlySearch searchWith(NeuralPolicy policy) {
        return new OnePlySearch(observationBuilder, policy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, blueActionDecisions, handCardDecisions, aiTurnService, cardService,
                stateTransitionService, pickPhaseProcessor, pickCorporationProcessor, corporationDecisions,
                collectIncomeTurnProcessor, simulation, winPointsService, buildParamsService, actionHelper,
                cardResourceService, pickPhaseDecisions);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withFixed(int policyIndex, Map<String, String> extra, Body body) throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION,STANDARD_ACTION");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.symmetric", "true");
            System.setProperty("ares.agent.search.junkGate", "MULLIGAN");
            System.setProperty("ares.agent.search.junkMargin", "117");
            for (Map.Entry<String, String> entry : extra.entrySet()) {
                System.setProperty(entry.getKey(), entry.getValue());
            }
            body.run(searchWith(new FixedPolicy(policyIndex)));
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

    private OnePlySearch searchWithNoPolicy() {
        return searchWith(new FixedPolicy(0));
    }

    private static long counter(OnePlySearch search, String name) throws Exception {
        Field field = OnePlySearch.class.getDeclaredField(name);
        field.setAccessible(true);
        return ((AtomicLong) field.get(search)).get();
    }

    private static String reportText(OnePlySearch search) throws Exception {
        Method report = OnePlySearch.class.getDeclaredMethod("report");
        report.setAccessible(true);
        PrintStream old = System.out;
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(buffer, true, StandardCharsets.UTF_8));
            report.invoke(search);
        } finally {
            System.setOut(old);
        }
        return buffer.toString(StandardCharsets.UTF_8);
    }

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private MarsGame phaseThree() {
        ScopedRandom.push(new Random(5L));
        try {
            MarsGame game = game();
            game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
            for (Player player : game.getPlayerUuidToPlayer().values()) {
                while (player.getNextTurn() != null) {
                    player.removeNextTurn();
                }
                player.getBuilds().clear();
            }
            return game;
        } finally {
            ScopedRandom.pop(null);
        }
    }

    private static int choose(OnePlySearch search, Decision decision, MarsGame game, Player player) {
        ScopedRandom.push(new Random(1005L));
        try {
            return search.choose(decision, game, player);
        } finally {
            ScopedRandom.pop(null);
        }
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    /**
     * Deterministic legal blue menu fixture: the same seeding as the round-29 parity fixture but with the active-card scan
     * starting at id 161, which gives legal finite card scores and V preferring STOP over the best card (wouldStop true).
     */
    private Decision legalBlueMenu(MarsGame game, Player player) {
        player.setMc(40);
        player.setHeat(10);
        player.setPlants(10);
        for (int id = 161; id < 900 && player.getPlayed().size() < 8; id++) {
            Card card = cardService.getCard(id);
            if (card != null && card.isActiveCard() && card.getColor() != null
                    && card.getColor().name().equals("BLUE")) {
                player.getPlayed().addCard(id);
                if (card.getCollectableResource() != null) {
                    player.getCardResourcesCount().putIfAbsent(card.getClass(), 0);
                }
            }
        }
        return blueActionDecisions.build(game, player);
    }

    private static int stopIndex(Decision decision) {
        for (int i = 0; i < decision.candidates().size(); i++) {
            if (decision.candidates().get(i).id() == BlueActionDecisions.STOP) {
                return i;
            }
        }
        return -1;
    }

    private static int argMaxNonStop(Decision decision, float[] scores) {
        int best = -1;
        float score = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < decision.candidates().size(); i++) {
            if (decision.candidates().get(i).id() != BlueActionDecisions.STOP && scores[i] > score) {
                score = scores[i];
                best = i;
            }
        }
        return best;
    }

    // ---- strict parsing -----------------------------------------------------------------------------------------

    @Test
    void strictParserAcceptsOnlyAbsentExactLowercaseFalseAndTrue() {
        assertFalse(OnePlySearch.parseBlueStopValueGate(null), "absent property default must be rollback OFF");
        assertFalse(OnePlySearch.parseBlueStopValueGate("false"));
        assertFalse(OnePlySearch.parseBlueStopValueGate(" false "));
        assertTrue(OnePlySearch.parseBlueStopValueGate("true"));
        assertTrue(OnePlySearch.parseBlueStopValueGate(" true "));
        for (String bad : List.of("", " ", "yes", "on", "off", "1", "0", "TRUE", "FALSE", "True", "False",
                "blue", "true,false")) {
            IllegalStateException e = assertThrows(IllegalStateException.class,
                    () -> OnePlySearch.parseBlueStopValueGate(bad), "must reject invalid gate value: " + bad);
            assertTrue(e.getMessage().contains(FLAG), "error must name the property: " + e.getMessage());
        }
    }

    @Test
    void invalidGateValueFailsBeforeSearchOffEarlyReturn() {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "off");
        props.put(FLAG, "yes");
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            props.forEach(System::setProperty);
            IllegalStateException e = assertThrows(IllegalStateException.class, this::searchWithNoPolicy,
                    "invalid blueStopValueGate must fail even when search=off early-returns");
            assertTrue(e.getMessage().contains(FLAG), "error must name the property: " + e.getMessage());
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

    // ---- default OFF rollback vs explicit ON historical gate ----------------------------------------------------

    @Test
    void defaultOffReturnsValueBestLegalNonStopActionAndPublishesMatchedStopScore() throws Exception {
        withFixed(0, Map.of(), search -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            Decision decision = legalBlueMenu(game, player);
            int stopIdx = stopIndex(decision);
            assertTrue(stopIdx >= 0 && decision.candidates().size() >= 3, "fixture needs >=2 actions plus STOP");
            int chosen = choose(search, decision, game, player);
            float[] scores = SearchScores.peek(decision);
            assertNotNull(scores, "SearchScores published");
            assertEquals(decision.candidates().size(), scores.length);
            float matched = search.diagnosticMatchedStopScore(game, player, decision.observation());
            assertEquals(matched, scores[stopIdx], 0.0f, "matched-milli STOP score identity preserved");
            int bestAct = argMaxNonStop(decision, scores);
            float bestActScore = scores[bestAct];
            assertTrue(Float.isFinite(bestActScore), "fixture must have a legal finite card score");
            assertTrue(matched > bestActScore, "fixture premise: matched STOP strictly beats best card score");
            assertNotEquals(stopIdx, chosen, "default OFF must not return STOP when policy non-STOP and V prefers STOP");
            assertEquals(bestAct, chosen, "default OFF must return VALUE's best legal non-STOP candidate");
            assertNotEquals(0, chosen, "fixture must show VALUE pick differs from the policy index");
            assertEquals(0L, counter(search, "blueStopGateOnMenus"));
            assertEquals(0L, counter(search, "blueStopGateOnStops"));
            assertEquals(1L, counter(search, "blueStopGateOffMenus"));
            assertEquals(1L, counter(search, "blueStopGateOffWouldStops"));
        });
    }

    @Test
    void explicitTruePreservesHistoricalStrictStopOverride() throws Exception {
        withFixed(0, Map.of(FLAG, "true"), search -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            Decision decision = legalBlueMenu(game, player);
            int stopIdx = stopIndex(decision);
            int chosen = choose(search, decision, game, player);
            float[] scores = SearchScores.peek(decision);
            assertNotNull(scores);
            float matched = search.diagnosticMatchedStopScore(game, player, decision.observation());
            assertEquals(matched, scores[stopIdx], 0.0f);
            assertTrue(matched > scores[argMaxNonStop(decision, scores)], "fixture premise");
            assertEquals(stopIdx, chosen, "flag=true restores strict bestOfStop > bestCardScore override");
            assertEquals(1L, counter(search, "blueStopGateOnMenus"));
            assertEquals(1L, counter(search, "blueStopGateOnStops"));
            assertEquals(0L, counter(search, "blueStopGateOffMenus"));
            assertEquals(0L, counter(search, "blueStopGateOffWouldStops"));
        });
    }

    @Test
    void policyStopWinsInBothModesUnderZeroWorldStyleConfig() throws Exception {
        for (String value : List.of("false", "true")) {
            withFixed(8, Map.of(FLAG, value), search -> {
                MarsGame game = phaseThree();
                Player player = named(game, "A");
                Decision decision = legalBlueMenu(game, player);
                int stopIdx = stopIndex(decision);
                assertEquals(8, stopIdx, "fixture STOP index");
                int chosen = choose(search, decision, game, player);
                assertEquals(stopIdx, chosen, "policy STOP wins under gate=" + value);
                if ("true".equals(value)) {
                    assertEquals(1L, counter(search, "blueStopGateOnMenus"));
                    assertEquals(1L, counter(search, "blueStopGateOnStops"));
                    assertEquals(0L, counter(search, "blueStopGateOffMenus"));
                } else {
                    assertEquals(0L, counter(search, "blueStopGateOnMenus"));
                    assertEquals(1L, counter(search, "blueStopGateOffMenus"));
                    assertEquals(1L, counter(search, "blueStopGateOffWouldStops"));
                }
            });
        }
    }

    @Test
    void standardActionStopGateIsUnchangedByBlueGate() throws Exception {
        withFixed(1, Map.of(FLAG, "true"), search -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            Decision fake = new Decision(DecisionType.STANDARD_ACTION, player.getUuid(),
                    new float[ObservationBuilder.size()],
                    List.of(new Candidate(StandardActionDecisions.STOP, new float[20]),
                            new Candidate(StandardActionDecisions.SP_OCEAN, new float[20])));
            // POLICY returns index 1 (non-STOP action); STOP id 0 is the standard-action stopId: with no legal scored
            // action the normal rank path returns the policy index; the blue gate counters must stay zero.
            int chosen = choose(search, fake, game, player);
            assertEquals(1, chosen, "blue gate must not touch STANDARD_ACTION STOP_ID=0 path");
            assertEquals(0L, counter(search, "blueStopGateOnMenus"));
            assertEquals(0L, counter(search, "blueStopGateOffMenus"));
        });
    }

    @Test
    void refreshAlignedStopScoreIsFiniteDeterministicAndReadOnly() throws Exception {
        withFixed(0, Map.of(), search -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            Decision decision = legalBlueMenu(game, player);
            assertTrue(decision.candidates().size() >= 3, "fixture blue menu");
            float[] before = observationBuilder.build(game, player);
            float first = search.diagnosticRefreshAlignedStopScore(game, player);
            float second = search.diagnosticRefreshAlignedStopScore(game, player);
            assertTrue(Float.isFinite(first), "refresh-aligned STOP score must be finite");
            assertEquals(first, second, 0.0f, "refresh-aligned STOP score must be deterministic");
            assertArrayEquals(before, observationBuilder.build(game, player), 0.0f,
                    "diagnostic refresh-aligned STOP score must not mutate the input game");
        });
    }

    // ---- one-seat scoping ---------------------------------------------------------------------------------------

    private void assertOneSeatScope(String treatedName, String mode, Map<String, String> extra) throws Exception {
        withFixed(0, extra, search -> {
            MarsGame gameA = phaseThree();
            Player a = named(gameA, "A");
            a.setDifficulty(PlayerDifficulty.AGENT);
            Decision menuA = legalBlueMenu(gameA, a);
            MarsGame gameB = phaseThree();
            Player b = named(gameB, "B");
            b.setDifficulty(PlayerDifficulty.AGENT_V2);
            Decision menuB = legalBlueMenu(gameB, b);
            int stopA = stopIndex(menuA);
            int stopB = stopIndex(menuB);

            int chosenA = choose(search, menuA, gameA, a);
            int chosenB = choose(search, menuB, gameB, b);

            if ("AGENT".equals(treatedName)) {
                assertEquals(stopA, chosenA, "treated A seat must return STOP when V prefers it");
                assertNotEquals(stopB, chosenB, "untreated B seat must not return STOP when policy non-STOP");
            } else {
                assertEquals(stopB, chosenB, "treated B seat must return STOP when V prefers it");
                assertNotEquals(stopA, chosenA, "untreated A seat must not return STOP when policy non-STOP");
            }
            assertEquals(1L, counter(search, "blueStopGateOnMenus"), "one treated menu in " + mode);
            assertEquals(1L, counter(search, "blueStopGateOnStops"), "one treated STOP in " + mode);
            assertEquals(1L, counter(search, "blueStopGateOffMenus"), "one untreated menu in " + mode);
            assertEquals(1L, counter(search, "blueStopGateOffWouldStops"), "one untreated would-stop in " + mode);

            String report = reportText(search);
            String expected = String.format(Locale.ROOT,
                    "[BLUE-STOP-GATE] onMenus=1 onStops=1 offMenus=1 offWouldStops=1");
            assertTrue(List.of(report.split("\\R")).contains(expected),
                    "report must print exact counters line: " + report);
        });
    }

    private static void deleteEmptyDirs(Path... dirs) {
        for (Path dir : dirs) {
            try {
                Files.deleteIfExists(dir);
            } catch (Exception ignored) {
                // best-effort cleanup of our own test-only directories
            }
        }
    }

    @Test
    void oneSeatScopeByTreatPolicyForwardAndReverse() throws Exception {
        Path root = Path.of("C:/ares/tmp/coplan31/tests/blue_stop_value_gate");
        Path policyA = root.resolve("modelsA/policy");
        Path policyB = root.resolve("modelsB/policy");
        Files.createDirectories(policyA);
        Files.createDirectories(policyB);
        try {
            Map<String, String> forward = Map.of(
                    FLAG, "true",
                    "ares.agent.models", policyA.toString().replace('\\', '/'),
                    "ares.agent.models2", policyB.toString().replace('\\', '/'),
                    "ares.agent.search.treatPolicy", policyA.toString().replace('\\', '/'));
            assertOneSeatScope("AGENT", "treatPolicy forward", forward);

            Map<String, String> reverse = Map.of(
                    FLAG, "true",
                    "ares.agent.models", policyA.toString().replace('\\', '/'),
                    "ares.agent.models2", policyB.toString().replace('\\', '/'),
                    "ares.agent.search.treatPolicy", policyB.toString().replace('\\', '/'));
            assertOneSeatScope("AGENT_V2", "treatPolicy reverse", reverse);
        } finally {
            deleteEmptyDirs(policyA, policyB, root.resolve("modelsA"), root.resolve("modelsB"), root);
        }
    }

    @Test
    void oneSeatScopeBySearchSeatDifficulty() throws Exception {
        assertOneSeatScope("AGENT", "search.seat=AGENT",
                Map.of(FLAG, "true", "ares.agent.search.seat", "AGENT"));
        assertOneSeatScope("AGENT_V2", "search.seat=AGENT_V2",
                Map.of(FLAG, "true", "ares.agent.search.seat", "AGENT_V2"));
    }

    @Test
    void stopOnlyCountOneMenuIsNotCountedInGateCounters() throws Exception {
        withFixed(0, Map.of(FLAG, "true"), search -> {
            MarsGame game = phaseThree();
            Player player = named(game, "A");
            List<Candidate> candidates = List.of(new Candidate(BlueActionDecisions.STOP,
                    new float[BlueActionDecisions.CANDIDATE_FEATURES]));
            Decision stopOnly = new Decision(DecisionType.PERFORM_BLUE_ACTION, player.getUuid(),
                    new float[ObservationBuilder.size()], candidates);
            int chosen = choose(search, stopOnly, game, player);
            assertEquals(0, chosen, "single STOP-only menu still returns STOP");
            assertEquals(0L, counter(search, "blueStopGateOnMenus"));
            assertEquals(0L, counter(search, "blueStopGateOnStops"));
            assertEquals(0L, counter(search, "blueStopGateOffMenus"));
            assertEquals(0L, counter(search, "blueStopGateOffWouldStops"));
            assertFalse(reportText(search).contains("[BLUE-STOP-GATE]"),
                    "no blue gate line when no count>=2 STOP-bearing menu was seen");
        });
    }

    // ---- dead configurations fail loudly -----------------------------------------------------------------------

    private void assertGateDead(Map<String, String> overrides) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put(FLAG, "true");
        props.putAll(overrides);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION,STANDARD_ACTION");
            props.forEach(System::setProperty);
            IllegalStateException e = assertThrows(IllegalStateException.class, this::searchWithNoPolicy,
                    "dead blueStopValueGate=true config must fail loudly: " + overrides);
            assertTrue(e.getMessage().contains(FLAG), "error must name the flag: " + e.getMessage());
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
    void deadGateConfigurationsFailLoudly() {
        assertGateDead(Map.of("ares.agent.search", "off"));
        assertGateDead(Map.of("ares.agent.search.types", "STANDARD_ACTION"));
        assertGateDead(Map.of("ares.agent.search.rank", "false"));
        assertGateDead(Map.of("ares.agent.search.fullTypes", "PERFORM_BLUE_ACTION"));
        assertGateDead(Map.of("ares.agent.search.tree", "PERFORM_BLUE_ACTION"));
        assertGateDead(Map.of("ares.agent.search.policyChoice", "PERFORM_BLUE_ACTION"));
        assertGateDead(Map.of("ares.agent.search.seat", "NOT_A_DIFFICULTY"));
        assertGateDead(Map.of("ares.agent.search.treatPolicy", "C:/ares/tmp/coplan31/tests/unknown/policy"));
        assertGateDead(Map.of("ares.agent.valueModel", ""));
    }

    @Test
    void flagFalseDoesNotTriggerGateDeadChecks() {
        for (Map<String, String> overrides : List.of(
                Map.of("ares.agent.search", "off"),
                Map.of("ares.agent.search.rank", "false"),
                Map.of("ares.agent.search.fullTypes", "PERFORM_BLUE_ACTION"))) {
            Map<String, String> props = new LinkedHashMap<>(overrides);
            props.put(FLAG, "false");
            Map<String, String> before = new LinkedHashMap<>();
            for (String name : PROPS) {
                before.put(name, System.getProperty(name));
                System.clearProperty(name);
            }
            try {
                System.setProperty("ares.agent.search", "oneply");
                System.setProperty("ares.agent.valueModel", MODEL.toString());
                System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION,STANDARD_ACTION");
                props.forEach(System::setProperty);
                assertDoesNotThrow(this::searchWithNoPolicy,
                        "gate=false must be rollback and not trip the new dead checks: " + overrides);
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
    }
}
