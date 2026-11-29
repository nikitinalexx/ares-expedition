package com.terraforming.ares.selfplay;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.GameParameters;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.PlayerDifficulty;
import com.terraforming.ares.services.GameService;
import com.terraforming.ares.services.ScopedRandom;
import com.terraforming.ares.services.SimulationProcessorService;
import com.terraforming.ares.services.WinPointsService;
import com.terraforming.ares.services.agent.Decision;
import com.terraforming.ares.services.agent.DecisionProbe;
import com.terraforming.ares.services.agent.DecisionType;
import com.terraforming.ares.services.agent.ObservationBuilder;
import com.terraforming.ares.services.agent.OnePlySearch;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Per-action counterfactual labels: for ONE state, every candidate is applied to a copy, its AFTERSTATE is recorded, and
 * the deployed player plays the rest greedily in K determinised worlds. The label of an afterstate is therefore the
 * continuation the search will actually use when it reads V(afterstate) for that candidate.
 * <p>
 * Why it exists (28/11, L258): the V(s) relabel showed that the current policy's action is not reliably better than a
 * random one, so a label that only describes the policy's own action cannot teach the search to prefer a better one.
 * The quantity the search consumes is V(afterstate) per candidate - that is Q(s, a) for a deterministic engine. This
 * tool writes exactly that slice. The world is shared across the arms (same seeds) per METHOD 26.
 * <p>
 * Usage: {@code --mode relabelq --out FILE.json --positions N --type BUILD_CARD --candidates 4 --worlds 2 --threads 8}.
 * The playouts are the cost (a search-enabled game each); the states are captured sequentially because the decision
 * probe is per-thread, and the arms are evaluated in parallel across states, never within one state's world.
 */
@Component
@RequiredArgsConstructor
public class RelabelQ {

    /**
     * One arm of one state. worlds keeps each world's margin (the reliability of the label is measurable only from
     * them) and components keeps what THIS card produced in that world: its own win points and the resources left on it.
     * The terminal margin is dominated by the game's variance; the component is the part the card itself accounts for.
     */
    public record Row(int state, String type, int candidate, float[] observation, double margin, double[] worlds,
                      int[][] components, int[] delta) {
    }

    /** One played-out world: the terminal margin and the arm's own card contribution. */
    private record Outcome(double margin, int winPoints, int resources) {
    }

    public record Report(int positions, int rows, double meanMargin, String out) {
    }

    private final GameService gameService;
    private final SimulationProcessorService simulation;
    private final WinPointsService winPointsService;
    private final OnePlySearch search;
    private final ObservationBuilder observationBuilder;
    private final com.terraforming.ares.services.CardService cardService;

    /** Captures one state at the first decision of the type at or after a random turn; the game is abandoned there. */
    static final class Capture implements DecisionProbe.Hook {
        final DecisionType type;
        final int targetTurn;
        final int maxTurn;
        final java.util.function.BooleanSupplier inSearch;
        MarsGame snapshot;
        Decision decision;
        String playerUuid;

        Capture(DecisionType type, long seed, java.util.function.BooleanSupplier inSearch, int maxTurn) {
            this.type = type;
            // With a turn ceiling the target is drawn inside it: otherwise most attempts would play a whole game and
            // still be unable to capture (the guard would burn the budget).
            this.targetTurn = 1 + new Random(seed).nextInt(maxTurn > 0 ? maxTurn : 20);
            this.maxTurn = maxTurn;
            this.inSearch = inSearch;
        }

        @Override
        public int beforeChoice(Decision decision, MarsGame game, Player player) {
            // The probe also sees the search's simulated decisions on this thread; a captured rollout state is not a
            // state the game was ever in (29/11 review).
            if (inSearch.getAsBoolean()) {
                return -1;
            }
            if (snapshot == null && decision.type() == type && game.getTurns() >= targetTurn
                    && (maxTurn <= 0 || game.getTurns() <= maxTurn)
                    && decision.candidates().size() > 1) {
                snapshot = new MarsGame(game);
                this.decision = decision;
                this.playerUuid = player.getUuid();
            }
            return -1;
        }

        @Override
        public void afterChoice(Decision decision, MarsGame game, Player player, int index) {
        }
    }

