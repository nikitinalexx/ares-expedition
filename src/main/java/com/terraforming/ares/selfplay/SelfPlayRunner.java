package com.terraforming.ares.selfplay;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.AgentPerfStats;
import com.terraforming.ares.services.agent.DecisionLogs;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Plays games and records the decisions of the agents in finished chunk files. Designed to be killed at any moment:
 * only the chunk that is open at that time is lost (it stays a {@code .tmp} file), everything finished is valid.
 * <p>
 * Every problem is written to {@code <out>/errors.log} (and to stderr) together with the stack trace and the game setup,
 * so that the morning log tells what to fix.
 */
@Component
@RequiredArgsConstructor
public class SelfPlayRunner {
    /**
     * @param a      difficulty of the first seat
     * @param b      difficulty of the second seat (seats are swapped randomly every game)
     * @param weight relative frequency
     */
    public record Matchup(PlayerDifficulty a, PlayerDifficulty b, double weight) {
    }

    /**
     * @param threads in-flight games (virtual threads + semaphore), not platform-thread pool size — same idea as
     *                {@code policy_ai} / {@code SimulationCompareController}
     */
    public record Options(Path out, int games, int threads, List<Matchup> matchups, int gamesPerChunk,
                          long maxSeconds, Path stopFile, double maxFailureRatio, double minFreeGb,
                          Path countChunksFrom, long seed) {
        public Options(Path out, int games, int threads, List<Matchup> matchups, int gamesPerChunk,
                       long maxSeconds, Path stopFile, double maxFailureRatio, double minFreeGb) {
            this(out, games, threads, matchups, gamesPerChunk, maxSeconds, stopFile, maxFailureRatio, minFreeGb, null, 0L);
        }

        /** Game i draws every random number from {@code new Random(seed * 1_000_003 + i)}, so two runs with the same seed see
         *  the same decks, the same mulligans and the same scoped playouts - the precondition for a PAIRED comparison. */
        public java.util.Random gameRandom(int index) {
            return seed > 0 ? new java.util.Random(seed * 1_000_003L + index) : null;
        }
    }

    public record Summary(String stoppedReason, int gamesRequested, int gamesPlayed, int gamesFailed, long rows, long chunks,
                          double seconds, int threads, Map<String, Integer> matchups, AgentPerfStats.Snapshot perf,
                          RoundStats rounds) {
        /** Backwards-compatible construction for callers that do not track the length (tests, old tools). */
        public Summary(String stoppedReason, int gamesRequested, int gamesPlayed, int gamesFailed, long rows, long chunks,
                       double seconds, int threads, Map<String, Integer> matchups, AgentPerfStats.Snapshot perf) {
            this(stoppedReason, gamesRequested, gamesPlayed, gamesFailed, rows, chunks, seconds, threads, matchups, perf,
                    new RoundStats(0, 0, 0, 0));
        }
    }

    /**
     * How long the games were, in rounds ({@code MarsGame.getTurns()} at GAME_END).
     * <p>
     * Why it exists (owner's question, 21/11): whether a player wins by ending the game early or by a bigger late game is invisible in a win rate. The
     * length is a property of the MATCHUP (the planet maxes when both players' terraforming adds up), so it belongs in the summary of every run, not in a
     * special experiment.
     */
    public record RoundStats(int min, int max, double mean, int games) {
    }

    /** Thread-safe accumulator for {@link RoundStats}: many games finish in parallel. */
    public static final class RoundAccumulator {
        private final java.util.concurrent.atomic.AtomicInteger min = new java.util.concurrent.atomic.AtomicInteger(Integer.MAX_VALUE);
        private final java.util.concurrent.atomic.AtomicInteger max = new java.util.concurrent.atomic.AtomicInteger(Integer.MIN_VALUE);
        private final java.util.concurrent.atomic.AtomicLong sum = new java.util.concurrent.atomic.AtomicLong();
        private final java.util.concurrent.atomic.AtomicInteger count = new java.util.concurrent.atomic.AtomicInteger();

        public void add(int rounds) {
            min.accumulateAndGet(rounds, Math::min);
            max.accumulateAndGet(rounds, Math::max);
            sum.addAndGet(rounds);
            count.incrementAndGet();
        }

