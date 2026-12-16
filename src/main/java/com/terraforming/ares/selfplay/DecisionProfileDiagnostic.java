package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.agent.Candidate;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.NeuralPolicy;
import com.terraforming.ares.services.agent.OnePlySearch;
import com.terraforming.ares.services.agent.SearchScores;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/** Round 25 read-only live decision-profile diagnostic (no behavior change, no forcing, no DecisionLogs). */
@Component
@RequiredArgsConstructor
public class DecisionProfileDiagnostic {

    static final DecisionType[] PROFILE_TYPES = {
            DecisionType.BUILD_CARD, DecisionType.DRAFT_CARDS, DecisionType.PICK_PHASE,
            DecisionType.STANDARD_ACTION, DecisionType.PERFORM_BLUE_ACTION, DecisionType.DISCARD_CARDS,
            DecisionType.SELL_CARDS, DecisionType.SELL_CARDS_LAST_ROUND, DecisionType.BUILD_PAYMENT,
            DecisionType.PICK_CORPORATION, DecisionType.BLUE_INPUT, DecisionType.BUILD_INPUT,
            DecisionType.MULLIGAN
    };
    static final Set<DecisionType> PROFILE_SET = EnumSet.copyOf(Arrays.asList(PROFILE_TYPES));
    static final Set<DecisionType> DIRECT_PATH = EnumSet.of(DecisionType.PICK_CORPORATION,
            DecisionType.BUILD_PAYMENT, DecisionType.BUILD_INPUT, DecisionType.BLUE_INPUT);
    static final Set<DecisionType> STOP_TYPES = EnumSet.of(DecisionType.STANDARD_ACTION, DecisionType.BUILD_CARD,
            DecisionType.PERFORM_BLUE_ACTION, DecisionType.SELL_CARDS, DecisionType.SELL_CARDS_LAST_ROUND,
            DecisionType.MULLIGAN);
    static final String[] BUCKET_NAMES = {"lt0", "0_50", "50_100", "100_250", "250_500", "500_1000", "gt1000"};

    static int stopId(DecisionType type) {
        return type == DecisionType.STANDARD_ACTION ? 0 : 65535;
    }

    static final class TypeStats {
        int menus;
        int count1Menus;
        int countGe2Menus;
        int policyArgmaxEqualsDeployedMenus;
        int policyArgmaxDiffersDeployedMenus;
        int rankedMenus;
        int unrankedMenus;
        int noFiniteMenus;
        int singleFiniteMenus;
        int stopIdMenus;
        int policyStopMenus;
        int deployedStopMenus;
        int top1StopMenus;
        int top1EqualsDeployedMenus;
        final int[] gapBuckets = new int[7];
        int gapMenus;
        double gapSum;
        double gapMin = Double.POSITIVE_INFINITY;
        double gapMax = Double.NEGATIVE_INFINITY;
        final int[] seats = new int[2];
        final int[] turnBands = new int[3];
        final TreeMap<Integer, Integer> policyArgmaxIdHistogram = new TreeMap<>();
        final TreeMap<Integer, Integer> deployedIdHistogram = new TreeMap<>();

        int lowConfMenus() {
            return gapBuckets[1];
        }

