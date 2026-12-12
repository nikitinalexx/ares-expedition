package com.terraforming.ares.services.agent.tree;

import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The line tree's bookkeeping, without the engine: the two bugs of 08/12 were exactly here, and both were invisible to a
 * 4 000-game measurement, which is why the record credited a dead flag with a win (L279).
 *
 * <p>Bug 1: {@code backup} cleared the path list while {@code root()} read {@code pathList.get(0)} - so the root was always null.
 * Bug 2: a new driver was built per line, so even with a surviving root no visit would ever add up.
 */
class TreeDriverTest {

    private static final Player ME = Player.builder().uuid("u").build();

    private static Decision menu(int... ids) {
        List<Candidate> candidates = new ArrayList<>();
        for (int id : ids) {
            candidates.add(new Candidate(id, new float[0]));
        }
        return new Decision(DecisionType.BUILD_CARD, "u", new float[0], candidates);
    }

    @Test
    void visitsAccumulateAcrossTheLinesOfOneDecision() {
        Decision decision = menu(1, 2, 3);
        float[] prior = {0.5f, 0.3f, 0.2f};
        TreeDriver driver = new TreeDriver(d -> prior, "u", 2, 3, 0.5f, 0f);
        int lines = 8;
        for (int line = 0; line < lines; line++) {
            driver.chooseIndex(decision, ME);
            driver.backup(0.1f * line);
        }
        assertNotNull(driver.root(), "the root must survive backup - the old code cleared the path and root() read null");
        assertEquals(lines, driver.root().totalVisits(), "every line must add one visit to the root's candidates");
    }

    @Test
    void aDifferentMenuDoesNotInheritTheRootsVisits() {
        float[] prior = {0.5f, 0.3f, 0.2f};
        TreeDriver driver = new TreeDriver(d -> prior, "u", 2, 3, 0.5f, 0f);
        driver.chooseIndex(menu(1, 2, 3), ME);
        driver.backup(0.5f);
        assertEquals(-1, driver.chooseIndex(menu(4, 5, 6), ME),
                "a root reused for a different menu would credit values to the wrong candidates");
    }

    @Test
    void aSeededCandidateStartsFromItsOwnValueNotFromTheCurrentPosition() {
        Decision decision = menu(1, 2, 3);
        float[] prior = {0.2f, 0.2f, 0.6f};
        // V(after) says candidate 2 is the best; the policy's prior says candidate 3. Without seeds the prior would win.
        Map<Integer, Float> seeds = Map.of(1, -1f, 2, 2f, 3, 0f);
        TreeDriver driver = new TreeDriver(d -> prior, "u", 2, 3, 0f, -5f, seeds);
        driver.chooseIndex(decision, ME);
        TreeNode root = driver.root();
        assertNotNull(root);
        int best = root.best();
        assertTrue(best >= 0, "a seeded root must have a best candidate");
        assertEquals(2, decision.candidates().get(root.candidateAt(best)).id(),
                "the one-ply value must decide before any line has been run");
    }

    @Test
    void thePrunedShareIsReported() {
        float[] prior = {0.5f, 0.3f, 0.2f};
        TreeDriver driver = new TreeDriver(d -> prior, "u", 2, 2, 0.5f, 0f);   // breadth 2 of 3 candidates
        driver.chooseIndex(menu(1, 2, 3), ME);
        assertEquals(3, driver.rootMenuSize());
        assertEquals(2, driver.rootKept());
        assertEquals(1, driver.rootPruned());
    }

    @Test
    void aChildMenuThatChangedBetweenLinesIsLeftToThePolicy() {
        // The crash of 08/12: a child node was built from one determinised world (six build candidates) and reused on a later
        // line whose menu was a different one (four candidates), so the driver returned an index past the end of the menu and
        // the engine refused the game ("Agent chose 10 out of 6 candidates of BUILD_CARD"). A changed menu must stop the line.
        float[] prior = {0.5f, 0.3f, 0.2f};
        TreeDriver driver = new TreeDriver(d -> prior, "u", 2, 3, 0.5f, 0f);
        int first = driver.chooseIndex(menu(1, 2, 3), ME);
        assertTrue(first >= 0);
        int child = driver.chooseIndex(menu(10, 11, 20, 21, 30, 31), ME);
        assertTrue(child >= 0 && child < 6, "the child's own menu: " + child);
        driver.backup(0.4f);

        int again = driver.chooseIndex(menu(1, 2, 3), ME);
        assertTrue(again >= 0);
        // The same child id would now be asked about a DIFFERENT menu (four candidates, different ids).
        int changed = driver.chooseIndex(menu(10, 11, 30, 31), ME);
        assertEquals(-1, changed, "a child node from another world must not answer for this menu");
        assertEquals(-1, driver.chooseIndex(menu(10, 11, 30, 31), ME),
                "once the line's menu has changed, the rest of it is the policy's");
    }

    @Test
    void depthOneAnswersExactlyOneDecision() {
        // The negative control for the round line (plan v6.3): at depth 1 the tree answers the ROOT and nothing inside the
        // round. If it answered a second decision, the line would be pricing a partial round while claiming to compare rounds.
        float[] prior = {0.5f, 0.3f, 0.2f};
        TreeDriver driver = new TreeDriver(d -> prior, "u", 1, 3, 0.5f, 0f);
        assertTrue(driver.chooseIndex(menu(1, 2, 3), ME) >= 0);
        assertEquals(-1, driver.chooseIndex(menu(10, 11, 20, 21), ME),
                "depth 1 must answer the root only: an intra-round menu here would mean the round line is unbounded");
    }

    @Test
    void aMenuThatWasNeverExpandedHasNoRoot() {
        TreeDriver driver = new TreeDriver(d -> null, "u", 2, 3, 0.5f, 0f);
        assertNull(driver.root());
    }
}
