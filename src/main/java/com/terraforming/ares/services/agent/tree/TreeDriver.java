package com.terraforming.ares.services.agent.tree;

import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionType;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

/**
 * Drives ONE simulation of the tree: at every decision of OUR seat it asks the tree which candidate to take, so the simulation
 * follows a tree line instead of the policy's line. Everything else (the opponent, the dummy) is played by the policy, and the
 * hidden information is a determinised world - the tree never branches on it.
 *
 * <p>Why a driver instead of recursion: the engine advances the game itself (turn processors), so the only way to have the search
 * choose at a node is to answer the decision when the engine asks. The driver is a thread-local the decision service consults
 * before anything else.
 *
 * <p>The first attempt at this (19/11 evening) was flat: one menu, the leaf played by the policy, 71.65%. This one spans several of
 * our decisions - that is what lets the tree compare LINES, e.g. "phase 1 now, then build the green card" against "phase 3 now".
 *
 * <p><b>One driver per decision, not per line (08/12).</b> The first version built a new driver inside the iteration loop and
 * {@link #backup(float)} cleared the path list, so {@link #root()} always returned null and the whole flag was a silent no-op
 * (L279, and {@code TreeFlagLivenessTest} proved it). Visits can only accumulate if the same driver, and the same root node, live
 * across the lines of one decision - that is why the root is cached here and only {@link #reset()} (if ever) would drop it.
 */
public final class TreeDriver {

    private static final ThreadLocal<TreeDriver> CURRENT = new ThreadLocal<>();

    /** One expansion on the current path: the node, the candidate index inside it, and the decision index that was returned. */
    private static final class Step {
        final TreeNode node;
        final int candidateIndex;

        Step(TreeNode node, int candidateIndex) {
            this.node = node;
            this.candidateIndex = candidateIndex;
        }
    }

    private final Function<Decision, float[]> prior;
    /** The seat the line belongs to: in self-play BOTH seats are agents, so answering the opponent would be cheating. */
    private final String seat;
    private final int maxDepth;
    private final int maxCandidates;
    private final float exploration;
    private final float parentValue;
    /** V(after the candidate) for the root menu, by candidate id: the first sample of a line, not a blank visit. */
    private final Map<Integer, Float> rootSeeds;
    /** The menu the tree is FOR: the decision the caller asked about. Without it the first decision the simulation happens to
     * raise becomes the root, which can be a different menu entirely (a payment or an input raised before the build). */
    private final DecisionType rootType;
    private final int[] expectedRootIds;
    private final Deque<Step> path = new ArrayDeque<>();
    private final List<Step> pathList = new ArrayList<>();
    /** The menu the tree was built from: kept across lines so the visits of one decision add up. */
    private TreeNode root;
    private int[] rootCandidateIds;
    private int rootMenuSize;
    private int rootKept;
    private TreeNode pendingParent;
    private int pendingIndex = -1;
    private int decisions;
    /** A line whose menu changed under the tree: from then on the policy plays it, so no index can point at another menu. */
    private boolean stopped;
    /** Decision types the driver actually chose along its lines (diagnostic: a depth-2 line is root + our next decision,
     * which may be a different type than the root menu - Review 41). */
    private final Map<DecisionType, Integer> chosenTypes = new java.util.EnumMap<>(DecisionType.class);

    public TreeDriver(Function<Decision, float[]> prior, String seat, int maxDepth, int maxCandidates, float exploration,
                      float parentValue) {
        this(prior, seat, maxDepth, maxCandidates, exploration, parentValue, null);
    }

    public TreeDriver(Function<Decision, float[]> prior, String seat, int maxDepth, int maxCandidates, float exploration,
                      float parentValue, Map<Integer, Float> rootSeeds) {
        this(prior, seat, maxDepth, maxCandidates, exploration, parentValue, rootSeeds, null, null);
    }