        void merge(TypeStats o) {
            menus += o.menus; count1Menus += o.count1Menus; countGe2Menus += o.countGe2Menus;
            policyArgmaxEqualsDeployedMenus += o.policyArgmaxEqualsDeployedMenus;
            policyArgmaxDiffersDeployedMenus += o.policyArgmaxDiffersDeployedMenus;
            rankedMenus += o.rankedMenus; unrankedMenus += o.unrankedMenus;
            noFiniteMenus += o.noFiniteMenus; singleFiniteMenus += o.singleFiniteMenus;
            stopIdMenus += o.stopIdMenus; policyStopMenus += o.policyStopMenus;
            deployedStopMenus += o.deployedStopMenus; top1StopMenus += o.top1StopMenus;
            top1EqualsDeployedMenus += o.top1EqualsDeployedMenus;
            for (int i = 0; i < 7; i++) gapBuckets[i] += o.gapBuckets[i];
            gapMenus += o.gapMenus; gapSum += o.gapSum;
            gapMin = Math.min(gapMin, o.gapMin);
            gapMax = Math.max(gapMax, o.gapMax);
            for (int i = 0; i < 2; i++) seats[i] += o.seats[i];
            for (int i = 0; i < 3; i++) turnBands[i] += o.turnBands[i];
            o.policyArgmaxIdHistogram.forEach((k, v) -> policyArgmaxIdHistogram.merge(k, v, Integer::sum));
            o.deployedIdHistogram.forEach((k, v) -> deployedIdHistogram.merge(k, v, Integer::sum));
        }
    }

    static final class Stats {
        int totalMenus;
        int otherMenus;
        final Map<DecisionType, TypeStats> byType = new LinkedHashMap<>();

        Stats() {
            for (DecisionType t : PROFILE_TYPES) {
                byType.put(t, new TypeStats());
            }
        }

        void merge(Stats o) {
            totalMenus += o.totalMenus;
            otherMenus += o.otherMenus;
            for (DecisionType t : PROFILE_TYPES) {
                byType.get(t).merge(o.byType.get(t));
            }
        }
    }

    static final class Hook implements DecisionProbe.Hook {
        final NeuralPolicy policy;
        final java.util.function.BooleanSupplier inSearch;
        final Stats stats = new Stats();
        Decision pending;
        Decision lastCompleted;
        String pendingUuid;
        int pendingPolicyIndex = -1;
        int pendingPolicyId = -1;

