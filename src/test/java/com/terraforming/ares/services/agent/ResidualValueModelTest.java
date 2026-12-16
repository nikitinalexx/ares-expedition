package com.terraforming.ares.services.agent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Expansion;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.WinPointsService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Round 28 blocking contract for the pure-Java `value_mlp_residual` kind:
 *  - exact metadata validation, legacy arithmetic/rejection, and residual score-column zero-weight/mean-0/std-1 contract;
 *  - reference.json check against the absolute (raw + score difference) logit;
 *  - exact +1/20 own and -1/20 opponent derivative, and bit-for-bit batch parity;
 *  - NaN/Inf score observation and non-finite post-residual result refusal;
 *  - observation 727/728 carry raw winning points from ObservationBuilder / WinPointsService.
 */
class ResidualValueModelTest extends EngineTestBase {
    private static final int OBS = ObservationBuilder.size();
    private static final int OWN = 727;
    private static final int OPP = 728;
    private static final float SCALE = 20.0f;

    @Autowired
    GameService gameService;
    @Autowired
    ObservationBuilder observationBuilder;
    @Autowired
    WinPointsService winPointsService;

    @TempDir
    Path modelDir;

    private static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static final class Written {
        Path dir;
        byte[] weights;
        ObjectNode meta;
    }

    private Written writeModel(String name, boolean residual, boolean includeResidualMeta, boolean extraResidualKey,
                               int ownCol, int oppCol, double marginScale, boolean zeroScoreW1,
                               boolean contractNorm, String kindOverride, int version,
                               Integer weightsCountOverride, boolean reference) throws IOException {
        Path dir = modelDir.resolve(name);
        Files.createDirectories(dir);
        int h1 = 4, h2 = 3;
        Random random = new Random(4100 + name.hashCode());
        ByteBuffer buffer = ByteBuffer.allocate(4 * (2 * OBS + h1 * OBS + h1 + h2 * h1 + h2 + h2 + 1))
                .order(ByteOrder.LITTLE_ENDIAN);
        float[] mean = new float[OBS];
        float[] std = new float[OBS];
        for (int i = 0; i < OBS; i++) {
            mean[i] = (random.nextFloat() - 0.5f) * 2f;
            std[i] = 0.2f + random.nextFloat() * 2f;
        }
        if (residual && contractNorm) {
            mean[OWN] = 0f;
            mean[OPP] = 0f;
            std[OWN] = 1f;
            std[OPP] = 1f;
        }
        for (float v : mean) buffer.putFloat(v);
        for (float v : std) buffer.putFloat(v);
        for (int row = 0; row < h1; row++) {
            for (int col = 0; col < OBS; col++) {
                float w = (random.nextFloat() - 0.5f) * 0.2f;
                if (residual && zeroScoreW1 && (col == OWN || col == OPP)) w = 0f;
                if (!zeroScoreW1 && row == 0 && col == OWN) w = 0.25f;
                buffer.putFloat(w);
            }
        }
        for (int i = 0; i < h1; i++) buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        for (int i = 0; i < h2 * h1; i++) buffer.putFloat((random.nextFloat() - 0.5f) * 0.2f);
        for (int i = 0; i < h2; i++) buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        for (int i = 0; i < h2; i++) buffer.putFloat((random.nextFloat() - 0.5f) * 0.2f);
        buffer.putFloat((random.nextFloat() - 0.5f) * 0.1f);
        byte[] weights = buffer.array();
        Files.write(dir.resolve("weights.bin"), weights);

        ObjectMapper mapper = new ObjectMapper();
        ObjectNode meta = mapper.createObjectNode();
        meta.put("kind", kindOverride != null ? kindOverride : (residual ? "value_mlp_residual" : "value_mlp"));
        meta.put("version", version);
        meta.put("obsSize", OBS);
        ArrayNode hidden = meta.putArray("hidden");
        hidden.add(h1);
        hidden.add(h2);
        meta.put("clip", 40.0);
        meta.put("weightsCount", weightsCountOverride != null ? weightsCountOverride : weights.length / 4);
        meta.put("weightsSha256", sha256(weights));
        meta.put("observationHash", "test");
        if (includeResidualMeta) {
            ObjectNode r = meta.putObject("residual");
            r.put("ownColumn", ownCol);
            r.put("oppColumn", oppCol);
            r.put("marginScale", marginScale);
            if (extraResidualKey) r.put("extra", 1);
        }
        mapper.writerWithDefaultPrettyPrinter().writeValue(dir.resolve("model.json").toFile(), meta);
        Written written = new Written();
        written.dir = dir;
        written.weights = weights;
        written.meta = meta;
        if (reference) {
            MlpValueModel loaded = MlpValueModel.load(dir);
            Random obsRandom = new Random(99);
            List<float[]> rows = new ArrayList<>();
            for (int k = 0; k < 4; k++) {
                float[] row = new float[OBS];
                row[OWN] = k == 0 ? 0f : k * 2f;
                row[OPP] = k == 0 ? 0f : k;
                row[1] = obsRandom.nextFloat();
                row[700] = obsRandom.nextFloat() * 3f;
                rows.add(row);
            }
            ObjectNode ref = mapper.createObjectNode();
            ArrayNode inputs = ref.putArray("inputs");
            ArrayNode logits = ref.putArray("logits");
            for (float[] row : rows) {
                ArrayNode arr = inputs.addArray();
                for (float v : row) arr.add(v);
                logits.add(loaded.logit(row));
            }
            mapper.writeValue(dir.resolve("reference.json").toFile(), ref);
        }
        return written;
    }

