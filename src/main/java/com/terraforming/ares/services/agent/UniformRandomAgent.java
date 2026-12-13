package com.terraforming.ares.services.agent;

import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.ai.turnProcessors.random.RandomConstraints;

import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

@Component
public class UniformRandomAgent implements DecisionAgent {

    /**
     * The index and the scale of the `mc` column, resolved once. The observation is NORMALISED (`value / scale` when the
     * scale is above 1), so the first version of the SP floor compared the normalised column with a raw MC floor: `mc/393`
     * is below 51 on EVERY row, so the paid standard projects were removed at every MC - "never", not "only above 50"
     * (critic 13/12, finding 4 - the L410/L412/L416 silent no-op class). The comparison is `observation[i] * scale[i]`.
     * <p>
     * A layout without `mc` would disable the floor just as silently, so with `spMinMc > 0` it fails at startup: this bean is
     * constructed when the JVM starts, and a generator rule that can do nothing must not run.
     */
    private static final int MC_INDEX = ObservationBuilder.names().indexOf("mc");
    private static final float MC_SCALE = MC_INDEX >= 0 ? ObservationBuilder.scales()[MC_INDEX] : 1f;
    /** Diagnostic for the first STANDARD_ACTION menus of a seed run (`-Dares.seed.debug=true`). */
    private static final boolean DEBUG = Boolean.parseBoolean(System.getProperty("ares.seed.debug", "false"));
    private static final java.util.concurrent.atomic.AtomicLong DEBUG_PRINTS = new java.util.concurrent.atomic.AtomicLong();

    static {
        if (Boolean.parseBoolean(System.getProperty("ares.seed.zero", "false"))) {
            // THE POSITIVE MARKER (Review 33, finding 16): the two alarm lines above and below this one are the DEPLOY
            // checks (`[POLICY] NO MODEL LOADED`, `[SEARCH] OFF`) and mean failure at play. In a zero seed they are the
            // goal, so the launch says so itself instead of leaving the next reader to "fix" a working launch.
            System.out.println("[ZERO] no learned player: this is a --zero seed launch (ares.seed.zero=true), not a"
                    + " broken deploy - every decision is UniformRandomAgent");
        }
        if (RandomConstraints.SP_MIN_MC > 0) {
            if (MC_INDEX < 0) {
                throw new IllegalStateException("ares.random.spMinMc=" + RandomConstraints.SP_MIN_MC
                        + " but the observation layout has no 'mc' column - the standard-project floor would be a no-op");
            }
            System.out.println("[SEED] spMinMc=" + RandomConstraints.SP_MIN_MC + " on 'mc' column " + MC_INDEX
                    + " (scale " + MC_SCALE + ", so the floor is raw MC)");
        }
    }

    /**
     * Uniform random over the legal candidates, but a "stop" is only taken when there is nothing else to take
     * (owner, 27/11: "if there is a valid option besides stop, it is better to apply it"). Without this the uniform
     * chooser ends every build and every phase-3 menu at its first stop draw - the agents' random baseline scored 46
     * points against the legacy RANDOM seat's 73, with the value function switched off entirely.
     * <p>
     * Only the act-or-stop menus are affected: {@link DecisionType#BUILD_CARD}, {@link DecisionType#STANDARD_ACTION} and
     * {@link DecisionType#PERFORM_BLUE_ACTION} (owner, 15/12: "in phase 3, if the choice is stop vs action, take the
     * action"). For the forced discards ({@code DISCARD_CARDS}, {@code SELL_*}, {@code MULLIGAN}) the stop is the only way
     * to satisfy the minimum, and preferring an action there would discard cards the rules do not require.
     */
    @Override
    public int choose(Decision decision) {
        int size = decision.candidates().size();
        if (size == 0) {
            return 0;
        }
        DecisionType type = decision.type();
        if (type == DecisionType.BUILD_CARD || type == DecisionType.STANDARD_ACTION
                || type == DecisionType.PERFORM_BLUE_ACTION) {
            int stopId = type == DecisionType.STANDARD_ACTION
                    ? StandardActionDecisions.STOP
                    : type == DecisionType.PERFORM_BLUE_ACTION
                    ? BlueActionDecisions.STOP
                    : BuildCardDecisions.STOP;
            List<Integer> others = new ArrayList<>(size);
            int stopIndex = -1;
            for (int i = 0; i < size; i++) {
                if (decision.candidates().get(i).id() != stopId) {
                    others.add(i);
                } else if (stopIndex < 0) {
                    stopIndex = i;
                }
            }
            // The owner's seed rule (15/12): the expensive standard projects are a late-game surplus purchase, never an
            // early one. Below the MC floor the SP kinds are removed from the menu, so the random keeps the organic
            // conversions (plants/heat/infrastructure) and skips the paid projects - the AGENT_R seed too, which is why
            // this lives here and not only in the RANDOM turn processor.
            // The floor needs a stop to fall back to: the ENDGAME menu (`AgentDecisionService.endgame`) lists ONLY the paid
            // projects, because the engine forbids confirming while one is still affordable (13/12: the endgame rows were
            // read as a broken floor - 31.8 % of the sub-25-MC rows took a paid SP - while the phase-3 menus obeyed it).
            boolean hasStop = others.size() != size;
            boolean floored = false;
            if (type == DecisionType.STANDARD_ACTION && hasStop && RandomConstraints.SP_MIN_MC > 0) {
                float mc = decision.observation()[MC_INDEX] * MC_SCALE;
                if (DEBUG && DEBUG_PRINTS.getAndIncrement() < 40) {
                    System.out.println("[SEEDDBG] SA size=" + size + " mc=" + mc + " obsLen=" + decision.observation().length
                            + " ids=" + decision.candidates().stream().map(c -> String.valueOf(c.id()))
                            .collect(java.util.stream.Collectors.joining(",")));
                }
                if (mc < RandomConstraints.SP_MIN_MC) {
                    floored = others.removeIf(i -> isStandardProject(decision.candidates().get(i).id()));
                }
            }
            if (floored && others.isEmpty()) {
                // The floor left nothing but the stop: taking the uniform fallback here would buy the very project the rule
                // forbids. The rule is "no paid project below the floor", so the menu becomes the stop - an INDEX, not the
                // stop's id (13/12: returning the id 0 picked candidate 0, SP_OCEAN, because ids and indices are different).
                return stopIndex >= 0 ? stopIndex : ScopedRandom.nextInt(size);
            }
            if (!others.isEmpty()) {
                return others.get(ScopedRandom.nextInt(others.size()));
            }
        }
        return ScopedRandom.nextInt(size);
    }

    private static boolean isStandardProject(int id) {
        return id == StandardActionDecisions.SP_OCEAN
                || id == StandardActionDecisions.SP_FOREST
                || id == StandardActionDecisions.SP_TEMPERATURE
                || id == StandardActionDecisions.SP_INFRASTRUCTURE_PLANTS
                || id == StandardActionDecisions.SP_INFRASTRUCTURE_HEAT;
    }
}