    public TreeDriver(Function<Decision, float[]> prior, String seat, int maxDepth, int maxCandidates, float exploration,
                      float parentValue, Map<Integer, Float> rootSeeds, DecisionType rootType, int[] expectedRootIds) {
        this.prior = prior;
        this.seat = seat;
        this.maxDepth = maxDepth;
        this.maxCandidates = maxCandidates;
        this.exploration = exploration;
        this.parentValue = parentValue;
        this.rootSeeds = rootSeeds;
        this.rootType = rootType;
        this.expectedRootIds = expectedRootIds;
    }

    /** Is this the decision the tree is for? Until the root is created, any other decision is left to the policy. */
    private boolean isRootMenu(Decision decision) {
        if (expectedRootIds == null) {
            return true;
        }
        if (rootType != null && decision.type() != rootType) {
            return false;
        }
        if (decision.candidates().size() < expectedRootIds.length) {
            return false;
        }
        for (int i = 0; i < expectedRootIds.length; i++) {
            if (decision.candidates().get(i).id() != expectedRootIds[i]) {
                return false;
            }
        }
        return true;
    }

    public static TreeDriver current() {
        return CURRENT.get();
    }

    public static void set(TreeDriver driver) {
        CURRENT.set(driver);
    }

    public static void clear() {
        CURRENT.remove();
    }

    /**
     * Called by the decision service for every decision of our seat during a simulated line. Returns the candidate index the tree
     * wants, or -1 when the tree does not want to decide this one (depth cap reached, empty menu, no legal candidate).
     */
    public int chooseIndex(Decision decision, Player player) {
        if (seat != null && player.getUuid() != null && !seat.equals(player.getUuid())) {
            return -1;   // the opponent plays by the policy; the tree grows only on our decisions
        }
        if (decisions >= maxDepth || stopped) {
            return -1;
        }
        if (root == null && !isRootMenu(decision)) {
            return -1;   // not the menu the tree is for: the policy plays this decision, no node is created
        }
        TreeNode node = nodeFor(decision);
        if (node == null || node.size() == 0) {
            return -1;
        }
        int index = node.select(parentValue, exploration);
        if (index < 0) {
            return -1;
        }
        decisions++;
        chosenTypes.merge(decision.type(), 1, Integer::sum);
        Step step = new Step(node, index);
        path.push(step);
        pathList.add(step);
        pendingParent = node;
        pendingIndex = index;
        return node.candidateAt(index);
    }

    /** The decision types the driver chose along its lines, for the treeProbe diagnostic. */
    public Map<DecisionType, Integer> chosenTypeCounts() {
        return chosenTypes;
    }

    /** The node this decision belongs to: the root on the first call, otherwise the child of the previous choice. */
    private TreeNode nodeFor(Decision decision) {
        if (pendingParent == null) {
            return rootFor(decision);
        }
        TreeNode child = pendingParent.childAt(pendingIndex);
        if (child != null) {
            // A child built in another determinised world may be a DIFFERENT menu (the hand, the money, the dummies). Reusing
            // it would return an index that points at another candidate or past the end - the engine rejected exactly that on
            // 08/12. A mismatch means the policy plays the rest of this line; no visit is credited to the wrong node.
            if (!child.matches(decision)) {
                stopped = true;
                return null;
            }
            return child;
        }
        child = expand(decision);
        pendingParent.setChild(pendingIndex, child);
        return child;
    }