    @Test
    void legacyLoadsAndLegacyWithResidualIsRefused() throws IOException {
        Written w = writeModel("legacy", false, false, false, 0, 0, 1.0, false, false, null, 1, null, false);
        MlpValueModel model = MlpValueModel.load(w.dir);
        assertFalse(model.isResidual());
        assertEquals(0, model.residualOwnColumn());
        assertEquals(0, model.residualOppColumn());
        assertEquals(1f, model.residualMarginScale(), 0f);

        // independent legacy forward on an all-zero row
        ByteBuffer buf = ByteBuffer.wrap(w.weights).order(ByteOrder.LITTLE_ENDIAN);
        int h1 = 4, h2 = 3;
        float[] mean = new float[OBS], std = new float[OBS];
        for (int i = 0; i < OBS; i++) mean[i] = buf.getFloat();
        for (int i = 0; i < OBS; i++) std[i] = buf.getFloat();
        float[][] w1 = new float[h1][OBS];
        for (int r = 0; r < h1; r++) for (int c = 0; c < OBS; c++) w1[r][c] = buf.getFloat();
        float[] b1 = new float[h1];
        for (int i = 0; i < h1; i++) b1[i] = buf.getFloat();
        float[][] w2 = new float[h2][h1];
        for (int r = 0; r < h2; r++) for (int c = 0; c < h1; c++) w2[r][c] = buf.getFloat();
        float[] b2 = new float[h2];
        for (int i = 0; i < h2; i++) b2[i] = buf.getFloat();
        float[] w3 = new float[h2];
        for (int i = 0; i < h2; i++) w3[i] = buf.getFloat();
        float b3 = buf.getFloat();
        float[] obs = new float[OBS];
        float[] a = new float[h1];
        for (int j = 0; j < h1; j++) {
            float z = Math.max(-40f, Math.min(40f, (0f - mean[0]) / std[0]));
            a[j] = b1[j];
            for (int c = 0; c < OBS; c++) {
                float zc = c == 0 ? z : Math.max(-40f, Math.min(40f, (0f - mean[c]) / std[c]));
                a[j] += w1[j][c] * zc;
            }
            a[j] = Math.max(0f, a[j]);
        }
        float[] h2v = new float[h2];
        float logit = b3;
        for (int j = 0; j < h2; j++) {
            float sum = b2[j];
            for (int i = 0; i < h1; i++) sum += w2[j][i] * a[i];
            h2v[j] = Math.max(0f, sum);
            logit += w3[j] * h2v[j];
        }
        assertEquals(logit, model.logit(obs), 1e-4f);

        // legacy kind carrying residual metadata must be refused
        Path bad = modelDir.resolve("legacy_with_residual");
        Files.createDirectories(bad);
        ObjectNode meta = w.meta.deepCopy();
        meta.putObject("residual").put("ownColumn", OWN).put("oppColumn", OPP).put("marginScale", 20.0);
        ObjectMapper mapper = new ObjectMapper();
        Files.write(bad.resolve("weights.bin"), w.weights);
        mapper.writeValue(bad.resolve("model.json").toFile(), meta);
        assertThrows(IOException.class, () -> MlpValueModel.load(bad));
    }

