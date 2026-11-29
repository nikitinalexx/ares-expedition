package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The sufficiency hole L211 names, as a test over EVERY shipped critic: the value's input has 268 columns exactly zero
 * - all of them `cards:in_my_hand_*` - so the critic cannot tell WHICH cards the player holds. That makes the search
 * blind on every menu whose action IS the card (MULLIGAN, DRAFT_CARDS, DISCARD_CARDS, SELL_CARDS,
 * SELL_CARDS_LAST_ROUND), on the card-choice sub-decisions of BUILD_INPUT/BLUE_INPUT (a Mars University discard, a
 * blue-action hand discard), and on the phase-5 choice, which asks the value whether the draft is worth it.
 * <p>
 * RED by design until a hand-visible value with the owner's decay property (L211) is trained, or the search is disabled
 * on those types. It fails with the list of blind critics, not with a silent zero.
 */
class CriticHandBlindnessTest {

    private static final Path MODELS = Path.of("D:/ares/bundles/2026-11-27_five_it1/models");
    private static final List<String> CRITICS = List.of("value_1", "value_2", "value_3", "mulligan", "phase");

    @Test
    void everyShippedCriticCanSeeWhichCardIsInHand() throws Exception {
        int bit = -1;
        List<String> names = ObservationBuilder.names();
        for (int i = 0; i < names.size(); i++) {
            if (names.get(i).startsWith("cards:in_my_hand_")) {
                bit = i;
                break;
            }
        }
        Assumptions.assumeTrue(bit >= 0, "the encoder has no hand-identity block");

        List<String> blind = new ArrayList<>();
        for (String name : CRITICS) {
            Path dir = MODELS.resolve(name);
            if (!Files.exists(dir.resolve("model.json"))) {
                continue;
            }
            MlpValueModel model = MlpValueModel.load(dir);
            if (model.obsSize() != ObservationBuilder.size()) {
                continue;
            }
            float[] without = new float[ObservationBuilder.size()];
            float[] with = without.clone();
            with[bit] = 1f;
            float delta = model.logit(with) - model.logit(without);
            if (Math.abs(delta) < 1e-6) {
                blind.add(name + " (dV=" + delta + ")");
            }
        }
        assertTrue(blind.isEmpty(),
                "blind critics: " + blind + ". Toggling a card in hand changes their logit by zero, so the search on "
                        + "MULLIGAN/DRAFT/DISCARD/SELL, the card-choice inputs and the phase-5 choice cannot rank the "
                        + "cards. Train a hand-visible value with the decay property (L211) or disable the search on "
                        + "those types.");
    }
}
