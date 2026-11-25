package com.terraforming.ares.services.agent;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

/**
 * Builds the PICK_PHASE decision: legal phases (everything except the phase picked in the previous round),
 * the observation (state vector + extras) and candidate features.
 * <p>
 * Extras layout ({@link #EXTRAS_SIZE}): round/40, my previous phase one-hot(5), opponent previous phase one-hot(5),
 * dummy pool membership(5), dummy pool size/5.
 * The dummy pool is described as a SET: its order is hidden information (the next dummy phase is already shuffled).
 */
@Service
@RequiredArgsConstructor
public class PickPhaseDecisions {
    public static final int PHASES = 5;
    public static final int EXTRAS_SIZE = ObservationBuilder.EXTRAS_SIZE;
    public static final int CANDIDATE_FEATURES = PHASES + 1;
    public static final String OBSERVATION_LAYOUT = ObservationBuilder.LAYOUT + "; candidate=[phaseOneHot(5), phaseUpgradedForMe]";

    /**
     * Schema of the data/models of this decision as the current encoder produces it (its hash identifies the encoder version).
     */
    public static DecisionFile.Schema schema() {
        return new DecisionFile.Schema(DecisionType.PICK_PHASE, ObservationBuilder.size(),
                DecisionType.PICK_PHASE.maxCandidates(), CANDIDATE_FEATURES, OBSERVATION_LAYOUT);
    }

    /**
     * Name of every value of the observation, in order: table (with the "op_" copies of the opponent), hand, extras.
     */
    public static List<String> featureNames() {
        return ObservationBuilder.names();
    }

    private final ObservationBuilder observationBuilder;
    private final BlueActionDecisions blueActionDecisions;

    /**
     * The owner's phase-3 gate (25/11): phase 3 is offered only with enough activatable cards
     * ({@code -Dares.agent.phase3MinActive=K}, 0 = off). A phase 3 with nothing to activate is a wasted round, and the
     * one-ply critic does not price that waste - the policy learned to pick it "out of habit" (0% phase 1, 49% empty phase
     * 3 measured in play). Removing it from the MENU fixes the action space rather than cementing the mistake in the policy.
     */
    private static final int PHASE3_MIN_ACTIVE = Integer.getInteger("ares.agent.phase3MinActive", 0);

    public Decision build(MarsGame game, Player player) {
        float[] observation = observationBuilder.build(game, player);

        List<Integer> phases = legalPhases(player);
        if (PHASE3_MIN_ACTIVE > 0 && phases.contains(3) && activatableCount(game, player) < PHASE3_MIN_ACTIVE) {
            phases.remove(Integer.valueOf(3));
        }
        List<Candidate> candidates = new ArrayList<>();
        for (int phase : phases) {
            float[] features = new float[CANDIDATE_FEATURES];
            features[phase - 1] = 1f;
            features[PHASES] = player.isPhaseUpgraded(phase) ? 1f : 0f;
            candidates.add(new Candidate(phase, features));
        }
        return new Decision(DecisionType.PICK_PHASE, player.getUuid(), observation, candidates);
    }

    /** Blue action cards that can be activated right now (the blue-action menu without the stop). */
    private int activatableCount(MarsGame game, Player player) {
        return (int) blueActionDecisions.build(game, player).candidates().stream()
                .filter(c -> c.id() != BlueActionDecisions.STOP)
                .count();
    }

    /**
     * Rule: any phase 1..5 except the one chosen in the previous round.
     */
    public static List<Integer> legalPhases(Player player) {
        List<Integer> phases = new ArrayList<>();
        for (int phase = 1; phase <= PHASES; phase++) {
            if (player.getPreviousChosenPhase() == null || player.getPreviousChosenPhase() != phase) {
                phases.add(phase);
            }
        }
        return phases;
    }

    /**
     * The phases the dummy may still draw from the pool in the next draw. An empty pool is refilled with all five phases
     * before the next draw, so for the player that is the same as a full pool.
     */
    public static Set<Integer> dummyPhasePool(MarsGame game) {
        Set<Integer> pool = new TreeSet<>();
        if (game.isDummyHandMode()) {
            if (game.getDummyHand() == null || game.getDummyHand().isEmpty()) {
                for (int phase = 1; phase <= PHASES; phase++) {
                    pool.add(phase);
                }
            } else {
                pool.addAll(game.getDummyHand());
            }
        }
        return pool;
    }

    private static int oneHot(float[] target, int pos, Integer phase) {
        if (phase != null && phase >= 1 && phase <= PHASES) {
            target[pos + phase - 1] = 1f;
        }
        return pos + PHASES;
    }

    private static Player opponentOf(MarsGame game, Player player) {
        return game.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(player.getUuid()))
                .findFirst().orElseThrow();
    }
}