        public RoundStats snapshot() {
            int n = count.get();
            if (n == 0) {
                return new RoundStats(0, 0, 0, 0);
            }
            return new RoundStats(min.get(), max.get(), sum.get() / (double) n, n);
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulationProcessorService;
    private final DecisionLogs decisionLogs;
    private final com.terraforming.ares.services.agent.NetDataWriter netDataWriter;
    /** Per-card realised yield: the label a card critic needs (L615/L616). Written next to the corpus. */
    private final com.terraforming.ares.services.CardService cardService;
    private final com.terraforming.ares.services.WinPointsService winPointsService;

    public Summary run(Options options) throws IOException, InterruptedException {
        Files.createDirectories(options.out());
        deleteStaleTemporaryFiles(options.out());
        // Writer auto-rotates every gamesPerChunk — workers never block on disk rename (policy_ai pattern).
        if (options.countChunksFrom() != null) {
            decisionLogs.startRecordingAfterExisting(options.out(), options.gamesPerChunk(), options.out(), options.countChunksFrom());
        } else {
            decisionLogs.startRecordingAfterExisting(options.out(), options.gamesPerChunk());
        }
        AgentPerfStats.reset();
        CardYieldWriter cardYields = new CardYieldWriter(options.out(), cardService, winPointsService);
        CardYieldWriter.setCurrent(cardYields);
        System.out.println("[SELFPLAY] card yields -> " + cardYields.describe());

        long start = System.nanoTime();
        AtomicInteger played = new AtomicInteger();
        AtomicInteger failed = new AtomicInteger();
        AtomicInteger attempted = new AtomicInteger();
        RoundAccumulator rounds = new RoundAccumulator();
        Map<String, AtomicInteger> perMatchup = new TreeMap<>();
        for (Matchup matchup : options.matchups()) {
            perMatchup.put(label(matchup), new AtomicInteger());
        }
        AtomicLong lastLog = new AtomicLong(System.currentTimeMillis());
        String stoppedReason = "COMPLETED";
        int cpuThreads = Math.max(1, Runtime.getRuntime().availableProcessors());

        System.out.printf(Locale.ROOT, "[SELFPLAY] starting %d games, concurrency=%d virtual, cpus=%d, chunk every %d%n",
                options.games(), options.threads(), cpuThreads, options.gamesPerChunk());
        Semaphore inFlight = new Semaphore(Math.max(1, options.threads()));
        try (ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < options.games(); i++) {
                String reason = stopReason(options, start, failed.get(), attempted.get());
                if (reason != null) {
                    stoppedReason = reason;
                    break;
                }
                inFlight.acquire();
                attempted.incrementAndGet();
                final int gameIndex = i;
                pool.submit(() -> {
                    // Pinned BEFORE any draw of the game (matchup pick, seat swap, decks). No pop: the scope is thread-local and
                    // each task owns a fresh virtual thread, so it dies with the task.
                    java.util.Random pinned = options.gameRandom(gameIndex);
                    if (pinned != null) {
                        com.terraforming.ares.services.ScopedRandom.push(pinned);
                    }
                    Matchup matchup = pick(options.matchups());
                    // THE SEAT IS PINNED ON DEMAND (Review 35, E2): the swap balances seats but it also means that, in an
                    // ASYMMETRIC corpus (seat A = our player, seat B = a past self), the `seat` field no longer identifies
                    // the policy - so `--seat 0` keeps our rows from half the games and the opponent's from the other half,
                    // and a policy distilled on it learns their AVERAGE (train_policy_ce warns exactly this). With
                    // `-Dares.selfplay.noSwap=true` seat 0 is always the matchup's first difficulty, so the filter works.
                    boolean swap = !Boolean.parseBoolean(System.getProperty("ares.selfplay.noSwap", "false"))
                            && ScopedRandom.nextBoolean();
                    PlayerDifficulty first = swap ? matchup.b() : matchup.a();
                    PlayerDifficulty second = swap ? matchup.a() : matchup.b();
                    MarsGame game = null;
                    try {
                        game = gameService.createNewSimulation(GameParameters.builder()
                                .playerNames(new ArrayList<>(List.of("Seat1", "Seat2")))
                                .computers(List.of(first, second))
                                .mulligan(true)
                                .expansion(Expansion.BASE).expansion(Expansion.BUFFED_CORPORATION).expansion(Expansion.DISCOVERY)
                                .dummyHand(true)
                                .build());
                        // L661: the search simulates turns on COPIES; only this object is the game being played, so the yield
                        // instrument's hooks fire on it and nowhere else (a 22-turn game reported 90 "collections" without
                        // this). The key is the DECISION LOG's id, reserved here, so the yields join the decisions game by game.
                        long decisionGameId = decisionLogs.reserveGameId();
                        CardYieldWriter.beginRealGame(game, decisionGameId);
                        simulationProcessorService.processSimulation(game,
                                netDataWriter.enabled() ? netDataWriter::afterStep : null);
                        netDataWriter.finish(game);
                        rounds.add(game.getTurns());
                        cardYields.record(game);
                        // The score breakdown, channel by channel (Review 28): resources on cards is the largest half of the
                        // card-VP gap and appears in no decision row.
                        for (java.util.Map.Entry<String, com.terraforming.ares.model.Player> entry
                                : game.getPlayerUuidToPlayer().entrySet()) {
                            com.terraforming.ares.services.WinPointsService.ScoreBreakdown breakdown =
                                    winPointsService.scoreBreakdown(entry.getValue(), game);
                            cardYields.recordScore(entry.getKey(), String.valueOf(entry.getValue().getDifficulty()),
                                    breakdown.terraformingRating(), breakdown.forests(),
                                    breakdown.cards(), breakdown.resourceCards(), breakdown.milestones(),
                                    breakdown.awards(), breakdown.extra());
                        }
                        decisionLogs.finish(game, decisionGameId);
                        perMatchup.get(label(matchup)).incrementAndGet();
                        played.incrementAndGet();
                    } catch (Throwable t) {
                        FatalErrors.haltIfOutOfMemory(t);
                        failed.incrementAndGet();
                        if (game != null) {
                            decisionLogs.discard(game);
                        }
                        logError(options.out(), "game " + first + " vs " + second + " failed", t);
                    } finally {
                        CardYieldWriter.endRealGame();
                        inFlight.release();
                    }
                    long now = System.currentTimeMillis();
                    long last = lastLog.get();
                    if (now - last >= 15_000 && lastLog.compareAndSet(last, now)) {
                        double seconds = (System.nanoTime() - start) / 1e9;
                        double gamesPerSecond = played.get() / seconds;
                        AgentPerfStats.Snapshot perf = AgentPerfStats.snapshot();
                        System.out.printf(Locale.ROOT,
                                "[SELFPLAY] %d/%d games, %d failed, %d rows, %d chunks | %s%n",
                                played.get(), options.games(), failed.get(), decisionLogs.rowsWritten(), decisionLogs.chunksFinished(),
                                perf.progressLine(seconds, cpuThreads, gamesPerSecond));
                    }
                });
            }
        } finally {
            CardYieldWriter.clearCurrent();
            cardYields.close();
            decisionLogs.stopRecording(); // finishes the last chunk
            netDataWriter.close();
            if (netDataWriter.enabled()) {
                System.out.printf(Locale.ROOT, "[NETDATA] %d post-states seen, %d rows written (dedup keeps %.2f)%n",
                        netDataWriter.steps(), netDataWriter.rows(),
                        netDataWriter.steps() == 0 ? 0.0 : (double) netDataWriter.rows() / netDataWriter.steps());
            }
        }
        if (stoppedReason.equals("COMPLETED") && failed.get() > 0 && failureRatioTooHigh(options, failed.get(), attempted.get())) {
            stoppedReason = "TOO_MANY_FAILURES";
        }

        Map<String, Integer> counts = new TreeMap<>();
        perMatchup.forEach((k, v) -> counts.put(k, v.get()));
        double seconds = (System.nanoTime() - start) / 1e9;
        Summary summary = new Summary(stoppedReason, options.games(), played.get(), failed.get(), decisionLogs.rowsWritten(),
                decisionLogs.chunksFinished(), seconds, options.threads(), counts, AgentPerfStats.snapshot(),
                rounds.snapshot());
        writeSummary(options.out(), summary);
        double gamesPerSecond = summary.gamesPlayed() / Math.max(seconds, 1e-9);
        System.out.printf(Locale.ROOT, "[SELFPLAY] done: %s | %s%n", summary.stoppedReason(),
                summary.perf().progressLine(seconds, cpuThreads, gamesPerSecond));
        return summary;
    }

