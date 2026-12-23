package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Flags that were silently doing nothing (found by the 29/11 review of the plan; L279 is the same class of miss).
 * <p>
 * The depth-2 line was credited with a 62 % champion while `tree.turn` returned -1 on every decision. The same review
 * found three more silent no-ops: `pairs` and the junk gate live inside the rank block (`rank=false` disables both), and
 * a payment menu is never ranked when only the SECOND critic set (`valueModel2`) is configured. A no-op must fail at
 * startup, not after a 4 000-game measurement.
 */
class SearchConfigLivenessTest extends EngineTestBase {

    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");

    private static final String[] TOUCHED = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.search.types", "ares.agent.search.rank", "ares.agent.search.pairs",
            "ares.agent.search.junkGate", "ares.agent.search.tree", "ares.agent.search.playout",
            "ares.agent.search.policyChoice", "ares.agent.search.phasePlayout",
            "ares.agent.search.opponentPick",
            "ares.agent.search.junkGateExtra", "ares.agent.search.playoutExtra",
            "ares.agent.search.corpPlayout", "ares.agent.search.corpPlayoutRounds",
            "ares.agent.search.tree", "ares.agent.search.treeProbe", "ares.agent.search.treatPolicy",
            "ares.agent.search.pairsTop", "ares.agent.search.pairsProbe", "ares.agent.search.seat",
            "ares.agent.search.bluePairs", "ares.agent.search.bluePairsTop",
            "ares.agent.search.blueStopValueGate",
            "ares.agent.search.innerParity", "ares.agent.search.liveCompletion",
            "ares.agent.search.fullOpponentObs",
            "ares.agent.search.shuffle", "ares.agent.search.fullTypes", "ares.agent.search.horizon",
            "ares.agent.search.horizonTypes", "ares.agent.search.determinize",
            "ares.agent.search.determinizeSamples", "ares.agent.search.batch",
            "ares.agent.models", "ares.agent.models2",
            "ares.agent.search.tree.turn", "ares.agent.search.tree.depth", "ares.agent.search.tree.breadth",
            "ares.agent.search.tree.iterations",
            // Plan round 19 generator-only stop-explore flag and every property its parser/conflict checks read.
            "ares.agent.explore.stop", "ares.agent.explore", "ares.agent.explore.guided",
            "ares.agent.buildAlways", "ares.agent.preferIncome", "ares.agent.planRandom", "ares.agent.planNudges",
            "ares.agent.preferCards", "ares.agent.preferCardBit", "ares.agent.preferColor", "ares.agent.preferTag",
            "ares.agent.preferSet", "ares.agent.buildChoice", "ares.agent.generation.saveAbove",
            "ares.agent.preferActiveCards2", "ares.agent.preferPhase", "ares.agent.preferPhase2",
            "ares.agent.preferPhaseRate", "ares.agent.phaseProfile", "ares.agent.phaseProfileRate",
            "ares.agent.phaseProfileWhen", "ares.agent.phaseProfile2", "ares.agent.phaseProfile2ByRound",
            "ares.agent.pressBlueActions", "ares.agent.preferCorporation", "ares.agent.preferTagSeat"};

    @Autowired ObservationBuilder observationBuilder;
    @Autowired NeuralPolicy neuralPolicy;
    @Autowired BuildInputDecisions buildInputDecisions;
    @Autowired BuildPaymentDecisions buildPaymentDecisions;
    @Autowired BlueInputDecisions blueInputDecisions;
    @Autowired BlueActionDecisions blueActionDecisions;
    @Autowired HandCardDecisions handCardDecisions;
    @Autowired AiTurnService aiTurnService;
    @Autowired CardService cardService;
    @Autowired StateTransitionService stateTransitionService;
    @Autowired PickPhaseProcessor pickPhaseProcessor;
    @Autowired PickCorporationProcessor pickCorporationProcessor;
    @Autowired CorporationDecisions corporationDecisions;
    @Autowired CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    @Autowired SimulationProcessorService simulation;
    @Autowired WinPointsService winPointsService;
    @Autowired AiCardBuildParamsService buildParamsService;
    @Autowired AiCardActionHelper actionHelper;
    @Autowired com.terraforming.ares.services.CardResourceService cardResourceService;
    @Autowired PickPhaseDecisions pickPhaseDecisions;

    private OnePlySearch make() {
        return new OnePlySearch(observationBuilder, neuralPolicy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, blueActionDecisions, handCardDecisions, aiTurnService, cardService, stateTransitionService,
                pickPhaseProcessor, pickCorporationProcessor, corporationDecisions, collectIncomeTurnProcessor,
                simulation, winPointsService, buildParamsService, actionHelper, cardResourceService, pickPhaseDecisions);
    }

    /** Runs {@code body} with the given agent properties, restoring the previous values afterwards. */
    private void withProps(Map<String, String> props, Runnable body) {
        Map<String, String> before = new LinkedHashMap<>();
        for (String name : TOUCHED) {
            before.put(name, System.getProperty(name));
        }
        try {
            for (String name : TOUCHED) {
                System.clearProperty(name);
            }
            props.forEach(System::setProperty);
            body.run();
        } finally {
            for (String name : TOUCHED) {
                String value = before.get(name);
                if (value == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, value);
                }
            }
        }
    }

    private static Map<String, String> base(String types) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", MODEL.toString());
        props.put("ares.agent.search.types", types);
        return props;
    }

    @Test
    void opponentPickPolicyWithoutAPhaseModelIsRejected() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Assumptions.assumeFalse(neuralPolicy.hasModel(DecisionType.PICK_PHASE)
                        || neuralPolicy.hasStrongModel(DecisionType.PICK_PHASE),
                "a PICK_PHASE policy head is loaded in this context: the no-head case is unreachable here");
        Map<String, String> props = base("PICK_PHASE");
        props.put("ares.agent.search.opponentPick", "POLICY");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "opponentPick=POLICY with no PICK_PHASE head would silently fall back to UNIFORM (the no-op rule)");
            assertTrue(e.getMessage().contains("opponentPick"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void pairsWithRankFalseIsRejectedInsteadOfSilentlyIgnored() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.rank", "false");
        props.put("ares.agent.search.pairs", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "rank=false silently disables pairs: the pairs block is inside the rank block (review 29/11)");
            assertTrue(e.getMessage().contains("pairs"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void junkGateWithRankFalseIsRejectedInsteadOfSilentlyIgnored() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.rank", "false");
        props.put("ares.agent.search.junkGate", "MULLIGAN");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "rank=false silently disables the junk gate: the decision is inside the rank block");
            assertTrue(e.getMessage().contains("junkGate"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void pairsWithTheTreeOnBuildCardIsRejected() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.rank", "true");
        props.put("ares.agent.search.pairs", "true");
        props.put("ares.agent.search.tree", "BUILD_CARD");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "the tree returns before the pairs block: pairs=true with tree=BUILD_CARD is a silent no-op");
            assertTrue(e.getMessage().contains("pairs"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void playoutExtraWithTheTreeOnTheSameMenuIsRejected() {
        // Critic round 7: `playoutExtra` was a static final never printed and never dead-flag-checked; on a tree menu the
        // tree's leaf is score(), never the playout, so the additive playout would silently do nothing.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.playoutExtra", "BUILD_CARD");
        props.put("ares.agent.search.tree", "BUILD_CARD");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "playoutExtra on a tree menu is a silent no-op: the tree returns before the playout branch");
            assertTrue(e.getMessage().contains("playoutExtra"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void corpPlayoutRoundsWithoutTheFlagIsRejected() {
        // Review 40: a round count set while corpPlayout=false would silently do nothing.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("PICK_CORPORATION");
        props.put("ares.agent.search.corpPlayoutRounds", "2");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "corpPlayoutRounds without corpPlayout is a dead option");
            assertTrue(e.getMessage().contains("corpPlayoutRounds"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void corpPlayoutWithoutPickCorporationInTypesIsRejected() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.corpPlayout", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "corpPlayout without PICK_CORPORATION in search.types would never fire");
            assertTrue(e.getMessage().contains("PICK_CORPORATION"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void treeAndPlayoutOnPickCorporationAreRejectedAsSilentNoOps() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("PICK_CORPORATION");
        props.put("ares.agent.search.tree", "PICK_CORPORATION");
        withProps(props, () -> {
            IllegalStateException e1 = assertThrows(IllegalStateException.class, this::make,
                    "tree=PICK_CORPORATION never reaches the tree: chooseCorporation has its own leaf");
            assertTrue(e1.getMessage().contains("PICK_CORPORATION"), "the failure must name the dead flag: " + e1.getMessage());
        });
        Map<String, String> props2 = base("PICK_CORPORATION");
        props2.put("ares.agent.search.playoutExtra", "PICK_CORPORATION");
        withProps(props2, () -> {
            IllegalStateException e2 = assertThrows(IllegalStateException.class, this::make,
                    "playoutExtra=PICK_CORPORATION would silently do nothing; corpPlayout is the named path");
            assertTrue(e2.getMessage().contains("PICK_CORPORATION"), "the failure must name the dead flag: " + e2.getMessage());
        });
    }

    @Test
    void treeTypeOutsideSearchTypesIsRejected() {
        // Review 41: tree=PERFORM_BLUE_ACTION with BUILD_CARD-only search.types would never reach the tree.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.tree", "PERFORM_BLUE_ACTION");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "tree type not in search.types is a silent no-op");
            assertTrue(e.getMessage().contains("PERFORM_BLUE_ACTION"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void treeProbeWithoutTreeOrWithoutTreeTurnIsRejected() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("PERFORM_BLUE_ACTION");
        props.put("ares.agent.search.treeProbe", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "treeProbe with an empty tree has nothing to probe");
            assertTrue(e.getMessage().contains("treeProbe"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> props2 = base("PERFORM_BLUE_ACTION");
        props2.put("ares.agent.search.tree", "PERFORM_BLUE_ACTION");
        props2.put("ares.agent.search.treeProbe", "true");
        withProps(props2, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "treeProbe requires tree.turn=true (rootSeeds is computed only on the line path)");
            assertTrue(e.getMessage().contains("treeProbe"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void treatPolicyMatchingNoLoadedPolicyIsRejected() {
        // Review 41: zero_world_treat/RUN.json still names zero_world paths, so a preflight without the models override
        // had treatPolicy matching no seat; the constructor must refuse that loudly.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.treatPolicy", "C:/ares/bundles/zero_world_treat/models/policy");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "treatPolicy matching neither loaded policy path would silently treat no seat");
            assertTrue(e.getMessage().contains("treatPolicy"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void pairsTopRequiresPairsAndASeatGate() {
        // Review 41: pairsTop needs pairs=true; a global pairsTop!=2 without treatPolicy/search.seat would treat both seats
        // symmetrically (a self-pair mirror).
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.pairsTop", "3");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "pairsTop without pairs=true would never run");
            assertTrue(e.getMessage().contains("pairsTop"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> props2 = base("BUILD_CARD");
        props2.put("ares.agent.search.pairs", "true");
        props2.put("ares.agent.search.pairsTop", "3");
        withProps(props2, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "global pairsTop=3 without a seat gate is a symmetric mirror");
            assertTrue(e.getMessage().contains("pairsTop"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void pairsTopWithProjectBuildsIsRejected() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.pairs", "true");
        props.put("ares.agent.search.pairsTop", "3");
        props.put("ares.agent.search.seat", "AGENT");
        props.put("ares.agent.search.projectBuilds", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "pairs with projectBuilds is a no-op because the pair block requires !projectBuilds");
            assertTrue(e.getMessage().contains("projectBuilds"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void pairsProbeRequiresAPairsTopAboveTwo() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.pairs", "true");
        props.put("ares.agent.search.seat", "AGENT");
        props.put("ares.agent.search.pairsProbe", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "pairsProbe with pairsTop=2 cannot observe any change");
            assertTrue(e.getMessage().contains("pairsProbe"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void bluePairsRequiresSearchOnSeatGateBlueTypeRankAndDeterminize() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> off = base("PERFORM_BLUE_ACTION");
        off.put("ares.agent.search", "off");
        off.put("ares.agent.valueModel", MODEL.toString());
        off.put("ares.agent.search.bluePairs", "true");
        withProps(off, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs with search off");
            assertTrue(e.getMessage().contains("bluePairs"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> noGate = base("PERFORM_BLUE_ACTION");
        noGate.put("ares.agent.search.bluePairs", "true");
        noGate.put("ares.agent.search.determinize", "true");
        withProps(noGate, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs needs a seat gate");
            assertTrue(e.getMessage().contains("bluePairs"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> noType = base("BUILD_CARD");
        noType.put("ares.agent.search.bluePairs", "true");
        noType.put("ares.agent.search.seat", "AGENT");
        noType.put("ares.agent.search.determinize", "true");
        withProps(noType, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs without blue type");
            assertTrue(e.getMessage().contains("bluePairs") || e.getMessage().contains("PERFORM_BLUE_ACTION"),
                    "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> noRank = base("PERFORM_BLUE_ACTION");
        noRank.put("ares.agent.search.bluePairs", "true");
        noRank.put("ares.agent.search.seat", "AGENT");
        noRank.put("ares.agent.search.determinize", "true");
        noRank.put("ares.agent.search.rank", "false");
        withProps(noRank, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs with rank=false");
            assertTrue(e.getMessage().contains("bluePairs"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> noShuffle = base("PERFORM_BLUE_ACTION");
        noShuffle.put("ares.agent.search.bluePairs", "true");
        noShuffle.put("ares.agent.search.seat", "AGENT");
        noShuffle.put("ares.agent.search.determinize", "true");
        noShuffle.put("ares.agent.search.shuffle", "true");
        withProps(noShuffle, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs with shuffle=true");
            assertTrue(e.getMessage().contains("bluePairs"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> noDet = base("PERFORM_BLUE_ACTION");
        noDet.put("ares.agent.search.bluePairs", "true");
        noDet.put("ares.agent.search.seat", "AGENT");
        withProps(noDet, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairs requires determinize=true");
            assertTrue(e.getMessage().contains("bluePairs"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> badTop = base("PERFORM_BLUE_ACTION");
        badTop.put("ares.agent.search.bluePairs", "true");
        badTop.put("ares.agent.search.seat", "AGENT");
        badTop.put("ares.agent.search.determinize", "true");
        badTop.put("ares.agent.search.bluePairsTop", "5");
        withProps(badTop, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairsTop out of range");
            assertTrue(e.getMessage().contains("bluePairsTop"), "the failure must name the dead flag: " + e.getMessage());
        });
        Map<String, String> orphanTop = base("PERFORM_BLUE_ACTION");
        orphanTop.put("ares.agent.search.bluePairsTop", "3");
        withProps(orphanTop, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make, "bluePairsTop without bluePairs");
            assertTrue(e.getMessage().contains("bluePairsTop"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void bluePairsValidOneSeatConfigConstructs() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("PERFORM_BLUE_ACTION");
        props.put("ares.agent.search.bluePairs", "true");
        props.put("ares.agent.search.bluePairsTop", "2");
        props.put("ares.agent.search.seat", "AGENT");
        props.put("ares.agent.search.determinize", "true");
        withProps(props, () -> assertDoesNotThrow(this::make, "a valid one-seat bluePairs config must construct"));
    }

    @Test
    void theDepthFlagsWithoutTheLineAreRejected() {
        // 12/12 (L701): the PICK_PHASE "depth pilot" ran tree.turn=false, where depth/breadth/iterations are read only under
        // tree.turn and never used - the flat PUCT was measured as if it were a depth-2 line. L279's class, still live.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.tree", "BUILD_CARD");
        props.put("ares.agent.search.tree.turn", "false");
        props.put("ares.agent.search.tree.depth", "2");
        props.put("ares.agent.search.tree.breadth", "3");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "tree.depth with tree.turn=false is inert: the flat PUCT runs and the config looks like a line");
            assertTrue(e.getMessage().contains("tree.turn"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void thePhaseTreeWithThePhasePlayoutIsRejected() {
        // The tree returns before the rank block, where the phase round playout lives (+5.9, the only winning deepening):
        // tree=PICK_PHASE with phasePlayout=true silently drops it, so the treatment would measure a removal.
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("PICK_PHASE");
        props.put("ares.agent.search.tree", "PICK_PHASE");
        props.put("ares.agent.search.phasePlayout", "true");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "the phase playout lives inside the rank block the tree returns before");
            assertTrue(e.getMessage().contains("phasePlayout"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void junkGateExtraWithRankFalseIsRejectedInsteadOfSilentlyIgnored() {
        // The additive, one-seated gate (`junkGateExtra`, the `playoutExtra` pattern) lives inside the rank block like the
        // global one: with `rank=false` it could never fire, so the constructor must refuse (L280's class, review 20).
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.search.rank", "false");
        props.put("ares.agent.search.junkGateExtra", "SELL_CARDS_LAST_ROUND");
        withProps(props, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "rank=false silently disables junkGateExtra: the gate is decided inside the rank block");
            assertTrue(e.getMessage().contains("junkGateExtra"), "the failure must name the dead flag: " + e.getMessage());
        });
    }

    @Test
    void theSecondCriticAloneRanksThePaymentMenu() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> props = base("BUILD_PAYMENT");
        props.put("ares.agent.valueModel", "");
        props.put("ares.agent.valueModel2", MODEL.toString());
        withProps(props, () -> {
            OnePlySearch search = make();
            assertTrue(search.hasCritic(), "valueModel2 alone must be a critic, not an empty search");
            assertTrue(search.ranksPayments(),
                    "valueModel2 alone must rank payments; the guard used to test only the first critic set");
        });
    }

    @Test
    void theProductAndChampionConfigurationsStillConstruct() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        Map<String, String> product = base("BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                + "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,"
                + "BUILD_INPUT,MULLIGAN");
        product.put("ares.agent.search.pairs", "true");
        product.put("ares.agent.search.junkGate", "MULLIGAN");
        product.put("ares.agent.search.playout", "MULLIGAN");
        product.put("ares.agent.search.phasePlayout", "true");
        withProps(product, () -> assertDoesNotThrow(this::make, "the product config must not be rejected"));

        Map<String, String> champion = base("BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                + "DISCARD_CARDS,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN");
        champion.put("ares.agent.search.rank", "false");
        // The tree returns before the rank block, so a tree on PICK_PHASE DISCARDS the phase round playout; the fixture now
        // declares the replacement instead of relying on the silent drop (the served bundle has no tree and keeps it on).
        champion.put("ares.agent.search.phasePlayout", "false");
        champion.put("ares.agent.search.tree", "BUILD_CARD,PICK_PHASE");
        withProps(champion, () -> assertDoesNotThrow(this::make,
                "the flat-PUCT champion (rank=false, no pairs/junk, tree on two menus, playout declared replaced) must construct"));
    }

    private String makeCapturingStdout(Map<String, String> props) {
        final String[] captured = {""};
        withProps(props, () -> {
            PrintStream old = System.out;
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            try {
                System.setOut(new PrintStream(buffer, true, StandardCharsets.UTF_8));
                make();
            } finally {
                System.setOut(old);
            }
            captured[0] = buffer.toString(StandardCharsets.UTF_8);
        });
        return captured[0];
    }

    @Test
    void stopExploreValidConfigPrintsStartupLineAndDefaultOffIsSilent() {
        assertTrue(Files.isDirectory(MODEL), "the local V3' value model is required for this instrument check");
        Map<String, String> on = base("BUILD_CARD");
        on.put("ares.agent.explore.stop", "BUILD_CARD:0.15");
        String out = makeCapturingStdout(on);
        assertTrue(out.contains("[SEARCH] explore stop BUILD_CARD p=0.150"),
                "valid generator-only stop exploration must print its exact startup line: " + out);
        String off = makeCapturingStdout(base("BUILD_CARD"));
        assertFalse(off.contains("[SEARCH] explore stop BUILD_CARD"),
                "default absent flag must be bit-identical/silent about stop exploration");
    }

    @Test
    void stopExploreBadValuesModesTypesAndConflictsAreRejectedLoudly() {
        assertTrue(Files.isDirectory(MODEL), "the local V3' value model is required for this instrument check");
        for (String bad : new String[]{"BUILD_CARD", "BUILD_CARD:", "BUILD_CARD:0", "BUILD_CARD:-0.1",
                "BUILD_CARD:1.5", "BUILD_CARD:NaN", "BUILD_CARD:Infinity", "PICK_PHASE:0.15",
                "BUILD_CARD:0.1,PICK_PHASE:0.1", "BUILD_CARD:0.1:0.2", "BUILD_CARD:abc"}) {
            Map<String, String> props = base("BUILD_CARD");
            props.put("ares.agent.explore.stop", bad);
            withProps(props, () -> {
                IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                        "bad explore.stop must be refused: " + bad);
                assertTrue(e.getMessage().contains("ares.agent.explore.stop"),
                        "failure must name the flag: " + e.getMessage());
            });
        }
        Map<String, String> off = base("BUILD_CARD");
        off.put("ares.agent.search", "off");
        off.put("ares.agent.explore.stop", "BUILD_CARD:0.15");
        withProps(off, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "explore.stop with search=off is a dead flag");
            assertTrue(e.getMessage().contains("ares.agent.explore.stop"), e.getMessage());
        });
        Map<String, String> noType = base("PICK_PHASE");
        noType.put("ares.agent.explore.stop", "BUILD_CARD:0.15");
        withProps(noType, () -> {
            IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                    "explore.stop without BUILD_CARD in search.types is a dead flag");
            assertTrue(e.getMessage().contains("ares.agent.explore.stop"), e.getMessage());
        });
        Map<String, String> conflicts = new LinkedHashMap<>();
        conflicts.put("ares.agent.explore", "BUILD_CARD:0.1");
        conflicts.put("ares.agent.explore.guided", "BUILD_CARD:0.1");
        conflicts.put("ares.agent.buildAlways", "true");
        conflicts.put("ares.agent.preferIncome", "true");
        conflicts.put("ares.agent.planRandom", "true");
        conflicts.put("ares.agent.planNudges", "true");
        conflicts.put("ares.agent.preferCards", "12");
        conflicts.put("ares.agent.preferCardBit", "3");
        conflicts.put("ares.agent.preferColor", "green");
        conflicts.put("ares.agent.preferTag", "science");
        conflicts.put("ares.agent.preferSet", "draft");
        conflicts.put("ares.agent.buildChoice", "legacy");
        conflicts.put("ares.agent.generation.saveAbove", "5");
        conflicts.put("ares.agent.preferActiveCards2", "true");
        conflicts.put("ares.agent.preferPhase", "1:0.2");
        conflicts.put("ares.agent.preferPhase2", "1:0.2");
        conflicts.put("ares.agent.preferPhaseRate", "0.5");
        conflicts.put("ares.agent.phaseProfile", "1:0.2");
        conflicts.put("ares.agent.phaseProfileRate", "0.5");
        conflicts.put("ares.agent.phaseProfileWhen", "3:0.1");
        conflicts.put("ares.agent.phaseProfile2", "1:0.2");
        conflicts.put("ares.agent.phaseProfile2ByRound", "1:0.2");
        conflicts.put("ares.agent.pressBlueActions", "true");
        conflicts.put("ares.agent.preferCorporation", "0");
        conflicts.put("ares.agent.preferTagSeat", "AGENT");
        for (Map.Entry<String, String> conflict : conflicts.entrySet()) {
            Map<String, String> props = base("BUILD_CARD");
            props.put("ares.agent.explore.stop", "BUILD_CARD:0.15");
            props.put(conflict.getKey(), conflict.getValue());
            withProps(props, () -> {
                IllegalStateException e = assertThrows(IllegalStateException.class, this::make,
                        "explore.stop conflicts with " + conflict.getKey());
                assertTrue(e.getMessage().contains("ares.agent.explore.stop")
                                && e.getMessage().contains(conflict.getKey()),
                        "failure must name explore.stop and " + conflict.getKey() + ": " + e.getMessage());
            });
        }
    }

    @Test
    void stopExploreHelperSemanticsCountersAndBusyGuard() throws Exception {
        assertTrue(Files.isDirectory(MODEL), "the local V3' value model is required for this instrument check");
        Decision cardMenu = new Decision(DecisionType.BUILD_CARD, "p", new float[]{0f}, List.of(
                new Candidate(10, new float[]{0f}), new Candidate(BuildCardDecisions.STOP, new float[]{0f})));
        Decision stopOnly = new Decision(DecisionType.BUILD_CARD, "p", new float[]{0f}, List.of(
                new Candidate(BuildCardDecisions.STOP, new float[]{0f})));
        Decision noStop = new Decision(DecisionType.BUILD_CARD, "p", new float[]{0f}, List.of(
                new Candidate(10, new float[]{0f}), new Candidate(11, new float[]{0f})));
        Decision otherType = new Decision(DecisionType.STANDARD_ACTION, "p", new float[]{0f}, List.of(
                new Candidate(10, new float[]{0f}), new Candidate(0, new float[]{0f})));

        Map<String, String> props = base("BUILD_CARD");
        props.put("ares.agent.explore.stop", "BUILD_CARD:0.15");
        withProps(props, () -> {
            OnePlySearch search = make();
            assertEquals(-1, search.stopExploreChoice(cardMenu, 0.5), "roll above p must not fire");
            assertEquals(1, search.stopExploreOfferedCount());
            assertEquals(0, search.stopExploreFiredCount());
            assertEquals(1, search.stopExploreChoice(cardMenu, 0.1), "roll below p must return the STOP index");
            assertEquals(2, search.stopExploreOfferedCount());
            assertEquals(1, search.stopExploreFiredCount());
            assertEquals(-1, search.stopExploreChoice(otherType, 0.0), "non-BUILD_CARD is not counted");
            assertEquals(-1, search.stopExploreChoice(stopOnly, 0.0), "STOP-only menu is not counted");
            assertEquals(-1, search.stopExploreChoice(noStop, 0.0), "menu without STOP is not counted");
            assertEquals(2, search.stopExploreOfferedCount());
            assertEquals(1, search.stopExploreFiredCount());
            try {
                Field field = OnePlySearch.class.getDeclaredField("busy");
                field.setAccessible(true);
                @SuppressWarnings("unchecked")
                ThreadLocal<Boolean> busy = (ThreadLocal<Boolean>) field.get(search);
                busy.set(Boolean.TRUE);
                try {
                    assertEquals(-1, search.stopExploreChoice(cardMenu, 0.0), "busy hypothetical rollout must skip");
                } finally {
                    busy.set(Boolean.FALSE);
                }
            } catch (ReflectiveOperationException error) {
                throw new AssertionError(error);
            }
            assertEquals(2, search.stopExploreOfferedCount());
            assertEquals(1, search.stopExploreFiredCount());
        });

        Map<String, String> certain = base("BUILD_CARD");
        certain.put("ares.agent.explore.stop", "BUILD_CARD:1.0");
        withProps(certain, () -> {
            OnePlySearch search = make();
            assertEquals(1, search.stopExploreChoice(cardMenu), "p=1 must return STOP via the exact helper");
            assertEquals(1, search.stopExploreOfferedCount());
            assertEquals(1, search.stopExploreFiredCount());
        });

        withProps(base("BUILD_CARD"), () -> {
            OnePlySearch search = make();
            assertEquals(-1, search.stopExploreChoice(cardMenu, 0.0), "default off must always return -1");
            assertEquals(0, search.stopExploreOfferedCount());
            assertEquals(0, search.stopExploreFiredCount());
        });
    }
}
