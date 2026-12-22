package com.terraforming.ares.services.agent;

import com.terraforming.ares.model.Deck;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The own-lineage opening-hand ranker: weights load, worst cards go first, cap and threshold stop it. */
class MulliganRankerTest {

    private static Decision decision(List<Integer> remaining) {
        List<Candidate> candidates = new ArrayList<>();
        for (Integer id : remaining) {
            candidates.add(new Candidate(id, new float[1]));
        }
        candidates.add(new Candidate(MulliganDecisions.STOP, new float[1]));
        return new Decision(DecisionType.MULLIGAN, "player", new float[0], candidates);
    }

    private static Player playerWithHand(List<Integer> hand, PlayerDifficulty difficulty) {
        return Player.builder()
                .hand(Deck.builder().cards(new LinkedList<>(hand)).build())
                .difficulty(difficulty)
                .build();
    }

    @Test
    void weightsLoadAndWorstCardsAreDiscardedUpToTheCap() {
        MulliganRanker ranker = new MulliganRanker();
        assertEquals(268, ranker.size());
        assertEquals(-0.3027, ranker.weightOf(317), 1e-3, "Imported Construction Crews is strongly negative");
        assertTrue(ranker.weightOf(317) < ranker.threshold());

        List<Integer> hand = new ArrayList<>(List.of(317, 307, 198, 45, 42, 177, 204, 200));
        Player player = playerWithHand(hand, PlayerDifficulty.AGENT);
        List<Integer> remaining = new ArrayList<>(hand);
        while (remaining.size() > hand.size() - ranker.maxDiscards()) {
            Decision d = decision(remaining);
            int index = ranker.chooseIndex(d, player);
            int chosen = d.candidates().get(index).id();
            assertNotEquals(MulliganDecisions.STOP, chosen, "a card below threshold must still be discarded");
            double min = remaining.stream().mapToDouble(ranker::weightOf).min().orElseThrow();
            assertEquals(min, ranker.weightOf(chosen), 1e-9, "the worst remaining card goes first");
            remaining.remove(Integer.valueOf(chosen));
        }
        Decision capped = decision(remaining);
        assertEquals(MulliganDecisions.STOP, capped.candidates().get(ranker.chooseIndex(capped, player)).id(),
                "the per-hand cap must stop the mulligan");
    }

    @Test
    void aGoodHandStopsWithoutDiscarding() {
        MulliganRanker ranker = new MulliganRanker();
        int good = 3; // Advanced Screening Technology, weight +0.9858
        assertTrue(ranker.weightOf(good) > 0);
        Decision d = decision(List.of(good));
        Player player = playerWithHand(List.of(good), PlayerDifficulty.AGENT);
        assertEquals(MulliganDecisions.STOP, d.candidates().get(ranker.chooseIndex(d, player)).id());
    }

    @Test
    void secondSeatOverrideCanChangeThresholdForPairedMulliganPilots() {
        MulliganRanker ranker = new MulliganRanker();
        List<Integer> hand = new ArrayList<>(List.of(317));
        Player agent = playerWithHand(hand, PlayerDifficulty.AGENT);
        Player agentV2 = playerWithHand(hand, PlayerDifficulty.AGENT_V2);
        String prevT = System.getProperty("ares.agent.mulligan.rankerThreshold");
        String prevT2 = System.getProperty("ares.agent.mulligan.rankerThreshold2");
        String prevC = System.getProperty("ares.agent.mulligan.rankerMaxDiscards");
        String prevC2 = System.getProperty("ares.agent.mulligan.rankerMaxDiscards2");
        try {
            System.clearProperty("ares.agent.mulligan.rankerThreshold");
            System.clearProperty("ares.agent.mulligan.rankerMaxDiscards");
            System.setProperty("ares.agent.mulligan.rankerThreshold2", "-1.0");
            System.setProperty("ares.agent.mulligan.rankerMaxDiscards2", "2");
            assertEquals(0.0, ranker.threshold(agent), 1e-9);
            assertEquals(-1.0, ranker.threshold(agentV2), 1e-9);
            assertEquals(5, ranker.maxDiscards(agent));
            assertEquals(2, ranker.maxDiscards(agentV2));
            Decision d = decision(List.of(317));
            assertEquals(317, d.candidates().get(ranker.chooseIndex(d, agent)).id(),
                    "AGENT with default threshold 0.0 discards the negative-weight card");
            assertEquals(MulliganDecisions.STOP, d.candidates().get(ranker.chooseIndex(d, agentV2)).id(),
                    "AGENT_V2 threshold override -1.0 keeps the same card");
        } finally {
            restore("ares.agent.mulligan.rankerThreshold", prevT);
            restore("ares.agent.mulligan.rankerThreshold2", prevT2);
            restore("ares.agent.mulligan.rankerMaxDiscards", prevC);
            restore("ares.agent.mulligan.rankerMaxDiscards2", prevC2);
        }
    }

