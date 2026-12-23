package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.dto.DraftCardsDto;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.BuildType;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.CollectIncomeTurn;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.model.turn.PickExtraBonusSecondPhase;
import com.terraforming.ares.model.turn.SkipTurn;
import com.terraforming.ares.model.turn.Turn;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor;
import com.terraforming.ares.processors.turn.PickExtraBonusTurnProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.processors.turn.SkipTurnProcessor;
import com.terraforming.ares.processors.turn.TurnProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.DraftCardsService;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.BlueActionDecisions;
import com.terraforming.ares.services.agent.BuildCardDecisions;
import com.terraforming.ares.services.agent.CollectIncomeDecisions;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.Determinizer;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.HandCardDecisions;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.PickPhaseDecisions;
import com.terraforming.ares.services.agent.StandardActionDecisions;
import com.terraforming.ares.services.agent.StandardActionChoice;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.function.Supplier;

/**
 * Locked structural bet (REVIEW_PLAN §0a, L1556): full sequential one-round phase playout planner prototype.
 *
 * <p>On real own-lineage PICK_PHASE states, for every legal (own, opponent) phase pick it builds the real setup state
 * through {@code PickPhaseProcessor} + {@code StateTransitionService} (both seats + dummy), then runs the rest of the
 * round through the actual engine phase machine:
 * <ul>
 *   <li>triggered phases execute in ascending order 1..5 (chosen set from both seats and dummy);</li>
 *   <li>opponent acts in every triggered phase using the deployed policy head;</li>
 *   <li>our planner branches over the actual engine menus (BUILD_CARD, STANDARD_ACTION, PERFORM_BLUE_ACTION) and over
 *       optional leave/skip/phase-abandonment; every action is applied by {@code OnePlySearch.applyOn} on a game copy so
 *       discounts, tags, draws, income, resources, card inputs and payments update the live state and newly available
 *       actions are expanded recursively;</li>
 *   <li>phase 4 income is collected for both seats; phase 5 draft is resolved for both seats through the draft service
 *       and policy; end-of-round hand limit is enforced; the leaf is the next {@code PICK_PHASE} symmetric value or
 *       terminal margin at {@code GAME_END}.</li>
 * </ul>
 * The myopic baseline uses the same round machine but chooses only the immediate best action at each menu (no
 * lookahead across phases), so paired planner-minus-myopic deltas measure the value of sequential planning itself.
 * Diagnostic only; all mutations on copies; no live behavior change.
 */
@Component
@RequiredArgsConstructor
public class FullRoundPlanProbe {

    public record ActRow(int state, int turn, int phase, String type, int candidates, String laterPhases,
                         String actualKey, String plannerKey, String myopicKey,
                         boolean plannerDiffActual, boolean plannerDiffMyopic,
                         double plannerScore, double myopicScore, double delta, List<String> actions) {
    }

    public record ActReport(int decisions, int games, int capturedGames, int plannerChangesActual,
                            int plannerChangesMyopic, int plannerBeatsMyopic, double meanDelta,
                            int valueCalls, long elapsedSeconds, String out) {
    }

    public record OutRow(int snap, int gameIndex, int turn, int phase, String type, String actualKey, String plannerKey,
                         String laterPhases, int worlds, double actualLeafMean, double plannerLeafMean,
                         double meanDelta, int plannerBetterWorlds,
                         double plannerFirstLeafMean, double firstMeanDelta, int firstBetterWorlds,
                         double planPredictedMean, double predictedMinusActual, double predictedMinusReplayFull,
                         double policyActualLeafMean, double policyPlannerLeafMean,
                         double policyMeanDelta, int policyPlannerBetterWorlds,
                         double policyStartLeafMean, double policyStartMinusActual,
                         double actualPointMarginMean, double plannerPointMarginMean,
                         double pointMarginDelta, int plannerBetterPointsWorlds,
                         double firstPointMarginDelta,
                         double repeatedLeafMean, double repeatedMeanDelta, int repeatedBetterWorlds,
                         int worldsValid, List<String> plannerActions,
                         double plannerScore, double plannerSpread, double plannerLeafMin, double plannerLeafMax,
                         double plannerMinusMyopic, double myopicScore) {
    }

    public record OutReport(int decisions, int matchedAction, int compared, int plannerBetter,
                            double meanDelta, int firstBetter, double firstMeanDelta,
                            double predictedMinusActualMean, double predictedMinusReplayMean,
                            int predictedBetterActualButReplayWorse,
                            int policyBetterRows, double policyMeanDelta, int policyBetterWorlds,
                            double policyStartMinusActualMean,
                            int pointMarginBetterRows, double pointMarginMeanDelta, int pointMarginBetterWorlds,
                            double firstPointMarginMeanDelta,
                            double repeatedMeanDelta, int repeatedBetterRows, int repeatedBetterWorlds,
                            int valueCalls, long elapsedSeconds, String out) {
    }

    public record Row(int state, int turn, int ownChoices, int oppChoices, int pairs,
                      int plannerBestOwn, int myopicBestOwn, boolean ownPickDiffers,
                      double ownDelta, int canonicalCases, int canonicalDiffers,
                      int plannerTwoBuilds, int myopicTwoBuilds, double canonicalDelta,
                      int plannerBeatsMyopic, double meanPairDelta,
                      int actualOwn, boolean plannerDiffActual) {
    }

    public record Report(int states, int games, int capturedGames, int pairs, int ownPairCases,
                         int ownPickDiffers, double meanOwnDelta, int canonicalCases,
                         int canonicalDiffers, int plannerTwoBuilds, int myopicTwoBuilds,
                         double canonicalDelta, int plannerBeatsMyopic, double meanPairDelta,
                         int valueCalls, long elapsedSeconds, String out) {
    }