        Hook(NeuralPolicy policy, java.util.function.BooleanSupplier inSearch) {
            this.policy = policy;
            this.inSearch = inSearch;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            DecisionType type = decision.type();
            if (!PROFILE_SET.contains(type)) {
                stats.otherMenus++;
                return -1;
            }
            if (pending != null) {
                throw new IllegalStateException("decprofile: missing afterChoice before next profile decision");
            }
            int count = decision.candidates().size();
            if (count < 1) {
                throw new IllegalStateException("decprofile: empty candidate menu for " + type);
            }
            boolean strong = player.getDifficulty() != null && player.getDifficulty().isStrongAgent();
            int pidx = policy.choose(decision, strong);
            if (pidx < 0 || pidx >= count) {
                throw new IllegalStateException("decprofile: invalid policy argmax " + pidx);
            }
            pending = decision;
            pendingUuid = player.getUuid();
            pendingPolicyIndex = pidx;
            pendingPolicyId = decision.candidates().get(pidx).id();
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
            if (inSearch.getAsBoolean()) {
                return;
            }
            DecisionType type = decision.type();
            if (!PROFILE_SET.contains(type)) {
                return;
            }
            if (pending == null) {
                if (decision == lastCompleted) {
                    throw new IllegalStateException("decprofile: duplicate afterChoice for " + type);
                }
                throw new IllegalStateException("decprofile: non-pending afterChoice for " + type);
            }
            if (decision != pending || !player.getUuid().equals(pendingUuid)) {
                throw new IllegalStateException("decprofile: afterChoice mismatch for " + type);
            }
            int count = decision.candidates().size();
            if (index < 0 || index >= count) {
                throw new IllegalStateException("decprofile: deployed index out of range");
            }
            int[] ids = new int[count];
            for (int i = 0; i < count; i++) {
                ids[i] = decision.candidates().get(i).id();
            }
            int policyIndex = pendingPolicyIndex;
            int policyId = pendingPolicyId;
            int deployedId = ids[index];
            TypeStats ts = stats.byType.get(type);
            stats.totalMenus++;
            ts.menus++;
            if (count == 1) ts.count1Menus++;
            if (count >= 2) ts.countGe2Menus++;
            if (policyIndex == index) ts.policyArgmaxEqualsDeployedMenus++;
            else ts.policyArgmaxDiffersDeployedMenus++;
            int seat = RelabelGreedy.seatOf(player);
            if (seat >= 0 && seat <= 1) ts.seats[seat]++;
            int turn = game.getTurns();
            ts.turnBands[turn <= 8 ? 0 : (turn <= 14 ? 1 : 2)]++;
            if (type == DecisionType.STANDARD_ACTION && count >= 2) {
                ts.policyArgmaxIdHistogram.merge(policyId, 1, Integer::sum);
                ts.deployedIdHistogram.merge(deployedId, 1, Integer::sum);
            }
            boolean stopType = STOP_TYPES.contains(type) && count >= 2;
            int sid = stopType ? stopId(type) : -1;
            boolean hasStop = false;
            if (stopType) {
                for (int id : ids) if (id == sid) hasStop = true;
                if (hasStop) ts.stopIdMenus++;
                if (policyId == sid) ts.policyStopMenus++;
                if (deployedId == sid) ts.deployedStopMenus++;
            }
            float[] scores = SearchScores.peek(decision);
            if (scores != null) {
                if (scores.length != count) {
                    throw new IllegalStateException("decprofile: scores length mismatch");
                }
                for (float s : scores) {
                    if (Float.isNaN(s) || s == Float.POSITIVE_INFINITY) {
                        throw new IllegalStateException("decprofile: non-finite candidate score " + s);
                    }
                }
                if (count >= 2) {
                    ts.rankedMenus++;
                    int top1 = -1, top2 = -1;
                    float top1v = Float.NEGATIVE_INFINITY, top2v = Float.NEGATIVE_INFINITY;
                    int finite = 0;
                    for (int i = 0; i < count; i++) {
                        if (!Float.isFinite(scores[i])) continue;
                        finite++;
                        if (scores[i] > top1v) {
                            top2 = top1; top2v = top1v;
                            top1 = i; top1v = scores[i];
                        } else if (scores[i] > top2v) {
                            top2 = i; top2v = scores[i];
                        }
                    }
                    if (finite == 0) {
                        ts.noFiniteMenus++;
                    } else {
                        if (index == top1) ts.top1EqualsDeployedMenus++;
                        if (stopType && hasStop && ids[top1] == sid) ts.top1StopMenus++;
                        if (finite == 1) {
                            ts.singleFiniteMenus++;
                        } else {
                            double gap = (double) top1v - (double) top2v;
                            if (gap < 0 || !Double.isFinite(gap)) {
                                throw new IllegalStateException("decprofile: invalid gap " + gap);
                            }
                            ts.gapMenus++;
                            ts.gapSum += gap;
                            ts.gapMin = Math.min(ts.gapMin, gap);
                            ts.gapMax = Math.max(ts.gapMax, gap);
                            ts.gapBuckets[bucket(gap)]++;
                        }
                    }
                }
            } else if (count >= 2) {
                ts.unrankedMenus++;
            }
            pending = null;
            pendingUuid = null;
            pendingPolicyIndex = -1;
            pendingPolicyId = -1;
            lastCompleted = decision;
        }

        void finish() {
            if (pending != null) {
                throw new IllegalStateException("decprofile: profile decision never reached afterChoice");
            }
        }
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final OnePlySearch search;
    private final NeuralPolicy neuralPolicy;