    /** One captured state, with the index the paired labels are grouped by. */
    private record Snapshot(int index, MarsGame game, Decision decision, String playerUuid) {
    }

        public Report run(Path out, int positions, DecisionType type, int maxCandidates, int worlds) throws Exception {
        return run(out, positions, type, maxCandidates, worlds, 1, 0);
    }

    public Report run(Path out, int positions, DecisionType type, int maxCandidates, int worlds, int threads)
            throws Exception {
        return run(out, positions, type, maxCandidates, worlds, threads, 0);
    }

        /**
     * @param maxTurn keep only states at or before this turn (0 = any). The empty-table region is where the value is
     *                worst calibrated (L352), so the fork that tests a card there must be capturable.
     */
    public Report run(Path out, int positions, DecisionType type, int maxCandidates, int worlds, int threads, int maxTurn)
            throws Exception {
        int k = Math.max(1, worlds);
        List<Row> rows = java.util.Collections.synchronizedList(new ArrayList<>());
        AtomicInteger failures = new AtomicInteger();
        AtomicInteger captured = new AtomicInteger();
        AtomicInteger attempts = new AtomicInteger();
        int guard = Math.max(1, positions) * 10;
        int workers = Math.max(1, Math.min(threads, Math.max(1, positions)));
        try (ExecutorService pool = Executors.newFixedThreadPool(workers)) {
            List<Future<?>> pending = new ArrayList<>();
            for (int worker = 0; worker < workers; worker++) {
                pending.add(pool.submit(() -> {
                    // Capture and fork in the same task: the snapshot of a state is kept only while its arms run, so the
                    // memory follows the worker count, not the sample size. The decision probe and the search's busy flag
                    // are per-thread, so a capture is safe to run on its own thread.
                    while (captured.get() < positions) {
                        int attempt = attempts.incrementAndGet();
                        if (attempt > guard) {
                            return;
                        }
                        Capture hook = new Capture(type, attempt, search::isBusy, maxTurn);
                        MarsGame game = newGame();
                        DecisionProbe.Hook previous = DecisionProbe.set(hook);
                        try {
                            simulation.processSimulation(game, current -> {
                                if (hook.snapshot != null) {
                                    throw new StopPlayout();
                                }
                            });
                        } catch (StopPlayout stop) {
                            // the state is captured; the rest of the game is replaced by the candidate forks
                        } finally {
                            DecisionProbe.set(previous);
                        }
                        if (hook.snapshot == null || captured.get() >= positions) {
                            continue;
                        }
                        Snapshot state = new Snapshot(captured.getAndIncrement(), hook.snapshot, hook.decision,
                                hook.playerUuid);
                        fork(state, type, maxCandidates, k, rows, failures);
                    }
                }));
            }
            for (Future<?> future : pending) {
                future.get();
            }
        }
        List<Row> ordered = new ArrayList<>(rows);
        ordered.sort(Comparator.comparingInt(Row::state).thenComparingInt(Row::candidate));
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        new ObjectMapper().writeValue(out.toFile(), ordered);
        double meanMargin = ordered.stream().mapToDouble(Row::margin).average().orElse(0);
        Report report = new Report(captured.get(), ordered.size(), meanMargin, out.toString());
        System.out.printf("[RELABELQ] %s: %d states, %d candidate rows, mean margin %+.2f%n",
                type, report.positions(), report.rows(), report.meanMargin());
        return report;
    }

