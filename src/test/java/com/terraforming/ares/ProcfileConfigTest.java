package com.terraforming.ares;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The deploy artefact is the Procfile: it is the only thing that carries the agent's configuration to Heroku, because the
 * agent reads {@code System.getProperty("ares.*")} and no Spring property file or config var can reach it.
 * <p>
 * Why this test exists (12/12, twice in one day): a block of {@code ares.*} keys was written into
 * {@code application.properties} and later into {@code application-prod.properties}; both were dead on arrival, and the
 * deployed Test player sat on the raw policy while the files looked right. A configuration that is only proved by playing a
 * game is proved too late. This one reads the Procfile, follows every path it names, and refuses a path that is missing, a
 * brick of the wrong width or layout, an ensemble whose three critics are the same net, or a search type without a policy
 * head - all of which start without an error and only show up as a weak player.
 */
class ProcfileConfigTest {

    /** The served player's identity, pinned: layout 2026-12a, 22 achievement columns, hash bb5a02d3f816b7bb. */
    private static final String LAYOUT = "2026-12a";
    private static final String OBSERVATION_HASH = "bb5a02d3f816b7bb";
    private static final int WIDTH = 1282;

    private static final Pattern FLAG = Pattern.compile("-D(ares\\.[a-zA-Z0-9.]+)=([^\\s]+)");

    private static final ObjectMapper JSON = new ObjectMapper();

    @Test
    void theProcfileConfiguresTheFrozenChampion() throws Exception {
        Path root = Path.of("").toAbsolutePath();
        Path procfile = root.resolve("Procfile");
        assertTrue(Files.exists(procfile), "Procfile must exist: without it Heroku runs the default web process, which"
                + " passes no -Dares.* flags and leaves the Test player on the raw policy");

        List<String> web = new ArrayList<>();
        for (String line : Files.readAllLines(procfile)) {
            if (line.trim().startsWith("web:")) {
                web.add(line.trim());
            }
        }
        assertEquals(1, web.size(), "exactly one web process");
        String command = web.get(0);
        assertTrue(command.contains("-Dserver.port=$PORT"), "the dyno needs $PORT");
        assertTrue(command.endsWith("-jar target/ares-expedition-*.jar"),
                "the command must start the built jar, not some other main: " + command);
        assertFalse(command.contains("C:/ares") || command.contains("D:/ares"),
                "the local bundle paths must not leak into the slug");

        Map<String, String> flags = new LinkedHashMap<>();
        Matcher matcher = FLAG.matcher(command);
        while (matcher.find()) {
            flags.put(matcher.group(1), matcher.group(2));
        }

        assertEquals(LAYOUT, flags.get("ares.obs.layout"), "the layout is the one every brick was trained on");
        assertEquals("oneply", flags.get("ares.agent.search"), "the champion is the one-ply search");

        // The three critics are the ensemble. Three SLOTS holding one net is the two-day defect of L682/L684: every
        // reading identical, so the "ensemble" was a single net with three names.
        String valueSpec = flags.get("ares.agent.valueModel");
        assertTrue(valueSpec != null && !valueSpec.isBlank(), "no critic, no search");
        List<Path> critics = new ArrayList<>();
        for (String critic : valueSpec.split(",")) {
            critics.add(Path.of(critic.trim()));
        }
        assertEquals(3, critics.size(), "the champion serves three critics");
        Set<String> criticWeights = new LinkedHashSet<>();
        for (Path critic : critics) {
            JsonNode model = readModel(root, critic);
            assertEquals("value_mlp", model.path("kind").asText(), "not a critic: " + critic);
            assertBrick(model, critic);
            criticWeights.add(model.path("weightsSha256").asText());
        }
        assertEquals(3, criticWeights.size(), "the ensemble's three critics must be three DIFFERENT nets: " + critics);

        for (String key : List.of("ares.agent.valueModel.phase", "ares.agent.valueModel.mulligan")) {
            String spec = flags.get(key);
            assertTrue(spec != null && !spec.isBlank(), key + " is missing: the champion's plan and its mulligan are"
                    + " judged by dedicated nets");
            assertBrick(readModel(root, Path.of(spec)), Path.of(spec));
        }

        // The policy: one head per search type, each on the same layout. A missing head falls back to the old agent
        // silently (29/11 review).
        String modelsRoot = flags.get("ares.agent.models");
        assertTrue(modelsRoot != null && !modelsRoot.isBlank(), "no policy, no agent");
        Path policy = root.resolve(modelsRoot);
        assertTrue(Files.isDirectory(policy), "the policy folder is not in the slug: " + policy);
        Set<String> heads = new LinkedHashSet<>();
        try (Stream<Path> dirs = Files.list(policy)) {
            for (Path dir : dirs.filter(Files::isDirectory).toList()) {
                Path model = dir.resolve("model.json");
                if (Files.exists(model)) {
                    heads.add(JSON.readTree(model.toFile()).path("decisionType").asText());
                }
            }
        }
        assertFalse(heads.isEmpty(), "the policy folder holds no model");
        for (String type : flags.getOrDefault("ares.agent.search.types", "").split(",")) {
            if (!type.isBlank()) {
                assertTrue(heads.contains(type.trim()), "the Procfile searches " + type
                        + " but the policy has no head for it (heads: " + heads + ")");
            }
        }

        // A menu is searched only if the search types name it: junkGate and playout act inside the searched menus.
        Set<String> types = new LinkedHashSet<>();
        for (String type : flags.getOrDefault("ares.agent.search.types", "").split(",")) {
            if (!type.isBlank()) {
                types.add(type.trim());
            }
        }
        for (String key : List.of("ares.agent.search.junkGate", "ares.agent.search.playout")) {
            for (String type : flags.getOrDefault(key, "").split(",")) {
                if (!type.isBlank()) {
                    assertTrue(types.contains(type.trim()), key + " names " + type
                            + " but search.types does not, so the menu is never searched");
                }
            }
        }

        // The value a hand-written script used was 50; the champion's RUN.json says 117 (L692).
        assertEquals("117", flags.get("ares.agent.search.junkMargin"),
                "the junk margin is the champion's, not a hand-written default");
    }