    public Stats run(Path out, int games, int threads, long seed) throws Exception {
        if (Files.exists(out)) {
            throw new IllegalArgumentException("decprofile: output exists (refusing overwrite): " + out);
        }
        if (games <= 0 || threads <= 0) {
            throw new IllegalArgumentException("decprofile: games/threads must be positive");
        }
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<Stats>> futures = new ArrayList<>();
        Stats total = new Stats();
        try {
            for (int g = 0; g < games; g++) {
                final int gameIndex = g;
                futures.add(pool.submit(() -> playGame(seed, gameIndex)));
            }
            for (Future<Stats> future : futures) {
                try {
                    total.merge(future.get());
                } catch (ExecutionException error) {
                    Throwable cause = error.getCause();
                    if (cause instanceof Exception) throw (Exception) cause;
                    throw new IllegalStateException(cause);
                }
            }
        } finally {
            pool.shutdownNow();
        }
        Map<String, Object> counters = countersMap(total);
        Map<String, Object> byType = byTypeMap(total);
        Map<String, Object> doc = new LinkedHashMap<>();
        doc.put("type", "decprofile");
        doc.put("schema", "decprofile_v1");
        doc.put("games", games);
        doc.put("seed", seed);
        doc.put("threads", threads);
        doc.put("counters", counters);
        doc.put("byType", byType);
        Path parent = out.toAbsolutePath().getParent();
        if (parent != null) Files.createDirectories(parent);
        Path tmp = out.resolveSibling(out.getFileName().toString() + ".tmp");
        Files.deleteIfExists(tmp);
        boolean moved = false;
        try {
            new ObjectMapper().writeValue(tmp.toFile(), doc);
            try {
                Files.move(tmp, out, StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp, out, StandardCopyOption.REPLACE_EXISTING);
            }
            moved = true;
        } finally {
            if (!moved) Files.deleteIfExists(tmp);
        }
        StringBuilder bt = new StringBuilder();
        for (DecisionType t : PROFILE_TYPES) {
            TypeStats ts = total.byType.get(t);
            if (bt.length() > 0) bt.append(",");
            bt.append(t.name()).append("{menus=").append(ts.menus)
                    .append(",count1=").append(ts.count1Menus)
                    .append(",countGe2=").append(ts.countGe2Menus)
                    .append(",path=").append(DIRECT_PATH.contains(t) ? "direct" : "search")
                    .append(",ranked=").append(ts.rankedMenus)
                    .append(",unranked=").append(ts.unrankedMenus).append("}");
        }
        System.out.println("[DECPROFILE] schema=decprofile_v1 games=" + games + " seed=" + seed
                + " totalMenus=" + counters.get("totalMenus") + " otherMenus=" + counters.get("otherMenus")
                + " countGe2Menus=" + counters.get("countGe2Menus")
                + " directPathMenus=" + counters.get("directPathMenus")
                + " searchPublishedMenus=" + counters.get("searchPublishedMenus")
                + " rankedMenus=" + counters.get("rankedMenus")
                + " unrankedMenus=" + counters.get("unrankedMenus")
                + " noFiniteMenus=" + counters.get("noFiniteMenus")
                + " singleFiniteMenus=" + counters.get("singleFiniteMenus")
                + " byType=" + bt);
        return total;
    }

    private Stats playGame(long seed, int gameIndex) throws Exception {
        long gameSeed = seed * 1_000_003L + gameIndex;
        java.util.Random rng = ScopedRandom.push(new java.util.Random(gameSeed));
        Hook hook = new Hook(neuralPolicy, search::isBusy);
        DecisionProbe.Hook previous = DecisionProbe.set(hook);
        try {
            MarsGame game = newGame();
            simulation.processSimulation(game);
            hook.finish();
            return hook.stats;
        } finally {
            DecisionProbe.set(previous);
            ScopedRandom.pop(rng);
        }
    }

