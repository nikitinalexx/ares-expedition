package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.agent.AgentDecisionService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService;
import com.terraforming.ares.services.ai.helpers.AiPaymentService;
import com.terraforming.ares.services.ai.turnProcessors.AiBuildProjectService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Workstream A planner-capability probe (L1533): on real own-lineage PICK_PHASE states, does the round sequence
 * offer a cross-phase card synergy that a one-phase chooser cannot see? For every legal (own, opponent) phase pair
 * whose picked set executes phase 1 then phase 2 in the SAME round, compare the blue/red cards available to us in
 * phase 2 after skipping phase 1 vs after building a green card in phase 1. A card that is unavailable when we skip
 * and becomes available after our phase-1 build is a concrete sequence synergy (e.g. BuildingIndustries gives steel
 * income -> DiscountService discount -> phase-2 card unaffordable otherwise).
 * Diagnostic only; all mutations on copies.
 */
@Component
@RequiredArgsConstructor
public class RoundPlanProbe {
    public record Row(int game, int turn, String seat, int ownCandidates, int oppCandidates,
                      int pairs1And2, int pairsWithSynergy, int synergyPairs, int greenPlayableMax,
                      boolean stateHasSynergy, int plannerCases, int plannerDiffers, int plannerTwoBuilds,
                      int myopicTwoBuilds, double plannerDeltaSum, int ownPairCases,
                      int plannerBestOwnId, int myopicBestOwnId, boolean ownPickDiffers,
                      double ownDelta) {
    }

