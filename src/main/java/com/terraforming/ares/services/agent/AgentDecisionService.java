package com.terraforming.ares.services.agent;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.CardAction;
import com.terraforming.ares.model.CardColor;
import com.terraforming.ares.model.Constants;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.turn.DiscardCardsTurn;
import com.terraforming.ares.model.turn.TurnType;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.ai.turnProcessors.AiTurnService;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * Entry point used by the AI turn processors of the AGENT difficulty.
 * A trained model is used for a decision type only when one is loaded for that type; every other decision is played by
 * {@link DecisionAgent} (uniform random, unless a test replaces it).
 */
@Service
@RequiredArgsConstructor
public class AgentDecisionService {
    private static final java.util.concurrent.atomic.AtomicLong COLLECT_INCOME_VALUE_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong COLLECT_INCOME_VALUE_DIFFS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong COLLECT_INCOME_VALUE_DELTA_SUM =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_VALUE_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_VALUE_MULTI =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_VALUE_DIFFS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_VALUE_DELTA_SUM =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_ALL_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong FREE_BLUE_ALL_AFTER_FIRST =
            new java.util.concurrent.atomic.AtomicLong();
    private final PickPhaseDecisions pickPhaseDecisions;
    private final CorporationDecisions corporationDecisions;
    private final MulliganDecisions mulliganDecisions;
    private final MulliganRanker mulliganRanker;
    private final HandCardDecisions handCardDecisions;
    private final StandardActionDecisions standardActionDecisions;
    private final BuildCardDecisions buildCardDecisions;
    private final BuildPaymentDecisions buildPaymentDecisions;
    private final BuildInputDecisions buildInputDecisions;
    private final BlueActionDecisions blueActionDecisions;
    private final BlueInputDecisions blueInputDecisions;
    private final UnmiRtDecisions unmiRtDecisions;
    private final CollectIncomeDecisions collectIncomeDecisions;
    private final DecisionAgent agent;
    private final NeuralPolicy neuralPolicy;
    private final OnePlySearch onePlySearch;
    private final DecisionLogs decisionLogs;
    private final AiTurnService aiTurnService;
    private final CardService cardService;
    private final GuaranteedActions guaranteedActions;
    /**
     * The engine's own placement/input heuristic. When the search has no opinion (no value model, or a slot it cannot
     * rank) the input must not fall back to a uniform draw: the legacy seat resolves it here, and a card placed on the
     * first legal cell is a card thrown away (owner, 27/11).
     */
    private final com.terraforming.ares.services.ai.helpers.AiCardBuildParamsService buildParamsService;
    /** The engine's own project projection, used by the {@code buildChoice=legacy} probe only. */
    private final com.terraforming.ares.services.ai.turnProcessors.AiBuildProjectService aiBuildProjectService;
    private final ObservationBuilder observationBuilder;
    /**
     * The last decision of each (game, player): its action has been applied by the time the player decides again, and
     * that state is what the search reads as the afterstate of the action. Recording it here keeps the value training
     * data in the distribution the search asks about.
     */
    private final Map<String, Decision> lastDecision = new java.util.concurrent.ConcurrentHashMap<>();
    /** Default-off full-round phase-sequence planner treatment (lazy to avoid a Spring bean cycle). */
    @Autowired
    @Lazy
    private com.terraforming.ares.selfplay.FullRoundPlanProbe roundPlanProbe;
    private static final java.util.concurrent.atomic.AtomicLong ROUND_PLANNER_AUDIT_HITS =
            new java.util.concurrent.atomic.AtomicLong();
    private static final java.util.concurrent.atomic.AtomicLong ROUND_PLANNER_AUDIT_DIFFS =
            new java.util.concurrent.atomic.AtomicLong();

    private static String key(MarsGame game, Player player) {
        return System.identityHashCode(game) + "/" + player.getUuid();
    }

    /**
     * Afterstates are a diagnostic stream (the value of the state one action later); off by default because they add a
     * third of the data volume and, measured 2026-11-15, training the critic on them costs 3.7 points of win rate.
     * {@code -Dares.agent.afterstates=true} turns them back on.
     * <p>
     * Read PER CALL, not into a static final (12/13): a static final freezes the value at class load, so a test (or a cell
     * wrapper that sets the property later) could not turn the stream on at all - the same class as a flag that does
     * nothing, and it made AfterstateRecordingTest fail with "no afterstate rows" while the switch existed.
     */
    private static boolean recordAfterstates() {
        return Boolean.parseBoolean(System.getProperty("ares.agent.afterstates", "false"));
    }

    /** Records "the state one action after my previous decision" before the new decision is made. */
    private void recordAfterstate(MarsGame game, Player player) {
        if (!recordAfterstates()) {
            return;
        }
        Decision previous = lastDecision.remove(key(game, player));
        if (previous == null || !decisionLogs.isRecording()) {
            return;
        }
        Decision afterstate = new Decision(DecisionType.AFTERSTATE, player.getUuid(),
                observationBuilder.build(game, player),
                List.of(new Candidate(0, new float[]{0f})));
        if (!onePlySearch.isBusy()) {
            if (!onePlySearch.isBusy()) {
            decisionLogs.record(game, player, afterstate, 0);
        }
        }
    }
    private static final int[] PHASE_PREFERENCE = parsePhases(System.getProperty("ares.agent.preferPhase", ""));
    /** Owner's A/B (22/11): no phase 3 when no active card on the table can be used, even with the phase upgrade. */
    private static final boolean NO_EMPTY_PHASE3 =
            Boolean.parseBoolean(System.getProperty("ares.agent.heuristic.noEmptyPhase3", "false"));
    /** Owner's A/B (22/11): pick phase 5 with this probability when it is legal. */
    private static final boolean APPLY_TO_AGENT = Boolean.parseBoolean(System.getProperty("ares.agent.heuristic.applyToAgent", "false"));
    /** Voluntary (not forced) card selling; {@code -Dares.agent.sell=false} turns it off entirely. */
    private static final boolean VOLUNTARY_SELL = Boolean.parseBoolean(System.getProperty("ares.agent.sell", "true"));
    /**
     * THE SECOND-SEAT SELL OVERRIDE (critic round 6, B4): a league corpus pits our seat (sell=false) against the served
     * champion, whose own config sells voluntarily. Without a per-seat value the flag is global and the champion would be
     * recorded playing our economy, not its own. Absent or empty = inherit {@link #VOLUNTARY_SELL}.
     */
    private static final String SELL_SECOND_RAW = System.getProperty("ares.agent.sell2", "").trim();
    private static final boolean VOLUNTARY_SELL_SECOND = SELL_SECOND_RAW.isEmpty()
            ? VOLUNTARY_SELL : Boolean.parseBoolean(SELL_SECOND_RAW);
    /** Opening-hand mulligan; {@code -Dares.agent.mulligan=false} keeps the hand, like the legacy RANDOM seat. */
    private static final boolean MULLIGAN_ENABLED = Boolean.parseBoolean(System.getProperty("ares.agent.mulligan", "true"));
    /** MIRROR PROBE (owner, 13/12): the SECOND seat keeps its whole opening hand while the first mulligans as usual. */
    private static final boolean MULLIGAN_KEEP_SECOND = Boolean.parseBoolean(System.getProperty("ares.agent.mulliganKeep2", "false"));
    /** THE VALUE MULLIGAN (owner, 13/12): the SECOND seat prices 40 deck cards through VALUE and discards every hand card below their mean. */
    private static final boolean MULLIGAN_VALUE_SECOND = Boolean.parseBoolean(System.getProperty("ares.agent.mulliganValue2", "false"));
    /** The deck sample size of the value mulligan (owner: "take 40 cards from the deck"). */
    private static final int MULLIGAN_SAMPLE = Integer.parseInt(System.getProperty("ares.agent.mulliganSample", "40"));
    private static final boolean DEBUG_SEED = Boolean.parseBoolean(System.getProperty("ares.seed.debug", "false"));
    private static final java.util.concurrent.atomic.AtomicInteger MULLIGAN_DEBUG = new java.util.concurrent.atomic.AtomicInteger();
    /**
     * {@code -Dares.agent.inputs=heuristic}: resolve placement, tags and blue-action targets with the engine's helper
     * instead of the value. A probe style (owner, 27/11, METHOD 22): the critic cannot learn that a card pays while
     * every card is placed on the first legal cell, because then no game contains a well-placed card. The style's gain
     * counts only if it survives its removal - retrain on its corpus and play without it.
     */
    private static final boolean HEURISTIC_INPUTS =
            "heuristic".equalsIgnoreCase(System.getProperty("ares.agent.inputs", "value").trim());
    /**
     * {@code -Dares.agent.noStandard=true}: remove the paid standard projects (ocean, forest, temperature) from the
     * phase-3 menu. A probe style (owner, 27/11): money can only go into cards and blue actions, so the games can show
     * whether a card pays. Free conversions (heat, plants) stay.
     */
    private static final boolean NO_PAID_STANDARD =
            Boolean.parseBoolean(System.getProperty("ares.agent.noStandard", "false"));
    /**
     * {@code -Dares.agent.buildChoice=legacy}: choose the built card with the engine's own project projection
     * ({@code AiBuildProjectService.getBestProjectToBuild}), the way the NETWORK seat does. A probe style (owner,
     * 27/11): "build everything" makes the marginal card junk (the card price fell from 0.95 to 0.58 points in the
     * corpus), so the games that teach a card's value must contain GOOD cards.
     */
    private static final boolean LEGACY_BUILD_CHOICE =
            "legacy".equalsIgnoreCase(System.getProperty("ares.agent.buildChoice", "value").trim());
    /**
     * {@code -Dares.agent.buildChoice=random}: choose the built card uniformly among the NON-STOP candidates. The true
     * null for the card-ranking metric: the gate stays as it is and only the card choice is random. (The
     * {@code explore=1.0} flag randomises the stop too, so it cannot answer "is the critic's card ranking worth
     * anything".)
     */
    private static final boolean RANDOM_BUILD_CHOICE =
            "random".equalsIgnoreCase(System.getProperty("ares.agent.buildChoice", "value").trim());
    /**
     * {@code -Dares.agent.buildChoice=points}: choose the built card with the highest PRINTED victory points — the
     * oracle for "how much headroom does the card ranking have". The engine knows the number, a human sees it on the
     * card, and the critic has never been given it (L208); if this beats the critic's own ranking, the missing feature
     * is the defect, not the training.
     */
    private static final boolean POINTS_BUILD_CHOICE =
            "points".equalsIgnoreCase(System.getProperty("ares.agent.buildChoice", "value").trim());    private static final double PHASE5_RATE =
            Math.max(0.0, Math.min(1.0, Double.parseDouble(System.getProperty("ares.agent.heuristic.phase5Rate", "0"))));
    /**
     * Colour practice of the data generator (off by default): {@code -Dares.agent.preferColor=red|green|blue} takes the first offered card of that
     * colour at the build and draft menus, so a corpus exists in which the plan was actually played. Not a rule of the player: it is off unless
     * asked for, and the shipped bundle never sets it. See {@link ColourNudge}.
     */
    private static final String PREFER_COLOUR = System.getProperty("ares.agent.preferColor", "").trim();
    private static final double COLOUR_NUDGE_RATE =
            Math.max(0.0, Math.min(1.0, Double.parseDouble(System.getProperty("ares.agent.colorNudgeRate", "1"))));
    private static final java.util.Set<DecisionType> COLOUR_NUDGE_TYPES =
            java.util.EnumSet.of(DecisionType.BUILD_CARD, DecisionType.DRAFT_CARDS);
    /**
     * Menus where the action REMOVES a card: there the colour nudge keeps the preferred colour and gives up the others, so "practice red" means
     * "keep the red cards and discard/sell the rest". Separate set because the direction of the nudge is inverted.
     */
    private static final java.util.Set<DecisionType> COLOUR_KEEP_TYPES =
            java.util.EnumSet.of(DecisionType.MULLIGAN, DecisionType.DISCARD_CARDS,
                    DecisionType.SELL_CARDS, DecisionType.SELL_CARDS_LAST_ROUND);
    /**
     * Tag practice of the data generator (off by default): {@code -Dares.agent.preferTag=microbe} takes cards carrying that tag at the build and draft
     * menus and keeps them where a card has to be given up. Reason (owner, 20/11): microbes are too few to be a strategy, but they may complement a
     * good result, and a plan can only be learned from games in which it was played. See {@link TagNudge}.
     */
    private static final String PREFER_TAG = System.getProperty("ares.agent.preferTag", "").trim();
    /**
     * Which seat the tag practice applies to ({@code -Dares.agent.preferTagSeat=AGENT_V2}), so one seat of a head-to-head
     * can play the style and the other cannot - the A/B the style tournament needs. Empty = every seat (the old behaviour).
     */
    private static final String PREFER_TAG_SEAT =
            System.getProperty("ares.agent.preferTagSeat", "").trim();
    /**
     * Set practice of the data generator (off by default): {@code -Dares.agent.preferSet=microbe} chases the cards that hold, produce, consume or hand
     * over a microbe (see {@link MicrobeCards}). The owner's correction (20/11): the MICROBE TAG is the wrong definition - the plan is the resource.
     */
    private static final String PREFER_SET = System.getProperty("ares.agent.preferSet", "").trim();
    /**
     * How often the phase preference is allowed to fire (1 = always). Below 1 it becomes a preference rather than a compulsion, which is what a
     * corpus of "this phase is played more" needs if the player is to keep its own judgement in the other rounds (owner, 20/11).
     */
    /**
     * {@code -Dares.agent.preferPhase2=3}: the SECOND seat's phase PRIORITY list, the per-seat twin of {@code preferPhase}.
     * <p>
     * Why (05/12, L509): the abuser world needs the OPPONENT to be a caller while our seat plays normally. The distribution
     * profile is a nudge (it dampens the share, 21.4 % -> 12.3 % in the 03/12 probe) and cannot produce a caller; the priority
     * list can, and it exists only globally - so a world with two different plans had no knob for "he calls, I do not".
     */
    private static final int[] PHASE_PREFERENCE2 = parsePhases(System.getProperty("ares.agent.preferPhase2", ""));