    private MarsGame newGame() {
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(com.terraforming.ares.model.Expansion.BASE)
                .expansion(com.terraforming.ares.model.Expansion.DISCOVERY)
                .expansion(com.terraforming.ares.model.Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }

    static Map<String, Object> countersMap(Stats total) {
        int countGe2 = 0, ranked = 0, unranked = 0, noFinite = 0, single = 0, published = 0, directMenus = 0;
        for (DecisionType t : PROFILE_TYPES) {
            TypeStats ts = total.byType.get(t);
            countGe2 += ts.countGe2Menus;
            ranked += ts.rankedMenus;
            unranked += ts.unrankedMenus;
            noFinite += ts.noFiniteMenus;
            single += ts.singleFiniteMenus;
            if (DIRECT_PATH.contains(t)) directMenus += ts.countGe2Menus;
            else published += ts.rankedMenus;
        }
        Map<String, Object> c = new LinkedHashMap<>();
        c.put("totalMenus", total.totalMenus);
        c.put("otherMenus", total.otherMenus);
        c.put("countGe2Menus", countGe2);
        c.put("searchPublishedMenus", published);
        c.put("directPathMenus", directMenus);
        c.put("rankedMenus", ranked);
        c.put("unrankedMenus", unranked);
        c.put("noFiniteMenus", noFinite);
        c.put("singleFiniteMenus", single);
        c.put("policyArgmaxMissing", 0);
        c.put("invalidChoiceErrors", 0);
        c.put("missingAfterChoiceErrors", 0);
        c.put("nonFiniteErrors", 0);
        return c;
    }

    static Map<String, Object> typeMap(DecisionType type, TypeStats ts) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("selectionPath", DIRECT_PATH.contains(type) ? "direct" : "search");
        m.put("menus", ts.menus);
        m.put("count1Menus", ts.count1Menus);
        m.put("countGe2Menus", ts.countGe2Menus);
        m.put("policyArgmaxEqualsDeployedMenus", ts.policyArgmaxEqualsDeployedMenus);
        m.put("policyArgmaxDiffersDeployedMenus", ts.policyArgmaxDiffersDeployedMenus);
        m.put("rankedMenus", ts.rankedMenus);
        m.put("unrankedMenus", ts.unrankedMenus);
        m.put("noFiniteMenus", ts.noFiniteMenus);
        m.put("singleFiniteMenus", ts.singleFiniteMenus);
        m.put("stopIdMenus", ts.stopIdMenus);
        m.put("policyStopMenus", ts.policyStopMenus);
        m.put("deployedStopMenus", ts.deployedStopMenus);
        m.put("top1StopMenus", ts.top1StopMenus);
        m.put("top1EqualsDeployedMenus", ts.top1EqualsDeployedMenus);
        Map<String, Object> buckets = new LinkedHashMap<>();
        for (int i = 0; i < 7; i++) buckets.put(BUCKET_NAMES[i], ts.gapBuckets[i]);
        m.put("gapBucketCounts", buckets);
        m.put("gapMenus", ts.gapMenus);
        m.put("lowConfMenus", ts.lowConfMenus());
        if (ts.gapMenus > 0) {
            m.put("gapSum", ts.gapSum);
            m.put("gapMin", ts.gapMin);
            m.put("gapMax", ts.gapMax);
        } else {
            m.put("gapSum", null);
            m.put("gapMin", null);
            m.put("gapMax", null);
        }
        Map<String, Object> seats = new LinkedHashMap<>();
        seats.put("0", ts.seats[0]); seats.put("1", ts.seats[1]);
        m.put("seats", seats);
        Map<String, Object> bands = new LinkedHashMap<>();
        bands.put("turn_le_8", ts.turnBands[0]);
        bands.put("turn_9_14", ts.turnBands[1]);
        bands.put("turn_ge_15", ts.turnBands[2]);
        m.put("turnBands", bands);
        if (type == DecisionType.STANDARD_ACTION) {
            m.put("policyArgmaxIdHistogram", new TreeMap<>(ts.policyArgmaxIdHistogram));
            m.put("deployedIdHistogram", new TreeMap<>(ts.deployedIdHistogram));
        }
        return m;
    }

    static Map<String, Object> byTypeMap(Stats total) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (DecisionType t : PROFILE_TYPES) {
            m.put(t.name(), typeMap(t, total.byType.get(t)));
        }
        return m;
    }

    static int bucket(double gap) {
        if (gap < 0.0) return 0;
        if (gap <= 50.0) return 1;
        if (gap <= 100.0) return 2;
        if (gap <= 250.0) return 3;
        if (gap <= 500.0) return 4;
        if (gap <= 1000.0) return 5;
        return 6;
    }
}
