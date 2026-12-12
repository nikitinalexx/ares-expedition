package com.terraforming.ares;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The policy answers only the types it has a head for; a type without a head silently falls back to the old agent
 * (29/11 review: the tree policy has 12 heads where the product policy has 14, so MULLIGAN and SELL_CARDS were lost
 * without a word). The 14 vs 12 gap is not a bug in itself - a champion may legitimately play fewer types - but the
 * bundle's declared type list and its model folder must agree, or the player is not the one the RECIPE describes.
 * <p>
 * A type that its own switch disables (mulligan=false, sell=false) needs no head, because no such decision is made.
 */
class PolicyHeadCoverageTest {

    private static final Path BUNDLE = Path.of("D:/ares/bundles/2026-11-29_line");
    private static final Pattern FLAG = Pattern.compile("\"(ares\\.agent\\.[a-zA-Z.]+)\"\\s*:\\s*\"([^\"]*)\"");

    @Test
    void everyEnabledSearchTypeHasAPolicyHead() throws Exception {
        Path run = BUNDLE.resolve("RUN.json");
        Path policy = BUNDLE.resolve("models/policy");
        Assumptions.assumeTrue(Files.exists(run) && Files.isDirectory(policy), "the local champion bundle is needed");

        String json = Files.readString(run);
        Matcher matcher = FLAG.matcher(json);
        java.util.Map<String, String> flags = new java.util.HashMap<>();
        while (matcher.find()) {
            flags.put(matcher.group(1), matcher.group(2));
        }

        String types = flags.get("ares.agent.search.types");
        if (types == null || types.isBlank()) {
            String configured = flags.get("ares.agent.models");
            Assumptions.assumeTrue(configured != null, "the bundle declares no search types");
            return;
        }
        boolean mulliganOn = !"false".equalsIgnoreCase(flags.getOrDefault("ares.agent.mulligan", "true"));
        boolean sellOn = !"false".equalsIgnoreCase(flags.getOrDefault("ares.agent.sell", "true"));

        Set<String> heads = new LinkedHashSet<>();
        try (Stream<Path> dirs = Files.list(policy)) {
            dirs.filter(Files::isDirectory)
                    .filter(p -> Files.exists(p.resolve("model.json")))
                    .forEach(p -> heads.add(p.getFileName().toString()));
        }

        List<String> missing = new ArrayList<>();
        for (String type : types.split(",")) {
            String name = type.trim();
            if (name.isEmpty()) {
                continue;
            }
            boolean disabled = (name.equals("MULLIGAN") && !mulliganOn)
                    || ((name.equals("SELL_CARDS") || name.equals("SELL_CARDS_LAST_ROUND")) && !sellOn);
            if (!disabled && !heads.contains(name)) {
                missing.add(name);
            }
        }
        assertTrue(missing.isEmpty(),
                "the bundle's search.types names " + missing + " but the policy has no head for them: those decisions "
                        + "would silently fall back to the old agent. Either add the head or disable the type.");
    }
}
