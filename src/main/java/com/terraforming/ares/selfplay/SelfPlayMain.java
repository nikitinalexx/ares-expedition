package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.TerraformingAresApplication;
import com.terraforming.ares.controllers.SimulationCompareController;
import com.terraforming.ares.model.PlayerDifficulty;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Command line entry point of the night pipeline (no web server, no database).
 * <pre>
 * play:    --mode play --out DIR --games N [--threads T] [--matchups AGENT:AGENT:0.5,AGENT_R:AGENT:0.5]
 *                      [--games-per-chunk C] [--max-seconds S] [--stop-file FILE] [--max-failure-ratio 0.05] [--min-free-gb 30]
 *                      [--max-rows-per-game-type K]   (write at most K random decisions of a game per type; 0 = all)
 *                      [--count-chunks-from DIR]      (also count finished .ares there for resume numbering; SSD stage + HDD)
 *                      [--model MODEL_DIR | --models MODELS_DIR] [--temperature 0.5]
 * compare: --mode compare --out FILE.json --a AGENT --b SMART --games N [--concurrency C]
 *                      [--model MODEL_DIR | --models MODELS_DIR] [--temperature 0]
 * score:   --mode scorecard --out FILE.json --games N [--a AGENT] [--b SMART] [--concurrency C]
 *                      (where the points go: Tr, forests, cards, resources, milestones, awards per side)
 * bench:   --mode bench --out FILE.json [--games N] [--types A,B|all] [--captures-per-type 2] [--max-captures 400]
 *                      [--truncate-decisions N] [--rollouts-per-capture 1] [--scales 1,2,4,8] [--max-seconds S]
 *                      [--hash-policy false|true] [--synthetic-model false|true]
 * </pre>
 * {@code --model} is one exported folder (legacy / single decision). {@code --models} is a directory of such folders
 * (one per decision type), as written by {@code ml/train_all.py}.
 * Exit codes: 0 completed, 3 stopped on request (stop file / time limit), 4 too many failed games, 5 disk almost full (stopped by itself),
 * 6 out of memory (restart me), 2 bad arguments, 1 crash.
 * Everything unexpected is written to stderr with the stack trace (the pipeline keeps it in the stage log).
 */
public final class SelfPlayMain {
    private SelfPlayMain() {
    }

    public static void main(String[] args) {
        System.setProperty(FatalErrors.PROPERTY, "true");
        /**
         * Every {@code -Dares.*} property, one line each, before anything runs.
         * <p>
         * Why (owner's rule, 26/11): a number without its configuration is not a measurement. The 25/11 rows recorded
         * "51.1% and 51.6% vs NETWORK" and neither reproduces on the very commit that wrote them (re-measured 26/11:
         * 42.9% on 7fad786, 45.8% on the current build, three bundles within 46-47), and the commands were never stored,
         * so the difference could not be attributed. With this line in the log, every result carries the exact flags that
         * produced it.
         */
        System.getProperties().stringPropertyNames().stream()
                .filter(name -> name.startsWith("ares."))
                .sorted()
                .forEach(name -> System.out.println("[CONFIG] " + name + "=" + System.getProperty(name)));
        System.out.println("[CONFIG] args=" + String.join(" ", args));
        Thread.setDefaultUncaughtExceptionHandler((thread, throwable) -> {
            FatalErrors.haltIfOutOfMemory(throwable);
            System.err.println("UNCAUGHT in thread " + thread.getName());
            throwable.printStackTrace();
        });
        int code;
        try {
            code = run(args);
        } catch (IllegalArgumentException e) {
            FatalErrors.haltIfOutOfMemory(e);
            System.err.println("BAD ARGUMENTS: " + e.getMessage());
            code = 2;
        } catch (Throwable t) {
            FatalErrors.haltIfOutOfMemory(t);
            System.err.println("SELF-PLAY CRASHED: " + t);
            t.printStackTrace();
            code = 1;
        }
        System.out.flush();
        System.err.flush();
        System.exit(code);
    }