    /** The second seat (Test = AGENT_V2) falls back to the first set, so setting the twinned keys differently is a bug. */
    @Test
    void theSecondSeatCannotServeADifferentPlayerByAccident() throws Exception {
        Path procfile = Path.of("").toAbsolutePath().resolve("Procfile");
        Map<String, String> flags = new HashMap<>();
        Matcher matcher = FLAG.matcher(Files.readString(procfile));
        while (matcher.find()) {
            flags.put(matcher.group(1), matcher.group(2));
        }
        for (String pair : List.of("models", "valueModel", "valueModel.phase", "valueModel.mulligan")) {
            String first = flags.get("ares.agent." + pair);
            String second = flags.get("ares.agent." + pair + "2");
            if (second != null) {
                assertEquals(first, second, "the strong seat's " + pair + "2 differs from " + pair
                        + ": the Test player would not be the champion");
            }
        }
    }

    private static JsonNode readModel(Path root, Path relative) throws Exception {
        Path model = root.resolve(relative).resolve("model.json");
        assertTrue(Files.exists(model), "the Procfile names " + relative + " but there is no " + model);
        return JSON.readTree(model.toFile());
    }

    private static void assertBrick(JsonNode model, Path where) {
        assertEquals(WIDTH, model.path("obsSize").asInt(), where + " is not " + WIDTH + " columns wide");
        String hash = model.path("observationHash").asText("");
        if (!hash.isBlank()) {
            assertEquals(OBSERVATION_HASH, hash, where + " was trained on another observation layout");
        }
        assertTrue(model.path("weightsCount").asInt() > 0, where + " has no weights");
    }

    @Test
    void theChampionBundleAndTheSlugModelsAreTheSameBricks() throws Exception {
        Path bundle = Path.of("C:/ares/bundles/2026-12-12_ach1282");
        if (!Files.isDirectory(bundle)) {
            return; // the frozen bundle is a local artefact; the identity check above still pins what ships
        }
        Path root = Path.of("").toAbsolutePath();
        Map<String, String> shipped = hashes(root.resolve("models"));
        Map<String, String> frozen = hashes(bundle.resolve("models"));
        assertNotEquals(0, frozen.size(), "the frozen bundle has no models");
        for (Map.Entry<String, String> entry : frozen.entrySet()) {
            assertEquals(entry.getValue(), shipped.get(entry.getKey()),
                    "the slug's " + entry.getKey() + " is not the frozen champion's brick");
        }
    }

    private static Map<String, String> hashes(Path models) throws Exception {
        Map<String, String> byPath = new LinkedHashMap<>();
        if (!Files.isDirectory(models)) {
            return byPath;
        }
        try (Stream<Path> files = Files.walk(models)) {
            for (Path file : files.filter(p -> p.getFileName().toString().equals("model.json")).toList()) {
                JsonNode model = JSON.readTree(file.toFile());
                byPath.put(models.relativize(file.getParent()).toString().replace('\\', '/'),
                        model.path("weightsSha256").asText());
            }
        }
        return byPath;
    }
}
