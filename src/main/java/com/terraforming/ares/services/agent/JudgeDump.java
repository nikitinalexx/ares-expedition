package com.terraforming.ares.services.agent;

import com.terraforming.ares.model.Player;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * The P0 judge dump (plan v2, signed 13/12): one JSON line per audited decision, carrying everything the
 * candidate-aware phase Q needs and everything the gate must be able to re-derive:
 *
 * <ul>
 *   <li>the game key, the seat and the round - the game key is what makes the bootstrap game-clustered;</li>
 *   <li>the 1282 observation at the decision point (the input {@link MlpPhaseModel#logits} reads);</li>
 *   <li>each candidate's id and its own feature vector (6 for PICK_PHASE);</li>
 *   <li>the full per-world terminal-margin matrix [worlds][candidates] - without it there is no cross-fit and no
 *       variance decomposition on the dump;</li>
 *   <li>each candidate's phase-start {@code v}, the live pick (the playout's pick when {@code phasePlayout=true}),
 *       the policy's pick, the {@code argmax v} pick, and the top-two gap of the playout's scores;</li>
 *   <li>the picker tag and the {@code phasePlayout} flag - so a flag drift cannot silently substitute the phase-start
 *       {@code v} for the playout's pick and let the gate pass against the wrong baseline.</li>
 * </ul>
 *
 * <p>Self-play tool only: no rule, no deployed path. Disabled unless {@code -Dares.agent.search.judgeDump} names a
 * file. One writer per process; rows are flushed by the buffered writer and closed on JVM exit.
 */
public final class JudgeDump {

    private static volatile JudgeDump current;

    private final BufferedWriter out;

    private JudgeDump(BufferedWriter out) {
        this.out = out;
    }

    public static boolean enabled() {
        return current != null;
    }

    public static void open(String path) {
        if (current != null || path == null || path.isBlank()) {
            return;
        }
        try {
            Path target = Path.of(path.trim());
            if (target.toAbsolutePath().getParent() != null) {
                Files.createDirectories(target.toAbsolutePath().getParent());
            }
            current = new JudgeDump(Files.newBufferedWriter(target, StandardCharsets.UTF_8));
            System.out.println("[JUDGE-DUMP] writing " + target.toAbsolutePath());
            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                JudgeDump writer = current;
                if (writer != null) {
                    writer.close();
                }
            }));
        } catch (IOException e) {
            throw new UncheckedIOException("judge dump: cannot open " + path, e);
        }
    }

    public static JudgeDump current() {
        return current;
    }

    public synchronized void row(String gameKey, String seat, int round, long auditId, boolean phasePlayout,
                                 int chosen, int policy, int argmaxV, int top2Gap, long seed,
                                 int pick2, float[] scores2,
                                 List<Candidate> options, float[] values, float[][] margins, float[] obs) {
        try {
            StringBuilder b = new StringBuilder(24576);
            b.append('{');
            b.append("\"game\":\"").append(esc(gameKey)).append("\",");
            b.append("\"seat\":\"").append(esc(seat)).append("\",");
            b.append("\"round\":").append(round).append(',');
            b.append("\"audit\":").append(auditId).append(',');
            b.append("\"picker\":\"").append(phasePlayout ? "PLAYOUT" : "V").append("\",");
            b.append("\"phasePlayout\":").append(phasePlayout).append(',');
            b.append("\"chosen\":").append(chosen).append(',');
            b.append("\"policy\":").append(policy).append(',');
            b.append("\"argmaxV\":").append(argmaxV).append(',');
            b.append("\"top2Gap\":").append(top2Gap).append(',');
            b.append("\"seed\":").append(seed).append(',');
            b.append("\"pick2\":").append(pick2).append(',');
            if (scores2 != null) {
                b.append("\"scores2\":");
                appendFloats(b, scores2);
                b.append(',');
            }
            b.append("\"ids\":[");
            for (int c = 0; c < options.size(); c++) {
                if (c > 0) {
                    b.append(',');
                }
                b.append(options.get(c).id());
            }
            b.append("],\"values\":");
            appendFloats(b, values);
            b.append(",\"margins\":[");
            for (int k = 0; k < margins.length; k++) {
                if (k > 0) {
                    b.append(',');
                }
                appendFloats(b, margins[k]);
            }
            b.append("],\"candidates\":[");
            for (int c = 0; c < options.size(); c++) {
                if (c > 0) {
                    b.append(',');
                }
                appendFloats(b, options.get(c).features());
            }
            b.append("],\"obs\":");
            appendFloats(b, obs);
            b.append("}\n");
            out.write(b.toString());
        } catch (IOException e) {
            throw new UncheckedIOException("judge dump: write failed", e);
        }
    }

    public synchronized void close() {
        try {
            out.flush();
            out.close();
        } catch (IOException ignored) {
            // a dump that cannot be closed has already been read or is being killed; nothing to recover here
        }
    }

    private static void appendFloats(StringBuilder b, float[] values) {
        b.append('[');
        for (int i = 0; i < values.length; i++) {
            if (i > 0) {
                b.append(',');
            }
            if (Float.isFinite(values[i])) {
                b.append(values[i]);
            } else {
                b.append("null");
            }
        }
        b.append(']');
    }

    private static String esc(String text) {
        if (text == null) {
            return "";
        }
        return text.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
