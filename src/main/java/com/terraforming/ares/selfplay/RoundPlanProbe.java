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
                      boolean stateHasSynergy) {
    }

    public record Report(int states, int games, int capturedGames, int pairs1And2, int pairsWithSynergy,
                         double shareStatesWithSynergy, int synergyPairs, String out) {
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
                        + "shareStatesWithSynergy=%.3f synergyPairs=%d%n",
                report.states(), report.games(), report.capturedGames(), report.pairs1And2(),
                report.pairsWithSynergy(), report.shareStatesWithSynergy(), report.synergyPairs());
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
        return new Row(gameIndex, current.getTurns(), player.getUuid(), own.size(), opp.size(),
                pairs1And2, pairsWithSynergy, synergyPairs, greenMax, pairsWithSynergy > 0);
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
        return new Report(rows.size(), games, capturedGames, pairs, pairsSyn,
                rows.isEmpty() ? 0 : (double) withSyn / rows.size(), synPairs, out.toString());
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