    private static String stopReason(Options options, long startNanos, int failed, int attempted) {
        if (options.stopFile() != null && Files.exists(options.stopFile())) {
            return "STOP_FILE";
        }
        if (options.maxSeconds() > 0 && (System.nanoTime() - startNanos) / 1e9 >= options.maxSeconds()) {
            return "TIME_LIMIT";
        }
        if (failureRatioTooHigh(options, failed, attempted)) {
            return "TOO_MANY_FAILURES";
        }
        if (diskIsLow(options)) {
            return "DISK_LOW";
        }
        return null;
    }

    // Defence in depth: this process stops by itself before the disk is full, even if nobody supervises it.
    // Checked at most every few seconds, a chunk is only a few dozen MB.
    private static volatile long lastDiskCheck;
    private static volatile boolean lastDiskLow;

    static boolean diskIsLow(Options options) {
        if (options.minFreeGb() <= 0) {
            return false;
        }
        long now = System.currentTimeMillis();
        if (now - lastDiskCheck < 3000) {
            return lastDiskLow;
        }
        lastDiskCheck = now;
        try {
            lastDiskLow = Files.getFileStore(options.out()).getUsableSpace() / 1e9 < options.minFreeGb();
        } catch (IOException e) {
            lastDiskLow = true; // can not even ask: do not take the risk
        }
        return lastDiskLow;
    }

