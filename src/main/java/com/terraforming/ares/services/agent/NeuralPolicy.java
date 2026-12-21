package com.terraforming.ares.services.agent;

import com.terraforming.ares.services.ScopedRandom;

import org.springframework.stereotype.Service;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Chooses with a trained model, one model per decision type (the same network shape, its own weights and its own
 * candidate-feature width). Configured by the JVM properties {@code ares.agent.model} (one model folder, kept for the
 * phase model) and {@code ares.agent.models} (a directory of folders, each a model; the decision type is read from the
 * model file). {@code ares.agent.temperature}: 0 = always the best candidate, otherwise sampling from
 * softmax(logit / temperature).
 * <p>
 * A decision type without a model is left to {@link DecisionAgent}. A model trained on data of another encoder is
 * refused at startup (schema hash), instead of playing garbage.
 */
@Service
public class NeuralPolicy {
    private final ConcurrentHashMap<DecisionType, MlpPhaseModel> models = new ConcurrentHashMap<>();
    /** Second model set ({@code -Dares.agent.models2}): what {@link com.terraforming.ares.model.PlayerDifficulty#AGENT_V2} plays. */
    private final ConcurrentHashMap<DecisionType, MlpPhaseModel> strongModels = new ConcurrentHashMap<>();
    private volatile double temperature;

    public NeuralPolicy() {
        double configured = Double.parseDouble(System.getProperty("ares.agent.temperature", "0"));
        String root = System.getProperty("ares.agent.models");
        if (root != null && !root.isBlank()) {
            loadInto(models, root, configured);
        }
        String strongRoot = System.getProperty("ares.agent.models2");
        if (strongRoot != null && !strongRoot.isBlank()) {
            loadInto(strongModels, strongRoot, configured);
        }
        String dir = System.getProperty("ares.agent.model");
        if (dir != null && !dir.isBlank()) {
            try {
                use(MlpPhaseModel.load(Path.of(dir)), configured);
            } catch (IOException e) {
                throw new UncheckedIOException("Can not load the agent model from " + dir, e);
            }
        }
        // Say it at boot, and say it in the same place whether it worked or not. The agent is configured only by
        // -Dares.*, and a deployment that passes no flags used to look exactly like a working one until someone played
        // a game and watched it do nothing (Heroku, 12/12). One grep decides: `heroku logs | grep POLICY`.
        if (models.isEmpty() && strongModels.isEmpty()) {
            boolean zero = Boolean.parseBoolean(System.getProperty("ares.seed.zero", "false"));
            System.out.println("[POLICY] NO MODEL LOADED: ares.agent.models=" + root + ", ares.agent.models2=" + strongRoot
                    + " - every decision falls back to the heuristic DecisionAgent"
                    + (zero ? " (EXPECTED: a --zero seed launch, see the [ZERO] line)"
                            : "; the JVM flags did not reach the process (see Procfile)"));
        } else {
            System.out.println("[POLICY] models=" + models.size() + " from " + root + ", strong=" + strongModels.size()
                    + " from " + strongRoot + ", layout=" + ObservationLayout.VERSION
                    + ", maxHeap=" + (Runtime.getRuntime().maxMemory() >> 20) + "m");
        }
    }

    private void loadInto(ConcurrentHashMap<DecisionType, MlpPhaseModel> target, String root, double configured) {
        try (var dirs = Files.list(Path.of(root))) {
            for (Path dir : dirs.filter(Files::isDirectory).toList()) {
                if (Files.exists(dir.resolve("model.json"))) {
                    MlpPhaseModel model = MlpPhaseModel.load(dir);
                    checkSchema(model);
                    target.put(model.decisionType(), model);
                    this.temperature = configured;
                }
            }
        } catch (IOException e) {
            throw new UncheckedIOException("Can not load the agent models from " + root, e);
        }
    }

    public void use(MlpPhaseModel newModel, double newTemperature) {
        checkSchema(newModel);
        if (newTemperature < 0) {
            throw new IllegalArgumentException("temperature must not be negative");
        }
        this.temperature = newTemperature;
        this.models.put(newModel.decisionType(), newModel);
    }

    private static void checkSchema(MlpPhaseModel model) {
        // A bundle written with `modelHash` is validated against what the model actually reads and answers; the menu cap
        // (file padding) is not part of it. An older bundle has only the full schema hash, so it stays strictly checked.
        if (model.modelHash() != null) {
            String expected = schema(model.decisionType()).modelHash();
            if (!expected.equals(model.modelHash())) {
                throw new IllegalStateException("The model was trained on data with the model hash " + model.modelHash()
                        + " but the current encoder produces " + expected
                        + ": the observation or the candidate features changed, the model must be trained again");
            }
            return;
        }
        String expected = schema(model.decisionType()).hash();
        if (!expected.equals(model.schemaHash())) {
            throw new IllegalStateException("The model was trained on data with the schema " + model.schemaHash()
                    + " but the current encoder produces " + expected + ": the observation changed, the model must be trained again");
        }
    }

    public void clear() {
        this.models.clear();
    }

    public boolean hasModel() {
        return !models.isEmpty();
    }

    public boolean hasStrongModel() {
        return !strongModels.isEmpty();
    }

    /** A per-type check: {@code opponentPick=POLICY} needs a PICK_PHASE head, not just any head. */
    public boolean hasModel(DecisionType type) {
        return models.containsKey(type);
    }

    /** The model set that would actually answer a decision for this player (strong set when present and requested). */
    public boolean hasAnsweringModel(DecisionType type, boolean strongAnswer) {
        return (strongAnswer && !strongModels.isEmpty() ? strongModels : models).containsKey(type);
    }