    /**
     * The root: expanded once per decision and then reused, so that every line adds a visit to the same candidates.
     *
     * <p>A shared root is valid only for the same menu: the simulator must present the same candidates, in the same order, with
     * the same ids. If it does not (a different decision reached the driver first), the line is left to the policy - a wrong root
     * would credit values to the wrong candidates.
     */
    private TreeNode rootFor(Decision decision) {
        int count = decision.candidates().size();
        if (root == null) {
            root = expand(decision);
            rootMenuSize = count;
            rootKept = root.size();
            rootCandidateIds = new int[root.size()];
            for (int i = 0; i < root.size(); i++) {
                rootCandidateIds[i] = decision.candidates().get(root.candidateAt(i)).id();
            }
            seedRoot(decision);
            return root;
        }
        // The shared root is valid only for the same menu: same count, same ids. A menu that changed between lines (a
        // determinised world with a different hand) is left to the policy instead of crediting values to the wrong candidates.
        if (!root.matches(decision)) {
            return null;
        }
        return root;
    }

    /** V(after the candidate) for each root candidate, as a real sample: the tree then refines the one-ply instead of ignoring it. */
    private void seedRoot(Decision decision) {
        if (rootSeeds == null) {
            return;
        }
        for (int i = 0; i < root.size(); i++) {
            Float seed = rootSeeds.get(rootCandidateIds[i]);
            if (seed != null && !seed.isNaN()) {
                root.seed(i, seed);
            }
        }
    }

    /** The node for one decision: its candidates pruned to the strongest {@code maxCandidates} by the policy's prior. */
    private TreeNode expand(Decision decision) {
        float[] probabilities = prior.apply(decision);
        int count = decision.candidates().size();
        if (probabilities == null || probabilities.length != count) {
            probabilities = new float[count];
            for (int i = 0; i < count; i++) {
                probabilities[i] = 1f / count;
            }
        }
        int keep = Math.min(maxCandidates, count);
        int[] order = new int[count];
        for (int i = 0; i < count; i++) {
            order[i] = i;
        }
        // A simple selection sort on at most ~40 candidates: no allocation-heavy sort of boxed indices on the hot path.
        for (int i = 0; i < keep; i++) {
            int best = i;
            for (int j = i + 1; j < count; j++) {
                if (probabilities[order[j]] > probabilities[order[best]]) {
                    best = j;
                }
            }
            int swap = order[i];
            order[i] = order[best];
            order[best] = swap;
        }
        int[] candidates = new int[keep];
        int[] ids = new int[keep];
        float[] prior = new float[keep];
        float total = 0;
        for (int i = 0; i < keep; i++) {
            candidates[i] = order[i];
            ids[i] = decision.candidates().get(order[i]).id();
            prior[i] = probabilities[order[i]];
            total += prior[i];
        }
        if (total > 0) {
            for (int i = 0; i < keep; i++) {
                prior[i] /= total;
            }
        }
        return new TreeNode(candidates, prior, ids);
    }

    /** Adds the leaf value to every expansion on this line. The root survives: the next line must see these visits. */
    public void backup(float value) {
        for (Step step : pathList) {
            step.node.backup(step.candidateIndex, value);
        }
        pathList.clear();
        path.clear();
        pendingParent = null;
        pendingIndex = -1;
        decisions = 0;
        stopped = false;
    }

    /** Marks the LAST expansion as unusable (the engine rejected the applied candidate). */
    public void rejectLast() {
        if (!pathList.isEmpty()) {
            Step last = pathList.get(pathList.size() - 1);
            last.node.reject(last.candidateIndex);
        }
        pathList.clear();
        path.clear();
        pendingParent = null;
        pendingIndex = -1;
        decisions = 0;
        stopped = false;
    }

    /** The root node: the menu the whole line was built from. Null when the driver never expanded anything. */
    public TreeNode root() {
        return root;
    }

    public int decisionsMade() {
        return decisions;
    }

    /** The line stopped answering (its menu changed under it): the simulation must end there, not play the game out. */
    public boolean stoppedLine() {
        return stopped;
    }

    /** How many candidates the menu offered, and how many the prior kept: the breadth the tree could not see. */
    public int rootMenuSize() {
        return rootMenuSize;
    }

    public int rootKept() {
        return rootKept;
    }

    public int rootPruned() {
        return Math.max(0, rootMenuSize - rootKept);
    }
}
