package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.BuildDto;
import com.terraforming.ares.model.BuildType;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.CardAction;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.services.MarsContextProvider;
import com.terraforming.ares.services.CardResourceService;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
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
import org.springframework.beans.factory.annotation.Autowired;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Random;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round 29 C.2/C.7 + L802: milli parity, rawStopScore==matchedStopScore per decision, blue STOP value gate, free-blue seam. */
class StopScaleParityTest extends EngineTestBase {
    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final String[] PROPS = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
            "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2",
            "ares.agent.search.types", "ares.agent.models", "ares.agent.models2", "ares.agent.model",
            "ares.agent.search.pairs", "ares.agent.search.symmetric", "ares.agent.search.phasePlayout",
            "ares.agent.search.rank", "ares.agent.search.determinize", "ares.agent.search.junkGate",
            "ares.agent.search.mustBuild", "ares.agent.search.stopMargin", "ares.agent.search.policyChoice",
            "ares.agent.search.fullTypes", "ares.agent.search.blueStopValueGate",
            "ares.agent.search.innerParity", "ares.agent.search.treatPolicy",
            "ares.agent.search.collectIncome", "ares.agent.search.freeBlue", "ares.agent.search.fullTypes",
            "ares.agent.search.phaseMatrix", "ares.agent.search.liveCompletion", "ares.agent.search.fullOpponentObs",
            "ares.agent.search.legacySim", "ares.agent.search.legacyStandardInfra",
            "ares.agent.search.legacyPhaseRng", "ares.agent.search.samplesExtra",
            "ares.agent.search.legacyTerminalNoAwards", "ares.agent.search.terminalContinuation",
            "ares.agent.search.legacyPairUndeterminized", "ares.agent.search.pairs",
            "ares.agent.search.pairsTop", "ares.agent.search.projectBuilds",
            "ares.agent.search.legacyApplyRng", "ares.agent.search.handCritic",
            "ares.agent.search.policyTieMargin", "ares.agent.search.policyTieTypes",
            "ares.agent.search.phaseLeafValue",
            "ares.agent.search.phasePlayout", "ares.obs.layout",
            "ares.agent.models", "ares.agent.models2"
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
    @Autowired AgentDecisionService agentDecisionService;
    @Autowired GuaranteedActions guaranteedActions;
    @Autowired MarsContextProvider marsContextProvider;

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

