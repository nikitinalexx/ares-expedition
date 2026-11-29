package com.terraforming.ares.services.ai.advanced;

import com.terraforming.ares.dataset.MarsPlayerRow;
import com.terraforming.ares.services.ai.AiConstants;
import com.terraforming.ares.services.ai.advanced.features.hand.AllHandCardsFeature;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The minimal hand-visibility comparison (owner's question, 29/11): does a benchmark see WHICH cards are in hand?
 * <p>
 * NETWORK_V2 encodes the exact hand: `CompleteHandEncoder` includes `AllHandCardsFeature`, whose `_hand` flags live at
 * `AiConstants.HAND_BIT_MASKS_OFFSET + INDEX_BY_CLASS`. The old NETWORK's `MarsPlayerRow` has a hand COUNT (`cards`), the
 * played blue cards (`blueCardsList`) and a few effect counters, but no per-card hand list - its phase-5 "hand value" is
 * the per-card build projection (`countBadCards`), not an input flag.
 */
class NetworkHandVisibilityTest {

    @Test
    void networkV2HasPerCardHandFlags() {
        assertTrue(AllHandCardsFeature.FEATURE_NAMES.size() > 200,
                "the hand block should cover the card pool, not a handful");
        assertTrue(AllHandCardsFeature.FEATURE_NAMES.contains("AiCentral_hand"),
                "the exact card AiCentral is a flag");
        assertTrue(CompleteHandEncoder.GENERIC_HAND_FEATURES.stream()
                        .anyMatch(block -> block instanceof AllHandCardsFeature),
                "the encoder must actually include the hand block");
        assertTrue(AiConstants.HAND_BIT_MASKS_OFFSET > 0,
                "the hand flags start at a dedicated offset");
    }

    @Test
    void theOldNetworkInputHasNoPerCardHand() throws Exception {
        assertEquals(float.class, MarsPlayerRow.class.getDeclaredField("cards").getType(),
                "the old NETWORK sees a hand COUNT, not the identity");
        assertTrue(List.class.isAssignableFrom(MarsPlayerRow.class.getDeclaredField("blueCardsList").getType()),
                "the only card list is the PLAYED blue cards, not the hand");
        assertThrows(NoSuchFieldException.class, () -> MarsPlayerRow.class.getDeclaredField("hand"),
                "there must be no per-card hand list; if one is added, update the claim");
    }
}