    @Test
    void residualMetadataAndWeightContractAreEnforced() throws IOException {
        Written good = writeModel("good_res", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, true);
        MlpValueModel model = MlpValueModel.load(good.dir);
        assertTrue(model.isResidual());
        assertEquals(OWN, model.residualOwnColumn());
        assertEquals(OPP, model.residualOppColumn());
        assertEquals(20f, model.residualMarginScale(), 0f);

        Path missing = writeModel("missing_residual", true, false, false, OWN, OPP, 20.0, true, true, null, 1, null, false).dir;
        assertThrows(IOException.class, () -> MlpValueModel.load(missing));

        Path extra = writeModel("extra_residual_key", true, true, true, OWN, OPP, 20.0, true, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(extra));

        Path wrongCols = writeModel("wrong_cols", true, true, false, 700, OPP, 20.0, true, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(wrongCols));

        Path dupCols = writeModel("dup_cols", true, true, false, OWN, OWN, 20.0, true, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(dupCols));

        Path badScale = writeModel("bad_scale", true, true, false, OWN, OPP, 0.0, true, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(badScale));

        Path nonfiniteScale = writeModel("nan_scale", true, true, false, OWN, OPP, Double.NaN, true, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(nonfiniteScale));

        Path nonzeroW1 = writeModel("nonzero_w1", true, true, false, OWN, OPP, 20.0, false, true, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(nonzeroW1));

        Path badNorm = writeModel("bad_norm", true, true, false, OWN, OPP, 20.0, true, false, null, 1, null, false).dir;
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(badNorm));

        Path badKind = writeModel("bad_kind", false, false, false, 0, 0, 1.0, false, false, "value_mlp_other", 1, null, false).dir;
        assertThrows(IOException.class, () -> MlpValueModel.load(badKind));

        Path badVersion = writeModel("bad_version", true, true, false, OWN, OPP, 20.0, true, true, null, 2, null, false).dir;
        assertThrows(IOException.class, () -> MlpValueModel.load(badVersion));

        Path badCount = writeModel("bad_count", true, true, false, OWN, OPP, 20.0, true, true, null, 1, 12, false).dir;
        assertThrows(IOException.class, () -> MlpValueModel.load(badCount));

        Path badObs = writeModel("bad_obs", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, false).dir;
        ObjectMapper mj = new ObjectMapper();
        ObjectNode om = mj.readTree(badObs.resolve("model.json").toFile()).deepCopy();
        om.put("obsSize", OBS + 4);
        mj.writeValue(badObs.resolve("model.json").toFile(), om);
        assertThrows(IllegalArgumentException.class, () -> MlpValueModel.load(badObs));

