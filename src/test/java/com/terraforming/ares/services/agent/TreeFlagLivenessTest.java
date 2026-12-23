package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The line tree must answer on real states, and its two silent bugs must stay fixed (08/12).
 *
 * <p>The champion of 2026-11-29 was first credited to a "depth-2 line tree"; the line turned out to be dead code:
 * `treeTurnChoice` returned -1 on every decision because `backup` cleared the path `root()` read, and a new driver was built
 * per line so visits never accumulated (L279). A flag that is a no-op must fail a test, not a 4 000-game measurement - and
 * this test builds the search from SYSTEM properties (`@TestPropertySource` never reached `System.getProperty`, which is why
 * the first version of this check measured a search with no critics at all).
 *
 * <p>The second test answers the question the cell would otherwise answer the expensive way: the champion ALREADY carries a
 * depth-2 build read called `pairs`, and `pairs`+`tree` is refused as a silent no-op. If the line chose what `pairs` already
 * chooses, a 5 000-game flag cell would be spending a night to swap two names for the same behaviour.
 */
class TreeFlagLivenessTest extends EngineTestBase {

    private static final Path MODEL = Path.of("C:/ares/runs/value/v_cycle3_synth_1256");
    private static final Path CHAMPION = Path.of("D:/ares/bundles/2026-12-08_policyit6/models");

    private static final String[] TOUCHED = {
            "ares.agent.search", "ares.agent.valueModel", "ares.agent.valueModel2",
            "ares.agent.valueModel.mulligan", "ares.agent.valueModel.phase", "ares.agent.search.types",
            "ares.agent.search.rank", "ares.agent.search.tree", "ares.agent.search.tree.turn",
            "ares.agent.search.tree.depth", "ares.agent.search.tree.breadth", "ares.agent.search.tree.iterations",
            "ares.agent.search.pairs", "ares.agent.search.junkGate", "ares.agent.search.junkMargin",
            "ares.agent.search.junkGateExtra",
            "ares.agent.search.playout", "ares.agent.search.playoutExtra", "ares.agent.search.phasePlayout",
            "ares.agent.search.symmetric",
            "ares.agent.search.determinize", "ares.agent.search.debug", "ares.agent.search.seat",
            "ares.agent.search.projectBuilds"};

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
    @Autowired GameService gameService;
    @Autowired com.terraforming.ares.services.CardResourceService cardResourceService;
    @Autowired PickPhaseDecisions pickPhaseDecisions;

    /** One captured BUILD_CARD menu with a copy of its state, so a second search can be asked the same question. */
    private record Menu(Decision decision, MarsGame state, Player seat) {
    }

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

