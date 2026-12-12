package com.terraforming.ares.services.agent;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The hand block is MASKED in every shipped critic, and this test now guards that DESIGN instead of demanding its removal.
 * <p>
 * History: L211 measured the sufficiency hole (268 columns exactly zero - all `cards:in_my_hand_*`), and this test was red
 * by design until a hand-visible value existed. The decision went the other way: the hand-identity input is masked on
 * purpose (worth +1.6 honestly, L195; the hand block is masked in every critic, L296), because a card's identity is the value
 * net's job through the state, not a printed-points shortcut (L663). So the invariant is the OPPOSITE of the old one: no
 * shipped critic may react to the hand bit. If one does, the mask was removed (or a model was trained hand-visible), and
 * that is a decision for the record - not a silent change.
 */
class CriticHandBlindnessTest {

    private static final Path MODELS = Path.of("D:/ares/bundles/2026-11-27_five_it1/models");
    // The mulligan critic is deliberately NOT in this list: it ranks a HAND, so it is trained unmasked (KNOWLEDGE §1:
    // "masked margin trio ... + mulligan (10k, unmasked)"), and a reaction to the hand bit is its job. The masked bricks are
    // the value trio and the phase critic.
    private static final List<String> CRITICS = List.of("value_1", "value_2", "value_3", "phase");

    @Test
    void everyShippedCriticIsBlindToTheHandByDesign() throws Exception {
        int bit = -1;
        List<String> names = ObservationBuilder.names();
        for (int i = 0; i < names.size(); i++) {
            if (names.get(i).startsWith("cards:in_my_hand_")) {
                bit = i;
                break;
            }
        }
        Assumptions.assumeTrue(bit >= 0, "the encoder has no hand-identity block");

        List<String> sighted = new ArrayList<>();
        int checked = 0;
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
            checked++;
            if (Math.abs(delta) >= 1e-6) {
                sighted.add(name + " (dV=" + delta + ")");
            }
        }
        Assumptions.assumeTrue(checked > 0, "no shipped critic matches this encoder's width - the mask is not testable here");
        assertTrue(sighted.isEmpty(),
                "critics that react to the hand bit: " + sighted + ". The hand block is masked by design (L195/L296); a "
                        + "reaction means the mask was removed or a hand-visible model was shipped without a row in the record.");
    }
}