    private static final double PREFER_PHASE_RATE = Math.max(0.0, Math.min(1.0,
            Double.parseDouble(System.getProperty("ares.agent.preferPhaseRate", "1"))));
    private static final double TAG_NUDGE_RATE = Math.max(0.0, Math.min(1.0,
            Double.parseDouble(System.getProperty("ares.agent.tagNudgeRate",
                    System.getProperty("ares.agent.colorNudgeRate", "1")))));
    /**
     * Exploration of the DATA GENERATOR, not of the player: {@code -Dares.agent.explore=BUILD_CARD:0.3,PICK_PHASE:0.5}
     * replaces the decision by a uniformly random candidate for the given decision type with the given probability.
     * <p>
     * Why this exists: training on games of one greedy player has a fixed point - the agent never calls phases 1/2/3 and
     * never builds an engine, so no game it plays (and therefore no value function trained on those games) can ever say
     * that an engine is worth building. Uniform random noise on individual decision heads is the cheapest way to obtain
     * the missing counterfactual games with their results, without copying anybody's strategy. Those games are used for
     * the critic (what does a position lead to) and never as a model of correct play.
     */
    /**
     * DATA GENERATOR ONLY ({@code -Dares.agent.pressBlueActions=true}): whenever a blue action can be pressed, press it.
     * A player that never does it produces no game in which a blue engine exists, so neither the critic nor the policy can
     * ever learn what an engine is worth (measured 2026-11-15: the value net prices "many blue actions" at nothing because
     * it has never seen a game with them). This is a data collection profile, not part of the player.
     */
    private static final boolean PRESS_BLUE_ACTIONS =
            Boolean.parseBoolean(System.getProperty("ares.agent.pressBlueActions", "false"));

    /**
     * DATA GENERATOR ONLY ({@code -Dares.agent.preferIncome=true}): among the cards the build menu offers, prefer one that
     * pays income. Measured causally (paired rollouts on 500 positions, 2026-11-15): forcing this plan for eight turns is
     * worth +1.7 +/- 1.4 points, while "press every blue action" is worth -1.2 +/- 1.2. The plan that pays for this player
     * is the economy, not the blue actions - so the games it generates are a little better than the plain ones, and the
     * policy can learn it from their outcomes.
     */
    private static final boolean PREFER_INCOME =
            Boolean.parseBoolean(System.getProperty("ares.agent.preferIncome", "false"));

    private static final Map<DecisionType, Double> EXPLORE =
            parseExplore(System.getProperty("ares.agent.explore", ""), true);
    /**
     * {@code -Dares.agent.generation.saveAbove=N}: a MEASUREMENT instrument for the data, not a rule of the player. While
     * generating, a build is declined while the player holds more than N MC, so the corpus contains the state the player never
     * produces on its own: a large stockpile and, later in the same game, its conversion into points.
     * <p>
     * Why (owner, 19/11, from a human game): the value prices money correctly (200 MC -> +2.9 logit) but the player's own states
     * never exceed ~60 MC (p95 13), so the conversion line is outside its experience and it never contests the opponent's. The
     * games stay competent - only the spending is deferred. Negative (default) disables the instrument.
     */
    private static final int SAVE_ABOVE = Integer.parseInt(System.getProperty("ares.agent.generation.saveAbove", "-1"));
    /**
     * {@code -Dares.agent.explore.guided=BUILD_CARD:0.3,PICK_PHASE:0.3}: at the probability given by {@link #EXPLORE}, instead
     * of a UNIFORM random candidate, sample from {@code softmax(searchScore / temperature)} - the search's own opinion, blurred.
     * <p>
     * Why it matters (owner, 19/11): uniform exploration tries a strategy at a random moment with random cards, so the corpus
     * contains bad play of that strategy, and a corpus inherits the strength of the player that played it - the student ends up
     * at 21-33%. AlphaZero explores the SEARCH (root noise over plausible moves), which produces competent but different games.
     * That is the only kind of data that can teach a plan the player does not choose itself.
     */
    private static final Map<DecisionType, Double> GUIDED =
            parseExplore(System.getProperty("ares.agent.explore.guided", ""), false);

    /**
     * Records a decision unless a hypothetical computation is in progress (`OnePlySearch.isBusy`): a rollout plays hundreds of
     * decisions the game never took, and recording them pollutes the corpus with phantom rows and grows the log queue
     * without bound (measured 19/11: 921k pending rows and 8 GB of observation vectors, the generator dying every ~250 games).
     */
    private void record(MarsGame game, Player player, Decision decision, int index) {
        if (!onePlySearch.isBusy()) {
            decisionLogs.record(game, player, decision, index);
        }
    }

    /**
     * True while a search/rollout is running. A rollout plays HYPOTHETICAL decisions on a copy, so any recorder (the agent's
     * and the opponent's alike) must stay silent then - otherwise the corpus fills with phantom rows of continuations the
     * game never took (measured 19/11: 921k pending rows and 8 GB of pointless vectors).
     */
    public boolean inSearch() {
        return onePlySearch.isBusy();
    }

    /**
     * Targeted heuristics of the owner's A/B (22/11), applied only to {@link com.terraforming.ares.model.PlayerDifficulty#AGENT_V2}
     * so one seat of a self-play match can have them and the other cannot (models2 is pointed at the same bundle, so the only
     * difference is the rule):
     * <ul>
     *   <li>{@code -Dares.agent.heuristic.noEmptyPhase3=true}: never pick phase 3 when no active card on the table can be
     *       used, even with the phase upgrade - the owner's reading is that an empty phase 3 bought for the upgrade cards
     *       is a losing habit;</li>
     *   <li>{@code -Dares.agent.heuristic.phase5Rate=P}: pick phase 5 with probability P when it is legal (the owner's
     *       "1-2% more often").</li>
     * </ul>
     */
    private int heuristicPhase(MarsGame game, Player player, Decision decision, int id) {
        int phase = id;
        if (NO_EMPTY_PHASE3 && phase == 3 && !hasActivatableCard(game, player)) {
            phase = candidatePhase(decision, 5);
            if (phase < 0) {
                phase = candidatePhase(decision, 1);
            }
            if (phase < 0) {
                phase = candidatePhase(decision, 2);
            }
            if (phase < 0) {
                phase = candidatePhase(decision, 4);
            }
            if (phase < 0) {
                phase = id;
            }
        }
        if (PHASE5_RATE > 0 && phase != 5 && ScopedRandom.nextDouble() < PHASE5_RATE) {
            int five = candidatePhase(decision, 5);
            if (five >= 0) {
                phase = five;
            }
        }
        return phase;
    }

    private boolean hasActivatableCard(MarsGame game, Player player) {
        for (Integer playedId : player.getPlayed().getCards()) {
            Card card = cardService.getCard(playedId);
            if (card == null || !card.isActiveCard()) {
                continue;
            }
            if (blueInputDecisions.canActivate(game, player, card)) {
                return true;
            }
        }
        return false;
    }

    private static int candidatePhase(Decision decision, int phase) {
        for (int i = 0; i < decision.candidates().size(); i++) {
            if (decision.candidates().get(i).id() == phase) {
                return i;
            }
        }
        return -1;
    }

