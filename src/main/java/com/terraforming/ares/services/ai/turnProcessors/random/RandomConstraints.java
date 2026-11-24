package com.terraforming.ares.services.ai.turnProcessors.random;

import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;

/**
 * The owner's constrained random generators (24/11): a RANDOM seat that (a) never buys a standard project below a MC floor,
 * (b) never makes phase 3 or 4 its FIRST phase upgrade, (c) does not play phase 3 without enough activatable cards; and the
 * five "specialist seed" bots, each of which always upgrades one specific phase first.
 * <p>
 * Generation only: every flag is off by default, and {@link #applies(Player)} is true for the RANDOM difficulty only, so
 * the agent, SMART and the benchmarks are untouched.
 */
public final class RandomConstraints {
    private RandomConstraints() {
    }

    /** Master switch for (a)-(c); the specific-phase bots only need {@link #UPGRADE_PHASE}. */
    public static final boolean ENABLED =
            Boolean.parseBoolean(System.getProperty("ares.random.constraints", "false"));
    /** No standard project while the player holds less than this many MC (0 = off). */
    public static final int SP_MIN_MC = Integer.getInteger("ares.random.spMinMc", 0);
    /** Do not play phase 3 with fewer activatable active cards than this (0 = off). */
    public static final int PHASE3_MIN_ACTIVE = Integer.getInteger("ares.random.phase3MinActive", 0);
    /** Never make phases 3 or 4 the FIRST phase upgrade. */
    public static final boolean BAN_FIRST_34 =
            Boolean.parseBoolean(System.getProperty("ares.random.banFirstUpgrade34", "false"));
    /** The specialist seed: always upgrade this phase (1..5) first when it is not upgraded yet; 0 = off. */
    public static final int UPGRADE_PHASE = Integer.getInteger("ares.random.upgradePhase", 0);

    public static boolean applies(Player player) {
        return ENABLED && isRandom(player);
    }

    public static boolean isRandom(Player player) {
        return player.getDifficulty() == PlayerDifficulty.RANDOM;
    }

    /** True while nothing is upgraded yet: the phase choice is the first upgrade. */
    public static boolean isFirstUpgrade(Player player) {
        for (Integer value : player.getPhaseCards()) {
            if (value != null && value != 0) {
                return false;
            }
        }
        return true;
    }
}