    static int run(String[] args) throws Exception {
        Map<String, String> arguments = parse(args);
        String mode = arguments.getOrDefault("mode", "play");
        if (mode.equals("names")) {  // no game and no Spring context needed
            List<String> names = com.terraforming.ares.services.agent.PickPhaseDecisions.featureNames();
            Path file = Path.of(required(arguments, "out"));
            if (file.getParent() != null) {
                Files.createDirectories(file.getParent());
            }
            new ObjectMapper().writeValue(file.toFile(), names);
            System.out.println("[NAMES] " + names.size() + " feature names written to " + file);
            return 0;
        }
        if (mode.equals("layouthash")) {  // the observation hash of the ACTIVE layout: packs key on it, models must carry it
            Path file = Path.of(required(arguments, "out"));
            if (file.getParent() != null) {
                Files.createDirectories(file.getParent());
            }
            String layout = com.terraforming.ares.services.agent.ObservationBuilder.LAYOUT;
            int candidate = layout.indexOf("; candidate=");
            String base = candidate >= 0 ? layout.substring(0, candidate) : layout;
            String hash;
            try {
                byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
                        .digest(base.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                StringBuilder sb = new StringBuilder();
                for (int i = 0; i < 8; i++) {
                    sb.append(String.format("%02x", digest[i]));
                }
                hash = sb.toString();
            } catch (java.security.NoSuchAlgorithmException e) {
                throw new IllegalStateException(e);
            }
            new ObjectMapper().writeValue(file.toFile(), java.util.Map.of("layout", layout, "observationHash", hash));
            System.out.println("[LAYOUTHASH] " + hash + " (width " + com.terraforming.ares.services.agent.ObservationBuilder.size()
                    + ")");
            return 0;
        }
        if (mode.equals("rawnames")) {  // the RAW V2 block's names, before the mask: what ml/mask_from_names.py reads
            Path file = Path.of(required(arguments, "out"));
            if (file.getParent() != null) {
                Files.createDirectories(file.getParent());
            }
            java.util.List<String> raw = new java.util.ArrayList<>(
                    com.terraforming.ares.services.ai.advanced.CompleteTableEncoder.getAllFeatureNames());
            raw.addAll(com.terraforming.ares.services.ai.advanced.CompleteHandEncoder.getAllFeatureNames());
            new ObjectMapper().writeValue(file.toFile(), raw);
            System.out.println("[RAWNAMES] " + raw.size() + " raw feature names written to " + file);
            return 0;
        }
        if (mode.equals("scales")) {  // name + divisor per observation value: tooling can report real units
            Path file = Path.of(required(arguments, "out"));
            if (file.getParent() != null) {
                Files.createDirectories(file.getParent());
            }
            java.util.Map<String, Object> payload = new java.util.LinkedHashMap<>();
            payload.put("names", com.terraforming.ares.services.agent.ObservationBuilder.names());
            float[] scales = com.terraforming.ares.services.agent.ObservationBuilder.scales();
            java.util.List<Float> boxes = new java.util.ArrayList<>(scales.length);
            for (float scale : scales) {
                boxes.add(scale);
            }
            payload.put("scales", boxes);
            new ObjectMapper().writeValue(file.toFile(), payload);
            System.out.println("[SCALES] " + scales.length + " values -> " + file);
            return 0;
        }
        if (mode.equals("schemas")) {  // the encoder's schema hash per decision type: what a converted model must carry
            Path file = Path.of(required(arguments, "out"));
            if (file.getParent() != null) {
                Files.createDirectories(file.getParent());
            }
            new ObjectMapper().writeValue(file.toFile(),
                    com.terraforming.ares.services.agent.NeuralPolicy.schemaDetails());
            System.out.println("[SCHEMAS] written to " + file);
            return 0;
        }
        if (mode.equals("decprofile")) {
            validateDecprofileArgs(arguments);
        }
        if (mode.equals("bluestopprevalence")) {
            validateBlueStopPrevalenceArgs(arguments);
        }
        if (mode.equals("bluestop")) {
            validateBlueStopCollectArgs(arguments);
        }
        if (mode.equals("bluestopoutcome")) {
            validateBlueStopOutcomeArgs(arguments);
        }
        if (mode.equals("bluestopoutcome2")) {
            validateBlueStopStratifiedOutcomeArgs(arguments);
        }
        if (mode.equals("bluestopcomparator")) {
            validateBlueStopComparatorArgs(arguments);
        }
        if (mode.equals("bluestoproundlabel")) {
            validateBlueStopRoundLabelArgs(arguments);
        }
        if (mode.equals("selllast")) {
            validateSellLastArgs(arguments);
        }
        // the agent model is read by NeuralPolicy when the context starts
        if (arguments.containsKey("models")) {
            System.setProperty("ares.agent.models", arguments.get("models"));
            System.setProperty("ares.agent.temperature", arguments.getOrDefault("temperature", "0"));
        }
        if (arguments.containsKey("model")) {
            System.setProperty("ares.agent.model", arguments.get("model"));
            System.setProperty("ares.agent.temperature", arguments.getOrDefault("temperature", "0"));
        }

        try (ConfigurableApplicationContext context = new SpringApplicationBuilder(TerraformingAresApplication.class)
                .profiles("selfplay")
                .web(WebApplicationType.NONE)
                .properties("spring.autoconfigure.exclude="
                        + "org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration,"
                        + "org.springframework.boot.autoconfigure.orm.jpa.HibernateJpaAutoConfiguration,"
                        + "org.springframework.boot.autoconfigure.data.jpa.JpaRepositoriesAutoConfiguration,"
                        + "org.springframework.boot.autoconfigure.data.rest.RepositoryRestMvcAutoConfiguration",
                        "spring.main.banner-mode=off", "logging.level.root=WARN")
                .run()) {
            switch (mode) {
                case "play":
                    return play(context, arguments);
                case "compare":
                    return compare(context, arguments);
                case "bench":
                    return bench(context, arguments);
                case "audit":
                    return audit(context, arguments);
                case "scorecard":
                    return scorecard(context, arguments);
                case "cards":
                    return cards(context, arguments);
                case "sanity":
                    return sanity(context, arguments);
                case "engineaudit":
                    return engineAudit(context, arguments);
                case "macroaudit":
                    return macroAudit(context, arguments);
                case "rollouttest":
                    return rolloutTest(context, arguments);
                case "relabel":
                    return relabel(context, arguments);
                case "parentstop":
                    return parentstop(context, arguments);
                case "vstop":
                    return vstop(context, arguments);
                case "relabelvgap":
                    return relabelvgap(context, arguments);
                case "decprofile":
                    return decprofile(context, arguments);
                case "bluestopprevalence":
                    return blueStopPrevalence(context, arguments);
                case "bluestop":
                    return blueStopCollect(context, arguments);
                case "bluestopoutcome":
                    return blueStopOutcome(context, arguments);
                case "bluestopoutcome2":
                    return blueStopStratifiedOutcome(context, arguments);
                case "bluestopcomparator":
                    return blueStopComparator(context, arguments);
                case "bluestoproundlabel":
                    return blueStopRoundLabel(context, arguments);
                case "selllast":
                    return sellLast(context, arguments);
                case "relabelq":
                    return relabelQ(context, arguments);
                case "agreement":
                    return agreement(context, arguments);
                case "phasegap":
                    return phaseGap(context, arguments);
                case "phasematrix":
                    return phaseMatrix(context, arguments);
                case "roundplan":
                    return roundPlan(context, arguments);
                case "fullround":
                    return fullRound(context, arguments);
                case "fullroundact":
                    return fullRoundAct(context, arguments);
                case "fullroundout":
                    return fullRoundOut(context, arguments);
                case "phasebelief":
                    return phaseBelief(context, arguments);
                case "hiddenhandoracle":
                    return hiddenHandOracle(context, arguments);
                case "spread":
                    return spread(context, arguments);
                case "valueprobe":
                    return valueProbe(context, arguments);
                case "phasedist":
                    return phaseDist(context, arguments);
                case "cardaudit":
                    return cardAudit(context, arguments);
                case "dumpcandidates":
                    return dumpCandidates(context, arguments);
                default:
                    throw new IllegalArgumentException("unknown --mode " + mode);
            }
        }
    }

    private static int play(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        Path out = Path.of(required(a, "out"));
        int games = Integer.parseInt(required(a, "games"));
        // In-flight games. Every game keeps all its decisions in memory until it ends, so this bounds the heap.
        int threads = Integer.parseInt(a.getOrDefault("threads",
                String.valueOf(Runtime.getRuntime().availableProcessors() * 4)));
        if (games < 1 || threads < 1) {
            throw new IllegalArgumentException("games and threads must be positive");
        }
        SelfPlayRunner.Options options = new SelfPlayRunner.Options(
                out, games, threads,
                matchups(a.getOrDefault("matchups", "AGENT:AGENT:1")),
                Integer.parseInt(a.getOrDefault("games-per-chunk", "500")),
                Long.parseLong(a.getOrDefault("max-seconds", "0")),
                a.containsKey("stop-file") ? Path.of(a.get("stop-file")) : null,
                Double.parseDouble(a.getOrDefault("max-failure-ratio", "0.05")),
                Double.parseDouble(a.getOrDefault("min-free-gb", "0")),
                a.containsKey("count-chunks-from") ? Path.of(a.get("count-chunks-from")) : null,
                // --seed makes a run reproducible game for game (game i draws from Random(seed * 1_000_003 + i)), so two runs
                // with the same seed can be compared PAIRED: the same decks, the same dummy hand, the same scoped playouts.
                Long.parseLong(a.getOrDefault("seed", "0")));

        context.getBean(com.terraforming.ares.services.agent.DecisionLogs.class)
                .setMaxRowsPerGameType(Integer.parseInt(a.getOrDefault("max-rows-per-game-type", "0")));
        SelfPlayRunner.Summary summary = context.getBean(SelfPlayRunner.class).run(options);
        System.out.println("[SELFPLAY] done: " + new ObjectMapper().writeValueAsString(summary));
        return switch (summary.stoppedReason()) {
            case "COMPLETED" -> 0;
            case "TOO_MANY_FAILURES" -> 4;
            case "DISK_LOW" -> 5;
            default -> 3;
        };
    }

    /**
     * Measures the cost and the feasibility of search (see {@link RolloutBench}). A diagnostic mode: it does not write
     * dataset rows and does not change anything the night pipeline reads.
     */
    private static int bench(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        Path out = Path.of(required(a, "out"));
        RolloutBench.Options options = new RolloutBench.Options(
                out,
                Integer.parseInt(a.getOrDefault("games", "50")),
                RolloutBench.parseTypes(a.get("types")),
                Integer.parseInt(a.getOrDefault("captures-per-type", "2")),
                Integer.parseInt(a.getOrDefault("max-captures", "400")),
                Integer.parseInt(a.getOrDefault("truncate-decisions", "0")),
                Integer.parseInt(a.getOrDefault("rollouts-per-capture", "1")),
                RolloutBench.parseScales(a.getOrDefault("scales", "1")),
                Long.parseLong(a.getOrDefault("max-seconds", "0")),
                Boolean.parseBoolean(a.getOrDefault("hash-policy", "false")),
                Boolean.parseBoolean(a.getOrDefault("synthetic-model", "false")));
        context.getBean(RolloutBench.class).run(options);
        return 0;
    }

    /**
     * Sanity check of a value network (see {@link ValueAudit}): perturb one thing in real positions and report whether
     * V moves the way the rules of the game imply. Diagnostic only.
     */
    private static int audit(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        java.util.List<Integer> cards = new java.util.ArrayList<>();
        for (String part : a.getOrDefault("cards", "").split(",")) {
            if (!part.isBlank()) {
                cards.add(Integer.parseInt(part.trim()));
            }
        }
        java.util.List<String> interactionCards = new java.util.ArrayList<>();
        for (String part : a.getOrDefault("interaction-cards", "").split(",")) {
            if (!part.isBlank()) {
                interactionCards.add(part.trim());
            }
        }
        ValueAudit.Options options = new ValueAudit.Options(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("games", "100")),
                Integer.parseInt(a.getOrDefault("captures-per-game", "6")),
                a.getOrDefault("opponent", "SMART"),
                cards,
                interactionCards);
        context.getBean(ValueAudit.class).run(options);
        return 0;
    }