    public int pickPhase(MarsGame game, Player player) {
        if (roundPlanProbe != null) {
            roundPlanProbe.notePickPhase(game, player);
        }
        Integer committed = onePlySearch.planProbePhaseFor(player.getUuid());
        if (committed != null) {
            // A plan probe (see OnePlySearch.planProbe): the rollout is asked "if I commit to this phase", so it must not be
            // talked out of it by the policy. The engine rejects a repeat of the previous phase, so the commitment is only
            // used when it is legal.
            Decision probe = pickPhaseDecisions.build(game, player);
            for (int i = 0; i < probe.candidates().size(); i++) {
                if (probe.candidates().get(i).id() == committed) {
                    return committed;
                }
            }
        }
        Decision decision = pickPhaseDecisions.build(game, player);
        int forced = forcedPhase(decision, player);
        if (forced >= 0 && PREFER_PHASE_RATE < 1
                && ScopedRandom.nextDouble() >= PREFER_PHASE_RATE) {
            // A phase preference is a preference, not a compulsion (owner, 20/11): at a rate below 1 the player keeps its own choice in the rounds
            // where the dice do not fire, so a corpus of "phase 5 play" is produced without clamping the player to it.
            forced = -1;
        }
        int index = forced >= 0 ? forced : -1;
        if (index < 0 && (!PHASE_PROFILE.isEmpty() || !PHASE_PROFILE2.isEmpty() || !PHASE_PROFILE2_ROUND_MAPS.isEmpty())
                && ScopedRandom.nextDouble() < PHASE_PROFILE_RATE) {
            // A PHASE PROFILE is a distribution, not a priority list: "5:0.4,1:0.25,2:0.2,4:0.15" plays that mix of the
            // legal phases. The priority list above (`preferPhase=5,1,2`) can only say "first legal", which at rate 1
            // cycles 5->1->2 and never touches phase 4 - the economy starves and the corpus is not the plan the owner
            // described (critic, 01/12, section 3.1). Generation only: nothing about the profile is in the observation.
            index = profilePhase(decision, game, player,
                    phaseProfileWeights(game, player));
        }
        if (index < 0 && PlanCodes.rollNudge() && PlanCodes.preferBuildPhases(player)) {
            // Coverage nudge of the generator (bit 8), not a rule of the player: without it no recorded game of the policy
            // ever picks phases 1/2, so the outcome can never say whether a build-phase style pays. Conditional on holding
            // a card the phase could build - an unconditional nudge would only generate games that starve (the income phase
            // would then depend on the dummy), and the outcome would measure the starvation, not the phase.
            index = buildPhaseWithWork(decision, player);
        }
        if (index < 0) {
            int chosen = choose(game, player, decision);
            int id = decision.candidates().get(chosen).id();
            if ((player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2 || (APPLY_TO_AGENT && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT))) {
                int nudged = heuristicPhase(game, player, decision, chosen);
                return decision.candidates().get(nudged).id();
            }
            return id;
        }
        record(game, player, decision, index);
        return decision.candidates().get(index).id();
    }

    /** The build phase whose cards this hand actually holds: 1 for a green card, otherwise 2 for a blue/red one. */
    private int buildPhaseWithWork(Decision decision, Player player) {
        boolean green = false;
        boolean other = false;
        for (Integer id : player.getHand().getCards()) {
            Card card = cardService.getCard(id);
            if (card == null) {
                continue;
            }
            if (card.getColor() == CardColor.GREEN) {
                green = true;
            } else if (card.getColor() == CardColor.BLUE || card.getColor() == CardColor.RED) {
                other = true;
            }
        }
        if (green) {
            return firstCandidate(decision, 1);
        }
        return other ? firstCandidate(decision, 2) : -1;
    }

