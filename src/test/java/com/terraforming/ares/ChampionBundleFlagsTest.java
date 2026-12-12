package com.terraforming.ares;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A frozen bundle must not claim a mechanism its flags do not implement. The 2026-11-29 champion's "line" flags were
 * no-ops (L279); the RECIPE and the RUN.json must say FLAT PUCT, and the dead flags must be listed as such.
 */
class ChampionBundleFlagsTest {

    private static final Path BUNDLE = Path.of("D:/ares/bundles/2026-11-29_line");

    /** Flags that are known to be no-ops in the current code: a bundle that declares them must document it. */
    private static final Set<String> DEAD_LINE_FLAGS = Set.of(
            "ares.agent.search.tree.turn",
            "ares.agent.search.tree.depth",
            "ares.agent.search.tree.breadth",
            "ares.agent.search.tree.iterations");

    @Test
    void theChampionRecipeSaysFlatPuctAndDocumentsTheDeadFlags() throws Exception {
        Assumptions.assumeTrue(Files.exists(BUNDLE.resolve("RECIPE.md")), "the local bundle is needed");
        String recipe = Files.readString(BUNDLE.resolve("RECIPE.md"));
        assertTrue(recipe.contains("flat PUCT"),
                "the recipe must credit the flat PUCT, not a depth-2 line");
        assertTrue(recipe.contains("no-ops") || recipe.contains("no-op"),
                "the recipe must say the line flags are no-ops");
        String run = Files.readString(BUNDLE.resolve("RUN.json"));
        for (String flag : DEAD_LINE_FLAGS) {
            if (run.contains("\"" + flag + "\"")) {
                assertTrue(recipe.contains(flag) || recipe.contains("no-op"),
                        "the bundle declares " + flag + " but the recipe does not document it as a no-op");
            }
        }
        assertFalse(recipe.contains("depth-2 line tree"), "the old, false attribution must not remain");
    }
}
