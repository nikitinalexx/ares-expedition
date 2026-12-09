package com.terraforming.ares.services.agent;

/**
 * The observation LAYOUT the engine encodes, selected by one property.
 *
 * <p>Why this class exists (10/12, L636/L641): the milestone pool has eleven types but the observation encodes ten, so in 27.1 % of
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
 * </pre>
 */
public final class ObservationLayout {
    /** The default: the layout every frozen brick in the record speaks. */
    public static final String VERSION = System.getProperty("ares.obs.layout", "2026-01");

    /** True when the eleventh milestone ({@code BUILDER}) is encoded. */
    public static final boolean BUILDER = "2026-12".equals(VERSION);

    private ObservationLayout() {
    }
}