    private static int firstCandidate(Decision decision, int... ids) {
        for (int wanted : ids) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == wanted) {
                    return i;
                }
            }
        }
        return -1;
    }

    /**
     * Diagnostic override: {@code -Dares.agent.preferPhase=1,2} makes the agent take the first of those phases that is
     * legal. The phase pick is a first-class decision (the picker gets an extra build, a discount, an extra income or an
     * extra drafted card, see docs/GAME_RULES.md) and the agent picks income or draft in ~97% of the rounds. Forcing a
     * preference measures whether that is skill or habit; without the flag nothing changes.
     */
    private static int forcedPhase(Decision decision, Player player) {
        // PER SEAT (review 8, 07/12): this used to fall back to OUR preference for the second seat, so `--prefer-phase` (a
        // world where OUR seat is forced) silently forced the OPPONENT to the same phase too - the one knob the 05/12 caller
        // world was built for ("he calls, I do not") worked only because `preferPhase2` is set there, and every world that
        // set only our side got a mirrored opponent. A preference on one seat must not leak into the other.
        boolean secondSeat = player != null
                && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2;
        int[] preference = secondSeat ? PHASE_PREFERENCE2 : PHASE_PREFERENCE;
        if (preference.length == 0) {
            return -1;
        }
        for (int wanted : preference) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == wanted) {
                    return i;
                }
            }
        }
        return -1;
    }

    private static int[] parsePhases(String spec) {
        if (spec == null || spec.isBlank()) {
            return new int[0];
        }
        List<Integer> phases = new ArrayList<>();
        for (String part : spec.split(",")) {
            if (!part.isBlank()) {
                phases.add(Integer.parseInt(part.trim()));
            }
        }
        return phases.stream().mapToInt(Integer::intValue).toArray();
    }

    /**
     * {@code -Dares.agent.phaseProfile=5:0.4,1:0.25,2:0.2,4:0.15}: the GENERATOR plays that distribution over the legal
     * phases (rate {@code -Dares.agent.phaseProfileRate}). A priority list cannot express a plan - at rate 1 it cycles
     * the listed phases in order and the economy starves (critic, 01/12). Nothing about the profile enters the
     * observation, so at play the player must have learned it.
     */
    private static final Map<Integer, Double> PHASE_PROFILE =
            parseProfile(System.getProperty("ares.agent.phaseProfile", ""));
    /**
     * {@code -Dares.agent.phaseProfileWhen=3:0.05,1:0.25,2:0.35,5:0.25,4:0.1} plus
     * {@code -Dares.agent.phaseProfileCondition=opponentBlueAtLeast:2}: a SECOND distribution used when the condition holds.
     * <p>
     * Why (owner, 03/12, L478): the profile is unconditional, so "leave phase 3 when the opponent's engine is stronger than
     * mine" cannot be expressed, and that is the plan a good player would switch to. This is a GENERATOR switch only - it
     * shapes which games are produced, never what the player does at play time (the observation carries no profile).
     */
    private static final Map<Integer, Double> PHASE_PROFILE_WHEN =
            parseProfile(System.getProperty("ares.agent.phaseProfileWhen", ""));
    /** {@code opponentBlueAtLeast:N} - the only condition so far, because it is the one the owner described. */
    private static final String PHASE_PROFILE_CONDITION =
            System.getProperty("ares.agent.phaseProfileCondition", "").trim();
    /**
     * {@code -Dares.agent.phaseProfile2=1:0.25,2:0.35,5:0.25,4:0.10,3:0.05}: the phase distribution of the SECOND model set
     * (AGENT_V2) only, the seat-B twin of {@code phaseProfile}.
     * <p>
     * Why (owner, 05/12): his wife beats the player by NOT calling phase 3 - she builds a phase-3 engine and lets the computer
     * call 3, so her engines fire on its calls while it feeds hers. A world that teaches the cost of feeding therefore needs an
     * opponent who plays an engine AND refuses to call phase 3, i.e. two different plans in one game - which the global
     * profile cannot express and the plan code bits do not include (they shape cards and build phases, not the pick).
     */
    private static final Map<Integer, Double> PHASE_PROFILE2 =
            parseProfile(System.getProperty("ares.agent.phaseProfile2", ""));
    /**
     * {@code -Dares.agent.phaseProfile2ByRound="1-4:1:0.35,2:0.35,3:0.15,4:0.10,5:0.05;5-99:3:0.55,1:0.15,2:0.15,4:0.10,5:0.05"}:
     * a SEQUENCE of plans for the second seat, one per round band.
     * <p>
     * Why (owner, 05/12 evening, L509): his wife's plan is sequenced - build the phase-3 engine first (phases 1-2), then stop
     * calling phase 3 and let the opponent call it. A static distribution cannot express it, and the engine refuses phase 3 when
     * the player has nothing to activate, so a "call 3 at 55 %" profile produced 32 % and a thinner engine. This is the
     * generator's way to express "build, then call".
     */
    private static final List<int[]> PHASE_PROFILE2_ROUND_BANDS = new java.util.ArrayList<>();
    private static final List<Map<Integer, Double>> PHASE_PROFILE2_ROUND_MAPS = new java.util.ArrayList<>();
    static {
        // Printed when the class loads: a conditional profile that never fires is indistinguishable from no profile at all.
        if (!PHASE_PROFILE_WHEN.isEmpty()) {
            System.out.println("[PLAN] profile when " + (PHASE_PROFILE_CONDITION.isEmpty() ? "(no condition - never used)"
                    : PHASE_PROFILE_CONDITION) + " -> " + PHASE_PROFILE_WHEN + " else " + PHASE_PROFILE);
        }
        if (!PHASE_PROFILE2.isEmpty()) {
            System.out.println("[PLAN] profile for the second seat -> " + PHASE_PROFILE2);
        }
        if (PHASE_PREFERENCE2.length > 0) {
            System.out.println("[PLAN] phase priority for the second seat -> " + java.util.Arrays.toString(PHASE_PREFERENCE2)
                    + " at rate " + PREFER_PHASE_RATE);
        }
        String byRound = System.getProperty("ares.agent.phaseProfile2ByRound", "").trim();
        if (!byRound.isEmpty()) {
            for (String part : byRound.split(";")) {
                String[] pieces = part.split(":", 2);
                if (pieces.length != 2) {
                    throw new IllegalStateException("phaseProfile2ByRound: '" + part + "' is not 'low-high:profile'");
                }
                String[] bounds = pieces[0].trim().split("-");
                if (bounds.length != 2) {
                    throw new IllegalStateException("phaseProfile2ByRound: '" + pieces[0] + "' is not 'low-high'");
                }
                Map<Integer, Double> profile = parseProfile(pieces[1]);
                if (profile.isEmpty()) {
                    throw new IllegalStateException("phaseProfile2ByRound: empty profile in '" + part + "'");
                }
                PHASE_PROFILE2_ROUND_BANDS.add(new int[]{Integer.parseInt(bounds[0].trim()),
                        Integer.parseInt(bounds[1].trim())});
                PHASE_PROFILE2_ROUND_MAPS.add(profile);
            }
            System.out.println("[PLAN] the second seat's plan by round: " + byRound);
        }
    }

    private static final double PHASE_PROFILE_RATE = Math.max(0.0, Math.min(1.0,
            Double.parseDouble(System.getProperty("ares.agent.phaseProfileRate", "1"))));
    static {
        // A profile is the ONLY thing the rate gates, so a profile with a zero rate is a flag that cannot do anything -
        // the class of no-op this project pays for (L410/L412/L416; review 5, 05/12). Refuse instead of clamping silently.
        if ((!PHASE_PROFILE.isEmpty() || !PHASE_PROFILE_WHEN.isEmpty() || !PHASE_PROFILE2.isEmpty())
                && PHASE_PROFILE_RATE <= 0.0) {
            throw new IllegalStateException("a phase profile is set but ares.agent.phaseProfileRate is "
                    + PHASE_PROFILE_RATE + " - the profile would never fire");
        }
    }

    private static Map<Integer, Double> parseProfile(String spec) {
        if (spec == null || spec.isBlank()) {
            return Map.of();
        }
        Map<Integer, Double> result = new java.util.LinkedHashMap<>();
        for (String part : spec.split(",")) {
            if (part.isBlank()) {
                continue;
            }
            String[] pair = part.split(":");
            if (pair.length != 2) {
                throw new IllegalArgumentException("phaseProfile needs phase:weight pairs, got '" + part + "'");
            }
            int phase = Integer.parseInt(pair[0].trim());
            double weight = Double.parseDouble(pair[1].trim());
            if (phase < 1 || phase > 5 || weight < 0) {
                throw new IllegalArgumentException("phaseProfile: bad phase/weight in '" + part + "'");
            }
            result.put(phase, weight);
        }
        return Map.copyOf(result);
    }

    /**
     * The candidate index the profile picks for this menu, or -1 when no legal phase has weight.
     * <p>
     * CONDITIONAL, and that is the whole point (owner, 01/12): a build phase with nothing to build is a wasted turn. The
     * first version distributed phases unconditionally, so the generator picked phase 2 (blue/red builds) whether or not a
     * blue or red card was in hand - the games with those phases were wasted turns, their outcomes were bad, the world's
     * value learned "phase 2 is bad" and the player stopped building red and passive blue cards altogether (1.9 % and
     * 0.7 % of picks, L424). The existing bit-8 nudge already did it right ("conditional on holding a card the phase could
     * build"); the profile now does the same.
     */
    /** The distribution to play from: the seat-B one for the second model set, else the conditional/plain one. */
    private Map<Integer, Double> phaseProfileWeights(MarsGame game, Player player) {
        boolean secondSeat = player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2;
        if (secondSeat && !PHASE_PROFILE2_ROUND_MAPS.isEmpty()) {
            // The sequenced plan (05/12, L509): build first, call later - what a static distribution cannot say.
            int round = Math.max(1, game.getTurns());   // getTurns() IS the round: it increments once per PICK_PHASE
            for (int index = 0; index < PHASE_PROFILE2_ROUND_BANDS.size(); index++) {
                int[] band = PHASE_PROFILE2_ROUND_BANDS.get(index);
                if (round >= band[0] && round <= band[1]) {
                    return PHASE_PROFILE2_ROUND_MAPS.get(index);
                }
            }
            return PHASE_PROFILE2.isEmpty() ? Map.of() : PHASE_PROFILE2;
        }
        if (!PHASE_PROFILE2.isEmpty() && secondSeat) {
            // The opponent's own plan (05/12): the wife-like world needs a seat that plays an engine and refuses to call 3.
            return PHASE_PROFILE2;
        }
        if (PHASE_PROFILE_WHEN.isEmpty() || PHASE_PROFILE_CONDITION.isEmpty()) {
            return PHASE_PROFILE;
        }
        return conditionHolds(game, player) ? PHASE_PROFILE_WHEN : PHASE_PROFILE;
    }

    /**
     * {@code opponentBlueAtLeast:N} - the opponent's blue count; {@code myBlueAtLeast:N} - OUR blue count.
     * <p>
     * Why the second one (05/12-06/12, L513): the owner's model is RELATIVE - "phase 3 is good when my engine is fatter than his
     * and he will call it anyway". A condition on the opponent's engine alone can only say "he is dangerous"; the complement,
     * "I have the engine", is the half that says when calling 3 is worth its cost. Both are evaluated by the same helper, and an
     * unknown condition still FAILS instead of silently never firing.
     */
    private boolean conditionHolds(MarsGame game, Player player) {
        String[] parts = PHASE_PROFILE_CONDITION.split(":");
        if (parts.length != 2) {
            throw new IllegalStateException("phaseProfileCondition: '" + PHASE_PROFILE_CONDITION + "' is not 'condition:N'");
        }
        String name = parts[0].trim();
        int threshold = Integer.parseInt(parts[1].trim());
        if ("myBlueAtLeast".equalsIgnoreCase(name)) {
            return blueCards(player) >= threshold;
        }
        if (!"opponentBlueAtLeast".equalsIgnoreCase(name)) {
            // A condition that cannot be evaluated must FAIL, not silently fall back: a profile that never fires is the
            // class of silent no-op this project pays for (L410/L412/L416).
            throw new IllegalStateException("phaseProfileCondition: unknown condition '" + PHASE_PROFILE_CONDITION
                    + "' (supported: opponentBlueAtLeast:N, myBlueAtLeast:N)");
        }
        Player opponent = null;
        for (Player seat : game.getPlayerUuidToPlayer().values()) {
            if (!seat.getUuid().equals(player.getUuid())) {
                opponent = seat;
                break;
            }
        }
        return opponent != null && blueCards(opponent) >= threshold;
    }

    /** How many blue (action) cards a player has on the table. */
    private int blueCards(Player player) {
        int blue = 0;
        for (Integer id : player.getPlayed().getCards()) {
            Card card = cardService.getCard(id);
            if (card != null && card.getColor() == CardColor.BLUE) {
                blue++;
            }
        }
        return blue;
    }

    private int profilePhase(Decision decision, MarsGame game, Player player, Map<Integer, Double> profile) {
        List<Double> weights = new ArrayList<>(decision.candidates().size());
        List<Boolean> viable = new ArrayList<>(decision.candidates().size());
        double total = 0.0;
        for (Candidate candidate : decision.candidates()) {
            int phase = candidate.id();
            boolean useful = switch (phase) {
                case 1 -> holdsBuildable(player, true);
                case 2 -> holdsBuildable(player, false);
                case 3 -> hasActivatableCard(game, player);
                default -> true;   // income and draft always do something
            };
            double weight = useful ? profile.getOrDefault(phase, 0.0) : 0.0;
            weights.add(weight);
            viable.add(useful);
            total += weight;
        }
        if (total <= 0.0) {
            return -1;
        }
        return weightedIndex(weights, ScopedRandom.nextDouble() * total);
    }

    /**
     * A green card for phase 1, a blue/red one for phase 2 - the colour test the bit-8 nudge already uses, minus the
     * ACTIVE blue cards: those are played in phase 3 (activate), not built in phase 2, and counting them there would keep
     * the wasted-turn problem the conditional profile exists to remove.
     */
    private boolean holdsBuildable(Player player, boolean green) {
        for (Integer id : player.getHand().getCards()) {
            Card card = cardService.getCard(id);
            if (card == null || card.isActiveCard()) {
                continue;
            }
            CardColor color = card.getColor();
            if (green ? color == CardColor.GREEN : (color == CardColor.BLUE || color == CardColor.RED)) {
                return true;
            }
        }
        return false;
    }

    /** Package-private and pure so the weighting is pinned by a test rather than only by a 2 000-game probe. */
    static int weightedIndex(List<Double> weights, double roll) {
        double remaining = roll;
        for (int index = 0; index < weights.size(); index++) {
            double weight = weights.get(index);
            if (weight <= 0.0) {
                continue;
            }
            remaining -= weight;
            if (remaining < 0.0) {
                return index;
            }
        }
        return -1;
    }

    /** {@code TYPE:probability,...} - see {@link #EXPLORE}. Unknown types and bad numbers are a hard error. */
    private static Map<DecisionType, Double> parseExplore(String spec, boolean probability) {
        if (spec == null || spec.isBlank()) {
            return Map.of();
        }
        Map<DecisionType, Double> result = new java.util.EnumMap<>(DecisionType.class);
        for (String part : spec.split(",")) {
            if (part.isBlank()) {
                continue;
            }
            String[] pieces = part.trim().split(":");
            if (pieces.length != 2) {
                throw new IllegalArgumentException("explore entry must look like TYPE:probability, got '" + part + "'");
            }
            DecisionType type = DecisionType.valueOf(pieces[0].trim());
            double value = Double.parseDouble(pieces[1].trim());
            if (probability) {
                if (value < 0 || value > 1) {
                    throw new IllegalArgumentException("explore probability out of [0,1]: '" + part + "'");
                }
            } else if (value < 0 || value > 100) {
                // The guided value is the softmax TEMPERATURE, not a probability: 1.0 is the old, nearly-greedy
                // behaviour, and values above 1 are how the generator is made to play differently (28/11: the parser
                // rejected T>1, so every "15 % exploration" run was much closer to greedy than intended).
                throw new IllegalArgumentException("guided temperature out of [0,100]: '" + part + "'");
            }
            result.put(type, value);
        }
        return result;
    }

    /**
     * A uniformly random candidate for the configured decision types, or -1 to play as usual. Measured exploration only:
     * it runs while games are generated for the data, and it is not part of the player.
     */
    /** Index of the STOP candidate of a build menu while the save instrument is on and the player is rich, else -1. */
    private static int saveProbeIndex(Decision decision, Player player) {
        if (SAVE_ABOVE < 0 || decision.type() != DecisionType.BUILD_CARD || player.getMc() <= SAVE_ABOVE) {
            return -1;
        }
        for (int i = 0; i < decision.candidates().size(); i++) {
            if (decision.candidates().get(i).id() == BuildCardDecisions.STOP) {
                return i;
            }
        }
        return -1;
    }

    /**
     * Colour practice of the data generator (off unless {@code -Dares.agent.preferColor=red|green|blue} is set).
     *
     * <p>Why (owner, 20/11): the NETWORK gap is measured on events - NETWORK plays 8.6 red cards a game against our 4.2 - and a plan can only be
     * learned from games in which it was played. This is the same kind of instrument as the plan nudges: it changes which games are produced, not
     * what the player is allowed to do, and it is off by default.
     */
    private static int colourNudge(Decision decision) {
        boolean build = COLOUR_NUDGE_TYPES.contains(decision.type());
        boolean keep = COLOUR_KEEP_TYPES.contains(decision.type());
        if (PREFER_COLOUR.isEmpty() || (!build && !keep)) {
            return -1;
        }
        if (COLOUR_NUDGE_RATE < 1
                && ScopedRandom.nextDouble() >= COLOUR_NUDGE_RATE) {
            return -1;
        }
        CardColor wanted;
        try {
            wanted = CardColor.valueOf(PREFER_COLOUR.toUpperCase(java.util.Locale.ROOT));
        } catch (IllegalArgumentException unknown) {
            return -1;
        }
        return keep
                ? ColourNudge.indexOfNotColour(decision.candidates(), wanted)
                : ColourNudge.indexOfColour(decision.candidates(), wanted);
    }

    /**
     * Tag practice of the data generator (off unless {@code -Dares.agent.preferTag=microbe} is set): build and draft a card carrying the tag, and give
     * up untagged cards where a card must leave. Not a rule of the player - off by default, and the shipped bundle never sets it.
     */
    private int tagNudge(Decision decision, Player player) {
        boolean build = COLOUR_NUDGE_TYPES.contains(decision.type());
        boolean keep = COLOUR_KEEP_TYPES.contains(decision.type());
        if (PREFER_TAG.isEmpty() || (!build && !keep)) {
            return -1;
        }
        if (!PREFER_TAG_SEAT.isEmpty()
                && (player.getDifficulty() == null
                || !PREFER_TAG_SEAT.equalsIgnoreCase(player.getDifficulty().name()))) {
            return -1;
        }
        if (TAG_NUDGE_RATE < 1
                && ScopedRandom.nextDouble() >= TAG_NUDGE_RATE) {
            return -1;
        }
        com.terraforming.ares.model.Tag wanted;
        try {
            wanted = com.terraforming.ares.model.Tag.valueOf(PREFER_TAG.toUpperCase(java.util.Locale.ROOT));
        } catch (IllegalArgumentException unknown) {
            return -1;
        }
        return TagNudge.index(decision.candidates(),
                id -> {
                    Card card = cardService.getCard(id);
                    return card != null && card.getTags().contains(wanted);
                },
                keep);
    }

    /**
     * Set practice of the data generator (off unless {@code -Dares.agent.preferSet=microbe} is set): build and draft a card of the microbe economy, and
     * give up the others where a card must leave. A supplement, not a strategy - off by default.
     */
    private int setNudge(Decision decision) {
        boolean build = COLOUR_NUDGE_TYPES.contains(decision.type());
        boolean keep = COLOUR_KEEP_TYPES.contains(decision.type());
        if (!"microbe".equalsIgnoreCase(PREFER_SET) || (!build && !keep)) {
            return -1;
        }
        if (TAG_NUDGE_RATE < 1
                && ScopedRandom.nextDouble() >= TAG_NUDGE_RATE) {
            return -1;
        }
        return TagNudge.index(decision.candidates(),
                id -> MicrobeCards.isMicrobe(cardService.getCard(id)),
                keep);
    }

    /**
     * Corporation practice of the data generator (off unless {@code -Dares.agent.preferSet=unmi}): take UNMI when it is
     * offered, at {@code ares.agent.tagNudgeRate}.
     * <p>
     * Why it exists (owner, 27/11): the agent takes UNMI's action 100% of the time when it HAS the corporation (3 505 of
     * 3 505 rows in dep20k are ACT), but it almost never picks the corporation — the critic ranks corporations at AUC 0.63,
     * a coin flip — so the action appears in ~0.18 decisions per game and can never be learned. Like every nudge in this
     * class it is a generative instrument, not a rule of the player: it changes which games are produced, nothing else, and
     * it is off by default.
     */
    private int corporationNudge(Decision decision) {
        if (!"unmi".equalsIgnoreCase(PREFER_SET) || decision.type() != DecisionType.PICK_CORPORATION) {
            return -1;
        }
        if (TAG_NUDGE_RATE < 1
                && ScopedRandom.nextDouble() >= TAG_NUDGE_RATE) {
            return -1;
        }
        for (int i = 0; i < decision.candidates().size(); i++) {
            int id = decision.candidates().get(i).id();
            Card card = cardService.getCard(id);
            if (card instanceof com.terraforming.ares.cards.corporations.UnmiCorporation) {
                return i;
            }
        }
        return -1;
    }

    /**
     * The same instrument for the draft-bonus card family ({@code -Dares.agent.preferSet=draft}): build ExtendedResources, Interns,
     * UnitedPlanetaryAlliance and BacterialAggregates, keep them where a card must leave. See {@link DraftBonusCards}.
     */
    private int draftNudge(Decision decision) {
        boolean build = COLOUR_NUDGE_TYPES.contains(decision.type());
        boolean keep = COLOUR_KEEP_TYPES.contains(decision.type());
        if (!"draft".equalsIgnoreCase(PREFER_SET) || (!build && !keep)) {
            return -1;
        }
        if (TAG_NUDGE_RATE < 1
                && ScopedRandom.nextDouble() >= TAG_NUDGE_RATE) {
            return -1;
        }
        return TagNudge.index(decision.candidates(),
                id -> DraftBonusCards.isDraftBonus(cardService.getCard(id)),
                keep);
    }

    private static int explore(Decision decision) {
        Double probability = EXPLORE.get(decision.type());
        if (probability == null || GUIDED.containsKey(decision.type())
                || ScopedRandom.nextDouble() >= probability) {
            return -1;
        }
        return ScopedRandom.nextInt(decision.candidates().size());
    }

    /**
     * Guided exploration AFTER the search has scored the menu: at the same EXPLORE probability, sample from
     * softmax(SearchScores / temperature) instead of a uniform candidate. Early {@link #explore(Decision)} defers
     * configured guided types so the decision is searched first; if scores are still missing here that is a hard
     * error, never a silent fall back to uniform (which made the guided flag a no-op before L896).
     */
    private static int guidedExploreAfterSearch(Decision decision) {
        Double probability = EXPLORE.get(decision.type());
        Double temperature = GUIDED.get(decision.type());
        if (probability == null || temperature == null) {
            return -1;
        }
        if (ScopedRandom.nextDouble() >= probability) {
            return -1;
        }
        float[] scores = SearchScores.peek(decision);
        if (scores == null) {
            throw new IllegalStateException("guided exploration for " + decision.type()
                    + " needs search scores, but the search produced none");
        }
        int guided = sampleByScores(scores, temperature);
        if (guided < 0) {
            throw new IllegalStateException("guided exploration for " + decision.type()
                    + " has no finite candidate scores");
        }
        return guided;
    }

    /**
     * One draw from {@code softmax(score / temperature)} over the candidates the search could score. Returns -1 when no
     * candidate has a score, so the caller falls back to a uniform draw.
     */
    private static int sampleByScores(float[] scores, double temperature) {
        if (scores == null || scores.length == 0) {
            return -1;
        }
        double best = Double.NEGATIVE_INFINITY;
        for (float score : scores) {
            if (!Float.isNaN(score) && !Float.isInfinite(score) && score > best) {
                best = score;
            }
        }
        if (best == Double.NEGATIVE_INFINITY) {
            return -1;
        }
        double[] weights = new double[scores.length];
        double total = 0;
        double scale = Math.max(1e-6, temperature * 1000.0);   // the scores are milli-logits
        for (int i = 0; i < scores.length; i++) {
            float score = scores[i];
            if (Float.isNaN(score) || Float.isInfinite(score)) {
                weights[i] = 0;
                continue;
            }
            weights[i] = Math.exp((score - best) / scale);
            total += weights[i];
        }
        if (total <= 0) {
            return -1;
        }
        double draw = ScopedRandom.nextDouble() * total;
        for (int i = 0; i < weights.length; i++) {
            draw -= weights[i];
            if (draw <= 0 && weights[i] > 0) {
                return i;
            }
        }
        return -1;
    }

    public CorporationChoice pickCorporation(MarsGame game, Player player) {
        List<CorporationChoice> choices = corporationDecisions.options(game, player);
        int searched = onePlySearch.chooseCorporation(game, player, choices);
        int index = choose(game, player, corporationDecisions.decision(game, player, choices), searched);
        return choices.get(index);
    }

    /**
     * Cards to replace. Empty means the player keeps the opening hand. Each discarded card and the final stop are
     * separate recorded decisions, so the learned value of "discard this" does not depend on an arbitrary order being
     * the only way to name a set.
     */
    /**
     * {@code -Dares.agent.mulligan.cards=N}: force exactly N discards, chosen by the same ranking as always, then stop.
     * <p>
     * A measurement instrument, not a rule of the player: the owner's question (18/11) is whether an aggressive mulligan -
     * "discarding more than half the opening hand can be right" - pays, and exploration cannot answer it because with a high
     * exploration rate the recorded *choice* is a random card. Forcing the count keeps the card choice with the critic and
     * varies only the number, so N=0/2/5 answers the question the owner asked. 0 (the default) keeps the learned behaviour.
     */
    private static final int MULLIGAN_CARDS = Integer.parseInt(System.getProperty("ares.agent.mulligan.cards", "0"));

    public List<Integer> mulligan(MarsGame game, Player player) {
        if (!MULLIGAN_ENABLED) {
            // The legacy RANDOM seat keeps its whole opening hand (AiMulliganCardsTurn: "doesn't discard anything because
            // it doesn't see the difference"). A uniform-random chooser on the agent's menu discards about four cards a
            // game instead, which alone costs more than any value function can win back - measured at 3.2% against the
            // same RANDOM seat with no value model at all.
            return List.of();
        }
        if (DEBUG_SEED && MULLIGAN_DEBUG.getAndIncrement() < 200) {
            System.out.println("[MULLDBG] keep2=" + MULLIGAN_KEEP_SECOND + " difficulty=" + player.getDifficulty()
                    + " mulliganEnabled=" + MULLIGAN_ENABLED);
        }
        if (MULLIGAN_KEEP_SECOND && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2) {
            // A MIRROR PROBE (owner, 13/12): "one seat discards as it does, the other discards zero - who wins?" The second
            // seat keeps the whole opening hand, so a two-seat self-play cell isolates the mulligan's effect from every
            // other brick. Generation/probe only: the deployed player never sets it, and the decision rows record what was
            // actually done (the keep), so a corpus made with it teaches the keep, not the discard.
            return List.of();
        }
        if (MULLIGAN_VALUE_SECOND && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2) {
            return mulliganByValue(game, player);
        }
        if (MULLIGAN_CARDS > 0) {
            List<Integer> forced = new ArrayList<>();
            for (int step = 0; step < MULLIGAN_CARDS; step++) {
                onePlySearch.mulliganContext(forced);
                Decision decision = mulliganDecisions.build(game, player, forced);
                int id = decision.candidates().get(choose(game, player, decision)).id();
                if (id == MulliganDecisions.STOP) {
                    break;
                }
                forced.add(id);
            }
            return forced;
        }
        List<Integer> discard = new ArrayList<>();
        while (true) {
            onePlySearch.mulliganContext(discard);
            Decision decision = mulliganDecisions.build(game, player, discard);
            int id = decision.candidates().get(choose(game, player, decision)).id();
            if (id == MulliganDecisions.STOP) {
                return discard;
            }
            discard.add(id);
        }
    }

    /**
     * THE VALUE MULLIGAN (owner, 13/12): "take 40 cards from the deck, price them through VALUE, and discard exactly the
     * hand cards worse than their mean." Both sides are priced the same way: a deck card is worth
     * {@code VALUE(hand + card) - VALUE(hand)} and a hand card {@code VALUE(hand) - VALUE(hand - card)}; a hand card whose
     * marginal is below the sample's mean marginal is discarded. Generation/probe only (`-Dares.agent.mulliganValue2`,
     * the second seat) - the deployed player never sets it.
     */
    private List<Integer> mulliganByValue(MarsGame game, Player player) {
        List<Integer> discard = new ArrayList<>();
        float base = onePlySearch.stateValue(game, player);

        MarsGame deckCopy = new MarsGame(game);
        List<Integer> sample = deckCopy.getProjectsDeck().dealCards(MULLIGAN_SAMPLE);
        if (sample.isEmpty()) {
            return discard;
        }
        float sum = 0f;
        for (int card : sample) {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            if (!me.getHand().getCards().contains(card)) {
                me.getHand().getCards().add(card);
            }
            sum += onePlySearch.stateValue(copy, me) - base;
        }
        float mean = sum / sample.size();

        for (int card : new ArrayList<>(player.getHand().getCards())) {
            MarsGame copy = new MarsGame(game);
            Player me = copy.getPlayerByUuid(player.getUuid());
            me.getHand().getCards().remove(Integer.valueOf(card));
            float marginal = base - onePlySearch.stateValue(copy, me);
            if (marginal < mean) {
                discard.add(card);
            }
        }
        if (DEBUG_SEED && MULLIGAN_DEBUG.getAndIncrement() < 40) {
            System.out.println("[VALUEMULL] hand=" + player.getHand().getCards().size() + " sample=" + sample.size()
                    + " meanMarginal=" + String.format(java.util.Locale.ROOT, "%.4f", mean)
                    + " discarded=" + discard.size());
        }
        return discard;
    }

    /**
     * Cards the engine's pending discard wants removed. A revealed set (draft, draw-and-keep) is recorded as
     * {@link DecisionType#DRAFT_CARDS}; a discard from the whole hand as {@link DecisionType#DISCARD_CARDS}.
     * An empty result is the engine asking for nothing, and it is not a decision.
     */
    public List<Integer> discard(MarsGame game, Player player) {
        DiscardCardsTurn turn = (DiscardCardsTurn) player.getNextTurn();
        List<Integer> pool = turn.isOnlyFromSelectedCards() ? turn.getCards() : player.getHand().getCards();
        DecisionType type = turn.isOnlyFromSelectedCards() ? DecisionType.DRAFT_CARDS : DecisionType.DISCARD_CARDS;
        List<Integer> chosen = new ArrayList<>();
        boolean strongDiscard = player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2;
        for (int i = 0; i < turn.getSize(); i++) {
            Decision decision = handCardDecisions.build(type, game, player, pool, chosen, false);
            int pick;
            boolean discardRuleReady = !onePlySearch.isBusy()
                    && mulliganRanker.enabled(player)
                    && neuralPolicy.hasAnsweringModel(DecisionType.MULLIGAN, strongDiscard);
            if (type == DecisionType.DISCARD_CARDS
                    && discardRuleReady
                    && mulliganRanker.discardRankerEnabled(player)) {
                pick = mulliganRanker.chooseDiscardIndex(decision, player);
            } else if (type == DecisionType.DRAFT_CARDS
                    && discardRuleReady
                    && mulliganRanker.draftRankerEnabled(player)) {
                pick = mulliganRanker.chooseDraftIndex(decision, player);
            } else {
                pick = choose(game, player, decision);
            }
            chosen.add(decision.candidates().get(pick).id());
        }
        return chosen;
    }

    /**
     * Cards to sell for their sell price right now. Empty means the agent keeps the hand and takes the other action
     * (build, blue action, and so on). The sale itself does not spend that action.
     * <p>
     * {@code -Dares.agent.sell=false} removes voluntary selling entirely (owner, 27/11: in his own runs the player was
     * never allowed to sell except the forced end-of-round sale down to {@link Constants#MAX_HAND_SIZE_LAST_ROUND}).
     * It matters because a critic that prices money above cards will otherwise liquidate the whole hand: the
     * clean-room V trained on random play sold 42.6 cards a game and scored 45 points against RANDOM's 69.
     */
    public List<Integer> sell(MarsGame game, Player player) {
        boolean sell = player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                ? VOLUNTARY_SELL_SECOND : VOLUNTARY_SELL;
        if (!sell) {
            return List.of();
        }
        return takeUntilStop(DecisionType.SELL_CARDS, game, player, player.getHand().getCards(), 0);
    }

    /**
     * End-of-round sale. The hand must end at {@link Constants#MAX_HAND_SIZE_LAST_ROUND} or below, and selling more
     * than that is legal.
     */
    public List<Integer> sellLastRound(MarsGame game, Player player) {
        int minimum = Math.max(0, player.getHand().getCards().size() - Constants.MAX_HAND_SIZE_LAST_ROUND);
        return takeUntilStop(DecisionType.SELL_CARDS_LAST_ROUND, game, player, player.getHand().getCards(), minimum);
    }

    /**
     * One spend from the phase-3 menu, or empty when the agent stops and leaves blues/builds/skip to the fallback.
     * Helion exchange is offered one heat at a time; the next call sees the new heat.
     */
    public Optional<StandardActionChoice> standardAction(MarsGame game, Player player, List<TurnType> possibleTurns) {
        // Every legal spend stays on the menu. Comparing a standard project with a card in the hand is a strategy
        // decision that belongs to the policy (owner, 2026-11-15: the bench may watch it, the player may not encode it).
        List<StandardActionChoice> choices = standardActionDecisions.options(game, player, possibleTurns);
        if (NO_PAID_STANDARD) {
            // Probe style (owner, 27/11): prefer cards over the paid terraforming projects, so the corpus shows that a
            // card pays. It must be CONDITIONAL: banning them outright removes the game's clock (Mars is terraformed by
            // those projects), the probe's games ran 40-89 rounds instead of ~30 and produced margins up to 2262, which
            // destroyed the training (R2 -13). So the ban applies only while a card can actually be built.
            Decision buildMenu = buildCardDecisions.build(game, player);
            boolean cardAvailable = buildMenu.candidates().stream()
                    .anyMatch(c -> c.id() != BuildCardDecisions.STOP);
            if (cardAvailable) {
                choices = choices.stream()
                        .filter(c -> c.kind() != StandardActionDecisions.SP_OCEAN
                                && c.kind() != StandardActionDecisions.SP_FOREST
                                && c.kind() != StandardActionDecisions.SP_TEMPERATURE)
                        .collect(java.util.stream.Collectors.toList());
                if (choices.isEmpty()) {
                    return Optional.empty();
                }
            }
        }
        int index = choose(game, player, standardActionDecisions.decision(game, player, choices));
        StandardActionChoice choice = choices.get(index);
        if (choice.kind() == StandardActionDecisions.STOP) {
            return Optional.empty();
        }
        return Optional.of(choice);
    }

    /**
     * Which hand card to build, or empty to stop. On-built inputs and payment are separate decisions filled by
     * {@link #playBuildCard}.
     */
    /**
     * DATA GENERATOR ONLY ({@code -Dares.agent.buildAlways=true}): never decline a build the player can afford.
     * <p>
     * Why it exists (measured 2026-11-16 with {@code --mode audit}): the critic prices +1 income at ~6.5 MC while the rules
     * make it worth ~15 MC at the median round, because in the games it was trained on income does not win - this player
     * hoards the money instead of converting it. That is a feedback loop: the critic is right about its own games, so the
     * player keeps hoarding. A critic trained on games where the player *does* build can break it, and this flag is how
     * those games are generated. It changes the data generator only; the deployed player never sets it.
     */
    private static final boolean BUILD_ALWAYS =
            Boolean.parseBoolean(System.getProperty("ares.agent.buildAlways", "false"));

    /**
     * The decision-gap arm (30/11, L374): cards that are OFFERED often and BUILT rarely (conversion in the bottom quartile)
     * are a choice the generator can change, unlike cards offered rarely (a deck/draw fact). With {@code
     * -Dares.agent.planRandom=true} and {@code -Dares.agent.preferCardBit=<bit>}, the games whose plan code carries the bit
     * build those cards whenever they are offered - ONE coherent style per GAME (the code is fixed at game start), not per
     * decision noise. Games without the bit are the control, in the same run and with the same opponents, because the
     * runner has no game seed.
     */
    private static final java.util.concurrent.atomic.AtomicLong PREFERENCE_HITS =
            new java.util.concurrent.atomic.AtomicLong();

    private static final int PREFER_CARD_BIT = CardPreference.configured() ? 1 : 0;

    /**
     * DATA GENERATOR ONLY, SECOND SEAT ONLY ({@code -Dares.agent.preferActiveCards2=true}): build an ACTION (blue) card
     * whenever one is offered.
     * <p>
     * Why (05/12, review 5): the "wife world" needs an opponent with a genuinely fatter phase-3 engine, and the plan-code
     * nudges cannot produce one - measured, the code-6 seat ended with FEWER blue cards than our own seats (0.241 against
     * 0.290-0.301 at phase picks). {@code preferNonGreen} picks any non-green card; this one picks the cards that give an
     * action, which is what "an engine" means here. Per seat, because the world must hold two plans: ours normal, theirs an
     * engine.
     */
    private static final boolean PREFER_ACTIVE2 =
            Boolean.parseBoolean(System.getProperty("ares.agent.preferActiveCards2", "false"));
    static {
        if (PREFER_ACTIVE2) {
            System.out.println("[PLAN] the second seat builds action cards whenever they are offered (engine world)");
        }
    }

    /** True when this game's plan carries the arm's bit and the arm is configured: a per-GAME style. */
    private static boolean preferCardsInThisGame(Player player) {
        return CardPreference.active(PlanCodes.code(player));
    }

    /** The gate of the decision-gap arm, pure so a test can pin it without a game. */
    static boolean prefersCards(int planCode, int bit, java.util.Set<Integer> cards) {
        return bit > 0 && !cards.isEmpty() && (planCode & bit) != 0;
    }

    public Optional<Integer> buildCard(MarsGame game, Player player) {
        Decision decision = buildCardDecisions.build(game, player);
        if (CardPreference.configured()) {
            CardPreference.POLICY_MENU.increment();
        }
        if (BUILD_ALWAYS) {
            // A UNIFORM DRAW among the affordable builds, not the first candidate (critic 13/12, finding 3): taking index 0
            // made the BUILD_CARD label a near-constant, so a policy trained on this seed would learn "take the first
            // offer" instead of a build decision. The rule the owner asked for is "never decline an affordable build";
            // the choice among them stays random.
            List<Integer> affordable = new ArrayList<>();
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() != BuildCardDecisions.STOP) {
                    affordable.add(i);
                }
            }
            if (!affordable.isEmpty()) {
                int i = affordable.get(ScopedRandom.nextInt(affordable.size()));
                record(game, player, decision, i);
                return Optional.of(decision.candidates().get(i).id());
            }
        }
        boolean nudge = PlanCodes.rollNudge();
        boolean preferIncome = PREFER_INCOME || (nudge && PlanCodes.preferIncome(player));
        boolean preferNonGreen = nudge && PlanCodes.preferNonGreen(player);
        boolean preferActive = PREFER_ACTIVE2
                && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2;
        if (preferCardsInThisGame(player)) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                int candidateId = decision.candidates().get(i).id();
                if (CardPreference.prefers(player, candidateId)) {
                    CardPreference.POLICY_FORCED.increment();
                    if (PREFERENCE_HITS.getAndIncrement() < 5) {
                        System.out.printf("[PREF] policy forced card %d (plan %d)%n", candidateId, PlanCodes.code(player));
                    }
                    record(game, player, decision, i);
                    return Optional.of(candidateId);
                }
            }
        }
        for (int i = 0; i < decision.candidates().size(); i++) {
            int candidateId = decision.candidates().get(i).id();
            if (candidateId == BuildCardDecisions.STOP) {
                continue;
            }
            Card card = cardService.getCard(candidateId);
            if (card == null) {
                continue;
            }
            boolean income = card.getCardMetadata() != null && !card.getCardMetadata().getIncomes().isEmpty();
            boolean nonGreen = card.getColor() != com.terraforming.ares.model.CardColor.GREEN;
            boolean active = card.isActiveCard();
            if ((preferIncome && income) || (preferNonGreen && nonGreen) || (preferActive && active)) {
                record(game, player, decision, i);
                return Optional.of(candidateId);
            }
        }
        int id = decision.candidates().get(choose(game, player, decision)).id();
        if (id == BuildCardDecisions.STOP) {
            return Optional.empty();
        }
        return Optional.of(id);
    }

    public void playBuildCard(MarsGame game, Player player, int cardId) {
        Card card = cardService.getCard(cardId);
        // What the card does when it is built - which phase is upgraded, which tag is taken, where the animal goes, what
        // MarsUniversity discards - is where a build is won or lost. Each slot with more than one legal option is ranked by
        // the search (OnePlySearch.rankBuildSlot) and the executed index goes through choose() so the corpus records it.
        Map<Integer, List<Integer>> input = null;
        if (!HEURISTIC_INPUTS) {
            input = onePlySearch.buildInputs(game, player, card,
                    (decision, choices, partial, slotCard) -> {
                        int ranked = onePlySearch.rankBuildSlot(game, player, slotCard, choices, partial);
                        return choose(game, player, decision, ranked);
                    });
        }
        if (input == null) {
            try {
                input = buildParamsService.getInputParamsForBuild(game, player, card);
            } catch (RuntimeException e) {
                input = buildInputDecisions.fill(game, player, card, decision -> choose(game, player, decision));
            }
        }
        List<BuildPaymentChoice> payments = buildPaymentDecisions.options(game, player, card, input);
        // A discount plan changes what the same card costs, so it is worth a real counterfactual rather than the policy's
        // guess: the search applies each plan to a copy (OnePlySearch.choosePayment) and the row records that plan.
        int searched = onePlySearch.choosePayment(game, player, cardId, input, payments);
        int index = choose(game, player, buildPaymentDecisions.decision(game, player, card, payments), searched);
        aiTurnService.buildProject(game, player, cardId, payments.get(index).payments(), input);
    }

    /**
     * Which blue action to activate, or empty to stop. Inputs are a separate {@link DecisionType#BLUE_INPUT} sequence.
     */
    public Optional<Integer> blueAction(MarsGame game, Player player) {
        Decision decision = blueActionDecisions.build(game, player);
        if (PRESS_BLUE_ACTIONS || (PlanCodes.rollNudge() && PlanCodes.pressBlueActions(player))) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() != BlueActionDecisions.STOP) {
                    record(game, player, decision, i);
                    return Optional.of(decision.candidates().get(i).id());
                }
            }
        }
        // A free action that leaves the position weakly better is taken by arithmetic, not by the network (the owner
        // plays the same way in his own agent). The label is still recorded, so the policy can learn it for the cases
        // where the rule does not apply.
        boolean freeAll = !onePlySearch.isBusy() && onePlySearch.freeBlueUsesAll(player);
        if (freeAll) {
            List<Integer> freeAllIds = guaranteedActions.freeUnactivatedBlueActions(game, player);
            if (!freeAllIds.isEmpty()) {
                int chosenId = freeAllIds.get(0);
                int chosenIndex = 0;
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() == chosenId) {
                        chosenIndex = i;
                        break;
                    }
                }
                long hits = FREE_BLUE_ALL_HITS.incrementAndGet();
                if (!player.getActivatedBlueCards().isEmpty()) {
                    FREE_BLUE_ALL_AFTER_FIRST.incrementAndGet();
                }
                if (hits <= 5 || hits % 100 == 0) {
                    System.out.println("[FREE-BLUE-ALL] hits=" + hits + " after_first="
                            + FREE_BLUE_ALL_AFTER_FIRST.get() + " chosen=" + chosenId
                            + " activated=" + player.getActivatedBlueCards().size()
                            + " extra_left=" + player.getBlueActionExtraActivationsLeft());
                }
                record(game, player, decision, chosenIndex);
                return Optional.of(chosenId);
            }
        }
        boolean freeByValue = !freeAll && !onePlySearch.isBusy() && onePlySearch.freeBlueUsesValue(player);
        List<Integer> freeIds = List.of();
        Optional<Integer> free;
        if (freeAll) {
            free = Optional.empty();
        } else if (freeByValue) {
            freeIds = guaranteedActions.freeBlueActions(game, player);
            free = freeIds.isEmpty() ? Optional.empty() : Optional.of(freeIds.get(0));
        } else {
            free = guaranteedActions.freeBlueAction(game, player);
        }
        if (free.isPresent() && decision.candidates().stream().anyMatch(candidate -> candidate.id() == free.get())) {
            int index = 0;
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == free.get()) {
                    index = i;
                    break;
                }
            }
            if (freeByValue && freeIds.size() > 1) {
                List<Candidate> subCandidates = new ArrayList<>();
                List<Integer> originalIndex = new ArrayList<>();
                for (int i = 0; i < decision.candidates().size(); i++) {
                    Candidate candidate = decision.candidates().get(i);
                    if (freeIds.contains(candidate.id())) {
                        subCandidates.add(candidate);
                        originalIndex.add(i);
                    }
                }
                if (subCandidates.size() > 1) {
                    Decision sub = new Decision(DecisionType.PERFORM_BLUE_ACTION, player.getUuid(),
                            decision.observation(), subCandidates);
                    int bestSub = onePlySearch.choose(sub, game, player);
                    if (bestSub >= 0 && bestSub < originalIndex.size()) {
                        int chosen = originalIndex.get(bestSub);
                        int chosenId = decision.candidates().get(chosen).id();
                        float[] valueScores = SearchScores.peek(sub);
                        long deltaMilli = valueScores != null && bestSub < valueScores.length && valueScores.length > 0
                                ? Math.round(valueScores[bestSub] - valueScores[0]) : 0L;
                        long hits = FREE_BLUE_VALUE_HITS.incrementAndGet();
                        FREE_BLUE_VALUE_MULTI.incrementAndGet();
                        if (chosenId != free.get()) {
                            FREE_BLUE_VALUE_DIFFS.incrementAndGet();
                        }
                        long deltaSum = FREE_BLUE_VALUE_DELTA_SUM.addAndGet(deltaMilli);
                        if (hits <= 5 || hits % 10 == 0) {
                            System.out.println("[FREE-BLUE-VALUE] hits=" + hits + " multi=" + FREE_BLUE_VALUE_MULTI.get()
                                    + " chosen=" + chosenId + " first=" + free.get() + " differs="
                                    + FREE_BLUE_VALUE_DIFFS.get() + " dV_milli=" + deltaMilli
                                    + " mean_dV_pts=" + String.format(java.util.Locale.ROOT, "%.3f",
                                    (deltaSum / (double) hits) / 50.0));
                        }
                        record(game, player, decision, chosen);
                        return Optional.of(chosenId);
                    }
                    System.out.println("[FREE-BLUE-VALUE] search returned " + bestSub + "; falling back to first free " + free.get());
                }
            }
            record(game, player, decision, index);
            return free;
        }
        int id = decision.candidates().get(choose(game, player, decision)).id();
        if (id == BlueActionDecisions.STOP) {
            return Optional.empty();
        }
        return Optional.of(id);
    }

    public void playBlueAction(MarsGame game, Player player, int cardId) {
        Card card = cardService.getCard(cardId);
        // The input of a blue action is where the engine is actually played: which card is spent, where the animal goes,
        // which resource is converted. Each slot is ranked by the search when it has more than one legal option, and the
        // executed index goes through choose() so the corpus records the action the game really took.
        Map<Integer, List<Integer>> input = onePlySearch.blueInputs(game, player, card,
                (decision, choices, partial, slotCard) -> {
                    int ranked = onePlySearch.rankBlueSlot(game, player, slotCard, choices, partial);
                    return choose(game, player, decision, ranked);
                });
        if (input == null) {
            input = blueInputDecisions.fill(game, player, card, decision -> choose(game, player, decision));
        }
        aiTurnService.performBlueAction(game, player, cardId, input);
    }

    /**
     * Whether to take the UNMI +1 TR for 6 MC now. Empty means stop (skip / leave for a later visit this phase).
     * Not called when the action is unavailable.
     */
    public Optional<Boolean> unmiRt(MarsGame game, Player player, List<TurnType> possibleTurns) {
        if (!unmiRtDecisions.available(player, possibleTurns)) {
            return Optional.empty();
        }
        Decision decision = unmiRtDecisions.build(game, player);
        int id = decision.candidates().get(choose(game, player, decision)).id();
        if (id == UnmiRtDecisions.STOP) {
            return Optional.empty();
        }
        return Optional.of(Boolean.TRUE);
    }

    public void playUnmiRt(MarsGame game, Player player) {
        aiTurnService.unmiRtCorporationTurn(game, player);
    }

    /**
     * Card to double-collect under the phase-4 upgrade, or empty to collect income once. When the upgrade does not
     * apply or no green card can pay again, returns empty without recording a decision.
     */
    public Optional<Integer> collectIncome(MarsGame game, Player player) {
        if (!collectIncomeDecisions.needsChoice(player)) {
            return Optional.empty();
        }
        Decision decision = collectIncomeDecisions.build(game, player);
        // A double production with the upgrade bought is a guaranteed gain: take it, never stop (see GuaranteedActions).
        // The search treatment can replace the heuristic's fixed payment order with the value critics on the treated seat.
        Optional<Integer> guaranteed = guaranteedActions.doubleIncome(game, player);
        boolean byValue = onePlySearch.collectIncomeUsesValue(player);
        if (guaranteed.isPresent() && !byValue) {
            for (int i = 0; i < decision.candidates().size(); i++) {
                if (decision.candidates().get(i).id() == guaranteed.get()) {
                    record(game, player, decision, i);
                    return guaranteed;
                }
            }
        }
        int index = choose(game, player, decision);
        float[] valueScores = byValue ? SearchScores.peek(decision) : null;
        if (byValue && valueScores == null) {
            throw new IllegalStateException("collectIncome=value did not reach the one-ply search for "
                    + decision.candidates().size() + " candidates");
        }
        int id = decision.candidates().get(index).id();
        if (byValue) {
            long hits = COLLECT_INCOME_VALUE_HITS.incrementAndGet();
            boolean differs = guaranteed.isEmpty() || guaranteed.get() != id;
            if (differs) {
                COLLECT_INCOME_VALUE_DIFFS.incrementAndGet();
            }
            int greedyIndex = -1;
            if (guaranteed.isPresent()) {
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() == guaranteed.get()) {
                        greedyIndex = i;
                        break;
                    }
                }
            }
            long deltaMilli = 0;
            if (greedyIndex >= 0 && greedyIndex < valueScores.length && index < valueScores.length) {
                deltaMilli = Math.round(valueScores[index] - valueScores[greedyIndex]);
            }
            long deltaSum = COLLECT_INCOME_VALUE_DELTA_SUM.addAndGet(deltaMilli);
            if (hits <= 5 || hits % 10 == 0) {
                System.out.println("[COLLECT-INCOME] value hits=" + hits + " chosen=" + id + " greedy="
                        + guaranteed.orElse(-1) + " differs=" + COLLECT_INCOME_VALUE_DIFFS.get()
                        + " dV_milli=" + deltaMilli + " mean_dV_milli=" + (deltaSum / hits)
                        + " mean_dV_pts=" + String.format(java.util.Locale.ROOT, "%.3f", (deltaSum / (double) hits) / 50.0));
            }
        }
        if (id == CollectIncomeDecisions.STOP) {
            return Optional.empty();
        }
        return Optional.of(id);
    }

    public void playCollectIncome(Player player, Integer doubleCardId) {
        aiTurnService.collectIncomeTurn(player, doubleCardId);
    }

    /**
     * After terraforming is complete: sell the hand (forced), buy remaining affordable standard projects one at a time
     * (no stop Р Р†Р вЂљРІР‚Сњ the engine forbids confirming while a project is still affordable), then confirm. Returns true when a
     * turn was made.
     */
    public boolean endgame(MarsGame game, Player player, List<TurnType> possibleTurns) {
        if (!game.gameEndCondition()) {
            return false;
        }
        // Helion may use heat as MC at any time, including the endgame. Convert it before deciding whether
        // to sell the hand or buy standard projects; the old placement inside the non-empty-hand branch skipped
        // the conversion whenever the hand was already empty.
        Card corporation = player.getSelectedCorporationCard() == null ? null
                : cardService.getCard(player.getSelectedCorporationCard());
        if (corporation != null && corporation.getCardMetadata() != null
                && corporation.getCardMetadata().getCardAction() == CardAction.HELION_CORPORATION
                && player.getHeat() > 0) {
            player.setMc(player.getMc() + player.getHeat());
            player.setHeat(0);
        }
        if (!player.getHand().isEmpty()) {
            aiTurnService.sellCards(player, game, new ArrayList<>(player.getHand().getCards()));
            return true;
        }
        List<StandardActionChoice> spends = standardActionDecisions.options(game, player, possibleTurns).stream()
                .filter(c -> c.kind() != StandardActionDecisions.STOP)
                .filter(c -> c.kind() == StandardActionDecisions.SP_OCEAN
                        || c.kind() == StandardActionDecisions.SP_FOREST
                        || c.kind() == StandardActionDecisions.SP_TEMPERATURE
                        || c.kind() == StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS
                        || c.kind() == StandardActionDecisions.SP_INFRASTRUCTURE_HEAT)
                .toList();
        if (!spends.isEmpty()) {
            int index = choose(game, player, standardActionDecisions.decision(game, player, spends));
            playStandardAction(game, player, spends.get(index));
            return true;
        }
        aiTurnService.confirmGameEnd(game, player);
        return true;
    }

    /** Executes a non-stop choice from {@link #standardAction}. */
    public void playStandardAction(MarsGame game, Player player, StandardActionChoice choice) {
        switch (choice.kind()) {
            case StandardActionDecisions.EXCHANGE_ONE_HEAT -> aiTurnService.exchangeHeat(game, player, 1);
            case StandardActionDecisions.PLANT_FOREST -> aiTurnService.plantForest(game, player);
            case StandardActionDecisions.INCREASE_TEMPERATURE -> aiTurnService.increaseTemperature(game, player);
            case StandardActionDecisions.INCREASE_INFRASTRUCTURE_PLANTS,
                 StandardActionDecisions.INCREASE_INFRASTRUCTURE_HEAT ->
                    aiTurnService.increaseInfrastructure(player, game, choice.input());
            case StandardActionDecisions.SP_OCEAN, StandardActionDecisions.SP_FOREST,
                 StandardActionDecisions.SP_TEMPERATURE, StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS,
                 StandardActionDecisions.SP_INFRASTRUCTURE_HEAT ->
                    aiTurnService.standardProjectTurn(game, player, choice.projectType(), choice.input());
            default -> throw new IllegalStateException("Cannot play standard action kind " + choice.kind());
        }
    }

    private List<Integer> takeUntilStop(DecisionType type, MarsGame game, Player player, List<Integer> pool, int minimum) {
        List<Integer> chosen = new ArrayList<>();
        while (true) {
            Decision decision = handCardDecisions.build(type, game, player, pool, chosen, chosen.size() >= minimum);
            int id = decision.candidates().get(choose(game, player, decision)).id();
            if (id == CardFeatures.STOP_ID) {
                return chosen;
            }
            chosen.add(id);
        }
    }

    private int choose(MarsGame game, Player player, Decision decision) {
        return choose(game, player, decision, -1);
    }

    /**
     * @param searched what the search already decided for this decision when it needed context the decision itself does
     *                 not carry (a payment plan needs the card), or -1. It is passed IN so that the row records the
     *                 action that was actually taken: recording the policy's index and then acting differently would
     *                 teach the policy a choice the game never made.
     */
    private int choose(MarsGame game, Player player, Decision decision, int searched) {
        // A tree line in progress (see services.agent.tree.TreeDriver): the SEARCH chooses at our nodes, not the policy. This is
        // what makes the tree span several of our decisions instead of one menu. Recording is already off (the driver runs
        // inside OnePlySearch's hypothetical section), so these choices cannot reach the corpus.
        com.terraforming.ares.services.agent.tree.TreeDriver tree =
                com.terraforming.ares.services.agent.tree.TreeDriver.current();
        if (tree != null) {
            int fromTree = tree.chooseIndex(decision, player);
            if (fromTree >= 0) {
                return fromTree;
            }
        }
        if (recordAfterstates()) {
            recordAfterstate(game, player);
            lastDecision.put(key(game, player), decision);
        }
        // Measurement / search harnesses (services.agent.DecisionProbe) see the state before the action is applied.
        DecisionProbe.Hook probe = DecisionProbe.current();
        int index = probe == null ? -1 : probe.beforeChoice(decision, game, player);
        if (index < 0) {
            // Generator-only stop/act boundary exploration (plan round 19; off unless -Dares.agent.explore.stop is set):
            // forced STOP on a configured share of card-offering BUILD_CARD menus, before all other generator hooks/search.
            index = probe == null ? onePlySearch.stopExploreChoice(decision) : -1;
        }
        if (index < 0) {
            // Corpus instrument (see SAVE_ABOVE): decline the build and keep the money, so the generated games enter the
            // stockpile states (and their conversion later) that the player never reaches by itself.
            index = saveProbeIndex(decision, player);
        }
        if (index < 0) {
            // Measured exploration of the data generator (off unless -Dares.agent.explore is set): a uniformly random
            // candidate for this decision type, so the recorded games contain lines the greedy player never plays.
            index = probe == null ? explore(decision) : -1;
        }
        if (index < 0) {
            // Colour practice of the data generator (off unless -Dares.agent.preferColor is set): take the first offered card
            // of that colour, so a corpus exists in which the player actually plays that plan. See ColourNudge.
            index = colourNudge(decision);
        }
        if (index < 0) {
            // Tag practice of the data generator (off unless -Dares.agent.preferTag is set): see TagNudge.
            index = tagNudge(decision, player);
        }
        if (index < 0) {
            // Set practice of the data generator (off unless -Dares.agent.preferSet is set): see MicrobeCards.
            index = setNudge(decision);
        }
        if (index < 0) {
            // Draft-bonus practice (off unless -Dares.agent.preferSet=draft): see DraftBonusCards.
            index = draftNudge(decision);
        }
        if (index < 0) {
            // Corporation practice of the data generator (off unless -Dares.agent.preferSet=unmi): pick UNMI when offered,
            // so a corpus exists in which its action is actually played (owner, 27/11: the agent almost never picks it, and
            // a decision type that never occurs can never be learned).
            index = corporationNudge(decision);
        }
        if (index < 0) {
            // One-ply search on the state value net (off unless -Dares.agent.search=oneply): the candidate is applied to a
            // copy and V(afterstate) decides. Falls back to the policy for every type / state it does not cover.
            if (POINTS_BUILD_CHOICE && decision.type() == DecisionType.BUILD_CARD) {
                int best = -1;
                int bestPoints = Integer.MIN_VALUE;
                for (int i = 0; i < decision.candidates().size(); i++) {
                    int id = decision.candidates().get(i).id();
                    if (id == BuildCardDecisions.STOP) {
                        continue;
                    }
                    com.terraforming.ares.model.Card card = cardService.getCard(id);
                    if (card == null) {
                        continue;
                    }
                    int points = card.getWinningPoints();
                    if (points > bestPoints) {
                        bestPoints = points;
                        best = i;
                    }
                }
                if (best >= 0) {
                    index = best;
                }
            }
            if (index < 0 && RANDOM_BUILD_CHOICE && decision.type() == DecisionType.BUILD_CARD) {
                java.util.List<Integer> cards = new java.util.ArrayList<>(decision.candidates().size());
                for (int i = 0; i < decision.candidates().size(); i++) {
                    if (decision.candidates().get(i).id() != BuildCardDecisions.STOP) {
                        cards.add(i);
                    }
                }
                if (!cards.isEmpty()) {
                    index = cards.get(ScopedRandom.nextInt(cards.size()));
                }
            }
            if (index < 0 && LEGACY_BUILD_CHOICE && decision.type() == DecisionType.BUILD_CARD) {
                try {
                    com.terraforming.ares.services.ai.dto.BuildProjectPrediction best =
                            aiBuildProjectService.getBestProjectToBuild(game, player, null,
                                    com.terraforming.ares.services.ai.ProjectionStrategy.FROM_PHASE);
                    if (best != null && best.isCanBuild()) {
                        int id = best.getCard().getId();
                        for (int i = 0; i < decision.candidates().size(); i++) {
                            if (decision.candidates().get(i).id() == id) {
                                index = i;
                                break;
                            }
                        }
                    }
                } catch (RuntimeException ignored) {
                    // the engine's projection can refuse a hand; the search decides then
                }
            }
            if (index < 0) {
                // Own-lineage opening-hand ranker: a rule on the player (weights fitted on own self-play) that
                // replaces the worst cards below threshold, capped per hand. Active only when the bundle actually
                // loaded a MULLIGAN policy head, so model-free tests/legacy seats keep their random/fallback path.
                boolean strong = player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2;
                if (decision.type() == DecisionType.MULLIGAN
                        && !onePlySearch.isBusy()
                        && mulliganRanker.enabled(player)
                        && neuralPolicy.hasAnsweringModel(DecisionType.MULLIGAN, strong)) {
                    index = mulliganRanker.chooseIndex(decision, player);
                }
            }
            if (index < 0) {
                if (probe == null && searched < 0 && !onePlySearch.isBusy() && roundPlanProbe != null) {
                    int planned = roundPlanProbe.chooseIndex(game, player, decision);
                    if (planned >= 0) {
                        if (Boolean.parseBoolean(System.getProperty("ares.agent.search.roundPlannerAudit", "false"))) {
                            int normal = onePlySearch.choose(decision, game, player);
                            long hit = ROUND_PLANNER_AUDIT_HITS.incrementAndGet();
                            if (normal >= 0 && normal != planned) {
                                ROUND_PLANNER_AUDIT_DIFFS.incrementAndGet();
                            }
                            if (hit <= 5 || hit % 100 == 0) {
                                System.out.println("[ROUND-PLANNER-AUDIT] hits=" + hit + " diff="
                                        + ROUND_PLANNER_AUDIT_DIFFS.get() + " planned=" + planned
                                        + " normal=" + normal + " type=" + decision.type()
                                        + " phase=" + game.getCurrentPhase());
                            }
                        }
                        index = planned;
                    }
                }
            }
            if (index < 0) {
                index = searched >= 0 ? searched : onePlySearch.choose(decision, game, player);
                // Guided exploration only for the outer decision after the search has scored it; nested inner menus
                // (blue inputs, payments) run while the search is busy and their ranked choice must not be overridden.
                if (index >= 0 && probe == null && searched < 0 && !onePlySearch.isBusy()
                        && GUIDED.containsKey(decision.type())) {
                    int guided = guidedExploreAfterSearch(decision);
                    if (guided >= 0) {
                        index = guided;
                    }
                }
            }
        }
        if (index < 0) {
            index = neuralPolicy.choose(decision,
                    player.getDifficulty() != null && player.getDifficulty().isStrongAgent());
        }
        if (index < 0) {
            index = agent.choose(decision);
        }
        if (index < 0 || index >= decision.candidates().size()) {
            throw new IllegalStateException("Agent chose " + index + " out of " + decision.candidates().size()
                    + " candidates of " + decision.type());
        }
        if (probe == null) {
            record(game, player, decision, index);
        } else {
            probe.afterChoice(decision, game, player, index);
        }
        return index;
    }
}




