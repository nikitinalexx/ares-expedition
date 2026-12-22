package com.terraforming.ares.services.agent;

import com.terraforming.ares.model.Player;
import org.springframework.stereotype.Service;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeSet;

/**
 * Opening-hand card ranker for the mulligan.
 *
 * <p>The weights are the L2-regularised logistic coefficients (lambda=1.0) fitted on own-lineage self-play opening
 * hands from {@code triple_parent_selfplay_18k_l1288}: 36,000 seats, target game win (margin>0), features the 268
 * project-card hand-presence columns. Weights are centred to deck mean zero, so an average replacement card has weight
 * zero. The ranker is a RULE on the player, not a learned neural head: it removes the worst cards below a threshold,
 * capped at five per hand (adopted via L1359 powered cell, threshold 0.0/cap5). The neural MULLIGAN policy/critic remain untouched and still receive the recorded rows.
 *
 * <p>Properties (read per call so tests/cells can vary them):
 * <ul>
 *   <li>{@code ares.agent.mulligan.ranker} (default true): enable the ranker for both agent seats when the bundle loads
 *       a MULLIGAN policy head; a model-free test/legacy seat keeps its old path.</li>
 *   <li>{@code ares.agent.mulligan.ranker2} (blank = inherit): optional per-AGENT_V2 override, used for paired
 *       ranker-vs-STOP pilots.</li>
 *   <li>{@code ares.agent.mulligan.rankerThreshold} (default 0.0): discard a card when its centred weight is below
 *       this value.</li>
 *   <li>{@code ares.agent.mulligan.rankerMaxDiscards} (default 5): maximum cards discarded per opening hand.</li>
 *   <li>{@code ares.agent.mulligan.rankerThreshold2} / {@code ares.agent.mulligan.rankerMaxDiscards2} (blank =
 *       inherit): optional per-AGENT_V2 overrides, paired pilots of alternative mulligan aggression.</li>
 *   <li>{@code ares.agent.mulligan.rankerWeights} / {@code ares.agent.mulligan.rankerWeights2} (blank = inherit):
 *       optional filesystem path to an alternative ranker TSV in the bundled format (268 card weights plus an
 *       intercept in a comment line), with the same per-AGENT_V2 override contract as the other ranker properties.
 *       Default blank uses the bundled own-lineage weights resource; fail-loud if a supplied file is missing/malformed.</li>
 * </ul>
 */
@Service
public class MulliganRanker {
    private static final String RESOURCE = "/agent/mulligan_ranker.tsv";

    private static final class WeightSet {
        final Map<Integer, Double> weights;
        final double intercept;
        final int cards;

        WeightSet(Map<Integer, Double> weights, double intercept, int cards) {
            this.weights = weights;
            this.intercept = intercept;
            this.cards = cards;
        }
    }

    private final WeightSet bundled;
    private final Map<String, WeightSet> externalSets = new java.util.concurrent.ConcurrentHashMap<>();

    public MulliganRanker() {
        this.bundled = loadBundled();
    }

    private WeightSet loadBundled() {
        try (InputStream in = MulliganRanker.class.getResourceAsStream(RESOURCE)) {
            if (in == null) {
                throw new IllegalStateException("Mulligan ranker resource is missing: " + RESOURCE);
            }
            try (BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
                return parse(reader, RESOURCE);
            }
        } catch (IOException | NumberFormatException e) {
            throw new IllegalStateException("Cannot load mulligan ranker " + RESOURCE, e);
        }
    }

    private WeightSet loadExternal(String path) {
        WeightSet cached = externalSets.get(path);
        if (cached != null) {
            return cached;
        }
        try (BufferedReader reader = java.nio.file.Files.newBufferedReader(java.nio.file.Path.of(path), StandardCharsets.UTF_8)) {
            WeightSet parsed = parse(reader, path);
            externalSets.put(path, parsed);
            return parsed;
        } catch (IOException | NumberFormatException e) {
            throw new IllegalStateException("Cannot load mulligan ranker weights file " + path, e);
        }
    }