    /** Plays every arm of ONE state: same world (same seeds), the state's own stream for each candidate. */
    private void fork(Snapshot state, DecisionType type, int maxCandidates, int k, List<Row> rows,
                      AtomicInteger failures) {
        // METHOD 26: every candidate of ONE state is played in the SAME world. The seed belongs to the state, not to
        // the candidate index.
        long stateSeed = 104729L * (state.index + 1L);
        List<Integer> arms = selectArms(state.decision, Math.max(1, maxCandidates), stateSeed);
        for (int index : arms) {
            MarsGame after = new MarsGame(state.game);
            Player me = after.getPlayerByUuid(state.playerUuid);
            int candidateId = state.decision.candidates().get(index).id();
            boolean applied;
            // The engine-exact immediate effect, read before/after the application (no playout involved).
            Player before = new MarsGame(state.game).getPlayerByUuid(state.playerUuid);
            // The menu's stop arm ("build/sell/discard nothing") is the CURRENT state played out, not an engine call: it
            // has no card, so applyOn throws on it. The live judge handles it the same way (OnePlySearch: the stop is
            // `applied = true`). Without this the stop arm of every BUILD_CARD menu had no label at all.
            try {
                applied = applyCandidate(after, me, candidateId, type, stateSeed);
            } catch (RuntimeException e) {
                // One inapplicable candidate must not kill the whole capture: report it, skip it, keep the rest of the
                // state's pair (METHOD 26 needs the remaining arms).
                if (failures.incrementAndGet() <= 5) {
                    System.out.printf("[RELABELQ] skip %s id %d: %s%n", type, candidateId, e);
                }
                continue;
            }
            if (!applied) {
                continue;
            }
            int[] delta = delta(before, me, candidateId, cardService);
            float[] observation = observationBuilder.build(after, me);
            // The worlds are kept, not only their mean: a difference between arms is a card only if it survives the
            // world's own noise, and that ceiling is measurable only from the individual worlds.
            double[] perWorld = new double[k];
            int[][] components = new int[k][];
            for (int world = 0; world < k; world++) {
                Outcome outcome = playOut(new MarsGame(after), state.playerUuid, stateSeed + world, candidateId);
                perWorld[world] = outcome.margin();
                components[world] = new int[]{outcome.winPoints(), outcome.resources()};
            }
            double sum = 0;
            for (double margin : perWorld) {
                sum += margin;
            }
            rows.add(new Row(state.index, type.name(), candidateId, observation, sum / k, perWorld, components, delta));
        }
    }

