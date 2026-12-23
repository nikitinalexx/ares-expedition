package com.terraforming.ares.services.agent;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.StandardProjectType;
import com.terraforming.ares.model.StateType;
import com.terraforming.ares.model.turn.PhaseChoiceTurn;
import com.terraforming.ares.processors.turn.PickCorporationProcessor;
import com.terraforming.ares.processors.turn.PickPhaseProcessor;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.StateTransitionService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.ThreadLocalRandom;

/**
 * One-ply search on the state value network {@link MlpValueModel}: <b>apply the candidate to a copy of the game and ask
 * V how good the resulting position is</b>, then take the best candidate.
 * <p>
 * Why this shape (owner, 2026-11-14): the value of a card is not a property of the card. AntiGravity built in round 2
 * pays for a dozen projects, built in round 17 it pays for two; "this card is worth +6.5 points" is a rough average and
 * a rough estimate is exactly what loses games. The value has to be read off the whole state - incomes, both tables,
 * tags, resources, the hand - in the moment. {@link ObservationBuilder} is that state (it is the same vector the policy
 * sees, audited to contain no hidden information), so {@code V(observation after the move)} is the situational value of
 * the move and comparing it over the candidates is a cheap, fair lookahead:
 * <ul>
 *   <li>the copy is a fair copy: the observation of the afterstate is built for the moving player only, so the opponent's
 *       hand and the deck order can not enter the score;</li>
 *   <li>one copy + one build + one forward pass per candidate, no rollout of the opponent's turn (a rollout would
 *       condition on the opponent's actual hidden cards - that is the line this project does not cross);</li>
 *   <li>the network still decides the inner decisions of the build (on-built inputs, payment), exactly as it would in a
 *       real game.</li>
 * </ul>
 * The search is a <b>diagnostic / data-generation</b> tool until its win rate justifies it at deploy time: enabled only by
 * {@code -Dares.agent.search=oneply -Dares.agent.valueModel=DIR}. With search off, nothing here runs.
 * <p>
 * Not a {@link DecisionProbe.Hook}: a hook can only force an index, while this component needs the game and the player to
 * fork a copy. {@code AgentDecisionService} asks it before the policy and falls back to the policy when it returns -1.
 */
@Slf4j
@Service
public class OnePlySearch {
    private final ObservationBuilder observationBuilder;
    private final NeuralPolicy neuralPolicy;
    private final BuildInputDecisions buildInputDecisions;
    private final BuildPaymentDecisions buildPaymentDecisions;
    private final BlueInputDecisions blueInputDecisions;
    private final BlueActionDecisions blueActionDecisions;
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final StateTransitionService stateTransitionService;
    /** The engine's own phase-pick processor: the afterstate of a pick is built by the same code that plays it. */
    private final PickPhaseProcessor pickPhaseProcessor;
    private final SimulationProcessorService simulationProcessorService;
    private final WinPointsService winPointsService;
    /**
     * The engine's placement/input heuristic. A simulated build must be judged on a REAL placement: without it the
     * re-entrant input decisions fall back to the first menu entry (see {@link #innerChoice}), so a city is judged by
     * the first legal cell and every card with inputs looks worthless (owner, 27/11: "V knows everything when applied
     * correctly").
     */
    private final com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService buildParamsService;
    /** Needed by the milestone effects a valuation copy must run (Austellar's +3 TR, Zoos' animal). */
    private final com.terraforming.ares.services.CardResourceService cardResourceService;
    /**
     * The engine's blue-action input heuristic, the counterpart of {@link #buildParamsService} for played cards: the
     * legacy path resolves a blue action's inputs with {@code getActionInputParamsForSmart}, while a simulated action
     * without a policy fell back to the first menu entry (a microbe on the wrong card, a parameter upgraded for nothing).
     */
    private final com.terraforming.ares.services.ai.helpers.AiCardActionHelper actionHelper;
    private final List<MlpValueModel> models;
    /**
     * {@code -Dares.agent.valueModel2=DIR[,DIR]}: the critic of the STRONG seat
     * ({@link com.terraforming.ares.model.PlayerDifficulty#AGENT_V2}), so one match can put P_n on the ordinary seat and
     * P_n+1 on the strong one - the head-to-head the ladder needs, and the way a past checkpoint becomes an opponent.
     * Empty = both seats use {@link #models}, which is the old behaviour.
     */
    private final List<MlpValueModel> models2;
    /**
     * A separate critic for the phase pick, {@code -Dares.agent.valueModel.phase=DIR}. Entering a phase is a different
     * question from building a card: the afterstate is the START of a phase, whose distribution is not the distribution of
     * ordinary decision states. One net for both questions averages two different answers.
     */
    private final List<MlpValueModel> phaseModels;
    /**
     * {@code -Dares.agent.valueModel.phase2=DIR}: the phase critic of the STRONG seat, the per-seat twin of
     * {@link #phaseModels}. A plan is a PHASE policy, so a bundle-versus-bundle cell that leaves both seats on one phase
     * critic judges the candidate's plan with the champion's critic - the incoherence the owner named on 01/12 ("по итогу
     * нужен также критик"). Empty = both seats use {@link #phaseModels}, the old behaviour.
     */
    private final List<MlpValueModel> phaseModels2;
    /**
     * {@code -Dares.agent.valueModel.mulligan=DIR,...}: a critic for the mulligan only.
     * <p>
     * Why it is a separate set: the mulligan is the one menu whose judgement needs the HAND IDENTITIES (which card is useless
     * for both offered corporations), and the card critics are trained with that block masked so they generalise. A critic
     * trained without the mask can say "this card adds nothing", and it is only asked here.
     */
    private final List<MlpValueModel> mulliganModels;
    /**
     * {@code -Dares.agent.valueModel.mulligan2=DIR}: the mulligan critic of the STRONG seat, the per-seat twin of
     * {@link #mulliganModels}. The mulligan decides which cards the player keeps, i.e. what a plan has to build with, so a
     * bundle-versus-bundle cell that leaves both seats on the champion's mulligan measures the champion's hand, not the
     * candidate's (critic 01/12, B-10). Empty = both seats use {@link #mulliganModels}.
     */
    private final List<MlpValueModel> mulliganModels2;
    /**
     * {@code -Dares.agent.valueModel.display=DIR[,DIR...]}: a critic used ONLY for the probability the UI shows, never for
     * ranking. Why (owner, 02/12: "he won 112-73 and it shows 93 %"): the play critics are trained on `--target margin`, so
     * their output is a predicted score difference and the display has to map it through a fitted logistic; an
     * outcome-trained critic (BCE on the win) is already a log-odds and reads more decisively in decided games. Measured on
     * the champion's own 20 000-game corpus (`ml/win_probability.py`): both are at the isotonic ceiling (Brier 0.1135), but
     * in a decided game (round 18-21, +30..40 points) the actual win rate is 100 % (209 rows) and the outcome critic reads
     * 99.5 % against the margin trio's 98.8 % with the refit pair (97.8 % with the old one).
     */
    private final List<MlpValueModel> displayModels;
    /**
     * {@code -Dares.agent.valueModel.leaf=DIR}: a HAND-AWARE critic used only to score the LEAF of a playout, and scored as a
     * PAIR - {@code V(my full observation) - V(their full observation)}.
     * <p>
     * Why (owner, 02/12): the leaf used to be {@code symmetricScore(my obs, buildPublic(other))}, and {@code buildPublic}
     * zeroes the hand bits on BOTH sides (`ObservationBuilder.buildPublic` = {@code build(..., includeHand=false)}), so an
     * opponent's exchange ("discard three bad, draw three average") never reached the number. The determiniser already
     * samples their hand from the posterior, so scoring their FULL observation on that sample is a legitimate Monte-Carlo
     * estimate over the hands consistent with what we know - and a critic trained WITHOUT the hand mask can see the
     * difference. The mask stays on the ranking models (+1.6 on our own decisions, L195/L416); this one is never used to
     * rank, only to value a simulated position.
     */
    private final List<MlpValueModel> leafModels;
    /** Optional planner-only outcome critic (does not change normal search models). */
    private final List<MlpValueModel> plannerOutcomeModels;
    /** The nets of the decision currently being scored; empty = the ordinary {@link #models} (see {@link #nets()}). */
    private final ThreadLocal<List<MlpValueModel>> currentNets = new ThreadLocal<>();
    private final Set<DecisionType> types;
    /** Optional per-strong-seat type set (`ares.agent.search.types2`); empty/absent means the same as `types`. */
    private final Set<DecisionType> strongTypes;
    private final Set<DecisionType> policyChoiceTypes;
    /** Decision types where the search also decides "act or stop" (full comparison), not only the order of the menu. */
    private final Set<DecisionType> fullTypes;
    private final boolean rankOnly;
    private final boolean shuffle;
    private final boolean symmetric;
    /** Outcome-critic utility scale: bounded probability difference (default) or raw log-odds difference (audit hypothesis). */
    private final boolean outcomeLogitUtility;
    /** Never decline a build while a card is available: the ranking decides, not the policy's stop. */
    private final boolean mustBuild;
    /**
     * {@code -Dares.agent.search.stopMargin=N}: when the policy wants to stop, build anyway if the best card's value beats
     * the value of stopping by more than N (same scaled units as the scores, i.e. logit x 1000).
     * <p>
     * Why a threshold and not a rule: "always build" measured -4.7 points and "never build" is the policy's own habit
     * (12.9 cards per game against SMART's 27). A threshold turns the same comparison into a dial whose value is measured,
     * and the value of a build is judged by the critic, not by a hand-written opinion about cards. 0 = off.
     */
    private final float stopMargin;
    /**
     * Per-type override of {@link #stopMargin}: {@code -Dares.agent.search.stopMargins=MULLIGAN:300,SELL_CARDS:300}.
     * <p>
     * The global value cannot be used for every menu: a build's afterstate beats the stop by ~1300 units (measured), so a
     * threshold that makes sense for a mulligan would make the player build every offered card, which measured -4.7 points.
     * The per-type form is what lets the critic gate *only* the menus where the policy's stop is a known collapse.
     */
    private final java.util.Map<DecisionType, Float> stopMargins;
    /**
     * {@code -Dares.agent.search.junkGate=MULLIGAN}: keep acting while the best candidate's removal costs nothing.
     * <p>
     * The owner's description of the mulligan (18/11): "discard the junk - sometimes there is a lot of it, sometimes
     * little, so the number is not fixed". The critic cannot see the hand identities (masked), but it does see the hand
     * SUMMARY (printed points, income counts). Removing a junk card leaves that summary unchanged, so
     * {@code V(after) - V(stop) = 0}; removing a good card lowers it, so the gap is negative. The rule "act while the gap is
     * not negative" is therefore exactly "discard the junk", and the count falls out of the hand instead of being chosen.
     */
    private final Set<DecisionType> junkGateTypes;
    /**
     * {@code -Dares.agent.search.playout=TYPE,...}: score a candidate by PLAYING it out with the policy for one round and
     * reading V at the next pick, instead of reading V at the one-action afterstate.
     * <p>
     * Why: the mulligan cannot be judged by V(hand minus a card) - the critic's hand-identity block is masked, so all it can
     * compare is the hand summary, and it then discards the whole hand (measured 19/11: 95.9% of removals "free", 9.94 of 10
     * cards). A playout puts the consequence of the hand into the state - the card that actually got built, the income that
     * actually arrived - which is the same trick {@code phasePlayout} uses for the phase pick.
     */
    private final Set<DecisionType> playoutTypes;
    /**
     * {@code -Dares.agent.search.horizonTypes=PICK_PHASE}: which menus the horizon applies to (empty = all, the old global
     * behaviour). Why it exists: the economy plan pays over many rounds - a discount or a second build is worth nothing in the
     * round it is bought - so a one-round rollout cannot see it and the phase pick falls back to "the action I can use right
     * now" (measured 19/11: phase 3 in 38% of turns, phase 1 in 9%, and the phase pick independent of the opponent's lean).
     * Playing the phase out over several rounds costs a lot and must not be paid on every card menu.
     */
    private final Set<DecisionType> horizonTypes;
    /** {@code -Dares.agent.search.tree=TYPE,...}: menus whose choice is made by the budgeted tree instead of one score each. */
    private final Set<DecisionType> treeTypes;
    /** {@code -Dares.agent.search.tree.budget=N}: samples per decision for the flat tree (default 32). */
    private final int treeBudget;
    /** {@code -Dares.agent.search.tree.turn=true}: the TREE OVER A LINE (docs/archive/TREE_SEARCH.md) instead of the flat allocation. */
    private final boolean treeTurn;
    /** {@code -Dares.agent.search.tree.depth=N}: how many of OUR decisions the line spans (default 4). */
    private final int treeTurnDepth;
    /** {@code -Dares.agent.search.tree.breadth=N}: candidates kept per node, by the policy's prior (default 4). */
    private final int treeTurnBreadth;
    /** {@code -Dares.agent.search.tree.budget=N} is shared: iterations per decision for the line tree too. */
    private final int treeTurnBudget;
    /**
     * {@code -Dares.agent.search.tree.round=true}: the line spans a ROUND - it ends at the next phase pick, not at the depth cap.
     * <p>
     * Why (plan v6.3, L602): a per-decision line on `BUILD_CARD` multiplies by the ~700 build offers a game and is unaffordable.
     * A round is offered once per round, and the deployed `phasePlayout` already prices a round's payoff - what it does NOT do
     * is choose the round's builds and activations; that is the mechanism the line adds here.
     */
    private final boolean treeTurnRound;
    /**
     * {@code -Dares.agent.search.tree.seat=AGENT_V2}: the tree runs on one seat only, so a mirror can compare the 1-ply
     * search against the tree in the same match (same value, same opponent). Empty = every seat.
     */
    private static final String TREE_SEAT = System.getProperty("ares.agent.search.tree.seat", "").trim();
    /**
     * {@code -Dares.agent.search.junkMargin=<milli-logit>}: how close to the stop baseline a removal must be to count as
     * "free". A value function needs a small band (10 = 0.01 of V); a playout is a sampled comparison and needs a wider one,
     * so the band is a property instead of a constant.
     */
    private final float junkMargin;
    /**
     * {@code -Dares.agent.search.opponentWeight=1.0}: how much of the opponent's value is subtracted from a candidate's score,
     * {@code (V(mine) - w * V(opponent)) / 2}. The default 1 is what {@code symmetric=true} has always done; 0 is blind to the
     * opponent ("play my own game"), 2 doubles the weight on denying him.
     * <p>
     * The owner's game (19/11) was won by building the engine the agent leaves alone: in a two-player game a card the opponent
     * wants is worth more to him than to me, and that only enters through the opponent's side of the comparison.
     */
    private final float opponentWeight;
    /**
     * {@code -Dares.agent.search.opponentWeight2=W}: per-strong-seat (AGENT_V2) override of
     * {@link #opponentWeight}; absent inherits the global value. Allows a one-seat A/B of the
     * opponent-value weight in a same-bundle mirror (AGENT vs AGENT_V2). Used only by the search
     * score path via {@link #currentOpponentWeight()}.
     */
    private final float opponentWeightStrong;
    /**
     * {@code -Dares.agent.search.phaseBias=1:0.3,5:-0.1}: a measurement handicap added to a PHASE candidate's score, in
     * logits. It is not a rule of the player - it is the instrument for "is the phase picked too rarely", the same way
     * {@code ares.agent.mulligan.cards} measures the mulligan count: push the phase's share up and read the win rate. The
     * owner's hypothesis (19/11) is that phase 1 - green cards, income - is under-played at 8.7% of picks.
     */
    private final java.util.Map<Integer, Float> phaseBias;
    /**
     * {@code -Dares.agent.search.planProbe=true}: when the PHASE pick is scored by a played-out round, the rollout keeps OUR
     * seat on that same phase at the next pick as well.
     * <p>
     * Why (owner, 19/11): a deeper rollout of the same policy only measures the SAME plan more precisely - it cannot compare two
     * plans, because the playout always plays what the policy would play. Committing the rollout to the candidate phase turns
     * the comparison into "plan A versus plan B": if the value prefers the economy line, it starts choosing it, without a single
     * imitated game.
     */
    private final boolean planProbe;
    /** The phase and the seat a plan probe is committed to, set only inside a phase playout on this thread. */
    private final ThreadLocal<Integer> planProbePhase = new ThreadLocal<>();
    private final ThreadLocal<String> planProbeSeat = new ThreadLocal<>();
    /**
     * Tolerance of the junk gate, in milli-logits of V. Removing a card that contributes nothing to the hand summary
     * leaves V unchanged up to float noise (a few milli); a card worth half a printed point moves V by more. 10 milli
     * (0.01 of V, i.e. a fraction of a victory point) is the "it costs me nothing" band - measured: with this band the
     * gate discards the zero-value cards and stops at the ones that carry points or income.
     */
    private static final float JUNK_EPSILON = 10f;

    /**
     * THE ONE-SEAT TREATMENT PORT (14/12, the owner's one-seat protocol): a second junk margin that applies ONLY to the
     * strong seat, so a treatment cell can run the same bricks on both sides and change nothing but the gate's threshold.
     * Without it the league refuses a two-bundle cell whose non-model flags differ ("the cell would measure the config as
     * well as the bricks"), which is exactly what a margin experiment is.
     */
    private static final Float JUNK_MARGIN2 = optionalFloat("ares.agent.search.junkMargin2");

    private static Float optionalFloat(String key) {
        String raw = System.getProperty(key, "").trim();
        if (raw.isEmpty()) {
            return null;
        }
        try {
            return Float.parseFloat(raw);
        } catch (NumberFormatException error) {
            throw new IllegalStateException(key + " is not a number: " + raw, error);
        }
    }

    private static boolean propTruthy(String key) {
        return Boolean.parseBoolean(System.getProperty(key, "false").trim());
    }

    private static boolean propNonEmpty(String key) {
        return !System.getProperty(key, "").trim().isEmpty();
    }

    private static void stopExploreConflict(String key, String detail) {
        throw new IllegalStateException("ares.agent.explore.stop conflicts with " + key + detail
                + ": refusing a silent generator perturbation");
    }

    /**
     * Parses the generator-only stop/act boundary exploration flag
     * {@code -Dares.agent.explore.stop=BUILD_CARD:<p>} (Round plan 19; default absent = off, bit-identical deployed
     * config). Loudly refuses bad formats and other generator-only perturbations that would confound the corpus.
     */
    private static double parseStopExplore(String mode, Set<DecisionType> types) {
        final String flag = "ares.agent.explore.stop";
        String raw = System.getProperty(flag, "").trim();
        if (raw.isEmpty()) {
            return 0.0;
        }
        String[] parts = raw.split(":", -1);
        if (parts.length != 2 || !"BUILD_CARD".equals(parts[0])) {
            throw new IllegalStateException(flag + " must have the exact form BUILD_CARD:<p>, got: " + raw);
        }
        double p;
        try {
            p = Double.parseDouble(parts[1].trim());
        } catch (NumberFormatException error) {
            throw new IllegalStateException(flag + " probability is not a number: " + parts[1], error);
        }
        if (!Double.isFinite(p) || p <= 0.0 || p > 1.0) {
            throw new IllegalStateException(flag + " probability must be finite and in (0,1], got: " + parts[1]);
        }
        if (!"oneply".equals(mode)) {
            throw new IllegalStateException(flag + " requires ares.agent.search=oneply (got " + mode
                    + "): the exploration hook would silently do nothing");
        }
        if (!types.contains(DecisionType.BUILD_CARD)) {
            throw new IllegalStateException(flag + " requires BUILD_CARD in ares.agent.search.types=" + types
                    + ": the hook would silently do nothing");
        }
        if (System.getProperty("ares.agent.explore", "").toUpperCase(Locale.ROOT).contains("BUILD_CARD")) {
            stopExploreConflict("ares.agent.explore", " (contains BUILD_CARD)");
        }
        if (System.getProperty("ares.agent.explore.guided", "").toUpperCase(Locale.ROOT).contains("BUILD_CARD")) {
            stopExploreConflict("ares.agent.explore.guided", " (contains BUILD_CARD)");
        }
        for (String key : new String[]{"ares.agent.buildAlways", "ares.agent.preferIncome",
                "ares.agent.planRandom", "ares.agent.planNudges", "ares.agent.preferActiveCards2",
                "ares.agent.pressBlueActions"}) {
            if (propTruthy(key)) {
                stopExploreConflict(key, "=true");
            }
        }
        for (String key : new String[]{"ares.agent.preferCards", "ares.agent.preferColor", "ares.agent.preferTag",
                "ares.agent.preferSet", "ares.agent.preferPhase", "ares.agent.preferPhase2",
                "ares.agent.phaseProfile", "ares.agent.phaseProfileWhen", "ares.agent.phaseProfile2",
                "ares.agent.phaseProfile2ByRound", "ares.agent.preferTagSeat"}) {
            if (propNonEmpty(key)) {
                stopExploreConflict(key, " (non-empty)");
            }
        }
        String buildChoice = System.getProperty("ares.agent.buildChoice", "").trim();
        if (!buildChoice.isEmpty() && !"value".equalsIgnoreCase(buildChoice)) {
            stopExploreConflict("ares.agent.buildChoice", "=" + buildChoice);
        }
        String cardBit = System.getProperty("ares.agent.preferCardBit", "").trim();
        if (!cardBit.isEmpty()) {
            try {
                if (Integer.parseInt(cardBit) != 0) {
                    stopExploreConflict("ares.agent.preferCardBit", "=" + cardBit);
                }
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.preferCardBit is not an integer: " + cardBit, error);
            }
        }
        String saveAbove = System.getProperty("ares.agent.generation.saveAbove", "").trim();
        if (!saveAbove.isEmpty()) {
            int value;
            try {
                value = Integer.parseInt(saveAbove);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.generation.saveAbove is not an integer: " + saveAbove, error);
            }
            if (value >= 0) {
                stopExploreConflict("ares.agent.generation.saveAbove", "=" + value);
            }
        }
        String phaseRate = System.getProperty("ares.agent.phaseProfileRate", "").trim();
        if (!phaseRate.isEmpty()) {
            double value;
            try {
                value = Double.parseDouble(phaseRate);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.phaseProfileRate is not a number: " + phaseRate, error);
            }
            if (value != 1.0) {
                stopExploreConflict("ares.agent.phaseProfileRate", "=" + phaseRate);
            }
        }
        String preferPhaseRate = System.getProperty("ares.agent.preferPhaseRate", "").trim();
        if (!preferPhaseRate.isEmpty()) {
            double value;
            try {
                value = Double.parseDouble(preferPhaseRate);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.preferPhaseRate is not a number: " + preferPhaseRate, error);
            }
            if (value != 1.0) {
                stopExploreConflict("ares.agent.preferPhaseRate", "=" + preferPhaseRate);
            }
        }
        String preferCorp = System.getProperty("ares.agent.preferCorporation", "").trim();
        if (!preferCorp.isEmpty()) {
            int value;
            try {
                value = Integer.parseInt(preferCorp);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.preferCorporation is not an integer: " + preferCorp, error);
            }
            if (value >= 0) {
                stopExploreConflict("ares.agent.preferCorporation", "=" + value);
            }
        }
        return p;
    }