    public boolean hasStrongModel(DecisionType type) {
        return strongModels.containsKey(type);
    }

    /**
     * @return the index of the chosen candidate, or -1 when there is no model for this decision
     */
    public int choose(Decision decision) {
        return choose(decision, false);
    }

    /**
     * @param strongAnswer use the second model set ({@code ares.agent.models2}) when it has a model for this type
     * @return the index of the chosen candidate, or -1 when there is no model for this decision
     */
    /**
     * The policy's distribution over the candidates of this decision (softmax of its logits at unit temperature), or null when
     * there is no model for the type.
     * <p>
     * It is the PRIOR the tree search and the pruning need: today the policy only answers "which index", and a search that wants
     * to explore alternatives (or to skip the obviously hopeless ones) needs the whole distribution. Kept separate from
     * {@link #choose} so the flat search path is untouched.
     */
    public float[] probabilities(Decision decision, boolean strongAnswer) {
        MlpPhaseModel current = (strongAnswer && !strongModels.isEmpty() ? strongModels : models).get(decision.type());
        if (current == null) {
            return null;
        }
        float[] logits = current.logits(decision.observation(), decision.candidates());
        float best = Float.NEGATIVE_INFINITY;
        for (float logit : logits) {
            if (logit > best) {
                best = logit;
            }
        }
        float[] probabilities = new float[logits.length];
        double total = 0;
        for (int i = 0; i < logits.length; i++) {
            double weight = Math.exp(logits[i] - best);
            probabilities[i] = (float) weight;
            total += weight;
        }
        if (total <= 0) {
            return null;
        }
        for (int i = 0; i < probabilities.length; i++) {
            probabilities[i] /= (float) total;
        }
        return probabilities;
    }

    public int choose(Decision decision, boolean strongAnswer) {
        MlpPhaseModel current = (strongAnswer && !strongModels.isEmpty() ? strongModels : models).get(decision.type());
        if (current == null) {
            AgentPerfStats.recordFallback();
            return -1;
        }
        long started = System.nanoTime();
        float[] logits = current.logits(decision.observation(), decision.candidates());
        int chosen = pick(logits, temperature);
        AgentPerfStats.recordNeural(System.nanoTime() - started, decision.candidates().size());
        return chosen;
    }

    /** Hash of every decision type's schema: the encoder's own view, for tooling (model conversion, audit). */
    /**
     * The full schema of every decision type: the observation size and the candidate width can both grow when the encoder
     * learns a new feature, and offline conversion ({@code ml/pad_model.py}) needs both numbers, not only the hash.
     */
    public static java.util.Map<String, java.util.Map<String, Object>> schemaDetails() {
        java.util.Map<String, java.util.Map<String, Object>> result = new java.util.LinkedHashMap<>();
        for (DecisionType type : DecisionType.values()) {
            DecisionFile.Schema schema = schema(type);
            java.util.Map<String, Object> detail = new java.util.LinkedHashMap<>();
            detail.put("hash", schema.hash());
            detail.put("modelHash", schema.modelHash());
            detail.put("obsSize", schema.obsSize());
            detail.put("maxCandidates", schema.maxCandidates());
            detail.put("candidateFeatures", schema.candidateFeatures());
            result.put(type.name(), detail);
        }
        return result;
    }

    public static java.util.Map<String, String> schemaHashes() {
        java.util.Map<String, String> result = new java.util.LinkedHashMap<>();
        for (DecisionType type : DecisionType.values()) {
            result.put(type.name(), schema(type).hash());
        }
        return result;
    }

    /** Package-private so tooling (e.g. {@link SyntheticModelFactory}) can build a model of the current encoder. */
    static DecisionFile.Schema schema(DecisionType type) {
        return switch (type) {
            case PICK_PHASE -> PickPhaseDecisions.schema();
            case PICK_CORPORATION -> CorporationDecisions.schema();
            case MULLIGAN -> MulliganDecisions.schema();
            case DRAFT_CARDS, DISCARD_CARDS, SELL_CARDS, SELL_CARDS_LAST_ROUND -> HandCardDecisions.schema(type);
            case STANDARD_ACTION -> StandardActionDecisions.schema();
            case BUILD_CARD -> BuildCardDecisions.schema();
            case BUILD_PAYMENT -> BuildPaymentDecisions.schema();
            case BUILD_INPUT -> BuildInputDecisions.schema();
            case PERFORM_BLUE_ACTION -> BlueActionDecisions.schema();
            case BLUE_INPUT -> BlueInputDecisions.schema();
            case UNMI_RT -> UnmiRtDecisions.schema();
            case COLLECT_INCOME -> CollectIncomeDecisions.schema();
            case AFTERSTATE -> new DecisionFile.Schema(DecisionType.AFTERSTATE, ObservationBuilder.size(), 1, 1,
                    DecisionType.AFTERSTATE.observationLayout());
        };
    }

    static int pick(float[] logits, double temperature) {
        int best = 0;
        for (int i = 1; i < logits.length; i++) {
            if (logits[i] > logits[best]) {
                best = i;
            }
        }
        if (temperature <= 0 || logits.length == 1) {
            return best;
        }
        double[] weights = new double[logits.length];
        double total = 0;
        for (int i = 0; i < logits.length; i++) {
            weights[i] = Math.exp((logits[i] - logits[best]) / temperature);
            total += weights[i];
        }
        double x = ScopedRandom.nextDouble() * total;
        for (int i = 0; i < weights.length; i++) {
            x -= weights[i];
            if (x <= 0) {
                return i;
            }
        }
        return best;
    }
}