    // a systematic problem (not a rare bug of a single game) must stop the process early instead of burning the night
    private static boolean failureRatioTooHigh(Options options, int failed, int attempted) {
        return failed >= 10 && attempted > 0 && failed / (double) attempted > options.maxFailureRatio();
    }

    private static Matchup pick(List<Matchup> matchups) {
        double total = matchups.stream().mapToDouble(Matchup::weight).sum();
        double x = ScopedRandom.nextDouble() * total;
        for (Matchup matchup : matchups) {
            x -= matchup.weight();
            if (x <= 0) {
                return matchup;
            }
        }
        return matchups.getLast();
    }

    private static String label(Matchup matchup) {
        return matchup.a() + "-" + matchup.b();
    }

    private static void deleteStaleTemporaryFiles(Path out) throws IOException {
        try (var files = Files.list(out)) {
            for (Path file : files.filter(f -> f.getFileName().toString().endsWith(".tmp")).toList()) {
                Files.delete(file);
            }
        }
    }

    /**
     * The {@code rounds} block of the summary JSON. Separate and package-private so a test can check that the field actually reaches the file: the hand-built
     * JSON is exactly where a new record component silently disappears (found on 21/11 - the first version of this field was in the record and in no summary).
     */
    static String roundsJson(RoundStats rounds) {
        return "\"rounds\":{\"min\":" + rounds.min()
                + ",\"max\":" + rounds.max()
                + ",\"mean\":" + String.format(Locale.ROOT, "%.2f", rounds.mean())
                + ",\"games\":" + rounds.games() + "},";
    }

    private static void writeSummary(Path out, Summary summary) throws IOException {
        double gamesPerSecond = summary.gamesPlayed() / Math.max(summary.seconds(), 1e-9);
        int cpus = Math.max(1, Runtime.getRuntime().availableProcessors());
        Map<String, Object> perf = summary.perf().toMap(summary.seconds(), cpus, gamesPerSecond);
        perf.put("concurrency", summary.threads());
        StringBuilder json = new StringBuilder("{");
        json.append("\"stoppedReason\":\"").append(summary.stoppedReason()).append("\",");
        json.append("\"gamesRequested\":").append(summary.gamesRequested()).append(',');
        json.append("\"gamesPlayed\":").append(summary.gamesPlayed()).append(',');
        json.append("\"gamesFailed\":").append(summary.gamesFailed()).append(',');
        json.append("\"rows\":").append(summary.rows()).append(',');
        json.append("\"chunks\":").append(summary.chunks()).append(',');
        json.append(roundsJson(summary.rounds()));
        json.append("\"seconds\":").append(String.format(Locale.ROOT, "%.1f", summary.seconds())).append(',');
        json.append("\"threads\":").append(summary.threads()).append(',');
        json.append("\"gamesPerSecond\":").append(String.format(Locale.ROOT, "%.2f", gamesPerSecond)).append(',');
        json.append("\"matchups\":{");
        boolean first = true;
        for (var e : summary.matchups().entrySet()) {
            json.append(first ? "" : ",").append('"').append(e.getKey()).append("\":").append(e.getValue());
            first = false;
        }
        json.append("},\"perf\":{");
        first = true;
        for (var e : perf.entrySet()) {
            json.append(first ? "" : ",");
            first = false;
            json.append('"').append(e.getKey()).append("\":");
            Object v = e.getValue();
            if (v instanceof String s) {
                json.append('"').append(s.replace("\\", "\\\\").replace("\"", "\\\"")).append('"');
            } else if (v instanceof Double d) {
                json.append(String.format(Locale.ROOT, "%.4f", d).replaceAll("0+$", "").replaceAll("\\.$", ".0"));
            } else {
                json.append(v);
            }
        }
        json.append("}}");
        String body = json.toString();
        Path tmp = out.resolve("summary.json.tmp");
        Files.writeString(tmp, body);
        Files.move(tmp, out.resolve("summary-" + Instant.now().toEpochMilli() + ".json"), StandardCopyOption.ATOMIC_MOVE);
        // Stable name for nightly / handoff: last completed attempt of this process.
        Path latestTmp = out.resolve("summary.latest.tmp");
        Files.writeString(latestTmp, body);
        Files.move(latestTmp, out.resolve("summary.json"), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    /**
     * Appends the problem to {@code errors.log} and writes it to stderr: what happened, when and the whole stack trace.
     */
    static void logError(Path out, String message, Throwable t) {
        StringWriter text = new StringWriter();
        PrintWriter writer = new PrintWriter(text);
        writer.println("[" + Instant.now() + "] " + message);
        if (t != null) {
            t.printStackTrace(writer);
        }
        writer.println();
        writer.flush();
        System.err.print(text);
        try {
            Files.writeString(out.resolve("errors.log"), text.toString(), StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException e) {
            System.err.println("could not write errors.log: " + e);
        }
    }
}
