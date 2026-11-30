package com.terraforming.ares.services.agent;

import com.terraforming.ares.model.Player;

import java.util.HashSet;
import java.util.Set;

/**
 * The decision-gap arm's switch (30/11, L374): with {@code -Dares.agent.planRandom=true} and
 * {@code -Dares.agent.preferCardBit=<bit>}, the games whose plan code carries the bit build the configured cards whenever
 * they are offered - ONE style per GAME, the control being the games whose code does not carry it, in the same run (the
 * runner has no game seed, so a between-run control is not comparable).
 * <p>
 * It lives in its own class because BOTH decision paths must honour it: the policy path ({@code AgentDecisionService}) and
 * the search path ({@code OnePlySearch.score}), and the first arm proved that wiring only the policy path does nothing when
 * the search owns BUILD_CARD (the treated and control halves had identical build distributions).
 */
public final class CardPreference {

    private static final int BIT = Integer.getInteger("ares.agent.preferCardBit", 0);
    private static final Set<Integer> CARDS = parse(System.getProperty("ares.agent.preferCards", ""));

    private CardPreference() {
    }

    private static Set<Integer> parse(String raw) {
        Set<Integer> ids = new HashSet<>();
        for (String part : raw.split(",")) {
            String trimmed = part.trim();
            if (!trimmed.isEmpty()) {
                ids.add(Integer.parseInt(trimmed));
            }
        }
        return Set.copyOf(ids);
    }

    /** True when this game's plan carries the arm's bit: a per-GAME style, not a per-decision coin. */
    public static boolean active(int planCode) {
        return BIT > 0 && !CARDS.isEmpty() && (planCode & BIT) != 0;
    }

    public static boolean prefers(int planCode, int cardId) {
        return active(planCode) && CARDS.contains(cardId);
    }

    public static boolean prefers(Player player, int cardId) {
        return prefers(PlanCodes.code(player), cardId);
    }

    public static boolean configured() {
        return BIT > 0 && !CARDS.isEmpty();
    }
}
