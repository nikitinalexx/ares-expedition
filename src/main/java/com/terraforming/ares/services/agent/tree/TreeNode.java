package com.terraforming.ares.services.agent.tree;

import com.terraforming.ares.services.agent.Decision;

import java.util.ArrayList;
import java.util.List;

/**
 * One node of the search tree: a decision of OURS with its candidates as children.
 *
 * <p>Why a separate class: the tree's bookkeeping (visits, value sums, the PUCT choice, the backup) is the part that decides which
 * line gets explored, and it can be tested without the engine. On 19/11 the first attempt was a flat allocation (one level, the
 * leaf played by the policy), which cannot compare LINES - it only spends the budget on the same plan. This is the node of a tree
 * that spans several of our decisions.
 *
 * <p>Chance (the opponent's and the dummy's moves) is not a node: it is sampled inside a simulation (a determinised world), so the
 * tree never branches on hidden information.
 */
public final class TreeNode {

    /** The candidate indices this node may expand, already pruned by the policy's prior. */
    private final int[] candidates;
    /** The engine's id of each candidate, or null when the node does not care (tests, a menu without ids). */
    private final int[] ids;
    /** The prior of each candidate, renormalised over the pruned set. */
    private final float[] prior;
    private final int[] visits;
    private final float[] valueSum;
    /** Children, created lazily; {@code null} means "not expanded yet". */
    private final TreeNode[] children;

    public TreeNode(int[] candidates, float[] prior) {
        this(candidates, prior, null);
    }

    public TreeNode(int[] candidates, float[] prior, int[] ids) {
        if (candidates.length != prior.length) {
            throw new IllegalArgumentException("candidates " + candidates.length + " against prior " + prior.length);
        }
        this.candidates = candidates;
        this.ids = ids;
        this.prior = prior;
        this.visits = new int[candidates.length];
        this.valueSum = new float[candidates.length];
        this.children = new TreeNode[candidates.length];
    }

    /**
     * Is this node still the same menu? A node built in one determinised world is reused on later lines, and the menu below
     * the root can differ between worlds (the hand, the money, the dummies): an index taken from the old menu would then point
     * at a different candidate, or past the end - the engine rejected exactly that on 08/12 ("Agent chose 10 out of 6
     * candidates of BUILD_CARD"). A node without ids matches everything (the pure bookkeeping tests).
     */
    public boolean matches(Decision decision) {
        if (ids == null) {
            return true;
        }
        if (decision.candidates().size() < candidates.length) {
            return false;
        }
        for (int i = 0; i < candidates.length; i++) {
            if (candidates[i] >= decision.candidates().size()
                    || decision.candidates().get(candidates[i]).id() != ids[i]) {
                return false;
            }
        }
        return true;
    }

    public int size() {
        return candidates.length;
    }

    public int candidateAt(int index) {
        return candidates[index];
    }

    public int visitsAt(int index) {
        return visits[index];
    }

    public TreeNode childAt(int index) {
        return children[index];
    }

    public void setChild(int index, TreeNode child) {
        children[index] = child;
    }

    /**
     * The candidate to expand: PUCT with the prior and the running mean. An unvisited candidate is worth the parent's value (so
     * the prior decides among equals) plus its exploration bonus, which is what makes the tree try the policy's second choice
     * at least once.
     */
    public int select(float parentValue, float exploration) {
        int best = -1;
        double bestScore = Double.NEGATIVE_INFINITY;
        int total = 0;
        for (int visit : visits) {
            total += visit;
        }
        for (int i = 0; i < visits.length; i++) {
            if (Float.isNaN(valueSum[i])) {
                continue;   // a candidate whose afterstate the engine rejects
            }
            double mean = visits[i] == 0 ? parentValue : valueSum[i] / visits[i];
            double bonus = exploration * prior[i] * Math.sqrt(total + 1) / (1 + visits[i]);
            double score = mean + bonus;
            if (score > bestScore) {
                bestScore = score;
                best = i;
            }
        }
        return best;
    }

    /**
     * Starts a candidate from a known sample instead of a blank visit: V(after the candidate), the one-ply the flat search
     * already computes. Without it the tree's first line compares "unvisited" against "V(now)" and cannot tell a good
     * opening candidate from a bad one until the budget is spent.
     */
    public void seed(int index, float value) {
        backup(index, value);
    }

    /** Adds one sample to a candidate: its value from this player's point of view. */
    public void backup(int index, float value) {
        visits[index]++;
        valueSum[index] += value;
    }

    /** Marks a candidate as unusable for good (the engine rejected it on a copy). */
    public void reject(int index) {
        valueSum[index] = Float.NaN;
    }

    public float meanAt(int index) {
        return visits[index] == 0 ? Float.NaN : valueSum[index] / visits[index];
    }

    /** The candidate with the highest mean, i.e. what the search wants to play. */
    public int best() {
        int best = -1;
        float bestMean = Float.NEGATIVE_INFINITY;
        for (int i = 0; i < visits.length; i++) {
            if (Float.isNaN(valueSum[i]) || visits[i] == 0) {
                continue;
            }
            float mean = valueSum[i] / visits[i];
            if (mean > bestMean) {
                bestMean = mean;
                best = i;
            }
        }
        return best;
    }

    /** Total samples under this node (its own visits, since each candidate sample is one visit). */
    public int totalVisits() {
        int total = 0;
        for (int visit : visits) {
            total += visit;
        }
        return total;
    }

    /** The children that exist, for debugging and for the tests. */
    public List<TreeNode> expandedChildren() {
        List<TreeNode> found = new ArrayList<>();
        for (TreeNode child : children) {
            if (child != null) {
                found.add(child);
            }
        }
        return found;
    }
}