    private static WeightSet parse(BufferedReader reader, String source) throws IOException {
        Map<Integer, Double> weights = new HashMap<>();
        double fittedIntercept = Double.NaN;
        int cards = 0;
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.isBlank()) {
                continue;
            }
            if (line.startsWith("#")) {
                int marker = line.indexOf("intercept ");
                if (marker >= 0) {
                    fittedIntercept = Double.parseDouble(line.substring(marker + "intercept ".length()).trim());
                }
                continue;
            }
            String[] parts = line.split("\t");
            if (parts.length != 3) {
                throw new IllegalStateException("Malformed mulligan ranker line in " + source + ": " + line);
            }
            int id = Integer.parseInt(parts[0]);
            double weight = Double.parseDouble(parts[2]);
            if (!Double.isFinite(weight)) {
                throw new IllegalStateException("Non-finite mulligan weight for card " + id + " in " + source);
            }
            if (weights.put(id, weight) != null) {
                throw new IllegalStateException("Duplicate mulligan weight for card " + id + " in " + source);
            }
            cards++;
        }
        if (cards != 268) {
            throw new IllegalStateException("Mulligan ranker expects 268 card weights, loaded " + cards + " from " + source);
        }
        if (!Double.isFinite(fittedIntercept)) {
            throw new IllegalStateException("Mulligan ranker " + source + " has no fitted intercept");
        }
        return new WeightSet(weights, fittedIntercept, cards);
    }

    private String weightsPath(Player player) {
        String override = player != null
                && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                ? System.getProperty("ares.agent.mulligan.rankerWeights2", "").trim()
                : "";
        String value = override.isEmpty()
                ? System.getProperty("ares.agent.mulligan.rankerWeights", "").trim()
                : override;
        return value;
    }

    private WeightSet weightSet(Player player) {
        String path = weightsPath(player);
        return path.isEmpty() ? bundled : loadExternal(path);
    }

    public int size() {
        return bundled.cards;
    }

    public double intercept() {
        return bundled.intercept;
    }

    /** Bundled weights (diagnostics/tests); decision paths use {@link #weightOf(int, Player)} for per-seat overrides. */
    public double weightOf(int cardId) {
        Double weight = bundled.weights.get(cardId);
        if (weight == null) {
            throw new IllegalStateException("Mulligan ranker has no weight for card id " + cardId);
        }
        return weight;
    }

    /** Weight for the given seat, honouring rankerWeights/rankerWeights2 path overrides (blank = bundled). */
    public double weightOf(int cardId, Player player) {
        Double weight = weightSet(player).weights.get(cardId);
        if (weight == null) {
            throw new IllegalStateException("Mulligan ranker has no weight for card id " + cardId);
        }
        return weight;
    }

    public boolean enabled(Player player) {
        boolean global = Boolean.parseBoolean(System.getProperty("ares.agent.mulligan.ranker", "true"));
        if (player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2) {
            String second = System.getProperty("ares.agent.mulligan.ranker2", "").trim();
            if (!second.isEmpty()) {
                return Boolean.parseBoolean(second);
            }
        }
        return global;
    }

    /**
     * Forced discard rule (DISCARD_CARDS only): drop the lowest-ranked remaining card first, using the same
     * own-lineage card weights as the opening-hand ranker. Default OFF; {@code -Dares.agent.mulligan.ranker} still
     * gates the loaded-bundle path, and {@code ares.agent.discard.ranker2} is the optional AGENT_V2 paired control.
     */
    public boolean discardRankerEnabled(Player player) {
        boolean global = Boolean.parseBoolean(System.getProperty("ares.agent.discard.ranker", "false"));
        if (player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2) {
            String second = System.getProperty("ares.agent.discard.ranker2", "").trim();
            if (!second.isEmpty()) {
                return Boolean.parseBoolean(second);
            }
        }
        return global;
    }

    /** Forced/revealed card-set discard rule (DRAFT_CARDS only), same default-OFF and AGENT_V2 override contract. */
    public boolean draftRankerEnabled(Player player) {
        boolean global = Boolean.parseBoolean(System.getProperty("ares.agent.draft.ranker", "false"));
        if (player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2) {
            String second = System.getProperty("ares.agent.draft.ranker2", "").trim();
            if (!second.isEmpty()) {
                return Boolean.parseBoolean(second);
            }
        }
        return global;
    }

    /**
     * Picks the lowest-weight card candidate of a DISCARD_CARDS decision (no STOP candidate exists for a forced
     * discard). The decision's candidates are the remaining cards of the hand/pool, so repeated calls drop the
     * worst card, then the next worst, up to the number the engine requires.
     */
    public int chooseDiscardIndex(Decision decision, Player player) {
        return chooseLowestWeightIndex(decision, player, "DISCARDRANK");
    }

    /** Same lowest-weight rule for DRAFT_CARDS (discard the worst revealed cards first). */
    public int chooseDraftIndex(Decision decision, Player player) {
        return chooseLowestWeightIndex(decision, player, "DRAFTRANK");
    }

    private int chooseLowestWeightIndex(Decision decision, Player player, String tag) {
        int worstIndex = -1;
        double worstWeight = Double.POSITIVE_INFINITY;
        for (int i = 0; i < decision.candidates().size(); i++) {
            int id = decision.candidates().get(i).id();
            if (id == CardFeatures.STOP_ID) {
                continue;
            }
            double weight = weightOf(id, player);
            if (weight < worstWeight) {
                worstWeight = weight;
                worstIndex = i;
            }
        }
        if (worstIndex < 0) {
            throw new IllegalStateException(decision.type() + " decision has no card candidate");
        }
        if (Boolean.parseBoolean(System.getProperty("ares.seed.debug", "false"))) {
            System.out.println("[" + tag + "] diff=" + player.getDifficulty()
                    + " candidates=" + decision.candidates().size()
                    + " chosen=" + decision.candidates().get(worstIndex).id()
                    + " weight=" + String.format(java.util.Locale.ROOT, "%.4f", worstWeight));
        }
        return worstIndex;
    }

    public double threshold() {
        return threshold(null);
    }

    public double threshold(Player player) {
        String override = player != null
                && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                ? System.getProperty("ares.agent.mulligan.rankerThreshold2", "").trim()
                : "";
        String value = override.isEmpty()
                ? System.getProperty("ares.agent.mulligan.rankerThreshold", "0.0")
                : override;
        return Double.parseDouble(value);
    }

    public int maxDiscards() {
        return maxDiscards(null);
    }

    public int maxDiscards(Player player) {
        String override = player != null
                && player.getDifficulty() == com.terraforming.ares.model.PlayerDifficulty.AGENT_V2
                ? System.getProperty("ares.agent.mulligan.rankerMaxDiscards2", "").trim()
                : "";
        String value = override.isEmpty()
                ? System.getProperty("ares.agent.mulligan.rankerMaxDiscards", "5")
                : override;
        int max = Integer.parseInt(value);
        if (max < 0 || max > 8) {
            throw new IllegalArgumentException("ares.agent.mulligan.rankerMaxDiscards must be 0..8, got " + max);
        }
        return max;
    }

    /**
     * Picks the next candidate of a MULLIGAN decision: the remaining card with the lowest centred weight when it is
     * below the threshold and the per-hand cap is not reached, otherwise STOP. The decision's candidate list already
     * contains only the remaining (not yet queued) cards plus STOP, so the number already discarded is
     * handSize - remainingCardCandidates.
     */
    public int chooseIndex(Decision decision, Player player) {
        int stopIndex = -1;
        int worstIndex = -1;
        double worstWeight = Double.POSITIVE_INFINITY;
        int remainingCards = 0;
        for (int i = 0; i < decision.candidates().size(); i++) {
            int id = decision.candidates().get(i).id();
            if (id == MulliganDecisions.STOP) {
                stopIndex = i;
                continue;
            }
            remainingCards++;
            double weight = weightOf(id, player);
            if (weight < worstWeight) {
                worstWeight = weight;
                worstIndex = i;
            }
        }
        if (stopIndex < 0) {
            throw new IllegalStateException("MULLIGAN decision has no STOP candidate");
        }
        int alreadyDiscarded = Math.max(0, player.getHand().getCards().size() - remainingCards);
        int chosen;
        if (alreadyDiscarded >= maxDiscards(player)) {
            chosen = stopIndex;
        } else if (worstIndex >= 0 && worstWeight < threshold(player)) {
            chosen = worstIndex;
        } else {
            chosen = stopIndex;
        }
        if (Boolean.parseBoolean(System.getProperty("ares.seed.debug", "false"))) {
            int chosenId = decision.candidates().get(chosen).id();
            double chosenWeight = chosenId == MulliganDecisions.STOP ? Double.NaN : weightOf(chosenId, player);
            System.out.println("[MULLRANK] diff=" + player.getDifficulty() + " remaining=" + remainingCards
                    + " already=" + alreadyDiscarded + " threshold=" + threshold(player)
                    + " chosen=" + chosenId + " weight=" + String.format(java.util.Locale.ROOT, "%.4f", chosenWeight));
        }
        return chosen;
    }

    /** Exposed for diagnostics/tests: sorted card ids (ascending) whose weight is below the given threshold. */
    public TreeSet<Integer> cardsBelow(double threshold) {
        TreeSet<Integer> ids = new TreeSet<>();
        for (Map.Entry<Integer, Double> entry : bundled.weights.entrySet()) {
            if (entry.getValue() < threshold) {
                ids.add(entry.getKey());
            }
        }
        return ids;
    }
}
