package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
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
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.BlueInputDecisions;
import com.terraforming.ares.services.agent.BuildInputDecisions;
import com.terraforming.ares.services.agent.BuildPaymentDecisions;
import com.terraforming.ares.services.agent.CorporationDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.ai.helpers.AiCardActionHelper;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Decision-level falsifier of "the flat PUCT picks better phases": on real PICK_PHASE states, score the 1-ply's pick
 * and the tree's pick in the SAME fresh worlds and require a positive paired gap. It answers a question a 2 000-game
 * match cannot: does the allocator choose a better phase, or did the win come from the deck?
 * <p>
 * The evaluation seeds are namespaced away from the tree's allocation seeds (a distinct salt and base), because the tree
 * selected its pick on its own samples; re-scoring it there would be a self-confirming test (29/11 review).
 * <p>
 * Usage: {@code -Dares.agent.search.seed=N --mode phasegap --out FILE.json --states 200 --worlds 4 --games 200}.
 */
@Component
@RequiredArgsConstructor
public class PhaseGap {

    public record Row(int turn, String seat, int onePlyId, int treeId, double gap, double control) {
    }

    public record Report(int states, int games, double divergence, double meanGap, double meanControl,
                         double sdGap, double seGap, String out) {
    }

    private static final long EVAL_BASE = 0x5EED_2026_C0FFEEL;
    private static final int TREE_BUDGET = 32;
    private static final ThreadLocal<Boolean> IN_EVAL = ThreadLocal.withInitial(() -> false);

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final ObservationBuilder observationBuilder;
    private final NeuralPolicy neuralPolicy;
    private final BuildInputDecisions buildInputDecisions;
    private final BuildPaymentDecisions buildPaymentDecisions;
    private final BlueInputDecisions blueInputDecisions;
    private final HandCardDecisions handCardDecisions;
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final StateTransitionService stateTransitionService;
    private final PickPhaseProcessor pickPhaseProcessor;
    private final PickCorporationProcessor pickCorporationProcessor;
    private final CorporationDecisions corporationDecisions;
    private final CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    private final WinPointsService winPointsService;
    private final AiCardBuildParamsService buildParamsService;
    private final AiCardActionHelper actionHelper;

    public Report run(Path out, int statesWanted, int worlds, int maxGames) throws Exception {
        if (Long.parseLong(System.getProperty("ares.agent.search.seed", "0")) == 0) {
            throw new IllegalStateException("phasegap needs -Dares.agent.search.seed: without it the allocation "
                    + "worlds are not reproducible and the evaluation cannot be shown disjoint from them");
        }
        java.util.Map<String, String> before = new java.util.LinkedHashMap<>();
        for (String name : new String[]{"ares.agent.search.tree", "ares.agent.search.tree.budget"}) {
            before.put(name, System.getProperty(name));
        }
        OnePlySearch onePly;
        OnePlySearch tree;
        try {
            System.setProperty("ares.agent.search.tree", "");
            onePly = make();
            System.setProperty("ares.agent.search.tree", "PICK_PHASE");
            System.setProperty("ares.agent.search.tree.budget", Integer.toString(TREE_BUDGET));
            tree = make();
        } finally {
            before.forEach((name, value) -> {
                if (value == null) {
                    System.clearProperty(name);
                } else {
                    System.setProperty(name, value);
                }
            });
        }

        Set<String> seen = new HashSet<>();
        List<Row> rows = new ArrayList<>();
        int games = 0;
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            MarsGame game = newGame();
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || IN_EVAL.get() || decision.type() != DecisionType.PICK_PHASE
                            || decision.candidates().size() < 3 || rows.size() >= statesWanted) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return -1;
                    }
                    IN_EVAL.set(true);
                    try {
                        int onePlyIndex = onePly.choose(decision, current, player);
                        int treeIndex = tree.choose(decision, current, player);
                        if (onePlyIndex < 0 || treeIndex < 0) {
                            return -1;
                        }
                        int onePlyId = decision.candidates().get(onePlyIndex).id();
                        int treeId = decision.candidates().get(treeIndex).id();
                        long allocation = OnePlySearch.allocationSeed(current, player, decision);
                        double gapSum = 0;
                        double controlSum = 0;
                        int used = 0;
                        for (int k = 0; k < worlds; k++) {
                            long seed = OnePlySearch.evaluationSeed(EVAL_BASE,
                                    OnePlySearch.SEED_SALT_EVAL ^ k, current, player, decision);
                            if (seed >= allocation && seed < allocation + TREE_BUDGET) {
                                throw new IllegalStateException("the evaluation world overlaps the allocation stream; "
                                        + "refusing a self-confirming gap");
                            }
                            MarsGame copy = new MarsGame(current);
                            Player me = copy.getPlayerByUuid(player.getUuid());
                            double vOne = onePly.evaluateCandidate(new MarsGame(copy), me, onePlyId,
                                    DecisionType.PICK_PHASE, seed);
                            double vTree = onePly.evaluateCandidate(new MarsGame(copy), me, treeId,
                                    DecisionType.PICK_PHASE, seed);
                            double vControl = onePly.evaluateCandidate(new MarsGame(copy), me, onePlyId,
                                    DecisionType.PICK_PHASE, seed);
                            if (!Double.isFinite(vOne) || !Double.isFinite(vTree) || !Double.isFinite(vControl)) {
                                continue;
                            }
                            gapSum += vTree - vOne;
                            controlSum += vControl - vOne;
                            used++;
                        }
                        if (used > 0) {
                            rows.add(new Row(current.getTurns(), player.getUuid(), onePlyId, treeId,
                                    gapSum / used, controlSum / used));
                        }
                    } finally {
                        IN_EVAL.set(false);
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
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        int n = rows.size();
        double divergence = n == 0 ? 0 : rows.stream().filter(r -> r.onePlyId() != r.treeId()).count() / (double) n;
        double meanGap = rows.stream().mapToDouble(Row::gap).average().orElse(0);
        double meanControl = rows.stream().mapToDouble(Row::control).average().orElse(0);
        double sd = n < 2 ? 0 : Math.sqrt(rows.stream().mapToDouble(r -> (r.gap() - meanGap) * (r.gap() - meanGap))
                .sum() / (n - 1));
        double se = n == 0 ? 0 : sd / Math.sqrt(n);
        Report report = new Report(n, games, divergence, meanGap, meanControl, sd, se, out.toString());
        System.out.printf(java.util.Locale.ROOT,
                "[PHASEGAP] %d states in %d games: picks differ %.1f %%; gap(tree - 1-ply) %+.3f (sd %.3f, se %.3f); "
                        + "same-pick control %+.3f%n",
                n, games, 100 * divergence, meanGap, sd, se, meanControl);
        return report;
    }

    private static String ids(Decision decision) {
        StringBuilder sb = new StringBuilder();
        for (var candidate : decision.candidates()) {
            sb.append(candidate.id()).append(',');
        }
        return sb.toString();
    }

    private OnePlySearch make() {
        return new OnePlySearch(observationBuilder, neuralPolicy, buildInputDecisions, buildPaymentDecisions,
                blueInputDecisions, handCardDecisions, aiTurnService, cardService, stateTransitionService,
                pickPhaseProcessor, pickCorporationProcessor, corporationDecisions, collectIncomeTurnProcessor,
                simulation, winPointsService, buildParamsService, actionHelper);
    }

    private MarsGame newGame() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(com.terraforming.ares.model.Expansion.BASE)
                .expansion(com.terraforming.ares.model.Expansion.DISCOVERY)
                .expansion(com.terraforming.ares.model.Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }
}
