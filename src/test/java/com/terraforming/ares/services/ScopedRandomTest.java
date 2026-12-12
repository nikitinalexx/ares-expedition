package com.terraforming.ares.services;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

/**
 * The playout scope is the whole point of the instrument: the same seed must replay the same draw sequence, and a
 * nested scope must restore the outer one without consuming its stream. Without this the same-action control in
 * PhaseGap cannot be zero.
 */
class ScopedRandomTest {

    private static List<Integer> draws() {
        List<Integer> values = new ArrayList<>();
        for (int i = 0; i < 32; i++) {
            values.add(ScopedRandom.nextInt(1000));
        }
        return values;
    }

    @Test
    void theSameSeedReplaysTheSameDrawSequence() {
        Random previous = ScopedRandom.push(new Random(42));
        List<Integer> first;
        try {
            first = draws();
        } finally {
            ScopedRandom.pop(previous);
        }
        previous = ScopedRandom.push(new Random(42));
        List<Integer> second;
        try {
            second = draws();
        } finally {
            ScopedRandom.pop(previous);
        }
        assertEquals(first, second, "two playouts with the same seed must consume the same values");
    }

    @Test
    void aDifferentSeedChangesTheSequence() {
        Random previous = ScopedRandom.push(new Random(1));
        List<Integer> first;
        try {
            first = draws();
        } finally {
            ScopedRandom.pop(previous);
        }
        previous = ScopedRandom.push(new Random(2));
        List<Integer> second;
        try {
            second = draws();
        } finally {
            ScopedRandom.pop(previous);
        }
        assertNotEquals(first, second);
    }

    @Test
    void aNestedScopeDoesNotConsumeTheOuterStream() {
        Random outer = ScopedRandom.push(new Random(7));
        int first;
        int second;
        try {
            first = ScopedRandom.nextInt(1000);
            Random inner = ScopedRandom.push(new Random(8));
            ScopedRandom.nextInt(1000);
            ScopedRandom.pop(inner);
            second = ScopedRandom.nextInt(1000);
        } finally {
            ScopedRandom.pop(outer);
        }
        Random fresh = new Random(7);
        assertEquals(fresh.nextInt(1000), first);
        assertEquals(fresh.nextInt(1000), second,
                "the inner scope must not advance the outer stream");
    }
}