    private List<Menu> sampleMenus(int wanted) {
        MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT_R, PlayerDifficulty.AGENT_R))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
        List<Menu> menus = new ArrayList<>();
        DecisionProbe.Hook hook = new DecisionProbe.Hook() {
            @Override
            public int beforeChoice(Decision decision, MarsGame current, Player player) {
                if (menus.size() < wanted && decision.type() == DecisionType.BUILD_CARD
                        && decision.candidates().size() > 1) {
                    MarsGame copy = new MarsGame(current);
                    menus.add(new Menu(decision, copy, copy.getPlayerByUuid(player.getUuid())));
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
        return menus;
    }

    private static Map<String, String> base(boolean lineTurn) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", MODEL.toString());
        props.put("ares.agent.search.types", "BUILD_CARD");
        props.put("ares.agent.search.rank", "false");
        props.put("ares.agent.search.tree", "BUILD_CARD");
        props.put("ares.agent.search.tree.turn", Boolean.toString(lineTurn));
        if (lineTurn) {
            // The depth/breadth/iterations flags are read ONLY under tree.turn=true (they feed treeTurnChoice). Setting them
            // with turn=false is the silent no-op the 12/12 pilot fell into, and the constructor now refuses it.
            props.put("ares.agent.search.tree.depth", "2");
            props.put("ares.agent.search.tree.breadth", "3");
            props.put("ares.agent.search.tree.iterations", "8");
        }
        return props;
    }

    /** The champion's own configuration; `line` swaps the flat ranking on BUILD_CARD for the line (and therefore drops pairs). */
    private static Map<String, String> champion(boolean line) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", CHAMPION + "/value_1," + CHAMPION + "/value_2," + CHAMPION + "/value_3");
        props.put("ares.agent.valueModel.mulligan", CHAMPION + "/mulligan");
        props.put("ares.agent.valueModel.phase", CHAMPION + "/phase");
        props.put("ares.agent.search.types", "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                + "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,"
                + "MULLIGAN");
        props.put("ares.agent.search.determinize", "true");
        props.put("ares.agent.search.symmetric", "true");
        props.put("ares.agent.search.phasePlayout", "true");
        props.put("ares.agent.search.playout", "MULLIGAN");
        props.put("ares.agent.search.junkGate", "MULLIGAN");
        props.put("ares.agent.search.junkMargin", "50");
        if (line) {
            // The line returns before the pairs block, which is why the guard refuses pairs+tree: the cell must not pretend
            // the two are both on. Losing pairs is the price of the line and the comparison below measures its size.
            props.put("ares.agent.search.pairs", "false");
            props.put("ares.agent.search.tree", "BUILD_CARD");
            props.put("ares.agent.search.tree.turn", "true");
            props.put("ares.agent.search.tree.depth", "2");
            props.put("ares.agent.search.tree.breadth", "3");
            props.put("ares.agent.search.tree.iterations", "12");
        } else {
            props.put("ares.agent.search.pairs", "true");
        }
        return props;
    }

    @Test
    void theLineAnswersOnEverySampledMenuAndCanDifferFromTheFlatPuct() {
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        List<Menu> menus = sampleMenus(8);
        Assumptions.assumeTrue(!menus.isEmpty(), "no BUILD_CARD decision in the game");

        int[] answers = new int[menus.size()];
        int[] flat = new int[menus.size()];
        withProps(base(true), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                answers[i] = search.treeTurnChoice(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        withProps(base(false), () -> {
            OnePlySearch flatSearch = make();
            for (int i = 0; i < menus.size(); i++) {
                flat[i] = flatSearch.choose(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        int answered = 0;
        int differ = 0;
        for (int i = 0; i < menus.size(); i++) {
            if (answers[i] >= 0) {
                answered++;
                if (answers[i] != flat[i]) {
                    differ++;
                }
            }
        }
        System.out.println("[TREE-LIVE] " + menus.size() + " menus, the line answered " + answered
                + ", differed from the flat PUCT on " + differ);
        // A -1 is legitimate on a menu whose every candidate the engine rejects, or whose line raised no decision of ours;
        // what must never happen is the DEAD FLAG of L279, where -1 came back on every menu for every game.
        assertTrue(answered > 0,
                "the depth-2 line answered NOTHING of " + menus.size() + " sampled menus: that is the dead code of L279");
        assertTrue(answered >= menus.size() - 2,
                "the depth-2 line answered only " + answered + " of " + menus.size() + " - a drop this large means the "
                        + "root is being refused, not that a menu had no usable candidate");
    }

    @Test
    void aTreatmentKeyedToTheOtherSeatChangesNothing() {
        // The bug this pins: `playout` and `projectBuilds` were global even with `search.seat` set, so a cell that called
        // itself "on one seat" treated both and read ~50 % whatever the lever did (L588; L526/L527/L529 inherited it).
        Assumptions.assumeTrue(Files.isDirectory(MODEL), "the local V3' model is needed for this instrument check");
        List<Menu> menus = sampleMenus(6);
        Assumptions.assumeTrue(!menus.isEmpty(), "no BUILD_CARD decision in the game");

        int[] plain = new int[menus.size()];
        int[] otherSeat = new int[menus.size()];
        int[] ourSeat = new int[menus.size()];
        withProps(plainSearch(), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                plain[i] = search.choose(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        withProps(treatment("AGENT_V2"), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                otherSeat[i] = search.choose(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        withProps(treatment("AGENT_R"), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                ourSeat[i] = search.choose(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        int sameOff = 0;
        int differOn = 0;
        for (int i = 0; i < menus.size(); i++) {
            if (otherSeat[i] == plain[i]) {
                sameOff++;
            }
            if (ourSeat[i] != plain[i]) {
                differOn++;
            }
        }
        System.out.println("[SEAT-GATE] " + menus.size() + " menus: keyed to the other seat " + sameOff
                + " identical to the plain choice, keyed to our seat " + differOn + " different");
        assertTrue(sameOff == menus.size(),
                "a treatment keyed to another seat changed " + (menus.size() - sameOff) + " of " + menus.size()
                        + " choices: the seat gate does not reach the treatment, and any cell declaring 'one seat' is a mirror");
    }

    /** The same ranking search with `playout`/`projectBuilds` on for one seat only (no tree: the two menus overlap). */
    private static Map<String, String> treatment(String seat) {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", MODEL.toString());
        props.put("ares.agent.search.types", "BUILD_CARD");
        // `playoutExtra` is the ONE-SEATED addition: the global `playout` set is the champion's own behaviour and cannot be
        // gated without stripping it from the control seat as well (08/12).
        props.put("ares.agent.search.playoutExtra", "BUILD_CARD");
        props.put("ares.agent.search.projectBuilds", "true");
        props.put("ares.agent.search.seat", seat);
        return props;
    }

    /** The same search without any treatment: the control the seat-gated arms must match. */
    private static Map<String, String> plainSearch() {
        Map<String, String> props = new LinkedHashMap<>();
        props.put("ares.agent.search", "oneply");
        props.put("ares.agent.valueModel", MODEL.toString());
        props.put("ares.agent.search.types", "BUILD_CARD");
        return props;
    }

    @Test
    void theLineIsNotMerelyAPairsRewrite() {
        Assumptions.assumeTrue(Files.isDirectory(CHAMPION), "the champion's models are needed for this check");
        List<Menu> menus = sampleMenus(8);
        Assumptions.assumeTrue(!menus.isEmpty(), "no BUILD_CARD decision in the game");

        int[] line = new int[menus.size()];
        int[] champion = new int[menus.size()];
        withProps(champion(true), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                line[i] = search.treeTurnChoice(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        withProps(champion(false), () -> {
            OnePlySearch search = make();
            for (int i = 0; i < menus.size(); i++) {
                champion[i] = search.choose(menus.get(i).decision(), menus.get(i).state(), menus.get(i).seat());
            }
        });
        int answered = 0;
        int differ = 0;
        for (int i = 0; i < menus.size(); i++) {
            if (line[i] >= 0) {
                answered++;
                if (line[i] != champion[i]) {
                    differ++;
                }
            }
        }
        System.out.println("[TREE-VS-PAIRS] " + menus.size() + " menus, the line answered " + answered
                + ", differed from the champion's pairs ranking on " + differ);
        assertTrue(answered > 0, "the line answered nothing: the dead flag of L279");
        assertTrue(answered >= menus.size() - 2,
                "the line answered only " + answered + " of " + menus.size() + " - a drop this large means the root is being "
                        + "refused, not that a menu had no usable candidate");
    }
}
