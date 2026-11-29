package com.terraforming.ares.services;

import java.util.Random;
import java.util.concurrent.ThreadLocalRandom;

/**
 * A per-thread random source that a playout can PIN.
 * <p>
 * Why it exists (29/11): a counterfactual arm is only paired if both arms see the same continuation randomness. The
 * engine and the AI services drew from {@link ThreadLocalRandom} in ~110 places, so the same state and the same seed
 * still produced different playouts, and the "same action in both arms" control was noise. A playout now pushes a
 * seeded {@link Random} around {@code playRound}; every draw inside the scope comes from it and the control is exactly
 * zero. Outside a scope {@link #current()} is the ordinary thread random, so production behaviour is unchanged.
 */
public final class ScopedRandom {

    private static final ThreadLocal<Random> CURRENT = new ThreadLocal<>();

    private ScopedRandom() {
    }

    /** The seeded source inside a playout scope, the thread's ordinary source otherwise. */
    public static Random current() {
        Random scoped = CURRENT.get();
        return scoped != null ? scoped : ThreadLocalRandom.current();
    }

    /** Installs {@code random} for this thread and returns the previous scope (null when there was none). */
    public static Random push(Random random) {
        Random previous = CURRENT.get();
        CURRENT.set(random);
        return previous;
    }

    /** Restores the scope returned by {@link #push}. */
    public static void pop(Random previous) {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }

    public static int nextInt() {
        return current().nextInt();
    }

    public static int nextInt(int bound) {
        return current().nextInt(bound);
    }

    public static long nextLong() {
        return current().nextLong();
    }

    public static double nextDouble() {
        return current().nextDouble();
    }

    public static float nextFloat() {
        return current().nextFloat();
    }

    public static boolean nextBoolean() {
        return current().nextBoolean();
    }
}