    private static Player named(MarsGame game, String name) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> p.getName().equals(name)).findFirst().orElseThrow();
    }

    private Decision blueMenu(MarsGame game, Player player, int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            float[] f = new float[BlueActionDecisions.CANDIDATE_FEATURES];
            f[0] = id;
            candidates.add(new Candidate(id, f));
        }
        return new Decision(DecisionType.PERFORM_BLUE_ACTION, player.getUuid(),
                new float[ObservationBuilder.size()], candidates);
    }

    private interface Body {
        void run(OnePlySearch search) throws Exception;
    }

    private void withProps(NeuralPolicy policy, Body body) throws Exception {
        withProps(policy, Map.of(), body);
    }

    private void withProps(NeuralPolicy policy, Map<String, String> extra, Body body) throws Exception {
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
            extra.forEach(System::setProperty);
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
    void diagnosticMatchedStopScoreIsMilliSymmetricAndRawFallback() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            float[] obs = new float[ObservationBuilder.size()];
            Method symmetric = OnePlySearch.class.getDeclaredMethod("symmetricScore", float[].class, float[].class);
            symmetric.setAccessible(true);
            Player other = game.getPlayerUuidToPlayer().values().stream()
                    .filter(p -> !p.getUuid().equals(player.getUuid())).findFirst().orElseThrow();
            float expectedSym = (Float) symmetric.invoke(search, obs, observationBuilder.buildPublic(game, other));
            float got = search.diagnosticMatchedStopScore(game, player, obs);
            assertTrue(Float.isFinite(got));
            assertEquals((float) Math.round(expectedSym * 1000f), got, 0.0f);
            assertTrue(Math.abs(got) > 10f, "matched stop score must be on the milli scale, not raw V");
        });
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION");
            System.setProperty("ares.agent.search.symmetric", "false");
            OnePlySearch raw = searchWith(new FixedPolicy(0));
            MarsGame game = game();
            Player player = named(game, "A");
            float[] obs = new float[ObservationBuilder.size()];
            Method logit = OnePlySearch.class.getDeclaredMethod("logit", float[].class);
            logit.setAccessible(true);
            float expectedRaw = (Float) logit.invoke(raw, obs);
            assertEquals((float) Math.round(expectedRaw * 1000f),
                    raw.diagnosticMatchedStopScore(game, player, obs), 0.0f);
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
    void blueStopValueOverrideAndPublishedScoreIdentity() throws Exception {
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.blueStopValueGate", "true"), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            int stopId = BlueActionDecisions.STOP;
            // Synthetic blue menu with an illegal/failing action: candidate score -Inf, matched STOP finite -> STOP wins
            // even though the policy argmax is the non-stop candidate (strict bestOfStop > bestCardScore = -Inf).
            // Round 31: historical gate must be requested explicitly.
            Decision fake = blueMenu(game, player, 999999, stopId);
            int chosen = search.choose(fake, game, player);
            assertEquals(1, chosen, "blue STOP must override a non-STOP policy when matched STOP > best card score");
            float[] scores = SearchScores.peek(fake);
            assertNotNull(scores, "scores published before the blue STOP early return");
            assertEquals(2, scores.length);
            float matched = search.diagnosticMatchedStopScore(game, player, fake.observation());
            assertEquals(matched, scores[1], 0.0f, "published scores[stopIndex] == diagnosticMatchedStopScore (C.2)");
            assertEquals(Float.NEGATIVE_INFINITY, scores[0], 0.0f);
        });
    }

    @Test
    void blueStopValueGateDefaultOffSkipsOverrideAndKeepsMatchedMilli() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            int stopId = BlueActionDecisions.STOP;
            Decision fake = blueMenu(game, player, 999999, stopId);
            int chosen = search.choose(fake, game, player);
            assertEquals(0, chosen, "default OFF must not return STOP via the blue value override");
            float[] scores = SearchScores.peek(fake);
            assertNotNull(scores);
            assertEquals(2, scores.length);
            float matched = search.diagnosticMatchedStopScore(game, player, fake.observation());
            assertEquals(matched, scores[1], 0.0f, "matched-milli STOP score still published under rollback");
            assertEquals(Float.NEGATIVE_INFINITY, scores[0], 0.0f);
        });
    }

    @Test
    void standardStopGateUnchangedPolicyNonStopReturnsValueCandidate() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            Decision fake = new Decision(DecisionType.STANDARD_ACTION, player.getUuid(), new float[ObservationBuilder.size()],
                    List.of(new Candidate(999999, new float[20]),
                            new Candidate(StandardActionDecisions.STOP, new float[20])));
            int chosen = search.choose(fake, game, player);
            assertEquals(0, chosen, "STANDARD_ACTION non-STOP policy does not get the blue value-STOP override");
            float[] scores = SearchScores.peek(fake);
            assertNotNull(scores);
            float matched = search.diagnosticMatchedStopScore(game, player, fake.observation());
            assertEquals(matched, scores[1], 0.0f);
        });
    }

    @Test
    void freeBlueActionBypassesProbeHookAndConsumesNoScopedRng() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            int activeId = -1;
            Decision menu = null;
            for (int id = 1; id < 800 && activeId < 0; id++) {
                Card card = cardService.getCard(id);
                if (card == null || !card.isActiveCard()) {
                    continue;
                }
                player.getPlayed().addCard(id);
                Decision built = blueActionDecisions.build(game, player);
                player.getPlayed().removeCard(id);
                if (built.candidates().size() >= 2) {
                    activeId = id;
                    menu = built;
                }
            }
            assertTrue(activeId > 0 && menu != null, "needs one activatable blue card in fixture");
            final int freeId = activeId;
            GuaranteedActions fakeGuaranteed = new GuaranteedActions(blueActionDecisions, blueInputDecisions,
                    aiTurnService, cardService) {
                @Override
                public Optional<Integer> freeBlueAction(MarsGame g, Player p) {
                    return Optional.of(freeId);
                }
            };
            Field guaranteedField = AgentDecisionService.class.getDeclaredField("guaranteedActions");
            guaranteedField.setAccessible(true);
            Object originalGuaranteed = guaranteedField.get(agentDecisionService);
            Field searchField = AgentDecisionService.class.getDeclaredField("onePlySearch");
            searchField.setAccessible(true);
            Object originalSearch = searchField.get(agentDecisionService);
            AtomicInteger probeCalls = new AtomicInteger();
            DecisionProbe.Hook counting = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame g, Player p) {
                    probeCalls.incrementAndGet();
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame g, Player p, int index) {
                    probeCalls.incrementAndGet();
                }
            };
            try {
                player.getPlayed().addCard(activeId);
                guaranteedField.set(agentDecisionService, fakeGuaranteed);
                searchField.set(agentDecisionService, search);
                DecisionProbe.Hook previous = DecisionProbe.set(counting);
                Random rng = new Random(99L);
                ScopedRandom.push(rng);
                try {
                    Optional<Integer> returned = agentDecisionService.blueAction(game, player);
                    assertEquals(Optional.of(activeId), returned);
                    int after = rng.nextInt();
                    assertEquals(0, probeCalls.get(), "free blue action bypasses choose/hook (vacuous freeBlueActionRows)");
                    // Compare against a fresh RNG that was never touched: the free branch consumed no ScopedRandom.
                    Random ref = new Random(99L);
                    assertEquals(ref.nextInt(), after);
                } finally {
                    DecisionProbe.set(previous);
                    ScopedRandom.pop(rng);
                    player.getPlayed().removeCard(activeId);
                }
            } finally {
                guaranteedField.set(agentDecisionService, originalGuaranteed);
                searchField.set(agentDecisionService, originalSearch);
            }
        });
    }

    @Test
    void innerParityUsesValueAtOnTreatedSeatOnly() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "local value model fixture required: " + MODEL);
        Method innerScore = OnePlySearch.class.getDeclaredMethod("innerScore", MarsGame.class, Player.class);
        innerScore.setAccessible(true);
        Method valueAt = OnePlySearch.class.getDeclaredMethod("valueAt", MarsGame.class, Player.class, float[].class);
        valueAt.setAccessible(true);
        Method logit = OnePlySearch.class.getDeclaredMethod("logit", float[].class);
        logit.setAccessible(true);

        withProps(new FixedPolicy(0), Map.of("ares.agent.search.innerParity", "true"), search -> {
            try {
                MarsGame game = game();
                Player player = named(game, "A");
                float expected = (Float) valueAt.invoke(search, game, player,
                        observationBuilder.build(game, player));
                float got = (Float) innerScore.invoke(search, game, player);
                assertEquals(expected, got, 0.0f, "innerParity must use valueAt (symmetric when configured)");
                assertEquals(1L, search.innerParityCalls(), "the parity path must be taken and counted");
            } catch (ReflectiveOperationException e) {
                throw new AssertionError(e);
            }
        });

        withProps(new FixedPolicy(0), Map.of("ares.agent.search.innerParity", "true",
                "ares.agent.models", "C:/fake/agent", "ares.agent.models2", "C:/fake/strong",
                "ares.agent.search.treatPolicy", "C:/fake/strong"), search -> {
            try {
                MarsGame game = game();
                Player player = named(game, "A");
                float expected = (Float) logit.invoke(search, observationBuilder.build(game, player));
                float got = (Float) innerScore.invoke(search, game, player);
                assertEquals(expected, got, 0.0f, "innerParity must be scoped to the treated seat");
                assertEquals(0L, search.innerParityCalls(), "untreated seat must stay on plain logit");
            } catch (ReflectiveOperationException e) {
                throw new AssertionError(e);
            }
        });
    }

    @Test
    void collectIncomeValueRequiresValidModeAndTreatedSeat() throws Exception {
        // Parsing/mode liveness: invalid value and value with search off must fail loud at startup.
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION");
            System.setProperty("ares.agent.search.collectIncome", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "unknown collectIncome mode must fail loudly");
            System.setProperty("ares.agent.search.collectIncome", "value");
            System.setProperty("ares.agent.search", "off");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "collectIncome=value with search off must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        // Seat-scoped treatment: AGENT seat treated, AGENT_V2 seat not.
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.collectIncome", "value",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.collectIncomeUsesValue(a), "AGENT seat should use value for COLLECT_INCOME");
            assertFalse(search.collectIncomeUsesValue(b), "AGENT_V2 seat must keep the greedy heuristic");
        });
    }

    @Test
    void freeBlueValueRequiresValidModeAndTreatedSeat() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PERFORM_BLUE_ACTION");
            System.setProperty("ares.agent.search.freeBlue", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "unknown freeBlue mode must fail loudly");
            System.setProperty("ares.agent.search.freeBlue", "value");
            System.setProperty("ares.agent.search", "off");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "freeBlue=value with search off must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.freeBlue", "value",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.freeBlueUsesValue(a), "AGENT seat should rank free blue actions by value");
            assertFalse(search.freeBlueUsesValue(b), "AGENT_V2 seat must keep first-free behavior");
        });
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.freeBlue", "all",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            assertTrue(search.freeBlueUsesAll(named(game, "A")), "AGENT seat should auto-press every free unactivated blue card");
            assertFalse(search.freeBlueUsesAll(named(game, "B")), "AGENT_V2 seat must keep first-free behavior");
        });
    }

    @Test
    void freeBlueRuleCoversEveryUnactivatedFreeCardAndLeavesExtraActivationAsDecision() throws Exception {
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.freeBlue", "all",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            // Two real active blue cards with unconditional free gains: CommunityGardens(+2 MC) and
            // CityCouncil(free draw). Both must be detected as free while unactivated.
            Card community = cardService.getCard(16);
            Card drone = cardService.getCard(370);
            assertNotNull(community, "fixture card 16 must exist");
            assertNotNull(drone, "fixture card 370 must exist");
            assertTrue(community.isActiveCard() && drone.isActiveCard(), "fixture cards must be active blue cards");
            player.getPlayed().addCard(16);
            player.getPlayed().addCard(370);
            java.util.List<Integer> both = guaranteedActions.freeUnactivatedBlueActions(game, player);
            assertTrue(both.contains(16) && both.contains(370), "both free unactivated cards must be detected, got " + both);

            // After one card is activated this phase, the other free unactivated card is STILL a guaranteed free
            // activation (owner rule correction: every blue action can be pressed, not one-OR-the-other).
            player.getActivatedBlueCards().addCard(16);
            java.util.List<Integer> remaining = guaranteedActions.freeUnactivatedBlueActions(game, player);
            assertFalse(remaining.contains(16), "already-activated card is an extra-activation decision, not a plain free activation");
            assertTrue(remaining.contains(370), "remaining free unactivated card must stay guaranteed after first activation, got " + remaining);

            // Extra activation (already activated card) is NOT auto-taken by freeUnactivatedBlueActions even when
            // extra activations are available; it stays a real decision for search/policy.
            player.setBlueActionExtraActivationsLeft(1);
            java.util.List<Integer> extraOnly = guaranteedActions.freeUnactivatedBlueActions(game, player);
            assertFalse(extraOnly.contains(16), "already-activated card must not be auto-picked as extra activation");
            assertTrue(extraOnly.contains(370), "unactivated card 370 remains a plain free activation");

            // Decision-path liveness: with freeBlue=all, blueAction must return the remaining free card 370 even
            // though card 16 was already activated (the old guard returned empty once activatedBlueCards was nonempty).
            Field searchField = AgentDecisionService.class.getDeclaredField("onePlySearch");
            searchField.setAccessible(true);
            Object originalSearch = searchField.get(agentDecisionService);
            try {
                searchField.set(agentDecisionService, search);
                Optional<Integer> chosen = agentDecisionService.blueAction(game, player);
                assertEquals(Optional.of(370), chosen, "blueAction must auto-press the remaining free unactivated card");
            } finally {
                searchField.set(agentDecisionService, originalSearch);
            }

            // Role/extra-activation menu semantics: an activated card is offered again only while extra activation
            // budget remains (and not already activated twice).
            player.setBlueActionExtraActivationsLeft(0);
            Decision withoutExtra = blueActionDecisions.build(game, player);
            assertTrue(withoutExtra.candidates().stream().anyMatch(c -> c.id() == 370), "unactivated 370 stays listed");
            assertFalse(withoutExtra.candidates().stream().anyMatch(c -> c.id() == 16), "activated 16 is not listed without extra activation");
            player.setBlueActionExtraActivationsLeft(1);
            Decision withExtra = blueActionDecisions.build(game, player);
            assertTrue(withExtra.candidates().stream().anyMatch(c -> c.id() == 16), "activated 16 is listed again with extra activation");
            assertTrue(withExtra.candidates().stream().anyMatch(c -> c.id() == 370), "unactivated 370 stays listed with extra activation");

            // Once both free cards are activated, no plain free activation remains: the extra-activation menu
            // still lists both cards, but freeUnactivatedBlueActions must leave that choice to search/policy.
            player.getActivatedBlueCards().addCard(370);
            List<Integer> noneLeft = guaranteedActions.freeUnactivatedBlueActions(game, player);
            assertTrue(noneLeft.isEmpty(), "all activated cards must be left to the extra-activation decision, got " + noneLeft);
        });
    }

    @Test
    void freeBlueGuaranteeExcludesTrAndCardResourceCosts() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            Player player = named(game, "A");

            // Positive control: Community Gardens (16) is a true free gain (+2 MC) and remains guaranteed.
            player.getPlayed().addCard(16);
            assertEquals(Optional.of(16), guaranteedActions.freeBlueAction(game, player),
                    "Community Gardens must remain a guaranteed free action");
            player.getPlayed().removeCard(16);

            // Asset Liquidation (11): spends 1 TR to draw 3 cards. The hand grows and no MC/heat/plants are
            // spent, but losing TR is a real cost, so this is a choice, not a guaranteed free action.
            Card liquidation = cardService.getCard(11);
            assertNotNull(liquidation, "fixture card 11 must exist");
            player.getPlayed().addCard(11);
            assertFalse(guaranteedActions.freeBlueAction(game, player).isPresent(),
                    "Asset Liquidation loses 1 TR and must not be auto-pressed as free");
            assertTrue(guaranteedActions.freeUnactivatedBlueActions(game, player).stream().noneMatch(id -> id == 11),
                    "Asset Liquidation must be absent from the free-unactivated list too");
            player.getPlayed().removeCard(11);

            // Decomposing Fungus (20): removes a stored microbe/animal from a played card to gain 3 plants.
            // It gains plants with no immediate MC/heat cost, but consuming a stored card resource is a cost,
            // so it must not be auto-pressed either.
            Card fungus = cardService.getCard(20);
            assertNotNull(fungus, "fixture card 20 must exist");
            player.getPlayed().addCard(20);
            player.initResources(fungus);
            cardResourceService.addResources(player, fungus, 2);
            assertTrue(blueActionDecisions.available(game, player).stream().anyMatch(c -> c.getId() == 20),
                    "Decomposing Fungus must be activatable with stored microbes");
            assertFalse(guaranteedActions.freeBlueAction(game, player).isPresent(),
                    "Decomposing Fungus consumes a stored card resource and must not be auto-pressed as free");
            assertTrue(guaranteedActions.freeUnactivatedBlueActions(game, player).stream().noneMatch(id -> id == 20),
                    "Decomposing Fungus must be absent from the free-unactivated list too");
            player.getPlayed().removeCard(20);
        });
    }

    @Test
    void playBuildCardCallsPaymentSearchOnceAndExecutesThatPayment() throws Exception {
        withProps(new FixedPolicy(0), search -> {
            MarsGame game = game();
            game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
            for (Player p : game.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) {
                    p.removeNextTurn();
                }
                p.getBuilds().clear();
            }
            Player player = named(game, "A");
            player.setSelectedCorporationCard(10000);
            player.getPlayed().addCard(10000);
            player.getBuilds().add(new BuildDto(BuildType.GREEN));
            player.setMc(14);
            player.setHeat(30);
            Card card = cardService.getCard(189);
            assertNotNull(card, "Space Station fixture card 189 must exist");
            player.getHand().getCards().clear();
            player.getHand().addCard(189);

            java.util.concurrent.atomic.AtomicInteger calls = new java.util.concurrent.atomic.AtomicInteger();
            OnePlySearch counting = new OnePlySearch(observationBuilder, new FixedPolicy(0),
                    buildInputDecisions, buildPaymentDecisions, blueInputDecisions, blueActionDecisions,
                    handCardDecisions, aiTurnService, cardService, stateTransitionService, pickPhaseProcessor,
                    pickCorporationProcessor, corporationDecisions, collectIncomeTurnProcessor, simulation,
                    winPointsService, buildParamsService, actionHelper, cardResourceService, pickPhaseDecisions) {
                @Override
                public int choosePayment(MarsGame g, Player p, int cardId,
                                         Map<Integer, List<Integer>> input,
                                         List<BuildPaymentChoice> plans) {
                    int call = calls.incrementAndGet();
                    return call == 1 ? 0 : 1;
                }
            };
            assertTrue(buildPaymentDecisions.options(game, player, card, Map.of()).size() > 1,
                    "Helion fixture must offer multiple payment splits");
            Field searchField = AgentDecisionService.class.getDeclaredField("onePlySearch");
            searchField.setAccessible(true);
            Object originalSearch = searchField.get(agentDecisionService);
            try {
                searchField.set(agentDecisionService, counting);
                agentDecisionService.playBuildCard(game, player, 189);
            } finally {
                searchField.set(agentDecisionService, originalSearch);
            }
            assertEquals(1, calls.get(), "payment search must be called once per build, not twice");
            assertEquals(0, player.getMc(), "executed plan must be the first (pure MC) search result");
            assertEquals(30, player.getHeat(), "executed plan must not spend heat from a second search call");
            assertFalse(player.getHand().getCards().contains(189), "card must actually be built");
        });
    }

    @Test
    void preparedCandidateEvaluationSkipsInternalDeterminizationShuffle() throws Exception {
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.determinize", "true",
                "ares.agent.search.types", "BUILD_CARD,PERFORM_BLUE_ACTION,DRAFT_CARDS"), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            int cardId = player.getHand().getCards().get(0);
            MarsGame prepared = new MarsGame(game);
            double value = search.evaluatePreparedCandidate(prepared, player, cardId,
                    DecisionType.DRAFT_CARDS, 7L);
            assertTrue(Double.isFinite(value), "prepared candidate must produce a finite value");
            assertTrue(search.determinizationSkips() > 0,
                    "evaluatePreparedCandidate must skip internal determinization in score()");
        });
    }

    @Test
    void fullOpponentObsRequiresDeterminizedSymmetricConfigAndHitsOnTreatedSeat() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "DRAFT_CARDS");
            System.setProperty("ares.agent.search.fullOpponentObs", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "malformed fullOpponentObs must fail loudly");
            System.setProperty("ares.agent.search.fullOpponentObs", "true");
            System.setProperty("ares.agent.search.symmetric", "true");
            System.setProperty("ares.agent.search.determinize", "true");
            System.setProperty("ares.agent.search.innerParity", "true");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "fullOpponentObs with innerParity must fail loudly (un-determinized inner copies)");
            System.clearProperty("ares.agent.search.innerParity");
            System.setProperty("ares.agent.search.determinize", "false");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "fullOpponentObs without determinize must fail loudly");
            System.setProperty("ares.agent.search.determinize", "true");
            System.setProperty("ares.agent.search.symmetric", "false");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "fullOpponentObs without symmetric must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.fullOpponentObs", "true",
                "ares.agent.search.symmetric", "true",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "DRAFT_CARDS,BUILD_CARD"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.fullOpponentObsApplies(a), "treated AGENT seat must use full determinized opponent obs");
            assertFalse(search.fullOpponentObsApplies(b), "control AGENT_V2 seat must keep public opponent obs");
            int cardA = a.getHand().getCards().get(0);
            int cardB = b.getHand().getCards().get(0);
            double va = search.evaluatePreparedCandidate(new MarsGame(game), a, cardA,
                    DecisionType.DRAFT_CARDS, 7L);
            assertTrue(Double.isFinite(va), "treated prepared evaluation must be finite");
            assertTrue(search.fullOpponentObsHits() > 0, "treated seat must build full opponent observation");
            long hitsAfterA = search.fullOpponentObsHits();
            double vb = search.evaluatePreparedCandidate(new MarsGame(game), b, cardB,
                    DecisionType.DRAFT_CARDS, 7L);
            assertTrue(Double.isFinite(vb), "control prepared evaluation must be finite");
            assertEquals(hitsAfterA, search.fullOpponentObsHits(), "control seat must not use full opponent observation");
        });
    }

    @Test
    void liveInnerRankersDeterminizeHiddenDeckWhenDeterminizeEnabled() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.types",
                "BUILD_PAYMENT,PERFORM_BLUE_ACTION,BLUE_INPUT,BUILD_CARD,BUILD_INPUT,PICK_CORPORATION,MULLIGAN"),
                search -> {
            // Payment menu: Helion Space Station with multiple heat/MC plans.
            MarsGame game = game();
            game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
            for (Player p : game.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) {
                    p.removeNextTurn();
                }
                p.getBuilds().clear();
            }
            Player player = named(game, "A");
            player.setSelectedCorporationCard(10000);
            player.getPlayed().addCard(10000);
            player.getBuilds().add(new BuildDto(BuildType.GREEN));
            player.setMc(14);
            player.setHeat(30);
            Card card = cardService.getCard(189);
            player.getHand().getCards().clear();
            player.getHand().addCard(189);
            List<BuildPaymentChoice> plans = buildPaymentDecisions.options(game, player, card, Map.of());
            assertTrue(plans.size() > 1, "Helion fixture must offer multiple payment plans");
            int payment = search.choosePayment(game, player, 189, Map.of(), plans);
            assertTrue(payment >= 0, "payment ranking must return a legal plan");
            assertTrue(search.innerDeterminizeHits() > 0, "live payment ranking must determinize copies");
            long afterPayment = search.innerDeterminizeHits();

            // Blue input menu: Power Infrastructure heat choice.
            MarsGame blueGame = game();
            blueGame.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(blueGame));
            for (Player p : blueGame.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) {
                    p.removeNextTurn();
                }
                p.getBuilds().clear();
            }
            Player bluePlayer = named(blueGame, "A");
            bluePlayer.setHeat(7);
            Card power = null;
            for (int id = 1; id < 600; id++) {
                Card c = cardService.getCard(id);
                if (c != null && c.getCardMetadata() != null
                        && c.getCardMetadata().getCardAction() == CardAction.POWER_INFRASTRUCTURE) {
                    power = c;
                    break;
                }
            }
            assertNotNull(power);
            bluePlayer.getPlayed().addCard(power.getId());
            var slot = blueInputDecisions.nextSlot(blueGame, bluePlayer, power, new java.util.HashMap<>());
            assertTrue(slot.isPresent() && slot.get().choices().size() > 1);
            int blueIndex = search.rankBlueSlot(blueGame, bluePlayer, power, slot.get().choices(),
                    new java.util.HashMap<>());
            assertTrue(blueIndex >= 0, "blue slot ranking must return a legal choice");
            assertTrue(search.innerDeterminizeHits() > afterPayment, "live blue-input ranking must determinize copies");
            long afterBlue = search.innerDeterminizeHits();

            // Mulligan stop baseline: offered corporations are founded on a determinized copy.
            MarsGame mulliganGame = game();
            Player mulliganPlayer = named(mulliganGame, "A");
            search.mulliganContext(List.of());
            java.lang.reflect.Method stopObs = OnePlySearch.class.getDeclaredMethod(
                    "mulliganStopObservation", MarsGame.class, Player.class, long.class);
            stopObs.setAccessible(true);
            stopObs.invoke(search, mulliganGame, mulliganPlayer, 123L);
            assertTrue(search.innerDeterminizeHits() > afterBlue,
                    "mulligan STOP baseline must determinize the hidden deck before founding corporations");
            long afterMulligan = search.innerDeterminizeHits();

            // Corporation menu: choosing a draw-effect corporation must found it on a sampled deck.
            MarsGame corpGame = game();
            Player corpPlayer = named(corpGame, "A");
            List<CorporationChoice> corpChoices = corporationDecisions.options(corpGame, corpPlayer);
            assertTrue(corpChoices.size() >= 2, "opening fixture must offer at least two corporations");
            int corpIndex = search.chooseCorporation(corpGame, corpPlayer, corpChoices);
            assertTrue(corpIndex >= 0, "corporation ranking must return a legal corporation");
            assertTrue(search.innerDeterminizeHits() > afterMulligan,
                    "live corporation ranking must determinize the hidden deck before founding");
        });
    }

    @Test
    void mulliganReplacementCardsLeaveProjectsDeck() throws Exception {
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.determinize", "true",
                "ares.agent.search.types", "MULLIGAN"), search -> {
            MarsGame game = game();
            Player player = named(game, "A");
            // No offered corporations, so applyOfferedCorporations cannot draw extra cards and the deck comparison is exact.
            for (Player seat : game.getPlayerUuidToPlayer().values()) {
                seat.getCorporations().getCards().clear();
            }
            int queuedCard = player.getHand().getCards().get(0);
            long seed = 12345L;
            Method drawMethod = OnePlySearch.class.getDeclaredMethod("drawMulliganCards",
                    MarsGame.class, String.class, int.class, long.class);
            drawMethod.setAccessible(true);
            @SuppressWarnings("unchecked")
            List<Integer> draws = (List<Integer>) drawMethod.invoke(search, game, player.getUuid(), 2, seed);
            assertEquals(2, draws.size(), "sampled mulligan draws expected");
            Field drawsField = OnePlySearch.class.getDeclaredField("mulliganDraws");
            drawsField.setAccessible(true);
            @SuppressWarnings("unchecked")
            ThreadLocal<List<Integer>> drawsLocal = (ThreadLocal<List<Integer>>) drawsField.get(search);
            drawsLocal.set(draws);
            search.mulliganContext(List.of(queuedCard));

            Method stopMethod = OnePlySearch.class.getDeclaredMethod("mulliganStopGame",
                    MarsGame.class, Player.class, long.class);
            stopMethod.setAccessible(true);
            MarsGame stop = (MarsGame) stopMethod.invoke(search, game, player, seed);
            Player stopMe = stop.getPlayerByUuid(player.getUuid());
            assertEquals(player.getHand().size(), stopMe.getHand().getCards().size(),
                    "one queued discard is replaced by one draw");
            assertTrue(stopMe.getHand().getCards().contains(draws.get(0)), "sampled replacement enters the hand");

            MarsGame expected = new MarsGame(game);
            Determinizer.shuffle(expected, player.getUuid(), seed);
            List<Integer> expectedDeck = new ArrayList<>(expected.getProjectsDeck().getCards());
            expectedDeck.subList(0, 1).clear();
            assertEquals(expectedDeck, new ArrayList<>(stop.getProjectsDeck().getCards()),
                    "sampled mulligan replacement must be dealt out of the projects deck, not duplicated in it");
        });
    }

    @Test
    void legacySimRequiresDeterminizeAndHitsOnlyTreatedSeat() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "MULLIGAN");
            System.setProperty("ares.agent.search.determinize", "true");
            System.setProperty("ares.agent.search.legacySim", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "malformed legacySim must fail loudly");
            System.setProperty("ares.agent.search.legacySim", "true");
            System.setProperty("ares.agent.search.determinize", "false");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "legacySim without determinize must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.legacySim", "true",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "MULLIGAN"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.legacySimApplies(a), "treated AGENT seat must use legacy simulation path");
            assertFalse(search.legacySimApplies(b), "control AGENT_V2 seat must keep corrected simulation");
            search.mulliganContext(List.of());
            Method stopMethod = OnePlySearch.class.getDeclaredMethod("mulliganStopGame",
                    MarsGame.class, Player.class, long.class);
            stopMethod.setAccessible(true);
            long beforeA = search.legacySimHits();
            MarsGame stopA = (MarsGame) stopMethod.invoke(search, game, a, 123L);
            assertNotNull(stopA);
            assertTrue(search.legacySimHits() > beforeA,
                    "treated seat must hit the pre-L950/L951 simulation path");
            long afterA = search.legacySimHits();
            MarsGame stopB = (MarsGame) stopMethod.invoke(search, game, b, 123L);
            assertNotNull(stopB);
            assertEquals(afterA, search.legacySimHits(),
                    "control seat must not hit the legacy simulation path");
        });
    }

    @Test
    void standardActionApplyOnScoresInfrastructureSpends() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.types", "STANDARD_ACTION"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.INFRASTRUCTURE)
                    .dummyHand(false).build());
            assertFalse(game.getPlanet().isInfrastructureMax(),
                    "infrastructure fixture must allow an infrastructure raise");
            int[] kinds = {
                    StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                    StandardActionDecisions.INCREASE_INFRASTRUCTURE_HEAT,
                    StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS,
                    StandardActionDecisions.SP_INFRASTRUCTURE_HEAT
            };
            for (int kind : kinds) {
                MarsGame state = gameService.createNewSimulation(GameParameters.builder()
                        .playerNames(new ArrayList<>(List.of("A", "B")))
                        .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                        .mulligan(false)
                        .expansion(Expansion.BASE).expansion(Expansion.INFRASTRUCTURE)
                        .dummyHand(false).build());
                Player a = named(state, "A");
                a.setHeat(30);
                a.setPlants(30);
                a.setMc(80);
                int tr = a.getTerraformingRating();
                int hand = a.getHand().size();
                MarsGame copy = new MarsGame(state);
                Player me = copy.getPlayerByUuid(a.getUuid());
                assertTrue(search.applyOn(copy, me, kind, DecisionType.STANDARD_ACTION, 7L),
                        "standard action kind " + kind + " must apply to a search afterstate");
                assertEquals(tr + 1, me.getTerraformingRating(),
                        "infrastructure kind " + kind + " must raise TR by 1");
                assertEquals(hand + 1, me.getHand().size(),
                        "infrastructure kind " + kind + " must draw one card");
            }
        });
    }

    @Test
    void legacyStandardInfraSkipsInfrastructureOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.legacyStandardInfra", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "STANDARD_ACTION"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.INFRASTRUCTURE)
                    .dummyHand(false).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            for (Player seat : List.of(a, b)) {
                seat.setHeat(30);
                seat.setPlants(30);
                seat.setMc(80);
            }
            MarsGame copyA = new MarsGame(game);
            Player meA = copyA.getPlayerByUuid(a.getUuid());
            assertFalse(search.applyOn(copyA, meA,
                            StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                            DecisionType.STANDARD_ACTION, 7L),
                    "treated seat must use the pre-L953 unscored infrastructure path");
            assertTrue(search.legacyStandardInfraHits() > 0,
                    "treated seat must hit the legacy infrastructure diagnostic path");
            long afterA = search.legacyStandardInfraHits();
            int trB = b.getTerraformingRating();
            MarsGame copyB = new MarsGame(game);
            Player meB = copyB.getPlayerByUuid(b.getUuid());
            assertTrue(search.applyOn(copyB, meB,
                            StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                            DecisionType.STANDARD_ACTION, 7L),
                    "control seat must keep the corrected infrastructure afterstate");
            assertEquals(afterA, search.legacyStandardInfraHits(),
                    "control seat must not hit the legacy infrastructure diagnostic path");
            assertEquals(trB + 1, meB.getTerraformingRating(),
                    "control infrastructure raise must score TR +1");
        });
    }

    @Test
    void pickPhaseApplyOnPinsDummyHandShuffleForSameDecisionSeed() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.types", "PICK_PHASE"), search -> {
            MarsGame game = game();
            Field dummyField = MarsGame.class.getDeclaredField("dummyHand");
            dummyField.setAccessible(true);
            @SuppressWarnings("unchecked")
            List<Integer> dummyQueue = (List<Integer>) dummyField.get(game);
            dummyQueue.clear();
            Field usedField = MarsGame.class.getDeclaredField("usedDummyHand");
            usedField.setAccessible(true);
            @SuppressWarnings("unchecked")
            List<Integer> usedQueue = (List<Integer>) usedField.get(game);
            usedQueue.clear();
            Player a = named(game, "A");
            List<Integer> expected = null;
            for (int i = 0; i < 6; i++) {
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(a.getUuid());
                assertTrue(search.applyOn(copy, me, 1, DecisionType.PICK_PHASE, 4242L));
                @SuppressWarnings("unchecked")
                List<Integer> remaining = new ArrayList<>((List<Integer>) dummyField.get(copy));
                if (expected == null) {
                    expected = remaining;
                } else {
                    assertEquals(expected, remaining,
                            "phase-setup dummy hand shuffle must be common across candidates with the same seed");
                }
            }
        });
    }

    @Test
    void legacyPhaseRngHitsOnlyTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.legacyPhaseRng", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "PICK_PHASE"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Field dummyField = MarsGame.class.getDeclaredField("dummyHand");
            dummyField.setAccessible(true);
            Player a = named(game, "A");
            Player b = named(game, "B");
            for (Player seat : List.of(a, b)) {
                @SuppressWarnings("unchecked")
                List<Integer> dummyQueue = (List<Integer>) dummyField.get(game);
                dummyQueue.clear();
            }
            MarsGame copyA = new MarsGame(game);
            Player meA = copyA.getPlayerByUuid(a.getUuid());
            assertTrue(search.applyOn(copyA, meA, 1, DecisionType.PICK_PHASE, 4242L));
            assertTrue(search.legacyPhaseRngHits() > 0,
                    "treated seat must hit the legacy unpinned phase-setup RNG path");
            long afterA = search.legacyPhaseRngHits();
            MarsGame copyB = new MarsGame(game);
            Player meB = copyB.getPlayerByUuid(b.getUuid());
            assertTrue(search.applyOn(copyB, meB, 1, DecisionType.PICK_PHASE, 4242L));
            assertEquals(afterA, search.legacyPhaseRngHits(),
                    "control seat must keep the pinned phase-setup RNG path");
        });
    }

    @Test
    void samplesExtraRequiresPlayoutAndAppliesOnlyToTreatedSeat() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PICK_PHASE");
            System.setProperty("ares.agent.search.samplesExtra", "1");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "samplesExtra without a playout path must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.samplesExtra", "1",
                "ares.agent.search.phasePlayout", "true",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "PICK_PHASE"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertEquals(2, search.samplesForTest(a), "treated seat must run samples + samplesExtra");
            assertEquals(1, search.samplesForTest(b), "control seat must keep the base samples");
            int choiceA = search.choose(pickPhaseDecisions.build(game, a), game, a);
            assertTrue(choiceA >= 0, "treated phase search must choose a legal candidate");
            assertTrue(search.extraSampleHits() > 0, "treated phase playout must consume extra samples");
            long afterA = search.extraSampleHits();
            int choiceB = search.choose(pickPhaseDecisions.build(game, b), game, b);
            assertTrue(choiceB >= 0, "control phase search must choose a legal candidate");
            assertEquals(afterA, search.extraSampleHits(), "control seat must not consume extra samples");
        });
    }

    @Test
    void terminalValueRefreshesAwardsForValuation() throws Exception {
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.legacyTerminalNoAwards", "false"), search -> {
            MarsGame game = game();
            game.setMilestones(new ArrayList<>());
            game.setAwards(new ArrayList<>(List.of(
                    new com.terraforming.ares.model.awards.IndustrialistAward())));
            Player a = named(game, "A");
            Player b = named(game, "B");
            a.setSteelIncome(10);
            a.setTitaniumIncome(10);
            b.setSteelIncome(0);
            b.setTitaniumIncome(0);
            MarsGame expectedGame = new MarsGame(game);
            expectedGame.setStateType(StateType.GAME_END, marsContextProvider.provide(expectedGame));
            Player ea = expectedGame.getPlayerByUuid(a.getUuid());
            Player eb = expectedGame.getPlayerByUuid(b.getUuid());
            float expected = (winPointsService.countWinPoints(ea, expectedGame)
                    - winPointsService.countWinPoints(eb, expectedGame)) / 20f;
            assertTrue(expected != 0f, "fixture must make the award change the margin");
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(a.getUuid());
            Method tv = OnePlySearch.class.getDeclaredMethod("terminalValue", MarsGame.class, Player.class, long.class);
            tv.setAccessible(true);
            float actual = (float) tv.invoke(search, copy, me, 4242L);
            assertEquals(expected, actual, 1e-4f,
                    "terminal candidate value must refresh awards on the valuation copy");
        });
    }

    @Test
    void legacyTerminalNoAwardsAppliesOnlyToTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.legacyTerminalNoAwards", "true",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(false).build());
            game.setMilestones(new ArrayList<>());
            game.setAwards(new ArrayList<>(List.of(
                    new com.terraforming.ares.model.awards.IndustrialistAward())));
            Player a = named(game, "A");
            Player b = named(game, "B");
            a.setSteelIncome(10);
            a.setTitaniumIncome(10);
            b.setSteelIncome(0);
            b.setTitaniumIncome(0);
            Method tv = OnePlySearch.class.getDeclaredMethod("terminalValue", MarsGame.class, Player.class, long.class);
            tv.setAccessible(true);
            long before = search.terminalAwardRefreshes();
            MarsGame copyA = new MarsGame(game);
            float treated = (float) tv.invoke(search, copyA, copyA.getPlayerByUuid(a.getUuid()), 4242L);
            assertEquals(0f, treated, 1e-4f,
                    "treated legacy seat must skip award refresh and see zero award margin");
            assertEquals(before, search.terminalAwardRefreshes(),
                    "treated legacy path must not increment corrected award refresh counter");
            MarsGame expectedGame = new MarsGame(game);
            expectedGame.setStateType(StateType.GAME_END, marsContextProvider.provide(expectedGame));
            Player ea = expectedGame.getPlayerByUuid(a.getUuid());
            Player eb = expectedGame.getPlayerByUuid(b.getUuid());
            float expectedForB = (winPointsService.countWinPoints(eb, expectedGame)
                    - winPointsService.countWinPoints(ea, expectedGame)) / 20f;
            MarsGame copyB = new MarsGame(game);
            float control = (float) tv.invoke(search, copyB, copyB.getPlayerByUuid(b.getUuid()), 4242L);
            assertEquals(expectedForB, control, 1e-4f,
                    "control seat must refresh awards on the valuation copy");
            assertTrue(search.terminalAwardRefreshes() > before,
                    "control seat must hit the corrected terminal award refresh path");
        });
    }

    @Test
    void terminalContinuationSimulatesEndgameOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.terminalContinuation", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "DRAFT_CARDS"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            com.terraforming.ares.model.Planet planet = game.getPlanet();
            while (!planet.isOceansMax()) {
                planet.revealOcean();
            }
            while (!planet.isTemperatureMax()) {
                planet.increaseTemperature();
            }
            while (!planet.isOxygenMax()) {
                planet.increaseOxygen();
            }
            game.setMilestones(new ArrayList<>());
            game.setAwards(new ArrayList<>());
            game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
            Player a = named(game, "A");
            Player b = named(game, "B");
            for (Player seat : List.of(a, b)) {
                while (seat.getNextTurn() != null) {
                    seat.removeNextTurn();
                }
            }
            assertTrue(a.getHand().size() > 0, "A must hold cards to sell in endgame");
            b.getHand().getCards().clear();
            b.setMc(0);
            a.setMc(15);
            Method tv = OnePlySearch.class.getDeclaredMethod("terminalValue", MarsGame.class, Player.class, long.class);
            tv.setAccessible(true);
            long before = search.terminalContinuationHits();
            MarsGame copyA = new MarsGame(game);
            float cont = (float) tv.invoke(search, copyA, copyA.getPlayerByUuid(a.getUuid()), 77L);
            assertTrue(search.terminalContinuationHits() > before,
                    "treated seat must simulate terminal continuation");
            assertTrue(cont > 0f, "continuation must price endgame forest purchases, got " + cont);
            long after = search.terminalContinuationHits();
            MarsGame copyB = new MarsGame(game);
            float control = (float) tv.invoke(search, copyB, copyB.getPlayerByUuid(b.getUuid()), 77L);
            assertEquals(after, search.terminalContinuationHits(),
                    "control seat must not run terminal continuation");
            assertEquals(0f, control, 1e-4f,
                    "control seat must keep current-points terminal value (awards cleared, no forests yet)");
        });
    }

    @Test
    void scorePairDeterminizesHiddenDeckUnderDeterminize() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.pairs", "true",
                "ares.agent.search.pairsTop", "2",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.types", "BUILD_CARD"), search -> {
            MarsGame game = game();
            Player a = named(game, "A");
            a.setMc(200);
            a.setHeat(100);
            a.setPlants(100);
            game.setStateType(StateType.BUILD_GREEN_PROJECTS, marsContextProvider.provide(game));
            while (a.getNextTurn() != null) {
                a.removeNextTurn();
            }
            a.getBuilds().clear();
            a.getBuilds().add(new BuildDto(BuildType.GREEN));
            a.getBuilds().add(new BuildDto(BuildType.GREEN));
            List<Integer> drawCards = new ArrayList<>();
            for (String wanted : List.of("AcquiredCompany", "CallistoPenalMines")) {
                for (int id = 1; id < 700; id++) {
                    Card c = cardService.getCard(id);
                    if (c != null && c.getClass().getSimpleName().equals(wanted)) {
                        drawCards.add(id);
                        break;
                    }
                }
            }
            assertEquals(2, drawCards.size(), "fixture draw cards expected");
            a.getHand().addCard(drawCards.get(0));
            a.getHand().addCard(drawCards.get(1));
            Method sp = OnePlySearch.class.getDeclaredMethod("scorePair",
                    MarsGame.class, Player.class, int.class, int.class, long.class);
            sp.setAccessible(true);
            long before = search.pairDeterminizeHits();
            Object score = sp.invoke(search, game, a, drawCards.get(0), drawCards.get(1), 4242L);
            assertNotNull(score, "pair score must be finite for buildable draw cards");
            assertTrue(search.pairDeterminizeHits() > before,
                    "pair scoring must determinize the hidden deck under determinize=true");
        });
    }

    @Test
    void legacyPairUndeterminizedSkipsDeterminizerOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.pairs", "true",
                "ares.agent.search.pairsTop", "2",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.legacyPairUndeterminized", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "BUILD_CARD"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(false).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            for (Player seat : List.of(a, b)) {
                seat.setMc(200);
                seat.setHeat(100);
                seat.setPlants(100);
            }
            game.setStateType(StateType.BUILD_GREEN_PROJECTS, marsContextProvider.provide(game));
            for (Player seat : List.of(a, b)) {
                while (seat.getNextTurn() != null) {
                    seat.removeNextTurn();
                }
                seat.getBuilds().clear();
                seat.getBuilds().add(new BuildDto(BuildType.GREEN));
                seat.getBuilds().add(new BuildDto(BuildType.GREEN));
            }
            List<Integer> drawCards = new ArrayList<>();
            for (String wanted : List.of("AcquiredCompany", "CallistoPenalMines")) {
                for (int id = 1; id < 700; id++) {
                    Card c = cardService.getCard(id);
                    if (c != null && c.getClass().getSimpleName().equals(wanted)) {
                        drawCards.add(id);
                        break;
                    }
                }
            }
            assertEquals(2, drawCards.size(), "fixture draw cards expected");
            for (Player seat : List.of(a, b)) {
                seat.getHand().addCard(drawCards.get(0));
                seat.getHand().addCard(drawCards.get(1));
            }
            Method sp = OnePlySearch.class.getDeclaredMethod("scorePair",
                    MarsGame.class, Player.class, int.class, int.class, long.class);
            sp.setAccessible(true);
            long before = search.pairDeterminizeHits();
            Object treated = sp.invoke(search, game, a, drawCards.get(0), drawCards.get(1), 4242L);
            assertNotNull(treated);
            assertTrue(search.legacyPairHits() > 0,
                    "treated legacy pair path must hit its diagnostic counter");
            assertEquals(before, search.pairDeterminizeHits(),
                    "treated legacy pair path must skip Determinizer");
            Object control = sp.invoke(search, game, b, drawCards.get(0), drawCards.get(1), 4242L);
            assertNotNull(control);
            assertTrue(search.pairDeterminizeHits() > before,
                    "control seat must keep determinized pair scoring");
        });
    }

    @Test
    void applyOnPinsCandidateRandomnessForDeckRefill() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.types", "STANDARD_ACTION"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION).expansion(Expansion.INFRASTRUCTURE)
                    .dummyHand(false).build());
            Player a = named(game, "A");
            a.setHeat(30);
            a.setPlants(30);
            game.getProjectsDeck().getCards().clear();
            long before = search.applyRngHits();
            MarsGame copy1 = new MarsGame(game);
            Player me1 = copy1.getPlayerByUuid(a.getUuid());
            MarsGame copy2 = new MarsGame(game);
            Player me2 = copy2.getPlayerByUuid(a.getUuid());
            assertTrue(search.applyOn(copy1, me1, StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                    DecisionType.STANDARD_ACTION, 4242L));
            assertTrue(search.applyOn(copy2, me2, StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                    DecisionType.STANDARD_ACTION, 4242L));
            assertTrue(search.applyRngHits() > before,
                    "applyOn must pin candidate-application RNG under determinize");
            assertEquals(new ArrayList<>(copy1.getProjectsDeck().getCards()),
                    new ArrayList<>(copy2.getProjectsDeck().getCards()),
                    "same seed must produce the same deck-refill shuffle for both candidate copies");
        });
    }

    @Test
    void legacyApplyRngSkipsPinningOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.determinize", "true",
                "ares.agent.search.legacyApplyRng", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "STANDARD_ACTION"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(false)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION).expansion(Expansion.INFRASTRUCTURE)
                    .dummyHand(false).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            for (Player seat : List.of(a, b)) {
                seat.setHeat(30);
                seat.setPlants(30);
            }
            game.getProjectsDeck().getCards().clear();
            long fixedBefore = search.applyRngHits();
            MarsGame copyA = new MarsGame(game);
            assertTrue(search.applyOn(copyA, copyA.getPlayerByUuid(a.getUuid()),
                    StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                    DecisionType.STANDARD_ACTION, 4242L));
            assertTrue(search.legacyApplyRngHits() > 0,
                    "treated seat must hit the legacy unpinned application RNG path");
            assertEquals(fixedBefore, search.applyRngHits(),
                    "treated legacy path must not hit the pinned path");
            MarsGame copyB = new MarsGame(game);
            assertTrue(search.applyOn(copyB, copyB.getPlayerByUuid(b.getUuid()),
                    StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                    DecisionType.STANDARD_ACTION, 4242L));
            assertTrue(search.applyRngHits() > fixedBefore,
                    "control seat must keep the pinned application RNG path");
        });
    }

    @Test
    void handCriticRoutesHandMenusToMulliganCriticOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.valueModel.mulligan", "C:/ares/runs/value/w1_mulligan",
                "ares.agent.search.handCritic", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "DRAFT_CARDS"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            Decision da = handCardDecisions.build(DecisionType.DRAFT_CARDS, game, a,
                    a.getHand().getCards(), List.of(), false);
            Decision db = handCardDecisions.build(DecisionType.DRAFT_CARDS, game, b,
                    b.getHand().getCards(), List.of(), false);
            long before = search.handCriticHits();
            int ca = search.choose(da, game, a);
            assertTrue(ca >= 0, "treated hand menu must return a legal choice");
            assertTrue(search.handCriticHits() > before,
                    "treated hand menu must use the unmasked mulligan critic");
            long afterA = search.handCriticHits();
            int cb = search.choose(db, game, b);
            assertTrue(cb >= 0, "control hand menu must return a legal choice");
            assertEquals(afterA, search.handCriticHits(),
                    "control seat must keep the masked general critic");
        });
    }

    @Test
    void policyTieBreakAppliesWithinMarginOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.policyTieMargin", "20",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            List<Candidate> options = new ArrayList<>(List.of(
                    new Candidate(1, new float[0]),
                    new Candidate(2, new float[0]),
                    new Candidate(3, new float[0])));
            float[] near = {100f, 90f, 0f};
            long before = search.policyTieHits();
            assertEquals(1, search.policyTieBreak(a, DecisionType.DRAFT_CARDS, options, near, 0, 1, 3),
                    "treated seat must take policy candidate within margin");
            assertTrue(search.policyTieHits() > before, "treated tie break must log liveness");
            long after = search.policyTieHits();
            assertEquals(0, search.policyTieBreak(b, DecisionType.DRAFT_CARDS, options, near, 0, 1, 3),
                    "control seat must keep value candidate");
            assertEquals(after, search.policyTieHits(), "control tie break must not increment");
            float[] far = {100f, 70f, 0f};
            assertEquals(0, search.policyTieBreak(a, DecisionType.DRAFT_CARDS, options, far, 0, 1, 3),
                    "gap above margin must keep value candidate");
            assertEquals(0, search.policyTieBreak(a, DecisionType.DRAFT_CARDS, options, near, 0, 2, 3),
                    "policy stop must not break a card choice");
        });
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.policyTieMargin", "20",
                "ares.agent.search.policyTieTypes", "DRAFT_CARDS",
                "ares.agent.search.seat", "AGENT"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            List<Candidate> options = new ArrayList<>(List.of(
                    new Candidate(1, new float[0]), new Candidate(2, new float[0]), new Candidate(3, new float[0])));
            float[] near = {100f, 90f, 0f};
            assertEquals(1, search.policyTieBreak(a, DecisionType.DRAFT_CARDS, options, near, 0, 1, 3),
                    "listed hand type must use policy tie-break");
            assertEquals(0, search.policyTieBreak(a, DecisionType.BUILD_CARD, options, near, 0, 1, 3),
                    "unlisted type must keep value choice");
        });
    }

    @Test
    void phaseLeafValueSkipsPhaseCriticOnlyOnTreatedSeat() throws Exception {
        withProps(new FixedPolicy(0), Map.of(
                "ares.agent.search.phaseLeafValue", "true",
                "ares.agent.search.determinize", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "PICK_PHASE"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY)
                    .expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.phaseLeafValueApplies(a), "treated seat must skip phase critic on phase leaf");
            assertFalse(search.phaseLeafValueApplies(b), "control seat must keep phase critic");
            long before = search.phaseLeafValueHits();
            search.evaluateCandidate(game, a, 1, DecisionType.PICK_PHASE, 7L);
            assertTrue(search.phaseLeafValueHits() > before,
                    "treated PICK_PHASE evaluation must hit phase-leaf value path");
            long afterA = search.phaseLeafValueHits();
            search.evaluateCandidate(game, b, 1, DecisionType.PICK_PHASE, 7L);
            assertEquals(afterA, search.phaseLeafValueHits(),
                    "control PICK_PHASE evaluation must keep phase critic path");
        });
    }

    @Test
    void phaseMatrixRequiresValidConfigAndIsSeatGatedAndLive() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "PICK_PHASE");
            System.setProperty("ares.agent.search.phaseMatrix", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "malformed phaseMatrix must fail loudly");
            System.setProperty("ares.agent.search.phaseMatrix", "true");
            System.setProperty("ares.agent.search", "off");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "phaseMatrix=true with search off must fail loudly");
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "phaseMatrix=true without PICK_PHASE in search.types must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }
        withProps(new FixedPolicy(0), Map.of("ares.agent.search.phaseMatrix", "round",
                "ares.agent.search.seat", "AGENT", "ares.agent.search.types", "PICK_PHASE"), search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            game.setStateType(StateType.PICK_PHASE, marsContextProvider.provide(game));
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.phaseMatrixApplies(a), "treated AGENT seat must use phase matrix");
            assertFalse(search.phaseMatrixApplies(b), "control AGENT_V2 seat must not use phase matrix");
            Decision da = pickPhaseDecisions.build(game, a);
            int ia = search.choose(da, game, a);
            assertTrue(ia >= 0 && ia < da.candidates().size(), "phase matrix must return a legal choice");
            assertEquals(1, search.phaseMatrixHits(), "treated PICK_PHASE must run matrix once");
            Decision db = pickPhaseDecisions.build(game, b);
            int ib = search.choose(db, game, b);
            assertTrue(ib >= 0 && ib < db.candidates().size(), "control seat must still choose a legal phase");
            assertEquals(1, search.phaseMatrixHits(), "control seat must not run the phase matrix");
        });
    }

    @Test
    void liveCompletionRequiresValidConfigAndRunsLiveInputPaymentAndBlueChoicesOnTreatedSeat() throws Exception {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : PROPS) {
            before.put(name, System.getProperty(name));
            System.clearProperty(name);
        }
        try {
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.valueModel", MODEL.toString());
            System.setProperty("ares.agent.search.types", "BUILD_CARD");
            System.setProperty("ares.agent.search.liveCompletion", "bogus");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "malformed liveCompletion must fail loudly");
            System.setProperty("ares.agent.search.liveCompletion", "true");
            System.setProperty("ares.agent.search", "off");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "liveCompletion=true with search off must fail loudly");
            System.setProperty("ares.agent.search", "oneply");
            System.setProperty("ares.agent.search.types", "STANDARD_ACTION");
            assertThrows(IllegalStateException.class, () -> searchWith(new FixedPolicy(0)),
                    "liveCompletion=true without BUILD_CARD/PERFORM_BLUE_ACTION must fail loudly");
        } finally {
            for (String name : PROPS) {
                if (before.get(name) == null) System.clearProperty(name);
                else System.setProperty(name, before.get(name));
            }
        }

        Map<String, String> extra = Map.of("ares.agent.search.liveCompletion", "true",
                "ares.agent.search.seat", "AGENT",
                "ares.agent.search.types", "PERFORM_BLUE_ACTION,BLUE_INPUT,BUILD_CARD,BUILD_INPUT,BUILD_PAYMENT");
        withProps(new FixedPolicy(0), extra, search -> {
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT_V2))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true).build());
            Player a = named(game, "A");
            Player b = named(game, "B");
            assertTrue(search.liveCompletionApplies(a), "treated AGENT seat must use live completion");
            assertFalse(search.liveCompletionApplies(b), "control AGENT_V2 seat must stay on the incumbent completion");

            game.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(game));
            for (Player p : game.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) {
                    p.removeNextTurn();
                }
                p.getBuilds().clear();
            }
            a.setHeat(7);
            // Find a real active blue card with a multi-option input (Power Infrastructure: heat amount 1..heat).
            Card power = null;
            for (int id = 1; id < 600; id++) {
                Card c = cardService.getCard(id);
                if (c != null && c.getCardMetadata() != null
                        && c.getCardMetadata().getCardAction() == CardAction.POWER_INFRASTRUCTURE) {
                    power = c;
                    break;
                }
            }
            assertNotNull(power, "Power Infrastructure fixture must exist");
            a.getPlayed().addCard(power.getId());
            MarsGame blueCopy = new MarsGame(game);
            assertTrue(search.applyOn(blueCopy, blueCopy.getPlayerByUuid(a.getUuid()), power.getId(),
                    DecisionType.PERFORM_BLUE_ACTION, 7L), "blue action afterstate must apply");
            assertTrue(search.liveCompletionBlueActions() >= 1, "live blue action completion must run");
            assertTrue(search.liveCompletionBlueSlots() >= 1, "live blue input ranking must run on the treated seat");

            // Build payment parity on the same treated seat: Helion Space Station offers multiple heat/MC plans.
            MarsGame buildGame = game();
            buildGame.setStateType(StateType.PERFORM_BLUE_ACTION, marsContextProvider.provide(buildGame));
            for (Player p : buildGame.getPlayerUuidToPlayer().values()) {
                while (p.getNextTurn() != null) {
                    p.removeNextTurn();
                }
                p.getBuilds().clear();
            }
            Player builder = named(buildGame, "A");
            builder.setSelectedCorporationCard(10000);
            builder.getPlayed().addCard(10000);
            builder.getBuilds().add(new BuildDto(BuildType.GREEN));
            builder.setMc(14);
            builder.setHeat(30);
            builder.getHand().getCards().clear();
            builder.getHand().addCard(189);
            MarsGame buildCopy = new MarsGame(buildGame);
            assertTrue(search.applyOn(buildCopy, buildCopy.getPlayerByUuid(builder.getUuid()), 189,
                    DecisionType.BUILD_CARD, 7L), "build afterstate must apply");
            assertTrue(search.liveCompletionBuilds() >= 1, "live build completion must run");
            assertTrue(search.liveCompletionPayments() >= 1, "live payment ranking must run for a multi-plan build");
        });
    }
}