    @Test
    void discardRankerPicksLowestWeightCardAndHonoursSecondSeatOverride() {
        MulliganRanker ranker = new MulliganRanker();
        List<Candidate> candidates = new ArrayList<>();
        for (int id : new int[]{3, 317, 5}) { // +0.986, -0.303, +0.184
            candidates.add(new Candidate(id, new float[1]));
        }
        Decision d = new Decision(DecisionType.DISCARD_CARDS, "player", new float[0], candidates);
        Player agent = playerWithHand(List.of(3, 317, 5), PlayerDifficulty.AGENT);
        Player agentV2 = playerWithHand(List.of(3, 317, 5), PlayerDifficulty.AGENT_V2);
        String pGlobal = System.getProperty("ares.agent.discard.ranker");
        String pSecond = System.getProperty("ares.agent.discard.ranker2");
        String pDraft = System.getProperty("ares.agent.draft.ranker");
        String pDraft2 = System.getProperty("ares.agent.draft.ranker2");
        try {
            System.clearProperty("ares.agent.discard.ranker");
            System.clearProperty("ares.agent.discard.ranker2");
            System.clearProperty("ares.agent.draft.ranker");
            System.clearProperty("ares.agent.draft.ranker2");
            assertFalse(ranker.discardRankerEnabled(agent), "discard ranker is default OFF");
            System.setProperty("ares.agent.discard.ranker", "true");
            assertTrue(ranker.discardRankerEnabled(agent));
            System.setProperty("ares.agent.discard.ranker2", "false");
            assertTrue(ranker.discardRankerEnabled(agent), "global stays ON for AGENT");
            assertFalse(ranker.discardRankerEnabled(agentV2), "ranker2=false is the paired control");
            assertEquals(317, d.candidates().get(ranker.chooseDiscardIndex(d, agent)).id(),
                    "worst remaining card is discarded first");
            assertFalse(ranker.draftRankerEnabled(agent), "draft ranker is default OFF");
            System.setProperty("ares.agent.draft.ranker", "true");
            System.setProperty("ares.agent.draft.ranker2", "false");
            assertTrue(ranker.draftRankerEnabled(agent));
            assertFalse(ranker.draftRankerEnabled(agentV2));
            Decision draft = new Decision(DecisionType.DRAFT_CARDS, "player", new float[0], candidates);
            assertEquals(317, draft.candidates().get(ranker.chooseDraftIndex(draft, agent)).id());
        } finally {
            restore("ares.agent.discard.ranker", pGlobal);
            restore("ares.agent.discard.ranker2", pSecond);
            restore("ares.agent.draft.ranker", pDraft);
            restore("ares.agent.draft.ranker2", pDraft2);
        }
    }

    @Test
    void secondSeatCanUseAlternateRankerWeightsFile() throws Exception {
        Path file = Files.createTempFile("ranker-alt-", ".tsv");
        StringBuilder text = new StringBuilder("# test alt weights intercept -0.010000\n");
        for (int id = 1; id <= 268; id++) {
            double weight = id == 1 ? -2.0 : (id == 2 ? 1.0 : 0.0);
            text.append(id).append("\tCard").append(id).append("\t")
                    .append(String.format(java.util.Locale.ROOT, "%.8f", weight)).append("\n");
        }
        Files.writeString(file, text.toString());
        MulliganRanker ranker = new MulliganRanker();
        Player agent = playerWithHand(List.of(1, 2), PlayerDifficulty.AGENT);
        Player agentV2 = playerWithHand(List.of(1, 2), PlayerDifficulty.AGENT_V2);
        String previous = System.getProperty("ares.agent.mulligan.rankerWeights2");
        try {
            System.clearProperty("ares.agent.mulligan.rankerWeights");
            System.setProperty("ares.agent.mulligan.rankerWeights2", file.toString());
            assertEquals(-2.0, ranker.weightOf(1, agentV2), 1e-9, "alt file weight reaches AGENT_V2");
            assertEquals(ranker.weightOf(1), ranker.weightOf(1, agent), 1e-12, "AGENT keeps bundled weights");
            Decision d = decision(List.of(1, 2));
            assertEquals(1, d.candidates().get(ranker.chooseIndex(d, agentV2)).id(),
                    "alt file marks card 1 as the worst card");
            System.setProperty("ares.agent.mulligan.rankerWeights2", file + ".missing");
            assertThrows(IllegalStateException.class, () -> ranker.weightOf(1, agentV2),
                    "a missing weights file must fail loud");
        } finally {
            restore("ares.agent.mulligan.rankerWeights2", previous);
            System.clearProperty("ares.agent.mulligan.rankerWeights");
            Files.deleteIfExists(file);
        }
    }

    private static void restore(String key, String value) {
        if (value == null) {
            System.clearProperty(key);
        } else {
            System.setProperty(key, value);
        }
    }

    @Test
    void secondSeatOverrideCanDisableRankerForPairedPilot() {
        MulliganRanker ranker = new MulliganRanker();
        Player agent = playerWithHand(List.of(317), PlayerDifficulty.AGENT);
        Player agentV2 = playerWithHand(List.of(317), PlayerDifficulty.AGENT_V2);
        String previous = System.getProperty("ares.agent.mulligan.ranker2");
        try {
            System.clearProperty("ares.agent.mulligan.ranker");
            System.clearProperty("ares.agent.mulligan.ranker2");
            assertTrue(ranker.enabled(agent));
            assertTrue(ranker.enabled(agentV2));
            System.setProperty("ares.agent.mulligan.ranker2", "false");
            assertTrue(ranker.enabled(agent), "global ranker remains active for AGENT");
            assertFalse(ranker.enabled(agentV2), "ranker2=false gives the paired STOP control");
        } finally {
            if (previous == null) {
                System.clearProperty("ares.agent.mulligan.ranker2");
            } else {
                System.setProperty("ares.agent.mulligan.ranker2", previous);
            }
            System.clearProperty("ares.agent.mulligan.ranker");
        }
    }
}
