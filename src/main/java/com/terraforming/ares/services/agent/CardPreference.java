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

    public static boolean isArmCard(int cardId) {
        return CARDS.contains(cardId);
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

    /** Diagnostics for the arm's wiring (L375): which path actually handles a BUILD_CARD decision. */
    public static final java.util.concurrent.atomic.LongAdder DEBUG_HITS =
            new java.util.concurrent.atomic.LongAdder();
    public static final java.util.concurrent.atomic.LongAdder POLICY_MENU = new java.util.concurrent.atomic.LongAdder();
    public static final java.util.concurrent.atomic.LongAdder SEARCH_SCORE = new java.util.concurrent.atomic.LongAdder();
    public static final java.util.concurrent.atomic.LongAdder SEARCH_PAIR = new java.util.concurrent.atomic.LongAdder();
    public static final java.util.concurrent.atomic.LongAdder POLICY_FORCED = new java.util.concurrent.atomic.LongAdder();
    public static final java.util.concurrent.atomic.LongAdder SEARCH_FORCED = new java.util.concurrent.atomic.LongAdder();

    static {
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            if (!configured()) {
                return;
            }
            System.out.printf("[PREF-SUMMARY] policyMenus %d, policyForced %d, searchScore %d, searchPair %d, "
                            + "searchForced %d%n",
                    POLICY_MENU.sum(), POLICY_FORCED.sum(), SEARCH_SCORE.sum(), SEARCH_PAIR.sum(),
                    SEARCH_FORCED.sum());
        }, "pref-summary"));
    }
}