    /** {@code -Dares.agent.search.mulliganCorp=false}: the A/B switch for the corporation branch of the mulligan afterstate. */
    private static final boolean MULLIGAN_CORP =
            Boolean.parseBoolean(System.getProperty("ares.agent.search.mulliganCorp", "true"));
    /** The gate reads {@link #junkMargin}; this is the default when the property is absent. */
    /**
     * {@code -Dares.agent.search.debugJunk=true}: accumulate the gate's gap ({@code V(best removal) - V(stop)}) for the junk
     * types and print its distribution in the search summary. Without this number the gate is a guess: a gap that never
     * reaches zero means "no card looks free to the critic", which is a different failure from a wrong threshold.
     */
    private final boolean debugJunk = Boolean.parseBoolean(System.getProperty("ares.agent.search.debugJunk", "false"));
    /** Correctness fix: fall back to BlueInputDecisions when the SMART helper cannot build a required blue-action input. */
    private final boolean blueInputFallback = Boolean.parseBoolean(System.getProperty("ares.agent.search.blueInputFallback", "false"));
    private final String blueInputFallback2 = System.getProperty("ares.agent.search.blueInputFallback2", "").trim();
    /** Per-seat SEARCH-ONLY override of the global pairs flag for A/B cells (blank = inherit global). */
    private final String pairsOverride2 = System.getProperty("ares.agent.search.pairs2", "").trim();
    /** Diagnostic only: report candidate application exceptions that silently become unusable (-inf) scores. */
    private static final boolean DEBUG_UNUSABLE = Boolean.parseBoolean(System.getProperty("ares.agent.search.debugUnusable", "false"));
    private static final java.util.concurrent.atomic.AtomicLong DEBUG_UNUSABLE_SEEN = new java.util.concurrent.atomic.AtomicLong();
    private final AtomicLong junkSamples = new AtomicLong();
    private final AtomicLong junkFree = new AtomicLong();
    private final AtomicLong junkMin = new AtomicLong(Long.MAX_VALUE);
    private final AtomicLong junkMax = new AtomicLong(Long.MIN_VALUE);
    private final AtomicLong junkSum = new AtomicLong();
    /**
     * The same five numbers PER MENU: {samples, free, sum, min, max}. The gate is no longer a mulligan-only instrument, and a
     * print that calls every gap "a mulligan afterstate" mixes the sale with the draft (review 23). This is also where the
     * sale menu's threshold comes from - it is an OUTPUT of the gap distribution, not a borrowed constant.
     */
    private final java.util.concurrent.ConcurrentHashMap<DecisionType, long[]> junkByType =
            new java.util.concurrent.ConcurrentHashMap<>();
    /** How many mulligan afterstates founded a corporation. Zero means the two branches are not being explored at all. */
    private final AtomicLong mulliganCorps = new AtomicLong();
    /** Two builds deep: score card A together with the best follow-up card B (synergies), not only A alone. */
    private final boolean pairs;
    /** -Dares.agent.search.pairsTop=N (2..4, default 2): how many top single-score BUILD_CARD candidates are pair-scored
     * on the TREATED seat only (the other seat always stays at K=2; Review 41). */
    private final int pairsTop;
    /** -Dares.agent.search.pairsProbe=true (preflight only): count eligible treated-seat menus where the top-K pair
     * winner differs from the old top-2 pair winner. */
    private final boolean pairsProbe;
    private final AtomicLong pairsMenus = new AtomicLong();
    private final AtomicLong pairsCalls = new AtomicLong();
    private final AtomicLong pairsChanged = new AtomicLong();
    private final AtomicLong pairsProbeMenus = new AtomicLong();
    private final AtomicLong pairsProbeChanged = new AtomicLong();
    /** Direct blue second-action pair scorer (COPLAN round 13): treated seat only, default OFF. */
    private final boolean bluePairs;
    private final int bluePairsTop;
    private final AtomicLong bluePairTreatedMenus = new AtomicLong();
    private final AtomicLong bluePairOtherBlueMenus = new AtomicLong();
    private final AtomicLong bluePairOtherPairMenus = new AtomicLong();
    private final AtomicLong bluePairOtherCalls = new AtomicLong();
    /** Round 31: fail-loud gate for the unvalidated live blue value-STOP override (default false = rollback). */
    private final boolean blueStopValueGate;
    private final AtomicLong blueStopGateOnMenus = new AtomicLong();
    private final AtomicLong blueStopGateOnStops = new AtomicLong();
    private final AtomicLong blueStopGateOffMenus = new AtomicLong();
    private final AtomicLong blueStopGateOffWouldStops = new AtomicLong();
    private final AtomicLong bluePairPairMenus = new AtomicLong();
    private final AtomicLong bluePairCalls = new AtomicLong();
    private final AtomicLong bluePairLegalPairs = new AtomicLong();
    private final AtomicLong bluePairDrawFallbacks = new AtomicLong();
    private final AtomicLong bluePairFailFallbacks = new AtomicLong();
    private final AtomicLong bluePairChanged = new AtomicLong();
    /** Generator-only exploration (plan round 19): force STOP on the configured share of card-offering BUILD_CARD menus. */
    private final boolean stopExplore;
    private final double stopExploreP;
    private final AtomicLong stopExploreOffered = new AtomicLong();
    private final AtomicLong stopExploreFired = new AtomicLong();
    /** Generations to play out before the leaf value is read (0 = score the immediate afterstate, the original search). */
    private final int horizonTurns;
    /** Determinized playouts per candidate at the horizon (1 = one fair sample). */
    private final int samples;
    /** {@code -Dares.agent.search.samplesExtra=N}: extra determinized playout samples on the TREATED seat only (L955). */
    private final int samplesExtra;
    private final java.util.concurrent.atomic.AtomicLong extraSampleHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * Phase pick scored by PLAYING THE ROUND OUT (until the next pick) instead of by the start of the phase
     * ({@code -Dares.agent.search.phasePlayout=true}). The start of a phase is not a comparable position: entering phase 1
     * or 2 hands the player a build slot at once, while income and the draft are only collected when the phase is played,
     * so a one-step comparison systematically prefers the phases that pay in the afterstate. A round playout lets every
     * candidate collect its own payoff before the leaf value is read.
     */
    private final boolean phasePlayout;
    /**
     * Diagnostic treatment (default off): on the treated seat only, phase-1 BUILD_CARD candidates and the stop
     * baseline are scored by the best one-step phase-2 blue/red build obtainable on a copy after advancing the round
     * boundary to phase 2 (cross-phase sequence planning prototype; Workstream A1, L1542).
     */
    private final boolean roundPlan;
    private static final java.util.concurrent.atomic.AtomicLong ROUND_PLAN_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.judgeAudit=true}: the variance audit of an END-OF-GAME judge (owner's question, 20/11).
     * <p>
     * Every other comparison in this class is a comparison of {@code V}, and {@code V} is policy-conditional: it answers
     * "what does this position turn into when WE keep playing", so a production economy our player cannot convert is
     * scored as a loss - correctly, for our player. The game's own final score is the only judge that cannot carry that
     * bias, and the owner's objection to it is variance (a human jumps 90 -> 180 in the last round).
     * <p>
     * The answer to variance is not a biased estimator, it is PAIRING: every candidate is played to GAME_END in the same
     * determinised world, so everything that is not caused by the choice cancels. This flag measures that, and nothing
     * else: it prints the per-world margins per candidate and does not change a single decision.
     */
    private final boolean judgeAudit;
    /**
     * Which decision types the audit covers ({@code -Dares.agent.search.judgeTypes}, default PICK_PHASE). One type at a time: the audit costs
     * candidates x worlds full games per decision, so it is a measurement budget, not a play-time feature.
     */
    private final java.util.Set<DecisionType> judgeTypes;
    /**
     * Who plays the OTHER seat during an audit rollout ({@code -Dares.agent.search.judgeOpponent=SMART|AGENT|NETWORK}).
     * <p>
     * Why it matters (owner's check, 21/11): with both seats left as AGENT the rollout is SELF-PLAY, so the margin the judge reports is exactly the
     * quantity V was trained on - the audit then only proves that V agrees with itself, which is the fixed point restated. Pointing the other seat at
     * the benchmark turns the question into "would this choice have been better against SMART", which is the question we actually ask.
     */
    private final com.terraforming.ares.model.PlayerDifficulty judgeOpponent;
    /** Paired worlds per candidate in the audit (the same seeds for every candidate - that is what makes it paired). */
    private final int judgeWorlds;
    /** How many decisions to audit; the audit is ~4 candidates x K full games per decision. */
    private final int judgeMax;
    /**
     * Per-decision sampling rate for the judge audit ({@code -Dares.agent.search.judgeSample}, 0 = off). The P0 dump
     * uses a small rate so audits spread across games and rounds instead of filling the global {@link #judgeMax} cap
     * with the earliest rounds of the first games - the population bias the plan's critic named.
     */
    private final double judgeSample;
    /** The audit's per-world margins and phase-start values, kept by audit id for the post-choice dump line. */
    private final java.util.concurrent.ConcurrentHashMap<Long, float[][]> judgeMargins =
            new java.util.concurrent.ConcurrentHashMap<>();
    private final java.util.concurrent.ConcurrentHashMap<Long, float[]> judgeValues =
            new java.util.concurrent.ConcurrentHashMap<>();
    /**
     * N1 diagnostic horizon ({@code -Dares.agent.search.playoutRounds}, default 1): the audit also records a
     * {@code rounds}-round phase playout per candidate. Audit-only - the live pick keeps the literal 1 round.
     */
    private final int playoutRounds;
    private final java.util.concurrent.ConcurrentHashMap<Long, float[]> judgeScores2 =
            new java.util.concurrent.ConcurrentHashMap<>();
    /** v4.1: the opponent's phase in OUR playout - UNIFORM (the deployed behaviour) or POLICY (L501). */
    private final boolean opponentPickPolicy;
    private final java.util.concurrent.atomic.AtomicLong oppPolicyPicks = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong oppUniformPicks = new java.util.concurrent.atomic.AtomicLong();
    private final PickPhaseDecisions pickPhaseDecisions;
    /**
     * The END-GAME window ({@code -Dares.agent.search.terminalWindow=R}, 0 = off): when
     * {@code max(oxygen_left, temperature_left, oceans_left) <= R} the candidate is scored by the full-game
     * {@link #endMargin} (the exact final margin) instead of {@code V(afterstate)} - the terminal read is nearly
     * deterministic there, and a misfire is a COST (the playout still ends), not a wrong value.
     */
    private final float terminalWindow;
    private final int terminalWorlds;
    private final java.util.concurrent.atomic.AtomicLong terminalSeen = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong terminalFired = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong terminalNanos = new java.util.concurrent.atomic.AtomicLong();
    /**
     * The display calibration of {@link #winProbability}: {@code -Dares.agent.winProbability.a} and {@code .b} turn the critics' raw output into a
     * probability, {@code sigmoid(a * logit + b)}. The critics are trained with {@code --target margin}, so their raw output is a predicted score
     * difference over the trainer's {@code margin_scale} (20), not a log-odds: a plain {@code sigmoid(logit)} would call a margin of 0 a 50% chance.
     * <p>
     * The default pair (1.83 / -0.29) was refitted on 02/12 with {@code ml/win_probability.py}, which splits by GAME and reports Brier, log-loss, the
     * reliability curve and an isotonic ceiling. Two corpora agree: `2026-12-02_it1` vs `2026-12-02_diverse` (200 games, 10 452 decisions) fits
     * (1.91, -0.26) and self-play (20 000 games, 30 000 decisions) fits (1.79, -0.31). The pair the UI used before (1.76, -0.83) is **biased low by
     * 7-13 points**: on held-out games it showed 50% where 62.7% actually won, 6.4% where 10.0% won, 70.4% where 78.9% won. The refit reaches the
     * isotonic ceiling (Brier 0.1135 against a ceiling of 0.1136), so no monotone map of this critic can do better - the remaining error is the
     * critic's own. The same file says how to refit per bundle; set {@code -Dares.agent.winProbability.a=1 -Dares.agent.winProbability.b=0} for a
     * probability-trained critic.
     * <p>
     * Display only - the search ranks with {@code logit} and never reads these.
     */
    /**
     * {@code -Dares.agent.search.playoutOpponent=SMART|NETWORK|RANDOM|AGENT_V2}: who plays the OTHER seat inside a phase
     * playout or a horizon rollout. Empty (the default) keeps the historical behaviour - the opponent is our own agent,
     * which the owner accepted on 19/11 as a benchmark assumption. Set it to the opponent you actually face, because a
     * picked phase resolves for BOTH players: the value of handing the opponent a turn of their best phase cannot be seen
     * when the opponent in the simulation is us.
     */
    private static final String PLAYOUT_OPPONENT = System.getProperty("ares.agent.search.playoutOpponent", "").trim();
    /**
     * {@code -Dares.agent.search.seat=AGENT|AGENT_V2|...}: apply the search TREATMENTS (horizon, leaf, playoutOpponent) to
     * ONE seat only. Empty = both, the historical behaviour.
     * <p>
     * Why (owner, 03/12): a head-to-head cell with a global flag gives the same treatment to both seats, so "we price their
     * phase engine, they do not price ours" cannot be tested. With a seat, the same flag becomes a genuine A/B inside one
     * game: our seat plays with the treatment, the opponent does not - and the opponent can be the one whose engine the
     * treatment is supposed to price.
     */
    private final String treatSeat;
    /**
     * {@code -Dares.agent.search.treatPolicy=DIR}: apply the treatments to the seat whose POLICY lives under that path,
     * whichever seat it is. Why this exists on top of {@code search.seat}: a seat-keyed treatment cannot be swapped (in the
     * second direction the treated bundle sits on the other seat), so a head-to-head A/B of a treatment is impossible with
     * it. Keyed on the policy, the same bundle is treated in BOTH directions and the swap cancels the seat effect.
     */
    private final String treatPolicy;

    /**
     * {@code -Dares.agent.search.innerParity=true}: rank inner menus (payment plan, build input slots, blue input slots,
     * corporation choice / mulligan offers) with {@link #valueAt} (own vs public opponent, same aggregation as the
     * outer candidate scores) instead of the plain own observation {@link #logit}. Off by default for the incumbent;
     * scoped to {@link #treatedSeat} so a one-seat treatment cell can isolate it. Old hand-over item: the inner
     * rankers historically used plain logit while outer scores were symmetric.
     */
    private final boolean innerParity;
    /**
     * {@code -Dares.agent.search.collectIncome=value}: phase-4 double-produce menu (COLLECT_INCOME) is ranked by the
     * value search on the treated seat instead of the hand-written {@link GuaranteedActions} payment-order heuristic.
     * Default absent/`greedy` keeps the incumbent heuristic unchanged.
     */
    private final boolean collectIncomeValue;
    /** {@code ares.agent.search.freeBlue=value}: rank competing guaranteed-free blue actions by value on treated seat. */
    private final boolean freeBlueValue;
    /** {@code ares.agent.search.freeBlue=all}: auto-press every free unactivated blue card (owner rule correction). */
    private final boolean freeBlueAll;
    /** {@code ares.agent.search.phaseMatrix=true|round}: choose PICK_PHASE by the max-min row of an own x opponent phase matrix. */
    private final boolean phaseMatrix;
    private final boolean phaseMatrixRound;
    /**
     * {@code -Dares.agent.search.liveCompletion=true}: score a BUILD_CARD / PERFORM_BLUE_ACTION afterstate with the same
     * value-ranked input and payment choices the live player executes (rankBuildSlot / blueInputs / choosePayment), instead
     * of the legacy smart helper input and policy payment. Default false keeps the incumbent search path. Treated seat only.
     */
    private final boolean liveCompletion;
    private final java.util.concurrent.atomic.AtomicLong innerParityCalls = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong phaseMatrixHits = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong liveCompletionBuilds = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong liveCompletionPayments = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong liveCompletionBuildSlots = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong liveCompletionBlueActions = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong liveCompletionBlueSlots = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.playoutExtra=TYPE,...}: types whose candidates are played out on the TREATED SEAT ONLY.
     * <p>
     * Why a second set instead of overriding `playout` (08/12): the champion already carries `playout=MULLIGAN`, and a seat gate
     * on the whole property strips the mulligan playout from the CONTROL seat too - so a cell "blue playout added" would really
     * compare "blue + mulligan" against "neither" (the confound that voided L526/L527/L529). This set ADDS to the champion's
     * own behaviour on one seat, which is the treatment the cells meant to test.
     * <p>
     * Critic round 7: read in the constructor like the other flags (it was a static final parsed ONCE per JVM, so tests could
     * not see a changed property, and it was never printed or dead-flag-checked - a treatment that could silently do nothing).
     */
    private final Set<DecisionType> playoutExtraTypes;
    /**
     * {@code -Dares.agent.search.corpPlayout=true}: rank PICK_CORPORATION candidates by a round playout leaf instead of
     * the raw afterstate logit (Review 40; the opening is the critic's weakest zone, L582). The leaf is
     * {@code roundScore(copy, me, seed, rounds)} from the corporation-choice afterstate. From {@code PICK_CORPORATIONS}
     * with turns == 0, {@code rounds=1} stops at the FIRST PICK_PHASE after setup (zero phases played); therefore the
     * default is {@code rounds=2} = one full round played by policy continuation. One shared decision seed per menu
     * (common random numbers across candidates). Treated seat only via {@code treatPolicy}/{@code search.seat}.
     */
    private final boolean corpPlayout;
    private final int corpPlayoutRounds;
    private final AtomicLong corpDecisions = new AtomicLong();
    private final AtomicLong corpChoices = new AtomicLong();
    private final AtomicLong corpChanged = new AtomicLong();
    private final AtomicLong corpFallbacks = new AtomicLong();
    /**
     * {@code -Dares.agent.search.junkGateExtra=TYPE,...}: menus whose free-removal gate applies to the TREATED SEAT ONLY.
     * <p>
     * The champion's `junkGate=MULLIGAN` is one GLOBAL set, so a cell that added a menu to it would gate BOTH seats - the
     * symmetric mirror of L588/L590 (review 20). This adds menus for one seat, exactly like `playoutExtra`.
     */
    private final java.util.Set<DecisionType> junkGateExtraTypes;
    /**
     * Per-menu override of {@code junkMargin}: {@code -Dares.agent.search.junkMargins=SELL_CARDS_LAST_ROUND:300}. The sale menu
     * needs its OWN threshold (review 22: a sale is "money for a card", not "removal costs nothing"), and one global float has
     * nowhere to put it - sweeping it would move the mulligan's tuned 117 as well.
     */
    private final java.util.Map<DecisionType, Float> junkMargins;

    /** Strict parser for ares.agent.search.blueStopValueGate: absent/null -> false; exact lowercase false/true; else loud. */
    static boolean parseBlueStopValueGate(String raw) {
        if (raw == null) {
            return false;
        }
        String value = raw.trim();
        if (value.equals("false")) {
            return false;
        }
        if (value.equals("true")) {
            return true;
        }
        throw new IllegalStateException("ares.agent.search.blueStopValueGate must be absent/false/true, got '" + raw + "'");
    }

    /** The models path this seat plays with: the first set for AGENT, the second for AGENT_V2. */
    private static String policyOf(Player player) {
        if (player == null || player.getDifficulty() == null) {
            return "";
        }
        String first = System.getProperty("ares.agent.models", "").trim();
        String second = System.getProperty("ares.agent.models2", "").trim();
        return player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2 ? second : first;
    }
    private static final double winProbabilityA = Double.parseDouble(System.getProperty("ares.agent.winProbability.a", "1.83"));
    private static final double winProbabilityB = Double.parseDouble(System.getProperty("ares.agent.winProbability.b", "-0.29"));
    /** The mapping for a dedicated DISPLAY critic: an outcome model is already a log-odds, so the default is the identity. */
    private static final double displayProbabilityA = Double.parseDouble(System.getProperty("ares.agent.winProbability.display.a", "1"));
    private static final double displayProbabilityB = Double.parseDouble(System.getProperty("ares.agent.winProbability.display.b", "0"));
    private final java.util.concurrent.atomic.AtomicInteger judgeDone = new java.util.concurrent.atomic.AtomicInteger();
    /**
     * {@code -Dares.agent.search.projectBuilds=true}: after applying a candidate, ADVANCE the game to the player's next
     * decision before reading V, instead of reading the value of a mid-turn afterstate.
     * <p>
     * Why (owner, 2026-11-16): NETWORK did not evaluate "the state right after the card"; it projected the phase
     * (`projectPhasePick`), built the card and recursed, so the value was read on a state of the same family the network
     * was trained on. Our afterstate - money gone, card on the table, the turn not finished - is a state the critic has
     * rarely seen, and an out-of-distribution state tends to score low, which biases every comparison against acting.
     * The stop candidate is the current decision state, so with this flag both sides of the comparison are decision states.
     */
    private final boolean projectBuilds;
    /** {@code -Dares.agent.search.batch=false} falls back to scoring the menu one candidate at a time. */
    private static final boolean BATCH =
            Boolean.parseBoolean(System.getProperty("ares.agent.search.batch", "false"));
    /**
     * Fairness (owner, 25/11): the plain afterstate used the REAL deck order - a build that draws cards was scored with the
     * cards the player would really get, so the search could prefer a build because it drew well ("I built and got a good
     * card -> build"). The Determinizer exists for the horizon/playout paths; this flag applies it to the plain afterstate
     * too (the unknown cards are shuffled among their own slots, keeping only the multiset), which is the honest evaluation
     * of a draw taken AFTER the decision. The card critics are masked on hand identities, but the hand SUMMARY leaks the
     * drawn card's points/income, and the hand-aware mulligan critic sees the replacements outright.
     */
    private final boolean determinizeAfterstate;
    private final java.util.concurrent.atomic.AtomicLong determinizationSkips = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong innerDeterminizeHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacySim=true}: diagnostic only, treated seat only, restores the pre-L950/L951
     * simulation behavior (no inner-ranker determinization and duplicated sampled mulligan replacements). Requires
     * determinize=true; default false keeps the corrected simulation.
     */
    private final boolean legacySim;
    private final java.util.concurrent.atomic.AtomicLong legacySimHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacyStandardInfra=true}: diagnostic only, treated seat only, restores the pre-L953
     * standard-action afterstate behavior (infrastructure raise/project kinds were unscorable and returned false).
     */
    private final boolean legacyStandardInfra;
    private final java.util.concurrent.atomic.AtomicLong legacyStandardInfraHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.exactSalePrice=true}: use the engine's real {@code SpecialEffectsService.getCardPrice}
     * payout (3 MC + SOLD_CARDS_COST_1_MC_MORE + EXOCORP_SOLD_CARDS_COST_1_MC_MORE) in the SELL_CARDS /
     * SELL_CARDS_LAST_ROUND afterstate on the treated seat, instead of the documented +3 MC approximation (L1047).
     */
    private final boolean exactSalePrice;
    private final java.util.concurrent.atomic.AtomicLong exactSalePriceHits = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong exactSalePremiumHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacyPhaseRng=true}: diagnostic only, treated seat only, restores the pre-L954
     * unpinned phase-setup random source (dummy hand shuffle per candidate).
     */
    private final boolean legacyPhaseRng;
    private final java.util.concurrent.atomic.AtomicLong legacyPhaseRngHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacyTerminalNoAwards=true}: diagnostic only, treated seat only, restores pre-L956
     * terminal candidate scoring without award assignment.
     */
    private final boolean legacyTerminalNoAwards;
    private final java.util.concurrent.atomic.AtomicLong terminalAwardRefreshes = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.terminalContinuation=true}: evaluate a game-ending candidate by a full endgame
     * simulation to GAME_END (selling hand, buying remaining standard projects, final awards) instead of current
     * points; treated seat only, default false.
     */
    private final boolean terminalContinuation;
    private final java.util.concurrent.atomic.AtomicLong terminalContinuationHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacyPairUndeterminized=true}: diagnostic only, treated seat only, restores the
     * pre-L958 pair path that skipped Determinizer even when determinize=true.
     */
    private final boolean legacyPairUndeterminized;
    private final java.util.concurrent.atomic.AtomicLong pairDeterminizeHits = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong legacyPairHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.legacyApplyRng=true}: diagnostic only, treated seat only, restores the pre-L959
     * unpinned candidate-application random source (applyBuild/deck-refill/draw helpers).
     */
    private final boolean legacyApplyRng;
    private final java.util.concurrent.atomic.AtomicLong applyRngHits = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong legacyApplyRngHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.handCritic=true}: diagnostic/architecture screen, treated seat only; hand-identity
     * menus (DRAFT_CARDS/DISCARD_CARDS/SELL_CARDS/SELL_CARDS_LAST_ROUND) use the unmasked mulligan critic instead of
     * the masked general trio. Default false.
     */
    private final boolean handCritic;
    private final java.util.concurrent.atomic.AtomicLong handCriticHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.policyTieMargin=N}: near-tie architecture screen, treated seat only; if the best
     * non-stop value candidate is within N milli-score of the policy's top candidate, take the policy candidate.
     * Default 0 = off. Threshold 20 milli comes from L711 near-tie noise median (~0.4 points).
     */
    private final float policyTieMargin;
    private final java.util.Set<DecisionType> policyTieTypes;
    private final java.util.concurrent.atomic.AtomicLong policyTieHits = new java.util.concurrent.atomic.AtomicLong();
    private final java.util.concurrent.atomic.AtomicLong policyTieChanges = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.phaseLeafValue=true}: architecture screen, treated seat only; PICK_PHASE round
     * leaves use the value trio instead of the dedicated phase critic. Default false.
     */
    private final boolean phaseLeafValue;
    private final java.util.concurrent.atomic.AtomicLong phaseLeafValueHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * {@code -Dares.agent.search.fullOpponentObs=true}: value the opponent in symmetricScore on its determinized full
     * observation (hand summary included) instead of buildPublic (which zeros private hand features). Legal PIMC: only
     * on determinized worlds, treated seat only; requires symmetric+determinize. Distinct from the rejected unmasked
     * leaf critic (L472): uses the existing masked critic trio.
     */
    private final boolean fullOpponentObs;
    private final java.util.concurrent.atomic.AtomicLong fullOpponentObsHits = new java.util.concurrent.atomic.AtomicLong();
    /**
     * Averaged determinizations for the plain afterstate ({@code -Dares.agent.search.determinizeSamples=N}, default 1).
     * The owner's point (25/11): one determinized draw is not the expectation - an unlucky sample makes the search reject
     * an action whose expected draw is positive (and a lucky one makes it accept). Every candidate is scored under the SAME
     * N determinizations (paired), and the scores are averaged, so a build/mulligan/sell is judged by the expected value of
     * the unknown cards instead of one realization. Cost: N times the V calls of the plain search.
     */
    private static final int DETERMINIZE_SAMPLES = Integer.getInteger("ares.agent.search.determinizeSamples", 1);
    /**
     * {@code -Dares.agent.search.horizonStop=true}: score the "stop" candidate over the same horizon as the candidates
     * that act. A one-step comparison is structurally biased - an expensive action lowers V immediately (money out,
     * nothing in yet) and pays ten rounds later. Measured: 0.45 cards per game and a 1.2% build acceptance. With both
     * sides playing {@code horizon} turns of the policy before V is read, the delayed payoff is inside the window.
     */
    private final boolean horizonStop;
    private final int debug;
    private final PickCorporationProcessor pickCorporationProcessor;
    /** The offered corporations with their legal on-built inputs: the two branches the mulligan is judged against. */
    private final CorporationDecisions corporationDecisions;
    private final HandCardDecisions handCardDecisions;
    private final com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor collectIncomeTurnProcessor;
    private final ThreadLocal<float[]> lastAfterstate = new ThreadLocal<>();
    /**
     * Cards already queued by the mulligan loop of this decision. The engine does not touch the hand until the player says
     * "stop" and then replaces the whole set at once, so the afterstate of the k-th discard is
     * {@code hand - (queued + candidate) + (k+1) random cards}. Without the queued set every step looked as good as the
     * first and the loop discarded until the candidate list ran out (measured 6.58 cards at the recording cap of 8, 9.10 at
     * 12) - the accumulation was lost, not the replacement.
     */
    private final ThreadLocal<List<Integer>> mulliganQueued = ThreadLocal.withInitial(List::of);
    /**
     * The replacement cards of this mulligan decision, drawn ONCE: the first {@code |queued|} are the stop baseline's
     * replacements, all of them are the candidate's. Sampling per candidate instead would compare "hand - c + random" with
     * "hand + random'" - two different draws - and the difference would carry the draw's noise on top of the card's value.
     * With common random numbers every arm sees the SAME replacements, so the gap is the value of the card alone. This is
     * the "sample it" the owner asked about, done so that the sample cancels.
     */
    private final ThreadLocal<List<Integer>> mulliganDraws = ThreadLocal.withInitial(List::of);
    /** Re-entrancy guard: the build of a candidate asks the policy for its inner decisions, never the search. */
    private final ThreadLocal<Boolean> busy = ThreadLocal.withInitial(() -> Boolean.FALSE);
    /** Diagnostic-only: a prepared oracle/uniform world is supplied; skip internal determinization shuffles. */
    private final ThreadLocal<Boolean> skipDeterminizationDiagnostic = ThreadLocal.withInitial(() -> Boolean.FALSE);
    /** Whether this decision belongs to the second model set (AGENT_V2): passed to every policy call of this decision. */
    private final ThreadLocal<Boolean> strongAnswer = ThreadLocal.withInitial(() -> Boolean.FALSE);
    private final AtomicLong decisions = new AtomicLong();
    private final AtomicLong candidates = new AtomicLong();
    private final AtomicLong failures = new AtomicLong();
    private final AtomicLong disagreements = new AtomicLong();
    private final AtomicLong stops = new AtomicLong();
    private final AtomicLong menuDecisions = new AtomicLong();
    private final AtomicLong policyStops = new AtomicLong();
    private final AtomicLong gainSum = new AtomicLong();
    private final AtomicLong nanos = new AtomicLong();
    /** Diagnostics of the flat PUCT: how many menus it saw and how many candidates it never visited (they cannot win). */
    private final AtomicLong treeMenus = new AtomicLong();
    /** Menus answered by the tree, split by whether the seat is the TREATED one (treatPolicy / search.seat). A same-bundle
     * mirror with a global flag is symmetric again (L588); only these two numbers prove the treatment reached one seat. */
    private final AtomicLong treeMenusTreated = new AtomicLong();
    private final AtomicLong treeMenusOther = new AtomicLong();
    private final AtomicLong treeZeroVisits = new AtomicLong();
    /** Diagnostics of the line tree: how many root menus it built, and how much of the menu the prior's breadth dropped. */
    private final AtomicLong treeRootMenus = new AtomicLong();
    private final AtomicLong treePrunedCandidates = new AtomicLong();
    private final AtomicLong treeRootCandidates = new AtomicLong();
    /** -Dares.agent.search.treeProbe=true (preflight only): compares the tree/root choice with the argmax of the projected
     * root seeds (NOT the deployed one-ply afterstate) on the treated seat and reports the child decision types chosen. */
    private final boolean treeProbe;
    private final java.util.Map<DecisionType, long[]> treeProbeByType = new java.util.concurrent.ConcurrentHashMap<>();
    private final java.util.Map<DecisionType, long[]> treeProbeChildTypes = new java.util.concurrent.ConcurrentHashMap<>();

    public OnePlySearch(ObservationBuilder observationBuilder, NeuralPolicy neuralPolicy,
                        BuildInputDecisions buildInputDecisions, BuildPaymentDecisions buildPaymentDecisions,
                        BlueInputDecisions blueInputDecisions, BlueActionDecisions blueActionDecisions,
                        HandCardDecisions handCardDecisions,
                        AiTurnService aiTurnService, CardService cardService,
                        StateTransitionService stateTransitionService, PickPhaseProcessor pickPhaseProcessor,
                        PickCorporationProcessor pickCorporationProcessor,
                        com.terraforming.ares.services.agent.CorporationDecisions corporationDecisions,
                        com.terraforming.ares.processors.turn.CollectIncomeTurnProcessor collectIncomeTurnProcessor,
                        @Lazy SimulationProcessorService simulationProcessorService, WinPointsService winPointsService,
                        com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService buildParamsService,
                        com.terraforming.ares.services.ai.helpers.AiCardActionHelper actionHelper,
                        com.terraforming.ares.services.CardResourceService cardResourceService,
                        PickPhaseDecisions pickPhaseDecisions) {
        this.observationBuilder = observationBuilder;
        this.pickPhaseDecisions = pickPhaseDecisions;
        this.neuralPolicy = neuralPolicy;
        this.buildInputDecisions = buildInputDecisions;
        this.buildPaymentDecisions = buildPaymentDecisions;
        this.blueInputDecisions = blueInputDecisions;
        this.blueActionDecisions = blueActionDecisions;
        this.handCardDecisions = handCardDecisions;
        this.aiTurnService = aiTurnService;
        this.cardService = cardService;
        this.stateTransitionService = stateTransitionService;
        this.pickPhaseProcessor = pickPhaseProcessor;
        this.pickCorporationProcessor = pickCorporationProcessor;
        this.corporationDecisions = corporationDecisions;
        this.collectIncomeTurnProcessor = collectIncomeTurnProcessor;
        this.simulationProcessorService = simulationProcessorService;
        this.winPointsService = winPointsService;
        this.buildParamsService = buildParamsService;
        this.actionHelper = actionHelper;
        this.cardResourceService = cardResourceService;
        String mode = System.getProperty("ares.agent.search", "off");
        String outcomeUtilityMode = System.getProperty("ares.agent.search.outcomeUtility", "probability")
                .trim().toLowerCase(java.util.Locale.ROOT);
        if (!"probability".equals(outcomeUtilityMode) && !"logit".equals(outcomeUtilityMode)) {
            throw new IllegalStateException("ares.agent.search.outcomeUtility must be 'probability' or 'logit', got '"
                    + outcomeUtilityMode + "'");
        }
        this.outcomeLogitUtility = "logit".equals(outcomeUtilityMode);
        String collectIncomeRaw = System.getProperty("ares.agent.search.collectIncome", "greedy")
                .trim().toLowerCase(java.util.Locale.ROOT);
        if (!"greedy".equals(collectIncomeRaw) && !"value".equals(collectIncomeRaw)) {
            throw new IllegalStateException("ares.agent.search.collectIncome must be 'greedy' or 'value', got '"
                    + collectIncomeRaw + "'");
        }
        this.collectIncomeValue = "value".equals(collectIncomeRaw);
        if (collectIncomeValue && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.collectIncome=value requires ares.agent.search=oneply (got "
                    + mode + "): the value search would never run");
        }
        String freeBlueRaw = System.getProperty("ares.agent.search.freeBlue", "first")
                .trim().toLowerCase(java.util.Locale.ROOT);
        if (!"first".equals(freeBlueRaw) && !"value".equals(freeBlueRaw) && !"all".equals(freeBlueRaw)) {
            throw new IllegalStateException("ares.agent.search.freeBlue must be 'first', 'value' or 'all', got '"
                    + freeBlueRaw + "'");
        }
        this.freeBlueValue = "value".equals(freeBlueRaw);
        this.freeBlueAll = "all".equals(freeBlueRaw);
        if (freeBlueValue && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.freeBlue=value requires ares.agent.search=oneply (got "
                    + mode + "): the value search would never run");
        }
        if (freeBlueAll && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.freeBlue=all requires ares.agent.search=oneply (got "
                    + mode + "): the corrected blue rule needs the search/player loop");
        }
        String phaseMatrixRaw = System.getProperty("ares.agent.search.phaseMatrix", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!phaseMatrixRaw.equals("true") && !phaseMatrixRaw.equals("round") && !phaseMatrixRaw.equals("false")) {
            throw new IllegalStateException("ares.agent.search.phaseMatrix must be false, true or round, got '" + phaseMatrixRaw + "'");
        }
        boolean configuredPhaseMatrix = !phaseMatrixRaw.equals("false");
        this.phaseMatrixRound = phaseMatrixRaw.equals("round");
        if (configuredPhaseMatrix && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.phaseMatrix requires ares.agent.search=oneply (got " + mode + ")");
        }
        this.phaseMatrix = configuredPhaseMatrix;
        String liveCompletionRaw = System.getProperty("ares.agent.search.liveCompletion", "false").trim();
        if (!liveCompletionRaw.equals("false") && !liveCompletionRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.liveCompletion must be true or false, got '"
                    + liveCompletionRaw + "'");
        }
        boolean configuredLiveCompletion = liveCompletionRaw.equals("true");
        if (configuredLiveCompletion && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.liveCompletion=true requires ares.agent.search=oneply (got "
                    + mode + "): the inner completion runs only in one-ply candidate scoring");
        }
        String fullOpponentRaw = System.getProperty("ares.agent.search.fullOpponentObs", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!fullOpponentRaw.equals("false") && !fullOpponentRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.fullOpponentObs must be true or false, got '"
                    + fullOpponentRaw + "'");
        }
        boolean configuredFullOpponentObs = fullOpponentRaw.equals("true");
        String legacySimRaw = System.getProperty("ares.agent.search.legacySim", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacySimRaw.equals("false") && !legacySimRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacySim must be true or false, got '" + legacySimRaw + "'");
        }
        boolean configuredLegacySim = legacySimRaw.equals("true");
        String legacyStandardInfraRaw = System.getProperty("ares.agent.search.legacyStandardInfra", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacyStandardInfraRaw.equals("false") && !legacyStandardInfraRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacyStandardInfra must be true or false, got '" + legacyStandardInfraRaw + "'");
        }
        boolean configuredLegacyStandardInfra = legacyStandardInfraRaw.equals("true");
        String exactSalePriceRaw = System.getProperty("ares.agent.search.exactSalePrice", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!exactSalePriceRaw.equals("false") && !exactSalePriceRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.exactSalePrice must be true or false, got '" + exactSalePriceRaw + "'");
        }
        boolean configuredExactSalePrice = exactSalePriceRaw.equals("true");
        String legacyPhaseRngRaw = System.getProperty("ares.agent.search.legacyPhaseRng", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacyPhaseRngRaw.equals("false") && !legacyPhaseRngRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacyPhaseRng must be true or false, got '" + legacyPhaseRngRaw + "'");
        }
        boolean configuredLegacyPhaseRng = legacyPhaseRngRaw.equals("true");
        String legacyTerminalNoAwardsRaw = System.getProperty("ares.agent.search.legacyTerminalNoAwards", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacyTerminalNoAwardsRaw.equals("false") && !legacyTerminalNoAwardsRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacyTerminalNoAwards must be true or false, got '" + legacyTerminalNoAwardsRaw + "'");
        }
        boolean configuredLegacyTerminalNoAwards = legacyTerminalNoAwardsRaw.equals("true");
        String terminalContinuationRaw = System.getProperty("ares.agent.search.terminalContinuation", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!terminalContinuationRaw.equals("false") && !terminalContinuationRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.terminalContinuation must be true or false, got '" + terminalContinuationRaw + "'");
        }
        boolean configuredTerminalContinuation = terminalContinuationRaw.equals("true");
        String legacyPairUndeterminizedRaw = System.getProperty("ares.agent.search.legacyPairUndeterminized", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacyPairUndeterminizedRaw.equals("false") && !legacyPairUndeterminizedRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacyPairUndeterminized must be true or false, got '" + legacyPairUndeterminizedRaw + "'");
        }
        boolean configuredLegacyPairUndeterminized = legacyPairUndeterminizedRaw.equals("true");
        String legacyApplyRngRaw = System.getProperty("ares.agent.search.legacyApplyRng", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!legacyApplyRngRaw.equals("false") && !legacyApplyRngRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.legacyApplyRng must be true or false, got '" + legacyApplyRngRaw + "'");
        }
        boolean configuredLegacyApplyRng = legacyApplyRngRaw.equals("true");
        String handCriticRaw = System.getProperty("ares.agent.search.handCritic", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!handCriticRaw.equals("false") && !handCriticRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.handCritic must be true or false, got '" + handCriticRaw + "'");
        }
        boolean configuredHandCritic = handCriticRaw.equals("true");
        String phaseLeafValueRaw = System.getProperty("ares.agent.search.phaseLeafValue", "false").trim().toLowerCase(java.util.Locale.ROOT);
        if (!phaseLeafValueRaw.equals("false") && !phaseLeafValueRaw.equals("true")) {
            throw new IllegalStateException("ares.agent.search.phaseLeafValue must be true or false, got '" + phaseLeafValueRaw + "'");
        }
        boolean configuredPhaseLeafValue = phaseLeafValueRaw.equals("true");
        String policyTieRaw = System.getProperty("ares.agent.search.policyTieMargin", "0").trim();
        float configuredPolicyTieMargin;
        try {
            configuredPolicyTieMargin = Float.parseFloat(policyTieRaw);
        } catch (NumberFormatException error) {
            throw new IllegalStateException("ares.agent.search.policyTieMargin must be a non-negative number, got '" + policyTieRaw + "'", error);
        }
        if (!Float.isFinite(configuredPolicyTieMargin) || configuredPolicyTieMargin < 0f) {
            throw new IllegalStateException("ares.agent.search.policyTieMargin must be finite and >= 0, got '" + policyTieRaw + "'");
        }
        if (configuredPolicyTieMargin > 0f && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.policyTieMargin requires ares.agent.search=oneply (got " + mode + ")");
        }
        java.util.Set<DecisionType> configuredPolicyTieTypes =
                parseTypes(System.getProperty("ares.agent.search.policyTieTypes", ""));
        if (!configuredPolicyTieTypes.isEmpty() && configuredPolicyTieMargin <= 0f) {
            throw new IllegalStateException("ares.agent.search.policyTieTypes requires policyTieMargin > 0");
        }
        if (configuredLegacyTerminalNoAwards && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.legacyTerminalNoAwards=true requires ares.agent.search=oneply (got " + mode + ")");
        }
        // One directory, or several separated by a comma: an ensemble averages the readings of every net, which is
        // cheaper than making one net better and has no shared point of failure.
        String spec = System.getProperty("ares.agent.valueModel", "").trim();
        String spec2 = System.getProperty("ares.agent.valueModel2", "").trim();
        this.types = parseTypes(System.getProperty("ares.agent.search.types", "BUILD_CARD"));
        if (configuredPhaseMatrix && !types.contains(DecisionType.PICK_PHASE)) {
            throw new IllegalStateException("ares.agent.search.phaseMatrix=true requires PICK_PHASE in ares.agent.search.types");
        }
        String strongTypesSpec = System.getProperty("ares.agent.search.types2", "").trim();
        this.strongTypes = strongTypesSpec.isEmpty() ? this.types : parseTypes(strongTypesSpec);
        if (configuredLiveCompletion
                && !types.contains(DecisionType.BUILD_CARD) && !types.contains(DecisionType.PERFORM_BLUE_ACTION)
                && !strongTypes.contains(DecisionType.BUILD_CARD)
                && !strongTypes.contains(DecisionType.PERFORM_BLUE_ACTION)) {
            throw new IllegalStateException("ares.agent.search.liveCompletion=true requires BUILD_CARD or "
                    + "PERFORM_BLUE_ACTION in ares.agent.search.types: the completion has no menu to apply to");
        }
        this.treatSeat = System.getProperty("ares.agent.search.seat", "").trim();
        this.treatPolicy = System.getProperty("ares.agent.search.treatPolicy", "").trim();
        this.innerParity = Boolean.parseBoolean(System.getProperty("ares.agent.search.innerParity", "false"));
        if (innerParity && !"oneply".equalsIgnoreCase(mode)) {
            throw new IllegalStateException("ares.agent.search.innerParity=true requires ares.agent.search=oneply (got " + mode + ")");
        }
        boolean configuredBlueStopValueGate =
                parseBlueStopValueGate(System.getProperty("ares.agent.search.blueStopValueGate"));
        this.blueStopValueGate = configuredBlueStopValueGate;
        if (configuredBlueStopValueGate) {
            java.util.List<String> gateDead = new java.util.ArrayList<>();
            if (!mode.equals("oneply")) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires ares.agent.search=oneply (got " + mode + ")");
            }
            if (!types.contains(DecisionType.PERFORM_BLUE_ACTION)) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires PERFORM_BLUE_ACTION in ares.agent.search.types");
            }
            if (!Boolean.parseBoolean(System.getProperty("ares.agent.search.rank", "true"))) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires ares.agent.search.rank=true");
            }
            if (parseTypes(System.getProperty("ares.agent.search.fullTypes", "")).contains(DecisionType.PERFORM_BLUE_ACTION)) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires PERFORM_BLUE_ACTION not in ares.agent.search.fullTypes");
            }
            if (parseTypes(System.getProperty("ares.agent.search.tree", "")).contains(DecisionType.PERFORM_BLUE_ACTION)) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires PERFORM_BLUE_ACTION not in ares.agent.search.tree");
            }
            if (parseTypes(System.getProperty("ares.agent.search.policyChoice", "")).contains(DecisionType.PERFORM_BLUE_ACTION)) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires PERFORM_BLUE_ACTION not in ares.agent.search.policyChoice (policyChoice keeps the policy pick and defeats VALUE ranking under rollback)");
            }
            if (spec.isEmpty() && spec2.isEmpty()) {
                gateDead.add("ares.agent.search.blueStopValueGate=true requires a value critic (ares.agent.valueModel or valueModel2)");
            }
            if (!treatSeat.isEmpty()) {
                try {
                    com.terraforming.ares.model.PlayerDifficulty.valueOf(treatSeat.toUpperCase(java.util.Locale.ROOT));
                } catch (IllegalArgumentException error) {
                    gateDead.add("ares.agent.search.blueStopValueGate=true with ares.agent.search.seat=" + treatSeat
                            + " which is not a PlayerDifficulty");
                }
            }
            if (!treatPolicy.isEmpty()) {
                String p1 = System.getProperty("ares.agent.models", "").trim().replace('\\', '/');
                String p2 = System.getProperty("ares.agent.models2", "").trim().replace('\\', '/');
                String tp = treatPolicy.replace('\\', '/');
                if (!p1.startsWith(tp) && !p2.startsWith(tp)) {
                    gateDead.add("ares.agent.search.blueStopValueGate=true with ares.agent.search.treatPolicy=" + treatPolicy
                            + " matching neither ares.agent.models=" + p1 + " nor ares.agent.models2=" + p2);
                }
            }
            if (!gateDead.isEmpty()) {
                throw new IllegalStateException("silent no-op configuration (blueStopValueGate): "
                        + String.join("; ", gateDead));
            }
        }
        // Early validation of the new leaf flags BEFORE the search=off early return (Review 40): a flag that can never
        // fire must fail at startup, not be measured on the wrong path.
        boolean configuredCorpPlayout = Boolean.parseBoolean(System.getProperty("ares.agent.search.corpPlayout", "false"));
        String corpRoundsRaw = System.getProperty("ares.agent.search.corpPlayoutRounds", "").trim();
        int configuredCorpPlayoutRounds = 2;
        if (!corpRoundsRaw.isEmpty()) {
            if (!configuredCorpPlayout) {
                throw new IllegalStateException("ares.agent.search.corpPlayoutRounds is set while corpPlayout=false: "
                        + "the property would silently do nothing");
            }
            try {
                configuredCorpPlayoutRounds = Integer.parseInt(corpRoundsRaw);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.search.corpPlayoutRounds is not an integer: " + corpRoundsRaw, error);
            }
            if (configuredCorpPlayoutRounds != 1 && configuredCorpPlayoutRounds != 2) {
                throw new IllegalStateException("ares.agent.search.corpPlayoutRounds must be 1 (setup leaf) or 2 (one full "
                        + "round played from the corporation pick), got " + configuredCorpPlayoutRounds);
            }
        }
        java.util.Set<DecisionType> earlyPlayoutExtra = parseTypes(System.getProperty("ares.agent.search.playoutExtra", ""));
        boolean configuredTreeProbe = Boolean.parseBoolean(System.getProperty("ares.agent.search.treeProbe", "false"));
        java.util.Set<DecisionType> earlyTreeTypes = parseTypes(System.getProperty("ares.agent.search.tree", ""));
        String earlyTreatPolicy = System.getProperty("ares.agent.search.treatPolicy", "").trim().replace('\\', '/');
        String pairsTopRaw = System.getProperty("ares.agent.search.pairsTop", "").trim();
        boolean configuredPairsEarly = Boolean.parseBoolean(System.getProperty("ares.agent.search.pairs", "false"));
        int configuredPairsTop = 2;
        if (!pairsTopRaw.isEmpty()) {
            try {
                configuredPairsTop = Integer.parseInt(pairsTopRaw);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.search.pairsTop is not an integer: " + pairsTopRaw, error);
            }
            if (configuredPairsTop < 2 || configuredPairsTop > 4) {
                throw new IllegalStateException("ares.agent.search.pairsTop must be 2..4, got " + configuredPairsTop);
            }
            if (!configuredPairsEarly) {
                throw new IllegalStateException("ares.agent.search.pairsTop=" + configuredPairsTop
                        + " while pairs=false: the pair block would never run");
            }
        }
        boolean configuredPairsProbe = Boolean.parseBoolean(System.getProperty("ares.agent.search.pairsProbe", "false"));
        if (configuredPairsProbe) {
            if (!configuredPairsEarly) {
                throw new IllegalStateException("ares.agent.search.pairsProbe=true requires pairs=true");
            }
            if (configuredPairsTop <= 2) {
                throw new IllegalStateException("ares.agent.search.pairsProbe=true requires pairsTop>2: a top-2 probe "
                        + "cannot change anything");
            }
        }
        if (configuredPairsTop != 2) {
            String seatGate = System.getProperty("ares.agent.search.seat", "").trim();
            if (earlyTreatPolicy.isEmpty() && seatGate.isEmpty()) {
                throw new IllegalStateException("ares.agent.search.pairsTop=" + configuredPairsTop + " requires a seat gate "
                        + "(ares.agent.search.treatPolicy or ares.agent.search.seat): a global top-K treats both seats and "
                        + "a self-pair is a symmetric mirror");
            }
        }
        boolean configuredBluePairs = Boolean.parseBoolean(System.getProperty("ares.agent.search.bluePairs", "false"));
        String blueTopRaw = System.getProperty("ares.agent.search.bluePairsTop", "").trim();
        int configuredBluePairsTop = 2;
        if (!blueTopRaw.isEmpty()) {
            if (!configuredBluePairs) {
                throw new IllegalStateException("ares.agent.search.bluePairsTop is set while bluePairs=false: the property "
                        + "would silently do nothing");
            }
            try {
                configuredBluePairsTop = Integer.parseInt(blueTopRaw);
            } catch (NumberFormatException error) {
                throw new IllegalStateException("ares.agent.search.bluePairsTop is not an integer: " + blueTopRaw, error);
            }
            if (configuredBluePairsTop < 2 || configuredBluePairsTop > 4) {
                throw new IllegalStateException("ares.agent.search.bluePairsTop must be 2..4, got " + configuredBluePairsTop);
            }
        }
        double configuredStopExploreP = parseStopExplore(mode, types);
        boolean configuredStopExplore = configuredStopExploreP > 0.0;
        if (!mode.equals("oneply")) {
            if (configuredBluePairs) {
                throw new IllegalStateException("ares.agent.search.bluePairs=true with ares.agent.search=" + mode
                        + ": the search is off, the flag would silently do nothing");
            }
            if (configuredPairsProbe || configuredPairsTop != 2) {
                throw new IllegalStateException("pairsTop/pairsProbe with ares.agent.search=" + mode
                        + ": the search is off, the flag would silently do nothing");
            }
            if (configuredCorpPlayout) {
                throw new IllegalStateException("ares.agent.search.corpPlayout=true with ares.agent.search=" + mode
                        + ": the search is off, the flag would silently do nothing");
            }
            if (!earlyPlayoutExtra.isEmpty()) {
                throw new IllegalStateException("ares.agent.search.playoutExtra=" + earlyPlayoutExtra
                        + " with ares.agent.search=" + mode + ": the search is off, the flag would silently do nothing");
            }
            if (configuredTreeProbe || !earlyTreeTypes.isEmpty()) {
                throw new IllegalStateException("tree/treeProbe=" + earlyTreeTypes + "/" + configuredTreeProbe
                        + " with ares.agent.search=" + mode + ": the search is off, the flag would silently do nothing");
            }
        } else {
            if (!earlyTreeTypes.isEmpty() && !types.containsAll(earlyTreeTypes)) {
                throw new IllegalStateException("ares.agent.search.tree=" + earlyTreeTypes
                        + " has a type not in ares.agent.search.types=" + types + ": it would never reach the tree");
            }
            if (configuredTreeProbe) {
                if (earlyTreeTypes.isEmpty()) {
                    throw new IllegalStateException("ares.agent.search.treeProbe=true with an empty tree: nothing to probe");
                }
                if (!Boolean.parseBoolean(System.getProperty("ares.agent.search.tree.turn", "false"))) {
                    throw new IllegalStateException("ares.agent.search.treeProbe=true requires tree.turn=true: rootSeeds "
                            + "is computed only on the line path");
                }
            }
            if (!earlyTreatPolicy.isEmpty()) {
                String p1 = System.getProperty("ares.agent.models", "").trim().replace('\\', '/');
                String p2 = System.getProperty("ares.agent.models2", "").trim().replace('\\', '/');
                if (!p1.startsWith(earlyTreatPolicy) && !p2.startsWith(earlyTreatPolicy)) {
                    throw new IllegalStateException("treatPolicy=" + earlyTreatPolicy + " matches neither ares.agent.models="
                            + p1 + " nor ares.agent.models2=" + p2 + ": the treatment would silently apply to no seat");
                }
            }
            if (!earlyPlayoutExtra.isEmpty()) {
                if (!types.containsAll(earlyPlayoutExtra)) {
                    throw new IllegalStateException("ares.agent.search.playoutExtra=" + earlyPlayoutExtra
                            + " has a type not in ares.agent.search.types=" + types + ": it would never reach score()");
                }
                for (DecisionType type : earlyPlayoutExtra) {
                    if (type == DecisionType.PICK_CORPORATION || type == DecisionType.BUILD_PAYMENT
                            || type == DecisionType.BUILD_INPUT || type == DecisionType.BLUE_INPUT) {
                        throw new IllegalStateException("ares.agent.search.playoutExtra=" + type
                                + ": that menu has no valid afterstate branch in applyOn; its playout would be invalid "
                                + "(PICK_CORPORATION uses corpPlayout)");
                    }
                }
            }
            if (configuredCorpPlayout) {
                if (!types.contains(DecisionType.PICK_CORPORATION)) {
                    throw new IllegalStateException("ares.agent.search.corpPlayout=true requires PICK_CORPORATION in "
                            + "ares.agent.search.types=" + types + ": the flag would never fire");
                }
            }
            if (configuredBluePairs) {
                String seatGate = System.getProperty("ares.agent.search.seat", "").trim();
                if (earlyTreatPolicy.isEmpty() && seatGate.isEmpty()) {
                    throw new IllegalStateException("ares.agent.search.bluePairs=true requires a seat gate "
                            + "(ares.agent.search.treatPolicy or ares.agent.search.seat): a global blue-pair flag treats "
                            + "both seats and a mirror cell is a symmetric no-op");
                }
                if (!seatGate.isEmpty()) {
                    try {
                        com.terraforming.ares.model.PlayerDifficulty.valueOf(seatGate.toUpperCase(java.util.Locale.ROOT));
                    } catch (IllegalArgumentException error) {
                        throw new IllegalStateException("ares.agent.search.seat=" + seatGate
                                + " is not a PlayerDifficulty: treatedSeat would silently treat no seat");
                    }
                }
                if (!types.contains(DecisionType.PERFORM_BLUE_ACTION)) {
                    throw new IllegalStateException("ares.agent.search.bluePairs=true requires PERFORM_BLUE_ACTION in "
                            + "ares.agent.search.types: the flag would never fire");
                }
                if (!Boolean.parseBoolean(System.getProperty("ares.agent.search.rank", "true"))) {
                    throw new IllegalStateException("ares.agent.search.bluePairs=true requires rank=true (the pair block is "
                            + "inside the rank block)");
                }
                if (parseTypes(System.getProperty("ares.agent.search.fullTypes", "")).contains(DecisionType.PERFORM_BLUE_ACTION)) {
                    throw new IllegalStateException("bluePairs with PERFORM_BLUE_ACTION in fullTypes: the block would be skipped");
                }
                if (parseTypes(System.getProperty("ares.agent.search.policyChoice", "")).contains(DecisionType.PERFORM_BLUE_ACTION)) {
                    throw new IllegalStateException("bluePairs with PERFORM_BLUE_ACTION in policyChoice: the final pick "
                            + "would revert to the policy");
                }
                boolean blueTree = parseTypes(System.getProperty("ares.agent.search.tree", "")).contains(DecisionType.PERFORM_BLUE_ACTION);
                boolean bluePlayout = parseTypes(System.getProperty("ares.agent.search.playout", "")).contains(DecisionType.PERFORM_BLUE_ACTION)
                        || parseTypes(System.getProperty("ares.agent.search.playoutExtra", "")).contains(DecisionType.PERFORM_BLUE_ACTION);
                if (blueTree) {
                    throw new IllegalStateException("bluePairs with tree=PERFORM_BLUE_ACTION: the tree returns before the pairs block");
                }
                if (bluePlayout) {
                    throw new IllegalStateException("bluePairs with playout/playoutExtra=PERFORM_BLUE_ACTION: the playout score "
                            + "scale is not the single-ply V afterstate scale");
                }
                int earlyHorizon;
                try {
                    earlyHorizon = Integer.parseInt(System.getProperty("ares.agent.search.horizon", "0"));
                } catch (NumberFormatException error) {
                    throw new IllegalStateException("ares.agent.search.horizon is not an integer", error);
                }
                if (earlyHorizon > 0) {
                    java.util.Set<DecisionType> earlyHorizonTypes =
                            parseTypes(System.getProperty("ares.agent.search.horizonTypes", ""));
                    if (earlyHorizonTypes.isEmpty() || earlyHorizonTypes.contains(DecisionType.PERFORM_BLUE_ACTION)) {
                        throw new IllegalStateException("bluePairs with horizon>0 applying to PERFORM_BLUE_ACTION: the horizon "
                                + "scale is not the single-ply V afterstate scale");
                    }
                }
                if (Boolean.parseBoolean(System.getProperty("ares.agent.search.shuffle", "false"))) {
                    throw new IllegalStateException("bluePairs with shuffle=true: random single-ply scores are not V values");
                }
                if (!Boolean.parseBoolean(System.getProperty("ares.agent.search.determinize", "false"))) {
                    throw new IllegalStateException("bluePairs requires determinize=true: the draw-sensitive single-ply path "
                            + "and the pair path must share determinized draw handling");
                }
                if (Integer.parseInt(System.getProperty("ares.agent.search.determinizeSamples", "1")) != 1) {
                    throw new IllegalStateException("bluePairs requires determinizeSamples=1 (the pair path reruns one "
                            + "determinized sample on a draw)");
                }
                if (Boolean.parseBoolean(System.getProperty("ares.agent.search.batch", "false"))) {
                    throw new IllegalStateException("bluePairs with batch=true is not supported: use the single-ply path");
                }
            }
        }
        /**
         * Menus where the policy's candidate is kept and the critic only gates the act (with stopMargin).
         * <p>
         * <b>Measured and rejected for the hand menus (18/11): 56.87% against SMART, 3000 games, against the same bundle's
         * 63.93% when the critic ranks those cards.</b> The intuition was that the critic cannot see the hand (its
         * hand-identity block is masked) while the policy can, so the policy should pick. It is the other way round: the
         * critic's summary-based ranking of "which card costs me least" beats the policy's own choice by seven points. Keep
         * this property empty unless a menu is measured to need it, and never enable it for the hand menus.
         */
        this.policyChoiceTypes = parseTypes(System.getProperty("ares.agent.search.policyChoice", ""));
        this.fullTypes = parseTypes(System.getProperty("ares.agent.search.fullTypes", ""));
        int configuredDebug = Integer.parseInt(System.getProperty("ares.agent.search.debug", "0"));
        boolean configuredRank = Boolean.parseBoolean(System.getProperty("ares.agent.search.rank", "true"));
        boolean configuredShuffle = Boolean.parseBoolean(System.getProperty("ares.agent.search.shuffle", "false"));
        boolean configuredSymmetric = Boolean.parseBoolean(System.getProperty("ares.agent.search.symmetric", "false"));
        boolean configuredMustBuild = Boolean.parseBoolean(System.getProperty("ares.agent.search.mustBuild", "false"));
        float configuredStopMargin = Float.parseFloat(System.getProperty("ares.agent.search.stopMargin", "0"));
        boolean configuredPairs = Boolean.parseBoolean(System.getProperty("ares.agent.search.pairs", "false"));
        int configuredHorizon = Integer.parseInt(System.getProperty("ares.agent.search.horizon", "0"));
        int configuredSamples = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.samples", "1")));
        boolean configuredPhasePlayout =
                Boolean.parseBoolean(System.getProperty("ares.agent.search.phasePlayout", "false"));
        boolean configuredJudgeAudit =
                Boolean.parseBoolean(System.getProperty("ares.agent.search.judgeAudit", "false"));
        int configuredJudgeWorlds = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.judgeWorlds", "8")));
        int configuredJudgeMax = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.judgeMax", "200")));
        java.util.Set<DecisionType> configuredJudgeTypes =
                parseTypes(System.getProperty("ares.agent.search.judgeTypes", "PICK_PHASE"));
        // Default 1.0 = audit every decision, the old behaviour; the P0 dump sets a small rate so audits spread
        // across games and rounds instead of filling the global judgeMax cap with the first games' early rounds.
        double configuredJudgeSample =
                Math.max(0.0, Math.min(1.0, Double.parseDouble(System.getProperty("ares.agent.search.judgeSample", "1"))));
        String configuredJudgeDump = System.getProperty("ares.agent.search.judgeDump", "").trim();
        int configuredPlayoutRounds =
                Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.playoutRounds", "1")));
        boolean configuredOpponentPickPolicy =
                "POLICY".equalsIgnoreCase(System.getProperty("ares.agent.search.opponentPick", "UNIFORM").trim());
        float configuredTerminalWindow =
                Math.max(0f, Float.parseFloat(System.getProperty("ares.agent.search.terminalWindow", "0")));
        int configuredTerminalWorlds =
                Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.terminalWorlds", "4")));
        boolean configuredProjectBuilds =
                Boolean.parseBoolean(System.getProperty("ares.agent.search.projectBuilds", "false"));
        boolean configuredHorizonStop =
                Boolean.parseBoolean(System.getProperty("ares.agent.search.horizonStop", "false"));
        float configuredJunkMargin =
                Float.parseFloat(System.getProperty("ares.agent.search.junkMargin", "0"));
        if (!mode.equals("oneply") || (spec.isEmpty() && spec2.isEmpty())) {
            // A search that is asked for but has no critic would silently do nothing: refuse it instead. A search that is
            // simply off is legal (RANDOM/SMART/NETWORK never need it) but must be LOUD, because a deployment whose JVM
            // flags did not arrive is indistinguishable from one that chose the heuristic player - and on 12/12 the
            // Heroku Test player was diagnosed twice as "weak" before anyone noticed the flags were not there at all.
            if (mode.equals("oneply")) {
                throw new IllegalStateException("ares.agent.search=oneply with an empty ares.agent.valueModel and"
                        + " valueModel2: the search would silently do nothing (was the model path set?)");
            }
            System.out.println("[SEARCH] OFF: ares.agent.search=" + mode + ", valueModel=" + spec
                    + " - the served player plays the RAW POLICY with no critic and no lookahead"
                    + (Boolean.parseBoolean(System.getProperty("ares.seed.zero", "false"))
                            ? " (EXPECTED: a --zero seed launch, see the [ZERO] line)"
                            : "; the JVM flags did not reach the process (see Procfile)"));
            this.models = List.of();
            this.models2 = List.of();
            this.phaseModels = List.of();
            this.phaseModels2 = List.of();
            this.mulliganModels = List.of();
            this.mulliganModels2 = List.of();
            this.displayModels = List.of();
            this.leafModels = List.of();
            this.plannerOutcomeModels = List.of();
            this.typeModels = java.util.Map.of();
            this.debug = 0;
            this.rankOnly = true;
            this.shuffle = false;
            this.symmetric = false;
            this.mustBuild = false;
            this.stopMargin = 0f;
            this.stopMargins = new java.util.EnumMap<>(DecisionType.class);
            this.junkGateTypes = EnumSet.noneOf(DecisionType.class);
            this.junkGateExtraTypes = EnumSet.noneOf(DecisionType.class);
            this.junkMargins = new java.util.EnumMap<>(DecisionType.class);
            this.liveCompletion = false;
            this.determinizeAfterstate = false;
            this.fullOpponentObs = false;
            this.samplesExtra = 0;
            this.legacySim = false;
            this.legacyStandardInfra = false;
            this.exactSalePrice = false;
            this.legacyPhaseRng = false;
            this.legacyTerminalNoAwards = false;
            this.terminalContinuation = false;
            this.legacyPairUndeterminized = false;
            this.legacyApplyRng = false;
            this.handCritic = false;
            this.phaseLeafValue = false;
            this.policyTieMargin = 0f;
            this.policyTieTypes = java.util.EnumSet.noneOf(DecisionType.class);
            this.playoutTypes = EnumSet.noneOf(DecisionType.class);
            this.playoutExtraTypes = EnumSet.noneOf(DecisionType.class);
            this.corpPlayout = false;
            this.corpPlayoutRounds = 2;
            this.horizonTypes = EnumSet.noneOf(DecisionType.class);
            this.treeTypes = EnumSet.noneOf(DecisionType.class);
            this.treeBudget = 32;
            this.treeTurn = false;
            this.treeTurnDepth = 4;
            this.treeTurnBreadth = 4;
            this.treeTurnBudget = 32;
            this.treeProbe = false;
        this.treeTurnRound = false;
            this.junkMargin = JUNK_EPSILON;
            this.stopExplore = false;
            this.stopExploreP = 0.0;
            this.opponentWeight = 1f;
            this.opponentWeightStrong = 1f;
            this.phaseBias = java.util.Map.of();
            this.planProbe = false;
            this.pairs = false;
            this.pairsTop = 2;
            this.pairsProbe = false;
            this.bluePairs = false;
            this.bluePairsTop = 2;
            this.horizonTurns = 0;
            this.samples = 1;
            this.phasePlayout = false;
            this.roundPlan = false;
            this.judgeAudit = false;
            this.judgeTypes = java.util.EnumSet.noneOf(DecisionType.class);
            this.judgeOpponent = null;
            this.judgeWorlds = 1;
            this.judgeMax = 1;
            this.judgeSample = 0.0;
            this.playoutRounds = 1;
            this.opponentPickPolicy = false;
            this.terminalWindow = 0f;
            this.terminalWorlds = 1;
            this.projectBuilds = false;
            this.horizonStop = false;
            return;
        }
        this.debug = configuredDebug;
        this.rankOnly = configuredRank;
        this.shuffle = configuredShuffle;
        this.symmetric = configuredSymmetric;
        this.mustBuild = configuredMustBuild;
        this.stopMargin = Math.max(0f, configuredStopMargin);
        this.stopMargins = parseMargins(System.getProperty("ares.agent.search.stopMargins", ""));
        this.junkGateTypes = parseTypes(System.getProperty("ares.agent.search.junkGate", ""));
        this.junkGateExtraTypes = parseTypes(System.getProperty("ares.agent.search.junkGateExtra", ""));
        this.junkMargins = parseMargins(System.getProperty("ares.agent.search.junkMargins", ""));
        this.liveCompletion = configuredLiveCompletion;
        this.determinizeAfterstate = Boolean.parseBoolean(System.getProperty("ares.agent.search.determinize", "false"));
        this.fullOpponentObs = configuredFullOpponentObs;
        this.samplesExtra = Math.max(0, Integer.parseInt(System.getProperty("ares.agent.search.samplesExtra", "0")));
        this.legacySim = configuredLegacySim;
        this.legacyStandardInfra = configuredLegacyStandardInfra;
        this.exactSalePrice = configuredExactSalePrice;
        this.legacyPhaseRng = configuredLegacyPhaseRng;
        this.legacyTerminalNoAwards = configuredLegacyTerminalNoAwards;
        this.terminalContinuation = configuredTerminalContinuation;
        this.legacyPairUndeterminized = configuredLegacyPairUndeterminized;
        this.legacyApplyRng = configuredLegacyApplyRng;
        this.handCritic = configuredHandCritic;
        this.phaseLeafValue = configuredPhaseLeafValue;
        this.policyTieMargin = configuredPolicyTieMargin;
        this.policyTieTypes = configuredPolicyTieTypes;
        this.playoutTypes = parseTypes(System.getProperty("ares.agent.search.playout", ""));
        this.playoutExtraTypes = earlyPlayoutExtra;
        this.corpPlayout = configuredCorpPlayout;
        this.corpPlayoutRounds = configuredCorpPlayoutRounds;
        this.treeProbe = configuredTreeProbe;
        this.horizonTypes = parseTypes(System.getProperty("ares.agent.search.horizonTypes", ""));
        this.treeTypes = parseTypes(System.getProperty("ares.agent.search.tree", ""));
        this.treeBudget = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.tree.budget", "32")));
        this.treeTurn = Boolean.parseBoolean(System.getProperty("ares.agent.search.tree.turn", "false"));
        this.treeTurnDepth = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.tree.depth", "4")));
        this.treeTurnBreadth = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.tree.breadth", "4")));
        this.treeTurnBudget = Math.max(1, Integer.parseInt(System.getProperty("ares.agent.search.tree.iterations", "32")));
        this.treeTurnRound = Boolean.parseBoolean(System.getProperty("ares.agent.search.tree.round", "false"));
        this.junkMargin = configuredJunkMargin;
        this.opponentWeight = Float.parseFloat(System.getProperty("ares.agent.search.opponentWeight", "1"));
        String opponentWeight2Raw = System.getProperty("ares.agent.search.opponentWeight2", "").trim();
        this.opponentWeightStrong = opponentWeight2Raw.isEmpty() ? opponentWeight : Float.parseFloat(opponentWeight2Raw);
        this.phaseBias = parsePhaseBias(System.getProperty("ares.agent.search.phaseBias", ""));
        this.planProbe = Boolean.parseBoolean(System.getProperty("ares.agent.search.planProbe", "false"));
        this.pairs = configuredPairs;
        this.pairsTop = configuredPairsTop;
        this.pairsProbe = configuredPairsProbe;
        this.bluePairs = configuredBluePairs;
        this.bluePairsTop = configuredBluePairsTop;
        this.stopExplore = configuredStopExplore;
        this.stopExploreP = configuredStopExploreP;
        this.horizonTurns = Math.max(0, configuredHorizon);
        this.samples = configuredSamples;
        this.phasePlayout = configuredPhasePlayout;
        this.roundPlan = Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlan", "false"));
        if (roundPlan) {
            System.out.println("[SEARCH] roundPlan=true (treated-seat phase1 BUILD_CARD cross-phase planner prototype)");
        }
        this.judgeAudit = configuredJudgeAudit;
        this.judgeTypes = configuredJudgeTypes;
        String judgeOpponentName = System.getProperty("ares.agent.search.judgeOpponent", "").trim();
        this.judgeOpponent = judgeOpponentName.isEmpty() ? null
                : com.terraforming.ares.model.PlayerDifficulty.valueOf(judgeOpponentName.toUpperCase(java.util.Locale.ROOT));
        this.judgeWorlds = configuredJudgeWorlds;
        this.judgeMax = configuredJudgeMax;
        this.judgeSample = configuredJudgeSample;
        this.playoutRounds = configuredPlayoutRounds;
        this.opponentPickPolicy = configuredOpponentPickPolicy;
        this.terminalWindow = configuredTerminalWindow;
        this.terminalWorlds = configuredTerminalWorlds;
        if (configuredOpponentPickPolicy
                && !neuralPolicy.hasModel(DecisionType.PICK_PHASE)
                && !neuralPolicy.hasStrongModel(DecisionType.PICK_PHASE)) {
            throw new IllegalStateException("opponentPick=POLICY with no PICK_PHASE policy loaded: the opponent's pick "
                    + "would silently fall back to UNIFORM (the no-op rule)");
        }
        if (configuredPlayoutRounds > 1 && (!configuredJudgeAudit || configuredJudgeDump.isEmpty())) {
            throw new IllegalStateException("ares.agent.search.playoutRounds>1 is an audit-only N1 diagnostic: set "
                    + "judgeAudit=true and judgeDump=PATH, or the 2-round scores are computed nowhere");
        }
        if (!configuredJudgeDump.isEmpty()) {
            // A dump flag that can only produce an empty file is a silent no-op: refuse it at startup.
            if (!configuredJudgeAudit) {
                throw new IllegalStateException("ares.agent.search.judgeDump is set but judgeAudit=false: the dump "
                        + "would be empty (the audit is the only producer of the rows)");
            }
            if (configuredJudgeSample <= 0.0) {
                throw new IllegalStateException("ares.agent.search.judgeDump is set but judgeSample=0: the dump would "
                        + "be empty (no decision would be audited)");
            }
            JudgeDump.open(configuredJudgeDump);
        }
        this.projectBuilds = configuredProjectBuilds;
        this.horizonStop = configuredHorizonStop;
        this.models = loadNets(spec);
        this.models2 = spec2.isEmpty() ? List.of() : loadNets(spec2);
        String leafSpec = System.getProperty("ares.agent.valueModel.leaf", "").trim();
        this.leafModels = leafSpec.isEmpty() ? List.of() : loadNets(leafSpec);
        String plannerOutcomeSpec = System.getProperty("ares.agent.plannerOutcomeModel", "").trim();
        this.plannerOutcomeModels = plannerOutcomeSpec.isEmpty() ? List.of() : loadNets(plannerOutcomeSpec);
        if (!plannerOutcomeModels.isEmpty()) {
            System.out.println("[SEARCH] planner outcome critic: " + plannerOutcomeSpec + " ("
                    + plannerOutcomeModels.size() + " net(s), target=" + criticTarget(plannerOutcomeModels) + ")");
        }
        if (Boolean.parseBoolean(System.getProperty("ares.fullround.outcomeLeaf", "false"))
                && plannerOutcomeModels.isEmpty()) {
            throw new IllegalStateException("ares.fullround.outcomeLeaf=true requires ares.agent.plannerOutcomeModel=DIR");
        }
        if (!leafModels.isEmpty()) {
            System.out.println("[SEARCH] leaf critic: " + leafSpec + " (" + leafModels.size()
                    + " net(s), scored as V(mine) - V(theirs) on the determinised hands)");
        }
        String displaySpec = System.getProperty("ares.agent.valueModel.display", "").trim();
        this.displayModels = displaySpec.isEmpty() ? List.of() : loadNets(displaySpec);
        if (!displayModels.isEmpty()) {
            // Say it out loud: a display critic that silently failed to load would show the play trio's number under a
            // different label, which is the class of no-op this project pays for repeatedly (L410/L412/L416).
            System.out.println("[SEARCH] display critic: " + displaySpec + " (" + displayModels.size() + " net(s), a="
                    + displayProbabilityA + " b=" + displayProbabilityB + ")");
        }
        String phaseSpec = System.getProperty("ares.agent.valueModel.phase", "").trim();
        this.phaseModels = phaseSpec.isEmpty() ? List.of() : loadNets(phaseSpec);
        String phaseSpec2 = System.getProperty("ares.agent.valueModel.phase2", "").trim();
        this.phaseModels2 = phaseSpec2.isEmpty() ? List.of() : loadNets(phaseSpec2);
        String mulliganSpec = System.getProperty("ares.agent.valueModel.mulligan", "").trim();
        this.mulliganModels = mulliganSpec.isEmpty() ? List.of() : loadNets(mulliganSpec);
        String mulliganSpec2 = System.getProperty("ares.agent.valueModel.mulligan2", "").trim();
        this.mulliganModels2 = mulliganSpec2.isEmpty() ? List.of() : loadNets(mulliganSpec2);
        /**
         * {@code -Dares.agent.valueModel.types=STANDARD_ACTION:DIR|DIR,BLUE_INPUT:DIR}: a critic per decision type, the
         * generalisation of the phase and mulligan properties.
         * <p>
         * Why (measured 26/11): the search restricted to the card menus (BUILD_CARD, DRAFT_CARDS, PICK_PHASE) scored 33.3%
         * against NETWORK where the full thirteen-type triple scored 45.8 - the ten money/input menus carry +12.5 of the
         * search's +14.9. Those menus are exactly where a critic trained on the whole game may be least calibrated, and
         * the phase critic already showed that a dedicated net can take a menu over.
         */
        this.typeModels = parseTypeNets(System.getProperty("ares.agent.valueModel.types", "").trim());
        if (models.isEmpty() && models2.isEmpty()) {
            throw new IllegalStateException("ares.agent.valueModel has no directory: " + spec);
        }
        // A flag that cannot do anything must not be accepted silently (L279: the depth-2 line was credited with a win
        // while `tree.turn` returned -1 every decision). These combinations were reachable and silently ignored: the tree
        // returns before the rank/pairs/junk block, pairs and the junk gate live inside that block, and a tree menu never
        // plays out. Refuse them at startup instead of measuring a config that is not playing what it says.
        java.util.List<String> dead = new java.util.ArrayList<>();
        if (configuredPairs && !configuredRank) {
            dead.add("pairs=true with rank=false (pairs are scored inside the rank block)");
        }
        java.util.Set<DecisionType> configuredGateExtra =
                parseTypes(System.getProperty("ares.agent.search.junkGateExtra", ""));
        java.util.Map<DecisionType, Float> configuredJunkMargins =
                parseMargins(System.getProperty("ares.agent.search.junkMargins", ""));
        for (DecisionType type : configuredJunkMargins.keySet()) {
            if (!configuredJunkMargins.isEmpty() && !junkGateTypes.contains(type)
                    && !configuredGateExtra.contains(type)) {
                dead.add("junkMargins=" + type + " but the gate does not govern that menu (junkGate + junkGateExtra)");
            }
        }
        if (!configuredRank && (!junkGateTypes.isEmpty() || !configuredGateExtra.isEmpty())) {
            dead.add("junkGate=" + junkGateTypes + " junkGateExtra=" + configuredGateExtra
                    + " with rank=false (the gate is decided inside the rank block)");
        }
        if (configuredPairs && treeTypes.contains(DecisionType.BUILD_CARD)) {
            dead.add("pairs=true with tree=BUILD_CARD (the tree returns before the pairs block)");
        }
        if (configuredPairs && configuredProjectBuilds) {
            dead.add("pairs=true with projectBuilds=true (the pair block is skipped by !projectBuilds: the flag would be a no-op)");
        }
        if (configuredHorizon > 0 && !java.util.Collections.disjoint(treeTypes, horizonTypes)) {
            dead.add("tree and horizonTypes overlap: " + intersection(treeTypes, horizonTypes)
                    + " (the tree decides the menu, the horizon is never read)");
        }
        if (!java.util.Collections.disjoint(treeTypes, playoutTypes)) {
            dead.add("tree and playout overlap: " + intersection(treeTypes, playoutTypes)
                    + " (the tree's leaf is score(), never the playout)");
        }
        if (!java.util.Collections.disjoint(treeTypes, playoutExtraTypes)) {
            dead.add("tree and playoutExtra overlap: " + intersection(treeTypes, playoutExtraTypes)
                    + " (the tree's leaf is score(), never the playout)");
        }
        if (treeTypes.contains(DecisionType.PICK_CORPORATION)) {
            dead.add("tree=PICK_CORPORATION is a silent no-op: chooseCorporation never calls search()/the tree");
        }
        if (playoutTypes.contains(DecisionType.PICK_CORPORATION)
                || playoutExtraTypes.contains(DecisionType.PICK_CORPORATION)) {
            dead.add("playout/playoutExtra on PICK_CORPORATION is a silent no-op outside corpPlayout: chooseCorporation "
                    + "has its own leaf; use ares.agent.search.corpPlayout=true");
        }
        if (!java.util.Collections.disjoint(treeTypes, policyChoiceTypes)) {
            dead.add("tree and policyChoice overlap: " + intersection(treeTypes, policyChoiceTypes)
                    + " (the tree returns before policyChoice is applied)");
        }
        // THE TWO SILENT NO-OPS THE DEPTH PILOT EXPOSED (12/12, L701): the pilot "measured a depth-2 line" with tree.turn=false,
        // where depth and breadth are read only under tree.turn=true and never used - the flat PUCT was what ran. And
        // tree=PICK_PHASE returns before the rank block, so phasePlayout=true is silently discarded: the treatment would be
        // the deployed player MINUS its best phase estimator (+5.9, the only winning deepening). Both must refuse at startup.
        if (!treeTurn && !treeTypes.isEmpty()
                && (System.getProperty("ares.agent.search.tree.depth") != null
                    || System.getProperty("ares.agent.search.tree.breadth") != null
                    || System.getProperty("ares.agent.search.tree.iterations") != null)) {
            dead.add("tree.depth/tree.breadth/tree.iterations with tree.turn=false: they are read only under tree.turn=true "
                    + "(they feed treeTurnChoice) and the flat PUCT runs instead - the config would be measured as a line");
        }
        if (configuredTerminalWindow > 0f && !treeTypes.isEmpty()) {
            dead.add("terminalWindow with tree=" + treeTypes + ": the tree returns before the score branch where the "
                    + "terminal read lives, so the window would silently do nothing");
        }
        if (treeTypes.contains(DecisionType.PICK_PHASE) && configuredPhasePlayout) {
            dead.add("tree=PICK_PHASE with phasePlayout=true: the tree returns before the rank block where the playout lives, "
                    + "so the phase playout would be silently dropped - declare phasePlayout=false as the treatment");
        }
        if (configuredPhaseMatrix && treeTypes.contains(DecisionType.PICK_PHASE)) {
            dead.add("phaseMatrix=true with tree=PICK_PHASE: the tree returns before the phase-matrix branch");
        }
        if (configuredPhaseMatrix && policyChoiceTypes.contains(DecisionType.PICK_PHASE)) {
            dead.add("phaseMatrix=true with PICK_PHASE in policyChoice: the treatment would be reverted to the policy");
        }
        if (samplesExtra > 0 && !phasePlayout && playoutTypes.isEmpty() && playoutExtraTypes.isEmpty()
                && !corpPlayout && horizonTurns <= 0) {
            dead.add("ares.agent.search.samplesExtra=" + samplesExtra + " would do nothing: no playout, playoutExtra, "
                    + "phasePlayout, corpPlayout or horizon is enabled");
        }
        if (legacyPhaseRng && !types.contains(DecisionType.PICK_PHASE)
                && !strongTypes.contains(DecisionType.PICK_PHASE)) {
            dead.add("ares.agent.search.legacyPhaseRng=true requires PICK_PHASE in ares.agent.search.types or types2: "
                    + "the diagnostic has no phase-setup path to intercept");
        }
        if (legacyStandardInfra && !types.contains(DecisionType.STANDARD_ACTION)
                && !strongTypes.contains(DecisionType.STANDARD_ACTION)) {
            dead.add("ares.agent.search.legacyStandardInfra=true requires STANDARD_ACTION in ares.agent.search.types "
                    + "or types2: the diagnostic has no standard-action menu to intercept");
        }
        if (exactSalePrice && !types.contains(DecisionType.SELL_CARDS)
                && !types.contains(DecisionType.SELL_CARDS_LAST_ROUND)
                && !strongTypes.contains(DecisionType.SELL_CARDS)
                && !strongTypes.contains(DecisionType.SELL_CARDS_LAST_ROUND)) {
            dead.add("ares.agent.search.exactSalePrice=true requires SELL_CARDS or SELL_CARDS_LAST_ROUND in "
                    + "ares.agent.search.types or types2: there is no sell menu to price");
        }
        if (handCritic) {
            List<MlpValueModel> anyMulligan = mulliganModels.isEmpty() ? mulliganModels2 : mulliganModels;
            if (anyMulligan.isEmpty()) {
                dead.add("ares.agent.search.handCritic=true requires a loaded mulligan critic (valueModel.mulligan) to transfer");
            }
            boolean anyHandType = false;
            for (DecisionType t : DecisionType.values()) {
                if (handMenuType(t) && (types.contains(t) || strongTypes.contains(t))) {
                    anyHandType = true;
                    break;
                }
            }
            if (!anyHandType) {
                dead.add("ares.agent.search.handCritic=true requires a hand menu type in ares.agent.search.types/strongTypes");
            }
        }
        if (legacyApplyRng && !determinizeAfterstate) {
            dead.add("ares.agent.search.legacyApplyRng=true requires determinize=true: there is no pinned candidate "
                    + "application RNG to bypass without it");
        }
        if (legacyPairUndeterminized) {
            if (!configuredPairs) {
                dead.add("ares.agent.search.legacyPairUndeterminized=true requires pairs=true: there is no pair path to bypass");
            }
            if (!determinizeAfterstate) {
                dead.add("ares.agent.search.legacyPairUndeterminized=true requires determinize=true");
            }
            if (configuredFullOpponentObs) {
                dead.add("ares.agent.search.legacyPairUndeterminized=true with fullOpponentObs=true: full opponent observation requires a determinized pair world");
            }
        }
        if (legacySim && !determinizeAfterstate) {
            dead.add("ares.agent.search.legacySim=true requires ares.agent.search.determinize=true: there is no corrected "
                    + "inner determinization/mulligan replacement path to bypass without it");
        }
        if (fullOpponentObs) {
            if (!symmetric) {
                dead.add("ares.agent.search.fullOpponentObs=true requires ares.agent.search.symmetric=true");
            }
            if (!determinizeAfterstate) {
                dead.add("ares.agent.search.fullOpponentObs=true requires ares.agent.search.determinize=true: "
                        + "full opponent observation must come from a determinized world, never true hidden cards");
            }
            if (innerParity) {
                dead.add("ares.agent.search.fullOpponentObs=true with innerParity=true: live inner menus score "
                        + "un-determinized copies, so the opponent observation would leak true hidden cards");
            }
            if (configuredPhaseMatrix) {
                dead.add("ares.agent.search.fullOpponentObs=true with phaseMatrix: its payoff copy is not determinized");
            }
            if (configuredBluePairs) {
                dead.add("ares.agent.search.fullOpponentObs=true with bluePairs=true: the pair path is un-determinized");
            }
            if (!treeTypes.isEmpty()) {
                dead.add("ares.agent.search.fullOpponentObs=true with tree=" + treeTypes
                        + ": tree copies are not guaranteed determinized");
            }
        }
        if (!dead.isEmpty()) {
            throw new IllegalStateException("silent no-op configuration: " + String.join("; ", dead)
                    + ". Remove the flag or make the mechanism reachable; do not run it and credit it with a result.");
        }
        log.info("one-ply search: value model {}, types {}, observation hash {}",
                spec, types, (models.isEmpty() ? models2 : models).get(0).observationHash());
        if (!treatSeat.isEmpty()) {
            System.out.println("[SEARCH] treatments apply to seat " + treatSeat + " only");
        }
        if (!treatPolicy.isEmpty()) {
            System.out.println("[SEARCH] treatments apply to the policy under " + treatPolicy + " only");
        }
        if (innerParity) {
            System.out.println("[SEARCH] innerParity=true: inner menus use valueAt (symmetric when configured) on treated seat");
        }
        if (liveCompletion) {
            System.out.println("[SEARCH] liveCompletion=true: BUILD_CARD/PERFORM_BLUE_ACTION afterstates use the live "
                    + "value-ranked input/payment completion on the treated seat");
        }
        if (legacySim) {
            System.out.println("[SEARCH] legacySim=true: pre-L950/L951 simulation behavior on treated seat");
        }
        if (legacyStandardInfra) {
            System.out.println("[SEARCH] legacyStandardInfra=true: pre-L953 unscored infrastructure kinds on treated seat");
        }
        if (exactSalePrice) {
            System.out.println("[SEARCH] exactSalePrice=true: engine SpecialEffectsService.getCardPrice payout in SELL afterstate on treated seat");
        }
        if (legacyPhaseRng) {
            System.out.println("[SEARCH] legacyPhaseRng=true: unpinned phase-setup RNG on treated seat");
        }
        if (legacyTerminalNoAwards) {
            System.out.println("[SEARCH] legacyTerminalNoAwards=true: terminal candidate scoring skips award assignment on treated seat");
        }
        if (terminalContinuation) {
            System.out.println("[SEARCH] terminalContinuation=true: terminal candidates simulated to GAME_END on treated seat");
        }
        if (legacyPairUndeterminized) {
            System.out.println("[SEARCH] legacyPairUndeterminized=true: pair scoring skips Determinizer on treated seat");
        }
        if (legacyApplyRng) {
            System.out.println("[SEARCH] legacyApplyRng=true: candidate application RNG unpinned on treated seat");
        }
        if (handCritic) {
            System.out.println("[SEARCH] handCritic=true: hand menus use the unmasked mulligan critic on treated seat");
        }
        if (phaseLeafValue) {
            System.out.println("[SEARCH] phaseLeafValue=true: PICK_PHASE leaves use value trio instead of phase critic on treated seat");
        }
        if (policyTieMargin > 0f) {
            System.out.println("[SEARCH] policyTieMargin=" + policyTieMargin + ": policy breaks near-tie value rankings on treated seat"
                    + (policyTieTypes.isEmpty() ? "" : " types=" + policyTieTypes));
        }
        if (samplesExtra > 0) {
            System.out.println("[SEARCH] samplesExtra=" + samplesExtra + ": extra determinized playout samples on treated seat");
        }
        if (fullOpponentObs) {
            System.out.println("[SEARCH] fullOpponentObs=true: symmetric candidate/leaf opponent value uses the "
                    + "determinized full observation (sampled hand summary) on the treated seat");
        }
        if (collectIncomeValue) {
            System.out.println("[SEARCH] collectIncome=value: phase-4 double-produce menu uses value search on treated seat");
        }
        if (freeBlueValue) {
            System.out.println("[SEARCH] freeBlue=value: competing guaranteed-free blue actions ranked by value on treated seat");
        }
        if (freeBlueAll) {
            System.out.println("[SEARCH] freeBlue=all: every free unactivated blue card is auto-pressed on treated seat");
        }
        if (phaseMatrix) {
            System.out.println("[SEARCH] phaseMatrix=" + (phaseMatrixRound ? "round" : "setup")
                    + ": PICK_PHASE uses max-min payoff over legal own x opponent phases on treated seat");
        }
        if (!PLAYOUT_OPPONENT.isEmpty()) {
            // Review 22: the property names a PlayerDifficulty whose bricks come from the SECOND model set. With an empty
            // `models2` the "frozen self" would play as a fallback engine and every cell reading it would be a lie.
            if (System.getProperty("ares.agent.models2", "").trim().isEmpty()) {
                dead.add("playoutOpponent=" + PLAYOUT_OPPONENT + " with an empty ares.agent.models2 (the opponent's bricks "
                        + "come from the second model set; without it the rollout plays a fallback, not the named self)");
            }
            System.out.println("[SEARCH] playout opponent: " + PLAYOUT_OPPONENT
                    + " (the other seat in every rollout is that player, not our clone)");
        }
        System.out.println("[SEARCH] tree " + treeTypes + " turn=" + treeTurn + " depth=" + treeTurnDepth
                + " breadth=" + treeTurnBreadth + " iterations=" + treeTurnBudget + " flatBudget=" + treeBudget);
        if (corpPlayout) {
            System.out.println("[SEARCH] corp playout rounds=" + corpPlayoutRounds
                    + (corpPlayoutRounds == 1 ? " (setup leaf: first PICK_PHASE after corporation pick, zero phases)"
                    : " (one full round played from the corporation pick)"));
        }
        if (pairs && (pairsTop != 2 || pairsProbe)) {
            System.out.println("[SEARCH] pairs top=" + pairsTop + " (treated seat only; other seat K=2)");
        }
        if (bluePairs) {
            System.out.println("[SEARCH] blue pairs top=" + bluePairsTop
                    + " (treated seat only; other seat single-ply)");
        }
        java.util.Set<DecisionType> effectivePlayout = java.util.EnumSet.noneOf(DecisionType.class);
        effectivePlayout.addAll(playoutTypes);
        effectivePlayout.addAll(playoutExtraTypes);
        System.out.println("[SEARCH] playout " + effectivePlayout
                + (playoutExtraTypes.isEmpty() ? "" : " (extra " + playoutExtraTypes + ")")
                + ", horizon types " + horizonTypes
                + " x" + horizonTurns + ", junk margin " + junkMargin);
        System.out.println("[SEARCH] junk gate " + junkGateTypes + ", policy choice " + policyChoiceTypes
                + ", stop margins " + stopMargins + ", symmetric " + symmetric + ", rankOnly " + rankOnly);
        // The per-seat critics are the ones a bundle cell must give each side its own: say what is loaded, so a cell's log
        // answers "whose phase/mulligan judged this" without reading the command (critic 01/12, B-10).
        System.out.println("[SEARCH] critics: value2=" + (models2.isEmpty() ? "-" : spec2)
                + " phase2=" + (phaseModels2.isEmpty() ? "-" : System.getProperty("ares.agent.valueModel.phase2", "").trim())
                + " mulligan2=" + (mulliganModels2.isEmpty() ? "-" : System.getProperty("ares.agent.valueModel.mulligan2", "").trim()));
        System.out.println("[SEARCH] one-ply on " + types
                + (types.equals(strongTypes) ? "" : " (strong seat types " + strongTypes + ")")
                + ", value model " + spec
                + (phaseModels.isEmpty() ? "" : " (phase pick: "
                   + System.getProperty("ares.agent.valueModel.phase", "").trim() + ")")
                + (typeModels.isEmpty() ? "" : " (dedicated: " + typeModels.keySet() + ")")
                + " (" + (models.isEmpty() ? models2 : models).size() + " net(s), obs "
                + (models.isEmpty() ? models2 : models).get(0).obsSize()
                + ", hash " + (models.isEmpty() ? models2 : models).get(0).observationHash()
                + ", rank=" + rankOnly + ", symmetric=" + symmetric + ", mustBuild=" + mustBuild + ", pairs=" + pairs
                + ", horizon=" + horizonTurns + " gen, samples=" + samples
                + (phasePlayout ? ", phase pick by a round playout" : "") + ")");
        if (stopExplore) {
            System.out.println(String.format(Locale.ROOT,
                    "[SEARCH] explore stop BUILD_CARD p=%.3f (generator-only; counts STOP on card-offering menus)",
                    stopExploreP));
        }
        System.out.println("[SEARCH] outcomeUtility=" + (outcomeLogitUtility ? "logit" : "probability"));
        validateCriticTargets();
        warnOnHashMismatch();
        Runtime.getRuntime().addShutdownHook(new Thread(this::report, "one-ply-report"));
    }

    /**
     * Refuses a critic configuration whose units are undefined or mixed inside one ensemble (audit L903/L904): every
     * loaded ensemble must carry one target, search supports `margin` and `outcome` only, `outcome` needs symmetric
     * probability units, and a shared leaf critic must match the target of every ensemble it replaces at a leaf.
     */
    private void validateCriticTargets() {
        java.util.Map<String, String> targets = new java.util.LinkedHashMap<>();
        collectTarget(targets, "value", models);
        collectTarget(targets, "value2", models2);
        collectTarget(targets, "phase", phaseModels);
        collectTarget(targets, "phase2", phaseModels2);
        collectTarget(targets, "mulligan", mulliganModels);
        collectTarget(targets, "mulligan2", mulliganModels2);
        for (java.util.Map.Entry<DecisionType, List<MlpValueModel>> entry : typeModels.entrySet()) {
            collectTarget(targets, "type:" + entry.getKey(), entry.getValue());
        }
        if (!leafModels.isEmpty()) {
            String leafTarget = criticTarget(leafModels);
            for (java.util.Map.Entry<String, String> entry : targets.entrySet()) {
                if (!leafTarget.equals(entry.getValue())) {
                    throw new IllegalStateException("leaf critic target '" + leafTarget + "' differs from " + entry.getKey()
                            + " target '" + entry.getValue() + "': playout leaves would mix units");
                }
            }
            targets.put("leaf", leafTarget);
        }
        if (targets.containsValue("outcome") && !symmetric) {
            throw new IllegalStateException("an outcome-target critic requires ares.agent.search.symmetric=true: raw "
                    + "logit units have no finite terminal utility");
        }
        if (!targets.isEmpty()) {
            System.out.println("[SEARCH] critic targets: " + targets);
        }
    }

    private static void collectTarget(java.util.Map<String, String> targets, String label,
                                      List<MlpValueModel> nets) {
        if (nets == null || nets.isEmpty()) {
            return;
        }
        targets.put(label, criticTarget(nets));
    }

    /**
     * Print a warning when the loaded critics were trained on DIFFERENT observation layouts.
     * <p>
     * Why (05/12, L498): the champion's mulligan critic carries hash {@code bc449b70} while every other brick carries
     * {@code 99e231bd}, at the same 1 256 columns - so `loadNets` accepted it, the player made its mulligan decisions with a
     * model reading partly shifted features for weeks, and nothing said so. Its predictions agree with current-layout critics
     * at only 0.44-0.53 while they agree with each other at 0.60-0.85. This does not refuse the configuration (a bundle built
     * before a layout change would stop working); it makes the mismatch impossible to miss.
     */
    private void warnOnHashMismatch() {
        java.util.Map<String, java.util.List<String>> byHash = new java.util.LinkedHashMap<>();
        collectHashes(byHash, "value", models);
        collectHashes(byHash, "value2", models2);
        collectHashes(byHash, "phase", phaseModels);
        collectHashes(byHash, "phase2", phaseModels2);
        collectHashes(byHash, "mulligan", mulliganModels);
        collectHashes(byHash, "mulligan2", mulliganModels2);
        for (java.util.Map.Entry<DecisionType, java.util.List<MlpValueModel>> entry : typeModels.entrySet()) {
            collectHashes(byHash, "type:" + entry.getKey(), entry.getValue());
        }
        if (byHash.size() > 1) {
            System.out.println("[WARN] critics were trained on DIFFERENT observation layouts: " + byHash
                    + " - a brick whose hash is not the majority one reads shifted columns; re-export it on the current "
                    + "encoder before trusting its decisions (L498).");
        }
    }

    private static void collectHashes(java.util.Map<String, java.util.List<String>> byHash, String label,
                                      java.util.List<MlpValueModel> nets) {
        for (MlpValueModel net : nets) {
            byHash.computeIfAbsent(net.observationHash(), key -> new java.util.ArrayList<>()).add(label);
        }
    }

    /**
     * {@code -Dares.agent.search.seed=N}: derive every stochastic choice of a decision from the SEED and the decision's
     * own state (turn, seat, type, observation, candidates) instead of a sequential thread RNG. Two counterfactual arms
     * that reach the SAME decision then run the SAME continuation; arms that reached different states legitimately
     * differ. Without it, "the same candidate in both arms gives 0" is not true and the noise floor is inflated (29/11
     * review, METHOD 26). Off by default: 0 keeps the old behaviour.
     */
    private static final java.util.concurrent.atomic.AtomicLong PREFERENCE_HITS =
            new java.util.concurrent.atomic.AtomicLong();

    private static final long SEARCH_SEED = Long.parseLong(System.getProperty("ares.agent.search.seed", "0"));

    /** Namespaces the decision seed: the search's allocation stream and a counterfactual tool's evaluation stream. */
    private static final long SEED_SALT_SEARCH = 0x9E3779B97F4A7C15L;
    public static final long SEED_SALT_EVAL = 0xD1B54A32D192ED03L;

    /**
     * Namespaces the playout stream. A round playout is scoped with this seed so both counterfactual arms see the same
     * continuation randomness: without it the same state and seed still differ, and the same-action control is noise
     * (METHOD 26, 29/11 review).
     */
    private static final long PLAYOUT_SALT = 0x7F4A7C159E3779B9L;
    /** Namespaces the deterministic phase-setup stream (dummy hand shuffle etc.) shared by all candidates of a pick. */
    private static final long PHASE_SETUP_SALT = 0x5EEDD0B1C0FFEE11L;
    /** Namespaces candidate-application randomization (helper choices, deck refill, card random effects). */
    private static final long APPLY_RNG_SALT = 0xA9911C0DE5EED11L;

    /** The seed the tree's allocation used for this decision; a paired evaluation must stay outside `[seed, seed + budget)`. */
    public static long allocationSeed(MarsGame game, Player player, Decision decision) {
        if (SEARCH_SEED == 0) {
            throw new IllegalStateException("set -Dares.agent.search.seed: without it the allocation worlds are not "
                    + "reproducible and an evaluation cannot be shown disjoint from them");
        }
        return decisionSeed(SEARCH_SEED, SEED_SALT_SEARCH, game, player, decision);
    }

    public static long evaluationSeed(long base, long salt, MarsGame game, Player player, Decision decision) {
        return decisionSeed(base, salt, game, player, decision);
    }

    static long decisionSeed(long base, long salt, MarsGame game, Player player, Decision decision) {
        long h = base ^ salt;
        h = h * 31 + (game == null ? 0 : game.getTurns());
        h = h * 31 + (player == null || player.getUuid() == null ? 0 : player.getUuid().hashCode());
        h = h * 31 + decision.type().ordinal();
        h = h * 31 + java.util.Arrays.hashCode(decision.observation());
        for (Candidate candidate : decision.candidates()) {
            h = h * 31 + candidate.id();
        }
        return h;
    }

    private long nextSeed(MarsGame game, Player player, Decision decision) {
        return SEARCH_SEED == 0
                ? ScopedRandom.nextLong()
                : decisionSeed(SEARCH_SEED, SEED_SALT_SEARCH, game, player, decision);
    }

    /** One hidden-world sample per live inner ranking menu, shared across all candidates of that menu. */
    private long innerMenuSeed(MarsGame game, Player player, DecisionType type, int extra) {
        if (SEARCH_SEED == 0) {
            return ScopedRandom.nextLong();
        }
        long h = SEARCH_SEED ^ SEED_SALT_SEARCH;
        h = h * 31 + (game == null ? 0 : game.getTurns());
        h = h * 31 + (player == null || player.getUuid() == null ? 0 : player.getUuid().hashCode());
        h = h * 31 + (type == null ? 0 : type.ordinal());
        h = h * 31 + extra;
        return h == 0L ? 1L : h;
    }

    boolean phaseLeafValueApplies(Player player) {
        return phaseLeafValue && treatedSeat(player);
    }

    private static boolean handMenuType(DecisionType type) {
        return type == DecisionType.DRAFT_CARDS || type == DecisionType.DISCARD_CARDS
                || type == DecisionType.SELL_CARDS || type == DecisionType.SELL_CARDS_LAST_ROUND;
    }

    int policyTieBreak(Player player, DecisionType type, List<Candidate> options, float[] scores, int bestCard,
                       int policy, int stopId) {
        if (policyTieMargin <= 0f || !treatedSeat(player) || (!policyTieTypes.isEmpty() && !policyTieTypes.contains(type))
                || bestCard < 0 || policy < 0
                || policy >= options.size() || policy == bestCard || options.get(policy).id() == stopId
                || !Float.isFinite(scores[bestCard])) {
            return bestCard;
        }
        float gap = scores[bestCard] - scores[policy];
        if (!Float.isFinite(gap) || gap > policyTieMargin) {
            return bestCard;
        }
        long n = policyTieHits.incrementAndGet();
        policyTieChanges.incrementAndGet();
        if (n <= 5 || n % 500 == 0) {
            System.out.println("[POLICY-TIE] hits=" + n + " gap=" + String.format(java.util.Locale.ROOT, "%.1f", gap)
                    + " best=" + options.get(bestCard).id() + " policy=" + options.get(policy).id());
        }
        return policy;
    }

    private List<MlpValueModel> handCriticNets(Player player) {
        if (!handCritic || !treatedSeat(player)) {
            return List.of();
        }
        List<MlpValueModel> mulligan = SeatCritics.pick(mulliganModels, mulliganModels2, strongSeat(player));
        if (!mulligan.isEmpty()) {
            long n = handCriticHits.incrementAndGet();
            if (n <= 5 || n % 1000 == 0) {
                System.out.println("[HAND-CRITIC] hits=" + n);
            }
        }
        return mulligan;
    }

    int samplesFor(Player player) {
        if (samplesExtra > 0 && treatedSeat(player)) {
            long n = extraSampleHits.incrementAndGet();
            if (n <= 5 || n % 500 == 0) {
                System.out.println("[EXTRA-SAMPLES] hits=" + n + " samples=" + (samples + samplesExtra));
            }
            return samples + samplesExtra;
        }
        return samples;
    }

    private boolean legacyInnerSim(Player player) {
        if (!legacySim || !treatedSeat(player)) {
            return false;
        }
        long n = legacySimHits.incrementAndGet();
        if (n <= 5 || n % 20000 == 0) {
            System.out.println("[LEGACY-SIM] hits=" + n);
        }
        return true;
    }

    private void recordInnerDeterminize(String label) {
        long n = innerDeterminizeHits.incrementAndGet();
        if (n <= 5 || n % 20000 == 0) {
            System.out.println("[INNER-DET] hits=" + n + " label=" + label);
        }
    }

    /** Mean logit of every net of the ensemble: the score of one observation on its own. */
    private List<MlpValueModel> nets() {
        List<MlpValueModel> nets = currentNets.get();
        return nets == null ? models : nets;
    }

    /**
     * The nets of the seat that is deciding. The strong seat may carry its own critic, which is what turns a mirror into a
     * head-to-head between two players; every other seat keeps the ordinary set.
     */
    private List<MlpValueModel> netsFor(Player player) {
        if (models2.isEmpty() || player == null || player.getDifficulty() == null
                || !player.getDifficulty().isStrongAgent()) {
            return models;
        }
        return models2;
    }

    /** The phase critic of THIS seat: a plan is a phase policy, so the strong seat may have its own (phase2). */
    private List<MlpValueModel> phaseNetsFor(Player player) {
        return SeatCritics.pick(phaseModels, phaseModels2, strongSeat(player));
    }

    private static boolean strongSeat(Player player) {
        return player != null && player.getDifficulty() != null && player.getDifficulty().isStrongAgent();
    }

    /** Decision types this seat's search handles (per-seat config change support, L920). */
    private boolean handlesType(Player player, DecisionType type) {
        if (type == DecisionType.COLLECT_INCOME) {
            return collectIncomeValue && treatedSeat(player);
        }
        return (strongSeat(player) ? strongTypes : types).contains(type);
    }

    /** Package-private diagnostic for the per-seat type config. */
    java.util.Set<DecisionType> typesForSeat(Player player) {
        return strongSeat(player) ? strongTypes : types;
    }

    private boolean treeAllowed(Player player) {
        // The tree is a treatment too: keyed to a policy path or a seat it must be one-sided, or the cell is a mirror (L588).
        if (!treatedSeat(player)) {
            return false;
        }
        return TREE_SEAT.isEmpty() || (player.getDifficulty() != null
                && TREE_SEAT.equalsIgnoreCase(player.getDifficulty().name()));
    }

    /**
     * {@code -Dares.agent.search.aggregate=median}: combine the ensemble with a median instead of a mean.
     * <p>
     * Why (measured 26/11): four trios of nets trained by the same command on the same corpus scored 51.6, 46.75, 43.3
     * and 43.3 against NETWORK, and swapping ONE member of a fixed pair moved the player by 7.4 points - with identical
     * held-out metrics. A few nets are actively harmful inside the search while looking healthy at training time, and a
     * mean lets them pull every comparison. A median over the same nets cannot be moved by a minority of them, so it is
     * the cheap test of whether the spread is a few bad nets (median recovers the level) or the whole ensemble being
     * noisy (median changes nothing).
     */
    private static final boolean AGGREGATE_MEDIAN =
            "median".equalsIgnoreCase(System.getProperty("ares.agent.search.aggregate", "mean"));

    /** Mean (default) or median of the per-net readings; the median averages the two middle values for an even count. */
    private static float aggregate(float[] values) {
        if (!AGGREGATE_MEDIAN || values.length == 1) {
            float sum = 0f;
            for (float value : values) {
                sum += value;
            }
            return sum / values.length;
        }
        float[] sorted = values.clone();
        java.util.Arrays.sort(sorted);
        int middle = sorted.length / 2;
        return sorted.length % 2 == 1 ? sorted[middle] : 0.5f * (sorted[middle - 1] + sorted[middle]);
    }

    private final java.util.Map<DecisionType, List<MlpValueModel>> typeModels;

    private float logit(float[] observation) {
        List<MlpValueModel> nets = nets();
        if (nets.size() == 1) {
            return nets.get(0).logit(observation);
        }
        float[] readings = new float[nets.size()];
        for (int i = 0; i < nets.size(); i++) {
            readings[i] = nets.get(i).logit(observation);
        }
        return aggregate(readings);
    }

    /**
     * The critic's reading of a state, in the search's own units (the same aggregation as {@link #logit(float[])}).
     *
     * Why (owner, 13/12): the mulligan rule he asked for prices the opening hand against a sample of the deck through
     * VALUE - "sample 40 cards from the deck, discard the cards worse than their mean". That needs one public entry point
     * from a {@link MarsGame} and a seat, and the search already owns the models and the observation layout.
     */
    public float stateValue(MarsGame game, Player player) {
        return logit(observationBuilder.build(game, player));
    }

    /**
     * Diagnostic/planner leaf: the same symmetric advantage the search uses for a candidate, evaluated on a state
     * without applying an action. The opponent side uses the public observation, as in symmetric candidate scoring.
     */
    public float stateSymmetricValue(MarsGame game, Player player) {
        float[] mine = observationBuilder.build(game, player);
        Player other = otherPlayer(game, player);
        if (other == null) {
            return logit(mine);
        }
        float[] opponent = observationBuilder.buildPublic(game, other);
        return symmetricScore(mine, opponent);
    }

    /** Per-ensemble-member symmetric leaf reading: mean is stateSymmetricValue, spread measures critic disagreement. */
    public record SymmetricStats(float mean, float min, float max) {
        public float spread() {
            return max - min;
        }
    }

    private List<MlpValueModel> plannerNets() {
        return plannerOutcomeModels.isEmpty() ? nets() : plannerOutcomeModels;
    }

    public boolean plannerOutcomeAvailable() {
        return !plannerOutcomeModels.isEmpty();
    }

    /** Ensemble leaf diagnostics (P5): same observation and members as stateSymmetricValue, plus min/max readings. */
    public SymmetricStats stateSymmetricStats(MarsGame game, Player player) {
        return stateSymmetricStatsWith(game, player, nets());
    }

    /** Planner-only outcome leaf stats (does not change normal search models). */
    public SymmetricStats stateSymmetricPlannerStats(MarsGame game, Player player) {
        return stateSymmetricStatsWith(game, player, plannerNets());
    }

    public float stateSymmetricPlannerValue(MarsGame game, Player player) {
        return stateSymmetricPlannerStats(game, player).mean();
    }

    private SymmetricStats stateSymmetricStatsWith(MarsGame game, Player player, List<MlpValueModel> nets) {
        float[] mine = observationBuilder.build(game, player);
        Player other = otherPlayer(game, player);
        if (other == null) {
            float[] readings = new float[nets.size()];
            for (int i = 0; i < nets.size(); i++) readings[i] = nets.get(i).logit(mine);
            return statsOf(readings);
        }
        float[] opponent = observationBuilder.buildPublic(game, other);
        boolean outcome = "outcome".equals(criticTarget(nets));
        float weight = currentOpponentWeight();
        float[] readings = new float[nets.size()];
        for (int i = 0; i < nets.size(); i++) {
            MlpValueModel net = nets.get(i);
            if (outcome) {
                readings[i] = outcomePairScore(net, mine, opponent, weight) * 0.5f;
            } else {
                readings[i] = (net.logit(mine) - weight * net.logit(opponent)) * 0.5f;
            }
        }
        return statsOf(readings);
    }

    private static SymmetricStats statsOf(float[] readings) {
        if (readings.length == 0) return new SymmetricStats(0f, 0f, 0f);
        float min = readings[0], max = readings[0];
        for (float v : readings) {
            if (v < min) min = v;
            if (v > max) max = v;
        }
        return new SymmetricStats(aggregate(readings), min, max);
    }

    /** Planner terminal leaf: same utility scale as search terminal value (margin/20 or bounded outcome utility). */
    public float plannerTerminalValue(MarsGame state, String uuid) {
        Player me = state.getPlayerByUuid(uuid);
        if (me == null) return Float.NaN;
        Player other = otherPlayer(state, me);
        if (other == null) return Float.NaN;
        int mine = winPointsService.countWinPoints(me, state);
        int theirs = winPointsService.countWinPoints(other, state);
        return plannerTerminalUtilityFor(mine - theirs, plannerNets());
    }

    private float plannerTerminalUtilityFor(float margin, List<MlpValueModel> targetNets) {
        if ("outcome".equals(criticTarget(targetNets))) {
            if (outcomeLogitUtility) {
                if (margin > 0f) return OUTCOME_TERMINAL_LOGIT * (1f + currentOpponentWeight()) * 0.5f;
                if (margin < 0f) return -OUTCOME_TERMINAL_LOGIT * (1f + currentOpponentWeight()) * 0.5f;
                return 0f;
            }
            float p = margin > 0f ? 1f : (margin < 0f ? 0f : 0.5f);
            float q = 1f - p;
            return (p - currentOpponentWeight() * q) * 0.5f;
        }
        return margin / 20f;
    }

    /** Planner outcome-aligned leaf diagnostic: play the next round with live-seat simulation (roundScore). */
    public float stateLiveRoundValue(MarsGame state, String uuid, long seed) {
        Player me = state.getPlayerByUuid(uuid);
        if (me == null) {
            return Float.NaN;
        }
        MarsGame copy = new MarsGame(state);
        return roundScore(copy, copy.getPlayerByUuid(uuid), seed);
    }

    /** Will this phase execute in the round? Chosen by either player or the current dummy hand phase. */
    private static boolean phaseExecutes(MarsGame game, int phase) {
        for (Player p : game.getPlayerUuidToPlayer().values()) {
            if (Integer.valueOf(phase).equals(p.getChosenPhase())) {
                return true;
            }
        }
        if (game.isDummyHandMode()) {
            try {
                if (game.getCurrentDummyHand() == phase) {
                    return true;
                }
            } catch (RuntimeException ignored) {
                // dummy hand not initialized yet
            }
        }
        return false;
    }

    /**
     * Best value from a phase-2 entry state: either skip (current symmetric value) or build one blue/red card from the
     * hand. Enumerates hand cards by trying the live build dispatcher on copies; illegal cards throw and are skipped.
     */
    private float bestBlueBuildOne(MarsGame state, Player me) {
        float best = stateSymmetricValue(state, me);
        for (Integer id : new ArrayList<>(me.getHand().getCards())) {
            MarsGame copy = new MarsGame(state);
            Player m2 = copy.getPlayerByUuid(me.getUuid());
            try {
                applyBuild(copy, m2, id);
            } catch (RuntimeException e) {
                continue;
            }
            if (!m2.getPlayed().getCards().contains(id)) {
                continue;
            }
            float value = stateSymmetricValue(copy, m2);
            if (value > best) {
                best = value;
            }
        }
        return best;
    }


    /**
     * Mean over the ensemble of the symmetric advantage {@code (V(me) - w*V(opponent)) / 2}: the same quantity as the win
     * probability of the position with the part of the error that belongs to the position rather than to the player
     * cancelled. Margin critics produce {@code (logit(me) - w*logit(opponent)) / 2} on the margin/20 scale; outcome
     * critics produce the bounded probability advantage {@code (sigmoid(logit(me)) - w*sigmoid(logit(opponent))) / 2}
     * in [-0.5, 0.5].
     */
    private float symmetricScore(float[] mine, float[] opponent) {
        return symmetricScore(nets(), mine, opponent, currentOpponentWeight());
    }

    /** Per-seat opponent value weight: AGENT_V2 may use opponentWeight2, AGENT uses the global value. */
    private float currentOpponentWeight() {
        return Boolean.TRUE.equals(strongAnswer.get()) ? opponentWeightStrong : opponentWeight;
    }

    private float symmetricScore(List<MlpValueModel> nets, float[] mine, float[] opponent,
                                 float opponentWeight) {
        boolean outcome = "outcome".equals(criticTarget(nets));
        if (nets.size() == 1) {
            MlpValueModel net = nets.get(0);
            if (outcome) {
                return outcomePairScore(net, mine, opponent, opponentWeight) * 0.5f;
            }
            return (net.logit(mine) - opponentWeight * net.logit(opponent)) * 0.5f;
        }
        float[] readings = new float[nets.size()];
        for (int i = 0; i < nets.size(); i++) {
            MlpValueModel net = nets.get(i);
            if (outcome) {
                readings[i] = outcomePairScore(net, mine, opponent, opponentWeight) * 0.5f;
            } else {
                readings[i] = (net.logit(mine) - opponentWeight * net.logit(opponent)) * 0.5f;
            }
        }
        return aggregate(readings);
    }

    /** Target shared by one critic ensemble; rejects mixed targets and targets with no defined search utility. */
    private static String criticTarget(List<MlpValueModel> nets) {
        if (nets == null || nets.isEmpty()) {
            return "margin";
        }
        String target = null;
        for (MlpValueModel model : nets) {
            String t = model == null ? "margin" : model.target();
            if (target == null) {
                target = t;
            } else if (!target.equals(t)) {
                throw new IllegalStateException("mixed critic targets in search ensemble: " + target + " vs " + t);
            }
        }
        if ("outcome".equals(target) || "margin".equals(target)) {
            return target;
        }
        throw new IllegalStateException("unsupported search critic target '" + target
                + "': search utility is defined for margin and outcome only");
    }

    /** True when the current critic set predicts the outcome label (log-odds of winning) on the symmetric probability scale. */
    private boolean outcomeUtility() {
        boolean outcome = "outcome".equals(criticTarget(nets()));
        if (outcome && !symmetric) {
            throw new IllegalStateException("an outcome-target critic requires symmetric=true: raw logit units have no "
                    + "finite terminal utility");
        }
        return outcome;
    }

    // Terminal log-odds at numerical certainty: derived from the 1e-9 probability clip used by the trainer's BCE
    // evaluation (ml/train_value.py:2287), not an arbitrary search constant.
    private static final float OUTCOME_TERMINAL_LOGIT =
            (float) Math.log((1.0 - 1e-9) / 1e-9);

    /**
     * One outcome critic's symmetric pair reading: bounded probability difference by default, or raw log-odds
     * difference when outcomeUtility=logit (the declared hypothesis test for the L916 negative pilot).
     */
    private float outcomePairScore(MlpValueModel net, float[] mine, float[] opponent, float opponentWeight) {
        if (outcomeLogitUtility) {
            return net.logit(mine) - opponentWeight * net.logit(opponent);
        }
        float own = (float) sigmoid(net.logit(mine));
        float other = (float) sigmoid(net.logit(opponent));
        return own - opponentWeight * other;
    }

    /** Terminal utility in the current critic's units: margin/20 or the bounded outcome probability advantage. */
    private float terminalUtility(float margin) {
        if (outcomeUtility()) {
            if (outcomeLogitUtility) {
                if (margin > 0f) {
                    return OUTCOME_TERMINAL_LOGIT * (1f + currentOpponentWeight()) * 0.5f;
                }
                if (margin < 0f) {
                    return -OUTCOME_TERMINAL_LOGIT * (1f + currentOpponentWeight()) * 0.5f;
                }
                return 0f;
            }
            float p = margin > 0f ? 1f : (margin < 0f ? 0f : 0.5f);
            float q = 1f - p;
            return (p - currentOpponentWeight() * q) * 0.5f;
        }
        return margin / 20f;
    }

    /**
     * {@code TYPE:DIR1|DIR2,TYPE:DIR} - a critic per decision type, the generalisation of the phase/mulligan properties.
     * Unknown types and empty entries are a hard error: a silently ignored dedicated critic would look like a measured
     * null result.
     */
    private static java.util.Map<DecisionType, List<MlpValueModel>> parseTypeNets(String spec) {
        if (spec.isEmpty()) {
            return java.util.Map.of();
        }
        java.util.Map<DecisionType, List<MlpValueModel>> parsed = new java.util.EnumMap<>(DecisionType.class);
        for (String entry : spec.split(",")) {
            String trimmed = entry.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            int colon = trimmed.indexOf(':');
            if (colon <= 0 || colon == trimmed.length() - 1) {
                throw new IllegalArgumentException("valueModel.types entry must look like TYPE:DIR|DIR, got '" + trimmed + "'");
            }
            DecisionType type;
            try {
                type = DecisionType.valueOf(trimmed.substring(0, colon).trim());
            } catch (IllegalArgumentException unknown) {
                throw new IllegalArgumentException("valueModel.types names an unknown decision type: " + trimmed);
            }
            List<MlpValueModel> nets = loadNets(trimmed.substring(colon + 1).replace('|', ','));
            if (nets.isEmpty()) {
                throw new IllegalArgumentException("valueModel.types entry has no model: " + trimmed);
            }
            parsed.put(type, nets);
        }
        return parsed;
    }

    /** One directory, or several separated by a comma (an ensemble): every net must belong to the same encoder. */
    private static List<MlpValueModel> loadNets(String spec) {
        List<MlpValueModel> loaded = new ArrayList<>();
        for (String item : spec.split(",")) {
            String dir = item.trim();
            if (dir.isEmpty()) {
                continue;
            }
            try {
                MlpValueModel model = MlpValueModel.load(Path.of(dir));
                if (model.obsSize() != ObservationBuilder.size()) {
                    throw new IllegalStateException("The value model " + dir + " expects " + model.obsSize()
                            + " observation values, the encoder produces " + ObservationBuilder.size());
                }
                for (MlpValueModel other : loaded) {
                    if (!other.observationHash().equals(model.observationHash())) {
                        throw new IllegalStateException("The value model " + dir + " was trained on a different "
                                + "observation layout (" + model.observationHash() + " vs " + other.observationHash() + ")");
                    }
                }
                loaded.add(model);
            } catch (IOException e) {
                throw new UncheckedIOException("Can not load the value model " + dir, e);
            }
        }
        return List.copyOf(loaded);
    }

    private static java.util.Map<DecisionType, Float> parseMargins(String spec) {
        java.util.Map<DecisionType, Float> result = new java.util.EnumMap<>(DecisionType.class);
        if (spec == null || spec.isBlank()) {
            return result;
        }
        for (String part : spec.split(",")) {
            if (part.isBlank()) {
                continue;
            }
            String[] pieces = part.split(":");
            if (pieces.length != 2) {
                throw new IllegalArgumentException("stopMargins entry must look like TYPE:N, got '" + part + "'");
            }
            result.put(DecisionType.valueOf(pieces[0].trim()), Float.parseFloat(pieces[1].trim()));
        }
        return result;
    }

    private static Set<DecisionType> parseTypes(String spec) {
        Set<DecisionType> result = EnumSet.noneOf(DecisionType.class);
        for (String item : spec.split(",")) {
            if (!item.isBlank()) {
                result.add(DecisionType.valueOf(item.trim()));
            }
        }
        return result;
    }

    public boolean enabled() {
        return hasCritic();
    }

    /**
     * Whether ANY critic is configured. The second set ({@code ares.agent.valueModel2}, the strong seat) is a critic too:
     * the guards used to test only the first set, so a models2-only configuration silently disabled payments, inputs and
     * corporations (found by the 29/11 review).
     */
    boolean hasCritic() {
        return !models.isEmpty() || !models2.isEmpty();
    }

    /**
     * Whether the payment plans are ranked for this configuration. The guard used to test only the FIRST critic set, so a
     * models2-only seat silently paid by the policy (found by the 29/11 review).
     */
    boolean ranksPayments() {
        return hasCritic() && types.contains(DecisionType.BUILD_PAYMENT);
    }

    /** Configured types present in both sets, for the fail-fast message. */
    private static java.util.Set<DecisionType> intersection(java.util.Set<DecisionType> a,
                                                           java.util.Set<DecisionType> b) {
        java.util.Set<DecisionType> both = java.util.EnumSet.noneOf(DecisionType.class);
        for (DecisionType type : a) {
            if (b.contains(type)) {
                both.add(type);
            }
        }
        return both;
    }

    /**
     * @return the index of the candidate with the best afterstate, or -1 when the search does not apply (different
     * decision type, re-entrant call, or every candidate failed)
     */
    /**
     * Whether a hypothetical computation is in progress (a candidate build, a rollout). Decision recording must stop there:
     * a rollout plays hundreds of decisions that the game never took, and recording them both pollutes the corpus with
     * phantom rows and grows the log queue without bound (measured 19/11: 921k pending rows, 4.6M float[] = 8 GB, and the
     * self-play JVM died every ~250 games; the phantom rows are also why the corpora generated with rollouts trained weak
     * players).
     */
    /**
     * The agent's own estimate of winning from this state, for the UI: the ensemble's mean logit through a sigmoid. It is the
     * SAME number the search uses to rank candidates, not a separate model, so what the owner sees while playing is what drives
     * the decisions (owner's request, 19/11: "fill winProbability with your agent's own estimate so I can see whether it knew it
     * was losing").
     *
     * @return NaN when no value model is configured, so the caller can fall back to the old network
     */
    public float winProbability(MarsGame game, Player player) {
        java.util.List<MlpValueModel> nets = displayModels.isEmpty() ? models : displayModels;
        if (nets.isEmpty()) {
            return Float.NaN;
        }
        try {
            float[] observation = observationBuilder.build(game, player);
            float sum = 0f;
            for (MlpValueModel model : nets) {
                sum += model.logit(observation);
            }
            float logit = sum / nets.size();
            if (displayModels.isEmpty() && "outcome".equals(criticTarget(nets))) {
                // An outcome critic is trained with BCE, so its raw output is already the log-odds of winning: no
                // margin-to-probability calibration applies (audit L903).
                return calibratedProbability(logit, 1.0, 0.0);
            }
            return displayModels.isEmpty() ? defaultWinProbability(logit) : displayProbability(logit);
        } catch (RuntimeException e) {
            return Float.NaN;
        }
    }

    /** The mapping for a dedicated display critic (an outcome model is already a log-odds; the default is identity). */
    static float displayProbability(float logit) {
        return calibratedProbability(logit, displayProbabilityA, displayProbabilityB);
    }

    /** The configured display calibration (the fields above), separated so a test can pin the default pair. */
    static float defaultWinProbability(float logit) {
        return calibratedProbability(logit, winProbabilityA, winProbabilityB);
    }

    /**
     * The win probability shown to a human, from the critics' raw output.
     * <p>
     * Why the two coefficients (owner's question, 21/11: "the agent shows 26% in a position it has lost 89-132"): the critics are trained with
     * {@code --target margin}, so their output is the predicted score difference divided by {@code margin_scale} (20), NOT a log-odds of winning.
     * {@code sigmoid(logit)} is therefore not a probability - at a predicted margin of -20 it shows 27%, while the measured rate in that bin is 7% in
     * self-play and 4% against NETWORK (ml/value_calibration.py). The honest transform is a fitted logistic on the critic's own distribution; the
     * default (a=1, b=0) keeps the old behaviour, and a margin critic is shown with the fitted pair from `ml/value_calibration.py --margin-scale 20`
     * (self-play: a=1.76, b=-0.83).
     */
    static float calibratedProbability(float logit, double a, double b) {
        return (float) (1.0 / (1.0 + Math.exp(-(a * logit + b))));
    }

    /**
     * The phase this seat is committed to inside a plan probe, or null. Read by the decision service while a phase playout is
     * running, so the rollout plays the candidate plan instead of whatever the policy would pick.
     */
    public Integer planProbePhaseFor(String playerUuid) {
        return planProbeSeat.get() != null && planProbeSeat.get().equals(playerUuid) ? planProbePhase.get() : null;
    }

    /**
     * {@code -Dares.agent.search.tree=TYPE,...} with {@code -Dares.agent.search.tree.budget=N}: instead of scoring every
     * candidate once, spend N samples on the menu, allocated by PUCT on the POLICY's prior, and take the candidate with the
     * highest mean value.
     * <p>
     * Why this is the next step and not another depth knob (measured, 19/11): every FLAT deepening failed - a played-out round on
     * the phase +5.9 was the only win, two rounds -8, eight determinisations -6.3, a build playout 0, an input playout -1.5. A flat
     * deepening replays the same plan more precisely; an allocation with a prior spends the budget where the policy thinks something
     * is happening, and averages over determinisations, which is the MCTS-like behaviour the owner asked for.
     * <p>
     * Deliberately first-cut: one level (the menu), the leaf is the existing {@link #score} (afterstate or playout, per the other
     * flags), each sample with its own determinisation seed so the mean is over worlds. Deeper trees need the throughput work
     * described in docs/archive/TREE_SEARCH.md.
     */
    private int treeChoice(Decision decision, MarsGame game, Player player, int budget) {
        List<Candidate> options = decision.candidates();
        int count = options.size();
        if (count == 0) {
            return -1;
        }
        int stopId = stopIdOf(decision.type());
        float[] prior = neuralPolicy == null ? null : neuralPolicy.probabilities(decision, strongAnswer.get());
        if (prior == null || prior.length != count) {
            prior = new float[count];
            for (int i = 0; i < count; i++) {
                prior[i] = 1f / count;
            }
        }
        float stopValue = logit(decision.observation());
        float[] sum = new float[count];
        int[] visits = new int[count];
        long baseSeed = nextSeed(game, player, decision);
        int best = -1;
        float bestMean = Float.NEGATIVE_INFINITY;
        for (int step = 0; step < Math.max(1, budget); step++) {
            int pick = selectByPuct(sum, visits, prior, step, stopValue);
            if (pick < 0) {
                break;
            }
            int id = options.get(pick).id();
            float value;
            if (id == stopId) {
                value = stopValue;
            } else {
                Integer milli = score(game, player, id, decision.type(), baseSeed + step, determinizeAfterstate);
                if (milli == null) {
                    sum[pick] = Float.NaN;   // a candidate the engine rejects on a copy is out of the menu for good
                    continue;
                }
                value = milli / 1000f;
            }
            sum[pick] += value;
            visits[pick]++;
            float mean = sum[pick] / visits[pick];
            if (mean > bestMean) {
                bestMean = mean;
                best = pick;
            }
        }
        // A candidate the PUCT never visits cannot win: `best` only updates on a visited pick. Count the starved tail so a
        // null is diagnosable and the BUILD_CARD port can be required to visit every card at least once (29/11 review).
        int zeroVisits = 0;
        for (int i = 0; i < count; i++) {
            if (visits[i] == 0) {
                zeroVisits++;
            }
        }
        treeMenus.incrementAndGet();
        treeZeroVisits.addAndGet(zeroVisits);
        if (debug > 0 && zeroVisits > 0) {
            System.out.println("[TREE] " + zeroVisits + "/" + count + " candidates never sampled in a menu of "
                    + decision.type());
        }
        return best;
    }

    /**
     * A tree over a LINE of our decisions (see docs/archive/TREE_SEARCH.md): every iteration copies the game, determinises the hidden part,
     * and lets {@link com.terraforming.ares.services.agent.tree.TreeDriver} answer our decisions while the policy answers the
     * opponent's and the dummy's. The leaf value is V, backed up along the line. The returned index is the root's best candidate.
     * <p>
     * This is the difference from every earlier attempt: the horizon and the flat rollouts played the POLICY forward, so they
     * could only measure the same plan more precisely; here the SEARCH chooses at our nodes, which is what allows one line to be
     * compared with another.
     */
    int treeTurnChoice(Decision decision, MarsGame game, Player player) {
        int budget = Math.max(1, treeTurnBudget);
        int depth = Math.max(1, treeTurnDepth);
        int breadth = Math.max(1, treeTurnBreadth);
        float value = logit(decision.observation());
        long baseSeed = nextSeed(game, player, decision);
        // ONE driver per decision (08/12). The old loop built a new driver inside the loop and `backup` cleared the path,
        // so `root()` always read null and the flag was dead code (L279, proven by TreeFlagLivenessTest): visits can only
        // accumulate if the same root node lives across the lines of one decision.
        // The judge audit lives inside the rank block, and the line RETURNS before that block: without this call the audit
        // printed nothing while the tree answered 8 081 menus (08/12), which is the silent-no-op class again. The audit is
        // self-contained (it applies every candidate itself), so it belongs on this path too.
        Map<Integer, Float> seeds = rootSeeds(decision, game, player, baseSeed);
        // The tree is FOR this decision: without pinning the menu, the first decision a simulated line happens to raise (a
        // payment or an input, asked before the build) became the root and the line searched the wrong menu - the liveness
        // test caught it as "answered 6 of 8" (08/12).
        int[] rootIds = new int[decision.candidates().size()];
        for (int i = 0; i < rootIds.length; i++) {
            rootIds[i] = decision.candidates().get(i).id();
        }
        com.terraforming.ares.services.agent.tree.TreeDriver driver =
                new com.terraforming.ares.services.agent.tree.TreeDriver(
                        d -> neuralPolicy == null ? null : neuralPolicy.probabilities(d, strongAnswer.get()),
                        player.getUuid(), depth, breadth, 0.5f, value, seeds, decision.type(), rootIds);
        for (int i = 0; i < budget; i++) {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (me == null) {
                break;
            }
            makeSeatsPlayable(copy, player.getUuid());
            Determinizer.shuffle(copy, player.getUuid(), baseSeed + i);
            beginHypothetical();
            com.terraforming.ares.services.agent.tree.TreeDriver.set(driver);
            int lineStartTurns = copy.getTurns();
            try {
                simulationProcessorService.processSimulation(copy, g -> {
                    // TWO hard caps before anything else (10/12): a line is never a game. If the root menu does not arrive -
                    // a phase pick whose candidate ids differ between the decision and the simulation - the driver answers
                    // nothing, `decisionsMade()` stays 0 and BOTH the round and the depth stop never fire, so the "line" plays
                    // the rest of the game (one game did not finish in 10 minutes at a single thread). The caps make that
                    // failure cheap and visible instead of expensive and silent.
                    if (g.getTurns() > lineStartTurns + 200) {
                        throw new StopPlayout();
                    }
                    if (driver.decisionsMade() == 0 && g.getTurns() > lineStartTurns + 4) {
                        throw new StopPlayout();
                    }
                    // A ROUND line ends where `playRound` ends: at the next phase pick, and only AFTER the root candidate has
                    // been applied (`decisionsMade() > 0`) - without that clause the line stops before applying the root, the
                    // root is never visited, and the flag becomes a silent no-op that reads like a null (review 23).
                    if (treeTurnRound && driver.decisionsMade() > 0
                            && g.getStateType() == StateType.PICK_PHASE && g.getTurns() > lineStartTurns) {
                        throw new StopPlayout();
                    }
                    // Stop at the depth cap AND when the line cannot answer any more (its menu changed between worlds): a
                    // driver that has stopped must not leave the simulation to run to the end of the game, which is the 30x
                    // slowdown the record measured on 20/11 and the cost this repair would otherwise re-introduce.
                    if (driver.decisionsMade() >= depth || driver.stoppedLine()) {
                        throw new StopPlayout();
                    }
                });
            } catch (StopPlayout stop) {
                // the depth cap: read V here
            } catch (RuntimeException e) {
                if (debug > 0) {
                    System.out.println("[TREE] line rejected: " + e);
                }
                driver.rejectLast();
                continue;
            } finally {
                com.terraforming.ares.services.agent.tree.TreeDriver.clear();
                endHypothetical();
            }
            if (debug > 0 && i < 4) {
                // Diagnosis of the line tree's cost: if the driver answered nothing, the simulation ran to the end of the game
                // (the depth cap never fired), which is exactly the 30x slowdown measured on 20/11.
                System.out.println("[TREE] iteration " + i + ": our decisions taken " + driver.decisionsMade());
            }
            MarsGame leafGame = new MarsGame(copy);
            Player leaf = leafGame.getPlayerByUuid(player.getUuid());
            if (leaf == null) {
                driver.rejectLast();
                continue;
            }
            // The leaf is a DECISION state, not the mid-turn afterstate the code's own comment calls off-distribution
            // (review 19): project to this player's next decision, as `projectBuilds` already does for the flat search.
            float leafValue = leafValue(leafGame, leaf, baseSeed + i);
            if (Float.isNaN(leafValue)) {
                driver.rejectLast();
                continue;
            }
            driver.backup(leafValue);
        }
        com.terraforming.ares.services.agent.tree.TreeNode root = driver.root();
        if (root == null) {
            return -1;
        }
        // The root can be a STALE menu: this call's own line may have been stopped on its first decision (a determinised
        // world whose menu differs), leaving the driver holding the root of an earlier menu. Returning an index from that
        // menu is how the engine got 'Index 8 out of bounds for length 7' (08/12) - the check is not paranoia, it is the crash.
        if (!root.matches(decision)) {
            return -1;
        }
        treeRootMenus.incrementAndGet();
        treeRootCandidates.addAndGet(driver.rootMenuSize());
        treePrunedCandidates.addAndGet(driver.rootPruned());
        int best = root.best();
        if (treeProbe && treatedSeat(player)) {
            Integer seedBestId = null;
            float seedBest = Float.NEGATIVE_INFINITY;
            for (Map.Entry<Integer, Float> entry : seeds.entrySet()) {
                Float seedValue = entry.getValue();
                if (seedValue != null && !seedValue.isNaN() && seedValue > seedBest) {
                    seedBest = seedValue;
                    seedBestId = entry.getKey();
                }
            }
            synchronized (treeProbeByType) {
                long[] slot = treeProbeByType.computeIfAbsent(decision.type(), k -> new long[3]);
                slot[0]++;
                if (best < 0 || seedBestId == null) {
                    slot[2]++;
                } else if (root.candidateAt(best) != seedBestId) {
                    slot[1]++;
                }
            }
            synchronized (treeProbeChildTypes) {
                for (Map.Entry<DecisionType, Integer> entry : driver.chosenTypeCounts().entrySet()) {
                    treeProbeChildTypes.computeIfAbsent(entry.getKey(), k -> new long[1])[0] += entry.getValue();
                }
            }
        }
        if (best < 0 && debug > 0) {
            System.out.println("[TREE] root has " + root.size() + " candidates but none usable: "
                    + root.totalVisits() + " visits (the engine rejected every line)");
        }
        if (best >= 0 && judgeAudit && judgeTypes.contains(decision.type())) {
            // The audit runs HERE, after the tree has answered: it drives simulations of its own, and running it before the
            // tree left 27 of 30 audited menus with no tree pick at all (08/12). It returns the id it printed, so the pick
            // and the margins carry the SAME number even with four games in flight.
            long auditId = auditEndJudge(game, player, decision, decision.candidates(), baseSeed);
            if (auditId > 0) {
                StringBuilder ids = new StringBuilder();
                for (Candidate candidate : decision.candidates()) {
                    if (ids.length() > 0) {
                        ids.append(',');
                    }
                    ids.append(candidate.id());
                }
                System.out.println("[TREE-PICK #" + auditId + "] type=" + decision.type() + " ids=" + ids + " line="
                        + decision.candidates().get(root.candidateAt(best)).id());
            }
        }
        if (debug > 0) {
            System.out.println("[TREE] root menu " + driver.rootMenuSize() + " kept " + driver.rootKept()
                    + " (pruned " + driver.rootPruned() + "), lines " + budget + ", root visits " + root.totalVisits()
                    + ", best " + (best < 0 ? "none" : root.candidateAt(best)));
        }
        return best < 0 ? -1 : root.candidateAt(best);
    }

    /**
     * V(after the candidate) for every candidate of the root menu, in the leaf's own units: the tree's first sample of a
     * candidate, not a blank visit. Why (review 19): an unvisited candidate was compared against V(now), so a line that
     * opens with a build looked like a loss against doing nothing until the budget was spent - the one-ply the flat search
     * already computes is exactly the right starting value, and the lines then refine it.
     * <p>
     * Cost: one copy, one apply and (for non-terminal candidates) one projection per candidate - the same order as the
     * flat path, which scores every candidate once.
     */
    private Map<Integer, Float> rootSeeds(Decision decision, MarsGame game, Player player, long seed) {
        Map<Integer, Float> seeds = new HashMap<>();
        com.terraforming.ares.services.agent.tree.TreeDriver.clear();
        int stopId = stopIdOf(decision.type());
        for (int index = 0; index < decision.candidates().size(); index++) {
            int id = decision.candidates().get(index).id();
            try {
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(player.getUuid());
                if (me == null) {
                    continue;
                }
                Determinizer.shuffle(copy, me.getUuid(), seed);
                if (id == stopId || id == CardFeatures.STOP_ID) {
                    seeds.put(id, valueAt(copy, me, observationBuilder.build(copy, me), true));
                    continue;
                }
                if (!applyOn(copy, me, id, decision.type(), seed)) {
                    seeds.put(id, Float.NaN);
                    continue;
                }
                seeds.put(id, leafValue(copy, me, seed));
            } catch (RuntimeException rejected) {
                seeds.put(id, Float.NaN);
            }
        }
        return seeds;
    }

    /** The value of a played-out position in the critics' units: the terminal margin when the game has ended, V otherwise. */
    private float leafValue(MarsGame copy, Player me, long seed) {
        if (copy.gameEndCondition()) {
            return terminalValue(copy, me, seed);
        }
        return projectToNextDecision(copy, me, seed);
    }

    /**
     * A context for the milestone effects on a VALUATION copy: the services those effects use (the card's own effects read
     * `getGame()` and `getCardResourceService()`), nothing else. Built here rather than injected because the search only needs
     * it for this one call, and a context with the other services null is enough for the two implementers.
     */
    private com.terraforming.ares.model.MarsContext marsContext(MarsGame copy, Player me) {
        return com.terraforming.ares.model.MarsContext.builder()
                .game(copy)
                .player(me)
                .cardService(cardService)
                .cardResourceService(cardResourceService)
                .winPointsService(winPointsService)
                .build();
    }

    /**
     * Playout terminal margin scale. The critics are trained on margin / 20; {@link #leafValue(MarsGame, String)}
     * divided a terminal playout margin by 10 (double scale) in the phase/round/horizon playout leaves. The property is
     * applied to the TREATED seat only when a treatment cell names one, so a one-seat swap isolates the correction; default
     * 10 keeps the incumbent unchanged until measured.
     */
    private static final float PLAYOUT_TERMINAL_SCALE = Float.parseFloat(
            System.getProperty("ares.agent.search.playoutTerminalScale", "10"));
    private static final java.util.concurrent.atomic.AtomicLong PLAYOUT_TERMINAL_HITS =
            new java.util.concurrent.atomic.AtomicLong();

    /** The end-of-game utility in the current critics' units: margin/20 or the bounded outcome probability advantage. */
    private float terminalValue(MarsGame copy, Player me, long seed) {
        if (terminalContinuation && treatedSeat(me)) {
            float margin = endMargin(copy, me.getUuid(), seed);
            if (Float.isFinite(margin)) {
                long n = terminalContinuationHits.incrementAndGet();
                if (n <= 5 || n % 1000 == 0) {
                    System.out.println("[TERMINAL-CONT] hits=" + n + " margin=" + margin);
                }
                return terminalUtility(margin);
            }
        }
        if (!(legacyTerminalNoAwards && treatedSeat(me))) {
            copy.refreshAwardsForValuation(cardService);
            long n = terminalAwardRefreshes.incrementAndGet();
            if (n <= 5 || n % 1000 == 0) {
                System.out.println("[TERMINAL-AWARDS] hits=" + n);
            }
        }
        int minePoints = winPointsService.countWinPoints(me, copy);
        int theirPoints = copy.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(me.getUuid()))
                .mapToInt(p -> winPointsService.countWinPoints(p, copy)).max().orElse(0);
        return terminalUtility(minePoints - theirPoints);
    }

    /** PUCT: exploit the running mean, explore by the policy's prior and the visit count. */
    static int selectByPuct(float[] sum, int[] visits, float[] prior, int step, float stopValue) {
        int best = -1;
        double bestScore = Double.NEGATIVE_INFINITY;
        double exploration = 0.5;   // c: how much an unvisited candidate is worth relative to a known one
        for (int i = 0; i < visits.length; i++) {
            if (Float.isNaN(sum[i])) {
                continue;   // a candidate whose afterstate the engine rejects
            }
            double mean = visits[i] == 0 ? stopValue : sum[i] / visits[i];
            double bonus = exploration * prior[i] * Math.sqrt(step + 1) / (1 + visits[i]);
            double score = mean + bonus;
            if (score > bestScore) {
                bestScore = score;
                best = i;
            }
        }
        return best;
    }

    /**
     * Generator-only STOP/ACT boundary exploration (plan round 19): returns the STOP candidate index on a
     * card-offering BUILD_CARD menu with probability {@code stopExploreP}, otherwise -1. Counts only card-offering
     * menus (STOP present, at least one non-STOP candidate, count>=2); busy/hypothetical and probe paths are skipped.
     */
    int stopExploreChoice(Decision decision) {
        int stopIndex = stopExploreStopIndex(decision);
        if (stopIndex < 0) {
            return -1;
        }
        stopExploreOffered.incrementAndGet();
        return stopExploreFires(stopIndex, ScopedRandom.nextDouble());
    }

    /** Deterministic-roll overload for unit tests (same eligibility/counting semantics, no RNG draw). */
    int stopExploreChoice(Decision decision, double roll) {
        int stopIndex = stopExploreStopIndex(decision);
        if (stopIndex < 0) {
            return -1;
        }
        stopExploreOffered.incrementAndGet();
        return stopExploreFires(stopIndex, roll);
    }

    private int stopExploreStopIndex(Decision decision) {
        if (!stopExplore || decision == null || decision.type() != DecisionType.BUILD_CARD || busy.get()) {
            return -1;
        }
        List<Candidate> options = decision.candidates();
        int stopIndex = -1;
        int nonStop = 0;
        for (int i = 0; i < options.size(); i++) {
            if (isStopId(DecisionType.BUILD_CARD, options.get(i).id())) {
                if (stopIndex < 0) {
                    stopIndex = i;
                }
            } else {
                nonStop++;
            }
        }
        if (stopIndex < 0 || nonStop == 0 || options.size() < 2) {
            return -1;
        }
        return stopIndex;
    }

    private int stopExploreFires(int stopIndex, double roll) {
        if (roll < stopExploreP) {
            stopExploreFired.incrementAndGet();
            return stopIndex;
        }
        return -1;
    }

    long stopExploreOfferedCount() {
        return stopExploreOffered.get();
    }

    long stopExploreFiredCount() {
        return stopExploreFired.get();
    }

    public boolean isBusy() {
        return busy.get();
    }

    /** Static mirror of {@link #isBusy()} for beans that cannot inject this one (the opponent recorder in AiTurnService). */
    private static final java.util.concurrent.atomic.AtomicBoolean ANY_BUSY = new java.util.concurrent.atomic.AtomicBoolean();

    public static boolean anySearch() {
        return ANY_BUSY.get();
    }

    /**
     * Marks a hypothetical computation (a rollout, a simulated candidate) for callers outside this class: decision recording
     * must be suspended between these two calls. Used by the regression test for exactly the bug that polluted a day of
     * corpora, and by any future code that drives the agent inside a simulation.
     */
    public void beginHypothetical() {
        busy.set(Boolean.TRUE);
        ANY_BUSY.set(true);
    }

    public void endHypothetical() {
        busy.set(Boolean.FALSE);
        ANY_BUSY.set(false);
    }

    /** Tells the search which cards the mulligan loop has already queued (see {@link #mulliganQueued}). */
    public void mulliganContext(List<Integer> queued) {
        mulliganQueued.set(queued == null ? List.of() : List.copyOf(queued));
    }

    public int choose(Decision decision, MarsGame game, Player player) {
        if ((models.isEmpty() && models2.isEmpty()) || !handlesType(player, decision.type()) || busy.get()) {
            return -1;
        }
        busy.set(Boolean.TRUE);
        ANY_BUSY.set(true);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        List<MlpValueModel> netsForThis = netsFor(player);
        if (decision.type() == DecisionType.PICK_PHASE) {
            if (phaseLeafValue && treatedSeat(player)) {
                long n = phaseLeafValueHits.incrementAndGet();
                if (n <= 5 || n % 1000 == 0) {
                    System.out.println("[PHASE-LEAF] hits=" + n);
                }
            } else {
                List<MlpValueModel> phase = phaseNetsFor(player);
                if (!phase.isEmpty()) {
                    netsForThis = phase;
                }
            }
        } else if (decision.type() == DecisionType.MULLIGAN) {
            List<MlpValueModel> mulligan = SeatCritics.pick(mulliganModels, mulliganModels2, strongSeat(player));
            if (!mulligan.isEmpty()) {
                netsForThis = mulligan;
            }
        } else {
            List<MlpValueModel> dedicated = handMenuType(decision.type()) ? handCriticNets(player) : List.of();
            if (dedicated.isEmpty()) {
                dedicated = typeModels.get(decision.type());
            }
            if (dedicated != null && !dedicated.isEmpty()) {
                netsForThis = dedicated;
            }
        }
        currentNets.set(netsForThis);
        long started = System.nanoTime();
        try {
            return search(decision, game, player);
        } finally {
            strongAnswer.set(Boolean.FALSE);
            busy.set(Boolean.FALSE);
            ANY_BUSY.set(false);
            mulliganQueued.set(List.of());
            mulliganDraws.set(List.of());
            currentNets.remove();
            long slice = System.nanoTime() - started;
            nanos.addAndGet(slice);
            AgentPerfStats.recordSearch(slice);
        }
    }

    /**
     * Ranks the payment plans of a card that was already chosen, by {@code V(afterstate)}.
     * <p>
     * Why this is a separate entry point and not another entry in {@link #types}: the payment decision does not carry the
     * card, so a candidate id alone (restructured / anaerobic / how much heat) cannot be applied to a copy. Here the caller
     * is the live build and it holds the card and the input, so the afterstate of each plan is exactly one build with that
     * plan. The menu is tiny in practice (mean 1.4 plans, 10% of decisions have more than two), so every plan is scored -
     * no cap, no heuristic, and a build with a single legal plan costs nothing.
     *
     * @return the index of the plan with the best afterstate, or -1 when the search does not apply (payment menu not
     *         ranked, one plan only, re-entrant call, or every plan failed to apply)
     */
    public int choosePayment(MarsGame game, Player player, int cardId, Map<Integer, List<Integer>> input,
                             List<BuildPaymentChoice> plans) {
        if (!hasCritic() || !handlesType(player, DecisionType.BUILD_PAYMENT) || busy.get() || plans.size() < 2) {
            return -1;
        }
        busy.set(Boolean.TRUE);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        currentNets.set(netsFor(player));
        long started = System.nanoTime();
        try {
            long seed = determinizeAfterstate && !legacyInnerSim(player)
                    ? innerMenuSeed(game, player, DecisionType.BUILD_PAYMENT, cardId) : 0L;
            return choosePaymentCore(game, player, cardId, input, plans, seed);
        } finally {
            strongAnswer.set(Boolean.FALSE);
            busy.set(Boolean.FALSE);
            currentNets.remove();
            long slice = System.nanoTime() - started;
            nanos.addAndGet(slice);
            AgentPerfStats.recordSearch(slice);
        }
    }

    /** The payment-plan ranking of {@link #choosePayment} without the search setup, for in-search continuation parity. */
    private int choosePaymentCore(MarsGame game, Player player, int cardId, Map<Integer, List<Integer>> input,
                                  List<BuildPaymentChoice> plans, long seed) {
        Card card = cardService.getCard(cardId);
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < plans.size(); i++) {
            try {
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(player.getUuid());
                if (seed != 0L) {
                    Determinizer.shuffle(copy, me.getUuid(), seed);
                    recordInnerDeterminize("payment");
                }
                if (card.getColor() == com.terraforming.ares.model.CardColor.GREEN) {
                    aiTurnService.buildGreenProjectSync(copy, me, cardId, plans.get(i).payments(), input);
                } else {
                    aiTurnService.buildBlueRedProjectSync(copy, me, cardId, plans.get(i).payments(), input);
                }
                float score = innerScore(copy, me);
                if (score > bestScore) {
                    bestScore = score;
                    best = i;
                }
            } catch (RuntimeException ignored) {
                // a plan the engine rejects on a copy is simply not a candidate for the ranking
            }
        }
        return best;
    }

    /**
     * Values ONE candidate of a decision in an explicitly chosen world. A counterfactual tool uses this to score the
     * picks of two policies under the same fresh seeds: the search's own seeds are namespaced away from them, so the
     * comparison cannot be won by re-using the samples the pick was selected on (29/11 review).
     *
     * @return the candidate's value (logit or round-playout points), or NaN when the engine rejects it
     */
    public double evaluateCandidate(MarsGame game, Player player, int candidateId, DecisionType type, long seed) {
        List<MlpValueModel> netsForThis = netsFor(player);
        if (type == DecisionType.PICK_PHASE) {
            if (phaseLeafValue && treatedSeat(player)) {
                long n = phaseLeafValueHits.incrementAndGet();
                if (n <= 5 || n % 1000 == 0) {
                    System.out.println("[PHASE-LEAF] hits=" + n);
                }
            } else {
                List<MlpValueModel> phase = phaseNetsFor(player);
                if (!phase.isEmpty()) {
                    netsForThis = phase;
                }
            }
        } else if (type == DecisionType.MULLIGAN) {
            List<MlpValueModel> mulligan = SeatCritics.pick(mulliganModels, mulliganModels2, strongSeat(player));
            if (!mulligan.isEmpty()) {
                netsForThis = mulligan;
            }
        } else {
            List<MlpValueModel> dedicated = handMenuType(type) ? handCriticNets(player) : List.of();
            if (dedicated.isEmpty()) {
                dedicated = typeModels.get(type);
            }
            if (dedicated != null && !dedicated.isEmpty()) {
                netsForThis = dedicated;
            }
        }
        boolean wasBusy = busy.get();
        currentNets.set(netsForThis);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        busy.set(Boolean.TRUE);
        try {
            Integer milli = score(game, player, candidateId, type, seed, determinizeAfterstate);
            return milli == null ? Double.NaN : milli / 1000.0;
        } finally {
            busy.set(wasBusy);
            strongAnswer.set(Boolean.FALSE);
            currentNets.remove();
        }
    }

    /**
     * Diagnostic hook: evaluates a candidate on a caller-prepared determinized copy without further shuffling.
     * Used by the hidden-hand oracle probe to compare uniform vs oracle-hand worlds under the same search path.
     */
    public double evaluatePreparedCandidate(MarsGame prepared, Player player, int candidateId, DecisionType type, long seed) {
        boolean previous = skipDeterminizationDiagnostic.get();
        skipDeterminizationDiagnostic.set(Boolean.TRUE);
        try {
            return evaluateCandidate(prepared, player, candidateId, type, seed);
        } finally {
            skipDeterminizationDiagnostic.set(previous);
        }
    }

    /**
     * Plays out the discards a corporation puts in the queue, so the afterstate is the settled position.
     * <p>
     * Zetacell draws five cards and then forces a discard of four (`DiscardCardsTurn`, expected as the next turn). The
     * engine applies that turn asynchronously during the corporation phase, so on a copy it would never happen and V
     * would see five extra cards and none of the four it has to give back - an afterstate that flatters Zetacell. The
     * cards are chosen by the policy ({@link HandCardDecisions#build}), because which four to keep is exactly the part the
     * critic is not trusted with yet; the settlement only has to be the position Zetacell really leads to.
     */
    private void settleQueuedDiscards(MarsGame copy, Player me) {
        for (int guard = 0; guard < 8; guard++) {
            com.terraforming.ares.model.turn.Turn next = me.getNextTurn();
            if (!(next instanceof com.terraforming.ares.model.turn.DiscardCardsTurn discard)
                    || !discard.expectedAsNextTurn()) {
                return;
            }
            List<Integer> chosen = new ArrayList<>();
            for (int i = 0; i < discard.getSize(); i++) {
                Decision slot = handCardDecisions.build(DecisionType.DISCARD_CARDS, copy, me,
                        me.getHand().getCards(), chosen, false);
                int index = innerChoice(slot);
                if (index < 0 || index >= slot.candidates().size()) {
                    break;
                }
                int id = slot.candidates().get(index).id();
                if (id == CardFeatures.STOP_ID || !me.getHand().getCards().contains(id)) {
                    break;
                }
                chosen.add(id);
            }
            for (int id : chosen) {
                me.getHand().removeCard(id);
            }
            me.removeNextTurn();
        }
    }

    /**
     * The blue action's input slots, decided by {@code chooser} - which the caller wires to {@link #rankBlueSlot}.
     * Returns null when the input menus are not ranked, so the caller keeps the policy's own fill.
     */
    public Map<Integer, List<Integer>> blueInputs(MarsGame game, Player player, Card card,
                                                  BlueInputDecisions.SlotChooser chooser) {
        if (!hasCritic() || !handlesType(player, DecisionType.BLUE_INPUT)) {
            return null;
        }
        return blueInputDecisions.fillRanked(game, player, card, chooser);
    }

    /**
     * The build's input slots, decided by {@code chooser} - which the caller wires to {@link #rankBuildSlot}. Returns null
     * when the input menus are not ranked, so the caller keeps the policy's own fill.
     */
    public Map<Integer, List<Integer>> buildInputs(MarsGame game, Player player, Card card,
                                                   BuildInputDecisions.SlotChooser chooser) {
        if (!hasCritic() || !handlesType(player, DecisionType.BUILD_INPUT)) {
            return null;
        }
        return buildInputDecisions.fillRanked(game, player, card, chooser);
    }

    /**
     * Ranks one slot of a card's input by {@code V(afterstate)} of the whole build: the candidate is put into the partial
     * input, the remaining slots are filled by the policy, the card is built on a copy and the afterstate is read.
     * <p>
     * This covers the owner's list: the tag of a dynamic card decides how many times Decomposers / ViralEnhancers /
     * MarsUniversity trigger (they are asked after the tag), Decomposers' "take a card" needs enough microbes on the card,
     * MarsUniversity cannot discard the card being built, and Filter Feeders' animal follows a microbe placed on another
     * card. A candidate whose completion the engine rejects is retried with the first option of every remaining slot
     * before it is dropped, so an option is not silently lost to a bad policy completion.
     */
    public int rankBuildSlot(MarsGame game, Player player, Card card, List<BuildInputChoice> choices,
                             Map<Integer, List<Integer>> partial) {
        if (!hasCritic() || !handlesType(player, DecisionType.BUILD_INPUT) || busy.get() || choices.size() < 2) {
            return -1;
        }
        busy.set(Boolean.TRUE);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        currentNets.set(netsFor(player));
        long started = System.nanoTime();
        try {
            long seed = determinizeAfterstate && !legacyInnerSim(player)
                    ? innerMenuSeed(game, player, DecisionType.BUILD_INPUT, card.getId()) : 0L;
            return rankBuildSlotCore(game, player, card, choices, partial, seed);
        } finally {
            strongAnswer.set(Boolean.FALSE);
            busy.set(Boolean.FALSE);
            currentNets.remove();
            long slice = System.nanoTime() - started;
            nanos.addAndGet(slice);
            AgentPerfStats.recordSearch(slice);
        }
    }

    /** The build-slot ranking of {@link #rankBuildSlot} without the search setup, for in-search continuation parity. */
    private int rankBuildSlotCore(MarsGame game, Player player, Card card, List<BuildInputChoice> choices,
                                  Map<Integer, List<Integer>> partial, long seed) {
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < choices.size(); i++) {
            Float score = scoreBuildWith(game, player, card, partial, choices.get(i), true, seed);
            if (score == null) {
                score = scoreBuildWith(game, player, card, partial, choices.get(i), false, seed);
            }
            if (score != null && score > bestScore) {
                bestScore = score;
                best = i;
            }
        }
        return best;
    }

    /**
     * @param policyCompletion true: the remaining slots and the payment plan are the policy's choices; false: the first
     *                         option of every remaining slot, which is the cheap fallback when the policy's completion is
     *                         not legal for this candidate.
     */
    private Float scoreBuildWith(MarsGame game, Player player, Card card, Map<Integer, List<Integer>> partial,
                                 BuildInputChoice choice, boolean policyCompletion, long seed) {
        try {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (seed != 0L) {
                Determinizer.shuffle(copy, me.getUuid(), seed);
                recordInnerDeterminize("buildInput");
            }
            Map<Integer, List<Integer>> input = new HashMap<>(partial);
            buildInputDecisions.apply(input, choice, card);
            BuildInputDecisions.SlotChooser chooser = policyCompletion
                    ? (decision, slotChoices, slotInput, slotCard) -> innerChoice(decision)
                    : (decision, slotChoices, slotInput, slotCard) -> 0;
            Map<Integer, List<Integer>> full = buildInputDecisions.fillRanked(copy, me, card, input, chooser);
            List<BuildPaymentChoice> plans = buildPaymentDecisions.options(copy, me, card, full);
            List<com.terraforming.ares.model.payments.Payment> payments =
                    plans.get(Math.max(0, innerChoice(buildPaymentDecisions.decision(copy, me, card, plans)))).payments();
            if (card.getColor() == com.terraforming.ares.model.CardColor.GREEN) {
                aiTurnService.buildGreenProjectSync(copy, me, card.getId(), payments, full);
            } else {
                aiTurnService.buildBlueRedProjectSync(copy, me, card.getId(), payments, full);
            }
            return innerScore(copy, me);
        } catch (RuntimeException e) {
            return null;
        }
    }

    /**
     * Ranks one slot of a blue action's input by {@code V(afterstate)}: the slots already filled are replayed, the
     * candidate is applied, the remaining slots are filled by the policy, and the action is performed on the copy.
     * <p>
     * This is what "in what order do I press the actions, what do I spend, where does the microbe go" needs: the parent
     * menu ({@link DecisionType#PERFORM_BLUE_ACTION}) says which action, this says how it is executed.
     */
    public int rankBlueSlot(MarsGame game, Player player, Card card, List<BlueInputChoice> choices,
                            Map<Integer, List<Integer>> partial) {
        if (!hasCritic() || !handlesType(player, DecisionType.BLUE_INPUT) || busy.get() || choices.size() < 2) {
            return -1;
        }
        busy.set(Boolean.TRUE);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        currentNets.set(netsFor(player));
        long started = System.nanoTime();
        try {
            long seed = determinizeAfterstate && !legacyInnerSim(player)
                    ? innerMenuSeed(game, player, DecisionType.BLUE_INPUT, card.getId()) : 0L;
            return rankBlueSlotCore(game, player, card, choices, partial, seed);
        } finally {
            strongAnswer.set(Boolean.FALSE);
            busy.set(Boolean.FALSE);
            currentNets.remove();
            long slice = System.nanoTime() - started;
            nanos.addAndGet(slice);
            AgentPerfStats.recordSearch(slice);
        }
    }

    /** The blue-slot ranking of {@link #rankBlueSlot} without the search setup, for in-search continuation parity. */
    private int rankBlueSlotCore(MarsGame game, Player player, Card card, List<BlueInputChoice> choices,
                                 Map<Integer, List<Integer>> partial, long seed) {
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < choices.size(); i++) {
            try {
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(player.getUuid());
                if (seed != 0L) {
                    Determinizer.shuffle(copy, me.getUuid(), seed);
                    recordInnerDeterminize("blueInput");
                }
                Map<Integer, List<Integer>> input = new HashMap<>(partial);
                blueInputDecisions.apply(input, choices.get(i), card, me);
                Map<Integer, List<Integer>> full = blueInputDecisions.fillRanked(copy, me, card, input,
                        (decision, slotChoices, slotInput, slotCard) -> innerChoice(decision));
                aiTurnService.performBlueAction(copy, me, card.getId(), full);
                float score = innerScore(copy, me);
                if (score > bestScore) {
                    bestScore = score;
                    best = i;
                }
            } catch (RuntimeException ignored) {
                // an input the engine rejects on a copy is not a candidate for the ranking
            }
        }
        return best;
    }

    /**
     * Ranks the offered corporations (each with the input its on-built effect needs) by {@code V(afterstate)}.
     * <p>
     * The corporation is the opening commitment: it decides the starting bonus, and - as the owner put it - what the
     * mulligan keeps and what the first builds aim at (a corporation that marks an award is worth chasing that award).
     * The engine applies it synchronously in {@code PickCorporationProcessor}, so the afterstate on a copy is exact.
     * Offered once per game, so the cost is irrelevant.
     *
     * @return the index of the corporation with the best afterstate, or -1 when the search does not apply
     */
    /**
     * {@code -Dares.agent.preferCorporation=<id>}: take that corporation whenever it is offered.
     *
     * <p>Why (owner, 10/12): Austellar's +3 TR arrives rounds later and only if the cued milestone is completed, so the player's
     * own games contain almost no case of "took it and it paid" - a dead loop (no data -> no value -> no take). Forcing the pick
     * is the counterfactual arm: it is exploration, declared as such, and it exists to measure whether the commitment pays before
     * anyone spends a night teaching it.
     */
    private static final int PREFER_CORPORATION =
            Integer.parseInt(System.getProperty("ares.agent.preferCorporation", "-1"));

    public int chooseCorporation(MarsGame game, Player player, List<CorporationChoice> choices) {
        if (PREFER_CORPORATION >= 0) {
            for (int i = 0; i < choices.size(); i++) {
                if (choices.get(i).corporationId() == PREFER_CORPORATION) {
                    return i;
                }
            }
        }
        if (!hasCritic() || !handlesType(player, DecisionType.PICK_CORPORATION) || busy.get() || choices.size() < 2) {
            return -1;
        }
        busy.set(Boolean.TRUE);
        strongAnswer.set(player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        currentNets.set(netsFor(player));
        long started = System.nanoTime();
        try {
            boolean treatment = corpPlayout && treatedSeat(player);
            long menuSeed = 0L;
            if (determinizeAfterstate || treatment) {
                // ONE decision seed for the whole menu (common random numbers): every candidate is judged in the same
                // determinized worlds, never seed-per-candidate noise (Review 40).
                if (SEARCH_SEED == 0) {
                    menuSeed = ScopedRandom.nextLong();
                } else {
                    long h = SEARCH_SEED ^ SEED_SALT_SEARCH;
                    h = h * 31 + game.getTurns();
                    h = h * 31 + (player.getUuid() == null ? 0 : player.getUuid().hashCode());
                    h = h * 31 + DecisionType.PICK_CORPORATION.ordinal();
                    for (CorporationChoice c : choices) {
                        h = h * 31 + c.corporationId();
                        if (c.input() != null) {
                            h = h * 31 + c.input().hashCode();
                        }
                    }
                    menuSeed = h;
                }
                if (menuSeed == 0L) {
                    menuSeed = 1L;
                }
                if (treatment) {
                    corpDecisions.incrementAndGet();
                }
            }
            int best = -1;
            int bestBaseline = -1;
            float bestScore = Float.NEGATIVE_INFINITY;
            float bestBaselineScore = Float.NEGATIVE_INFINITY;
            int fallbacks = 0;
            for (int i = 0; i < choices.size(); i++) {
                try {
                    MarsGame copy = new MarsGame(game);
                    Player me = copy.getPlayerByUuid(player.getUuid());
                    if (determinizeAfterstate && !legacyInnerSim(player)) {
                        Determinizer.shuffle(copy, me.getUuid(), menuSeed);
                        recordInnerDeterminize("corporation");
                    }
                    CorporationChoice choice = choices.get(i);
                    pickCorporationProcessor.processTurn(new com.terraforming.ares.model.turn.CorporationChoiceTurn(
                            player.getUuid(), choice.corporationId(), choice.input()), copy);
                    settleQueuedDiscards(copy, me);
                    float baseline = innerScore(copy, me);
                    if (baseline > bestBaselineScore) {
                        bestBaselineScore = baseline;
                        bestBaseline = i;
                    }
                    float score = baseline;
                    if (treatment) {
                        corpChoices.incrementAndGet();
                        // roundScore mutates the passed copy on k == 0: play out a fresh copy of the afterstate.
                        MarsGame playout = new MarsGame(copy);
                        Player playoutMe = playout.getPlayerByUuid(player.getUuid());
                        float leaf = roundScore(playout, playoutMe, menuSeed, corpPlayoutRounds);
                        if (Float.isNaN(leaf)) {
                            fallbacks++;
                            corpFallbacks.incrementAndGet();
                        } else {
                            score = leaf;
                        }
                    }
                    if (score > bestScore) {
                        bestScore = score;
                        best = i;
                    }
                } catch (RuntimeException ignored) {
                    // a corporation the engine rejects on a copy is not a candidate for the ranking
                }
            }
            if (treatment && best >= 0 && bestBaseline >= 0 && best != bestBaseline) {
                corpChanged.incrementAndGet();
            }
            if (judgeAudit && judgeTypes.contains(DecisionType.PICK_CORPORATION)) {
                auditCorporation(game, player, choices, game.getTurns() * 31L + 17);
            }
            return best;
        } finally {
            strongAnswer.set(Boolean.FALSE);
            busy.set(Boolean.FALSE);
            currentNets.remove();
            long slice = System.nanoTime() - started;
            nanos.addAndGet(slice);
            AgentPerfStats.recordSearch(slice);
        }
    }

    /** The stop candidate id of a decision type: STANDARD_ACTION codes STOP as 0, the shared menus as 65535. */
    static int stopIdOf(DecisionType type) {
        return type == DecisionType.STANDARD_ACTION ? StandardActionDecisions.STOP : BuildCardDecisions.STOP;
    }

    static boolean isStopId(DecisionType type, int id) {
        return id == stopIdOf(type);
    }

    private int search(Decision decision, MarsGame game, Player player) {
        if (phaseMatrix && decision.type() == DecisionType.PICK_PHASE && treatedSeat(player)) {
            int matrixPick = phaseMatrixChoice(decision, game, player);
            if (matrixPick >= 0) {
                return matrixPick;
            }
        }
        if (treeTypes.contains(decision.type()) && treeAllowed(player)) {
            (treatedSeat(player) ? treeMenusTreated : treeMenusOther).incrementAndGet();
            // `tree.turn=true` is the LINE tree over several of our decisions; without it the FLAT PUCT (`treeChoice`) is the
            // tree. Before 23/11 the whole block required `tree.turn`, so `-Dares.agent.search.tree=TYPE` alone was a no-op and
            // the 71.65% "tree" run could not have used the flat tree it claimed to test (ledger row 96).
            if (treeTurn) {
                int fromTurn = treeTurnChoice(decision, game, player);
                if (fromTurn >= 0) {
                    return fromTurn;
                }
            }
            int chosen = treeChoice(decision, game, player, treeBudget);
            if (chosen >= 0) {
                return chosen;
            }
        }
        List<Candidate> options = decision.candidates();
        // STANDARD_ACTION codes its stop as kind 0, the card decisions use the shared STOP id.
        int stopId = stopIdOf(decision.type());
        boolean rankThis = rankOnly && !fullTypes.contains(decision.type())
                && !(decision.type() == DecisionType.COLLECT_INCOME && collectIncomeUsesValue(player));
        boolean debugThis = debug > 0 && decisions.get() < debug;
        // The stop candidate changes nothing: its afterstate is the current state, whose observation the decision
        // already carries. Everything else is built on a copy and scored by V(afterstate).
        float[] stopObs = decision.observation();
        long seed = nextSeed(game, player, decision);
        if (decision.type() == DecisionType.MULLIGAN) {
            mulliganDraws.set(drawMulliganCards(game, player.getUuid(), mulliganQueued.get().size() + 1, seed));
            // "Stop" is the post-stop state, not the opening hand: queued discards are replaced and the offered
            // corporations are founded exactly as every discard candidate's afterstate does. This must run also when
            // the queue is empty (first decision) or the stop baseline lacks the corporation's whole starting bonus
            // (audit L903/L912).
            float[] shifted = mulliganStopObservation(game, player, seed);
            if (shifted != null) {
                stopObs = shifted;
            }
        }
        float[] scores = new float[options.size()];
        long auditHere = -1L;
        if (judgeAudit && judgeTypes.contains(decision.type()) && judgeSample()) {
            auditHere = auditEndJudge(game, player, decision, options, seed);
        }
        // The stop's value must be on the SAME scale as the candidates (`score()` returns round(V*1000)); the plain branch used
        // raw V units while the horizon branch converted, so the comparison was "candidate vs ~0" - harmless only while the
        // critic's level is near zero, which is true for a margin critic and false for any other target (review 16, 08/12).
        // Same symmetric aggregation and milli-scale as the candidate scores: a raw own logit against symmetric
        // candidates was a mixed-unit baseline (the known caveat in L605/L791) and could not decide STOP correctly.
        float bestOfStop = matchedStopScoreForSearch(game, player, stopObs, seed);
        boolean horizonHere = horizonTurns > 0 && treatedSeat(player)
                && (horizonTypes.isEmpty() || horizonTypes.contains(decision.type()));
        if (horizonHere && horizonStop) {
            // Same horizon, same determinizations, no action applied: the honest counterfactual of "do nothing now".
            float h = horizonScore(new MarsGame(game), player, seed);
            if (!Float.isNaN(h)) {
                bestOfStop = h;
            }
        }
        if (playoutTypes.contains(decision.type())) {
            // A playout candidate is compared against a playout of the same position: V(now) would put the one-action
            // afterstate and a whole played round on one scale, which is the mismatch this mode exists to avoid.
            // MULLIGAN's stop state applies the queued discards/replacements and offered corporations first, just as
            // its discard candidates and observation baseline do (audit L903: this branch used the raw opening state).
            MarsGame stopGame = new MarsGame(game);
            if (decision.type() == DecisionType.MULLIGAN) {
                try {
                    stopGame = mulliganStopGame(game, player, seed);
                } catch (RuntimeException rejected) {
                    stopGame = new MarsGame(game);
                }
            }
            float h = roundScore(stopGame, player, seed);
            if (!Float.isNaN(h)) {
                bestOfStop = Math.round(h * 1000f);
            }
        }
        if (roundPlan && treatedSeat(player) && decision.type() == DecisionType.BUILD_CARD
                && game.getStateType() == StateType.BUILD_GREEN_PROJECTS && phaseExecutes(game, 2)) {
            MarsGame next = new MarsGame(game);
            for (Player p : next.getPlayerUuidToPlayer().values()) {
                p.setNextTurns(null);
            }
            stateTransitionService.performStateTransferFromPhase(next, 2);
            if (next.getStateType() == StateType.BUILD_BLUE_RED_PROJECTS) {
                Player meNext = next.getPlayerByUuid(player.getUuid());
                if (meNext != null) {
                    bestOfStop = Math.round(bestBlueBuildOne(next, meNext) * 1000f);
                }
            }
        }
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        int failed = 0;
        int scored = 0;
        float[] bestAfterstate = null;
        float debugBest = Float.NEGATIVE_INFINITY;
        boolean batch = batchable(decision.type());
        float[][] mineObs = batch ? new float[options.size()][] : null;
        float[][] otherObs = batch ? new float[options.size()][] : null;
        for (int i = 0; i < options.size(); i++) {
            int id = options.get(i).id();
            if (id == stopId) {
                scores[i] = bestOfStop;
                scored++;
                continue;
            }
            if (batch) {
                float[][] prepared = prepare(game, player, id, decision.type(), seed, determinizeAfterstate);
                if (prepared == null) {
                    scores[i] = Float.NEGATIVE_INFINITY;
                    failed++;
                    continue;
                }
                mineObs[i] = prepared[0];
                otherObs[i] = prepared[1];
                scored++;
                continue;
            }
            boolean drawSensitive = determinizeAfterstate && !shuffle
                    && !(fullOpponentObs && treatedSeat(player))
                    && !playoutTypes.contains(decision.type())
                    && !(horizonTurns > 0 && (horizonTypes.isEmpty() || horizonTypes.contains(decision.type())))
                    && !(phasePlayout && decision.type() == DecisionType.PICK_PHASE)
                    && !(projectBuilds && (decision.type() == DecisionType.BUILD_CARD
                                           || decision.type() == DecisionType.STANDARD_ACTION));
            if (drawSensitive) {
                MarsGame.resetDealMark();
                Integer probe = score(game, player, id, decision.type(), seed, false);
                boolean drew = MarsGame.dealMark() > 0;
                if (drew) {
                    // The action draws from the unknown deck: the probe (real order) is discarded and the candidate is
                    // judged by the average of N determinizations, so neither the real next cards nor one lucky/unlucky
                    // sample decide.
                    long sum = 0;
                    int ok = 0;
                    int n = Math.max(1, DETERMINIZE_SAMPLES);
                    for (int s = 0; s < n; s++) {
                        Integer v = score(game, player, id, decision.type(),
                                seed + (s + 1) * 0x9E3779B97F4A7C15L, true);
                        if (v != null) {
                            sum += v;
                            ok++;
                        }
                    }
                    if (ok == 0) {
                        scores[i] = Float.NEGATIVE_INFINITY;
                        failed++;
                        continue;
                    }
                    scores[i] = Math.round((double) sum / ok);
                    scored++;
                    continue;
                }
                if (probe == null) {
                    scores[i] = Float.NEGATIVE_INFINITY;
                    failed++;
                    continue;
                }
                scores[i] = probe;
                scored++;
                continue;
            }
            Integer afterstate = score(game, player, id, decision.type(), seed, determinizeAfterstate);
            if (afterstate == null) {
                scores[i] = Float.NEGATIVE_INFINITY;
                failed++;
                continue;
            }
            scores[i] = shuffle ? ScopedRandom.nextFloat() * 1000f : afterstate;
            scored++;
            if (debugThis && afterstate > debugBest) {
                debugBest = afterstate;
                bestAfterstate = lastAfterstate.get();
            }
        }
        if (debugThis && bestAfterstate != null) {
            reportDelta(stopObs, bestAfterstate);
        }
        if (batch) {
            scoreBatch(mineObs, otherObs, scores, bestOfStop);
        }
        if (failed > 0) {
            failures.addAndGet(failed);
        }
        if (scored == 0) {
            return -1;
        }
        // Two builds deep (synergies): for the two best cards by the single score, also score "A then the best other
        // card B" and keep the better of the two readings. A pair is a better estimate of a card's value than the card
        // alone when its worth is the chain it enables (one microbe that unlocks the next card), and every candidate is
        // still compared through the same quantity: the value of the position after the builds.
        boolean pairsHere = pairs;
        if (pairs && player != null && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                && !pairsOverride2.isEmpty()) {
            pairsHere = Boolean.parseBoolean(pairsOverride2);
        }
        if (pairsHere && !projectBuilds && rankThis && decision.type() == DecisionType.BUILD_CARD && options.size() > 2) {
            int pairsK = treatedSeat(player) ? pairsTop : 2;
            boolean probeHere = pairsProbe && treatedSeat(player);
            float[] prePair = probeHere ? scores.clone() : null;
            int beforeBest = bestNonStopIndex(options, scores, stopId);
            int[] top = topPairSlots(options, scores, stopId, pairsK);
            pairsMenus.incrementAndGet();
            applyPairScores(game, player, options, scores, top, seed, true);
            int afterBest = bestNonStopIndex(options, scores, stopId);
            if (beforeBest >= 0 && afterBest >= 0 && beforeBest != afterBest) {
                pairsChanged.incrementAndGet();
            }
            if (probeHere) {
                // Compare the old top-2 pair winner with the live top-K winner on the same single-card scores; the old
                // top-2 arm runs on a copy with fresh scorePair copies so the live scores are not touched.
                int[] oldTop = topPairSlots(options, prePair, stopId, 2);
                float[] oldScores = prePair.clone();
                applyPairScores(game, player, options, oldScores, oldTop, seed, false);
                int oldBest = bestNonStopIndex(options, oldScores, stopId);
                pairsProbeMenus.incrementAndGet();
                if (oldBest >= 0 && afterBest >= 0 && oldBest != afterBest) {
                    pairsProbeChanged.incrementAndGet();
                }
            }
        }
        float[] blueSingleScores = null;
        if (bluePairs && decision.type() == DecisionType.PERFORM_BLUE_ACTION) {
            if (!treatedSeat(player)) {
                // The other seat still sees blue menus in self-play (expected > 0); pair work there must be exactly 0.
                bluePairOtherBlueMenus.incrementAndGet();
            } else {
                bluePairTreatedMenus.incrementAndGet();
                if (rankThis) {
                    blueSingleScores = scores.clone();
                    scoreBluePairs(game, player, options, scores, stopId, seed);
                }
            }
        }
        int bestCard = -1;
        float bestCardScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < scores.length; i++) {
            if (options.get(i).id() != stopId && scores[i] > bestCardScore) {
                bestCardScore = scores[i];
                bestCard = i;
            }
        }
        for (int i = 0; i < scores.length; i++) {
            if (scores[i] > bestScore) {
                bestScore = scores[i];
                best = i;
            }
        }
        int policy = neuralPolicy.choose(decision, strongAnswer.get());
        if (rankThis) {
            int tied = policyTieBreak(player, decision.type(), options, scores, bestCard, policy, stopId);
            if (tied != bestCard) {
                bestCard = tied;
                bestCardScore = scores[tied];
            }
        }
        if (blueSingleScores != null) {
            // Actual returned-choice liveness: policy-STOP menus cannot be counted as changed (the policy keeps the
            // action there), so compare through the same rankThis return logic on single-ply vs pair scores.
            int preIdx = blueReturnedIndex(options, blueSingleScores, bestOfStop, policy, decision, player, stopId);
            int postIdx = blueReturnedIndex(options, scores, bestOfStop, policy, decision, player, stopId);
            int preId = preIdx >= 0 && preIdx < options.size() ? options.get(preIdx).id() : Integer.MIN_VALUE;
            int postId = postIdx >= 0 && postIdx < options.size() ? options.get(postIdx).id() : Integer.MIN_VALUE;
            if (preId != postId) {
                bluePairChanged.incrementAndGet();
            }
        }
        // The ranking is a policy-improvement target: record the final search scores for THIS scored menu even when
        // rankThis returns the policy STOP (or no non-stop card) early. Publishing after those early returns censored
        // every policy-STOP row and 719 guaranteed-free blue rows (Review 49). Scores, return values and policy calls
        // are unchanged; this is instrumentation-only.
        if (!models.isEmpty()) {
            SearchScores.put(decision, scores.clone());
        }
        // Ranking mode: V only re-ranks the cards, the policy keeps the build-or-stop decision. The afterstate of a build
        // is off the distribution V was trained on (a state between two decisions, building inside one action attempt),
        // so V(s) and V(after build) are not on one scale; card against card is a fair comparison.
        if (rankThis) {
            // Round 31 fail-loud gate: the unvalidated live blue V-STOP override from c6884482 is default OFF
            // (rollback to policy-decides/pre-hotfix blue STOP decision behavior; matched-milli unit fix and VALUE
            // action ranking remain). With ares.agent.search.blueStopValueGate=true it preserves the historical
            // strict bestOfStop > bestCardScore override, scoped to treatedSeat(player). Counters are liveness only
            // and do not alter scores, RNG, policy or return values except the explicit ON branch.
            if (decision.type() == DecisionType.PERFORM_BLUE_ACTION && options.size() >= 2) {
                int stopIdx = -1;
                for (int i = 0; i < options.size(); i++) {
                    if (options.get(i).id() == stopId) {
                        stopIdx = i;
                        break;
                    }
                }
                if (stopIdx >= 0) {
                    boolean wouldStop = bestOfStop > bestCardScore;
                    boolean gateActive = blueStopValueGate && treatedSeat(player);
                    if (gateActive) {
                        blueStopGateOnMenus.incrementAndGet();
                        if (wouldStop) {
                            blueStopGateOnStops.incrementAndGet();
                            decisions.incrementAndGet();
                            candidates.addAndGet(scored);
                            stops.incrementAndGet();
                            return stopIdx;
                        }
                    } else {
                        blueStopGateOffMenus.incrementAndGet();
                        if (wouldStop) {
                            blueStopGateOffWouldStops.incrementAndGet();
                        }
                    }
                }
            }
            if (bestCard >= 0) {
                menuDecisions.incrementAndGet();
            }
            if (policy < 0 || options.get(policy).id() == stopId) {
                if (bestCard >= 0 && policy >= 0) {
                    policyStops.incrementAndGet();
                }
                // mustBuild: the diagnosis is that the policy HOARDS (it collects income and then declines ~40% of the
                // build opportunities), while the opponent that beats it converts every credit into cards. With this flag
                // the ranking decides even when the policy wants to stop: build the best card if one is available.
                float margin = stopMargins.getOrDefault(decision.type(), stopMargin);
                boolean marginSaysBuild = margin > 0f && bestCard >= 0
                        && bestCardScore - bestOfStop > margin;
                // "the removal is free, so the card is junk": the gap is zero (within float noise) rather than positive.
                boolean gated = gatesMenu(decision.type(), player) && bestCard >= 0;
                // The margin is a REQUIRED ADVANTAGE, not a tolerance: discard only when removing the card improves V by
                // more than the noise of the comparison. The gate compares the MAX over ~10 noisy candidates against one
                // baseline, and a maximum of ten noisy estimates is biased upward (measured mean +0.18 logit at zero true
                // effect), so a threshold of 0 fires almost always. A negative margin would accept a removal that costs
                // that much; the default 0 is the owner's literal rule "it costs me nothing".
                float menuMargin = junkMargins.getOrDefault(decision.type(), junkMargin);
                if (JUNK_MARGIN2 != null && player != null && player.getDifficulty() != null
                        && player.getDifficulty().isStrongAgent()) {
                    menuMargin = JUNK_MARGIN2;
                }
                boolean freeRemoval = gated && bestCardScore >= bestOfStop + menuMargin;
                if (gated && debugJunk) {
                    long gap = Math.round(bestCardScore - bestOfStop);
                    junkSamples.incrementAndGet();
                    junkSum.addAndGet(gap);
                    if (freeRemoval) {
                        junkFree.incrementAndGet();
                    }
                    junkMin.accumulateAndGet(gap, Math::min);
                    junkMax.accumulateAndGet(gap, Math::max);
                    long[] slot = junkByType.computeIfAbsent(decision.type(),
                            key -> new long[]{0, 0, 0, Long.MAX_VALUE, Long.MIN_VALUE});
                    synchronized (slot) {
                        slot[0]++;
                        slot[2] += gap;
                        if (freeRemoval) {
                            slot[1]++;
                        }
                        slot[3] = Math.min(slot[3], gap);
                        slot[4] = Math.max(slot[4], gap);
                    }
                }
                if ((!mustBuild && !marginSaysBuild && !freeRemoval) || bestCard < 0) {
                    return policy;
                }
            }
            if (bestCard < 0) {
                return policy;
            }
            // The critic re-orders the menu, but for the hand menus the *policy's* candidate is kept: it is the only one of
            // the two that can see which card is which. The critic still had its say above - it decided that acting is
            // worth it at all.
            best = policyChoiceTypes.contains(decision.type()) ? policy : bestCard;
        }
        decisions.incrementAndGet();
        candidates.addAndGet(scored);
        if (options.get(best).id() == stopId && options.size() > 1) {
            stops.incrementAndGet();
        }
        float bestBuild = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < options.size(); i++) {
            if (options.get(i).id() != stopId && scores[i] > bestBuild) {
                bestBuild = scores[i];
            }
        }
        if (bestBuild > Float.NEGATIVE_INFINITY) {
            gainSum.addAndGet(Math.round((bestBuild - bestOfStop) * 1000f));
        }
        if (policy != best) {
            disagreements.incrementAndGet();
        }
        if (auditHere > 0 && JudgeDump.enabled()) {
            dumpJudgeRow(auditHere, game, player, decision, options, scores, best, policy, seed);
        }
        return best;
    }

    /** The per-decision audit sample: 0 disables it, 1 audits everything (the old behaviour). */
    private boolean judgeSample() {
        return judgeSample > 0.0 && java.util.concurrent.ThreadLocalRandom.current().nextDouble() < judgeSample;
    }

    /**
     * Writes the P0 dump line at the choice point, where the live pick, the policy's pick and the top-two gap exist.
     * The audit itself runs before the score loop and cannot know them; it leaves the margins and the phase-start
     * values under the audit id, which is the same join key the {@code [TREE-PICK]} lines use.
     */
    private void dumpJudgeRow(long auditId, MarsGame game, Player player, Decision decision,
                              List<Candidate> options, float[] scores, int best, int policy, long seed) {
        float[][] margins = judgeMargins.remove(auditId);
        float[] values = judgeValues.remove(auditId);
        float[] scores2 = judgeScores2.remove(auditId);
        if (margins == null || values == null || best < 0 || best >= options.size()) {
            return;
        }
        int pick2 = -1;
        if (scores2 != null) {
            float best2 = Float.NEGATIVE_INFINITY;
            for (int c = 0; c < scores2.length; c++) {
                if (scores2[c] > best2) {
                    best2 = scores2[c];
                    pick2 = c;
                }
            }
        }
        int argmaxV = -1;
        float bestV = Float.NEGATIVE_INFINITY;
        for (int c = 0; c < values.length; c++) {
            if (values[c] > bestV) {
                bestV = values[c];
                argmaxV = c;
            }
        }
        float top1 = Float.NEGATIVE_INFINITY;
        float top2 = Float.NEGATIVE_INFINITY;
        for (float value : scores) {
            if (!Float.isFinite(value)) {
                continue;
            }
            if (value > top1) {
                top2 = top1;
                top1 = value;
            } else if (value > top2) {
                top2 = value;
            }
        }
        int top2Gap = top1 == Float.NEGATIVE_INFINITY ? Integer.MIN_VALUE : Math.round(top1 - top2);
        String gameKey = game.getId() != null ? String.valueOf(game.getId()) : "h" + System.identityHashCode(game);
        int policyId = policy >= 0 && policy < options.size() ? options.get(policy).id() : -1;
        try {
            JudgeDump.current().row(gameKey, player.getUuid(), game.getTurns(), auditId, phasePlayout,
                    options.get(best).id(), policyId, argmaxV >= 0 ? options.get(argmaxV).id() : -1, top2Gap, seed,
                    pick2 >= 0 ? options.get(pick2).id() : -1, scores2,
                    options, values, margins, observationBuilder.build(game, player));
        } catch (RuntimeException e) {
            // A dump row that fails must not change the game; it is loud, once per failure class.
            System.out.println("[JUDGE-DUMP] row failed: " + e.getClass().getSimpleName() + ": " + e.getMessage());
        }
    }

    /**
     * Scores a whole menu in one pass per critic: the candidates' afterstate observations are collected first and then
     * evaluated together, so the weight block is read once instead of once per candidate (see
     * {@link MlpValueModel#batchLogits}). Returns null when the menu cannot be batched (a path that needs playouts).
     */
    private boolean batchable(DecisionType type) {
        // Outcome critics must go through the single-candidate path: it maps terminal afterstates to the bounded outcome
        // utility, while the batch path only evaluates the critic on the observation (audit L903).
        return BATCH
                && horizonTurns == 0 && !phasePlayout && !projectBuilds && !shuffle && !roundPlan
                && type != DecisionType.PICK_PHASE
                && !"outcome".equals(criticTarget(nets()));
    }

    /** The afterstate observations of one candidate: {mine, opponent's public view or null}. */
    private float[][] prepare(MarsGame game, Player player, int cardId, DecisionType type, long seed, boolean determinize) {
        try {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (determinize && !skipDeterminizationDiagnostic.get()) {
                Determinizer.shuffle(copy, me.getUuid(), seed);
            }
            if (!applyOn(copy, me, cardId, type, seed)) {
                if (DEBUG_UNUSABLE && DEBUG_UNUSABLE_SEEN.incrementAndGet() <= 500) {
                    System.out.println("[UNUSABLE-FALSE] " + type + " id=" + cardId);
                }
                return null;
            }
            copy.refreshMilestonesForValuation(marsContext(copy, me));
            float[] mine = observationBuilder.build(copy, me);
            float[] other = null;
            if (symmetric) {
                Player opponent = otherPlayer(copy, me);
                if (opponent != null) {
                    other = opponentObservation(copy, me, opponent,
                            determinize && !skipDeterminizationDiagnostic.get());
                }
            }
            return new float[][]{mine, other};
        } catch (RuntimeException e) {
            if (DEBUG_UNUSABLE && DEBUG_UNUSABLE_SEEN.incrementAndGet() <= 300) {
                System.out.println("[UNUSABLE] " + type + " id=" + cardId + " " + e.getClass().getSimpleName()
                        + ": " + e.getMessage());
            }
            return null;
        }
    }

    /** The menu scored in batch: one forward pass per critic over all usable candidates. */
    private void scoreBatch(float[][] mine, float[][] other, float[] scores, float stopScore) {
        List<MlpValueModel> nets = nets();
        int count = 0;
        for (float[] obs : mine) {
            if (obs != null) {
                count++;
            }
        }
        if (count == 0) {
            return;
        }
        float[][] compactMine = new float[count][];
        float[][] compactOther = new float[count][];
        int[] slot = new int[count];
        int at = 0;
        for (int i = 0; i < mine.length; i++) {
            if (mine[i] != null) {
                compactMine[at] = mine[i];
                compactOther[at] = other[i];
                slot[at] = i;
                at++;
            }
        }
        for (MlpValueModel model : nets) {
            float[] mineLogits = model.batchLogits(compactMine, count);
            float[] otherLogits = null;
            boolean needOther = symmetric && compactOther[0] != null;
            if (needOther) {
                otherLogits = model.batchLogits(compactOther, count);
            }
            for (int k = 0; k < count; k++) {
                float value = needOther ? (mineLogits[k] - currentOpponentWeight() * otherLogits[k]) * 0.5f : mineLogits[k];
                // The one-candidate path returns Math.round(V * 1000) and the pair logic compares raw numbers, so the
                // batch path must use the same scale - mixing them silently made every pair outrank every batch score
                // (measured: 8.4% instead of 44%, 2026-11-16).
                scores[slot[k]] += Math.round(value * 1000f) / (float) nets.size();
            }
        }
    }

    /** Applies one candidate's effect to a copy. Divided out of {@link #score} so the batch path can reuse it. */
    /** Public for the counterfactual tools (`selfplay`): the same application the search uses to score a candidate. */
    public boolean applyOn(MarsGame copy, Player me, int id, DecisionType type, long seed) {
        boolean legacy = legacyApplyRng && treatedSeat(me);
        if (legacy) {
            long n = legacyApplyRngHits.incrementAndGet();
            if (n <= 5 || n % 20000 == 0) {
                System.out.println("[LEGACY-APPLY-RNG] hits=" + n);
            }
        }
        boolean pinned = !legacy && determinizeAfterstate;
        java.util.Random previous = pinned
                ? ScopedRandom.push(new java.util.Random(seed ^ APPLY_RNG_SALT)) : null;
        if (pinned) {
            long n = applyRngHits.incrementAndGet();
            if (n <= 5 || n % 20000 == 0) {
                System.out.println("[APPLY-RNG] hits=" + n);
            }
        }
        try {
            return applyOnCore(copy, me, id, type, seed);
        } finally {
            if (pinned) {
                ScopedRandom.pop(previous);
            }
        }
    }

    /** Candidate application implementation; the public wrapper pins ScopedRandom under determinize. */
    private boolean applyOnCore(MarsGame copy, Player me, int id, DecisionType type, long seed) {
        Card candidate = type == DecisionType.STANDARD_ACTION ? null : cardService.getCard(id);
        if (type == DecisionType.STANDARD_ACTION) {
            if (legacyStandardInfra && treatedSeat(me)
                    && (id == StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS
                        || id == StandardActionDecisions.INCREASE_INFRASTRUCTURE_HEAT
                        || id == StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS
                        || id == StandardActionDecisions.SP_INFRASTRUCTURE_HEAT)) {
                long n = legacyStandardInfraHits.incrementAndGet();
                if (n <= 5 || n % 20000 == 0) {
                    System.out.println("[LEGACY-INFRA] hits=" + n);
                }
                return false;
            }
            switch (id) {
                case StandardActionDecisions.EXCHANGE_ONE_HEAT -> aiTurnService.exchangeHeat(copy, me, 1);
                case StandardActionDecisions.PLANT_FOREST -> aiTurnService.plantForest(copy, me);
                case StandardActionDecisions.INCREASE_TEMPERATURE -> aiTurnService.increaseTemperature(copy, me);
                case StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS ->
                        aiTurnService.increaseInfrastructure(me, copy, Map.of());
                case StandardActionDecisions.INCREASE_INFRASTRUCTURE_HEAT ->
                        aiTurnService.increaseInfrastructure(me, copy,
                                Map.of(com.terraforming.ares.model.InputFlag.CARGO_SHIPS.getId(),
                                        List.of(com.terraforming.ares.model.InputFlag.CARGO_SHIPS_HEAT.getId())));
                case StandardActionDecisions.SP_OCEAN -> aiTurnService.standardProjectTurn(copy, me, StandardProjectType.OCEAN);
                case StandardActionDecisions.SP_FOREST -> aiTurnService.standardProjectTurn(copy, me, StandardProjectType.FOREST);
                case StandardActionDecisions.SP_TEMPERATURE ->
                        aiTurnService.standardProjectTurn(copy, me, StandardProjectType.TEMPERATURE);
                case StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS ->
                        aiTurnService.standardProjectTurn(copy, me, StandardProjectType.INFRASTRUCTURE, Map.of());
                case StandardActionDecisions.SP_INFRASTRUCTURE_HEAT ->
                        aiTurnService.standardProjectTurn(copy, me, StandardProjectType.INFRASTRUCTURE,
                                Map.of(com.terraforming.ares.model.InputFlag.CARGO_SHIPS.getId(),
                                        List.of(com.terraforming.ares.model.InputFlag.CARGO_SHIPS_HEAT.getId())));
                default -> {
                    return false;
                }
            }
            return true;
        }
        if (type == DecisionType.PERFORM_BLUE_ACTION) {
            Map<Integer, List<Integer>> input;
            if (liveCompletion && treatedSeat(me)) {
                long n = liveCompletionBlueActions.incrementAndGet();
                if (handlesType(me, DecisionType.BLUE_INPUT)) {
                    input = blueInputDecisions.fillRanked(copy, me, candidate,
                            (decision, choices, partial, slotCard) -> {
                                if (choices.size() < 2) {
                                    return innerChoice(decision);
                                }
                                liveCompletionBlueSlots.incrementAndGet();
                                int ranked = rankBlueSlotCore(copy, me, slotCard, choices, partial, 0L);
                                return ranked >= 0 ? ranked : innerChoice(decision);
                            });
                } else {
                    // No BLUE_INPUT authority: the live player falls back to the policy, not the SMART helper.
                    input = blueInputDecisions.fill(copy, me, candidate, this::innerChoice);
                }
                if (n <= 5 || n % 100 == 0) {
                    System.out.println("[COMPLETION] blueActions=" + n + " blueSlots=" + liveCompletionBlueSlots.get()
                            + " builds=" + liveCompletionBuilds.get() + " payMulti=" + liveCompletionPayments.get());
                }
            } else {
                boolean fallback = blueInputFallback;
                if (me != null && me.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                        && !blueInputFallback2.isEmpty()) {
                    fallback = Boolean.parseBoolean(blueInputFallback2);
                }
                com.terraforming.ares.services.ai.dto.ActionInputParamsResponse smart = null;
                try {
                    smart = actionHelper.getActionInputParamsForSmart(copy, me, candidate);
                } catch (RuntimeException e) {
                    if (!fallback) {
                        throw e;
                    }
                }
                boolean needsInput = candidate != null && candidate.getCardMetadata() != null
                        && !candidate.getCardMetadata().getActionsInputData().isEmpty();
                if (fallback && (smart == null || !smart.isMakeAction() || (smart.getInputParams() == null && needsInput))) {
                    input = blueInputDecisions.fillRanked(copy, me, candidate,
                            (decision, choices, partial, slotCard) -> {
                                if (choices.size() < 2) {
                                    return innerChoice(decision);
                                }
                                int ranked = rankBlueSlotCore(copy, me, slotCard, choices, partial, 0L);
                                return ranked >= 0 ? ranked : innerChoice(decision);
                            });
                } else {
                    input = smart == null ? null : smart.getInputParams();
                }
            }
            aiTurnService.performBlueAction(copy, me, id, input);
            return true;
        }
        if (type == DecisionType.MULLIGAN) {
            // The true counterfactual of the k-th discard: the cards already queued by the loop leave the hand too, and the
            // engine deals as many replacements as the whole set. Modelling only the candidate kept the queued cards in the
            // copy's hand, so every step looked as good as the first.
            applyMulligan(me, copy, id);
            return true;
        }
        if (type == DecisionType.UNMI_RT) {
            // +1 TR for 6 MC: no afterstate of its own beyond the TR and the money, so the sync turn is the whole effect.
            aiTurnService.unmiRtCorporationTurnSync(copy, me);
            return true;
        }
        if (type == DecisionType.COLLECT_INCOME) {
            // The phase-4 double-produce: pay the chosen green card's income a second time. Applied through the engine's
            // own processor, because the turn itself is asynchronous and would never run on a copy.
            collectIncomeTurnProcessor.processTurn(
                    new com.terraforming.ares.model.turn.CollectIncomeTurn(me.getUuid(), id), copy);
            return true;
        }
        if (isGiveUpCard(type)) {
            me.getHand().removeCard(id);
            // The engine pays for a sold card (SellCardsGenericTurnProcessor: 3 MC, +1 for each of the two special
            // effects). The simulation only removed the card, so selling looked like a pure loss to the critic - the
            // opposite of the game, where selling is a money-for-cards trade.
            if (type == DecisionType.SELL_CARDS || type == DecisionType.SELL_CARDS_LAST_ROUND) {
                // KNOWN BIAS (review 23) by default: the deployed afterstate pays a flat 3 MC while the engine pays
                // `getCardPrice` (3 MC plus the sell-price effects). exactSalePrice=true (treated seat only, diagnostic)
                // uses the real engine payout (L1047) so a pilot can isolate the bias without changing default play.
                if (exactSalePrice && treatedSeat(me)) {
                    int exactPrice = new com.terraforming.ares.services.SpecialEffectsService(cardService).getCardPrice(me);
                    long hits = exactSalePriceHits.incrementAndGet();
                    if (exactPrice != 3) {
                        exactSalePremiumHits.incrementAndGet();
                    }
                    if (hits <= 5 || hits % 20000 == 0) {
                        System.out.println("[EXACT-SALE] hits=" + hits + " premiumHits=" + exactSalePremiumHits.get()
                                + " price=" + exactPrice);
                    }
                    me.setMc(me.getMc() + exactPrice);
                } else {
                    me.setMc(me.getMc() + 3);
                }
            }
            return true;
        }
        if (type == DecisionType.PICK_PHASE) {
            applyPhaseChoice(copy, me, id, seed);
            return true;
        }
        if (type == DecisionType.BUILD_CARD) {
            applyBuild(copy, me, id);
            return true;
        }
        if (type == DecisionType.DRAFT_CARDS) {
            // The draft was the ONE menu the judge audit could not see: `applyOn` had no branch for it, so every candidate came
            // back NaN and the audit printed `na` (08/12). Taking the card into the hand is the whole difference between the
            // candidates - the cards not taken are discarded in every world.
            me.getHand().addCard(id);
            return true;
        }
        return false;
    }

    /** Applies one candidate to a copy and returns V(afterstate) as a logit, or null when the move is not applicable. */
    private Integer score(MarsGame game, Player player, int cardId, DecisionType type, long seed, boolean determinize) {
        try {
            if (type == DecisionType.BUILD_CARD && CardPreference.configured()) {
                CardPreference.SEARCH_SCORE.increment();
                if (PREFERENCE_HITS.getAndIncrement() < 5) {
                    System.out.printf("[PREF-DBG] search build cardId=%d plan=%d prefers=%b%n",
                            cardId, PlanCodes.code(player), CardPreference.prefers(player, cardId));
                }
            }
            if (type == DecisionType.BUILD_CARD && CardPreference.prefers(player, cardId)) {
                CardPreference.SEARCH_FORCED.increment();
                if (PREFERENCE_HITS.getAndIncrement() < 5) {
                    System.out.printf("[PREF] forced card %d (plan %d)%n", cardId, PlanCodes.code(player));
                }
                // The decision-gap arm (L374): the search owns BUILD_CARD in the deployed flags, so a preference wired only
                // into the policy path never reaches the menu (the first arm produced identical build distributions in both
                // halves). The forcing score is inside the integer range and above any real logit.
                return Integer.MAX_VALUE / 4;
            }
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (determinize && !skipDeterminizationDiagnostic.get()) {
                Determinizer.shuffle(copy, me.getUuid(), seed);
            } else if (determinize) {
                determinizationSkips.incrementAndGet();
            }
            // ONE dispatcher for both paths. The second copy of this switch was the bug found on 18/11: a type added to
            // applyOn alone (MULLIGAN) scored as "no opinion" here, so the mulligan menu answered stop in 100% of rows, and
            // UNMI_RT / COLLECT_INCOME were missing here for the same reason. The batch path was slower and is off by
            // default, so this one is the live one - it must not be the less complete one.
            if (!applyOn(copy, me, cardId, type, seed)) {
                if (DEBUG_UNUSABLE && DEBUG_UNUSABLE_SEEN.incrementAndGet() <= 500) {
                    System.out.println("[UNUSABLE-FALSE] " + type + " id=" + cardId);
                }
                return null;
            }
            // The milestone the candidate just completed must be VISIBLE to the critic (owner, 09/12): the engine assigns
            // milestones only at a state change, so a mid-phase afterstate otherwise scores the card as if the +3 did not exist.
            copy.refreshMilestonesForValuation(marsContext(copy, me));
            if (copy.gameEndCondition()) {
                // The action ends the game, so its value is the FINAL result, not V(a hypothetical continuation):
                // a margin critic cannot know the next state is terminal, and it was measured preferring NOT to end
                // (V(before) 0.9229 against V(after the last ocean) 0.9208: the ocean costs 3 MC and pays one point).
                // Use the current critics' units: margin/20 for margin critics, the bounded outcome advantage for
                // outcome critics (audit L903). Checked before the projection branch: ending the game is terminal, so
                // there is nothing to project forward.
                return Math.round(terminalValue(copy, me, seed) * 1000f);
            }
            if (roundPlan && treatedSeat(player) && type == DecisionType.BUILD_CARD
                    && game.getStateType() == StateType.BUILD_GREEN_PROJECTS && phaseExecutes(game, 2)) {
                MarsGame next = new MarsGame(copy);
                for (Player p : next.getPlayerUuidToPlayer().values()) {
                    p.setNextTurns(null);
                }
                stateTransitionService.performStateTransferFromPhase(next, 2);
                if (next.getStateType() == StateType.BUILD_BLUE_RED_PROJECTS) {
                    Player meNext = next.getPlayerByUuid(me.getUuid());
                    if (meNext != null) {
                        float leaf = bestBlueBuildOne(next, meNext);
                        long hits = ROUND_PLAN_HITS.incrementAndGet();
                        if (hits <= 5 || hits % 500 == 0) {
                            System.out.println("[ROUND-PLAN] hits=" + hits + " card=" + cardId
                                    + " leaf=" + String.format(java.util.Locale.ROOT, "%.4f", leaf));
                        }
                        return Math.round(leaf * 1000f);
                    }
                }
            }
            if (terminalWindow > 0f && treatedSeat(me)
                    && (type == DecisionType.PICK_PHASE || type == DecisionType.STANDARD_ACTION
                        || type == DecisionType.BUILD_CARD)) {
                float[] windowObs = observationBuilder.build(copy, me);
                float maxLeft = Math.max(windowObs[0], Math.max(windowObs[1], windowObs[2]));
                if (Float.isFinite(maxLeft) && maxLeft <= terminalWindow) {
                    terminalSeen.incrementAndGet();
                    long started = System.nanoTime();
                    boolean outcomeWindow = outcomeUtility();
                    float sum = 0f;
                    int ok = 0;
                    for (int k = 0; k < terminalWorlds; k++) {
                        float margin = endMargin(copy, me.getUuid(), seed + k);
                        if (!Float.isNaN(margin)) {
                            sum += outcomeWindow ? terminalUtility(margin) : margin;
                            ok++;
                        }
                    }
                    if (ok > 0) {
                        long fired = terminalFired.incrementAndGet();
                        terminalNanos.addAndGet(System.nanoTime() - started);
                        if (fired == 1 || fired % 500 == 0) {
                            System.out.println("[TERMINAL] window=" + terminalWindow + " seen=" + terminalSeen.get()
                                    + " fired=" + fired + " ms=" + (terminalNanos.get() / 1_000_000L));
                        }
                        float mineTerminal = outcomeWindow ? sum / ok : sum / ok / 20f;
                        if (type == DecisionType.PICK_PHASE) {
                            mineTerminal += phaseBias.getOrDefault(cardId, 0f);
                        }
                        return Math.round(mineTerminal * 1000f);
                    }
                }
            }
            if (projectBuilds && treatedSeat(me)
                    && (type == DecisionType.BUILD_CARD || type == DecisionType.STANDARD_ACTION)) {
                // Read the value at the player's next decision instead of at the mid-turn afterstate.
                float projected = projectToNextDecision(copy, me, seed);
                return Float.isNaN(projected) ? null : Math.round(projected * 1000f);
            }
            float[] observation = observationBuilder.build(copy, me);
            lastAfterstate.set(observation);
            float mine;
            boolean horizonThis = horizonTurns > 0
                    && (horizonTypes.isEmpty() || horizonTypes.contains(type));
            // The seat gate must reach EVERY treatment (08/12). Before this line `playout` and `projectBuilds` were global
            // even when `search.seat`/`treatPolicy` was set, so every cell that called itself "on one seat" treated both and
            // read ~50 % whatever the lever did (the same class as L588; L526/L527/L529/L531 inherited it).
            // The GLOBAL set is the champion's own behaviour and stays global (a seat gate here would strip the mulligan
            // playout from the control seat and confound every "add a playout type" cell). Only the additive set is one-seated.
            if (playoutTypes.contains(type) || (playoutExtraTypes.contains(type) && treatedSeat(me))) {
                mine = roundScore(copy, me, seed);
                if (Float.isNaN(mine)) {
                    return null;
                }
            } else if (horizonThis) {
                mine = horizonScore(copy, me, seed);
            } else if (phasePlayout && type == DecisionType.PICK_PHASE) {
                if (planProbe) {
                    planProbePhase.set(cardId);
                    planProbeSeat.set(me.getUuid());
                }
                try {
                    mine = roundScore(copy, me, seed);
                } finally {
                    planProbePhase.remove();
                    planProbeSeat.remove();
                }
            } else {
                mine = valueAt(copy, me, observation, determinize);
            }
            if (type == DecisionType.PICK_PHASE) {
                mine += phaseBias.getOrDefault(cardId, 0f);
            }
            return Math.round(mine * 1000f);
        } catch (RuntimeException e) {
            boolean report = (debug > 0 && failures.get() < 8
                    && (type == DecisionType.STANDARD_ACTION || type == DecisionType.PICK_PHASE))
                    || (debugJunk && junkGateTypes.contains(type) && failures.get() < 4);
            if (report) {
                failures.incrementAndGet();
                System.out.println("[SEARCH-DEBUG] " + type + " " + cardId + " failed: "
                        + e.getClass().getSimpleName() + ": " + e.getMessage());
                e.printStackTrace(System.out);
            }
            if (DEBUG_UNUSABLE && DEBUG_UNUSABLE_SEEN.incrementAndGet() <= 500) {
                System.out.println("[UNUSABLE] " + type + " id=" + cardId + " " + e.getClass().getSimpleName()
                        + ": " + e.getMessage() + " at " + (e.getStackTrace().length > 0 ? e.getStackTrace()[0] : "?"));
            }
            return null;
        }
    }


    /** Thrown from the per-step callback to stop a playout at the horizon; never leaves the search thread. */
    private static final class StopPlayout extends RuntimeException {
        StopPlayout() {
            super(null, null, false, false);
        }
    }

    /** Decisions whose candidate is a card that leaves the hand: draft, discard, selling. */
    /**
     * The mulligan's "stop" baseline: the hand with the queued cards already replaced (the engine does this when the player
     * says stop), so the gate compares two hands of the same size and content shape.
     */
    private float[] mulliganStopObservation(MarsGame game, Player player, long seed) {
        try {
            MarsGame copy = mulliganStopGame(game, player, seed);
            Player me = copy.getPlayerByUuid(player.getUuid());
            return observationBuilder.build(copy, me);
        } catch (RuntimeException e) {
            return null;
        }
    }

    /**
     * The post-STOP mulligan state: queued discards leave the hand, the first {@code queued.size()} sampled draws enter,
     * and the offered corporations are founded for both seats. Shared by the observation baseline and the playout STOP
     * baseline so both compare the same state as the discard afterstates (audit L903/L912).
     */
    private MarsGame mulliganStopGame(MarsGame game, Player player) {
        long seed = determinizeAfterstate ? innerMenuSeed(game, player, DecisionType.MULLIGAN, 0) : 0L;
        return mulliganStopGame(game, player, seed);
    }

    private MarsGame mulliganStopGame(MarsGame game, Player player, long seed) {
        MarsGame copy = new MarsGame(game);
        Player me = copy.getPlayerByUuid(player.getUuid());
        if (determinizeAfterstate && !legacyInnerSim(me)) {
            Determinizer.shuffle(copy, me.getUuid(), seed);
            recordInnerDeterminize("mulliganStop");
        }
        List<Integer> queued = mulliganQueued.get();
        for (int id : queued) {
            if (me.getHand().getCards().contains(id)) {
                me.getHand().removeCard(id);
            }
        }
        List<Integer> draws = mulliganDraws.get();
        if (!queued.isEmpty()) {
            int count = Math.min(queued.size(), draws.size());
            if (count > 0) {
                List<Integer> added = new ArrayList<>(draws.subList(0, count));
                me.getHand().addCards(added);
                if (legacyInnerSim(me)) {
                    // diagnostic legacy path: duplicated replacement left in deck
                } else {
                    for (int id : added) {
                        removeOneFromProjectsDeck(copy, id);
                    }
                }
            } else {
                me.getHand().addCards(cardService.dealCards(copy, queued.size()));
            }
        }
        // The baseline must found a corporation too: a candidate afterstate that has one and a stop baseline that does
        // not differ by the corporation's whole starting bonus, and every discard would look free.
        applyOfferedCorporations(copy, me);
        return copy;
    }

    /** A sampled replacement is dealt from the projects deck; remove one copy so the simulated deck does not duplicate it. */
    private static void removeOneFromProjectsDeck(MarsGame copy, int cardId) {
        if (copy == null || copy.getProjectsDeck() == null || copy.getProjectsDeck().getCards() == null) {
            return;
        }
        List<Integer> deck = copy.getProjectsDeck().getCards();
        for (int i = 0; i < deck.size(); i++) {
            Integer id = deck.get(i);
            if (id != null && id.intValue() == cardId) {
                deck.remove(i);
                return;
            }
        }
    }

    /** The replacement cards of this decision, drawn from a copy so the real deck is untouched. */
    private List<Integer> drawMulliganCards(MarsGame game, String uuid, int count, long seed) {
        if (count <= 0) {
            return List.of();
        }
        try {
            MarsGame copy = new MarsGame(game);
            if (determinizeAfterstate) {
                Determinizer.shuffle(copy, uuid, seed);
            }
            return List.copyOf(cardService.dealCards(copy, count));
        } catch (RuntimeException e) {
            return List.of();
        }
    }

    /**
     * The mulligan's afterstate: the hand without the queued cards and the candidate, plus as many random replacements as
     * the whole set. The engine applies exactly this when the player stops.
     */
    private void applyMulligan(Player me, MarsGame copy, int candidateId) {
        List<Integer> queued = mulliganQueued.get();
        for (int id : queued) {
            if (me.getHand().getCards().contains(id)) {
                // The queue is a per-thread context; an id left over from another position must not be "removed" while
                // its replacement is still drawn, which would grow the hand by the difference.
                me.getHand().removeCard(id);
            }
        }
        me.getHand().removeCard(candidateId);
        List<Integer> draws = mulliganDraws.get();
        if (draws.size() >= queued.size() + 1) {
            // Exactly as many as the set discards: the list is a per-thread sample and a stale one (from a previous
            // decision on the same thread, or a different discard count) must not add extra cards to the hand.
            List<Integer> added = new ArrayList<>(draws.subList(0, queued.size() + 1));
            me.getHand().addCards(added);
            if (legacyInnerSim(me)) {
                // diagnostic legacy path: duplicated replacement left in deck
            } else {
                for (int id : added) {
                    removeOneFromProjectsDeck(copy, id);
                }
            }
        } else {
            // No sampled set (a decision that never went through search): fall back to the engine's own draw.
            me.getHand().addCards(cardService.dealCards(copy, queued.size() + 1));
        }
        applyOfferedCorporations(copy, me);
    }

    /**
     * The mulligan is decided while the two corporations are already on the table: `PickCorporationsState` offers
     * `PICK_CORPORATION` and `MULLIGAN` together (the owner's description of how a player does it, 19/11 - look at the two
     * corporations, throw away what fits neither, then take the one that fits the hand).
     * <p>
     * So the value of a hand is the value of the hand WITH the best of the two corporations, not of a hand alone: without this
     * the afterstate is a position the engine never reaches (a player who never founds a corporation), and the comparison
     * cannot express "this card fits corporation A".
     */
    private void applyOfferedCorporations(MarsGame copy, Player me) {
        applyOfferedCorporation(copy, me);
        Player other = otherPlayer(copy, me);
        if (other != null) {
            // The other seat's corporation is still unchosen in the copy, and a rollout would ask the policy for it - the
            // policy does not fill a corporation's on-built inputs and the engine throws ("Corporation X applies an on-built
            // effect to itself, but the legal inputs..."). Founding it from that seat's own two offers is the same kind of
            // determinization the search already does for hidden cards: the position has to be playable for both seats.
            applyOfferedCorporation(copy, other);
        }
    }

    private void applyOfferedCorporation(MarsGame copy, Player me) {
        if (!MULLIGAN_CORP) {
            // Measurement switch (`-Dares.agent.search.mulliganCorp=false`): score the hand without founding a corporation.
            // The difference between the two runs is what the two offers contribute to the mulligan; without it the claim
            // "the choice correlates with the corporations" would be an assertion.
            return;
        }
        if (me.getSelectedCorporationCard() != null) {
            return;
        }
        List<CorporationChoice> choices;
        try {
            choices = corporationDecisions.options(copy, me);
        } catch (RuntimeException e) {
            return;
        }
        if (choices.isEmpty()) {
            return;
        }
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < choices.size(); i++) {
            try {
                MarsGame probe = new MarsGame(copy);
                Player seat = probe.getPlayerByUuid(me.getUuid());
                CorporationChoice choice = choices.get(i);
                pickCorporationProcessor.processTurn(new com.terraforming.ares.model.turn.CorporationChoiceTurn(
                        me.getUuid(), choice.corporationId(), choice.input()), probe);
                settleQueuedDiscards(probe, seat);
                float score = innerScore(probe, seat);
                if (score > bestScore) {
                    bestScore = score;
                    best = i;
                }
            } catch (RuntimeException ignored) {
                // a corporation the engine rejects on this hand is not a candidate for this hand
            }
        }
        if (best < 0) {
            return;
        }
        CorporationChoice choice = choices.get(best);
        pickCorporationProcessor.processTurn(new com.terraforming.ares.model.turn.CorporationChoiceTurn(
                me.getUuid(), choice.corporationId(), choice.input()), copy);
        settleQueuedDiscards(copy, me);
        mulliganCorps.incrementAndGet();
    }

    /** {@code "1:0.3,5:-0.1"} - phase number to logit handicap. Unknown numbers are a hard error, never ignored. */
    private static java.util.Map<Integer, Float> parsePhaseBias(String spec) {
        if (spec == null || spec.isBlank()) {
            return java.util.Map.of();
        }
        java.util.Map<Integer, Float> parsed = new java.util.HashMap<>();
        for (String part : spec.split(",")) {
            String trimmed = part.trim();
            if (trimmed.isEmpty()) {
                continue;
            }
            int colon = trimmed.indexOf(':');
            if (colon <= 0) {
                throw new IllegalArgumentException("phaseBias entry must look like PHASE:LOGITS, got '" + trimmed + "'");
            }
            int phase = Integer.parseInt(trimmed.substring(0, colon).trim());
            if (phase < 1 || phase > 5) {
                throw new IllegalArgumentException("phaseBias phase out of 1..5: '" + trimmed + "'");
            }
            parsed.put(phase, Float.parseFloat(trimmed.substring(colon + 1).trim()));
        }
        return java.util.Map.copyOf(parsed);
    }

    private static boolean isGiveUpCard(DecisionType type) {
        return type == DecisionType.DRAFT_CARDS || type == DecisionType.DISCARD_CARDS
                || type == DecisionType.SELL_CARDS || type == DecisionType.SELL_CARDS_LAST_ROUND;
    }

    /**
     * Plays the position forward {@link #horizonTurns} generations under the policy and reads {@code V} at the leaf.
     * <p>
     * Fairness: every sample starts from a <b>determinization</b> - the cards I cannot see (the opponent's hand and
     * corporations, both decks) are shuffled among their own slots, keeping only the multiset, which is public
     * (everything that has been played or discarded is known). The playout therefore never conditions on the true hidden
     * cards, and the average over {@link #samples} draws is an estimate a real player could compute.
     */
    private float horizonScore(MarsGame copy, Player me, long seed) {
        String uuid = me.getUuid();
        float sum = 0f;
        int ok = 0;
        int n = samplesFor(me);
        for (int k = 0; k < n; k++) {
            MarsGame sim = k == 0 ? copy : new MarsGame(copy);
            // Common random numbers: the seed depends on the decision and the sample index, never on the candidate, so
            // every candidate is judged on the SAME determinization. Without it the comparison is dominated by which
            // hidden cards the sample happened to deal, not by the card being scored.
            Determinizer.shuffle(sim, uuid, seed + k);
            float leaf = playout(sim, uuid);
            if (!Float.isNaN(leaf)) {
                sum += leaf;
                ok++;
            }
        }
        return ok == 0 ? Float.NaN : sum / ok;
    }

    /**
     * Plays the round out from the afterstate of a phase pick and reads V at the next pick: every candidate has collected
     * what its phase pays (a build, income, the draft, blue actions) before the leaf is read, so the comparison is between
     * complete rounds rather than between the phases' opening gifts.
     */
    private float roundScore(MarsGame copy, Player me, long seed) {
        return roundScore(copy, me, seed, 1);
    }

    /**
     * The N1 diagnostic horizon: {@code rounds} rounds played in place. The first {@link #playRound} stops AT the next
     * pick, so the second call makes that pick with the POLICY and plays the round - the leaf is the candidate's phase
     * plus the next round played by the policy. <b>The k == 0 sample plays the PASSED object in place</b>, so a caller
     * that needs its copy afterwards must pass a fresh one.
     */
    private float roundScore(MarsGame copy, Player me, long seed, int rounds) {
        String uuid = me.getUuid();
        // A playout needs both seats to be playable by the engine; against a human the search simply has no opinion and
        // the policy decides (the same fallback as an unusable candidate).
        if (!makeSeatsPlayable(copy, me.getUuid())) {
            return Float.NaN;
        }
        float sum = 0f;
        int ok = 0;
        int n = samplesFor(me);
        for (int k = 0; k < n; k++) {
            MarsGame sim = k == 0 ? copy : new MarsGame(copy);
            if (!skipDeterminizationDiagnostic.get()) {
                Determinizer.shuffle(sim, uuid, seed + k);
            }
            // The playout's AI draws from ScopedRandom; pin it so two arms at the same state and seed run the SAME
            // continuation. Outside this scope production behaviour is the ordinary thread random.
            java.util.Random previous = ScopedRandom.push(new java.util.Random((seed + k) ^ PLAYOUT_SALT));
            float leaf;
            try {
                leaf = playRound(sim, uuid);
                for (int r = 1; r < rounds; r++) {
                    leaf = playRound(sim, uuid);
                }
            } finally {
                ScopedRandom.pop(previous);
            }
            if (!Float.isNaN(leaf)) {
                sum += leaf;
                ok++;
            }
        }
        return ok == 0 ? Float.NaN : sum / ok;
    }

    /**
     * Variance audit of the end-of-game judge (see {@link #judgeAudit}). For every candidate: apply it, then play the
     * WHOLE game out in each of {@code judgeWorlds} determinised worlds, with the SAME seeds for every candidate.
     * <p>
     * Why the matrix is printed instead of a verdict: the usable number is not the level of the scores but the PAIRED
     * difference. If sd(paired difference) is close to sd(level) (~25 points here) then no affordable number of worlds
     * resolves a 3-5 point effect, and the path is closed for a measured reason instead of being rescaled later.
     */
    private long auditEndJudge(MarsGame game, Player player, Decision decision, List<Candidate> options, long seed) {
        long auditId = judgeDone.incrementAndGet();
        if (auditId > judgeMax) {
            return -1L;
        }
        int count = options.size();
        float[][] margins = new float[judgeWorlds][count];
        float[] values = new float[count];
        float[] scores2 = playoutRounds > 1 ? new float[count] : null;
        for (int k = 0; k < judgeWorlds; k++) {
            for (int c = 0; c < count; c++) {
                margins[k][c] = Float.NaN;
                int candidateId = options.get(c).id();
                boolean stop = candidateId == CardFeatures.STOP_ID
                        || candidateId == StandardActionDecisions.STOP;
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(player.getUuid());
                if (me == null) {
                    continue;
                }
                boolean applied;
                if (stop) {
                    applied = true;   // "build nothing" is the current state, played out to the end
                } else {
                    try {
                        applied = applyOn(copy, me, candidateId, decision.type(), seed + k);
                    } catch (RuntimeException rejected) {
                        applied = false;   // the engine refused the candidate: no outcome to compare
                    }
                }
                if (!applied) {
                    continue;
                }
                // V's own reading of the SAME afterstate, computed exactly as the live ranking does. The ruler compares these
                // two rankings on the same state; without V in the line the script would have nothing to compare against.
                if (k == 0) {
                    values[c] = leafValue(copy, player.getUuid());
                    if (scores2 != null) {
                        MarsGame diag = new MarsGame(copy);
                        Player diagMe = diag.getPlayerByUuid(player.getUuid());
                        if (diagMe != null) {
                            scores2[c] = roundScore(diag, diagMe, seed, playoutRounds);
                        }
                    }
                }
                margins[k][c] = endMargin(copy, player.getUuid(), seed + k);
            }
        }
        if (JudgeDump.enabled() && auditId > 0) {
            judgeMargins.put(auditId, margins);
            judgeValues.put(auditId, values);
            if (scores2 != null) {
                judgeScores2.put(auditId, scores2);
            }
        }
        // The number is the JOIN KEY with `[TREE-PICK]`: the two lines are printed by different threads and games, so the
        // candidate ids alone paired the wrong menus (8 pairs out of 30 audited, 08/12).
        StringBuilder line = new StringBuilder("[JUDGE #").append(auditId).append("] type=").append(decision.type())
                .append(" turns=").append(game.getTurns())
                .append(" cands=").append(count).append(" worlds=").append(judgeWorlds);
        for (int k = 0; k < judgeWorlds; k++) {
            line.append(" w").append(k).append('=');
            for (int c = 0; c < count; c++) {
                if (c > 0) {
                    line.append(',');
                }
                line.append(Float.isNaN(margins[k][c]) ? "na" : String.format(Locale.ROOT, "%.1f", margins[k][c]));
            }
        }
        float[] sum = new float[count];
        int[] ok = new int[count];
        for (int k = 0; k < judgeWorlds; k++) {
            for (int c = 0; c < count; c++) {
                if (!Float.isNaN(margins[k][c])) {
                    sum[c] += margins[k][c];
                    ok[c]++;
                }
            }
        }
        line.append(" mean=");
        for (int c = 0; c < count; c++) {
            if (c > 0) {
                line.append(',');
            }
            line.append(ok[c] == 0 ? "na" : String.format(Locale.ROOT, "%.1f", sum[c] / ok[c]));
        }
        line.append(" v=");
        for (int c = 0; c < count; c++) {
            if (c > 0) {
                line.append(',');
            }
            line.append(String.format(Locale.ROOT, "%.2f", values[c]));
        }
        // Candidate IDS appended (03/12): without them a [JUDGE] line cannot say WHICH card the ocean column was, so the
        // "does closing the oceans pay X points" question could not be answered from the audit.
        StringBuilder ids = new StringBuilder(" ids=");
        for (int c = 0; c < count; c++) {
            if (c > 0) {
                ids.append(',');
            }
            ids.append(options.get(c).id());
        }
        // The owner's question (03/12) needs the SITUATION, not just the margins: was the opponent on phase 3, did they
        // have money to buy the global, and did they hold the on-flip engine that would be paid? Without these the audit
        // answers "is an ocean card good here" for an average position, which is not the claim being tested.
        float[] obs = decision.observation();
        float animals = feature(obs, "op_fish_animal_count") + feature(obs, "op_herbivores_animal_count")
                + feature(obs, "op_penguins_animal_count") + feature(obs, "op_arctic_algae_animal_count");
        line.append(ids)
            .append(" op3=").append(feature(obs, "ctx:opponent_pick_3"))
            .append(" opmc=").append(feature(obs, "op_mc"))
            .append(" opani=").append(animals)
            .append(" oceans=").append(feature(obs, "oceans_left"));
        System.out.println(line);
        return auditId;
    }

    /**
     * The same audit as {@link #auditEndJudge}, for the corporation choice: the corporation is taken on a copy, then the WHOLE game is played out in each of
     * {@code judgeWorlds} determinised worlds with the same seeds. The line has the same {@code [JUDGE]} format, so {@code ml/judge_report.py} reads it.
     * <p>
     * Why it is separate from the generic judge: the corporation is not a {@link Candidate} with an id that {@code applyOn} knows - it is a card plus the
     * input its on-built effect needs, applied by {@code pickCorporationProcessor}. Everything after the application is identical.
     */
    private void auditCorporation(MarsGame game, Player player, List<CorporationChoice> choices, long seed) {
        if (judgeDone.incrementAndGet() > judgeMax) {
            return;
        }
        int count = choices.size();
        float[][] margins = new float[judgeWorlds][count];
        float[] values = new float[count];
        for (int k = 0; k < judgeWorlds; k++) {
            for (int c = 0; c < count; c++) {
                margins[k][c] = Float.NaN;
                MarsGame copy = new MarsGame(game);
                Player me = copy.getPlayerByUuid(player.getUuid());
                if (me == null) {
                    continue;
                }
                try {
                    CorporationChoice choice = choices.get(c);
                    pickCorporationProcessor.processTurn(new com.terraforming.ares.model.turn.CorporationChoiceTurn(
                            player.getUuid(), choice.corporationId(), choice.input()), copy);
                    settleQueuedDiscards(copy, me);
                } catch (RuntimeException rejected) {
                    continue;
                }
                if (k == 0) {
                    values[c] = leafValue(copy, player.getUuid());
                }
                margins[k][c] = endMargin(copy, player.getUuid(), seed + k);
            }
        }
        StringBuilder line = new StringBuilder("[JUDGE] type=").append(DecisionType.PICK_CORPORATION)
                .append(" turns=").append(game.getTurns())
                .append(" cands=").append(count).append(" worlds=").append(judgeWorlds);
        for (int k = 0; k < judgeWorlds; k++) {
            line.append(" w").append(k).append('=');
            for (int c = 0; c < count; c++) {
                if (c > 0) {
                    line.append(',');
                }
                line.append(Float.isNaN(margins[k][c]) ? "na" : String.format(Locale.ROOT, "%.1f", margins[k][c]));
            }
        }
        float[] sum = new float[count];
        int[] ok = new int[count];
        for (int k = 0; k < judgeWorlds; k++) {
            for (int c = 0; c < count; c++) {
                if (!Float.isNaN(margins[k][c])) {
                    sum[c] += margins[k][c];
                    ok[c]++;
                }
            }
        }
        line.append(" mean=");
        for (int c = 0; c < count; c++) {
            if (c > 0) {
                line.append(',');
            }
            line.append(ok[c] == 0 ? "na" : String.format(Locale.ROOT, "%.1f", sum[c] / ok[c]));
        }
        line.append(" v=");
        for (int c = 0; c < count; c++) {
            if (c > 0) {
                line.append(',');
            }
            line.append(String.format(Locale.ROOT, "%.2f", values[c]));
        }
        System.out.println(line);
    }

    /**
     * Plays a copy to GAME_END in one determinised world and returns MY final margin in points (NaN when it did not end).
     * The safety limit is a guard against a state machine that never reaches GAME_END on a copy, not a horizon.
     */
    private float endMargin(MarsGame copy, String uuid, long seed) {
        if (!makeSeatsPlayable(copy, uuid)) {
            return Float.NaN;
        }
        MarsGame sim = new MarsGame(copy);
        Determinizer.shuffle(sim, uuid, seed);
        if (judgeOpponent != null) {
            Player mine2 = sim.getPlayerByUuid(uuid);
            Player other2 = mine2 == null ? null : otherPlayer(sim, mine2);
            if (other2 != null) {
                other2.setDifficulty(judgeOpponent);
            }
        }
        int limit = sim.getTurns() + 400;
        try {
            simulationProcessorService.processSimulation(sim, game -> {
                if (game.getStateType() == StateType.GAME_END || game.getTurns() > limit) {
                    throw new StopPlayout();
                }
            });
        } catch (StopPlayout stop) {
            // the game is over (or the safety limit fired): the leaf is the terminal score
        } catch (RuntimeException e) {
            return Float.NaN;
        }
        Player mine = sim.getPlayerByUuid(uuid);
        Player other = mine == null ? null : otherPlayer(sim, mine);
        if (other == null || sim.getStateType() != StateType.GAME_END) {
            return Float.NaN;
        }
        return winPointsService.countWinPoints(mine, sim) - winPointsService.countWinPoints(other, sim);
    }

    /**
     * A rollout has to be able to drive every seat. The simulation only moves players whose difficulty is a computer
     * (`AiService.waitingAiTurns`/`makeAiTurns` filter on `isComputer`), so a seat with a human behind it used to make the
     * whole rollout unusable ("the search has no opinion") - which is why the shipped player was weaker than the measured
     * one: against a human the phase pick fell back to the one-action value and the mulligan to the policy.
     * <p>
     * The human seat is driven by OUR OWN agent, i.e. the same assumption the search already makes about the opponent in
     * every other place: the opponent is as strong as we are. That is the owner's point (19/11) - an opponent model built
     * from our own player is legitimate, and it makes the benchmark player and the shipped player the same player.
     *
     * @return false when a seat could not be made playable at all (then the caller keeps the old "no opinion" behaviour)
     */
    private boolean makeSeatsPlayable(MarsGame copy, String myUuid) {
        try {
            Player me = myUuid == null ? null : copy.getPlayerByUuid(myUuid);
            com.terraforming.ares.model.PlayerDifficulty configured =
                    (PLAYOUT_OPPONENT.isEmpty() || !treatedSeat(me)) ? null
                    : com.terraforming.ares.model.PlayerDifficulty.valueOf(
                            PLAYOUT_OPPONENT.toUpperCase(java.util.Locale.ROOT));
            for (Player seat : copy.getPlayerUuidToPlayer().values()) {
                if (configured == null) {
                    if (!seat.isComputer()) {
                        seat.setDifficulty(com.terraforming.ares.model.PlayerDifficulty.AGENT);
                    }
                } else if (myUuid != null && !myUuid.equals(seat.getUuid())) {
                    // A DIFFERENT opponent plays the other seat instead of our clone. Why (owner, 02/12): every player takes
                    // part in every picked phase (docs/GAME_RULES.md), so picking a phase the opponent is good at - a phase
                    // 3 that activates their engine while ours draws a single card - must COST us. With the clone, the
                    // playout's opponent does what we would do and the cost is invisible.
                    seat.setDifficulty(configured);
                }
            }
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    private float playRound(MarsGame sim, String uuid) {
        int startTurns = sim.getTurns();
        try {
            simulationProcessorService.processSimulation(sim, game -> {
                if (game.getStateType() == StateType.GAME_END
                        || (game.getTurns() > startTurns && game.getStateType() == StateType.PICK_PHASE)) {
                    throw new StopPlayout();
                }
            });
        } catch (StopPlayout stop) {
            // the round is over: the leaf is the next pick
        } catch (RuntimeException e) {
            return Float.NaN;
        }
        return leafValue(sim, uuid);
    }

    private float playout(MarsGame sim, String uuid) {
        if (!makeSeatsPlayable(sim, uuid)) {
            return Float.NaN;
        }
        int target = sim.getTurns() + horizonTurns;
        try {
            simulationProcessorService.processSimulation(sim, game -> {
                if (game.getTurns() >= target || game.getStateType() == StateType.GAME_END) {
                    throw new StopPlayout();
                }
            });
        } catch (StopPlayout stop) {
            // the horizon was reached: the state is the leaf
        } catch (RuntimeException e) {
            return Float.NaN;
        }
        return leafValue(sim, uuid);
    }

    /** Terminal result when the playout reached the end, {@code V} of the position otherwise. */
    private float leafValue(MarsGame sim, String uuid) {
        Player mine = sim.getPlayerByUuid(uuid);
        Player other = otherPlayer(sim, mine);
        if (sim.getStateType() == StateType.GAME_END && other != null) {
            int margin = winPointsService.countWinPoints(mine, sim) - winPointsService.countWinPoints(other, sim);
            if (outcomeUtility()) {
                return terminalUtility(margin);
            }
            // 10 points of margin is a comfortable game; the scale is only used to rank candidates of one decision.
            float scale = treatedSeat(mine) ? PLAYOUT_TERMINAL_SCALE : 10f;
            if (scale != 10f) {
                long hit = PLAYOUT_TERMINAL_HITS.incrementAndGet();
                if (hit == 1) {
                    System.out.println("[PLAYOUT-TERM] scale=" + scale + " first terminal margin=" + margin);
                }
            }
            return Math.max(-6f, Math.min(6f, margin / scale));
        }
        float[] observation = observationBuilder.build(sim, mine);
        if (!leafModels.isEmpty() && other != null && treatedSeat(mine)) {
            // PIMC: their hand in `sim` is the DETERMINISED sample, so this is an expectation over the hands consistent
            // with the public state - the one place where "they exchanged three bad cards for three better ones" can be
            // seen by a critic that was trained with the hand bits kept.
            float mineValue = meanLogit(leafModels, observation);
            float otherValue = meanLogit(leafModels, observationBuilder.build(sim, other));
            if ("outcome".equals(criticTarget(leafModels))) {
                return ((float) sigmoid(mineValue) - currentOpponentWeight() * (float) sigmoid(otherValue)) * 0.5f;
            }
            return (mineValue - currentOpponentWeight() * otherValue) * 0.5f;
        }
        if (!symmetric || other == null) {
            return logit(observation);
        }
        return symmetricScore(observation, opponentObservation(sim, mine, other, true));
    }

    /** One observation feature by name, 0 when the name or the observation is missing. */
    private static float feature(float[] observation, String name) {
        if (observation == null) {
            return 0f;
        }
        int index = ObservationBuilder.names().indexOf(name);
        return index < 0 || index >= observation.length ? 0f : observation[index];
    }

    /** Is this seat one the treatments apply to? Empty {@code search.seat} means every seat, as before. */
    private boolean treatedSeat(Player player) {
        if (!treatPolicy.isEmpty()) {
            return policyOf(player).replace('\\', '/').startsWith(treatPolicy.replace('\\', '/'));
        }
        if (treatSeat.isEmpty()) {
            return true;
        }
        return player != null && player.getDifficulty() != null
                && treatSeat.equalsIgnoreCase(player.getDifficulty().name());
    }

    /** Does the free-removal gate govern this menu for this seat? The global set is the champion's; the extra is one-seated. */
    private boolean gatesMenu(DecisionType type, Player player) {
        return junkGateTypes.contains(type) || (junkGateExtraTypes.contains(type) && treatedSeat(player));
    }

    /** The mean raw output of a set of critics (the same arithmetic as {@link #winProbability}). */
    private static float meanLogit(List<MlpValueModel> nets, float[] observation) {
        float sum = 0f;
        for (MlpValueModel model : nets) {
            sum += model.logit(observation);
        }
        return sum / nets.size();
    }

    /**
     * Shuffles the hidden part of the position: the opponent's hand and corporations and both decks. My own hand stays
     * mine, the played and discarded cards stay where they are - only the assignment of the unseen cards is randomized,
     * which is exactly the information a fair player does not have.
     */
    /**
     * V of a position, symmetric when configured: my own reading and the opponent's mirror of the same public state. The
     * opponent's observation carries no hidden information, so this is a fair, less noisy estimate of the position.
     */
    /**
     * Applies the candidate and plays the game on (both seats, the policy deciding) until this player is asked again or
     * the round ends, then reads V there. This is the cheap version of what NETWORK's {@code projectPhasePick +
     * assumeProjectIsBuilt} did: the leaf is a decision state, not a mid-turn afterstate.
     */
    private float projectToNextDecision(MarsGame copy, Player me, long seed) {
        String uuid = me.getUuid();
        Determinizer.shuffle(copy, uuid, seed);
        int startTurns = copy.getTurns();
        int startStep = copy.getTurns();
        try {
            simulationProcessorService.processSimulation(copy, game -> {
                if (game.getStateType() == StateType.GAME_END) {
                    throw new StopPlayout();
                }
                // One decision of this player inside the same round is enough: the point is to leave the mid-turn state.
                if (game.getTurns() > startTurns || game.getCurrentPhase() != copy.getCurrentPhase()) {
                    throw new StopPlayout();
                }
            });
        } catch (StopPlayout stop) {
            // reached the leaf
        } catch (RuntimeException e) {
            return Float.NaN;
        }
        Player leaf = copy.getPlayerByUuid(uuid);
        if (leaf == null) {
            return Float.NaN;
        }
        return valueAt(copy, leaf, observationBuilder.build(copy, leaf), true);
    }

    /**
     * Matched stop score in the SAME milli-units as candidate SearchScores: the symmetric aggregation \alueAt\ uses
     * for candidates (raw logit fallback when symmetric is off or the opponent is missing), applied to the unchanged
     * STOP state and rounded x1000. Used by the live search's stop baseline and by read-only STOP diagnostics/labels.
     */
    public float diagnosticMatchedStopScore(MarsGame game, Player me, float[] stopObs) {
        float matched;
        if (!symmetric) {
            matched = logit(stopObs);
        } else {
            Player other = otherPlayer(game, me);
            matched = other == null ? logit(stopObs)
                    : symmetricScore(stopObs, observationBuilder.buildPublic(game, other));
        }
        return Math.round(matched * 1000f);
    }

    /**
     * Read-only comparator diagnostic: on a fresh copy apply the exact milestone refresh used by candidate afterstates
     * ({@code refreshMilestonesForValuation}) and evaluate the same symmetric own/public observation path as
     * {@code valueAt}, returning the matched STOP baseline on the candidate (milli) scale. Never mutates the input game.
     */
    public float diagnosticRefreshAlignedStopScore(MarsGame game, Player me) {
        try {
            if (game == null || me == null) {
                return Float.NaN;
            }
            MarsGame copy = new MarsGame(game);
            Player copyMe = copy.getPlayerByUuid(me.getUuid());
            if (copyMe == null) {
                return Float.NaN;
            }
            copy.refreshMilestonesForValuation(marsContext(copy, copyMe));
            float[] obs = observationBuilder.build(copy, copyMe);
            float matched;
            if (!symmetric) {
                matched = logit(obs);
            } else {
                Player other = otherPlayer(copy, copyMe);
                matched = other == null ? logit(obs)
                        : symmetricScore(obs, observationBuilder.buildPublic(copy, other));
            }
            return Math.round(matched * 1000f);
        } catch (RuntimeException error) {
            return Float.NaN;
        }
    }

    /**
     * Search STOP baseline on the same determinized-world observation policy as candidate scores: when
     * fullOpponentObs is active on the treated seat, sample the opponent hand on a copy with the decision seed before
     * building the opponent observation, never using the true hidden hand.
     */
    private float matchedStopScoreForSearch(MarsGame game, Player me, float[] stopObs, long seed) {
        if (fullOpponentObs && symmetric && treatedSeat(me)) {
            Player other = otherPlayer(game, me);
            if (other != null) {
                try {
                    MarsGame copy = new MarsGame(game);
                    Player copyMe = copy.getPlayerByUuid(me.getUuid());
                    Determinizer.shuffle(copy, me.getUuid(), seed);
                    Player sampledOther = copyMe == null ? null : otherPlayer(copy, copyMe);
                    if (sampledOther != null) {
                        float matched = symmetricScore(stopObs,
                                opponentObservation(copy, me, sampledOther, true));
                        return Math.round(matched * 1000f);
                    }
                } catch (RuntimeException ignored) {
                    // fall through to the legacy unsampled baseline
                }
            }
        }
        return diagnosticMatchedStopScore(game, me, stopObs);
    }

    private float valueAt(MarsGame copy, Player me, float[] observation) {
        return valueAt(copy, me, observation, false);
    }

    private float valueAt(MarsGame copy, Player me, float[] observation, boolean sampledWorld) {
        if (!symmetric) {
            return logit(observation);
        }
        Player other = otherPlayer(copy, me);
        return other == null ? logit(observation)
                : symmetricScore(observation, opponentObservation(copy, me, other, sampledWorld));
    }

    /** Opponent observation for symmetric scoring: full sampled observation only on a determinized treated world. */
    private float[] opponentObservation(MarsGame copy, Player me, Player other, boolean sampledWorld) {
        if (fullOpponentObs && symmetric && sampledWorld && treatedSeat(me)) {
            long n = fullOpponentObsHits.incrementAndGet();
            if (n <= 3 || n % 20000 == 0) {
                System.out.println("[FULL-OPP] hits=" + n);
            }
            return observationBuilder.build(copy, other);
        }
        return observationBuilder.buildPublic(copy, other);
    }

    /**
     * Scoring path for inner menus (payment plan, build/blue input slots, corporation offers/mulligan): plain own
     * logit by default; with {@code innerParity=true} on a treated seat it uses {@link #valueAt}, matching the outer
     * candidate scale and the public opponent context.
     */
    private float innerScore(MarsGame copy, Player me) {
        float[] observation = observationBuilder.build(copy, me);
        if (innerParity && treatedSeat(me)) {
            long n = innerParityCalls.incrementAndGet();
            if (n == 1 || n % 5000 == 0) {
                System.out.println("[INNER-PARITY] calls=" + n + " type=" + (copy.getStateType() == null ? "-" : copy.getStateType()));
            }
            return valueAt(copy, me, observation, false);
        }
        return logit(observation);
    }

    /** Package-private liveness counter for tests/diagnostics. */
    long innerParityCalls() {
        return innerParityCalls.get();
    }

    /** Whether this seat's phase-4 double-produce choice is decided by value search instead of the greedy guarantee. */
    public boolean collectIncomeUsesValue(Player player) {
        return collectIncomeValue && treatedSeat(player);
    }

    /** Whether this seat ranks competing guaranteed-free blue actions by value instead of taking the first. */
    public boolean freeBlueUsesValue(Player player) {
        return freeBlueValue && treatedSeat(player);
    }

    /** Whether this seat auto-presses every free unactivated blue card in phase 3. */
    public boolean freeBlueUsesAll(Player player) {
        return freeBlueAll && treatedSeat(player);
    }

    /**
     * The afterstate of one phase pick: exactly what the engine does when the pick is confirmed. It is not re-implemented
     * here - {@link PickPhaseProcessor} is called, the same bean the engine uses ({@code clearRoundResults}, the chosen and
     * previous phase, the phase-3 double-repeat upgrade, Communications Streamlining and Nebu Labs MC, the crysis
     * cleanup), and then {@link StateTransitionService#performStateTransferFromPhase} with 0, which is what
     * {@code PickPhaseState} calls: the phase's build slots, income, draft, revealed cards and blue activations are set up
     * by the engine itself, so the afterstate cannot drift away from the rules.
     * <p>
     * The opponent's pick is unknown while we pick, so it is drawn from that player's legal phases with the decision's own
     * seed: the same draw for every candidate (common random numbers), so the comparison stays fair, and neither a hidden
     * card nor the opponent's hand can enter the value.
     */
    private void applyPhaseChoice(MarsGame copy, Player me, int phaseId, long seed) {
        boolean legacy = legacyPhaseRng && treatedSeat(me);
        if (legacy) {
            long n = legacyPhaseRngHits.incrementAndGet();
            if (n <= 5 || n % 5000 == 0) {
                System.out.println("[LEGACY-PHASE-RNG] hits=" + n);
            }
        }
        java.util.Random previous = legacy ? null
                : ScopedRandom.push(new java.util.Random(seed ^ PHASE_SETUP_SALT));
        try {
            pickPhaseProcessor.processTurn(new PhaseChoiceTurn(me.getUuid(), phaseId), copy);
            Player other = otherPlayer(copy, me);
            if (other != null && other.getChosenPhase() == null) {
                int pick = chooseOpponentPhase(copy, me, other, seed);
                if (pick > 0) {
                    pickPhaseProcessor.processTurn(new PhaseChoiceTurn(other.getUuid(), pick), copy);
                }
            }
            stateTransitionService.performStateTransferFromPhase(copy, 0);
        } finally {
            if (!legacy) {
                ScopedRandom.pop(previous);
            }
        }
    }

    /**
     * Diagnostic/selector hook for phase interaction: apply both picks through the real engine transition on a copy
     * and play the resulting round out with the ordinary one-round playout value (not just the setup-state critic).
     */
    public float phasePairRoundScore(MarsGame game, Player player, int ownPhaseId, int oppPhaseId, long seed) {
        MarsGame copy = new MarsGame(game);
        Player me = copy.getPlayerByUuid(player.getUuid());
        Player them = otherPlayer(copy, me);
        if (them == null) {
            return Float.NaN;
        }
        java.util.Random rng = new java.util.Random(seed);
        com.terraforming.ares.services.ScopedRandom.push(rng);
        try {
            pickPhaseProcessor.processTurn(new PhaseChoiceTurn(me.getUuid(), ownPhaseId), copy);
            pickPhaseProcessor.processTurn(new PhaseChoiceTurn(them.getUuid(), oppPhaseId), copy);
            stateTransitionService.performStateTransferFromPhase(copy, 0);
        } finally {
            com.terraforming.ares.services.ScopedRandom.pop(rng);
        }
        return roundScore(copy, copy.getPlayerByUuid(player.getUuid()), seed);
    }

    /**
     * Small matrix-game selector: for each legal own phase row, apply every legal opponent phase pick through the
     * engine on a copy, score the setup state by the ordinary search value, and choose the row with the best worst
     * case (tie-break by its mean). This treats the simultaneous pick as an interaction rather than an exogenous
     * opponent draw. Default-off, one-seat via {@code treatedSeat}; diagnostic/candidate only.
     */
    private int phaseMatrixChoice(Decision decision, MarsGame game, Player player) {
        List<Candidate> options = decision.candidates();
        if (options.size() < 2 || busy.get() == false) {
            return -1;
        }
        Player other = otherPlayer(game, player);
        if (other == null) {
            return -1;
        }
        List<Integer> opp = PickPhaseDecisions.legalPhases(other);
        if (opp.isEmpty()) {
            return -1;
        }
        int ownN = options.size();
        int oppN = opp.size();
        double[] worst = new double[ownN];
        double[] mean = new double[ownN];
        for (int i = 0; i < ownN; i++) {
            worst[i] = Double.POSITIVE_INFINITY;
            double sum = 0;
            int ok = 0;
            for (int j = 0; j < oppN; j++) {
                try {
                    // Common random numbers across the whole matrix: the seed must not depend on the row/column
                    // candidate ids (critic L943); every pair is evaluated on the same continuation draw.
                    long seed = 0x50484153454D4154L ^ (game.getTurns() * 0x9E3779B97F4A7C15L)
                            ^ (player.getUuid().hashCode() * 31L);
                    float payoff;
                    if (phaseMatrixRound) {
                        payoff = phasePairRoundScore(game, player, options.get(i).id(), opp.get(j), seed);
                    } else {
                        MarsGame copy = new MarsGame(game);
                        Player me = copy.getPlayerByUuid(player.getUuid());
                        Player them = copy.getPlayerByUuid(other.getUuid());
                        java.util.Random rng = new java.util.Random(seed);
                        com.terraforming.ares.services.ScopedRandom.push(rng);
                        try {
                            pickPhaseProcessor.processTurn(
                                    new PhaseChoiceTurn(me.getUuid(), options.get(i).id()), copy);
                            pickPhaseProcessor.processTurn(
                                    new PhaseChoiceTurn(them.getUuid(), opp.get(j)), copy);
                            stateTransitionService.performStateTransferFromPhase(copy, 0);
                        } finally {
                            com.terraforming.ares.services.ScopedRandom.pop(rng);
                        }
                        Player meAfter = copy.getPlayerByUuid(player.getUuid());
                        float[] observation = observationBuilder.build(copy, meAfter);
                        payoff = valueAt(copy, meAfter, observation, false);
                    }
                    if (!Float.isFinite(payoff)) {
                        continue;
                    }
                    worst[i] = Math.min(worst[i], payoff);
                    sum += payoff;
                    ok++;
                } catch (RuntimeException ignored) {
                    // the engine rejects this pair on a copy: skip it
                }
            }
            mean[i] = ok == 0 ? Double.NEGATIVE_INFINITY : sum / ok;
        }
        int best = -1;
        for (int i = 0; i < ownN; i++) {
            if (mean[i] == Double.NEGATIVE_INFINITY) {
                continue;
            }
            if (best < 0 || worst[i] > worst[best]
                    || (worst[i] == worst[best] && mean[i] > mean[best])) {
                best = i;
            }
        }
        if (best < 0) {
            return -1;
        }
        long hits = phaseMatrixHits.incrementAndGet();
        if (hits <= 5 || hits % 25 == 0) {
            System.out.println("[PHASE-MATRIX] hits=" + hits + " chosen=" + options.get(best).id()
                    + " worst=" + String.format(java.util.Locale.ROOT, "%.4f", worst[best])
                    + " mean=" + String.format(java.util.Locale.ROOT, "%.4f", mean[best]));
        }
        return best;
    }

    /** Package-private liveness/unit-test hooks. */
    long phaseMatrixHits() {
        return phaseMatrixHits.get();
    }

    boolean phaseMatrixApplies(Player player) {
        return phaseMatrix && treatedSeat(player);
    }

    /** Package-private liveness/test hook: does this seat score afterstates with live input/payment completion? */
    boolean liveCompletionApplies(Player player) {
        return liveCompletion && treatedSeat(player);
    }

    long liveCompletionBuilds() {
        return liveCompletionBuilds.get();
    }

    long liveCompletionBlueActions() {
        return liveCompletionBlueActions.get();
    }

    long liveCompletionBuildSlots() {
        return liveCompletionBuildSlots.get();
    }

    long liveCompletionBlueSlots() {
        return liveCompletionBlueSlots.get();
    }

    long liveCompletionPayments() {
        return liveCompletionPayments.get();
    }

    /** Package-private regression hook: afterstate determinization skipped for a caller-prepared world. */
    long determinizationSkips() {
        return determinizationSkips.get();
    }

    long innerDeterminizeHits() {
        return innerDeterminizeHits.get();
    }

    boolean legacySimApplies(Player player) {
        return legacySim && treatedSeat(player);
    }

    long legacySimHits() {
        return legacySimHits.get();
    }

    long legacyStandardInfraHits() {
        return legacyStandardInfraHits.get();
    }

    long legacyPhaseRngHits() {
        return legacyPhaseRngHits.get();
    }

    int samplesForTest(Player player) {
        return samplesExtra > 0 && treatedSeat(player) ? samples + samplesExtra : samples;
    }

    long extraSampleHits() {
        return extraSampleHits.get();
    }

    long terminalAwardRefreshes() {
        return terminalAwardRefreshes.get();
    }

    long terminalContinuationHits() {
        return terminalContinuationHits.get();
    }

    long pairDeterminizeHits() {
        return pairDeterminizeHits.get();
    }

    long legacyPairHits() {
        return legacyPairHits.get();
    }

    long applyRngHits() {
        return applyRngHits.get();
    }

    long legacyApplyRngHits() {
        return legacyApplyRngHits.get();
    }

    long handCriticHits() {
        return handCriticHits.get();
    }

    long policyTieHits() {
        return policyTieHits.get();
    }

    long policyTieChanges() {
        return policyTieChanges.get();
    }

    long phaseLeafValueHits() {
        return phaseLeafValueHits.get();
    }

    boolean fullOpponentObsApplies(Player player) {
        return fullOpponentObs && symmetric && treatedSeat(player);
    }

    long fullOpponentObsHits() {
        return fullOpponentObsHits.get();
    }

    /**
     * The opponent's phase in OUR playout. UNIFORM is the deployed behaviour; POLICY samples the opponent's own policy
     * distribution, because the phase pick is SIMULTANEOUS - our phase's value depends on what the opponent will pick
     * (the income clock resolves for both seats, and two picks of 3 activate jointly), and uniform misprices both
     * (L501). The per-seat gate keeps the treatment on the treated seat (the L588 class); package-private for the
     * liveness test.
     */
    int chooseOpponentPhase(MarsGame copy, Player me, Player other, long seed) {
        List<Integer> legal = PickPhaseDecisions.legalPhases(other);
        if (legal.isEmpty()) {
            return -1;
        }
        boolean policyHere = opponentPickPolicy && treatedSeat(me);
        if (policyHere) {
            Decision decision = pickPhaseDecisions.build(copy, other);
            float[] probabilities = neuralPolicy.probabilities(decision, strongSeat(other));
            int index = probabilities == null ? -1 : sampleProb(probabilities, seed);
            if (index >= 0 && index < decision.candidates().size()) {
                long n = oppPolicyPicks.incrementAndGet();
                if (n == 1 || n % 500 == 0) {
                    System.out.println("[OPPONENT-PICK] policy=" + n + " uniform=" + oppUniformPicks.get()
                            + " seat=" + other.getUuid());
                }
                return decision.candidates().get(index).id();
            }
        }
        oppUniformPicks.incrementAndGet();
        return legal.get((int) Math.floorMod(seed, legal.size()));
    }

    /** A seeded sample from a policy distribution: common random numbers across a menu's candidates. */
    private static int sampleProb(float[] probabilities, long seed) {
        float total = 0f;
        for (float p : probabilities) {
            if (Float.isFinite(p) && p > 0) {
                total += p;
            }
        }
        if (total <= 0) {
            return -1;
        }
        float r = new java.util.Random(seed ^ 0x9E3779B97F4A7C15L).nextFloat() * total;
        for (int i = 0; i < probabilities.length; i++) {
            if (!Float.isFinite(probabilities[i]) || probabilities[i] <= 0) {
                continue;
            }
            r -= probabilities[i];
            if (r <= 0) {
                return i;
            }
        }
        return probabilities.length - 1;
    }

    /** Applies one build on the copy exactly as the live game does (sync variants), including its inputs and payment. */
    private void applyBuild(MarsGame copy, Player me, int cardId) {
        Card card = cardService.getCard(cardId);
        boolean liveHere = liveCompletion && treatedSeat(me);
        Map<Integer, List<Integer>> input;
        if (liveHere && handlesType(me, DecisionType.BUILD_INPUT)) {
            input = buildInputDecisions.fillRanked(copy, me, card,
                    (decision, slotChoices, slotInput, slotCard) -> {
                        if (slotChoices.size() < 2) {
                            return innerChoice(decision);
                        }
                        liveCompletionBuildSlots.incrementAndGet();
                        int ranked = rankBuildSlotCore(copy, me, slotCard, slotChoices, slotInput, 0L);
                        return ranked >= 0 ? ranked : innerChoice(decision);
                    });
        } else {
            try {
                input = buildParamsService.getInputParamsForBuild(copy, me, card);
            } catch (RuntimeException e) {
                input = buildInputDecisions.fill(copy, me, card, this::innerChoice);
            }
        }
        List<BuildPaymentChoice> payments = buildPaymentDecisions.options(copy, me, card, input);
        int payment;
        if (liveHere && handlesType(me, DecisionType.BUILD_PAYMENT) && payments.size() >= 2) {
            liveCompletionPayments.incrementAndGet();
            payment = choosePaymentCore(copy, me, cardId, input, payments, 0L);
            if (payment < 0) {
                payment = Math.max(0, innerChoice(buildPaymentDecisions.decision(copy, me, card, payments)));
            }
        } else {
            payment = Math.max(0, innerChoice(buildPaymentDecisions.decision(copy, me, card, payments)));
        }
        if (liveHere) {
            long n = liveCompletionBuilds.incrementAndGet();
            if (n <= 5 || n % 100 == 0) {
                System.out.println("[COMPLETION] builds=" + n + " payMulti=" + liveCompletionPayments.get()
                        + " buildSlots=" + liveCompletionBuildSlots.get()
                        + " blueActions=" + liveCompletionBlueActions.get() + " blueSlots="
                        + liveCompletionBlueSlots.get());
            }
        }
        // The live game queues the build as a turn (makeAsyncTurn) and the engine applies it later; on a copy there is no
        // engine pass, so the SYNC variant applies the same effects immediately.
        if (card.getColor() == com.terraforming.ares.model.CardColor.GREEN) {
            aiTurnService.buildGreenProjectSync(copy, me, cardId, payments.get(payment).payments(), input);
        } else {
            aiTurnService.buildBlueRedProjectSync(copy, me, cardId, payments.get(payment).payments(), input);
        }
    }

    /** Two builds on one copy: the afterstate of "A then B", which is what a synergy chain is worth. */
    /** Top-K distinct non-stop finite single-score candidates, insertion-sorted; unfilled slots are -1. */
    private static int[] topPairSlots(List<Candidate> options, float[] scores, int stopId, int k) {
        int slots = Math.min(Math.max(1, k), options.size());
        int[] top = new int[slots];
        float[] topScores = new float[slots];
        java.util.Arrays.fill(top, -1);
        java.util.Arrays.fill(topScores, Float.NEGATIVE_INFINITY);
        for (int i = 0; i < scores.length && i < options.size(); i++) {
            if (options.get(i).id() == stopId || !Float.isFinite(scores[i])) {
                continue;
            }
            for (int slot = 0; slot < slots; slot++) {
                if (scores[i] > topScores[slot]) {
                    for (int move = slots - 1; move > slot; move--) {
                        topScores[move] = topScores[move - 1];
                        top[move] = top[move - 1];
                    }
                    topScores[slot] = scores[i];
                    top[slot] = i;
                    break;
                }
            }
        }
        return top;
    }

    /** Score every ordered pair among the filled top slots and keep the better pair reading per first card. */
    private void applyPairScores(MarsGame game, Player player, List<Candidate> options, float[] scores, int[] top,
                                 long seed, boolean countCalls) {
        for (int a = 0; a < top.length; a++) {
            if (top[a] < 0) {
                continue;
            }
            for (int b = 0; b < top.length; b++) {
                if (b == a || top[b] < 0) {
                    continue;
                }
                if (countCalls) {
                    pairsCalls.incrementAndGet();
                }
                Integer pairScore = scorePair(game, player, options.get(top[a]).id(), options.get(top[b]).id(), seed);
                if (pairScore != null && pairScore > scores[top[a]]) {
                    scores[top[a]] = pairScore;
                }
            }
        }
    }

    private static final int BLUE_PAIR_ILLEGAL = 0;
    private static final int BLUE_PAIR_LEGAL = 1;
    private static final int BLUE_PAIR_DETERMINIZE = 2;
    private static final int BLUE_PAIR_FAIL = 3;

    private static final class BluePairEval {
        final int status;
        final float value;

        BluePairEval(int status, float value) {
            this.status = status;
            this.value = value;
        }
    }

    /**
     * Applies firstId then secondId to fresh copies (never the live game/player), mirroring single-ply score():
     * refreshMilestonesForValuation after each action, exact terminal margin for a second action that ends the game,
     * Float.isFinite before rounding, and a determinized rerun when an action draws from the deck (matches the
     * draw-sensitive single-ply path). Returns ILLEGAL for an unreachable/illegal second action, FAIL for an engine
     * exception or non-finite value.
     */
    private BluePairEval evalBluePair(MarsGame game, Player player, int firstId, int secondId, long seed,
                                      boolean determinized) {
        try {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (me == null) {
                return new BluePairEval(BLUE_PAIR_FAIL, Float.NaN);
            }
            if (determinized) {
                Determinizer.shuffle(copy, me.getUuid(), seed + 0x9E3779B97F4A7C15L);
            }
            MarsGame.resetDealMark();
            if (!applyOn(copy, me, firstId, DecisionType.PERFORM_BLUE_ACTION, seed)) {
                return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
            }
            boolean drew = MarsGame.dealMark() > 0;
            if (!determinized && drew) {
                return new BluePairEval(BLUE_PAIR_DETERMINIZE, Float.NaN);
            }
            copy.refreshMilestonesForValuation(marsContext(copy, me));
            if (copy.gameEndCondition()) {
                return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
            }
            if (copy.getStateType() != StateType.PERFORM_BLUE_ACTION
                    || copy.getCurrentPhase() != game.getCurrentPhase()) {
                return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
            }
            boolean secondAvailable = false;
            for (Card card : blueActionDecisions.available(copy, me)) {
                if (card.getId() == secondId) {
                    secondAvailable = true;
                    break;
                }
            }
            if (!secondAvailable) {
                return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
            }
            MarsGame secondCopy = new MarsGame(copy);
            Player me2 = secondCopy.getPlayerByUuid(player.getUuid());
            if (me2 == null) {
                return new BluePairEval(BLUE_PAIR_FAIL, Float.NaN);
            }
            MarsGame.resetDealMark();
            if (!applyOn(secondCopy, me2, secondId, DecisionType.PERFORM_BLUE_ACTION, seed)) {
                return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
            }
            if (!determinized && MarsGame.dealMark() > 0) {
                return new BluePairEval(BLUE_PAIR_DETERMINIZE, Float.NaN);
            }
            secondCopy.refreshMilestonesForValuation(marsContext(secondCopy, me2));
            float value;
            if (secondCopy.gameEndCondition()) {
                value = terminalValue(secondCopy, me2, seed);
            } else {
                if (secondCopy.getStateType() != StateType.PERFORM_BLUE_ACTION
                        || secondCopy.getCurrentPhase() != game.getCurrentPhase()) {
                    return new BluePairEval(BLUE_PAIR_ILLEGAL, Float.NaN);
                }
                value = valueAt(secondCopy, me2, observationBuilder.build(secondCopy, me2), determinized);
            }
            if (!Float.isFinite(value)) {
                return new BluePairEval(BLUE_PAIR_FAIL, Float.NaN);
            }
            return new BluePairEval(BLUE_PAIR_LEGAL, value);
        } catch (RuntimeException error) {
            return new BluePairEval(BLUE_PAIR_FAIL, Float.NaN);
        }
    }

    /** Direct blue second-action pair scorer on the treated seat only: raises scores[top[a]] by the max second-action V. */
    private void scoreBluePairs(MarsGame game, Player player, List<Candidate> options, float[] scores, int stopId,
                                long seed) {
        int[] top = topPairSlots(options, scores, stopId, bluePairsTop);
        boolean anyLegal = false;
        for (int a = 0; a < top.length; a++) {
            if (top[a] < 0) {
                continue;
            }
            int firstId = options.get(top[a]).id();
            for (int b = 0; b < top.length; b++) {
                if (top[b] < 0) {
                    continue;
                }
                int secondId = options.get(top[b]).id();
                bluePairCalls.incrementAndGet();
                BluePairEval eval = evalBluePair(game, player, firstId, secondId, seed, false);
                if (eval.status == BLUE_PAIR_DETERMINIZE) {
                    bluePairDrawFallbacks.incrementAndGet();
                    eval = evalBluePair(game, player, firstId, secondId, seed, true);
                }
                if (eval.status == BLUE_PAIR_LEGAL) {
                    float scaled = eval.value * 1000f;
                    if (!Float.isFinite(scaled)) {
                        bluePairFailFallbacks.incrementAndGet();
                        continue;
                    }
                    bluePairLegalPairs.incrementAndGet();
                    anyLegal = true;
                    int pairScore = Math.round(scaled);
                    if (pairScore > scores[top[a]]) {
                        scores[top[a]] = pairScore;
                    }
                } else if (eval.status == BLUE_PAIR_FAIL) {
                    bluePairFailFallbacks.incrementAndGet();
                }
            }
        }
        if (anyLegal) {
            bluePairPairMenus.incrementAndGet();
        }
    }

    /** The candidate index search() would actually return from a scores[] array through the rankThis policy STOP gate. */
    private int blueReturnedIndex(List<Candidate> options, float[] scores, float bestOfStop, int policy,
                                  Decision decision, Player player, int stopId) {
        int bestCard = -1;
        float bestCardScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < scores.length; i++) {
            if (options.get(i).id() != stopId && scores[i] > bestCardScore) {
                bestCardScore = scores[i];
                bestCard = i;
            }
        }
        if (policy < 0 || options.get(policy).id() == stopId) {
            float margin = stopMargins.getOrDefault(decision.type(), stopMargin);
            boolean marginSaysBuild = margin > 0f && bestCard >= 0 && bestCardScore - bestOfStop > margin;
            boolean gated = gatesMenu(decision.type(), player) && bestCard >= 0;
            float menuMargin = junkMargins.getOrDefault(decision.type(), junkMargin);
            if (JUNK_MARGIN2 != null && player != null && player.getDifficulty() != null
                    && player.getDifficulty().isStrongAgent()) {
                menuMargin = JUNK_MARGIN2;
            }
            boolean freeRemoval = gated && bestCardScore >= bestOfStop + menuMargin;
            if ((!mustBuild && !marginSaysBuild && !freeRemoval) || bestCard < 0) {
                return policy;
            }
        }
        if (bestCard < 0) {
            return policy;
        }
        return policyChoiceTypes.contains(decision.type()) ? policy : bestCard;
    }

    private static int bestNonStopIndex(List<Candidate> options, float[] scores, int stopId) {
        int best = -1;
        float bestScore = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < scores.length && i < options.size(); i++) {
            if (options.get(i).id() != stopId && Float.isFinite(scores[i]) && scores[i] > bestScore) {
                bestScore = scores[i];
                best = i;
            }
        }
        return best;
    }

    private Integer scorePair(MarsGame game, Player player, int firstId, int secondId, long seed) {
        try {
            if (CardPreference.configured()) {
                CardPreference.SEARCH_PAIR.increment();
            }
            if (CardPreference.prefers(player, firstId) || CardPreference.prefers(player, secondId)) {
                // The pair path is what runs with `search.pairs=true` (the deployed flags), so the decision-gap arm has
                // to force the card here too - the single-candidate `score` is not on this path.
                if (PREFERENCE_HITS.getAndIncrement() < 5) {
                    System.out.printf("[PREF] forced pair %d/%d (plan %d)%n", firstId, secondId, PlanCodes.code(player));
                }
                return Integer.MAX_VALUE / 4;
            }
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            boolean sampledPair = fullOpponentObs && symmetric && treatedSeat(player);
            boolean legacyPair = legacyPairUndeterminized && treatedSeat(player);
            if (legacyPair) {
                long n = legacyPairHits.incrementAndGet();
                if (n <= 5 || n % 5000 == 0) {
                    System.out.println("[LEGACY-PAIR] hits=" + n);
                }
            }
            if (!legacyPair && (determinizeAfterstate || sampledPair)) {
                Determinizer.shuffle(copy, me.getUuid(), seed);
                long n = pairDeterminizeHits.incrementAndGet();
                if (n <= 5 || n % 5000 == 0) {
                    System.out.println("[PAIR-DET] hits=" + n);
                }
            }
            boolean legacyApply = legacyApplyRng && treatedSeat(player);
            boolean pinned = !legacyApply && determinizeAfterstate;
            java.util.Random previous = pinned
                    ? ScopedRandom.push(new java.util.Random(seed ^ APPLY_RNG_SALT)) : null;
            try {
                applyBuild(copy, me, firstId);
                copy.refreshMilestonesForValuation(marsContext(copy, me));
                if (copy.gameEndCondition()) {
                    return Math.round(terminalValue(copy, me, seed) * 1000f);
                }
                applyBuild(copy, me, secondId);
                copy.refreshMilestonesForValuation(marsContext(copy, me));
                if (copy.gameEndCondition()) {
                    return Math.round(terminalValue(copy, me, seed) * 1000f);
                }
                return Math.round(valueAt(copy, me, observationBuilder.build(copy, me), sampledPair) * 1000f);
            } finally {
                if (pinned) {
                    ScopedRandom.pop(previous);
                }
            }
        } catch (RuntimeException e) {
            return null;
        }
    }

    private static Player otherPlayer(MarsGame game, Player me) {
        for (Player candidate : game.getPlayerUuidToPlayer().values()) {
            if (!candidate.getUuid().equals(me.getUuid())) {
                return candidate;
            }
        }
        return null;
    }

    /** A re-entrant call (input / payment of the simulated build) is answered by the policy, not by the search. */
    private int innerChoice(Decision decision) {
        int index = neuralPolicy.choose(decision, strongAnswer.get());
        return index < 0 ? 0 : index;
    }

    private static double sigmoid(float logit) {
        return 1.0 / (1.0 + Math.exp(-logit));
    }

    /** Diagnostic: which observation features move when a card is built (the largest changes first). */
    private synchronized void reportDelta(float[] before, float[] after) {
        List<String> names;
        try {
            names = ObservationBuilder.names();
        } catch (RuntimeException e) {
            names = List.of();
        }
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < Math.min(before.length, after.length); i++) {
            order.add(i);
        }
        order.sort((x, y) -> Float.compare(Math.abs(after[y] - before[y]), Math.abs(after[x] - before[x])));
        System.out.printf(Locale.ROOT, "[SEARCH-DEBUG] V(before) = %.4f, V(best afterstate) = %.4f%n",
                sigmoid(logit(before)), sigmoid(logit(after)));
        for (int k = 0; k < Math.min(12, order.size()); k++) {
            int i = order.get(k);
            if (before[i] == after[i]) {
                break;
            }
            System.out.printf(Locale.ROOT, "[SEARCH-DEBUG]   %-55s %+.3f -> %+.3f%n",
                    i < names.size() ? names.get(i) : ("#" + i), before[i], after[i]);
        }
    }

    private void report() {
        if (blueStopGateOnMenus.get() > 0 || blueStopGateOffMenus.get() > 0) {
            System.out.printf(Locale.ROOT, "[BLUE-STOP-GATE] onMenus=%d onStops=%d offMenus=%d offWouldStops=%d%n",
                    blueStopGateOnMenus.get(), blueStopGateOnStops.get(), blueStopGateOffMenus.get(),
                    blueStopGateOffWouldStops.get());
        }
        if (stopExplore) {
            System.out.printf(Locale.ROOT, "[STOP-EXPLORE] offered=%d fired=%d p=%.3f%n",
                    stopExploreOffered.get(), stopExploreFired.get(), stopExploreP);
        }
        if (!hasCritic() || (decisions.get() == 0 && corpDecisions.get() == 0 && !bluePairs)) {
            return;
        }
        if (corpDecisions.get() > 0 || corpChoices.get() > 0) {
            System.out.printf(Locale.ROOT, "[CORP-PLAYOUT] decisions=%d choices=%d changed=%d fallbacks=%d%n",
                    corpDecisions.get(), corpChoices.get(), corpChanged.get(), corpFallbacks.get());
        }
        if (bluePairs) {
            System.out.printf(Locale.ROOT, "[BLUE-PAIRS] top=%d treatedMenus=%d otherBlueMenus=%d otherPairMenus=%d "
                            + "otherCalls=%d pairMenus=%d calls=%d legalPairs=%d drawFallbacks=%d failFallbacks=%d "
                            + "changed=%d%n", bluePairsTop, bluePairTreatedMenus.get(), bluePairOtherBlueMenus.get(),
                    bluePairOtherPairMenus.get(), bluePairOtherCalls.get(), bluePairPairMenus.get(), bluePairCalls.get(),
                    bluePairLegalPairs.get(), bluePairDrawFallbacks.get(), bluePairFailFallbacks.get(),
                    bluePairChanged.get());
        }
        if (decisions.get() == 0) {
            return;
        }
        long n = decisions.get();
        long treeSeen = treeMenusTreated.get() + treeMenusOther.get();
        if (treeMenus.get() > 0 || treeRootMenus.get() > 0 || treeSeen > 0) {
            // Review 41: treeTurnChoice never incremented treeMenus, so a live line tree printed no [TREE] split at all.
            // The treated/other counts come from search() (incremented on every tree menu before either tree path).
            System.out.println("[TREE] " + treeSeen + " menus (" + treeMenusTreated.get() + " on the treated seat, "
                    + treeMenusOther.get() + " on the other), " + treeZeroVisits.get()
                    + " candidates the PUCT never sampled (they cannot win)");
        }
        if (treeRootMenus.get() > 0) {
            long menus = treeRootMenus.get();
            long candidates = treeRootCandidates.get();
            System.out.printf(Locale.ROOT, "[TREE-LINE] %d root menus, %.1f candidates each, %d pruned by the policy's "
                            + "breadth (%.1f%%)%n", menus, (double) candidates / menus, treePrunedCandidates.get(),
                    candidates == 0 ? 0.0 : 100.0 * treePrunedCandidates.get() / candidates);
        }
        if (pairsMenus.get() > 0) {
            System.out.printf(Locale.ROOT, "[PAIRS] top=%d menus=%d calls=%d changed=%d%n",
                    pairsTop, pairsMenus.get(), pairsCalls.get(), pairsChanged.get());
        }
        if (pairsProbe) {
            System.out.printf(Locale.ROOT, "[PAIRS-PROBE] top=%d menus=%d changed=%d%n",
                    pairsTop, pairsProbeMenus.get(), pairsProbeChanged.get());
        }
        if (treeProbe && !treeProbeByType.isEmpty()) {
            for (java.util.Map.Entry<DecisionType, long[]> entry : new java.util.TreeMap<>(treeProbeByType).entrySet()) {
                long[] slot = entry.getValue();
                System.out.printf(Locale.ROOT, "[TREE-PROBE] %s menus=%d changed=%d fallbacks=%d%n",
                        entry.getKey(), slot[0], slot[1], slot[2]);
            }
            for (java.util.Map.Entry<DecisionType, long[]> entry : new java.util.TreeMap<>(treeProbeChildTypes).entrySet()) {
                System.out.printf(Locale.ROOT, "[TREE-PROBE-CHILD] %s lines=%d%n", entry.getKey(), entry.getValue()[0]);
            }
        }
        if (debugJunk && junkSamples.get() > 0) {
            for (java.util.Map.Entry<DecisionType, long[]> entry : new java.util.TreeMap<>(junkByType).entrySet()) {
                long[] slot = entry.getValue();
                System.out.printf(Locale.ROOT, "[JUNK-TYPE] %-24s %6d gated, free %5d (%.1f%%), gap min %d mean %.1f max %d "
                                + "median-ish %d milli%n", entry.getKey(), slot[0], slot[1],
                        100.0 * slot[1] / Math.max(1, slot[0]), slot[3], (double) slot[2] / Math.max(1, slot[0]), slot[4],
                        slot[2] / Math.max(1, slot[0]));
            }
            System.out.printf(Locale.ROOT, "[JUNK] %d mulligan afterstates founded a corporation; %d gated decisions, "
                            + "free %d (%.1f%%), gap min %d mean %.1f max %d milli%n",
                    mulliganCorps.get(),
                    junkSamples.get(), junkFree.get(), 100.0 * junkFree.get() / junkSamples.get(),
                    junkMin.get(), (double) junkSum.get() / junkSamples.get(), junkMax.get());
        }
        System.out.println(String.format(Locale.ROOT,
                "[SEARCH] %d decisions, %.1f candidates each, %.2f ms per decision, %.1f%% of the choices differ "
                        + "from the policy, %.1f%% chose stop, mean V(best build) - V(stop) = %+.3f logit, "
                        + "%d unusable candidates",
                n, candidates.get() / (double) n, nanos.get() / 1e6 / n,
                100.0 * disagreements.get() / n, 100.0 * stops.get() / n, gainSum.get() / 1000.0 / n,
                failures.get()));
        if (menuDecisions.get() > 0) {
            // The headroom this search can not touch: a decision that offered cards while the policy declined to build.
            System.out.println(String.format(Locale.ROOT,
                    "[SEARCH] %d decisions offered a card to build, the policy declined %d of them (%.1f%%)",
                    menuDecisions.get(), policyStops.get(), 100.0 * policyStops.get() / menuDecisions.get()));
        }
    }
}


