package com.terraforming.ares.services.agent;

import com.terraforming.ares.EngineTestBase;
import com.terraforming.ares.cards.blue.BlueCard;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.CardCollectableResource;
import org.junit.jupiter.api.Test;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Which card resources the observation can see (29/11 representation review's defect #4: the table resource list is
 * CURATED - 18 names in NETWORK_V2's encoder, 4 count columns in this agent's vector - so a card outside the list is
 * invisible and nothing complains).
 * <p>
 * A resource that changes a card's worth must have a column: an animal on Zoos is a point, a microbe on RegolithEaters is
 * a usable action. This test enumerates every blue card the player can actually build (BASE + DISCOVERY) and fails when
 * a resource-bearing card is not in the accounted set - so a NEW card cannot silently disappear from the value's view.
 * <p>
 * The four cards below hold a resource but are deliberately NOT counted: Penguins/Pets/CommunicationCenter belong to the
 * EXPERIMENTAL expansion (never played), BuffedBirds is the buffed reskin of Birds and shares its column.
 */
class TableResourceCoverageTest extends EngineTestBase {

    /** The playable blue cards whose collected resource is visible in the observation. */
    private static final Set<String> ACCOUNTED = new LinkedHashSet<>(List.of(
            // animals - 8 counters
            "Birds", "FilterFeeders", "Fish", "Livestock", "Zoos", "EcologicalZone", "Herbivores", "SmallAnimals",
            // microbes - 9 counters
            "AnaerobicMicroorganisms", "Decomposers", "DecomposingFungus", "GhgProductionBacteria",
            "NitriteReductingBacteria", "RegolithEaters", "SelfReplicatingBacteria", "Tardigrades",
            "BacterialAggregates",
            // science - 2 counters (PhysicsComplex's points, FibrousCompositeMaterial's income)
            "PhysicsComplex", "FibrousCompositeMaterial"));

    @Test
    void everyPlayableResourceCardHasACounter() {
        Set<String> found = new LinkedHashSet<>();
        for (Class<? extends Card> type : PlayableCards.BLUE) {
            if (!BlueCard.class.isAssignableFrom(type)) {
                continue;
            }
            CardCollectableResource resource = resourceOf(type);
            if (resource != null && resource != CardCollectableResource.NONE) {
                found.add(type.getSimpleName());
            }
        }
        Set<String> unaccounted = new LinkedHashSet<>(found);
        unaccounted.removeAll(ACCOUNTED);
        assertTrue(unaccounted.isEmpty(),
                "resource-bearing playable cards with no counter in the observation: " + unaccounted
                        + " - either add a column or record why the resource cannot matter");
        // The other direction is NOT asserted: Zoos, BacterialAggregates and FibrousCompositeMaterial hold their resource
        // through an effect, not getCollectableResource(), so an accounted card can legitimately be absent from ound.
        assertEquals(19, ACCOUNTED.size(), "8 animal + 9 microbe + 2 science counters");
    }

    private CardCollectableResource resourceOf(Class<? extends Card> type) {
        try {
            Card card = type.getDeclaredConstructor(int.class).newInstance(0);
            return ((BlueCard) card).getCollectableResource();
        } catch (ReflectiveOperationException e) {
            throw new AssertionError("cannot instantiate " + type.getSimpleName() + " to read its resource: " + e);
        }
    }
}