    public record Report(int states, int games, int capturedGames, int pairs1And2, int pairsWithSynergy,
                         double shareStatesWithSynergy, int synergyPairs, int plannerCases,
                         int plannerDiffers, int plannerTwoBuilds, int myopicTwoBuilds,
                         double meanPlannerDelta, int ownPairCases, int ownPickDiffers,
                         double meanOwnDelta, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final AgentDecisionService agent;
    private final PickPhaseProcessor pickPhaseProcessor;
    private final StateTransitionService stateTransitionService;
    private final AiBuildProjectService aiBuildProjectService;
    private final AiPaymentService aiPaymentService;
    private final AiCardBuildParamsService aiCardBuildParamsService;
    private final AiTurnService aiTurnService;
    private final OnePlySearch search;
    private static final int[] failureCount = {0};

    public Report run(Path out, int statesWanted, int maxGames, int maxPerGame) throws Exception {
        List<Row> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int[] capturedGames = {0};
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            MarsGame game = newGame();
            int[] perGame = {0};
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    if (agent.inSearch() || decision.type() != DecisionType.PICK_PHASE
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted
                            || perGame[0] >= maxPerGame) {
                        return -1;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return -1;
                    }
                    try {
                        Row row = probeState(gameIndex, current, player, decision);
                        rows.add(row);
                        perGame[0]++;
                        if (perGame[0] == 1) {
                            capturedGames[0]++;
                        }
                    } catch (RuntimeException e) {
                        if (failureCount[0]++ == 0) {
                            System.out.println("[ROUNDPLAN-FAIL] " + e);
                            e.printStackTrace(System.out);
                        }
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
        Report report = summarize(rows, games, capturedGames[0], out);
        System.out.printf(java.util.Locale.ROOT,
                "[ROUNDPLAN] states=%d games=%d capturedGames=%d pairs1And2=%d pairsWithSynergy=%d "
                        + "shareStatesWithSynergy=%.3f synergyPairs=%d plannerCases=%d plannerDiffers=%d "
                        + "plannerTwoBuilds=%d myopicTwoBuilds=%d meanPlannerDelta=%.4f ownPairCases=%d "
                        + "ownPickDiffers=%d meanOwnDelta=%.4f%n",
                report.states(), report.games(), report.capturedGames(), report.pairs1And2(),
                report.pairsWithSynergy(), report.shareStatesWithSynergy(), report.synergyPairs(),
                report.plannerCases(), report.plannerDiffers(), report.plannerTwoBuilds(),
                report.myopicTwoBuilds(), report.meanPlannerDelta(), report.ownPairCases(),
                report.ownPickDiffers(), report.meanOwnDelta());
        return report;
    }

    private Row probeState(int gameIndex, MarsGame current, Player player, Decision decision) {
        Player other = other(current, player);
        List<Integer> own = new ArrayList<>();
        for (var candidate : decision.candidates()) {
            own.add(candidate.id());
        }
        List<Integer> opp = PickPhaseDecisions.legalPhases(other);
        int pairs1And2 = 0;
        int pairsWithSynergy = 0;
        int synergyPairs = 0;
        int greenMax = 0;
        for (int ownPhase : own) {
            for (int oppPhase : opp) {
                if (!((ownPhase == 1 && oppPhase == 2) || (ownPhase == 2 && oppPhase == 1))) {
                    continue;
                }
                pairs1And2++;
                MarsGame setup = setupState(current, player, ownPhase, oppPhase);
                if (setup.getStateType() != StateType.BUILD_GREEN_PROJECTS) {
                    continue;
                }
                Player me = setup.getPlayerByUuid(player.getUuid());
                List<Card> greenCards = aiBuildProjectService.getAvailableCardsToBuild(setup, me);
                greenMax = Math.max(greenMax, greenCards.size());

                // Baseline: skip phase 1, advance to phase 2 in the same round.
                MarsGame skipped = new MarsGame(setup);
                stateTransitionService.performStateTransferFromPhase(skipped, 2);
                if (skipped.getStateType() != StateType.BUILD_BLUE_RED_PROJECTS) {
                    continue;
                }
                Player meSkip = skipped.getPlayerByUuid(player.getUuid());
                // Baseline availability if we skip phase 1 (diagnostic only; the target plan is TWO builds in one round).
                int blueIfSkip = aiBuildProjectService.getAvailableCardsToBuild(skipped, meSkip).size();

                int pairSynergies = 0;
                for (Card green : greenCards) {
                    MarsGame built = new MarsGame(setup);
                    Player meBuild = built.getPlayerByUuid(player.getUuid());
                    try {
                        Map<Integer, List<Integer>> input = aiCardBuildParamsService.getInputParamsForBuild(built, meBuild, green);
                        var payments = aiPaymentService.getCardPayments(built, meBuild, green, input);
                        aiTurnService.buildGreenProjectSync(built, meBuild, green.getId(), payments, input);
                        stateTransitionService.performStateTransferFromPhase(built, 2);
                        if (built.getStateType() != StateType.BUILD_BLUE_RED_PROJECTS) {
                            continue;
                        }
                        Player meAfter = built.getPlayerByUuid(player.getUuid());
                        Set<Integer> withGreen = ids(aiBuildProjectService.getAvailableCardsToBuild(built, meAfter));
                        // Two-build sequence plan: green built in phase 1 still leaves a blue/red card buildable in
                        // phase 2 of the SAME round (e.g. the green card's discount/income paid for it). Skipping
                        // green may also leave a blue card buildable, but then the green card is not built at all.
                        if (!withGreen.isEmpty()) {
                            pairSynergies += withGreen.size();
                        }
                    } catch (RuntimeException ignored) {
                        // this green card cannot be built in this position
                    }
                }
                if (pairSynergies > 0) {
                    pairsWithSynergy++;
                    synergyPairs += pairSynergies;
                }
            }
        }
        int plannerCases = 0;
        int plannerDiffers = 0;
        int plannerTwoBuilds = 0;
        int myopicTwoBuilds = 0;
        double plannerDeltaSum = 0;
        boolean hasOwn2 = own.contains(2);
        boolean hasOwn1 = own.contains(1);
        boolean hasOpp1 = opp.contains(1);
        boolean hasOpp2 = opp.contains(2);
        int ownPhase = hasOwn2 && hasOpp1 ? 2 : (hasOwn1 && hasOpp2 ? 1 : 0);
        int oppPhase = ownPhase == 2 ? 1 : 2;
        if (ownPhase != 0) {
            MarsGame setup = setupState(current, player, ownPhase, oppPhase);
            if (setup.getStateType() == StateType.BUILD_GREEN_PROJECTS) {
                double[] stats = evaluatePlanner(setup, player.getUuid());
                if (stats != null) {
                    plannerCases = 1;
                    plannerDiffers = stats[0] > 0 ? 1 : 0;
                    plannerTwoBuilds = stats[1] > 0 ? 1 : 0;
                    myopicTwoBuilds = stats[2] > 0 ? 1 : 0;
                    plannerDeltaSum = stats[3];
                }
            }
        }
        int ownPairCases = 0;
        int plannerBestOwnId = 0;
        int myopicBestOwnId = 0;
        double bestPlannerMean = Double.NEGATIVE_INFINITY;
        double bestMyopicMean = Double.NEGATIVE_INFINITY;
        for (int ownP : own) {
            double sumPlanner = 0;
            double sumMyopic = 0;
            int n = 0;
            for (int oppP : opp) {
                try {
                    MarsGame setup = setupState(current, player, ownP, oppP);
                    double[] leaves = evaluateSetup(setup, player.getUuid());
                    if (leaves == null) continue;
                    sumPlanner += leaves[0];
                    sumMyopic += leaves[1];
                    n++;
                } catch (RuntimeException ignored) {
                    // illegal/terminal pair for this state
                }
            }
            if (n > 0) {
                double meanPlanner = sumPlanner / n;
                double meanMyopic = sumMyopic / n;
                if (meanPlanner > bestPlannerMean) {
                    bestPlannerMean = meanPlanner;
                    plannerBestOwnId = ownP;
                }
                if (meanMyopic > bestMyopicMean) {
                    bestMyopicMean = meanMyopic;
                    myopicBestOwnId = ownP;
                }
            }
        }
        boolean ownPickDiffers = false;
        double ownDelta = 0;
        if (plannerBestOwnId != 0 && myopicBestOwnId != 0) {
            ownPairCases = 1;
            ownPickDiffers = plannerBestOwnId != myopicBestOwnId;
            ownDelta = bestPlannerMean - bestMyopicMean;
        }
        return new Row(gameIndex, current.getTurns(), player.getUuid(), own.size(), opp.size(),
                pairs1And2, pairsWithSynergy, synergyPairs, greenMax, pairsWithSynergy > 0,
                plannerCases, plannerDiffers, plannerTwoBuilds, myopicTwoBuilds, plannerDeltaSum,
                ownPairCases, plannerBestOwnId, myopicBestOwnId, ownPickDiffers, ownDelta);
    }

    /** {plannerLeaf, myopicLeaf} for any phase-pair setup; plans builds in phase 1 and/or phase 2. */
    private double[] evaluateSetup(MarsGame setup, String uuid) {
        StateType type = setup.getStateType();
        if (type == StateType.BUILD_GREEN_PROJECTS) {
            List<Step> first = enumeratePhase1(setup, uuid, 2);
            if (first.isEmpty()) return null;
            int myopicFirst = 0;
            double myopicFirstScore = Double.NEGATIVE_INFINITY;
            for (int i = 0; i < first.size(); i++) {
                if (first.get(i).score > myopicFirstScore) {
                    myopicFirstScore = first.get(i).score;
                    myopicFirst = i;
                }
            }
            double plannerLeaf = Double.NEGATIVE_INFINITY;
            double myopicLeaf = Double.NEGATIVE_INFINITY;
            for (int i = 0; i < first.size(); i++) {
                MarsGame afterGreen = new MarsGame(first.get(i).game);
                stateTransitionService.performStateTransferFromPhase(afterGreen, 2);
                double[] leaves = evaluateSetup(afterGreen, uuid);
                if (leaves == null) continue;
                if (leaves[0] > plannerLeaf) plannerLeaf = leaves[0];
                if (i == myopicFirst) myopicLeaf = leaves[1];
            }
            if (plannerLeaf == Double.NEGATIVE_INFINITY) return null;
            if (myopicLeaf == Double.NEGATIVE_INFINITY) myopicLeaf = myopicFirstScore;
            return new double[]{plannerLeaf, myopicLeaf};
        }
        if (type == StateType.BUILD_BLUE_RED_PROJECTS) {
            PlanResult planner = bestPhase2Plan(setup, uuid, 2);
            PlanResult myopic = myopicPhase2(setup, uuid, 2);
            return new double[]{planner.score, myopic.score};
        }
        float value = search.stateSymmetricValue(setup, setup.getPlayerByUuid(uuid));
        return new double[]{value, value};
    }

    /** Returns {differs, plannerTwoBuild, myopicTwoBuild, delta} for the canonical {1,2} sequence, or null. */
    private double[] evaluatePlanner(MarsGame setup, String uuid) {
        List<Step> first = enumeratePhase1(setup, uuid, 2);
        if (first.isEmpty()) {
            return null;
        }
        int myopicFirst = 0;
        double myopicFirstScore = first.get(0).score;
        for (int i = 1; i < first.size(); i++) {
            if (first.get(i).score > myopicFirstScore) {
                myopicFirstScore = first.get(i).score;
                myopicFirst = i;
            }
        }
        int plannerFirst = -1;
        List<Integer> plannerBlueActions = List.of();
        List<Integer> myopicBlueActions = List.of();
        double plannerLeaf = Float.NEGATIVE_INFINITY;
        double myopicLeaf = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < first.size(); i++) {
            Step step = first.get(i);
            MarsGame phase2 = new MarsGame(step.game);
            stateTransitionService.performStateTransferFromPhase(phase2, 2);
            if (phase2.getStateType() != StateType.BUILD_BLUE_RED_PROJECTS) {
                if (i == myopicFirst) return null;
                continue;
            }
            PlanResult bestPhase2 = bestPhase2Plan(phase2, uuid, 2);
            if (i == myopicFirst) {
                PlanResult greedyPhase2 = myopicPhase2(phase2, uuid, 2);
                myopicLeaf = greedyPhase2.score;
                myopicBlueActions = greedyPhase2.actions;
            }
            if (bestPhase2.score > plannerLeaf) {
                plannerLeaf = bestPhase2.score;
                plannerFirst = i;
                plannerBlueActions = bestPhase2.actions;
            }
        }
        if (plannerFirst < 0 || myopicLeaf == Float.NEGATIVE_INFINITY) {
            return null;
        }
        List<Integer> plannerActions = new ArrayList<>(first.get(plannerFirst).actions);
        plannerActions.addAll(plannerBlueActions);
        List<Integer> myopicActions = new ArrayList<>(first.get(myopicFirst).actions);
        myopicActions.addAll(myopicBlueActions);
        boolean differs = !plannerActions.equals(myopicActions);
        boolean plannerTwo = plannerActions.size() >= 2;
        boolean myopicTwo = myopicActions.size() >= 2;
        return new double[]{differs ? 1 : 0, plannerTwo ? 1 : 0, myopicTwo ? 1 : 0,
                plannerLeaf - myopicLeaf};
    }

    private static final class PlanResult {
        double score = Double.NEGATIVE_INFINITY;
        List<Integer> actions = List.of();
    }

    /** Enumerates all ordered sequences of up to maxBuilds blue/red builds (including stopping early). */
    private PlanResult bestPhase2Plan(MarsGame start, String uuid, int maxBuilds) {
        PlanResult best = new PlanResult();
        List<Integer> trail = new ArrayList<>();
        enumeratePhase2(start, uuid, maxBuilds, trail, best);
        return best;
    }

    private void enumeratePhase2(MarsGame state, String uuid, int maxBuilds, List<Integer> trail, PlanResult best) {
        Player me = state.getPlayerByUuid(uuid);
        double value = search.stateSymmetricValue(state, me);
        if (value > best.score) {
            best.score = value;
            best.actions = new ArrayList<>(trail);
        }
        if (trail.size() >= maxBuilds) {
            return;
        }
        for (Card blue : aiBuildProjectService.getAvailableCardsToBuild(state, me)) {
            MarsGame built = buildCardCopy(state, uuid, blue, false);
            if (built == null) continue;
            trail.add(blue.getId());
            enumeratePhase2(built, uuid, maxBuilds, trail, best);
            trail.remove(trail.size() - 1);
        }
    }

    /** Myopic phase-2: take the best immediate build if it improves the state, repeat up to maxBuilds. */
    private PlanResult myopicPhase2(MarsGame start, String uuid, int maxBuilds) {
        PlanResult result = new PlanResult();
        MarsGame state = start;
        List<Integer> actions = new ArrayList<>();
        for (int step = 0; step < maxBuilds; step++) {
            Player me = state.getPlayerByUuid(uuid);
            double current = search.stateSymmetricValue(state, me);
            MarsGame bestGame = null;
            int bestId = 0;
            double bestValue = current;
            for (Card blue : aiBuildProjectService.getAvailableCardsToBuild(state, me)) {
                MarsGame built = buildCardCopy(state, uuid, blue, false);
                if (built == null) continue;
                double value = search.stateSymmetricValue(built, built.getPlayerByUuid(uuid));
                if (value > bestValue) {
                    bestValue = value;
                    bestGame = built;
                    bestId = blue.getId();
                }
            }
            if (bestGame == null) break;
            actions.add(bestId);
            state = bestGame;
        }
        result.actions = actions;
        result.score = search.stateSymmetricValue(state, state.getPlayerByUuid(uuid));
        return result;
    }

    private static final class Step {
        final List<Integer> actions;
        final MarsGame game;
        final float score;

        Step(List<Integer> actions, MarsGame game, float score) {
            this.actions = actions;
            this.game = game;
            this.score = score;
        }
    }

    /** Enumerates phase-1 green build sequences of up to maxBuilds (skip is the empty action list). */
    private List<Step> enumeratePhase1(MarsGame start, String uuid, int maxBuilds) {
        List<Step> out = new ArrayList<>();
        List<Integer> trail = new ArrayList<>();
        enumerateGreen(start, uuid, maxBuilds, trail, out);
        return out;
    }

    private void enumerateGreen(MarsGame state, String uuid, int maxBuilds, List<Integer> trail, List<Step> out) {
        Player me = state.getPlayerByUuid(uuid);
        out.add(new Step(new ArrayList<>(trail), state, search.stateSymmetricValue(state, me)));
        if (trail.size() >= maxBuilds) {
            return;
        }
        for (Card green : aiBuildProjectService.getAvailableCardsToBuild(state, me)) {
            MarsGame built = buildCardCopy(state, uuid, green, true);
            if (built == null) continue;
            trail.add(green.getId());
            enumerateGreen(built, uuid, maxBuilds, trail, out);
            trail.remove(trail.size() - 1);
        }
    }

    private MarsGame buildCardCopy(MarsGame base, String uuid, Card card, boolean green) {
        MarsGame copy = new MarsGame(base);
        Player me = copy.getPlayerByUuid(uuid);
        try {
            Map<Integer, List<Integer>> input = aiCardBuildParamsService.getInputParamsForBuild(copy, me, card);
            var payments = aiPaymentService.getCardPayments(copy, me, card, input);
            if (green) {
                aiTurnService.buildGreenProjectSync(copy, me, card.getId(), payments, input);
            } else {
                aiTurnService.buildBlueRedProjectSync(copy, me, card.getId(), payments, input);
            }
            return copy;
        } catch (RuntimeException e) {
            return null;
        }
    }

    private MarsGame setupState(MarsGame current, Player player, int ownPhase, int oppPhase) {
        MarsGame copy = new MarsGame(current);
        for (Player p : copy.getPlayerUuidToPlayer().values()) {
            p.setNextTurns(null);
        }
        Player me = copy.getPlayerByUuid(player.getUuid());
        Player them = other(copy, me);
        pickPhaseProcessor.processTurn(new PhaseChoiceTurn(me.getUuid(), ownPhase), copy);
        pickPhaseProcessor.processTurn(new PhaseChoiceTurn(them.getUuid(), oppPhase), copy);
        stateTransitionService.performStateTransferFromPhase(copy, 0);
        return copy;
    }

    private static Set<Integer> ids(List<Card> cards) {
        Set<Integer> result = new LinkedHashSet<>();
        for (Card card : cards) {
            result.add(card.getId());
        }
        return result;
    }

    static Report summarize(List<Row> rows, int games, int capturedGames, Path out) {
        int pairs = rows.stream().mapToInt(Row::pairs1And2).sum();
        int pairsSyn = rows.stream().mapToInt(Row::pairsWithSynergy).sum();
        int synPairs = rows.stream().mapToInt(Row::synergyPairs).sum();
        long withSyn = rows.stream().filter(Row::stateHasSynergy).count();
        int plannerCases = rows.stream().mapToInt(Row::plannerCases).sum();
        int plannerDiffers = rows.stream().mapToInt(Row::plannerDiffers).sum();
        int plannerTwo = rows.stream().mapToInt(Row::plannerTwoBuilds).sum();
        int myopicTwo = rows.stream().mapToInt(Row::myopicTwoBuilds).sum();
        double deltaSum = rows.stream().mapToDouble(Row::plannerDeltaSum).sum();
        int ownPairCases = rows.stream().mapToInt(Row::ownPairCases).sum();
        int ownPickDiffers = (int) rows.stream().filter(Row::ownPickDiffers).count();
        double ownDeltaSum = rows.stream().mapToDouble(Row::ownDelta).sum();
        return new Report(rows.size(), games, capturedGames, pairs, pairsSyn,
                rows.isEmpty() ? 0 : (double) withSyn / rows.size(), synPairs, plannerCases,
                plannerDiffers, plannerTwo, myopicTwo,
                plannerCases == 0 ? 0 : deltaSum / plannerCases, ownPairCases, ownPickDiffers,
                ownPairCases == 0 ? 0 : ownDeltaSum / ownPairCases, out.toString());
    }

    private static Player other(MarsGame game, Player me) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(me.getUuid())).findFirst().orElseThrow();
    }

    private static String ids(Decision decision) {
        StringBuilder sb = new StringBuilder();
        for (var c : decision.candidates()) {
            sb.append(c.id()).append(',');
        }
        return sb.toString();
    }

    private MarsGame newGame() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }
}