    /**
     * Which arms of a menu to play when the menu is wider than the cap. The candidates are in id order, so taking the
     * first N would label only the LOWEST-id cards - a systematic bias that no amount of data fixes. The stop arm (the
     * "do nothing" baseline) is always kept; the rest are drawn from the state's own seed, so the choice is reproducible
     * per state and independent of the card ids.
     */
    static List<Integer> selectArms(Decision decision, int cap, long stateSeed) {
        int size = decision.candidates().size();
        List<Integer> all = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            all.add(i);
        }
        if (size <= cap) {
            return all;
        }
        int stop = -1;
        for (int i = 0; i < size; i++) {
            if (decision.candidates().get(i).id() == com.terraforming.ares.services.agent.CardFeatures.STOP_ID) {
                stop = i;
                break;
            }
        }
        List<Integer> rest = new ArrayList<>(all);
        if (stop >= 0) {
            rest.remove(Integer.valueOf(stop));
        }
        java.util.Collections.shuffle(rest, new Random(stateSeed));
        List<Integer> chosen = new ArrayList<>(cap);
        if (stop >= 0) {
            chosen.add(stop);
        }
        chosen.addAll(rest.subList(0, Math.min(cap - chosen.size(), rest.size())));
        java.util.Collections.sort(chosen);
        return chosen;
    }

    /**
     * The engine-exact immediate effect of one card: what changed between the state and the afterstate. No playout, no
     * noise - this is what the card DID, as opposed to what the game did afterwards. It is the honest content of a card
     * (and the v4 feature source): TR, money, every production, cards, forests, and the resources the card starts with.
     */
    static int[] delta(Player before, Player after, int cardId,
                       com.terraforming.ares.services.CardService cardService) {
        int resources = 0;
        if (cardId >= 0) {
            com.terraforming.ares.model.Card card = cardService.getCard(cardId);
            if (card != null) {
                resources = after.getCardResourcesCount().getOrDefault(card.getClass(), 0);
            }
        }
        return new int[]{
                after.getTerraformingRating() - before.getTerraformingRating(),
                after.getMc() - before.getMc(),
                after.getMcIncome() - before.getMcIncome(),
                after.getCardIncome() - before.getCardIncome(),
                after.getHeat() - before.getHeat(),
                after.getHeatIncome() - before.getHeatIncome(),
                after.getPlants() - before.getPlants(),
                after.getPlantsIncome() - before.getPlantsIncome(),
                after.getSteelIncome() - before.getSteelIncome(),
                after.getTitaniumIncome() - before.getTitaniumIncome(),
                after.getForests() - before.getForests(),
                after.getExtraPoints() - before.getExtraPoints(),
                after.getHand().getCards().size() - before.getHand().getCards().size(),
                resources
        };
    }

    /** The continuation used in every playout (`-Dares.relabelq.difficulty`, default AGENT = the deployed search). */
    private static final PlayerDifficulty CONTINUATION = continuation();

    private static PlayerDifficulty continuation() {
        String configured = System.getProperty("ares.relabelq.difficulty", "AGENT");
        try {
            return PlayerDifficulty.valueOf(configured);
        } catch (IllegalArgumentException e) {
            System.out.printf("[RELABELQ] unknown difficulty '%s', using AGENT%n", configured);
            return PlayerDifficulty.AGENT;
        }
    }

    private static final long PLAYOUT_SALT = 0x51EEDC0FFEEL;
    private static final long ARM_SALT = 0x2AB1E5EEDL;

    /**
     * Applies ONE candidate to the state. The stop arm is the state itself (METHOD 26's "do nothing" arm); anything else
     * goes through the search's own dispatcher, in a stream that starts identically for every candidate of the state so
     * a phase choice's determinisation cannot un-pair the arms.
     */
    boolean applyCandidate(MarsGame after, Player me, int candidateId, DecisionType type, long seed) {
        if (candidateId == com.terraforming.ares.services.agent.CardFeatures.STOP_ID) {
            return true;
        }
        java.util.Random arm = ScopedRandom.push(new java.util.Random(seed ^ ARM_SALT));
        try {
            return search.applyOn(after, me, candidateId, type, seed);
        } finally {
            ScopedRandom.pop(arm);
        }
    }

    double playOut(MarsGame sim, String uuid, long seed) {
        return playOut(sim, uuid, seed, -1).margin();
    }

    Outcome playOut(MarsGame sim, String uuid, long seed, int cardId) {
        com.terraforming.ares.services.agent.Determinizer.shuffle(sim, uuid, seed);
        if (CONTINUATION != PlayerDifficulty.AGENT) {
            // A different, rule-based continuation: the same arms, another player at the wheel. Cheap, and it separates
            // "the card is worth nothing" from "this policy cannot convert it" (the critic's alternative after L354).
            for (Player seat : sim.getPlayerUuidToPlayer().values()) {
                seat.setDifficulty(CONTINUATION);
            }
        }
        java.util.Random rng = ScopedRandom.push(new java.util.Random(seed ^ PLAYOUT_SALT));
        DecisionProbe.Hook previous = DecisionProbe.set(null);
        try {
            simulation.processSimulation(sim);
        } finally {
            DecisionProbe.set(previous);
            ScopedRandom.pop(rng);
        }
        Player me = sim.getPlayerByUuid(uuid);
        Player other = sim.getPlayerUuidToPlayer().values().stream()
                .filter(p -> !p.getUuid().equals(uuid)).findFirst().orElseThrow();
        int winPoints = 0;
        int resources = 0;
        if (cardId >= 0) {
            com.terraforming.ares.model.Card card = cardService.getCard(cardId);
            if (card != null) {
                winPoints = winPointsService.winPointsOfCard(me, sim, card);
                resources = me.getCardResourcesCount().getOrDefault(card.getClass(), 0);
            }
        }
        return new Outcome(winPointsService.countWinPoints(me, sim) - winPointsService.countWinPoints(other, sim),
                winPoints, resources);
    }

    private static final class StopPlayout extends RuntimeException {
        StopPlayout() {
            super(null, null, false, false);
        }
    }

    private MarsGame newGame() {
        // The CAPTURE always runs the deployed agent: the decision probe only sees AgentDecisionService decisions, so a
        // SMART game would capture nothing. The CONTINUATION is switched in playOut (-Dares.relabelq.difficulty), which is
        // the critic's open alternative: does a card choice matter under a player other than the deployed one?
        return gameService.createNewSimulation(GameParameters.builder()
                .playerNames(new ArrayList<>(List.of("A", "B")))
                .computers(List.of(PlayerDifficulty.AGENT, PlayerDifficulty.AGENT))
                .mulligan(true)
                .expansion(com.terraforming.ares.model.Expansion.BASE)
                .expansion(com.terraforming.ares.model.Expansion.DISCOVERY)
                .expansion(com.terraforming.ares.model.Expansion.BUFFED_CORPORATION)
                .dummyHand(true).build());
    }
}