    /**
     * The obvious-move bench: positions where the rules alone say what is better, run through the live decision path.
     * Exit 1 when a scenario fails, so a night can refuse a model that does not even take a free card.
     */
    private static int sanity(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        SanityBench.Report report = context.getBean(SanityBench.class).run(Path.of(required(a, "out")));
        return report.failed() == 0 ? 0 : 1;
    }

    /**
     * Is a rollout a better chooser than the policy? For each captured decision the position is replayed once per
     * candidate and once with the policy's own choice; the paired difference says whether planning can improve the player.
     */
    private static int rolloutTest(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        RolloutImprovement.Report report = context.getBean(RolloutImprovement.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("games", "24")),
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "BUILD_CARD")));
        return report.positions() == 0 ? 1 : 0;
    }

    private static int relabel(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        com.terraforming.ares.services.agent.DecisionType type =
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "BUILD_CARD"));
        Integer target = RelabelGreedy.labelStopId(type);
        int effectiveForce;
        if (target != null) {
            if (!a.containsKey("forceId")) {
                throw new IllegalArgumentException("supported label type " + type
                        + " requires explicit --forceId=" + target);
            }
            int forceId = Integer.parseInt(a.get("forceId"));
            if (forceId != target) {
                throw new IllegalArgumentException("supported label type " + type + " requires --forceId="
                        + target + ", got " + forceId);
            }
            if (a.containsKey("forcePhase") && Integer.parseInt(a.get("forcePhase")) != 0) {
                throw new IllegalArgumentException("legacy --forcePhase is not allowed for label type " + type);
            }
            effectiveForce = target;
        } else {
            int forceId = Integer.parseInt(a.getOrDefault("forceId", "0"));
            int forcePhase = Integer.parseInt(a.getOrDefault("forcePhase", "0"));
            if (forceId > 0 && forcePhase > 0 && forceId != forcePhase) {
                throw new IllegalArgumentException("--forceId=" + forceId + " and legacy --forcePhase=" + forcePhase
                        + " disagree; pass one forced id");
            }
            effectiveForce = forceId > 0 ? forceId : forcePhase;
        }
        long seed0 = Long.parseLong(a.getOrDefault("seed0", "0"));
        int minTurn = Integer.parseInt(a.getOrDefault("minTurn", "0"));
        int maxTurn = Integer.parseInt(a.getOrDefault("maxTurn", "0"));
        RelabelGreedy.Report report = context.getBean(RelabelGreedy.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("positions", "2000")),
                type,
                Double.parseDouble(a.getOrDefault("rate", "1.0")),
                Integer.parseInt(a.getOrDefault("worlds", "2")),
                Integer.parseInt(a.getOrDefault("threads", "8")),
                effectiveForce,
                a.getOrDefault("require", "any"),
                seed0, minTurn, maxTurn);
        return report.positions() == 0 ? 1 : 0;
    }

    private static int parentstop(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        int games = Integer.parseInt(a.getOrDefault("games", "500"));
        int threads = Integer.parseInt(a.getOrDefault("threads", "14"));
        long seed = Long.parseLong(a.getOrDefault("seed", "42000"));
        context.getBean(ParentStopPrevalence.class).run(Path.of(required(a, "out")), games, threads, seed);
        return 0;
    }

    private static int vstop(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        java.util.Set<String> allowed = java.util.Set.of("mode", "out", "games", "threads", "seed");
        for (String key : a.keySet()) {
            if (!allowed.contains(key)) {
                throw new IllegalArgumentException("vstop: unknown argument --" + key);
            }
        }
        for (String key : java.util.List.of("out", "games", "threads", "seed")) {
            if (!a.containsKey(key)) {
                throw new IllegalArgumentException("vstop: missing required --" + key);
            }
        }
        String out = a.get("out");
        if (out == null || out.isBlank()) {
            throw new IllegalArgumentException("vstop: --out must be non-empty");
        }
        int games = Integer.parseInt(a.get("games"));
        int threads = Integer.parseInt(a.get("threads"));
        long seed = Long.parseLong(a.get("seed"));
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("vstop: games/threads must be positive, got " + games + "/" + threads);
        }
        context.getBean(VStopLabelCollector.class).run(Path.of(out), games, threads, seed);
        return 0;
    }

    private static int relabelvgap(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        java.util.Set<String> allowed = java.util.Set.of("mode", "out", "type", "forceId", "rate", "positions",
                "threads", "minTurn", "maxTurn", "seed0", "require");
        for (String key : a.keySet()) {
            if (!allowed.contains(key)) {
                throw new IllegalArgumentException("relabelvgap: unknown argument --" + key);
            }
        }
        for (String key : java.util.List.of("out", "type", "forceId", "rate", "positions", "threads",
                "minTurn", "maxTurn", "seed0", "require")) {
            if (!a.containsKey(key)) {
                throw new IllegalArgumentException("relabelvgap: missing required --" + key);
            }
        }
        if (!"STANDARD_ACTION".equals(a.get("type"))) {
            throw new IllegalArgumentException("relabelvgap locks --type STANDARD_ACTION");
        }
        if (Integer.parseInt(a.get("forceId")) != 0) {
            throw new IllegalArgumentException("relabelvgap locks --forceId 0");
        }
        if (Double.parseDouble(a.get("rate")) != 1.0) {
            throw new IllegalArgumentException("relabelvgap locks --rate 1.0");
        }
        if (!"any".equals(a.get("require"))) {
            throw new IllegalArgumentException("relabelvgap locks --require any");
        }
        int positions = Integer.parseInt(a.get("positions"));
        int threads = Integer.parseInt(a.get("threads"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        long seed0 = Long.parseLong(a.get("seed0"));
        String out = a.get("out");
        if (out == null || out.isBlank()) {
            throw new IllegalArgumentException("relabelvgap: --out must be non-empty");
        }
        Path outPath = Path.of(out);
        if (Files.exists(outPath)) {
            throw new IllegalArgumentException("relabelvgap: output exists (refusing overwrite): " + outPath);
        }
        if (positions <= 0 || threads <= 0) {
            throw new IllegalArgumentException("relabelvgap: positions/threads must be positive");
        }
        if (minTurn < 0 || maxTurn < 0 || (minTurn == 0) != (maxTurn == 0)
                || (maxTurn > 0 && maxTurn < minTurn)) {
            throw new IllegalArgumentException("relabelvgap: invalid minTurn/maxTurn");
        }
        RelabelVgapDiagnostic.Counters counters = context.getBean(RelabelVgapDiagnostic.class)
                .run(outPath, positions, threads, seed0, minTurn, maxTurn);
        return counters.rowsWritten == 0 ? 1 : 0;
    }

    private static void validateDecprofileArgs(Map<String, String> a) {
        java.util.Set<String> allowed = java.util.Set.of("mode", "out", "games", "threads", "seed");
        for (String key : a.keySet()) {
            if (!allowed.contains(key)) {
                throw new IllegalArgumentException("decprofile: unknown argument --" + key);
            }
        }
        for (String key : java.util.List.of("out", "games", "threads", "seed")) {
            if (!a.containsKey(key)) {
                throw new IllegalArgumentException("decprofile: missing required --" + key);
            }
        }
        String out = a.get("out");
        if (out == null || out.isBlank()) {
            throw new IllegalArgumentException("decprofile: --out must be non-empty");
        }
        Path outPath = Path.of(out);
        if (Files.exists(outPath)) {
            throw new IllegalArgumentException("decprofile: output exists (refusing overwrite): " + outPath);
        }
        int games = Integer.parseInt(a.get("games"));
        int threads = Integer.parseInt(a.get("threads"));
        Long.parseLong(a.get("seed"));
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("decprofile: games/threads must be positive");
        }
    }

    private static int decprofile(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        validateDecprofileArgs(a);
        context.getBean(DecisionProfileDiagnostic.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("games")), Integer.parseInt(a.get("threads")), Long.parseLong(a.get("seed")));
        return 0;
    }

    private static void requireNewModeArgs(String name, Map<String, String> a, List<String> required) {
        java.util.Set<String> allowed = java.util.Set.copyOf(required);
        for (String key : a.keySet()) {
            if (!allowed.contains(key)) {
                throw new IllegalArgumentException(name + ": unknown argument --" + key);
            }
        }
        for (String key : required) {
            if (!a.containsKey(key)) {
                throw new IllegalArgumentException(name + ": missing required --" + key);
            }
        }
        String out = a.get("out");
        if (out == null || out.isBlank()) {
            throw new IllegalArgumentException(name + ": --out must be non-empty");
        }
        Path outPath = Path.of(out);
        if (Files.exists(outPath)) {
            throw new IllegalArgumentException(name + ": output exists (refusing overwrite): " + outPath);
        }
    }

    private static void validateBlueStopPrevalenceArgs(Map<String, String> a) {
        requireNewModeArgs("bluestopprevalence", a, List.of("mode", "out", "games", "threads", "seed"));
        int games = Integer.parseInt(a.get("games"));
        int threads = Integer.parseInt(a.get("threads"));
        long seed = Long.parseLong(a.get("seed"));
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopprevalence: games/threads must be positive");
        }
        if (seed <= 0) {
            throw new IllegalArgumentException("bluestopprevalence: seed must be positive");
        }
    }

    private static void validateBlueStopCollectArgs(Map<String, String> a) {
        requireNewModeArgs("bluestop", a, List.of("mode", "out", "games", "threads", "seed"));
        int games = Integer.parseInt(a.get("games"));
        int threads = Integer.parseInt(a.get("threads"));
        long seed = Long.parseLong(a.get("seed"));
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestop: games/threads must be positive");
        }
        if (seed <= 0) {
            throw new IllegalArgumentException("bluestop: seed must be positive");
        }
    }

    private static void validateBlueStopOutcomeArgs(Map<String, String> a) {
        requireNewModeArgs("bluestopoutcome", a, List.of("mode", "out", "positions", "worlds", "seed0",
                "minTurn", "maxTurn", "threads"));
        int positions = Integer.parseInt(a.get("positions"));
        int worlds = Integer.parseInt(a.get("worlds"));
        long seed0 = Long.parseLong(a.get("seed0"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        int threads = Integer.parseInt(a.get("threads"));
        if (positions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopoutcome: positions/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("bluestopoutcome: seed0 must be positive");
        }
        if (minTurn < 0 || maxTurn < 0 || (maxTurn > 0 && maxTurn < minTurn)) {
            throw new IllegalArgumentException("bluestopoutcome: invalid minTurn/maxTurn");
        }
    }

    private static int blueStopPrevalence(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopPrevalenceArgs(a);
        context.getBean(BlueStopPrevalence.class).run(Path.of(a.get("out")), Integer.parseInt(a.get("games")),
                Integer.parseInt(a.get("threads")), Long.parseLong(a.get("seed")));
        return 0;
    }

    private static int blueStopCollect(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopCollectArgs(a);
        context.getBean(BlueStopLabelCollector.class).run(Path.of(a.get("out")), Integer.parseInt(a.get("games")),
                Integer.parseInt(a.get("threads")), Long.parseLong(a.get("seed")));
        return 0;
    }

    private static void validateBlueStopStratifiedOutcomeArgs(Map<String, String> a) {
        List<String> required = List.of("mode", "out", "stopPositions", "actPositions", "worlds", "seed0",
                "minTurn", "maxTurn", "threads");
        requireNewModeArgs("bluestopoutcome2", a, required);
        for (String key : required) {
            String value = a.get(key);
            if (value == null || value.trim().isEmpty()) {
                throw new IllegalArgumentException("bluestopoutcome2: empty argument --" + key);
            }
        }
        int stopPositions = Integer.parseInt(a.get("stopPositions"));
        int actPositions = Integer.parseInt(a.get("actPositions"));
        int worlds = Integer.parseInt(a.get("worlds"));
        long seed0 = Long.parseLong(a.get("seed0"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        int threads = Integer.parseInt(a.get("threads"));
        if (stopPositions <= 0 || actPositions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopoutcome2: sizes/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("bluestopoutcome2: seed0 must be positive");
        }
        if (minTurn != 1 || maxTurn != 20) {
            throw new IllegalArgumentException("bluestopoutcome2: locked minTurn=1 maxTurn=20, got "
                    + minTurn + "/" + maxTurn);
        }
        Path out = Path.of(a.get("out"));
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestopoutcome2: output exists (refusing overwrite): " + out);
        }
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("bluestopoutcome2: tmp output exists (refusing overwrite): " + tmp);
        }
    }

    private static int blueStopStratifiedOutcome(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopStratifiedOutcomeArgs(a);
        context.getBean(BlueStopStratifiedOutcome.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("stopPositions")), Integer.parseInt(a.get("actPositions")),
                Integer.parseInt(a.get("worlds")), Long.parseLong(a.get("seed0")),
                Integer.parseInt(a.get("minTurn")), Integer.parseInt(a.get("maxTurn")),
                Integer.parseInt(a.get("threads")));
        return 0;
    }

    private static void validateBlueStopComparatorArgs(Map<String, String> a) {
        List<String> required = List.of("mode", "out", "stopPositions", "actPositions", "worlds", "seed0",
                "minTurn", "maxTurn", "threads");
        requireNewModeArgs("bluestopcomparator", a, required);
        for (String key : required) {
            String value = a.get(key);
            if (value == null || value.trim().isEmpty()) {
                throw new IllegalArgumentException("bluestopcomparator: empty argument --" + key);
            }
        }
        int stopPositions = Integer.parseInt(a.get("stopPositions"));
        int actPositions = Integer.parseInt(a.get("actPositions"));
        int worlds = Integer.parseInt(a.get("worlds"));
        long seed0 = Long.parseLong(a.get("seed0"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        int threads = Integer.parseInt(a.get("threads"));
        if (stopPositions <= 0 || actPositions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestopcomparator: sizes/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("bluestopcomparator: seed0 must be positive");
        }
        if (minTurn != 1 || maxTurn != 20) {
            throw new IllegalArgumentException("bluestopcomparator: locked minTurn=1 maxTurn=20, got "
                    + minTurn + "/" + maxTurn);
        }
        Path out = Path.of(a.get("out"));
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestopcomparator: output exists (refusing overwrite): " + out);
        }
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("bluestopcomparator: tmp output exists (refusing overwrite): " + tmp);
        }
    }

    private static int blueStopComparator(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopComparatorArgs(a);
        context.getBean(BlueStopComparatorDiagnostic.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("stopPositions")), Integer.parseInt(a.get("actPositions")),
                Integer.parseInt(a.get("worlds")), Long.parseLong(a.get("seed0")),
                Integer.parseInt(a.get("minTurn")), Integer.parseInt(a.get("maxTurn")),
                Integer.parseInt(a.get("threads")));
        return 0;
    }

    private static int blueStopRoundLabel(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopRoundLabelArgs(a);
        context.getBean(BlueStopRoundLabelDiagnostic.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("stopPositions")), Integer.parseInt(a.get("actPositions")),
                Integer.parseInt(a.get("worlds")), Long.parseLong(a.get("seed0")),
                Integer.parseInt(a.get("minTurn")), Integer.parseInt(a.get("maxTurn")),
                Integer.parseInt(a.get("threads")));
        return 0;
    }

    private static void validateBlueStopRoundLabelArgs(Map<String, String> a) {
        List<String> required = List.of("mode", "out", "stopPositions", "actPositions", "worlds", "seed0",
                "minTurn", "maxTurn", "threads");
        requireNewModeArgs("bluestoproundlabel", a, required);
        for (String key : required) {
            String value = a.get(key);
            if (value == null || value.trim().isEmpty()) {
                throw new IllegalArgumentException("bluestoproundlabel: empty argument --" + key);
            }
        }
        int stopPositions = Integer.parseInt(a.get("stopPositions"));
        int actPositions = Integer.parseInt(a.get("actPositions"));
        int worlds = Integer.parseInt(a.get("worlds"));
        long seed0 = Long.parseLong(a.get("seed0"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        int threads = Integer.parseInt(a.get("threads"));
        if (stopPositions <= 0 || actPositions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("bluestoproundlabel: sizes/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("bluestoproundlabel: seed0 must be positive");
        }
        if (minTurn != 1 || maxTurn != 20) {
            throw new IllegalArgumentException("bluestoproundlabel: locked minTurn=1 maxTurn=20, got "
                    + minTurn + "/" + maxTurn);
        }
        Path out = Path.of(a.get("out"));
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(out)) {
            throw new IllegalArgumentException("bluestoproundlabel: output exists (refusing overwrite): " + out);
        }
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("bluestoproundlabel: tmp output exists (refusing overwrite): " + tmp);
        }
    }

    private static void validateSellLastArgs(Map<String, String> a) {
        List<String> required = List.of("mode", "out", "positions", "worlds", "seed0", "minTurn", "maxTurn",
                "threads");
        java.util.Set<String> allowed = new java.util.HashSet<>(required);
        allowed.add("altChoice");
        for (String key : a.keySet()) {
            if (!allowed.contains(key)) {
                throw new IllegalArgumentException("selllast: unknown argument --" + key);
            }
        }
        for (String key : required) {
            if (!a.containsKey(key)) {
                throw new IllegalArgumentException("selllast: missing required --" + key);
            }
            String value = a.get(key);
            if (value == null || value.trim().isEmpty()) {
                throw new IllegalArgumentException("selllast: empty argument --" + key);
            }
        }
        String altChoice = a.getOrDefault("altChoice", "second");
        if (!"second".equals(altChoice) && !"worst".equals(altChoice) && !"median".equals(altChoice)) {
            throw new IllegalArgumentException(
                    "selllast: --altChoice must be second, worst or median, got " + altChoice);
        }
        int positions = Integer.parseInt(a.get("positions"));
        int worlds = Integer.parseInt(a.get("worlds"));
        long seed0 = Long.parseLong(a.get("seed0"));
        int minTurn = Integer.parseInt(a.get("minTurn"));
        int maxTurn = Integer.parseInt(a.get("maxTurn"));
        int threads = Integer.parseInt(a.get("threads"));
        if (positions <= 0 || worlds <= 0 || threads <= 0) {
            throw new IllegalArgumentException("selllast: positions/worlds/threads must be positive");
        }
        if (seed0 <= 0) {
            throw new IllegalArgumentException("selllast: seed0 must be positive");
        }
        if (minTurn < 0 || maxTurn < minTurn) {
            throw new IllegalArgumentException("selllast: invalid minTurn/maxTurn " + minTurn + "/" + maxTurn);
        }
        Path out = Path.of(a.get("out"));
        Path tmp = out.resolveSibling(out.getFileName() + ".tmp");
        if (Files.exists(out)) {
            throw new IllegalArgumentException("selllast: output exists (refusing overwrite): " + out);
        }
        if (Files.exists(tmp)) {
            throw new IllegalArgumentException("selllast: tmp output exists (refusing overwrite): " + tmp);
        }
    }

    private static int sellLast(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        validateSellLastArgs(a);
        context.getBean(SellLastRoundDiagnostic.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("positions")), Integer.parseInt(a.get("worlds")),
                Long.parseLong(a.get("seed0")), Integer.parseInt(a.get("minTurn")),
                Integer.parseInt(a.get("maxTurn")), Integer.parseInt(a.get("threads")),
                a.getOrDefault("altChoice", "second"));
        return 0;
    }

    private static int blueStopOutcome(ConfigurableApplicationContext context, Map<String, String> a)
            throws Exception {
        validateBlueStopOutcomeArgs(a);
        context.getBean(BlueStopOutcomeDiagnostic.class).run(Path.of(a.get("out")),
                Integer.parseInt(a.get("positions")), Integer.parseInt(a.get("worlds")),
                Long.parseLong(a.get("seed0")), Integer.parseInt(a.get("minTurn")),
                Integer.parseInt(a.get("maxTurn")), Integer.parseInt(a.get("threads")));
        return 0;
    }

    private static int relabelQ(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        RelabelQ.Report report = context.getBean(RelabelQ.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("positions", "500")),
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "BUILD_CARD")),
                Integer.parseInt(a.getOrDefault("candidates", "4")),
                Integer.parseInt(a.getOrDefault("worlds", "2")),
                Integer.parseInt(a.getOrDefault("threads", "1")),
                Integer.parseInt(a.getOrDefault("maxTurns", "0")));
        return report.rows() == 0 ? 1 : 0;
    }

    private static int agreement(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        ChoiceAgreement.Report report = context.getBean(ChoiceAgreement.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("decisions", "500")),
                Integer.parseInt(a.getOrDefault("games", "200")),
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "BUILD_CARD")),
                Boolean.parseBoolean(a.getOrDefault("flatTree", "false")),
                context.getBean(com.terraforming.ares.services.agent.AgentDecisionService.class));
        System.out.println("[AGREEMENT] " + new ObjectMapper().writeValueAsString(report));
        return report.captured() == 0 ? 1 : 0;
    }

    /** Decision-level falsifier: does the flat PUCT pick a better phase than the 1-ply in the same fresh worlds? */
    private static int valueProbe(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        String[] cards = a.getOrDefault("cards", "6,4").split(",");
        ValueProbe.Report report = context.getBean(ValueProbe.class).run(
                Path.of(required(a, "out")),
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "PICK_PHASE")),
                Integer.parseInt(a.getOrDefault("states", "300")),
                Integer.parseInt(cards[0].trim()),
                Integer.parseInt(cards[1].trim()),
                required(a, "probeModel"),
                Integer.parseInt(a.getOrDefault("games", "300")),
                Integer.parseInt(a.getOrDefault("perGame", "1")));
        System.out.println("[VALUEPROBE] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int spread(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        SpreadProbe.Report report = context.getBean(SpreadProbe.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "200")),
                com.terraforming.ares.services.agent.DecisionType.valueOf(a.getOrDefault("type", "DRAFT_CARDS")),
                Integer.parseInt(a.getOrDefault("games", "200")));
        System.out.println("[SPREAD] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int phaseGap(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        PhaseGap.Report report = context.getBean(PhaseGap.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "200")),
                Integer.parseInt(a.getOrDefault("worlds", "4")),
                Integer.parseInt(a.getOrDefault("games", "200")),
                Integer.parseInt(a.getOrDefault("perGame", "5")));
        System.out.println("[PHASEGAP] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int phaseMatrix(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        PhaseMatrixProbe.Report report = context.getBean(PhaseMatrixProbe.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "20")),
                Integer.parseInt(a.getOrDefault("games", "40")),
                Integer.parseInt(a.getOrDefault("perGame", "2")),
                "round".equalsIgnoreCase(a.getOrDefault("payoff", "setup")));
        System.out.println("[PHASEMATRIX] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int roundPlan(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        RoundPlanProbe.Report report = context.getBean(RoundPlanProbe.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "24")),
                Integer.parseInt(a.getOrDefault("games", "24")),
                Integer.parseInt(a.getOrDefault("perGame", "2")));
        System.out.println("[ROUNDPLAN] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int fullRound(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        FullRoundPlanProbe.Report report = context.getBean(FullRoundPlanProbe.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "12")),
                Integer.parseInt(a.getOrDefault("games", "12")),
                Integer.parseInt(a.getOrDefault("perGame", "4")));
        System.out.println("[FULLROUND] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int fullRoundAct(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        FullRoundPlanProbe.ActReport report = context.getBean(FullRoundPlanProbe.class).runActionDecisions(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "12")),
                Integer.parseInt(a.getOrDefault("games", "12")),
                Integer.parseInt(a.getOrDefault("perGame", "1")));
        return report.decisions() == 0 ? 1 : 0;
    }

    private static int fullRoundOut(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        FullRoundPlanProbe.OutReport report = context.getBean(FullRoundPlanProbe.class).runOutcomeCheck(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "12")),
                Integer.parseInt(a.getOrDefault("games", "12")),
                Integer.parseInt(a.getOrDefault("perGame", "2")),
                Integer.parseInt(a.getOrDefault("worlds", "2")));
        return report.decisions() == 0 ? 1 : 0;
    }

    private static int phaseBelief(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        com.terraforming.ares.services.agent.DecisionType onlyType;
        try {
            onlyType = com.terraforming.ares.services.agent.DecisionType.valueOf(
                    a.getOrDefault("type", "PICK_PHASE").trim().toUpperCase(java.util.Locale.ROOT));
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException("unknown --type for phasebelief: " + a.getOrDefault("type", ""), error);
        }
        PhaseBeliefProbe.Report report = context.getBean(PhaseBeliefProbe.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("states", "40")),
                Integer.parseInt(a.getOrDefault("games", "5")),
                Integer.parseInt(a.getOrDefault("perGame", "20")),
                Integer.parseInt(a.getOrDefault("shuffles", "4")),
                onlyType);
        System.out.println("[PHASEBELIEF] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    /**
     * Causal test of the engine plan: the same position played twice (same deck, same opponent), once plainly and once with
     * a macro that presses every blue action for a few turns. The paired difference is the effect of committing to the
     * engine - the evidence a critic or a policy can be taught from, without a teacher.
     */
    private static int hiddenHandOracle(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        com.terraforming.ares.services.agent.DecisionType onlyType;
        try {
            onlyType = com.terraforming.ares.services.agent.DecisionType.valueOf(
                    a.getOrDefault("type", "PICK_PHASE").trim().toUpperCase(java.util.Locale.ROOT));
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException("unknown --type for hiddenhandoracle: " + a.getOrDefault("type", ""), error);
        }
        HiddenHandOracleProbe.Report report = context.getBean(HiddenHandOracleProbe.class).run(
                Path.of(required(a, "out")),
                onlyType,
                Integer.parseInt(a.getOrDefault("states", "100")),
                Integer.parseInt(a.getOrDefault("games", "10")),
                Integer.parseInt(a.getOrDefault("perGame", "20")));
        System.out.println("[HIDDENHAND] " + new ObjectMapper().writeValueAsString(report));
        return report.states() == 0 ? 1 : 0;
    }

    private static int macroAudit(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        MacroAudit.Report report = context.getBean(MacroAudit.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("games", "24")),
                Integer.parseInt(a.getOrDefault("turns", "8")),
                a.getOrDefault("macro", "all"));
        return report.positions() == 0 ? 1 : 0;
    }

    /**
     * Does the critic price a blue engine? V of a real position, then with several activatable blue action cards on the
     * table, then after pressing them. Diagnostic: it says whether a search could ever prefer an engine.
     */
    private static int engineAudit(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        EngineAudit.Report report = context.getBean(EngineAudit.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(a.getOrDefault("games", "12")),
                a.getOrDefault("value-model", "D:/ares/runs/value/v_r15_outcome"),
                Integer.parseInt(a.getOrDefault("cards", "4")));
        return report.positions() == 0 ? 1 : 0;
    }

    /** Which project card class belongs to which expansion: the audit uses it to classify dead observation bits. */
    private static int cards(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        Path file = Path.of(required(a, "out"));
        if (file.getParent() != null) {
            Files.createDirectories(file.getParent());
        }
        java.util.Map<String, java.util.List<String>> byExpansion = new java.util.LinkedHashMap<>();
        var projects = context.getBean(com.terraforming.ares.services.CardFactory.class).createAllProjects();
        for (var expansion : com.terraforming.ares.model.Expansion.values()) {
            var cards = projects.get(expansion);
            if (cards == null) {
                continue;
            }
            java.util.List<String> names = new java.util.ArrayList<>();
            for (var card : cards.values()) {
                names.add(card.getClass().getSimpleName());
            }
            java.util.Collections.sort(names);
            byExpansion.put(expansion.name(), names);
        }
        new ObjectMapper().writeValue(file.toFile(), byExpansion);
        // id -> name as well: the corpus stores card IDS, so "does the agent ever build Fish / StandardTechnology" cannot be
        // answered without this map (owner's question, 19/11). The names list above is sorted, which drops the ids.
        java.util.Map<Integer, String> byId = new java.util.TreeMap<>();
        for (var expansion : com.terraforming.ares.model.Expansion.values()) {
            var cards = projects.get(expansion);
            if (cards == null) {
                continue;
            }
            for (var entry : cards.entrySet()) {
                byId.put(entry.getKey(), entry.getValue().getClass().getSimpleName());
            }
        }
        Path ids = Path.of(file.toString().replaceFirst("\\.json$", "") + ".ids.json");
        new ObjectMapper().writeValue(ids.toFile(), byId);
        System.out.println("[CARDS] " + byExpansion.size() + " expansions -> " + file + " (ids -> " + ids + ")");
        return 0;
    }

    /** Where the points go, per term of the score, for {@code a} and {@code b}. Diagnostic only. */
    private static int phaseDist(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        context.getBean(com.terraforming.ares.selfplay.PhaseDistribution.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(required(a, "games")),
                PlayerDifficulty.valueOf(a.getOrDefault("a", "NETWORK")),
                PlayerDifficulty.valueOf(a.getOrDefault("b", "RANDOM")),
                Integer.parseInt(a.getOrDefault("concurrency", "16")));
        return 0;
    }

    private static int cardAudit(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        context.getBean(com.terraforming.ares.selfplay.CardResourceAudit.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(required(a, "games")),
                PlayerDifficulty.valueOf(a.getOrDefault("a", "NETWORK_V2")),
                PlayerDifficulty.valueOf(a.getOrDefault("b", "NETWORK")),
                Integer.parseInt(a.getOrDefault("concurrency", "16")));
        return 0;
    }

    private static int scorecard(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {        context.getBean(com.terraforming.ares.selfplay.Scorecard.class).run(
                Path.of(required(a, "out")),
                Integer.parseInt(required(a, "games")),
                PlayerDifficulty.valueOf(a.getOrDefault("a", "AGENT")),
                PlayerDifficulty.valueOf(a.getOrDefault("b", "SMART")),
                Integer.parseInt(a.getOrDefault("concurrency", "16")));
        return 0;
    }

    private static int compare(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {        Path out = Path.of(required(a, "out"));
        SimulationCompareController.CompareResult result = context.getBean(SimulationCompareController.class).compare(
                Integer.parseInt(required(a, "games")),
                PlayerDifficulty.valueOf(required(a, "a")),
                PlayerDifficulty.valueOf(required(a, "b")),
                Integer.parseInt(a.getOrDefault("concurrency", "64")));
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        Path tmp = Path.of(out + ".tmp");
        new ObjectMapper().writeValue(tmp.toFile(), result);
        Files.move(tmp, out, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        System.out.println("[COMPARE] " + result);
        return result.failedGames() > Math.max(5, result.games() / 20) ? 4 : 0;
    }

    public static List<SelfPlayRunner.Matchup> matchups(String spec) {
        List<SelfPlayRunner.Matchup> result = new ArrayList<>();
        for (String item : spec.split(",")) {
            String[] parts = item.trim().split(":");
            if (parts.length != 3) {
                throw new IllegalArgumentException("matchup must look like A:B:weight, got '" + item + "'");
            }
            double weight = Double.parseDouble(parts[2]);
            if (!(weight > 0)) {
                throw new IllegalArgumentException("matchup weight must be positive: " + item);
            }
            result.add(new SelfPlayRunner.Matchup(PlayerDifficulty.valueOf(parts[0]), PlayerDifficulty.valueOf(parts[1]), weight));
        }
        return result;
    }

    public static Map<String, String> parse(String[] args) {
        Map<String, String> result = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            if (!args[i].startsWith("--") || i + 1 >= args.length) {
                throw new IllegalArgumentException("expected --name value pairs, got '" + args[i] + "'");
            }
            String key = args[i].substring(2);
            if (key.isEmpty()) {
                throw new IllegalArgumentException("empty argument name '--'");
            }
            if (result.containsKey(key)) {
                throw new IllegalArgumentException("duplicate argument --" + key);
            }
            result.put(key, args[++i]);
        }
        return result;
    }

    /**
     * Dumps the CANDIDATE AFTERSTATE observations of a decision (the vectors the search actually scores), for the risk
     * pre-screen of Review 40: within one decision the common variance cancels, so only the action's own spread can change a
     * ranking, and the pack stores no candidate afterstates. Selfplay tool only; no rule, no deployed path.
     */
    private static int dumpCandidates(ConfigurableApplicationContext context, Map<String, String> a) throws Exception {
        Path out = Path.of(required(a, "out"));
        int games = Integer.parseInt(a.getOrDefault("games", "200"));
        int limit = Integer.parseInt(a.getOrDefault("decisions", "300"));
        java.util.Set<com.terraforming.ares.services.agent.DecisionType> types =
                java.util.EnumSet.noneOf(com.terraforming.ares.services.agent.DecisionType.class);
        for (String name : a.getOrDefault("types", "PICK_PHASE").split(",")) {
            if (!name.isBlank()) {
                types.add(com.terraforming.ares.services.agent.DecisionType.valueOf(name.trim()));
            }
        }
        com.terraforming.ares.services.agent.ObservationBuilder observation =
                context.getBean(com.terraforming.ares.services.agent.ObservationBuilder.class);
        com.terraforming.ares.services.agent.OnePlySearch search =
                context.getBean(com.terraforming.ares.services.agent.OnePlySearch.class);
        com.terraforming.ares.services.agent.AgentDecisionService agent =
                context.getBean(com.terraforming.ares.services.agent.AgentDecisionService.class);
        com.terraforming.ares.services.GameService gameService =
                context.getBean(com.terraforming.ares.services.GameService.class);
        com.terraforming.ares.services.SimulationProcessorService simulation =
                context.getBean(com.terraforming.ares.services.SimulationProcessorService.class);
        if (out.toAbsolutePath().getParent() != null) {
            Files.createDirectories(out.toAbsolutePath().getParent());
        }
        int[] dumped = {0};
        int[] decisionIndex = {0};
        try (java.io.DataOutputStream handle = new java.io.DataOutputStream(
                new java.io.BufferedOutputStream(Files.newOutputStream(out)))) {
            handle.writeInt(0x5249534B);
            handle.writeInt(limit);
            for (int g = 0; g < games && dumped[0] < limit; g++) {
                com.terraforming.ares.mars.MarsGame game = gameService.createNewSimulation(
                        com.terraforming.ares.model.GameParameters.builder()
                                .playerNames(new ArrayList<>(List.of("A", "B")))
                                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                                .mulligan(true)
                                .expansion(com.terraforming.ares.model.Expansion.BASE)
                                .expansion(com.terraforming.ares.model.Expansion.DISCOVERY)
                                .expansion(com.terraforming.ares.model.Expansion.BUFFED_CORPORATION)
                                .dummyHand(true).build());
                com.terraforming.ares.services.agent.DecisionProbe.Hook hook =
                        new com.terraforming.ares.services.agent.DecisionProbe.Hook() {
                            @Override
                            public int beforeChoice(com.terraforming.ares.services.agent.Decision decision,
                                                    com.terraforming.ares.mars.MarsGame current,
                                                    com.terraforming.ares.model.Player player) {
                                if (agent.inSearch() || dumped[0] >= limit || !types.contains(decision.type())) {
                                    return -1;
                                }
                                List<Integer> ids = new ArrayList<>();
                                List<float[]> rows = new ArrayList<>();
                                for (com.terraforming.ares.services.agent.Candidate candidate : decision.candidates()) {
                                    com.terraforming.ares.mars.MarsGame copy =
                                            new com.terraforming.ares.mars.MarsGame(current);
                                    com.terraforming.ares.model.Player me = copy.getPlayerByUuid(player.getUuid());
                                    com.terraforming.ares.services.agent.Determinizer.shuffle(copy, me.getUuid(),
                                            0x9E3779B97F4A7C15L + candidate.id());
                                    try {
                                        if (!search.applyOn(copy, me, candidate.id(), decision.type(), 7L)) {
                                            continue;
                                        }
                                        rows.add(observation.build(copy, me));
                                        ids.add(candidate.id());
                                    } catch (RuntimeException e) {
                                        // an afterstate the engine refuses is not one the search scores either
                                    }
                                }
                                if (ids.size() < 2) {
                                    return -1;
                                }
                                try {
                                    handle.writeInt(decision.type().ordinal());
                                    handle.writeInt(decisionIndex[0]++);
                                    handle.writeInt(ids.size());
                                    for (int i = 0; i < ids.size(); i++) {
                                        handle.writeInt(ids.get(i));
                                        for (float value : rows.get(i)) {
                                            handle.writeFloat(value);
                                        }
                                    }
                                } catch (java.io.IOException e) {
                                    throw new java.io.UncheckedIOException(e);
                                }
                                dumped[0]++;
                                return -1;
                            }

                            @Override
                            public void afterChoice(com.terraforming.ares.services.agent.Decision decision,
                                                    com.terraforming.ares.mars.MarsGame current,
                                                    com.terraforming.ares.model.Player player, int index) {
                            }
                        };
                com.terraforming.ares.services.agent.DecisionProbe.Hook previous =
                        com.terraforming.ares.services.agent.DecisionProbe.set(hook);
                try {
                    simulation.processSimulation(game);
                } finally {
                    com.terraforming.ares.services.agent.DecisionProbe.set(previous);
                }
            }
            System.out.println("[DUMP] " + dumped[0] + " decisions -> " + out);
        }
        return 0;
    }

    private static String required(Map<String, String> arguments, String name) {
        String value = arguments.get(name);
        if (value == null) {
            throw new IllegalArgumentException("missing --" + name);
        }
        return value;
    }
}
