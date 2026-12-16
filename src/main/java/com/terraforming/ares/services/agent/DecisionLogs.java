package com.terraforming.ares.services.agent;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.WinPointsService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Collects the decisions of running games and writes them (with the result of the game) when the game is finished.
 * Off by default; {@link #startRecording(Path)} turns it on.
 * <p>
 * Files are written in <b>chunks</b>: {@code <dir>/<TYPE>.<chunk>.ares.tmp} while a chunk is open and renamed to
 * {@code <TYPE>.<chunk>.ares} (atomically) by auto-rotate / {@link #rotate()} / {@link #stopRecording()}. A process that
 * dies in the middle leaves only {@code .tmp} files, which readers ignore - every finished chunk is complete and valid.
 * All rows of one game always land in the same chunk.
 * <p>
 * Encoding (float16 pack) runs on the caller thread; a dedicated writer only appends bytes and rotates. The write queue
 * is bounded (backpressure), matching the policy_ai DatasetWriter pattern so RAM does not explode when the disk lags.
 */
@Service
@RequiredArgsConstructor
public class DecisionLogs {
    private static final int WRITE_QUEUE_CAPACITY = 256;
    private static final Object STOP = new Object();

    private record Pending(String playerUuid, Decision decision, int chosen, int round, int step, float[] scores,
                           boolean opponent) {
    }

    private static final class Buffer {
        final List<Pending> list = new ArrayList<>();
        final Map<String, Integer> steps = new HashMap<>();
    }

    private record EncodedGame(List<EncodedRow> rows, List<String> rankings) {
    }

    private record EncodedRow(DecisionType type, int obsSize, int maxCandidates, int candidateFeatures,
                              String observationLayout, byte[] bytes) {
    }

    private record RotateSignal(java.util.concurrent.CountDownLatch done) {
    }

    private final WinPointsService winPointsService;

    private final Map<MarsGame, Buffer> pending = new ConcurrentHashMap<>();
    private final Object lock = new Object();
    private final Map<DecisionType, DecisionFile.Writer> writers = new EnumMap<>(DecisionType.class);
    private final Map<DecisionType, Path> openFiles = new EnumMap<>(DecisionType.class);
    private final AtomicLong gameCounter = new AtomicLong();
    private final AtomicLong rowsWritten = new AtomicLong();
    private final AtomicLong chunksFinished = new AtomicLong();
    /**
     * How many decisions were accepted for recording. A counter, not a debug print: a rollout plays hundreds of decisions the
     * game never took, and one of them reaching this method is the bug that cost 8 GB and polluted a day of corpora
     * (2026-11-19). The regression test asserts that a decision taken inside a hypothetical computation does not move it.
     */
    private final AtomicLong rowsAccepted = new AtomicLong();
    private final BlockingQueue<Object> writeQueue = new ArrayBlockingQueue<>(WRITE_QUEUE_CAPACITY);
    private volatile Path directory;
    private volatile Thread writerThread;
    private volatile UncheckedIOException writeFailure;
    private int chunk = 1;
    private long gameIdBase;
    /** 0 = only manual {@link #rotate()}; self-play sets this so workers never wait on disk. */
    private int gamesPerChunk;
    /** Open ranking sidecar of the current chunk (JSON lines), closed and renamed with the chunk. */
    private java.io.BufferedWriter rankingWriter;
    private Path rankingTmp;
    private int gamesInChunk;
    /** 0 = every decision; otherwise at most this many random decisions of one game per type are written. */
    private volatile int maxRowsPerGameType;

    public boolean isRecording() {
        return directory != null;
    }

    public long rowsWritten() {
        return rowsWritten.get();
    }

    public long chunksFinished() {
        return chunksFinished.get();
    }

    /**
     * The decisions of one game share one label and are often near-duplicates; whether more than a few dozen per type add
     * information is hypothesis H-D3 (docs/archive/EXPERIMENTS.md). Rows above the cap are not even encoded, which saves disk and CPU.
     */
    public void setMaxRowsPerGameType(int max) {
        this.maxRowsPerGameType = Math.max(0, max);
    }

    public void startRecording(Path dir) {
        startRecording(dir, 0);
    }

    public void startRecording(Path dir, int gamesPerChunk) {
        stopRecording();
        synchronized (lock) {
            this.directory = dir;
            this.gameCounter.set(0);
            this.gameIdBase = 0;
            this.rowsWritten.set(0);
            this.chunksFinished.set(0);
            this.chunk = 1;
            this.gamesPerChunk = Math.max(0, gamesPerChunk);
            this.gamesInChunk = 0;
            this.writeFailure = null;
            writeQueue.clear();
            // `this` is a singleton: after an abort the maps may still hold writers and a sidecar path of a directory that
            // no longer exists. Clearing here is what keeps one recording from renaming the previous one's files.
            writers.clear();
            openFiles.clear();
            releaseRankings();
            try {
                Files.createDirectories(dir);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
            startWriterThread();
        }
    }

    /**
     * Continue numbering chunks after the ones already in the directory (a restarted run must never overwrite finished chunks).
     */
    public void startRecordingAfterExisting(Path dir) {
        startRecordingAfterExisting(dir, 0);
    }

    public void startRecordingAfterExisting(Path dir, int gamesPerChunk) {
        startRecordingAfterExisting(dir, gamesPerChunk, dir);
    }

    /**
     * Writes new chunks into {@code writeDir}, numbering them after the highest finished chunk in any of
     * {@code countDirs} (e.g. write on an SSD stage, count also the HDD commit folder so a restart never clobbers).
     */
    public void startRecordingAfterExisting(Path writeDir, int gamesPerChunk, Path... countDirs) {
        startRecording(writeDir, gamesPerChunk);
        synchronized (lock) {
            this.gameIdBase = ScopedRandom.nextLong() & 0xFFFFFFFF00000000L;
            int next = 1;
            for (Path dir : countDirs) {
                if (dir == null || !Files.isDirectory(dir)) {
                    continue;
                }
                try (var files = Files.list(dir)) {
                    next = Math.max(next, files.map(f -> f.getFileName().toString())
                            .filter(n -> n.endsWith(".ares"))
                            .mapToInt(n -> Integer.parseInt(n.split("\\.")[1]))
                            .max().orElse(0) + 1);
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            }
            this.chunk = next;
        }
    }

    public void stopRecording() {
        Thread thread = writerThread;
        if (thread != null && thread.isAlive()) {
            try {
                writeQueue.put(STOP);
                thread.join(TimeUnit.MINUTES.toMillis(5));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                thread.interrupt();
            }
        }
        synchronized (lock) {
            if (directory != null) {
                closeCurrentChunk();
            }
            directory = null;
            writerThread = null;
        }
        pending.clear();
        rethrowWriteFailure();
    }

    /**
     * Simulates the death of the process (tests): streams are closed but nothing is renamed, so the open chunk stays a
     * {@code .tmp} file that readers ignore.
     */
    public void abort() {
        Thread thread = writerThread;
        if (thread != null) {
            thread.interrupt();
            try {
                thread.join(TimeUnit.SECONDS.toMillis(5));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        writeQueue.clear();
        synchronized (lock) {
            for (DecisionFile.Writer writer : writers.values()) {
                try {
                    writer.close();
                } catch (IOException ignored) {
                }
            }
            writers.clear();
            openFiles.clear();
            releaseRankings();
            directory = null;
            writerThread = null;
        }
        pending.clear();
    }

    /**
     * Finishes the current chunk (all its files become visible to readers) and starts the next one.
     */
    public void rotate() {
        rethrowWriteFailure();
        if (directory == null) {
            return;
        }
        java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
        try {
            writeQueue.put(new RotateSignal(done));
            if (!done.await(5, TimeUnit.MINUTES)) {
                throw new IllegalStateException("decision-logs writer did not rotate within 5 minutes");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted while rotating decision logs", e);
        }
        rethrowWriteFailure();
    }

    private void closeCurrentChunk() {
        try {
            boolean any = !writers.isEmpty() || rankingWriter != null;
            for (var entry : writers.entrySet()) {
                entry.getValue().close();
                Path tmp = openFiles.get(entry.getKey());
                Files.move(tmp, Path.of(tmp.toString().replaceAll("\\.tmp$", "")), StandardCopyOption.ATOMIC_MOVE);
            }
            if (rankingWriter != null) {
                rankingWriter.close();
                Path tmp = rankingTmp;
                Files.move(tmp, Path.of(tmp.toString().replaceAll("\\.tmp$", "")), StandardCopyOption.ATOMIC_MOVE);
                rankingWriter = null;
                rankingTmp = null;
            }
            writers.clear();
            openFiles.clear();
            gamesInChunk = 0;
            if (any) {
                chunk++;
                chunksFinished.incrementAndGet();
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Closes and forgets the ranking sidecar of the current chunk, without renaming it. */
    private void releaseRankings() {
        if (rankingWriter != null) {
            try {
                rankingWriter.close();
            } catch (IOException ignored) {
            }
            rankingWriter = null;
            rankingTmp = null;
        }
    }

    /** The search's ranking lines of one chunk, next to the binary chunks (see {@link SearchScores}). */
    private void writeRankings(List<String> lines) {
        if (lines.isEmpty() || directory == null) {
            return;
        }
        try {
            if (rankingWriter == null) {
                Path tmp = directory.resolve("RANKING." + String.format("%06d", chunk) + ".jsonl.tmp");
                rankingWriter = Files.newBufferedWriter(tmp, java.nio.charset.StandardCharsets.UTF_8);
                rankingTmp = tmp;
            }
            for (String line : lines) {
                rankingWriter.write(line);
                rankingWriter.newLine();
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /**
     * Which seat a recorded row belongs to. 0/1 = OUR seat in that game (its zero-based position), 2 = a non-agent
     * opponent, and <b>3 = a league member</b> ({@code AGENT_V2}) — a policy we are NOT training.
     * <p>
     * Why the third value (owner, 27/11): a league plays the current policy against our own frozen checkpoints, and both
     * seats are "agents", so without a marker the corpus mixes two different policies' choices and training would pull the
     * new policy toward the old one. Positions cannot serve as the marker because seats swap every game. The training side
     * then drops seat 3 ({@code train_policy_ce.py --drop-seat 3}).
     */
    private static int seatOf(Pending p, java.util.List<Player> players, Player me) {
        if (p.opponent()) {
            return 2;
        }
        if (me.getDifficulty() != com.terraforming.ares.model.PlayerDifficulty.AGENT) {
            return 3;
        }
        return players.indexOf(me);
    }


    public long rowsAccepted() {
        return rowsAccepted.get();
    }

    public void record(MarsGame game, Player player, Decision decision, int chosen) {
        record(game, player, decision, chosen, false);
    }

    /**
     * @param opponent true for a decision of a NON-agent seat (the corpus's `seat` becomes 2): the owner's style mix
     *                 needs to isolate the opponent's plan rows from the agent's (23/11). The outcome label stays the
     *                 opponent's own, so the rows are honest value rows too.
     */
    public void record(MarsGame game, Player player, Decision decision, int chosen, boolean opponent) {
        if (directory == null) {
            return;
        }
        rowsAccepted.incrementAndGet();
        Buffer buffer = pending.computeIfAbsent(game, g -> new Buffer());
        // The search's opinion on this decision's candidates, if it had one (see SearchScores).
        float[] scores = SearchScores.take(decision);
        synchronized (buffer) {
            int step = buffer.steps.merge(player.getUuid(), 1, Integer::sum) - 1;
            buffer.list.add(new Pending(player.getUuid(), decision, chosen, game.getTurns(), step, scores, opponent));
        }
    }

    public void discard(MarsGame game) {
        pending.remove(game);
    }

    /**
     * Labels the decisions of a finished game, encodes them on this thread, and enqueues bytes for the writer.
     */
    /**
     * L661: the game id is RESERVED when the game starts, not assigned when it finishes, so every sidecar written during the game
     * (the per-card yields, the draws, the score channels) carries the SAME id as the decision rows and RANKING lines. Without
     * this an instrument could not be joined to the decisions it exists to explain, and the only possible test was a ranking
     * comparison across two id spaces.
     */
    public long reserveGameId() {
        return gameIdBase + gameCounter.getAndIncrement();
    }

    public void finish(MarsGame game) {
        finish(game, reserveGameId());
    }

    public void finish(MarsGame game, long gameId) {
        rethrowWriteFailure();
        Buffer buffer = pending.remove(game);
        if (buffer == null || directory == null) {
            return;
        }
        List<Pending> list;
        synchronized (buffer) {
            list = buffer.list;
        }
        if (list.isEmpty()) {
            return;
        }
        List<Player> players = new ArrayList<>(game.getPlayerUuidToPlayer().values());
        players.sort(Comparator.comparing(Player::getName));
        if (players.size() != 2) {
            throw new IllegalStateException("Recording supports 2 player games only");
        }
        Map<String, Integer> points = new HashMap<>();
        for (Player player : players) {
            points.put(player.getUuid(), winPointsService.countWinPoints(player, game));
        }

        list = sampled(list, maxRowsPerGameType);
        List<EncodedRow> encoded = new ArrayList<>(list.size());
        List<String> rankings = new ArrayList<>();
        // The game's own score decomposition, per seat: terraforming rating, forests, printed card points, points from
        // resources on cards, milestones, awards, extra. The single final margin is dominated by tempo in our games, so a
        // critic trained only on it cannot learn that a card scores; these seven terms are the channels the game itself
        // measures, and a card that adds two printed points adds two to that channel in every game, won or lost.
        // One line per game, joinable to the rows by the same game id, in the same seat order (players sorted by name).
        WinPointsService.ScoreBreakdown first = winPointsService.scoreBreakdown(players.get(0), game);
        WinPointsService.ScoreBreakdown second = winPointsService.scoreBreakdown(players.get(1), game);
        rankings.add("{\"game\":" + gameId + ",\"breakdown\":[["
                + first.terraformingRating() + "," + first.forests() + "," + first.cards() + ","
                + first.resourceCards() + "," + first.milestones() + "," + first.awards() + "," + first.extra() + "],["
                + second.terraformingRating() + "," + second.forests() + "," + second.cards() + ","
                + second.resourceCards() + "," + second.milestones() + "," + second.awards() + "," + second.extra()
                + "]]}");
        for (Pending p : list) {
            Player me = game.getPlayerByUuid(p.playerUuid());
            int myPoints = points.get(me.getUuid());
            int otherPoints = points.entrySet().stream().filter(e -> !e.getKey().equals(me.getUuid())).findFirst().orElseThrow().getValue();
            float outcome = myPoints > otherPoints ? 1f : (myPoints == otherPoints ? 0.5f : 0f);
            int seat = seatOf(p, players, me);
            Decision d = p.decision();

            float[][] features = new float[d.candidates().size()][];
            int[] ids = new int[d.candidates().size()];
            for (int i = 0; i < ids.length; i++) {
                ids[i] = d.candidates().get(i).id();
                features[i] = d.candidates().get(i).features();
            }
            DecisionFile.Schema schema = new DecisionFile.Schema(d.type(), d.observation().length,
                    d.type().maxCandidates(), d.candidates().getFirst().features().length, d.type().observationLayout());
            DecisionFile.Row row = new DecisionFile.Row(d.observation(), ids.length, ids, features, p.chosen(),
                    seat, me.getDifficulty().agentContext(), p.round(), outcome,
                    myPoints - otherPoints, gameId, p.step());
            encoded.add(new EncodedRow(d.type(), schema.obsSize(), schema.maxCandidates(), schema.candidateFeatures(),
                    schema.observationLayout(), DecisionFile.encodeRow(schema, row)));
            if (p.scores() != null && p.scores().length == ids.length) {
                // One line per scored decision: the search's value for every candidate, joinable to the row by
                // (game, step) once the whole chunk is read. JSON lines keep this separate from the binary format, so
                // nothing downstream has to change to ignore it.
                StringBuilder line = new StringBuilder(32 + ids.length * 18);
                line.append("{\"game\":").append(gameId).append(",\"step\":").append(p.step())
                        .append(",\"round\":").append(p.round()).append(",\"type\":\"").append(d.type())
                        .append("\",\"seat\":").append(seat)
                        .append(",\"chosen\":").append(p.chosen()).append(",\"ids\":[");
                for (int i = 0; i < ids.length; i++) {
                    line.append(i == 0 ? "" : ",").append(ids[i]);
                }
                line.append("],\"scores\":[");
                for (int i = 0; i < p.scores().length; i++) {
                    if (i > 0) {
                        line.append(',');
                    }
                    // `scores` are milli-logits (the search's units); write logits.
                    line.append(Math.round(p.scores()[i]) / 1000f);
                }
                line.append("]}");
                rankings.add(line.toString());
            }
        }
        EncodedGame item = new EncodedGame(encoded, rankings);
        try {
            while (!writeQueue.offer(item, 1, TimeUnit.SECONDS)) {
                rethrowWriteFailure();
                Thread writer = writerThread;
                if (writer == null || !writer.isAlive()) {
                    throw new IllegalStateException("the decision-logs writer is not running");
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted while enqueueing decision rows", e);
        }
    }

    /** At most {@code max} random decisions per type, in their original order. */
    static List<Pending> sampled(List<Pending> list, int max) {
        if (max <= 0) {
            return list;
        }
        Map<DecisionType, List<Integer>> byType = new EnumMap<>(DecisionType.class);
        for (int i = 0; i < list.size(); i++) {
            byType.computeIfAbsent(list.get(i).decision().type(), t -> new ArrayList<>()).add(i);
        }
        if (byType.values().stream().allMatch(positions -> positions.size() <= max)) {
            return list;
        }
        boolean[] keep = new boolean[list.size()];
        java.util.Random random = ScopedRandom.current();
        for (Map.Entry<DecisionType, List<Integer>> entry : byType.entrySet()) {
            List<Integer> positions = entry.getValue();
            java.util.Collections.shuffle(positions, random);
            // Afterstates are not decisions: they are one observation per action of the value training stream, cheap, and
            // the more of them the better (the search reads exactly these states). A decision is capped because its rows
            // are near-duplicates of one game's label.
            int cap = entry.getKey() == DecisionType.AFTERSTATE ? Math.max(max, 64) : max;
            for (int i = 0; i < Math.min(cap, positions.size()); i++) {
                keep[positions.get(i)] = true;
            }
        }
        List<Pending> result = new ArrayList<>();
        for (int i = 0; i < keep.length; i++) {
            if (keep[i]) {
                result.add(list.get(i));
            }
        }
        return result;
    }

    private void startWriterThread() {
        Thread thread = new Thread(this::writeLoop, "decision-logs-writer");
        thread.setDaemon(true);
        writerThread = thread;
        thread.start();
    }

    private void writeLoop() {
        try {
            while (true) {
                Object item = writeQueue.take();
                if (item == STOP) {
                    synchronized (lock) {
                        if (directory != null) {
                            closeCurrentChunk();
                        }
                        directory = null;
                    }
                    return;
                }
                if (item instanceof RotateSignal signal) {
                    try {
                        synchronized (lock) {
                            if (directory != null) {
                                closeCurrentChunk();
                            }
                        }
                    } finally {
                        signal.done().countDown();
                    }
                    continue;
                }
                EncodedGame game = (EncodedGame) item;
                synchronized (lock) {
                    if (directory == null) {
                        continue;
                    }
                    for (EncodedRow row : game.rows()) {
                        writerFor(row).writeEncoded(row.bytes());
                        rowsWritten.incrementAndGet();
                    }
                    writeRankings(game.rankings());
                    gamesInChunk++;
                    if (gamesPerChunk > 0 && gamesInChunk >= gamesPerChunk) {
                        closeCurrentChunk();
                    }
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (IOException e) {
            writeFailure = new UncheckedIOException(e);
        } catch (UncheckedIOException e) {
            writeFailure = e;
        } catch (Throwable e) {
            writeFailure = new UncheckedIOException(new IOException(e));
            com.terraforming.ares.selfplay.FatalErrors.haltIfOutOfMemory(e);
        }
    }

    private DecisionFile.Writer writerFor(EncodedRow item) throws IOException {
        DecisionFile.Writer writer = writers.get(item.type());
        if (writer == null) {
            DecisionFile.Schema schema = new DecisionFile.Schema(item.type(), item.obsSize(), item.maxCandidates(),
                    item.candidateFeatures(), item.observationLayout());
            Path file = directory.resolve(String.format("%s.%06d.ares.tmp", item.type(), chunk));
            writer = new DecisionFile.Writer(file, schema);
            writers.put(item.type(), writer);
            openFiles.put(item.type(), file);
        }
        return writer;
    }

    private void rethrowWriteFailure() {
        UncheckedIOException failure = writeFailure;
        if (failure != null) {
            throw failure;
        }
    }
}