    private static final int DEFAULT_MAX_ACTIONS = 2;
    private static boolean rerankSecondRound() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.rerankSecondRound", "false"));
    }
    private static boolean rerankTerminal() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.rerankTerminal", "false"));
    }
    private static boolean opponentRootSearch() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.opponentRootSearch", "false"));
    }
    private static boolean plannerOutcomeLeaf() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.outcomeLeaf", "false"));
    }
    private OnePlySearch.SymmetricStats stateStats(MarsGame state, Player me) {
        return plannerOutcomeLeaf()
                ? search.stateSymmetricPlannerStats(state, me)
                : search.stateSymmetricStats(state, me);
    }
    private static boolean rerankLiveRound() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.rerankLiveRound", "false"));
    }
    private static int rerankTopK() {
        int v = Integer.parseInt(System.getProperty("ares.fullround.rerankTopK", "3").trim());
        if (v < 1 || v > 5) throw new IllegalArgumentException("ares.fullround.rerankTopK must be 1..5, got " + v);
        return v;
    }
    private static int maxRoundActions() {
        int v = Integer.parseInt(System.getProperty("ares.fullround.maxActions", "2").trim());
        if (v < 1 || v > 6) {
            throw new IllegalArgumentException("ares.fullround.maxActions must be 1..6, got " + v);
        }
        return v;
    }
    private static final long BASE_SEED = 0x5EED1234L;
    private static final long PLAN_RNG_SALT = 0xBADC0FFEL;

    private static long baseSeed() {
        return Long.parseLong(System.getProperty("ares.fullround.seed", Long.toString(BASE_SEED)));
    }

    private static boolean toGame() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.toGame", "false"));
    }
    private static boolean firstOnly() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.firstOnly", "false"));
    }
    private static boolean changedOnly() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.changedOnly", "false"));
    }

    /** Per-state candidate pruning width for deeper round plans (0 = exhaustive; L1618 branch-budget mechanism). */
    private static int branchK() {
        return Integer.parseInt(System.getProperty("ares.fullround.branchK", "0").trim());
    }

    /** Root-state pruning width override (-1 = same as branchK, 0 = exhaustive at the current decision state). */
    private static int branchKRoot() {
        return Integer.parseInt(System.getProperty("ares.fullround.branchKRoot", "-1").trim());
    }

    /** Rank branchK candidates by the policy prior instead of the mid-round outcome-critic immediate eval (L1631). */
    private static boolean prunePolicy() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.prunePolicy", "false"));
    }

    private static long policyKey(DecisionType type, int id) {
        return (((long) (type == null ? -1 : type.ordinal())) << 32) ^ (id & 0xffffffffL);
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final PickPhaseProcessor pickPhaseProcessor;
    private final PickExtraBonusTurnProcessor pickExtraBonusTurnProcessor;
    private final PickPhaseDecisions pickPhaseDecisions;
    private final StateTransitionService stateTransitionService;
    private final CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    private final SkipTurnProcessor skipTurnProcessor;
    private final List<TurnProcessor<?>> turnProcessors;
    private final BuildCardDecisions buildCardDecisions;
    private final StandardActionDecisions standardActionDecisions;
    private final BlueActionDecisions blueActionDecisions;
    private final HandCardDecisions handCardDecisions;
    private final CollectIncomeDecisions collectIncomeDecisions;
    private final NeuralPolicy neuralPolicy;
    private final OnePlySearch search;
    private final CardService cardService;
    private final DraftCardsService draftCardsService;
    private final WinPointsService winPointsService;
    private final int[] valueCalls = {0};
    private final int[] failureCount = {0};
    private long seedCounter = 0x5EEDL;
    /** Test-only leaf override; production diagnostic uses the critic / terminal margin. */
    private java.util.function.ToDoubleFunction<MarsGame> leafEvaluator;

    void setLeafEvaluator(java.util.function.ToDoubleFunction<MarsGame> evaluator) {
        this.leafEvaluator = evaluator;
    }

    /** Test-only observer of the normalized world handed to the planner (hidden-nextTurn sentinel). */
    private java.util.function.Consumer<MarsGame> plannerWorldObserverForTest;

    void setPlannerWorldObserverForTest(java.util.function.Consumer<MarsGame> observer) {
        this.plannerWorldObserverForTest = observer;
    }

    private static final java.util.concurrent.atomic.AtomicLong LIVE_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong LIVE_PENDING_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong LIVE_ERRORS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong REENTRANT_BLOCKS =
            new java.util.concurrent.atomic.AtomicLong();
    /** Depth-cap audit counters (self-audit L1615): live plannerPick calls, plans that hit the action cap, and
     * plans whose recorded own-action trail is exactly maxActions (the cap may be binding). */
    private static final java.util.concurrent.atomic.AtomicLong LIVE_PLAN_CALLS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong LIVE_CAP_HIT_PLANS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong LIVE_AT_CAP_PLANS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong LIVE_OWN_ACTIONS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final ThreadLocal<int[]> PLANNER_CAP_HITS = ThreadLocal.withInitial(() -> new int[1]);
    private static final java.util.concurrent.atomic.AtomicLong PRUNE_POLICY_CALLS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong PRUNE_POLICY_HITS =
            new java.util.concurrent.atomic.AtomicLong();

    static long reentrantBlocksForTest() {
        return REENTRANT_BLOCKS.get();
    }

    private static int countOwnActions(List<String> actions) {
        int n = 0;
        for (String a : actions) {
            if (a.startsWith("BUILD:") || a.startsWith("BLUE:") || a.startsWith("STD:")
                    || "BONUS".equals(a) || "UNMI".equals(a)) {
                n++;
            }
        }
        return n;
    }
    /** Game -> player uuids that already received their one planner override this round (oncePerRound mode). */
    private final Map<MarsGame, Set<String>> roundPlannerUsed =
            java.util.Collections.synchronizedMap(new java.util.WeakHashMap<>());
    private static boolean oncePerRound() {
        return Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlannerOncePerRound", "false"));
    }

    /** Called at the start of each PICK_PHASE decision so a new round can use the once-per-round planner once. */
    public void notePickPhase(MarsGame game, Player player) {
        if (game == null || player == null) return;
        synchronized (roundPlannerUsed) {
            Set<String> used = roundPlannerUsed.get(game);
            if (used != null) used.remove(player.getUuid());
        }
    }

    /**
     * Default-off live treatment: when {@code ares.agent.search.roundPlanner=true} and
     * {@code ares.agent.search.seat=<difficulty>} matches this seat, a BUILD_CARD decision with at least one later
     * triggered phase is answered by the full-round planner's first action (per-decision recommitment) instead of
     * normal one-ply search. Returns -1 for every other decision/seat so normal search runs unchanged.
     */
    private static final ThreadLocal<Boolean> PLANNER_ACTIVE = ThreadLocal.withInitial(() -> false);

    /**
     * Reentrancy guard: planner-internal simulations (e.g. live-round leaf playouts) call AgentDecisionService, which
     * would otherwise re-enter the planner recursively; nested calls fall back to normal search.
     */
    public int chooseIndex(MarsGame game, Player player, Decision decision) {
        if (Boolean.TRUE.equals(PLANNER_ACTIVE.get())) {
            REENTRANT_BLOCKS.incrementAndGet();
            return -1;
        }
        PLANNER_ACTIVE.set(true);
        try {
            return chooseIndexCore(game, player, decision);
        } finally {
            PLANNER_ACTIVE.set(false);
        }
    }

    private int chooseIndexCore(MarsGame game, Player player, Decision decision) {
        boolean actionPlanner = Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlanner", "false"));
        boolean phasePlanner = Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlannerPhase", "false"));
        if (!actionPlanner && !phasePlanner) {
            return -1;
        }
        String seat = System.getProperty("ares.agent.search.seat", "").trim();
        if (seat.isEmpty()) {
            throw new IllegalStateException("roundPlanner/roundPlannerPhase=true requires ares.agent.search.seat=<difficulty>: "
                    + "a planner treatment without a seat would apply to BOTH seats");
        }
        if (player == null || player.getDifficulty() == null
                || !seat.equalsIgnoreCase(player.getDifficulty().name())) {
            return -1;
        }
        boolean phaseDecision = decision.type() == DecisionType.PICK_PHASE;
        if (phaseDecision) {
            if (!phasePlanner) return -1;
            int pick;
            try {
                pick = choosePhaseIndex(game, player, decision);
            } catch (RuntimeException e) {
                long eh = LIVE_ERRORS.incrementAndGet();
                if (eh <= 5) {
                    System.out.println("[ROUND-PLANNER-ERROR] " + e.getClass().getSimpleName() + ": " + e.getMessage());
                }
                return -1;
            }
            if (pick >= 0) {
                long hit = LIVE_HITS.incrementAndGet();
                if (hit <= 5 || hit % 100 == 0) {
                    System.out.println("[ROUND-PLANNER] hits=" + hit + " seat=" + seat + " type=PICK_PHASE chosen=" + pick);
                }
            }
            return pick;
        }
        if (!actionPlanner) return -1;
        if (!plannerTypeAllowed(decision.type())) return -1;
        boolean once = oncePerRound();
        String uuid = player.getUuid();
        if (once) {
            synchronized (roundPlannerUsed) {
                Set<String> used = roundPlannerUsed.get(game);
                if (used != null && used.contains(uuid)) {
                    return -1;
                }
            }
        }
        int idx;
        try {
            idx = plannerCandidateIndex(game, player, decision);
        } catch (RuntimeException e) {
            long eh = LIVE_ERRORS.incrementAndGet();
            if (eh <= 5) {
                System.out.println("[ROUND-PLANNER-ERROR] " + e.getClass().getSimpleName() + ": " + e.getMessage());
            }
            return -1;
        }
        if (idx < 0) {
            return -1;
        }
        if (once) {
            synchronized (roundPlannerUsed) {
                roundPlannerUsed.computeIfAbsent(game, k -> new HashSet<>()).add(uuid);
            }
        }
        long hit = LIVE_HITS.incrementAndGet();
        if (hit <= 5 || hit % 100 == 0) {
            System.out.println("[ROUND-PLANNER] hits=" + hit + " seat=" + seat + " chosen=" + idx
                    + " later=" + laterTriggeredPhases(game));
        }
        return idx;
    }

    /**
     * Live full-round phase-choice treatment: score every legal own phase by the mean full-round plan value over the
     * opponent's legal phases (common random numbers per opponent phase; determinize BEFORE setup so phase-transfer
     * draws never read the live deck), choose the best own phase. Default-off; caller already gates the seat.
     */
    private int choosePhaseIndex(MarsGame game, Player player, Decision decision) {
        if (decision.candidates().size() < 2) return -1;
        Player opp = other(game, player);
        if (opp == null) return -1;
        int samples = Math.max(1, Integer.parseInt(
                System.getProperty("ares.agent.search.roundPlannerPhaseSamples", "1").trim()));
        long baseSeed = 0x9E3779B97F4A7C15L ^ (game.getTurns() * 0x9E3779B97F4A7C15L)
                ^ (player.getUuid().hashCode() * 0x94D049BB133111EBL)
                ^ java.util.Arrays.hashCode(decision.observation());
        // Draw opponent phase scenarios from its policy on determinized public-information worlds (P2 mixture
        // marginalization; never inspect hidden hand or pending opponent turn). Common scenarios across own phases.
        List<Integer> oppSample = new ArrayList<>();
        List<MarsGame> sampleWorlds = new ArrayList<>();
        for (int k = 0; k < samples; k++) {
            long seed = baseSeed ^ ((k + 1) * 0x9E3779B97F4A7C15L);
            try {
                MarsGame world = determinized(new MarsGame(game), player.getUuid(), seed);
                Player oppIn = other(world, player);
                if (oppIn == null) continue;
                int oppPhase = -1;
                Decision oppDecision = pickPhaseDecisions.build(world, oppIn);
                if (!oppDecision.candidates().isEmpty()) {
                    float[] probs = neuralPolicy.probabilities(oppDecision, false);
                    Random rng = new Random(seed ^ 0x5A17C0DEL);
                    if (probs != null && probs.length == oppDecision.candidates().size()) {
                        double total = 0;
                        for (float p : probs) if (Float.isFinite(p) && p > 0) total += p;
                        if (total > 0) {
                            double r = rng.nextDouble() * total;
                            double acc = 0;
                            for (int c = 0; c < probs.length; c++) {
                                float p = Float.isFinite(probs[c]) && probs[c] > 0 ? probs[c] : 0f;
                                acc += p;
                                if (r <= acc) {
                                    oppPhase = oppDecision.candidates().get(c).id();
                                    break;
                                }
                            }
                            if (oppPhase < 0) {
                                for (int c = probs.length - 1; c >= 0; c--) {
                                    if (probs[c] > 0) { oppPhase = oppDecision.candidates().get(c).id(); break; }
                                }
                            }
                        }
                    } else {
                        int idx = rng.nextInt(oppDecision.candidates().size());
                        oppPhase = oppDecision.candidates().get(idx).id();
                    }
                    if (oppPhase < 0) {
                        List<Integer> legal = PickPhaseDecisions.legalPhases(oppIn);
                        if (!legal.isEmpty()) oppPhase = legal.get(rng.nextInt(legal.size()));
                    }
                }
                if (oppPhase > 0) {
                    oppSample.add(oppPhase);
                    sampleWorlds.add(world);
                }
            } catch (RuntimeException ignored) {
                // fall through to another sample/normal search
            }
        }
        if (oppSample.isEmpty()) return -1;
        double bestMean = Double.NEGATIVE_INFINITY;
        int bestIdx = -1;
        for (int i = 0; i < decision.candidates().size(); i++) {
            int ownP = decision.candidates().get(i).id();
            double sum = 0;
            int n = 0;
            for (int k = 0; k < oppSample.size(); k++) {
                long seed = baseSeed ^ ((k + 1) * 0x9E3779B97F4A7C15L);
                try {
                    MarsGame setup = setupState(sampleWorlds.get(k), player, ownP, oppSample.get(k), seed);
                    RoundOut plan = planRound(setup, player.getUuid(), seed, maxRoundActions(), true);
                    if (plan != null && Double.isFinite(plan.score())) {
                        sum += plan.score();
                        n++;
                    }
                } catch (RuntimeException ignored) {
                    // one pair failing must not abort the phase menu
                }
            }
            if (n > 0) {
                double mean = sum / n;
                if (mean > bestMean + 1e-12) {
                    bestMean = mean;
                    bestIdx = i;
                }
            }
        }
        return bestIdx;
    }

    private static final Set<DecisionType> DEFAULT_PLANNER_TYPES =
            Set.of(DecisionType.BUILD_CARD, DecisionType.STANDARD_ACTION, DecisionType.PERFORM_BLUE_ACTION);

    /** Optional live action-planner scope; unset means all three action menus; invalid names fail loud. */
    private static boolean plannerTypeAllowed(DecisionType type) {
        String raw = System.getProperty("ares.agent.search.roundPlannerTypes", "").trim();
        if (raw.isEmpty()) return DEFAULT_PLANNER_TYPES.contains(type);
        Set<DecisionType> allowed = new HashSet<>();
        for (String part : raw.split(",")) {
            String v = part.trim();
            if (v.isEmpty()) continue;
            try {
                allowed.add(DecisionType.valueOf(v));
            } catch (IllegalArgumentException e) {
                throw new IllegalStateException("Unknown decision type in ares.agent.search.roundPlannerTypes: " + v);
            }
        }
        if (allowed.isEmpty()) {
            throw new IllegalStateException("ares.agent.search.roundPlannerTypes is set but empty");
        }
        return allowed.contains(type);
    }

    private static boolean gapGateEnabled() {
        return Boolean.parseBoolean(System.getProperty("ares.fullround.gateGap", "false"))
                || Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlannerGateGap", "false"));
    }

    private record PlannerPick(int index, String key) {
    }

    /** Deterministic planner choice for a live action decision with later triggered phases, or index -1. */
    private int plannerCandidateIndex(MarsGame game, Player player, Decision decision) {
        return plannerPick(game, player, decision).index();
    }

    private PlannerPick plannerPick(MarsGame game, Player player, Decision decision) {
        DecisionType type = decision.type();
        if ((type != DecisionType.BUILD_CARD && type != DecisionType.STANDARD_ACTION
                && type != DecisionType.PERFORM_BLUE_ACTION) || decision.candidates().size() < 2) {
            return new PlannerPick(-1, "");
        }
        String later = laterTriggeredPhases(game);
        if (later.isEmpty()) {
            return new PlannerPick(-1, "");
        }
        long seed = 0x9E3779B97F4A7C15L ^ (game.getTurns() * 0x9E3779B97F4A7C15L)
                ^ (game.getCurrentPhase() * 0xBF58476D1CE4E5B9L)
                ^ (player.getUuid().hashCode() * 0x94D049BB133111EBL)
                ^ java.util.Arrays.hashCode(decision.observation());
        // Information-set fairness: opponent pending nextTurn is internal async-engine state, not public info; do
        // not inspect it. Normalize to a fresh step and let the opponent policy model act through the planner.
        MarsGame state = new MarsGame(game);
        clearNextTurns(state);
        MarsGame world = determinized(state, player.getUuid(), seed);
        if (plannerWorldObserverForTest != null) {
            plannerWorldObserverForTest.accept(world);
        }
        int[] capHits = new int[1];
        PLANNER_CAP_HITS.set(capHits);
        RoundOut plan;
        try {
            plan = planRound(world, player.getUuid(), seed, maxRoundActions(), false);
        } finally {
            PLANNER_CAP_HITS.remove();
        }
        long calls = LIVE_PLAN_CALLS.incrementAndGet();
        int ownCount = plan == null ? 0 : countOwnActions(plan.actions());
        if (capHits[0] > 0) LIVE_CAP_HIT_PLANS.incrementAndGet();
        if (plan != null && ownCount >= maxRoundActions()) LIVE_AT_CAP_PLANS.incrementAndGet();
        LIVE_OWN_ACTIONS.addAndGet(ownCount);
        if (calls <= 5 || calls % 100 == 0) {
            System.out.printf(java.util.Locale.ROOT,
                    "[PLANNER-DEPTH] calls=%d maxActions=%d capHitPlans=%d atCapPlans=%d ownActions=%d meanOwn=%.3f%n",
                    calls, maxRoundActions(), LIVE_CAP_HIT_PLANS.get(), LIVE_AT_CAP_PLANS.get(),
                    LIVE_OWN_ACTIONS.get(), LIVE_OWN_ACTIONS.get() / (double) calls);
        }
        if (plan == null || plan.actions().isEmpty()) {
            return new PlannerPick(-1, "");
        }
        if (gapGateEnabled()) {
            RoundOut myopic = myopicRound(new MarsGame(world), player.getUuid(), seed, maxRoundActions(), false);
            if (myopic == null || plan.score() <= myopic.score() + 1e-12) {
                return new PlannerPick(-1, "");
            }
        }
        String key = firstActionKey(plan.actions());
        int idx = -1;
        for (int i = 0; i < decision.candidates().size(); i++) {
            int id = decision.candidates().get(i).id();
            String k;
            if (type == DecisionType.BUILD_CARD) {
                k = id == BuildCardDecisions.STOP ? "ADV" : "BUILD:" + id;
            } else if (type == DecisionType.STANDARD_ACTION) {
                k = id == StandardActionDecisions.STOP ? "ADV" : "STD:" + id;
            } else {
                k = id == BlueActionDecisions.STOP ? "ADV" : "BLUE:" + id;
            }
            if (k.equals(key)) {
                idx = i;
                break;
            }
        }
        if (idx < 0 && type == DecisionType.STANDARD_ACTION
                && (key.startsWith("BLUE:") || "ADV".equals(key))) {
            // Planner wants a blue action (or to leave phase 3): stop the standard menu so the live turn proceeds to
            // the blue-action menu where the same plan key is resolved, or to build/endgame/skip for ADV.
            idx = candidateIndex(decision, StandardActionDecisions.STOP);
        } else if (idx < 0 && type == DecisionType.PERFORM_BLUE_ACTION && "ADV".equals(key)) {
            idx = candidateIndex(decision, BlueActionDecisions.STOP);
        } else if (idx < 0 && type == DecisionType.BUILD_CARD && "BONUS".equals(key)) {
            // Live build-card STOP takes the free phase-2 bonus slot before ending the turn (PickExtraBonusSecondPhase).
            idx = candidateIndex(decision, BuildCardDecisions.STOP);
        }
        return new PlannerPick(idx, key);
    }

    public Report run(Path out, int statesWanted, int maxGames, int maxPerGame) throws Exception {
        List<Row> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int capturedGames = 0;
        long start = System.currentTimeMillis();
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            Random outerRng = ScopedRandom.push(new Random(baseSeed() ^ (gameIndex * 0x9E3779B97F4A7C15L)));
            MarsGame game = newGame();
            int[] perGame = {0};
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
                    if (search.isBusy() || decision.type() != DecisionType.PICK_PHASE
                            || decision.candidates().size() < 2 || rows.size() >= statesWanted
                            || perGame[0] >= maxPerGame) {
                        return;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision);
                    if (!seen.add(key)) {
                        return;
                    }
                    try {
                        Row row = probeState(gameIndex, current, player, decision, index);
                        if (row.pairs() > 0) {
                            rows.add(row);
                            perGame[0]++;
                        }
                    } catch (RuntimeException e) {
                        if (failureCount[0]++ == 0) {
                            System.out.println("[FULLROUND-FAIL] " + e);
                            e.printStackTrace(System.out);
                        }
                    }
                }
            };
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            boolean captured = false;
            try {
                simulation.processSimulation(game);
            } finally {
                DecisionProbe.set(previous);
                ScopedRandom.pop(outerRng);
            }
            if (perGame[0] > 0) {
                capturedGames++;
                captured = true;
            }
            if (!captured && gameIndex == 1) {
                // keep going: some first games may not expose a captured state within maxPerGame
            }
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        Report report = summarize(rows, games, capturedGames, out, valueCalls[0],
                (System.currentTimeMillis() - start) / 1000L);
        System.out.printf(Locale.ROOT,
                "[FULLROUND] states=%d games=%d capturedGames=%d pairs=%d ownPairCases=%d ownPickDiffers=%d "
                        + "meanOwnDelta=%.4f canonicalCases=%d canonicalDiffers=%d plannerTwoBuilds=%d "
                        + "myopicTwoBuilds=%d canonicalDelta=%.4f plannerBeatsMyopic=%d meanPairDelta=%.4f "
                        + "valueCalls=%d elapsed=%ds%n",
                report.states(), report.games(), report.capturedGames(), report.pairs(),
                report.ownPairCases(), report.ownPickDiffers(), report.meanOwnDelta(),
                report.canonicalCases(), report.canonicalDiffers(), report.plannerTwoBuilds(),
                report.myopicTwoBuilds(), report.canonicalDelta(), report.plannerBeatsMyopic(),
                report.meanPairDelta(), report.valueCalls(), report.elapsedSeconds());
        return report;
    }

    /** Intra-phase decision intermediate: real action menus with at least one later triggered phase still to execute. */
    public ActReport runActionDecisions(Path out, int statesWanted, int maxGames, int maxPerGame) throws Exception {
        List<ActRow> rows = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0;
        int capturedGames = 0;
        long start = System.currentTimeMillis();
        while (rows.size() < statesWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            Random outerRng = ScopedRandom.push(new Random(baseSeed() ^ (gameIndex * 0x9E3779B97F4A7C15L)));
            MarsGame game = newGame();
            int[] perPhase = new int[7];
            int[] capturedHere = {0};
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
                    if (search.isBusy() || rows.size() >= statesWanted) {
                        return;
                    }
                    DecisionType t = decision.type();
                    if (t != DecisionType.BUILD_CARD && t != DecisionType.STANDARD_ACTION
                            && t != DecisionType.PERFORM_BLUE_ACTION) {
                        return;
                    }
                    int phase = current.getCurrentPhase();
                    if (phase < 1 || phase > 5 || perPhase[phase] >= maxPerGame) {
                        return;
                    }
                    if (decision.candidates().size() < 2 || index < 0 || index >= decision.candidates().size()) {
                        return;
                    }
                    String later = laterTriggeredPhases(current);
                    if (later.isEmpty()) {
                        return;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":" + t + ":"
                            + current.getCurrentPhase() + ":" + java.util.Arrays.hashCode(decision.observation())
                            + ":" + ids(decision) + ":" + index;
                    if (!seen.add(key)) {
                        return;
                    }
                    try {
                        ActRow row = probeAction(gameIndex, current, player, decision, index, t, later);
                        if (row != null) {
                            rows.add(row);
                            perPhase[phase]++;
                            capturedHere[0]++;
                        }
                    } catch (RuntimeException e) {
                        if (failureCount[0]++ == 0) {
                            System.out.println("[FULLROUNDACT-FAIL] " + e);
                            e.printStackTrace(System.out);
                        }
                    }
                }
            };
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                simulation.processSimulation(game);
            } finally {
                DecisionProbe.set(previous);
                ScopedRandom.pop(outerRng);
            }
            if (capturedHere[0] > 0) capturedGames++;
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        int changesActual = (int) rows.stream().filter(ActRow::plannerDiffActual).count();
        int changesMyopic = (int) rows.stream().filter(ActRow::plannerDiffMyopic).count();
        int beats = (int) rows.stream().filter(r -> r.delta() > 1e-6).count();
        double meanDelta = rows.stream().filter(r -> r.plannerScore() > Double.NEGATIVE_INFINITY)
                .mapToDouble(ActRow::delta).average().orElse(0);
        ActReport report = new ActReport(rows.size(), games, capturedGames, changesActual, changesMyopic,
                beats, meanDelta, valueCalls[0], (System.currentTimeMillis() - start) / 1000L,
                out.toString());
        System.out.printf(Locale.ROOT,
                "[FULLROUNDACT] decisions=%d games=%d capturedGames=%d plannerChangesActual=%d "
                        + "plannerChangesMyopic=%d plannerBeatsMyopic=%d meanDelta=%.4f valueCalls=%d elapsed=%ds%n",
                report.decisions(), report.games(), report.capturedGames(), report.plannerChangesActual(),
                report.plannerChangesMyopic(), report.plannerBeatsMyopic(), report.meanDelta(),
                report.valueCalls(), report.elapsedSeconds());
        System.out.println("[FULLROUNDACT] " + new ObjectMapper().writeValueAsString(report));
        return report;
    }

    /** Snapshot of a real intra-phase decision for paired live-continuation outcome validation. */
    private record Snap(int id, MarsGame game, String uuid, DecisionType type, int turn, int phase,
                        List<Integer> ids, int actualIndex, int plannerIndex,
                        String actualKey, String plannerKey, String laterPhases,
                        List<String> plannerActions) {
    }

    private static final class StopRound extends RuntimeException {
    }

    private final class ForcedFirst implements DecisionProbe.Hook {
        private final Snap snap;
        private final int forcedIndex;
        private boolean used;

        private ForcedFirst(Snap snap, int forcedIndex) {
            this.snap = snap;
            this.forcedIndex = forcedIndex;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame current, Player player) {
            if (used || search.isBusy()) {
                return -1;
            }
            if (!player.getUuid().equals(snap.uuid) || decision.type() != snap.type
                    || current.getTurns() != snap.turn || current.getCurrentPhase() != snap.phase) {
                return -1;
            }
            if (decision.candidates().size() != snap.ids.size()) {
                return -1;
            }
            for (int i = 0; i < snap.ids.size(); i++) {
                if (decision.candidates().get(i).id() != snap.ids.get(i)) {
                    return -1;
                }
            }
            if (forcedIndex < 0 || forcedIndex >= decision.candidates().size()) {
                return -1;
            }
            used = true;
            return forcedIndex;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
        }
    }

    /** Executes the planner's whole action/ADV sequence on the live engine, then lets the current agent finish. */
    /** Replays the LIVE per-decision planner treatment: at every own BUILD_CARD with later phases pick planner's choice. */
    private final class RepeatedPlannerHook implements DecisionProbe.Hook {
        private final Snap snap;
        private final Set<String> typeFilter = filterSet("ares.fullround.repeatTypes");
        private final Set<String> phaseFilter = filterSet("ares.fullround.repeatPhases");
        private final Set<String> keyFilter = filterSet("ares.fullround.repeatKeys");
        private final boolean skipFirst = Boolean.parseBoolean(
                System.getProperty("ares.fullround.skipFirstRepeat", "false"));
        private boolean firstSeen;
        private boolean planning;
        private boolean used;

        private RepeatedPlannerHook(Snap snap) {
            this.snap = snap;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame current, Player player) {
            if (planning || search.isBusy() || !player.getUuid().equals(snap.uuid)) {
                return -1;
            }
            if (!typeFilter.isEmpty() && !typeFilter.contains(decision.type().name())) {
                return -1;
            }
            if (!phaseFilter.isEmpty() && !phaseFilter.contains(String.valueOf(current.getCurrentPhase()))) {
                return -1;
            }
            if (skipFirst && !firstSeen) {
                firstSeen = true;
                return -1;
            }
            planning = true;
            try {
                PlannerPick pick = plannerPick(current, player, decision);
                if (pick.index() < 0) {
                    return -1;
                }
                if (!keyFilter.isEmpty()) {
                    String kind = pick.key().split(":", 2)[0];
                    if (!keyFilter.contains(kind)) {
                        return -1;
                    }
                }
                used = true;
                return pick.index();
            } finally {
                planning = false;
            }
        }

        @Override
        public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
        }
    }

    private static Set<String> filterSet(String property) {
        String raw = System.getProperty(property, "").trim();
        if (raw.isEmpty()) {
            return Set.of();
        }
        Set<String> out = new HashSet<>();
        for (String part : raw.split(",")) {
            String v = part.trim();
            if (!v.isEmpty()) out.add(v);
        }
        return out;
    }

    private final class PlanHook implements DecisionProbe.Hook {
        private final Snap snap;
        private final List<String> plan;
        private int pos;
        private String skipState;
        private boolean used;
        private boolean failed;

        private PlanHook(Snap snap) {
            this.snap = snap;
            this.plan = snap.plannerActions;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame current, Player player) {
            if (failed || search.isBusy() || !player.getUuid().equals(snap.uuid)) {
                return -1;
            }
            if (pos >= plan.size() && skipState == null) {
                return -1;
            }
            DecisionType t = decision.type();
            if (t != DecisionType.BUILD_CARD && t != DecisionType.STANDARD_ACTION
                    && t != DecisionType.PERFORM_BLUE_ACTION) {
                return -1;
            }
            String state = current.getStateType().name();
            if (skipState != null) {
                if (skipState.equals(state)) {
                    int stop = stopIndex(decision, t);
                    if (stop >= 0) {
                        used = true;
                        return stop;
                    }
                    return -1;
                }
                skipState = null;
            }
            // Drop ADV entries already passed by automatic engine phase advancement.
            while (pos < plan.size() && plan.get(pos).startsWith("ADV:")) {
                String target = plan.get(pos).substring(4);
                int curOrder = phaseOrder(state);
                int targetOrder = phaseOrder(target);
                if (targetOrder < curOrder) {
                    pos++;
                    continue;
                }
                break;
            }
            if (pos >= plan.size()) {
                return -1;
            }
            String next = plan.get(pos);
            if (next.startsWith("ADV:")) {
                String target = next.substring(4);
                if (target.equals(state)) {
                    pos++;
                    skipState = target;
                    int stop = stopIndex(decision, t);
                    if (stop >= 0) {
                        used = true;
                        return stop;
                    }
                    failed = true;
                    return -1;
                }
                return -1;
            }
            if (next.equals("BONUS") && t == DecisionType.BUILD_CARD) {
                int stop = stopIndex(decision, t);
                if (stop >= 0) {
                    pos++;
                    used = true;
                    return stop;
                }
                failed = true;
                return -1;
            }
            if (next.startsWith("BUILD:") && t == DecisionType.BUILD_CARD) {
                int id = parseId(next, 6);
                int idx = candidateIndex(decision, id);
                if (idx < 0) {
                    failed = true;
                    return -1;
                }
                pos++;
                used = true;
                return idx;
            }
            if (next.startsWith("STD:") && t == DecisionType.STANDARD_ACTION) {
                int id = parseId(next, 4);
                int idx = candidateIndex(decision, id);
                if (idx < 0) {
                    failed = true;
                    return -1;
                }
                pos++;
                used = true;
                return idx;
            }
            if (next.startsWith("BLUE:")) {
                if (t == DecisionType.PERFORM_BLUE_ACTION) {
                    int id = parseId(next, 5);
                    int idx = candidateIndex(decision, id);
                    if (idx < 0) {
                        failed = true;
                        return -1;
                    }
                    pos++;
                    used = true;
                    return idx;
                }
                if (t == DecisionType.STANDARD_ACTION) {
                    // Our phase-3 plan can pick a blue action without a standard action: stop the standard menu first.
                    int stop = stopIndex(decision, t);
                    if (stop >= 0) {
                        used = true;
                        return stop;
                    }
                }
            }
            if (next.equals("UNMI")) {
                int idx = candidateIndex(decision, 0);
                if (t == DecisionType.UNMI_RT && idx >= 0) {
                    pos++;
                    used = true;
                    return idx;
                }
            }
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
        }
    }

    private static int parseId(String action, int prefixLen) {
        String rest = action.substring(prefixLen);
        int colon = rest.indexOf(':');
        String num = colon >= 0 ? rest.substring(0, colon) : rest;
        try {
            return Integer.parseInt(num);
        } catch (NumberFormatException e) {
            return Integer.MIN_VALUE;
        }
    }

    private static int candidateIndex(Decision decision, int id) {
        for (int i = 0; i < decision.candidates().size(); i++) {
            if (decision.candidates().get(i).id() == id) return i;
        }
        return -1;
    }

    private static int stopIndex(Decision decision, DecisionType type) {
        int stopId = switch (type) {
            case BUILD_CARD -> BuildCardDecisions.STOP;
            case STANDARD_ACTION -> StandardActionDecisions.STOP;
            case PERFORM_BLUE_ACTION -> BlueActionDecisions.STOP;
            default -> Integer.MIN_VALUE;
        };
        return candidateIndex(decision, stopId);
    }

    private static int phaseOrder(String stateOrType) {
        if ("BUILD_GREEN_PROJECTS".equals(stateOrType)) return 1;
        if ("BUILD_BLUE_RED_PROJECTS".equals(stateOrType)) return 2;
        if ("PERFORM_BLUE_ACTION".equals(stateOrType)) return 3;
        if ("COLLECT_INCOME".equals(stateOrType)) return 4;
        if ("DRAFT_CARDS".equals(stateOrType)) return 5;
        return 0;
    }

    private static final class SnapDraft {
        final int gameIndex;
        final MarsGame game;
        final String uuid;
        final DecisionType type;
        final int turn;
        final int phase;
        final List<Integer> ids;
        final int actualIndex;
        final int plannerIndex;
        final String actualKey;
        final String plannerKey;
        final String later;
        final List<String> plannerActions;
        final double plannerScore;
        final double plannerSpread;
        final double plannerLeafMin;
        final double plannerLeafMax;
        final double plannerMinusMyopic;
        final double myopicScore;

        SnapDraft(int gameIndex, MarsGame game, String uuid, DecisionType type, int turn, int phase,
                  List<Integer> ids, int actualIndex, int plannerIndex,
                  String actualKey, String plannerKey, String later, List<String> plannerActions,
                  double plannerScore, double plannerSpread, double plannerLeafMin, double plannerLeafMax,
                  double plannerMinusMyopic, double myopicScore) {
            this.gameIndex = gameIndex;
            this.game = game;
            this.uuid = uuid;
            this.type = type;
            this.turn = turn;
            this.phase = phase;
            this.ids = ids;
            this.actualIndex = actualIndex;
            this.plannerIndex = plannerIndex;
            this.actualKey = actualKey;
            this.plannerKey = plannerKey;
            this.later = later;
            this.plannerActions = plannerActions;
            this.plannerScore = plannerScore;
            this.plannerSpread = plannerSpread;
            this.plannerLeafMin = plannerLeafMin;
            this.plannerLeafMax = plannerLeafMax;
            this.plannerMinusMyopic = plannerMinusMyopic;
            this.myopicScore = myopicScore;
        }
    }

    /**
     * Captures real intra-phase decision snapshots, then replays each snapshot in paired determinized worlds with the
     * first decision forced to the ACTUAL live action vs the PLANNER first action, continuing the rest of the round
     * with the current engine agent and scoring the end-of-round state with the critic (terminal margin at GAME_END).
     * This is the decision-level quality check on LIVE continuation rather than planner/myopic leaves.
     */
    public OutReport runOutcomeCheck(Path out, int decisionsWanted, int maxGames, int maxPerGame, int worlds)
            throws Exception {
        List<SnapDraft> drafts = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int[] pendingSeen = {0, 0};
        Map<TurnType, Integer> pendingTypes = new java.util.HashMap<>();
        int games = 0;
        long start = System.currentTimeMillis();
        while (drafts.size() < decisionsWanted && games < maxGames) {
            games++;
            final int gameIndex = games;
            Random outerRng = ScopedRandom.push(new Random(baseSeed() ^ (gameIndex * 0x9E3779B97F4A7C15L)));
            MarsGame game = newGame();
            int[] perPhase = new int[7];
            int[] perGameTotal = new int[1];
            DecisionProbe.Hook hook = new DecisionProbe.Hook() {
                @Override
                public int beforeChoice(Decision decision, MarsGame current, Player player) {
                    return -1;
                }

                @Override
                public void afterChoice(Decision decision, MarsGame current, Player player, int index) {
                    if (search.isBusy() || drafts.size() >= decisionsWanted) {
                        return;
                    }
                    DecisionType t = decision.type();
                    if (t != DecisionType.BUILD_CARD && t != DecisionType.STANDARD_ACTION
                            && t != DecisionType.PERFORM_BLUE_ACTION) {
                        return;
                    }
                    int phase = current.getCurrentPhase();
                    if (phase < 1 || phase > 5 || perGameTotal[0] >= maxPerGame) {
                        return;
                    }
                    if (decision.candidates().size() < 2 || index < 0 || index >= decision.candidates().size()) {
                        return;
                    }
                    String later = laterTriggeredPhases(current);
                    if (later.isEmpty()) {
                        return;
                    }
                    String key = current.getTurns() + ":" + player.getUuid() + ":" + t + ":" + phase + ":"
                            + java.util.Arrays.hashCode(decision.observation()) + ":" + ids(decision) + ":" + index;
                    if (!seen.add(key)) {
                        return;
                    }
                    try {
                        MarsGame state = new MarsGame(current);
                        clearNextTurns(state);
                        long planSeed = 0x9E3779B97F4A7C15L ^ (drafts.size() * 0x9E3779B97F4A7C15L);
                        MarsGame planWorld = determinized(state, player.getUuid(), planSeed);
                        RoundOut planner = planRound(planWorld, player.getUuid(), planSeed, maxRoundActions(), false);
                        RoundOut myopic = myopicRound(new MarsGame(planWorld), player.getUuid(), planSeed,
                                maxRoundActions(), false);
                        if (planner == null) {
                            return;
                        }
                        if (Boolean.parseBoolean(System.getProperty("ares.fullround.gateGap", "false"))
                                && (myopic == null || planner.score() <= myopic.score() + 1e-12)) {
                            return;
                        }
                        String plannerKey = firstActionKey(planner.actions());
                        String actualKey = actualActionKey(decision, index, t);
                        int plannerIndex = -1;
                        for (int i = 0; i < decision.candidates().size(); i++) {
                            boolean bonusStop = "BONUS".equals(plannerKey) && t == DecisionType.BUILD_CARD
                                    && decision.candidates().get(i).id() == BuildCardDecisions.STOP;
                            if (bonusStop || actualActionKey(decision, i, t).equals(plannerKey)) {
                                plannerIndex = i;
                                break;
                            }
                        }
                        if (changedOnly() && plannerKey.equals(actualKey)) {
                            return;
                        }
                        // In phase 1/2 BUILD_CARD a STOP choice leads the live turn processor straight to skipTurn
                        // (clear builds, convert phase-2 bonus), which is exactly the planner's ADV/abandon phase.
                        if ((!"ADV".equals(plannerKey) || t == DecisionType.BUILD_CARD) && plannerIndex >= 0) {
                            Player pendingOther = other(current, player);
                            if (pendingOther.getNextTurn() != null) {
                                pendingSeen[0]++;
                                pendingTypes.merge(pendingOther.getNextTurn().getType(), 1, Integer::sum);
                            }
                            if (player.getNextTurn() != null) pendingSeen[1]++;
                            List<Integer> candIds = new ArrayList<>();
                            for (var c : decision.candidates()) candIds.add(c.id());
                            drafts.add(new SnapDraft(gameIndex, state, player.getUuid(), t, current.getTurns(), phase,
                                    candIds, index, plannerIndex, actualKey, plannerKey, later,
                                    new ArrayList<>(planner.actions()),
                                    planner.score(), planner.leafSpread(), planner.leafMin(), planner.leafMax(),
                                    myopic == null ? 0.0 : planner.score() - myopic.score(),
                                    myopic == null ? 0.0 : myopic.score()));
                            perPhase[phase]++;
                            perGameTotal[0]++;
                        }
                    } catch (RuntimeException e) {
                        if (failureCount[0]++ == 0) {
                            System.out.println("[FULLROUNDOUT-CAP-FAIL] " + e);
                            e.printStackTrace(System.out);
                        }
                    }
                }
            };
            DecisionProbe.Hook previous = DecisionProbe.set(hook);
            try {
                simulation.processSimulation(game);
            } finally {
                DecisionProbe.set(previous);
                ScopedRandom.pop(outerRng);
            }
        }
        List<OutRow> rows = new ArrayList<>();
        int matched = 0;
        int compared = 0;
        int better = 0;
        for (int s = 0; s < drafts.size(); s++) {
            SnapDraft d = drafts.get(s);
            Snap snap = new Snap(s, d.game, d.uuid, d.type, d.turn, d.phase, d.ids,
                    d.actualIndex, d.plannerIndex, d.actualKey, d.plannerKey, d.later, d.plannerActions);
            matched++;
            double sumA = 0, sumP = 0, sumFirst = 0, sumPred = 0, sumAPol = 0, sumPPol = 0, sumPolStart = 0;
            double sumAMargin = 0, sumPMargin = 0, sumFMargin = 0, sumRepeated = 0;
            int ok = 0, pBetter = 0, firstBetter = 0, polBetter = 0, pMarginBetter = 0, rBetter = 0;
            List<String> lastPlan = List.of();
            String lastFirst = d.plannerKey;
            for (int w = 0; w < worlds; w++) {
                long seed = 0xC0FFEEL + s * 1009L + w * 7919L;
                // Plan and all replay arms share the SAME determinized world (no hidden-info peek for the planner).
                MarsGame world = determinized(snap.game, snap.uuid, seed);
                RoundOut worldPlan = planRound(new MarsGame(world), snap.uuid, seed, maxRoundActions(), false);
                if (worldPlan == null || worldPlan.actions().isEmpty()) continue;
                String first = firstActionKey(worldPlan.actions());
                if ("ADV".equals(first) && snap.type != DecisionType.BUILD_CARD) continue;
                int idx = -1;
                for (int i = 0; i < snap.ids.size(); i++) {
                    int id = snap.ids.get(i);
                    String k = snap.type == DecisionType.BUILD_CARD
                            ? (id == BuildCardDecisions.STOP ? "ADV" : "BUILD:" + id)
                            : snap.type == DecisionType.STANDARD_ACTION
                            ? (id == StandardActionDecisions.STOP ? "ADV" : "STD:" + id)
                            : (id == BlueActionDecisions.STOP ? "ADV" : "BLUE:" + id);
                    boolean bonusStop = "BONUS".equals(first) && snap.type == DecisionType.BUILD_CARD
                            && id == BuildCardDecisions.STOP;
                    if (bonusStop || k.equals(first)) {
                        idx = i;
                        break;
                    }
                }
                if (idx < 0) continue;
                Snap worldSnap = new Snap(snap.id, world, snap.uuid, snap.type, snap.turn, snap.phase,
                        snap.ids, snap.actualIndex, idx, snap.actualKey, first, snap.laterPhases,
                        worldPlan.actions());
                ReplayResult ar = replayWithHook(snap, new MarsGame(world), new ForcedFirst(snap, d.actualIndex), seed);
                ReplayResult fr = replayWithHook(snap, new MarsGame(world), new ForcedFirst(snap, idx), seed);
                if (firstOnly()) {
                    if (!ar.ok() || !fr.ok()) continue;
                    double a = ar.leaf(), f = fr.leaf();
                    ok++;
                    sumA += a;
                    sumP += a;
                    sumFirst += f;
                    sumPred += worldPlan.score();
                    sumAPol += a;
                    sumPPol += a;
                    sumPolStart += a;
                    sumAMargin += ar.pointMargin();
                    sumPMargin += ar.pointMargin();
                    sumFMargin += fr.pointMargin();
                    sumRepeated += a;
                    if (f > a + 1e-9) firstBetter++;
                    if (fr.pointMargin() > ar.pointMargin()) pMarginBetter++;
                    lastPlan = worldPlan.actions();
                    lastFirst = first;
                    continue;
                }
                ReplayResult pr = replayWithHook(worldSnap, new MarsGame(world), new PlanHook(worldSnap), seed);
                RepeatedPlannerHook repeatedHook = new RepeatedPlannerHook(snap);
                ReplayResult rr = replayWithHook(snap, new MarsGame(world), repeatedHook, seed);
                Rollout ap = applyFirstAndPolicyRollout(snap, world, d.actualIndex, seed);
                Rollout pp = applyFirstAndPolicyRollout(snap, world, idx, seed);
                Rollout polStart = finishRoundWithPolicy(new MarsGame(world), snap.uuid, seed);
                if (!ar.ok() || !pr.ok() || !fr.ok() || !rr.ok()
                        || ap == null || pp == null || polStart == null) continue;
                double a = ar.leaf(), f = fr.leaf(), p = pr.leaf();
                ok++;
                sumA += a;
                sumP += p;
                sumFirst += f;
                sumPred += worldPlan.score();
                sumAPol += ap.score();
                sumPPol += pp.score();
                sumPolStart += polStart.score();
                sumAMargin += ar.pointMargin();
                sumPMargin += pr.pointMargin();
                sumFMargin += fr.pointMargin();
                sumRepeated += rr.leaf();
                if (p > a + 1e-9) pBetter++;
                if (f > a + 1e-9) firstBetter++;
                if (pp.score() > ap.score() + 1e-9) polBetter++;
                if (pr.pointMargin() > ar.pointMargin()) pMarginBetter++;
                if (rr.leaf() > a + 1e-9) rBetter++;
                lastPlan = worldPlan.actions();
                lastFirst = first;
            }
            if (ok > 0) {
                compared++;
                if (sumP / ok > sumA / ok) better++;
                double pred = sumPred / ok, act = sumA / ok, full = sumP / ok;
                rows.add(new OutRow(s, d.gameIndex, d.turn, d.phase, d.type.name(), d.actualKey, lastFirst, d.later,
                        worlds, act, full, (sumP - sumA) / ok, pBetter,
                        sumFirst / ok, (sumFirst - sumA) / ok, firstBetter,
                        pred, pred - act, pred - full,
                        sumAPol / ok, sumPPol / ok, (sumPPol - sumAPol) / ok, polBetter,
                        sumPolStart / ok, (sumPolStart - sumA) / ok,
                        sumAMargin / ok, sumPMargin / ok, (sumPMargin - sumAMargin) / ok, pMarginBetter,
                        (sumFMargin - sumAMargin) / ok,
                        sumRepeated / ok, (sumRepeated - sumA) / ok, rBetter,
                        ok, lastPlan, d.plannerScore, d.plannerSpread, d.plannerLeafMin, d.plannerLeafMax,
                        d.plannerMinusMyopic, d.myopicScore));
            }
        }
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), rows);
        double meanDelta = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::meanDelta).average().orElse(0);
        double firstMeanDelta = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::firstMeanDelta).average().orElse(0);
        double predMinusAct = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::predictedMinusActual).average().orElse(0);
        double predMinusFull = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::predictedMinusReplayFull).average().orElse(0);
        int overopt = (int) rows.stream().filter(r -> r.worldsValid() > 0
                && r.predictedMinusActual() > 1e-6 && r.meanDelta() < -1e-6).count();
        int firstBetter = rows.stream().mapToInt(OutRow::firstBetterWorlds).sum();
        int fullBetterWorlds = rows.stream().mapToInt(OutRow::plannerBetterWorlds).sum();
        double policyMean = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::policyMeanDelta).average().orElse(0);
        int policyRowsBetter = (int) rows.stream().filter(r -> r.worldsValid() > 0
                && r.policyMeanDelta() > 1e-9).count();
        int policyWorldsBetter = rows.stream().mapToInt(OutRow::policyPlannerBetterWorlds).sum();
        double policyStartMinusActual = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::policyStartMinusActual).average().orElse(0);
        double pointMarginDelta = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::pointMarginDelta).average().orElse(0);
        double firstPointMarginDelta = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::firstPointMarginDelta).average().orElse(0);
        int pointMarginBetterRows = (int) rows.stream().filter(r -> r.worldsValid() > 0
                && r.pointMarginDelta() > 1e-9).count();
        int pointMarginBetterWorlds = rows.stream().mapToInt(OutRow::plannerBetterPointsWorlds).sum();
        double repeatedMeanDelta = rows.stream().filter(r -> r.worldsValid() > 0)
                .mapToDouble(OutRow::repeatedMeanDelta).average().orElse(0);
        int repeatedBetterRows = (int) rows.stream().filter(r -> r.worldsValid() > 0
                && r.repeatedMeanDelta() > 1e-9).count();
        int repeatedBetterWorlds = rows.stream().mapToInt(OutRow::repeatedBetterWorlds).sum();
        OutReport report = new OutReport(drafts.size(), matched, compared, better, meanDelta,
                firstBetter, firstMeanDelta, predMinusAct, predMinusFull, overopt,
                policyRowsBetter, policyMean, policyWorldsBetter, policyStartMinusActual,
                pointMarginBetterRows, pointMarginDelta, pointMarginBetterWorlds, firstPointMarginDelta,
                repeatedMeanDelta, repeatedBetterRows, repeatedBetterWorlds,
                valueCalls[0], (System.currentTimeMillis() - start) / 1000L, out.toString());
        System.out.printf(Locale.ROOT,
                "[FULLROUNDOUT] decisions=%d matched=%d compared=%d plannerBetter=%d meanDelta=%.4f "
                        + "firstBetterWorlds=%d firstMeanDelta=%.4f fullBetterWorlds=%d "
                        + "predMinusActual=%.4f predMinusReplayFull=%.4f overopt=%d "
                        + "policyBetterRows=%d policyMeanDelta=%.4f policyBetterWorlds=%d "
                        + "policyStartMinusActual=%.4f pointMarginBetterRows=%d pointMarginDelta=%.4f "
                        + "pointMarginBetterWorlds=%d firstPointMarginDelta=%.4f "
                        + "repeatedMeanDelta=%.4f repeatedBetterRows=%d repeatedBetterWorlds=%d "
                        + "valueCalls=%d elapsed=%ds%n",
                report.decisions(), report.matchedAction(), report.compared(), report.plannerBetter(),
                report.meanDelta(), firstBetter, firstMeanDelta, fullBetterWorlds,
                report.predictedMinusActualMean(), report.predictedMinusReplayMean(),
                report.predictedBetterActualButReplayWorse(),
                report.policyBetterRows(), report.policyMeanDelta(), report.policyBetterWorlds(),
                report.policyStartMinusActualMean(),
                report.pointMarginBetterRows(), report.pointMarginMeanDelta(),
                report.pointMarginBetterWorlds(), report.firstPointMarginMeanDelta(),
                report.repeatedMeanDelta(), report.repeatedBetterRows(), report.repeatedBetterWorlds(),
                report.valueCalls(), report.elapsedSeconds());
        System.out.println("[FULLROUNDOUT-PENDING] oppPendingSnapshots=" + pendingSeen[0]
                + " selfPendingSnapshots=" + pendingSeen[1] + " types=" + pendingTypes);
        System.out.println("[FULLROUNDOUT] " + new ObjectMapper().writeValueAsString(report));
        return report;
    }

    private MarsGame determinized(MarsGame state, String uuid, long seed) {
        MarsGame sim = new MarsGame(state);
        clearNextTurns(sim);
        Determinizer.shuffle(sim, uuid, seed);
        return sim;
    }

    /** Applies one forced first action on the world copy, then finishes the round with the planner's policy model. */
    private Rollout applyFirstAndPolicyRollout(Snap snap, MarsGame world, int actionIndex, long seed) {
        MarsGame state = new MarsGame(world);
        clearNextTurns(state);
        int id = snap.ids.get(actionIndex);
        boolean stop = (snap.type == DecisionType.BUILD_CARD && id == BuildCardDecisions.STOP)
                || (snap.type == DecisionType.STANDARD_ACTION && id == StandardActionDecisions.STOP)
                || (snap.type == DecisionType.PERFORM_BLUE_ACTION && id == BlueActionDecisions.STOP);
        try {
            if (stop) {
                MarsGame adv = advancePhase(state, snap.uuid, state.getStateType(), seed);
                if (adv == null) return null;
                state = adv;
            } else {
                Player me = state.getPlayerByUuid(snap.uuid);
                if (!search.applyOn(state, me, id, snap.type, seed)) return null;
                state = opponentOnePolicyAction(state, snap.uuid, seed);
            }
        } catch (RuntimeException e) {
            return null;
        }
        return finishRoundWithPolicy(state, snap.uuid, seed);
    }

    private record ReplayResult(boolean ok, double leaf, int pointMargin) {
        static ReplayResult fail() {
            return new ReplayResult(false, Double.NaN, 0);
        }
    }

    private ReplayResult replayWithHook(Snap snap, MarsGame start, DecisionProbe.Hook hook, long seed) {
        MarsGame sim = new MarsGame(start);
        clearNextTurns(sim);
        int startTurns = sim.getTurns();
        DecisionProbe.Hook prev = DecisionProbe.set(hook);
        Random prevRng = ScopedRandom.push(new Random(seed ^ 0x5A17C0DEL));
        try {
            simulation.processSimulation(sim, g -> {
                if (g.getStateType() == StateType.GAME_END
                        || (!toGame() && g.getTurns() > startTurns
                        && g.getStateType() == StateType.PICK_PHASE)) {
                    throw new StopRound();
                }
            });
        } catch (StopRound stop) {
            // reached end of round or game end
        } catch (RuntimeException e) {
            return ReplayResult.fail();
        } finally {
            ScopedRandom.pop(prevRng);
            DecisionProbe.set(prev);
        }
        if (hook instanceof ForcedFirst ff) {
            if (!ff.used) return ReplayResult.fail();
        } else if (hook instanceof PlanHook ph) {
            if (!ph.used || ph.failed) return ReplayResult.fail();
        }
        Player me = sim.getPlayerByUuid(snap.uuid);
        int mine = winPointsService.countWinPoints(me, sim);
        int theirs = sim.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(snap.uuid))
                .mapToInt(p -> winPointsService.countWinPoints(p, sim)).max().orElse(0);
        return new ReplayResult(true, eval(sim, snap.uuid), mine - theirs);
    }

    private ActRow probeAction(int gameIndex, MarsGame current, Player player, Decision decision, int index,
                               DecisionType type, String later) {
        MarsGame state = new MarsGame(current);
        clearNextTurns(state);
        leafEvaluator = null;
        long planSeed = seedCounter++;
        MarsGame world = determinized(state, player.getUuid(), planSeed);
        RoundOut planner = planRound(world, player.getUuid(), planSeed, maxRoundActions(), false);
        RoundOut myopic = myopicRound(new MarsGame(world), player.getUuid(), planSeed, maxRoundActions(), false);
        if (planner == null || myopic == null) {
            return null;
        }
        String actual = actualActionKey(decision, index, type);
        String plannerKey = firstActionKey(planner.actions);
        String myopicKey = firstActionKey(myopic.actions);
        double delta = planner.score() - myopic.score();
        return new ActRow(gameIndex, current.getTurns(), current.getCurrentPhase(), type.name(),
                decision.candidates().size(), later, actual, plannerKey, myopicKey,
                !actual.equals(plannerKey), !plannerKey.equals(myopicKey),
                planner.score(), myopic.score(), delta, planner.actions);
    }

    private static String laterTriggeredPhases(MarsGame game) {
        int current = game.getCurrentPhase();
        if (current < 1 || current > 5) {
            return "";
        }
        Set<Integer> phases = new java.util.TreeSet<>();
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            Integer cp = p.getChosenPhase();
            if (cp != null && cp > current && cp <= 5) {
                phases.add(cp);
            }
        }
        if (game.isDummyHandMode()) {
            try {
                int d = game.getCurrentDummyHand();
                if (d > current && d <= 5) {
                    phases.add(d);
                }
            } catch (RuntimeException ignored) {
            }
        }
        StringBuilder sb = new StringBuilder();
        for (int p : phases) {
            if (sb.length() > 0) sb.append(',');
            sb.append(p);
        }
        return sb.toString();
    }

    private static String actualActionKey(Decision decision, int index, DecisionType type) {
        int id = decision.candidates().get(index).id();
        if (type == DecisionType.BUILD_CARD) {
            return id == BuildCardDecisions.STOP ? "ADV" : "BUILD:" + id;
        }
        if (type == DecisionType.STANDARD_ACTION) {
            return id == StandardActionDecisions.STOP ? "ADV" : "STD:" + id;
        }
        if (type == DecisionType.PERFORM_BLUE_ACTION) {
            return id == BlueActionDecisions.STOP ? "ADV" : "BLUE:" + id;
        }
        return "?";
    }

    private static String firstActionKey(List<String> actions) {
        for (String a : actions) {
            if (a.startsWith("ADV")) return "ADV";
            if (a.equals("BONUS")) return "BONUS";
            if (a.startsWith("BUILD:")) {
                String[] parts = a.split(":");
                return parts[0] + ":" + parts[1];
            }
            if (a.startsWith("BLUE:")) {
                String[] parts = a.split(":");
                return parts[0] + ":" + parts[1];
            }
            if (a.startsWith("STD:")) {
                String[] parts = a.split(":");
                return parts[0] + ":" + parts[1];
            }
        }
        return "ADV";
    }

    private Row probeState(int gameIndex, MarsGame current, Player player, Decision decision, int actualIndex) {
        List<Integer> own = new ArrayList<>();
        for (var c : decision.candidates()) {
            own.add(c.id());
        }
        Player other = other(current, player);
        List<Integer> opp = PickPhaseDecisions.legalPhases(other);
        List<PairOut> pairOuts = new ArrayList<>();
        int beats = 0;
        double deltaSum = 0;
        int canonicalCases = 0, canonicalDiffers = 0, plannerTwo = 0, myopicTwo = 0;
        double canonicalDelta = 0;
        for (int ownP : own) {
            for (int oppP : opp) {
                long seed = seedCounter++;
                try {
                    MarsGame baseWorld = determinized(new MarsGame(current), player.getUuid(), seed);
                    MarsGame setup = setupState(baseWorld, player, ownP, oppP, seed);
                    RoundOut planner = planRound(setup, player.getUuid(), seed, maxRoundActions(), true);
                    RoundOut myopic = myopicRound(new MarsGame(setup), player.getUuid(), seed, maxRoundActions(), true);
                    if (planner == null || myopic == null) {
                        continue;
                    }
                    pairOuts.add(new PairOut(ownP, oppP, planner.score, myopic.score,
                            planner.actions, myopic.actions));
                    double d = planner.score - myopic.score;
                    deltaSum += d;
                    if (d > 1e-6) {
                        beats++;
                    }
                    boolean set12 = (ownP == 1 && oppP == 2) || (ownP == 2 && oppP == 1);
                    if (set12 && canonicalCases == 0) {
                        canonicalCases = 1;
                        canonicalDiffers = planner.actions.equals(myopic.actions) ? 0 : 1;
                        plannerTwo = buildCount(planner.actions) >= 2 ? 1 : 0;
                        myopicTwo = buildCount(myopic.actions) >= 2 ? 1 : 0;
                        canonicalDelta = d;
                    }
                } catch (RuntimeException e) {
                    if (failureCount[0]++ == 0) {
                        System.out.println("[FULLROUND-PAIR-FAIL] own=" + ownP + " opp=" + oppP + " " + e);
                        e.printStackTrace(System.out);
                    }
                }
            }
        }
        int pairs = pairOuts.size();
        int bestPlannerOwn = 0, bestMyopicOwn = 0;
        double bestPlannerMean = Double.NEGATIVE_INFINITY, bestMyopicMean = Double.NEGATIVE_INFINITY;
        int ownPairCases = 0;
        double ownDelta = 0;
        for (int ownP : own) {
            double sumP = 0, sumM = 0;
            int n = 0;
            for (PairOut po : pairOuts) {
                if (po.own == ownP) {
                    sumP += po.planner;
                    sumM += po.myopic;
                    n++;
                }
            }
            if (n > 0) {
                double mp = sumP / n;
                double mm = sumM / n;
                if (mp > bestPlannerMean) {
                    bestPlannerMean = mp;
                    bestPlannerOwn = ownP;
                }
                if (mm > bestMyopicMean) {
                    bestMyopicMean = mm;
                    bestMyopicOwn = ownP;
                }
            }
        }
        if (bestPlannerOwn != 0 && bestMyopicOwn != 0) {
            ownPairCases = 1;
            ownDelta = bestPlannerMean - bestMyopicMean;
        }
        int actualOwn = actualIndex >= 0 && actualIndex < decision.candidates().size()
                ? decision.candidates().get(actualIndex).id() : 0;
        return new Row(gameIndex, current.getTurns(), own.size(), opp.size(), pairs,
                bestPlannerOwn, bestMyopicOwn, bestPlannerOwn != 0 && bestPlannerOwn != bestMyopicOwn,
                ownDelta, canonicalCases, canonicalDiffers, plannerTwo, myopicTwo, canonicalDelta,
                beats, pairs == 0 ? 0 : deltaSum / pairs,
                actualOwn, bestPlannerOwn != 0 && actualOwn != 0 && bestPlannerOwn != actualOwn);
    }

    private record PairOut(int own, int opp, double planner, double myopic,
                           List<String> plannerActions, List<String> myopicActions) {
    }

    public record RoundOut(double score, List<String> actions, MarsGame finalState,
                           double leafSpread, double leafMin, double leafMax) {
        public RoundOut(double score, List<String> actions, MarsGame finalState) {
            this(score, actions, finalState, 0.0, 0.0, 0.0);
        }
    }

    private static final class Best {
        double score = Double.NEGATIVE_INFINITY;
        List<String> actions = List.of();
        MarsGame finalState;
    }

    /** Package-visible hooks for the owner-case correctness fixtures. */
    RoundOut diagnosticPlan(MarsGame state, String uuid, long seed, int maxActions) {
        return planRound(state, uuid, seed, maxActions, true);
    }

    RoundOut diagnosticMyopic(MarsGame state, String uuid, long seed, int maxActions) {
        return myopicRound(new MarsGame(state), uuid, seed, maxActions, true);
    }

    /** Full recursive planner over the rest of the round from a setup state (opponent already acted at phase entry). */
    private RoundOut planRound(MarsGame setup, String uuid, long seed, int maxActions, boolean prepareOpponentEntry) {
        return planRound(setup, uuid, seed, maxActions, prepareOpponentEntry, List.of());
    }

    private RoundOut planRound(MarsGame setup, String uuid, long seed, int maxActions,
                               boolean prepareOpponentEntry, List<Turn> pendingOpponentTurns) {
        Random prevRng = ScopedRandom.push(new Random(seed ^ PLAN_RNG_SALT));
        try {
            MarsGame start = prepareOpponentEntry ? preparePhase(setup, uuid, seed) : setup;
            if ((rerankSecondRound() || rerankTerminal() || rerankLiveRound())
                    && pendingOpponentTurns.isEmpty() && isActionPhase(start.getStateType())) {
                List<RootBranch> branches = planRootBranches(start, uuid, seed, maxActions);
                if (!branches.isEmpty()) {
                    branches.sort((a, b) -> Double.compare(b.score, a.score));
                    int k = Math.min(rerankTopK(), branches.size());
                    RootBranch chosen = branches.get(0);
                    double bestSecondary = Double.NEGATIVE_INFINITY;
                    for (int i = 0; i < k; i++) {
                        RootBranch br = branches.get(i);
                        double sec = rerankLiveRound()
                                ? liveRoundValue(br.finalState, uuid, seed)
                                : (rerankTerminal()
                                ? terminalPolicyValue(br.finalState, uuid, seed)
                                : secondRoundValue(br.finalState, uuid, seed));
                        if (Double.isFinite(sec) && sec > bestSecondary) {
                            bestSecondary = sec;
                            chosen = br;
                        }
                    }
                    double spread = 0.0, min = 0.0, max = 0.0;
                    if (chosen.finalState != null && chosen.finalState.getStateType() != StateType.GAME_END) {
                        Player me = chosen.finalState.getPlayerByUuid(uuid);
                        if (me != null) {
                            OnePlySearch.SymmetricStats stats = stateStats(chosen.finalState, me);
                            spread = stats.spread();
                            min = stats.min();
                            max = stats.max();
                        }
                    }
                    double score = Double.isFinite(bestSecondary) ? bestSecondary : chosen.score;
                    return new RoundOut(score, chosen.actions, chosen.finalState, spread, min, max);
                }
            }
            Best best = new Best();
            List<String> trail = new ArrayList<>();
            boolean pendingBeforeOwn = !pendingOpponentTurns.isEmpty()
                    && opponentActsBefore(setup, uuid);
            solvePlanner(start, uuid, seed, maxActions, trail, best, pendingOpponentTurns,
                    !pendingOpponentTurns.isEmpty(), pendingBeforeOwn);
            if (best.score == Double.NEGATIVE_INFINITY) {
                return null;
            }
            double spread = 0.0, min = 0.0, max = 0.0;
            if (leafEvaluator == null && best.finalState != null
                    && best.finalState.getStateType() != StateType.GAME_END) {
                Player me = best.finalState.getPlayerByUuid(uuid);
                if (me != null) {
                    OnePlySearch.SymmetricStats stats = stateStats(best.finalState, me);
                    spread = stats.spread();
                    min = stats.min();
                    max = stats.max();
                }
            }
            return new RoundOut(best.score, best.actions, best.finalState, spread, min, max);
        } finally {
            ScopedRandom.pop(prevRng);
        }
    }

    private static boolean isActionPhase(StateType st) {
        return st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS
                || st == StateType.PERFORM_BLUE_ACTION;
    }

    private static final class RootBranch {
        final String key;
        final double score;
        final List<String> actions;
        final MarsGame finalState;
        RootBranch(String key, double score, List<String> actions, MarsGame finalState) {
            this.key = key;
            this.score = score;
            this.actions = actions;
            this.finalState = finalState;
        }
    }

    /** One root action/ADV branch of the round planner: best continuation after each possible first action. */
    private List<RootBranch> planRootBranches(MarsGame start, String uuid, long seed, int maxActions) {
        List<RootBranch> out = new ArrayList<>();
        StateType st = start.getStateType();
        MarsGame leave = advancePhase(new MarsGame(start), uuid, st, seed);
        if (leave != null) {
            Best best = new Best();
            List<String> trail = new ArrayList<>();
            trail.add("ADV:" + st);
            solvePlanner(preparePhase(leave, uuid, seed), uuid, seed, maxActions, trail, best);
            if (best.score != Double.NEGATIVE_INFINITY) {
                out.add(new RootBranch("ADV:" + st, best.score, best.actions, best.finalState));
            }
        }
        Player me = start.getPlayerByUuid(uuid);
        if (me == null) return out;
        for (ActionCandidate ac : actionCandidates(start, me, st)) {
            MarsGame copy = new MarsGame(start);
            Player me2 = copy.getPlayerByUuid(uuid);
            try {
                if (ac.type() == null) {
                    if (!"BONUS".equals(ac.label())) continue;
                    pickExtraBonusTurnProcessor.processTurn(new PickExtraBonusSecondPhase(uuid), copy);
                } else if (!search.applyOn(copy, me2, ac.id, ac.type, seed)) {
                    continue;
                }
            } catch (RuntimeException ignored) {
                continue;
            }
            MarsGame afterOpp = opponentRootSearch()
                    ? opponentOneSearchAction(copy, uuid, seed)
                    : opponentOnePolicyAction(copy, uuid, seed);
            Best best = new Best();
            List<String> trail = new ArrayList<>();
            trail.add(ac.label);
            solvePlanner(afterOpp, uuid, seed, maxActions - 1, trail, best);
            if (best.score != Double.NEGATIVE_INFINITY) {
                out.add(new RootBranch(ac.label, best.score, best.actions, best.finalState));
            }
        }
        return out;
    }

    /** Live-continuation leaf: play one next round with the actual live-seat simulation and critic leaf. */
    private double liveRoundValue(MarsGame start, String uuid, long seed) {
        if (start == null) return Double.NaN;
        if (start.getStateType() == StateType.GAME_END) return eval(start, uuid);
        float v = search.stateLiveRoundValue(start, uuid, seed ^ (PLAN_RNG_SALT + 13));
        return Float.isFinite(v) ? v : Double.NaN;
    }

    /** Outcome-aligned terminal leaf: continue from finalState to GAME_END with policy play for both seats; terminal margin/20. */
    private double terminalPolicyValue(MarsGame start, String uuid, long seed) {
        if (start == null) return Double.NaN;
        Random prev = ScopedRandom.push(new Random(seed ^ (PLAN_RNG_SALT + 11)));
        try {
            MarsGame cur = new MarsGame(start);
            for (int guard = 0; guard < 80; guard++) {
                StateType st = cur.getStateType();
                if (st == StateType.GAME_END) {
                    return eval(cur, uuid);
                }
                if (st == StateType.PICK_PHASE) {
                    clearNextTurns(cur);
                    List<PhaseChoiceTurn> picks = new ArrayList<>();
                    for (Player p : cur.getPlayerUuidToPlayer().values()) {
                        Decision dec = pickPhaseDecisions.build(cur, p);
                        int idx = neuralPolicy.choose(dec, false);
                        int phaseId;
                        if (idx >= 0 && idx < dec.candidates().size()) {
                            phaseId = dec.candidates().get(idx).id();
                        } else {
                            List<Integer> legal = PickPhaseDecisions.legalPhases(p);
                            if (legal.isEmpty()) continue;
                            phaseId = legal.get(0);
                        }
                        picks.add(new PhaseChoiceTurn(p.getUuid(), phaseId));
                    }
                    for (PhaseChoiceTurn pick : picks) {
                        pickPhaseProcessor.processTurn(pick, cur);
                    }
                    stateTransitionService.performStateTransferFromPhase(cur, 0);
                    clearNextTurns(cur);
                    continue;
                }
                Rollout r = finishRoundWithPolicyPinned(cur, uuid, seed);
                if (r == null) return Double.NaN;
                cur = r.finalState;
            }
            return Double.NaN;
        } catch (RuntimeException e) {
            return Double.NaN;
        } finally {
            ScopedRandom.pop(prev);
        }
    }

    /** Outcome-aligned longer-horizon leaf: pick phases by policy for both seats, play one more policy round, critic leaf. */
    private double secondRoundValue(MarsGame start, String uuid, long seed) {
        if (start == null) return Double.NaN;
        if (start.getStateType() == StateType.GAME_END) return eval(start, uuid);
        if (start.getStateType() != StateType.PICK_PHASE) return eval(start, uuid);
        Random prev = ScopedRandom.push(new Random(seed ^ (PLAN_RNG_SALT + 7)));
        try {
            MarsGame copy = new MarsGame(start);
            clearNextTurns(copy);
            List<PhaseChoiceTurn> picks = new ArrayList<>();
            for (Player p : copy.getPlayerUuidToPlayer().values()) {
                Decision dec = pickPhaseDecisions.build(copy, p);
                int idx = neuralPolicy.choose(dec, false);
                int phaseId;
                if (idx >= 0 && idx < dec.candidates().size()) {
                    phaseId = dec.candidates().get(idx).id();
                } else {
                    List<Integer> legal = PickPhaseDecisions.legalPhases(p);
                    if (legal.isEmpty()) continue;
                    phaseId = legal.get(0);
                }
                picks.add(new PhaseChoiceTurn(p.getUuid(), phaseId));
            }
            for (PhaseChoiceTurn pick : picks) {
                pickPhaseProcessor.processTurn(pick, copy);
            }
            stateTransitionService.performStateTransferFromPhase(copy, 0);
            clearNextTurns(copy);
            if (copy.getStateType() == StateType.PICK_PHASE) return eval(copy, uuid);
            Rollout r = finishRoundWithPolicyPinned(copy, uuid, seed);
            return r == null ? Double.NaN : r.score();
        } catch (RuntimeException e) {
            return Double.NaN;
        } finally {
            ScopedRandom.pop(prev);
        }
    }

    /** Removes opponent's already-queued terminal nextTurn(s) from a snapshot copy; real continuation processes them. */
    private List<Turn> extractPendingOpponentTurns(MarsGame state, String uuid) {
        List<Turn> out = new ArrayList<>();
        Player me = state.getPlayerByUuid(uuid);
        if (me == null) {
            clearNextTurns(state);
            return out;
        }
        Player opp = other(state, me);
        if (opp != null) {
            for (int guard = 0; guard < 4 && opp.getNextTurn() != null; guard++) {
                out.add(opp.getNextTurn());
                opp.removeNextTurn();
            }
        }
        clearNextTurns(state);
        return out;
    }

    private static boolean opponentActsBefore(MarsGame game, String uuid) {
        int meIdx = -1, oppIdx = -1, i = 0;
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            if (p.getUuid().equals(uuid)) meIdx = i;
            else oppIdx = i;
            i++;
        }
        return meIdx >= 0 && oppIdx >= 0 && oppIdx < meIdx;
    }

    /** Applies committed opponent nextTurn(s) on a planning copy through the real turn processors. */
    private boolean applyPendingTurns(MarsGame copy, String uuid, List<Turn> pending) {
        if (pending == null || pending.isEmpty()) return true;
        Player me = copy.getPlayerByUuid(uuid);
        Player opp = me == null ? null : other(copy, me);
        if (opp == null) return false;
        try {
            for (Turn turn : pending) {
                TurnProcessor<?> found = null;
                for (TurnProcessor<?> p : turnProcessors) {
                    if (p.getType() == turn.getType()) {
                        found = p;
                        break;
                    }
                }
                if (found == null) return false;
                @SuppressWarnings("unchecked")
                TurnProcessor<Turn> typed = (TurnProcessor<Turn>) found;
                typed.processTurn(turn, copy);
            }
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    /**
     * Branch-budget pruning (L1618): score every legal action by its immediate leaf after applying it on a copy and
     * keep the top {@code branchK()} for recursive expansion. The exhaustive tree at maxActions=4 exploded (>20 min
     * for 20 games); this keeps the expensive recursion bounded while preserving ADV (always explored separately)
     * and retaining the best immediate actions.
     */
    private List<ActionCandidate> pruneActionCandidates(List<ActionCandidate> options, MarsGame state,
                                                        String uuid, StateType st, long seed,
                                                        boolean pendingUnconsumed,
                                                        List<Turn> pendingOpponentTurns, boolean pendingBeforeOwn) {
        if (prunePolicy()) {
            long policyCalls = PRUNE_POLICY_CALLS.incrementAndGet();
            Player me = state.getPlayerByUuid(uuid);
            java.util.Map<Long, Double> probs = policyCandidateProbabilities(state, me, st);
            if (!probs.isEmpty()) {
                long policyHits = PRUNE_POLICY_HITS.incrementAndGet();
                List<double[]> byPolicy = new ArrayList<>(options.size());
                for (int i = 0; i < options.size(); i++) {
                    ActionCandidate ac = options.get(i);
                    Double p = probs.get(policyKey(ac.type(), ac.id()));
                    byPolicy.add(new double[]{i, p == null ? 0.25 : p});
                }
                byPolicy.sort((a, b) -> {
                    int c = Double.compare(b[1], a[1]);
                    return c != 0 ? c : Double.compare(a[0], b[0]);
                });
                int keep = Math.min(branchK(), byPolicy.size());
                List<ActionCandidate> out = new ArrayList<>(keep);
                for (int j = 0; j < keep; j++) {
                    out.add(options.get((int) byPolicy.get(j)[0]));
                }
                if (policyCalls <= 5 || policyCalls % 100 == 0) {
                    System.out.printf(java.util.Locale.ROOT,
                            "[PRUNE-POLICY] calls=%d hits=%d st=%s options=%d probs=%d kept=%d%n",
                            policyCalls, policyHits, st, options.size(), probs.size(), keep);
                }
                return out;
            }
        }
        List<double[]> scored = new ArrayList<>();
        for (int i = 0; i < options.size(); i++) {
            ActionCandidate ac = options.get(i);
            MarsGame copy = new MarsGame(state);
            boolean appliedPending = false;
            if (pendingUnconsumed && !pendingOpponentTurns.isEmpty() && pendingBeforeOwn) {
                MarsGame pre = new MarsGame(copy);
                if (applyPendingTurns(pre, uuid, pendingOpponentTurns)) {
                    copy = pre;
                    appliedPending = true;
                }
            }
            Player me2 = copy.getPlayerByUuid(uuid);
            try {
                if (ac.type() == null) {
                    if (!"BONUS".equals(ac.label())) continue;
                    pickExtraBonusTurnProcessor.processTurn(new PickExtraBonusSecondPhase(uuid), copy);
                } else if (!search.applyOn(copy, me2, ac.id, ac.type, seed)) {
                    continue;
                }
            } catch (RuntimeException ignored) {
                continue;
            }
            double v = eval(copy, uuid);
            if (Double.isFinite(v)) {
                scored.add(new double[]{i, v});
            }
        }
        if (scored.isEmpty()) {
            return new ArrayList<>(options.subList(0, Math.min(branchK(), options.size())));
        }
        scored.sort((a, b) -> {
            int c = Double.compare(b[1], a[1]);
            return c != 0 ? c : Double.compare(a[0], b[0]);
        });
        int k = Math.min(branchK(), scored.size());
        List<ActionCandidate> out = new ArrayList<>(k);
        for (int j = 0; j < k; j++) {
            out.add(options.get((int) scored.get(j)[0]));
        }
        return out;
    }

    /** Policy prior over legal actions at this state, keyed by (DecisionType, candidate id). Missing model -> empty. */
    private java.util.Map<Long, Double> policyCandidateProbabilities(MarsGame state, Player me, StateType st) {
        java.util.Map<Long, Double> out = new java.util.HashMap<>();
        if (me == null) {
            return out;
        }
        if (st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS) {
            try {
                Decision d = buildCardDecisions.build(state, me);
                float[] p = neuralPolicy.probabilities(d, false);
                if (p != null) {
                    for (int i = 0; i < p.length && i < d.candidates().size(); i++) {
                        out.put(policyKey(DecisionType.BUILD_CARD, d.candidates().get(i).id()), (double) p[i]);
                    }
                }
            } catch (RuntimeException ignored) {
            }
        } else if (st == StateType.PERFORM_BLUE_ACTION) {
            try {
                List<com.terraforming.ares.model.turn.TurnType> turns =
                        gameService.getPossibleTurns(state, me.getUuid());
                List<StandardActionChoice> choices = standardActionDecisions.options(state, me, turns);
                if (!choices.isEmpty()) {
                    Decision d = standardActionDecisions.decision(state, me, choices);
                    float[] p = neuralPolicy.probabilities(d, false);
                    if (p != null) {
                        for (int i = 0; i < p.length && i < choices.size(); i++) {
                            out.put(policyKey(DecisionType.STANDARD_ACTION, choices.get(i).kind()), (double) p[i]);
                        }
                    }
                }
            } catch (RuntimeException ignored) {
            }
            try {
                Decision d = blueActionDecisions.build(state, me);
                float[] p = neuralPolicy.probabilities(d, false);
                if (p != null) {
                    for (int i = 0; i < p.length && i < d.candidates().size(); i++) {
                        out.put(policyKey(DecisionType.PERFORM_BLUE_ACTION, d.candidates().get(i).id()), (double) p[i]);
                    }
                }
            } catch (RuntimeException ignored) {
            }
        }
        return out;
    }

    private void solvePlanner(MarsGame state, String uuid, long seed, int remaining,
                              List<String> trail, Best best) {
        solvePlanner(state, uuid, seed, remaining, trail, best, List.of(), false, false);
    }

    private void solvePlanner(MarsGame state, String uuid, long seed, int remaining,
                              List<String> trail, Best best, List<Turn> pendingOpponentTurns,
                              boolean pendingUnconsumed, boolean pendingBeforeOwn) {
        StateType st = state.getStateType();
        if (st == StateType.GAME_END || st == StateType.PICK_PHASE) {
            double v = eval(state, uuid);
            if (v > best.score) {
                best.score = v;
                best.actions = new ArrayList<>(trail);
                best.finalState = new MarsGame(state);
            }
            return;
        }
        if (st == StateType.COLLECT_INCOME || st == StateType.DRAFT_CARDS
                || st == StateType.SELL_EXTRA_CARDS) {
            MarsGame next = advancePhase(state, uuid, st, seed);
            if (next != null) {
                solvePlanner(preparePhase(next, uuid, seed), uuid, seed, remaining, trail, best,
                        pendingOpponentTurns, pendingUnconsumed, pendingBeforeOwn);
            }
            return;
        }
        // At the depth cap, finish the round with the policy continuation for BOTH seats (never silently skip our
        // remaining phases/actions, which would mis-price the first action against a live continuation).
        if (remaining <= 0) {
            PLANNER_CAP_HITS.get()[0]++;
            Rollout rollout = finishRoundWithPolicy(state, uuid, seed);
            if (rollout != null && rollout.score > best.score) {
                best.score = rollout.score;
                best.actions = new ArrayList<>(trail);
                best.finalState = rollout.finalState;
            }
            return;
        }
        // Optional leave/skip/abandon remaining actions in this phase. A committed opponent nextTurn resolves in this
        // step too, so apply it before the phase-advance continuation.
        MarsGame leaveBase = new MarsGame(state);
        if (pendingUnconsumed && !pendingOpponentTurns.isEmpty()) {
            applyPendingTurns(leaveBase, uuid, pendingOpponentTurns);
        }
        MarsGame leave = advancePhase(leaveBase, uuid, st, seed);
        if (leave != null) {
            trail.add("ADV:" + st);
            solvePlanner(preparePhase(leave, uuid, seed), uuid, seed, remaining, trail, best,
                    pendingOpponentTurns, true, pendingBeforeOwn);
            trail.remove(trail.size() - 1);
        }
        Player me = state.getPlayerByUuid(uuid);
        List<ActionCandidate> actionOpts = actionCandidates(state, me, st);
        int k = branchK();
        if (trail.isEmpty()) {
            int rootK = branchKRoot();
            if (rootK >= 0) {
                k = rootK;
            }
        }
        if (k > 0 && actionOpts.size() > k) {
            actionOpts = pruneActionCandidates(actionOpts, state, uuid, st, seed, pendingUnconsumed,
                    pendingOpponentTurns, pendingBeforeOwn);
        }
        for (ActionCandidate ac : actionOpts) {
            MarsGame copy = new MarsGame(state);
            boolean pendingAppliedBefore = false;
            if (pendingUnconsumed && !pendingOpponentTurns.isEmpty() && pendingBeforeOwn) {
                MarsGame pre = new MarsGame(copy);
                if (applyPendingTurns(pre, uuid, pendingOpponentTurns)) {
                    copy = pre;
                    pendingAppliedBefore = true;
                }
            }
            Player me2 = copy.getPlayerByUuid(uuid);
            try {
                if (ac.type() == null) {
                    if (!"BONUS".equals(ac.label())) continue;
                    pickExtraBonusTurnProcessor.processTurn(
                            new PickExtraBonusSecondPhase(uuid), copy);
                } else if (!search.applyOn(copy, me2, ac.id, ac.type, seed)) {
                    continue;
                }
            } catch (RuntimeException ignored) {
                continue;
            }
            // Real engine alternates seats inside a phase loop. If the opponent is after us in the map, its committed
            // nextTurn resolves after our action; if it is before us, it resolved before our action and we still grant
            // the normal policy response for the next step after ours.
            MarsGame afterOpp;
            boolean nextUnconsumed = pendingUnconsumed;
            if (pendingUnconsumed && !pendingOpponentTurns.isEmpty()) {
                if (pendingBeforeOwn) {
                    afterOpp = opponentOnePolicyAction(copy, uuid, seed);
                } else {
                    MarsGame withPending = new MarsGame(copy);
                    if (applyPendingTurns(withPending, uuid, pendingOpponentTurns)) {
                        afterOpp = withPending;
                    } else {
                        afterOpp = opponentOnePolicyAction(copy, uuid, seed);
                    }
                }
                nextUnconsumed = false;
            } else {
                afterOpp = opponentOnePolicyAction(copy, uuid, seed);
                if (pendingUnconsumed) nextUnconsumed = false;
            }
            trail.add(ac.label);
            solvePlanner(afterOpp, uuid, seed, remaining - 1, trail, best,
                    pendingOpponentTurns, nextUnconsumed, pendingBeforeOwn);
            trail.remove(trail.size() - 1);
        }
    }

    private record ActionCandidate(DecisionType type, int id, String label) {
    }

    private List<ActionCandidate> actionCandidates(MarsGame state, Player me, StateType st) {
        List<ActionCandidate> out = new ArrayList<>();
        if (st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS) {
            Decision decision = buildCardDecisions.build(state, me);
            for (var c : decision.candidates()) {
                if (c.id() != BuildCardDecisions.STOP) {
                    Card card = cardService.getCard(c.id());
                    out.add(new ActionCandidate(DecisionType.BUILD_CARD, c.id(),
                            "BUILD:" + c.id() + ":" + (card == null ? "?" : card.getCardMetadata().getName())));
                }
            }
            if (st == StateType.BUILD_BLUE_RED_PROJECTS
                    && me.canBuildAny(List.of(BuildType.BLUE_RED_OR_MC, BuildType.BLUE_RED_OR_CARD))) {
                out.add(new ActionCandidate(null, 0, "BONUS"));
            }
            addUnmiCandidate(state, me, out);
            return out;
        }
        if (st == StateType.PERFORM_BLUE_ACTION) {
            List<TurnType> turns = gameService.getPossibleTurns(state, me.getUuid());
            List<StandardActionChoice> choices = standardActionDecisions.options(state, me, turns);
            for (StandardActionChoice choice : choices) {
                if (choice.kind() != StandardActionDecisions.STOP) {
                    out.add(new ActionCandidate(DecisionType.STANDARD_ACTION, choice.kind(),
                            "STD:" + choice.kind()));
                }
            }
            Decision blue = blueActionDecisions.build(state, me);
            for (var c : blue.candidates()) {
                if (c.id() != BlueActionDecisions.STOP) {
                    Card card = cardService.getCard(c.id());
                    out.add(new ActionCandidate(DecisionType.PERFORM_BLUE_ACTION, c.id(),
                            "BLUE:" + c.id() + ":" + (card == null ? "?" : card.getCardMetadata().getName())));
                }
            }
            addUnmiCandidate(state, me, out);
        }
        return out;
    }

    private static void addUnmiCandidate(MarsGame state, Player me, List<ActionCandidate> out) {
        if (me.isUnmiCorporation() && me.isHasUnmiAction() && me.getMc() >= 6) {
            out.add(new ActionCandidate(DecisionType.UNMI_RT, 0, "UNMI"));
        }
    }

    /** Myopic baseline through the exact same round machine: take best immediate action only (no later-phase lookahead). */
    private RoundOut myopicRound(MarsGame start, String uuid, long seed, int maxActions, boolean prepareOpponentEntry) {
        Random prevRng = ScopedRandom.push(new Random(seed ^ (PLAN_RNG_SALT + 1)));
        try {
            return myopicRoundPinned(start, uuid, seed, maxActions, prepareOpponentEntry);
        } finally {
            ScopedRandom.pop(prevRng);
        }
    }

    private RoundOut myopicRoundPinned(MarsGame start, String uuid, long seed, int maxActions, boolean prepareOpponentEntry) {
        MarsGame state = prepareOpponentEntry ? preparePhase(start, uuid, seed) : start;
        List<String> trail = new ArrayList<>();
        int used = 0;
        for (int guard = 0; guard < 30; guard++) {
            StateType st = state.getStateType();
            if (st == StateType.GAME_END || st == StateType.PICK_PHASE) {
                return new RoundOut(eval(state, uuid), trail, new MarsGame(state));
            }
            if (st == StateType.COLLECT_INCOME || st == StateType.DRAFT_CARDS
                    || st == StateType.SELL_EXTRA_CARDS) {
                state = advancePhase(state, uuid, st, seed);
                if (state == null) return null;
                state = preparePhase(state, uuid, seed);
                continue;
            }
            boolean acted = false;
            if (used < maxActions) {
                Player me = state.getPlayerByUuid(uuid);
                double current = eval(state, uuid);
                MarsGame bestGame = null;
                ActionCandidate bestAction = null;
                double bestValue = current + 1e-6;
                for (ActionCandidate ac : actionCandidates(state, me, st)) {
                    MarsGame copy = new MarsGame(state);
                    Player me2 = copy.getPlayerByUuid(uuid);
                    try {
                        if (!search.applyOn(copy, me2, ac.id, ac.type, seed)) continue;
                    } catch (RuntimeException ignored) {
                        continue;
                    }
                    double v = eval(copy, uuid);
                    if (v > bestValue) {
                        bestValue = v;
                        bestGame = copy;
                        bestAction = ac;
                    }
                }
                if (bestGame != null) {
                    state = opponentOnePolicyAction(bestGame, uuid, seed);
                    trail.add(bestAction.label);
                    used++;
                    acted = true;
                }
            }
            if (!acted && used >= maxActions) {
                Rollout rollout = finishRoundWithPolicy(state, uuid, seed);
                return rollout == null ? null
                        : new RoundOut(rollout.score, trail, rollout.finalState);
            }
            if (!acted) {
                MarsGame next = advancePhase(new MarsGame(state), uuid, st, seed);
                if (next == null) return null;
                trail.add("ADV:" + st);
                state = preparePhase(next, uuid, seed);
            }
        }
        return null;
    }

    private record Rollout(double score, MarsGame finalState) {
    }

    /**
     * Stronger opponent response for root branches (fidelity/S4): same decision menus as policyOneAction, but chosen by
     * normal one-ply search instead of the policy head, matching the live AGENT_V2 opponent more closely. Used only when
     * ares.fullround.opponentRootSearch=true; deeper nodes stay policy for cost control.
     */
    private MarsGame opponentOneSearchAction(MarsGame state, String uuid, long seed) {
        StateType st = state.getStateType();
        if (st != StateType.BUILD_GREEN_PROJECTS && st != StateType.BUILD_BLUE_RED_PROJECTS
                && st != StateType.PERFORM_BLUE_ACTION) {
            return state;
        }
        Player me = state.getPlayerByUuid(uuid);
        if (me == null) return state;
        Player o = other(state, me);
        if (o == null) return state;
        String actorUuid = o.getUuid();
        if (st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS) {
            Decision decision = buildCardDecisions.build(state, o);
            int idx = search.choose(decision, state, o);
            if (idx < 0 || idx >= decision.candidates().size()) return state;
            int id = decision.candidates().get(idx).id();
            if (id == BuildCardDecisions.STOP) return state;
            MarsGame next = new MarsGame(state);
            clearNextTurns(next);
            try {
                if (search.applyOn(next, next.getPlayerByUuid(actorUuid), id, DecisionType.BUILD_CARD, seed)) {
                    return next;
                }
            } catch (RuntimeException ignored) {
            }
            return state;
        }
        List<TurnType> turns = gameService.getPossibleTurns(state, actorUuid);
        List<StandardActionChoice> choices = standardActionDecisions.options(state, o, turns);
        if (choices.size() > 1) {
            Decision decision = standardActionDecisions.decision(state, o, choices);
            int idx = search.choose(decision, state, o);
            if (idx >= 0 && idx < choices.size()) {
                StandardActionChoice choice = choices.get(idx);
                if (choice.kind() != StandardActionDecisions.STOP) {
                    MarsGame next = new MarsGame(state);
                    clearNextTurns(next);
                    try {
                        if (search.applyOn(next, next.getPlayerByUuid(actorUuid),
                                choice.kind(), DecisionType.STANDARD_ACTION, seed)) {
                            return next;
                        }
                    } catch (RuntimeException ignored) {
                    }
                }
            }
        }
        Decision blue = blueActionDecisions.build(state, o);
        if (blue.candidates().size() > 1) {
            int idx = search.choose(blue, state, o);
            if (idx >= 0 && idx < blue.candidates().size()) {
                int id = blue.candidates().get(idx).id();
                if (id != BlueActionDecisions.STOP) {
                    MarsGame next = new MarsGame(state);
                    clearNextTurns(next);
                    try {
                        if (search.applyOn(next, next.getPlayerByUuid(actorUuid),
                                id, DecisionType.PERFORM_BLUE_ACTION, seed)) {
                            return next;
                        }
                    } catch (RuntimeException ignored) {
                    }
                }
            }
        }
        return state;
    }

    /** Opponent acts once at the entry of each triggered action phase using the deployed policy head. */
    private MarsGame preparePhase(MarsGame state, String uuid, long seed) {
        StateType st = state.getStateType();
        if (st != StateType.BUILD_GREEN_PROJECTS && st != StateType.BUILD_BLUE_RED_PROJECTS
                && st != StateType.PERFORM_BLUE_ACTION) {
            return state;
        }
        return opponentOnePolicyAction(state, uuid, seed);
    }

    private MarsGame opponentOnePolicyAction(MarsGame state, String uuid, long seed) {
        Player me = state.getPlayerByUuid(uuid);
        if (me == null) return state;
        return policyOneAction(state, other(state, me).getUuid(), seed);
    }

    /**
     * One policy turn for an actor in the current action phase (returns the same state reference when no legal move is
     * taken). Used for the interleaved opponent in planning and for the policy continuation at the search-depth cap.
     */
    private MarsGame policyOneAction(MarsGame state, String actorUuid, long seed) {
        StateType st = state.getStateType();
        if (st != StateType.BUILD_GREEN_PROJECTS && st != StateType.BUILD_BLUE_RED_PROJECTS
                && st != StateType.PERFORM_BLUE_ACTION) {
            return state;
        }
        Player o = state.getPlayerByUuid(actorUuid);
        if (o == null) return state;
        if (st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS) {
            Decision decision = buildCardDecisions.build(state, o);
            int idx = neuralPolicy.choose(decision, false);
            if (idx < 0 || idx >= decision.candidates().size()) return state;
            int id = decision.candidates().get(idx).id();
            if (id == BuildCardDecisions.STOP) return state;
            MarsGame next = new MarsGame(state);
            clearNextTurns(next);
            try {
                if (search.applyOn(next, next.getPlayerByUuid(actorUuid), id, DecisionType.BUILD_CARD, seed)) {
                    return next;
                }
            } catch (RuntimeException ignored) {
            }
            return state;
        }
        List<TurnType> turns = gameService.getPossibleTurns(state, actorUuid);
        List<StandardActionChoice> choices = standardActionDecisions.options(state, o, turns);
        if (choices.size() > 1) {
            Decision decision = standardActionDecisions.decision(state, o, choices);
            int idx = neuralPolicy.choose(decision, false);
            if (idx >= 0 && idx < choices.size()) {
                StandardActionChoice choice = choices.get(idx);
                if (choice.kind() != StandardActionDecisions.STOP) {
                    MarsGame next = new MarsGame(state);
                    clearNextTurns(next);
                    try {
                        if (search.applyOn(next, next.getPlayerByUuid(actorUuid),
                                choice.kind(), DecisionType.STANDARD_ACTION, seed)) {
                            return next;
                        }
                    } catch (RuntimeException ignored) {
                    }
                }
            }
        }
        Decision blue = blueActionDecisions.build(state, o);
        if (blue.candidates().size() > 1) {
            int idx = neuralPolicy.choose(blue, false);
            if (idx >= 0 && idx < blue.candidates().size()) {
                int id = blue.candidates().get(idx).id();
                if (id != BlueActionDecisions.STOP) {
                    MarsGame next = new MarsGame(state);
                    clearNextTurns(next);
                    try {
                        if (search.applyOn(next, next.getPlayerByUuid(actorUuid),
                                id, DecisionType.PERFORM_BLUE_ACTION, seed)) {
                            return next;
                        }
                    } catch (RuntimeException ignored) {
                    }
                }
            }
        }
        return state;
    }

    /** Finishes the rest of the round with the deployed policy for both seats; returns leaf and final state. */
    private Rollout finishRoundWithPolicy(MarsGame start, String uuid, long seed) {
        Random prevRng = ScopedRandom.push(new Random(seed ^ (PLAN_RNG_SALT + 2)));
        try {
            return finishRoundWithPolicyPinned(start, uuid, seed);
        } finally {
            ScopedRandom.pop(prevRng);
        }
    }

    private Rollout finishRoundWithPolicyPinned(MarsGame start, String uuid, long seed) {
        MarsGame cur = new MarsGame(start);
        clearNextTurns(cur);
        for (int guard = 0; guard < 80; guard++) {
            StateType st = cur.getStateType();
            if (st == StateType.GAME_END || st == StateType.PICK_PHASE) {
                return new Rollout(eval(cur, uuid), new MarsGame(cur));
            }
            if (st == StateType.COLLECT_INCOME || st == StateType.DRAFT_CARDS
                    || st == StateType.SELL_EXTRA_CARDS) {
                MarsGame next = advancePhase(cur, uuid, st, seed);
                if (next == null) return null;
                cur = next;
                continue;
            }
            boolean any = false;
            MarsGame next = policyOneAction(cur, uuid, seed);
            if (next != cur) {
                cur = next;
                any = true;
            }
            Player me = cur.getPlayerByUuid(uuid);
            if (me != null) {
                MarsGame otherNext = policyOneAction(cur, other(cur, me).getUuid(), seed);
                if (otherNext != cur) {
                    cur = otherNext;
                    any = true;
                }
            }
            if (!any) {
                MarsGame adv = advancePhase(cur, uuid, st, seed);
                if (adv == null) return null;
                cur = adv;
            }
        }
        return null;
    }

    /** Advances the round machine from the current phase state; applies income/draft/hand limit where mandatory. */
    private MarsGame advancePhase(MarsGame state, String uuid, StateType st, long seed) {
        MarsGame copy = new MarsGame(state);
        clearNextTurns(copy);
        try {
            if (st == StateType.BUILD_GREEN_PROJECTS || st == StateType.BUILD_BLUE_RED_PROJECTS
                    || st == StateType.PERFORM_BLUE_ACTION) {
                // Opponent finishes its policy turns before the phase ends, then both seats skip remaining slots.
                for (int i = 0; i < 2; i++) {
                    MarsGame after = opponentOnePolicyAction(copy, uuid, seed);
                    if (after == copy) break;
                    copy = after;
                }
                // Leave the phase for both seats: converts BLUE_RED_OR_MC/CARD bonuses and clears slots/activations.
                for (Player p : copy.getPlayerUuidToPlayer().values()) {
                    skipTurnProcessor.processTurn(new SkipTurn(p.getUuid()), copy);
                }
                int boundary = st == StateType.BUILD_GREEN_PROJECTS ? 2
                        : (st == StateType.BUILD_BLUE_RED_PROJECTS ? 3 : 4);
                stateTransitionService.performStateTransferFromPhase(copy, boundary);
                clearNextTurns(copy);
                return copy;
            }
            if (st == StateType.COLLECT_INCOME) {
                for (Player p : new ArrayList<>(copy.getPlayerUuidToPlayer().values())) {
                    Integer doubleCardId = null;
                    if (collectIncomeDecisions.needsChoice(p)) {
                        Decision choice = collectIncomeDecisions.build(copy, p);
                        int idx = neuralPolicy.choose(choice, false);
                        if (idx >= 0 && idx < choice.candidates().size()) {
                            int id = choice.candidates().get(idx).id();
                            if (id != CollectIncomeDecisions.STOP) {
                                doubleCardId = id;
                            }
                        }
                    }
                    collectIncomeTurnProcessor.processTurn(new CollectIncomeTurn(p.getUuid(), doubleCardId), copy);
                }
                clearNextTurns(copy);
                stateTransitionService.performStateTransferFromPhase(copy, 5);
                clearNextTurns(copy);
                return copy;
            }
            if (st == StateType.DRAFT_CARDS) {
                runDraft(copy);
                clearNextTurns(copy);
                stateTransitionService.performStateTransferFromPhase(copy, 6);
                clearNextTurns(copy);
                return copy;
            }
            if (st == StateType.SELL_EXTRA_CARDS) {
                enforceHandLimit(copy);
                clearNextTurns(copy);
                stateTransitionService.performStateTransferFromPhase(copy, 6);
                clearNextTurns(copy);
                return copy;
            }
        } catch (RuntimeException e) {
            if (Boolean.parseBoolean(System.getProperty("ares.fullround.debugExceptions", "false"))) {
                System.out.println("[FULLROUND-ADVANCE-FAIL] st=" + st + " uuid=" + uuid + " err=" + e);
                e.printStackTrace(System.out);
            }
            return null;
        }
        return null;
    }

    /** Phase 5 draft for both seats: deal real cards, keep cardsToTake chosen with the policy, discard the rest. */
    private void runDraft(MarsGame game) {
        for (Player p : new ArrayList<>(game.getPlayerUuidToPlayer().values())) {
            DraftCardsDto dto = draftCardsService.countCardsToTakeAndDraftByChosenPhase(p);
            List<Integer> revealed = cardService.dealCards(game, dto.getCardsToSee());
            List<Integer> chosen = new ArrayList<>();
            List<Integer> pool = new ArrayList<>(revealed);
            int discard = dto.getCardsToSee() - dto.getCardsToTake();
            for (int i = 0; i < discard; i++) {
                Decision decision = handCardDecisions.build(DecisionType.DRAFT_CARDS, game, p, pool, chosen, false);
                if (decision.candidates().isEmpty()) {
                    break;
                }
                int idx = neuralPolicy.choose(decision, false);
                if (idx < 0 || idx >= decision.candidates().size()) idx = 0;
                int id = decision.candidates().get(idx).id();
                chosen.add(id);
            }
            // HandCardDecisions.build treats `already` as the cards taken so far and subtracts them from `pool`; the
            // pool itself must stay the fixed revealed set (same contract as AgentDecisionService.discard).
            List<Integer> kept = new ArrayList<>(pool);
            for (Integer id : chosen) {
                kept.remove(Integer.valueOf(id));
            }
            p.getHand().addCards(kept);
        }
    }

    /** End-of-round hand limit: sell down to 10 with the policy's own card-sale menu, paying the engine base price. */
    private void enforceHandLimit(MarsGame game) {
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            int guard = 0;
            while (p.getHand().size() > 10 && guard++ < 60) {
                Decision decision = handCardDecisions.build(DecisionType.SELL_CARDS_LAST_ROUND, game, p,
                        p.getHand().getCards(), new ArrayList<>(), false);
                int idx = neuralPolicy.choose(decision, false);
                if (idx < 0 || idx >= decision.candidates().size()) idx = 0;
                int id = decision.candidates().get(idx).id();
                p.getHand().removeCard(id);
                p.setMc(p.getMc() + 3);
            }
        }
    }

    private double eval(MarsGame state, String uuid) {
        valueCalls[0]++;
        if (leafEvaluator != null) {
            return leafEvaluator.applyAsDouble(state);
        }
        Player me = state.getPlayerByUuid(uuid);
        if (state.getStateType() == StateType.GAME_END) {
            float terminal = search.plannerTerminalValue(state, uuid);
            if (Float.isFinite(terminal)) {
                return terminal;
            }
            int mine = winPointsService.countWinPoints(me, state);
            int theirs = state.getPlayerUuidToPlayer().values().stream()
                    .filter(p -> !p.getUuid().equals(uuid))
                    .mapToInt(p -> winPointsService.countWinPoints(p, state)).max().orElse(0);
            return (mine - theirs) / 20.0;
        }
        return plannerOutcomeLeaf()
                ? search.stateSymmetricPlannerValue(state, me)
                : search.stateSymmetricValue(state, me);
    }

    private MarsGame setupState(MarsGame current, Player player, int ownPhase, int oppPhase, long seed) {
        MarsGame copy = new MarsGame(current);
        clearNextTurns(copy);
        Player me = copy.getPlayerByUuid(player.getUuid());
        Player them = other(copy, me);
        Random prev = com.terraforming.ares.services.ScopedRandom.push(new Random(seed ^ 0xA5A5L));
        try {
            pickPhaseProcessor.processTurn(new PhaseChoiceTurn(me.getUuid(), ownPhase), copy);
            pickPhaseProcessor.processTurn(new PhaseChoiceTurn(them.getUuid(), oppPhase), copy);
            stateTransitionService.performStateTransferFromPhase(copy, 0);
        } finally {
            com.terraforming.ares.services.ScopedRandom.pop(prev);
        }
        clearNextTurns(copy);
        return copy;
    }

    private static void clearNextTurns(MarsGame game) {
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            p.setNextTurns(null);
        }
    }

    private static int buildCount(List<String> actions) {
        int n = 0;
        for (String a : actions) {
            if (a.startsWith("BUILD:") || a.startsWith("BLUE:")) n++;
        }
        return n;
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

    static Report summarize(List<Row> rows, int games, int capturedGames, Path out, int valueCalls, long elapsed) {
        int pairs = rows.stream().mapToInt(Row::pairs).sum();
        int ownCases = (int) rows.stream().filter(r -> r.pairs() > 0).count();
        int ownDiffers = (int) rows.stream().filter(Row::ownPickDiffers).count();
        double ownDelta = rows.stream().filter(r -> r.pairs() > 0)
                .mapToDouble(Row::ownDelta).average().orElse(0);
        int canonical = rows.stream().mapToInt(Row::canonicalCases).sum();
        int canonicalDiffers = rows.stream().mapToInt(Row::canonicalDiffers).sum();
        int plannerTwo = rows.stream().mapToInt(Row::plannerTwoBuilds).sum();
        int myopicTwo = rows.stream().mapToInt(Row::myopicTwoBuilds).sum();
        double canonicalDelta = rows.stream().filter(r -> r.canonicalCases() > 0)
                .mapToDouble(Row::canonicalDelta).average().orElse(0);
        int beats = rows.stream().mapToInt(Row::plannerBeatsMyopic).sum();
        double meanPairDelta = rows.stream().filter(r -> r.pairs() > 0)
                .mapToDouble(Row::meanPairDelta).average().orElse(0);
        return new Report(rows.size(), games, capturedGames, pairs, ownCases, ownDiffers, ownDelta,
                canonical, canonicalDiffers, plannerTwo, myopicTwo, canonicalDelta, beats,
                meanPairDelta, valueCalls, elapsed, out.toString());
    }
}
