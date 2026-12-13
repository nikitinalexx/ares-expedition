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
     * Uniform random over the legal candidates, but a "stop" is only taken when there is nothing else to take
     * (owner, 27/11: "if there is a valid option besides stop, it is better to apply it"). Without this the uniform
     * chooser ends every build and every phase-3 menu at its first stop draw - the agents' random baseline scored 46
     * points against the legacy RANDOM seat's 73, with the value function switched off entirely.
     * <p>
     * Only the two act-or-stop menus are affected: {@link DecisionType#BUILD_CARD} and
     * {@link DecisionType#STANDARD_ACTION}. For the forced discards ({@code DISCARD_CARDS}, {@code SELL_*},
     * {@code MULLIGAN}) the stop is the only way to satisfy the minimum, and preferring an action there would discard
     * cards the rules do not require.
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
            for (int i = 0; i < size; i++) {
                if (decision.candidates().get(i).id() != stopId) {
                    others.add(i);
                }
            }
            // The owner's seed rule (15/12): the expensive standard projects are a late-game surplus purchase, never an
            // early one. Below the MC floor the SP kinds are removed from the menu, so the random keeps the organic
            // conversions (plants/heat/infrastructure) and skips the paid projects - the AGENT_R seed too, which is why
            // this lives here and not only in the RANDOM turn processor.
            if (type == DecisionType.STANDARD_ACTION && RandomConstraints.SP_MIN_MC > 0) {
                int mcIndex = ObservationBuilder.names().indexOf("mc");
                float mc = mcIndex >= 0 && mcIndex < decision.observation().length
                        ? decision.observation()[mcIndex] : Float.MAX_VALUE;
                if (mc < RandomConstraints.SP_MIN_MC) {
                    others.removeIf(i -> isStandardProject(decision.candidates().get(i).id()));
                }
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
