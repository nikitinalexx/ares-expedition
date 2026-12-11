package com.terraforming.ares.services.agent;

/**
 * The observation LAYOUT the engine encodes, selected by one property.
 *
 * <p>Why this class exists (10/12, L636/L641): the milestone pool has eleven types but the observation encoded ten, so in 27.1 % of
 * games (measured) one milestone - {@code BUILDER} - had no columns at all: no progress, no opponent progress and no Austellar cue.
 * The fix is four columns, and it changes the vector's size, which invalidates every pack and every brick, so it is a NEW LAYOUT
 * behind a switch and the served champion keeps encoding the old one.
 *
 * <p>It is a separate class with no dependencies on purpose: {@link com.terraforming.ares.services.ai.AiConstants} and the feature
 * blocks read it during class initialisation, and a dependency back into {@code ObservationBuilder} would be a static-init cycle
 * (the critic's warning, 10/12).
 *
 * <pre>
 *   -Dares.obs.layout=2026-01  (default)  1256 columns, milestone block 10 types, mask key "2026-01"
 *   -Dares.obs.layout=2026-12           1260 columns, milestone block 11 types, mask key "2026-12"
 *   -Dares.obs.layout=2026-12a          1282 columns, 2026-12 + who ACHIEVED each milestone (22 columns)
 * </pre>
 */
public final class ObservationLayout {
    /** The default: the layout every frozen brick in the record speaks. */
    public static final String VERSION = System.getProperty("ares.obs.layout", "2026-01");

    /**
     * TRUE when the observation also says WHO ACHIEVED each milestone (11/12, the owner's audit).
     *
     * <p>Why: `MilestonesAwardsFeature` writes four zeros when a milestone is absent OR ALREADY ACHIEVED, so "BUILDER is in this
     * game and free", "BUILDER is not dealt" and "I claimed BUILDER" are the same input - the owner, the claim and both progress
     * readings vanish. Measured on a 20 000-game pack: 47-66 % of rows have at least one in-play milestone already erased, and
     * `CityCouncil` ("draw a card, plus one per achieved milestone") has no input in 21.7 % of blue-action rows. Two columns per
     * type - achieved by me, achieved by the opponent - are PUBLIC information.
     */
    public static final boolean ACHIEVEMENTS = "2026-12a".equals(VERSION);

    /** True when the eleven milestone types are encoded (the 2026-12 layout, and the 2026-12a one that follows it). */
    public static final boolean BUILDER = "2026-12".equals(VERSION) || ACHIEVEMENTS;

    private ObservationLayout() {
    }
}