        // weights digest mismatch
        Path badSha = writeModel("bad_sha", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, false).dir;
        byte[] bytes = Files.readAllBytes(badSha.resolve("weights.bin"));
        bytes[0] ^= 1;
        Files.write(badSha.resolve("weights.bin"), bytes);
        assertThrows(IOException.class, () -> MlpValueModel.load(badSha));
    }

    @Test
    void residualReferenceCheckUsesAbsoluteLogit() throws IOException {
        Written good = writeModel("ref_good", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, true);
        MlpValueModel model = MlpValueModel.load(good.dir);
        assertTrue(Files.exists(good.dir.resolve("reference.json")));
        assertTrue(model.isResidual());

        // wrong reference logits (e.g. raw without residual addition) must fail the loader
        Path badRefDir = modelDir.resolve("ref_bad");
        Files.createDirectories(badRefDir);
        Files.write(badRefDir.resolve("weights.bin"), good.weights);
        ObjectMapper mapper = new ObjectMapper();
        mapper.writeValue(badRefDir.resolve("model.json").toFile(), good.meta);
        ObjectNode ref = mapper.createObjectNode();
        ArrayNode inputs = ref.putArray("inputs");
        ArrayNode logits = ref.putArray("logits");
        float[] row = new float[OBS];
        row[OWN] = 5f;
        row[OPP] = 1f;
        row[10] = 0.5f;
        ArrayNode arr = inputs.addArray();
        for (float v : row) arr.add(v);
        logits.add(model.logit(row) - 0.05); // wrong by 0.05 > 5e-3
        mapper.writeValue(badRefDir.resolve("reference.json").toFile(), ref);
        assertThrows(IOException.class, () -> MlpValueModel.load(badRefDir));
    }

    @Test
    void residualDerivativeIsExactAndBatchParityIsBitForBit() throws IOException {
        Written w = writeModel("deriv", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, false);
        MlpValueModel model = MlpValueModel.load(w.dir);
        Random random = new Random(77);
        List<float[]> rows = new ArrayList<>();
        rows.add(new float[OBS]);
        for (int column : new int[]{0, 17, 89, 500, 1000, OBS - 1}) {
            float[] oneHot = new float[OBS];
            oneHot[column] = 1f;
            rows.add(oneHot);
        }
        for (int k = 0; k < 6; k++) {
            float[] dense = new float[OBS];
            for (int i = 0; i < OBS; i++) dense[i] = random.nextFloat() * 100f;
            dense[OWN] = random.nextFloat() * 20f;
            dense[OPP] = random.nextFloat() * 20f;
            rows.add(dense);
        }
        for (float[] obs : rows) {
            float base = model.logit(obs);
            float[] own = obs.clone();
            own[OWN] += 1f;
            assertEquals(base + 1f / SCALE, model.logit(own), 1e-6f, "own +1 VP derivative must be +1/20");
            float[] opp = obs.clone();
            opp[OPP] += 1f;
            assertEquals(base - 1f / SCALE, model.logit(opp), 1e-6f, "opp +1 VP derivative must be -1/20");
            float[] both = obs.clone();
            both[OWN] += 3f;
            both[OPP] -= 2f;
            assertEquals(base + 5f / SCALE, model.logit(both), 1e-6f, "+3 own, -2 opp must add +5/20");
        }
        for (int size = 1; size <= rows.size(); size++) {
            float[][] batch = rows.subList(0, size).toArray(new float[0][]);
            float[] got = model.batchLogits(batch, size);
            for (int i = 0; i < size; i++) {
                assertEquals(Float.floatToIntBits(model.logit(batch[i])), Float.floatToIntBits(got[i]),
                        "residual batchLogits must equal logit bit-for-bit at size " + size + " row " + i);
            }
        }
    }

    @Test
    void nonFiniteScoreObservationsAndPostResultAreRefused() throws IOException {
        Written w = writeModel("nonfinite", true, true, false, OWN, OPP, 20.0, true, true, null, 1, null, false);
        MlpValueModel model = MlpValueModel.load(w.dir);
        float[] base = new float[OBS];
        float[] nanOwn = base.clone();
        nanOwn[OWN] = Float.NaN;
        assertThrows(IllegalStateException.class, () -> model.logit(nanOwn));
        float[] infOpp = base.clone();
        infOpp[OPP] = Float.POSITIVE_INFINITY;
        assertThrows(IllegalStateException.class, () -> model.logit(infOpp));
        float[] batchNan = base.clone();
        batchNan[OWN] = Float.NaN;
        assertThrows(IllegalStateException.class, () -> model.batchLogits(new float[][]{base, batchNan}, 2));
        float[] batchInf = base.clone();
        batchInf[OPP] = Float.NEGATIVE_INFINITY;
        assertThrows(IllegalStateException.class, () -> model.batchLogits(new float[][]{batchInf}, 1));
        float[] overflow = base.clone();
        overflow[OWN] = Float.MAX_VALUE;
        overflow[OPP] = -Float.MAX_VALUE;
        assertThrows(IllegalStateException.class, () -> model.logit(overflow));
        assertThrows(IllegalStateException.class, () -> model.batchLogits(new float[][]{overflow}, 1));
    }

    private static byte[] classBytes(String name) throws IOException {
        String path = name.replace('.', '/') + ".class";
        try (java.io.InputStream in = ResidualValueModelTest.class.getClassLoader().getResourceAsStream(path)) {
            if (in == null) throw new IOException("missing class resource " + path);
            return in.readAllBytes();
        }
    }

    private static final class LayoutChildLoader extends ClassLoader {
        LayoutChildLoader(ClassLoader parent) {
            super(parent);
        }

        @Override
        protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            if (name.startsWith("com.terraforming.ares.services.agent.")
                    || name.startsWith("com.terraforming.ares.services.ai.")) {
                synchronized (getClassLoadingLock(name)) {
                    Class<?> found = findLoadedClass(name);
                    if (found == null) {
                        try {
                            byte[] bytes = classBytes(name);
                            found = defineClass(name, bytes, 0, bytes.length);
                        } catch (IOException e) {
                            throw new ClassNotFoundException(name, e);
                        }
                    }
                    if (resolve) resolveClass(found);
                    return found;
                }
            }
            return super.loadClass(name, resolve);
        }
    }

    @Test
    @SuppressWarnings("unchecked")
    void observationScoreColumnsAreRawWinningPoints() throws Exception {
        // The test JVM defaults to layout 2026-01 (1256); load a fresh child-first ObservationLayout/ObservationBuilder
        // under the production 2026-12a property without leaking that global property into other test classes.
        String previous = System.getProperty("ares.obs.layout");
        System.setProperty("ares.obs.layout", "2026-12a");
        try {
            LayoutChildLoader loader = new LayoutChildLoader(getClass().getClassLoader());
            Class<?> layoutClass = Class.forName("com.terraforming.ares.services.agent.ObservationLayout", true, loader);
            Class<?> builderClass = Class.forName("com.terraforming.ares.services.agent.ObservationBuilder", true, loader);
            assertEquals("2026-12a", layoutClass.getField("VERSION").get(null));
            assertEquals(1282, (Integer) builderClass.getMethod("size").invoke(null));
            List<String> names = (List<String>) builderClass.getMethod("names").invoke(null);
            assertEquals(1282, names.size());
            assertEquals("score:my_winning_points", names.get(727));
            assertEquals("score:opponent_winning_points", names.get(728));
            MarsGame game = gameService.createNewSimulation(GameParameters.builder()
                    .playerNames(new ArrayList<>(List.of("A", "B")))
                    .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                    .mulligan(true)
                    .expansion(Expansion.BASE).expansion(Expansion.DISCOVERY).expansion(Expansion.BUFFED_CORPORATION)
                    .dummyHand(true)
                    .build());
            Player a = null, b = null;
            for (Player p : game.getPlayerUuidToPlayer().values()) {
                if ("A".equals(p.getName())) a = p;
                if ("B".equals(p.getName())) b = p;
            }
            assertTrue(a != null && b != null);
            // live encoder score columns (the dedicated 2026-12a layout puts them at 727/728; the parent JVM default
            // layout 2026-01 shares the same encoder block, so locate them by name here and verify raw winning points)
            List<String> parentNames = ObservationBuilder.names();
            int ownIdx = parentNames.indexOf("score:my_winning_points");
            int oppIdx = parentNames.indexOf("score:opponent_winning_points");
            assertTrue(ownIdx >= 0 && oppIdx == ownIdx + 1);
            float[] obs = observationBuilder.build(game, a);
            assertEquals(parentNames.size(), obs.length);
            assertEquals((float) winPointsService.countWinPoints(a, game), obs[ownIdx], 0f);
            assertEquals((float) winPointsService.countWinPoints(b, game), obs[oppIdx], 0f);
        } finally {
            if (previous == null) System.clearProperty("ares.obs.layout");
            else System.setProperty("ares.obs.layout", previous);
        }
    }
}
