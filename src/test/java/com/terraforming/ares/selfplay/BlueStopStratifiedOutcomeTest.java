package com.terraforming.ares.selfplay;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BlueInputDecisions;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.agent.SearchScores;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 30 STOP-stratified instrument tests: pre-Spring/duplicate refusal, hook timing, reservoir, Force ids. */
class BlueStopStratifiedOutcomeTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.pairs", "ares.agent.search.symmetric", "ares.agent.search.phasePlayout",
            "ares.agent.search.rank", "ares.agent.search.determinize", "ares.agent.search.junkGate",
            "ares.agent.search.fullTypes", "ares.agent.search.policyChoice", "ares.agent.search.stopMargin",
            "ares.agent.search.mustBuild"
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

    private MarsGame game() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    private static void setTurns(MarsGame game, int turns) throws Exception {
        Field field = MarsGame.class.getDeclaredField("turns");
        field.setAccessible(true);
        field.setInt(game, turns);
    }

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> name.equals(p.getName())).findFirst().orElseThrow();
    }

    private static Decision menu(DecisionType type, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[type == DecisionType.PERFORM_BLUE_ACTION
                    ? BlueActionDecisions.CANDIDATE_FEATURES : 20];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(type, "u", new float[ObservationBuilder.size()], candidates);
    }

    private static Decision blueMenu(int... ids) {
        return menu(DecisionType.PERFORM_BLUE_ACTION, ids);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withSearch(NeuralPolicy policy, Body body) throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION");
            System.setProperty("ares.agent.search.rank", "true");
            System.setProperty("ares.agent.search.symmetric", "true");
            System.setProperty("ares.agent.search.junkGate", "MULLIGAN");
            body.run(searchWith(policy));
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
    void preSpringArgsAndDuplicateRefusalAndMinTurnLock() throws Exception {
        Path dir = Files.createTempDirectory("bluestopoutcome2_test");
        Path fresh = dir.resolve("fresh.json");
        Path existing = dir.resolve("existing.json");
        Files.writeString(existing, "precious");
        try {
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", existing.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertEquals("precious", Files.readString(existing));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "0", "--maxTurn", "0",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "19",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "0",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1", "--mode", "bluestopoutcome2"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.parse(new String[]{
                    "--mode", "decprofile", "--mode", "x"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1", "--extra", "1"}));
            assertFalse(Files.exists(fresh));
            String tmpName = fresh.resolveSibling(fresh.getFileName() + ".tmp").toString();
            Files.writeString(Path.of(tmpName), "tmp");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopoutcome2", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(dir.resolve("fresh.json.tmp"));
            Files.deleteIfExists(fresh);
            Files.deleteIfExists(dir);
        }
    }

    @Test
    void comparatorModeArgsValidatedBeforeSpringAndNoOverwrite() throws Exception {
        Path dir = Path.of("C:/ares/tmp/coplan33/tests");
        Files.createDirectories(dir);
        Path fresh = dir.resolve("fresh_comp.json");
        Path existing = dir.resolve("existing_comp.json");
        Path tmp = dir.resolve("fresh_comp.json.tmp");
        Files.writeString(existing, "precious");
        try {
            for (Path p : new Path[]{fresh, tmp}) {
                Files.deleteIfExists(p);
            }
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopcomparator", "--out", existing.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertEquals("precious", Files.readString(existing));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopcomparator", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "19",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopcomparator", "--out", fresh.toString(), "--stopPositions", "0",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            Files.writeString(tmp, "tmp");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestopcomparator", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(tmp);
            Files.deleteIfExists(fresh);
            try {
                if (Files.isDirectory(dir) && Files.list(dir).findAny().isEmpty()) {
                    Files.deleteIfExists(dir);
                }
            } catch (Exception ignored) {
            }
        }
    }

    @Test
    void roundLabelModeArgsValidatedBeforeSpringAndNoOverwrite() throws Exception {
        Path dir = Path.of("C:/ares/tmp/coplan45/tests");
        Files.createDirectories(dir);
        Path fresh = dir.resolve("fresh_roundlabel.json");
        Path existing = dir.resolve("existing_roundlabel.json");
        Path tmp = dir.resolve("fresh_roundlabel.json.tmp");
        Files.writeString(existing, "precious");
        try {
            for (Path p : new Path[]{fresh, tmp}) {
                Files.deleteIfExists(p);
            }
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestoproundlabel", "--out", existing.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertEquals("precious", Files.readString(existing));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestoproundlabel", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "19",
                    "--threads", "1"}));
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestoproundlabel", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1", "--bogus", "1"}));
            Files.writeString(tmp, "tmp");
            assertThrows(IllegalArgumentException.class, () -> SelfPlayMain.run(new String[]{
                    "--mode", "bluestoproundlabel", "--out", fresh.toString(), "--stopPositions", "1",
                    "--actPositions", "1", "--worlds", "1", "--seed0", "1", "--minTurn", "1", "--maxTurn", "20",
                    "--threads", "1"}));
            assertFalse(Files.exists(fresh));
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(tmp);
            Files.deleteIfExists(fresh);
            try {
                if (Files.isDirectory(dir) && Files.list(dir).findAny().isEmpty()) {
                    Files.deleteIfExists(dir);
                }
            } catch (Exception ignored) {
            }
        }
    }

    @Test
    void hookTimingCountersReservoirAndDeployedStop() throws Exception {
        withSearch(new FixedPolicy(0), search -> {
            MarsGame game = game();
            MarsGame fresh = game();
            Player player = named(game, "A");
            BlueStopStratifiedOutcome.Hook outWindow = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            assertEquals(-1, outWindow.beforeChoice(blueMenu(5, BlueActionDecisions.STOP), fresh, player));
            assertEquals(1, outWindow.stats.outOfWindowMenusSeen);
            assertTrue(outWindow.bestCapture == null);

            setTurns(game, 5);
            float matched = search.diagnosticMatchedStopScore(game, player, new float[ObservationBuilder.size()]);
            // count==1 STOP-only ignored; count==0 and count==1 nonSTOP loud.
            BlueStopStratifiedOutcome.Hook c1 = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            assertEquals(-1, c1.beforeChoice(blueMenu(BlueActionDecisions.STOP), game, player));
            assertEquals(1, c1.stats.count1StopOnlyMenus);
            BlueStopStratifiedOutcome.Hook c1b = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            assertThrows(IllegalStateException.class, () -> c1b.beforeChoice(blueMenu(5), game, player));
            assertEquals(1, c1b.stats.count1NonStopMalformedMenus);

            // beforeChoice does not read SearchScores: scores missing until afterChoice.
            BlueStopStratifiedOutcome.Hook timing = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            Decision noScores = blueMenu(5, BlueActionDecisions.STOP);
            assertEquals(-1, timing.beforeChoice(noScores, game, player));
            assertThrows(IllegalStateException.class, () -> timing.afterChoice(noScores, game, player, 0));
            assertEquals(1, timing.stats.missingScores);

            // STOP stratum match with deployed STOP accepted; reservoir selection deterministic.
            BlueStopStratifiedOutcome.Hook stopHook = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            Decision stop = blueMenu(5, BlueActionDecisions.STOP);
            SearchScores.put(stop, new float[]{matched - 1f, matched});
            assertEquals(-1, stopHook.beforeChoice(stop, game, player));
            stopHook.afterChoice(stop, game, player, 1);
            assertEquals(1, stopHook.stats.matchingMenusSeen);
            assertNotNull(stopHook.bestCapture);
            assertTrue(stopHook.bestCapture.labelStop);
            assertTrue(stopHook.bestCapture.deployedIsStop);
            assertEquals((double) matched, stopHook.bestCapture.rawStopScore, 0.0);
            assertEquals(stopHook.bestCapture.gapRaw, stopHook.bestCapture.gap, 0.0);
            assertEquals(stopHook.bestCapture.positionKey, 4920001L);
            assertEquals(stopHook.bestCapture.gameKey, 4920001L * 1_000_003L);

            // Nonmatching ACT menu counted/skipped per target stratum; no capture replacement.
            Decision act = blueMenu(5, BlueActionDecisions.STOP);
            SearchScores.put(act, new float[]{matched + 1f, matched});
            stopHook.beforeChoice(act, game, player);
            stopHook.afterChoice(act, game, player, 0);
            assertEquals(1, stopHook.stats.skippedNonMatchingMenusTarget);
            assertEquals(1, stopHook.stats.matchingMenusSeen);

            // Policy STOP premise counts without deployedLabelMismatch double-count.
            BlueStopStratifiedOutcome.Hook pstop = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(1), search, () -> false, 4920002L, 0, true);
            Decision ps = blueMenu(5, BlueActionDecisions.STOP);
            SearchScores.put(ps, new float[]{matched - 1f, matched});
            pstop.beforeChoice(ps, game, player);
            pstop.afterChoice(ps, game, player, 1);
            assertEquals(1, pstop.stats.policyStopMenus);
            assertEquals(0, pstop.stats.deployedLabelMismatch);

            // Malformed STOP / feature width / observation length loud.
            BlueStopStratifiedOutcome.Hook noStop = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            assertThrows(IllegalStateException.class, () -> noStop.beforeChoice(
                    blueMenu(5, 6), game, player));
            assertEquals(1, noStop.stats.malformedStopMenus);
            BlueStopStratifiedOutcome.Hook dup = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            assertThrows(IllegalStateException.class, () -> dup.beforeChoice(
                    blueMenu(5, BlueActionDecisions.STOP, BlueActionDecisions.STOP), game, player));
            assertEquals(1, dup.stats.malformedStopMenus);
            BlueStopStratifiedOutcome.Hook badObs = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, true);
            Decision wrongObs = new Decision(DecisionType.PERFORM_BLUE_ACTION, player.getUuid(), new float[10],
                    List.of(new Candidate(5, new float[BlueActionDecisions.CANDIDATE_FEATURES]),
                            new Candidate(BlueActionDecisions.STOP, new float[BlueActionDecisions.CANDIDATE_FEATURES])));
            assertThrows(IllegalStateException.class, () -> badObs.beforeChoice(wrongObs, game, player));
            assertEquals(1, badObs.stats.invalidRows);

            // unscored ACT: all non-STOP -Inf -> counted, no match/reservoir.
            BlueStopStratifiedOutcome.Hook un = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, false);
            Decision unscored = blueMenu(5, BlueActionDecisions.STOP);
            SearchScores.put(unscored, new float[]{Float.NEGATIVE_INFINITY, matched});
            un.beforeChoice(unscored, game, player);
            un.afterChoice(unscored, game, player, 0);
            assertEquals(1, un.stats.unscoredActMenus);
            assertEquals(0, un.stats.matchingMenusSeen);
            assertEquals(1, un.stats.countGe2MenusSeen);

            // ACT stratum match.
            SearchScores.put(act, new float[]{matched + 1f, matched});
            BlueStopStratifiedOutcome.Hook actHook = new BlueStopStratifiedOutcome.Hook(
                    new FixedPolicy(0), search, () -> false, 4920001L, 0, false);
            actHook.beforeChoice(act, game, player);
            actHook.afterChoice(act, game, player, 0);
            assertEquals(1, actHook.stats.matchingMenusSeen);
            assertFalse(actHook.bestCapture.labelStop);
            assertFalse(actHook.bestCapture.deployedIsStop);
        });
    }

    @Test
    void forceReplaysAllEarlierStopIdsAndMenusLoudly() throws Exception {
        MarsGame game = game();
        setTurns(game, 5);
        Player player = named(game, "A");
        String uuid = player.getUuid();
        int seat = RelabelGreedy.seatOf(player);
        int[] ids = {5, BlueActionDecisions.STOP};
        BlueStopStratifiedOutcome.Force f = new BlueStopStratifiedOutcome.Force(
                BlueActionDecisions.STOP, uuid, 5, seat, ids, () -> false);
        assertEquals(1, f.beforeChoice(menu(DecisionType.UNMI_RT, 1, 0), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.STANDARD_ACTION, 10, 0), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.SELL_CARDS, 5, 65535), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.SELL_CARDS_LAST_ROUND, 5, 65535), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.BUILD_CARD, 5, 65535), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.COLLECT_INCOME, 5, 65535), game, player));
        assertEquals(1, f.beforeChoice(menu(DecisionType.MULLIGAN, 5, 65535), game, player));
        assertEquals(0, f.uses);
        Decision good = blueMenu(ids);
        assertEquals(1, f.beforeChoice(good, game, player));
        assertEquals(1, f.uses);

        BlueStopStratifiedOutcome.Force missing = new BlueStopStratifiedOutcome.Force(
                BlueActionDecisions.STOP, uuid, 5, seat, ids, () -> false);
        assertThrows(IllegalStateException.class, () -> missing.beforeChoice(
                menu(DecisionType.UNMI_RT, 1), game, player));
        assertEquals(1, missing.missingCandidateErrors);
        assertEquals(0, missing.uses);

        BlueStopStratifiedOutcome.Force mismatch = new BlueStopStratifiedOutcome.Force(
                BlueActionDecisions.STOP, uuid, 5, seat, new int[]{6, BlueActionDecisions.STOP}, () -> false);
        assertThrows(IllegalStateException.class, () -> mismatch.beforeChoice(good, game, player));
        assertEquals(1, mismatch.menuMismatchErrors);
        assertEquals(0, mismatch.uses);

        BlueStopStratifiedOutcome.Force missingId = new BlueStopStratifiedOutcome.Force(
                999, uuid, 5, seat, ids, () -> false);
        assertThrows(IllegalStateException.class, () -> missingId.beforeChoice(good, game, player));
        assertEquals(1, missingId.missingCandidateErrors);

        BlueStopStratifiedOutcome.Force busy = new BlueStopStratifiedOutcome.Force(
                BlueActionDecisions.STOP, uuid, 5, seat, ids, () -> true);
        assertEquals(-1, busy.beforeChoice(good, game, player));
        assertEquals(0, busy.uses);
    }
}
