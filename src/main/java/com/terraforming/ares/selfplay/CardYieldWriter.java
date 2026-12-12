package com.terraforming.ares.selfplay;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.WinPointsService;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Per-card realised yield, written next to a corpus: one line per BUILT card.
 *
 * <p>Why (owner, 09/12): the value of a card cannot be taught through the end of the game - sd(level) is ~25 points and a card's
 * effect is 0.2-0.4, so a paired playout would need ~600 worlds PER CANDIDATE (4.8M games per 2 000 decisions, L615). The
 * low-noise object is the card's own realised yield in the game where it was built, and the corpus already contains thousands of
 * builds per card identity.
 *
 * <p><b>v3</b> (L661, the critic's refusal). The first version wrote only `points - price` (no variance per game); v2 added the six
 * income deltas. Three defects still made the file unable to answer its own question:
 * <ol>
 *   <li><b>No game key</b>: the first column was the player uuid mislabelled `seat`, so a game-disjoint split - the only leak-free
 *       one - was impossible. Now `game`, `seat` and `player` are separate columns, and `card_draws.csv`/`scores.csv` carry the
 *       same key.</li>
 *   <li><b>No resources-on-cards channel</b>: the census says that is <b>33 %</b> of the card-VP variance (L622) and a resource
 *       bank read as "-price". Now `resourcesOnCard` (the raw count), `resourceBank` (1 if the card collects) and
 *       `resourcePoints` (<b>the engine's own scoring rule</b>, {@link WinPointsService#resourcePointsOfCard}), so the column sums
 *       to the score breakdown's resource term.</li>
 *   <li><b>Income priced by rounds, not collections</b>: income is collected ~8-9 times over 23.7 rounds (L620), so
 *       `income x (totalRounds - roundBuilt)` overstates by ~2.5x. `collectionsAfter` is the <b>observed</b> number of income
 *       collections between the build and the end of the game, counted by the income processor.</li>
 * </ol>
 * `roundBuilt` and `totalRounds` stay so the old estimate can still be reproduced; they are not a substitute for
 * `collectionsAfter`.
 *
 * <p>Format of `card_yields.csv`:
 * {@code game,seat,player,difficulty,cardId,roundBuilt,totalRounds,collectionsAfter,points,resourcePoints,resourcesOnCard,
 * resourceBank,price,dMc,dPlants,dHeat,dCards,dSteel,dTitanium}.
 */
public final class CardYieldWriter {

    /** The writer of the run in progress. Set by {@link SelfPlayRunner}, read by the build and income processors. */
    private static volatile CardYieldWriter current;

    /**
     * The game object the RUNNER is actually playing (L661). The agent's search simulates turns on COPIES (`new MarsGame(game)`),
     * and a simulated build/collection used to be counted as a real one: a 22-turn game reported 90 "collections", which is
     * physically impossible. Both hooks fire only on this object.
     */
    private static final ThreadLocal<MarsGame> REAL_GAME = new ThreadLocal<>();

    /**
     * The GAME KEY (L661). The two seats of one game do NOT share a uuid prefix - the engine draws an independent uuid per player
     * (`MarsGame`: `new UUID(random.nextLong(), random.nextLong())` inside the per-player loop) - so a key derived from a uuid
     * split seats, i.e. split one game across both halves of a "game-disjoint" fit. The key is therefore assigned when the runner
     * starts the game: a per-run prefix (a resumed run must not collide with the run before it) and a counter.
     */
    private static final ThreadLocal<String> REAL_TOKEN = new ThreadLocal<>();
    private final String runId = java.util.UUID.randomUUID().toString().substring(0, 8);
    private final java.util.concurrent.atomic.AtomicLong gameCounter = new java.util.concurrent.atomic.AtomicLong();

    public static void beginRealGame(MarsGame game) {
        CardYieldWriter writer = current;
        beginRealGame(game, writer == null ? null : writer.runId + "-" + writer.gameCounter.incrementAndGet());
    }

    /**
     * With the DECISION LOG's own game id (L661): the yields, the draws and the score channels then join the decision rows and the
     * RANKING lines by the same key, which is what makes the yield testable against the card advantage game by game.
     */
    public static void beginRealGame(MarsGame game, Long gameId) {
        REAL_GAME.set(game);
        if (gameId != null) {
            REAL_TOKEN.set(String.valueOf(gameId));
        }
    }

    public static void beginRealGame(MarsGame game, String token) {
        REAL_GAME.set(game);
        if (token != null) {
            REAL_TOKEN.set(token);
        }
    }

    public static void endRealGame() {
        REAL_GAME.remove();
        REAL_TOKEN.remove();
    }

    private static boolean isReal(MarsGame game) {
        return game != null && game == REAL_GAME.get();
    }

    /** Package-private probe for the test: does a hook fired on this object count? */
    static boolean countsHooks(MarsGame game) {
        return isReal(game);
    }

    /** The key of the game being played on this thread, or a stable fallback for a game started outside the runner. */
    static String currentGameToken(MarsGame game) {
        String token = REAL_TOKEN.get();
        if (token != null) {
            return token;
        }
        if (game == null || game.getPlayerUuidToPlayer() == null || game.getPlayerUuidToPlayer().isEmpty()) {
            return "";
        }
        return game.getPlayerUuidToPlayer().keySet().stream().sorted().findFirst().orElse("");
    }

    /**
     * (player uuid + "/" + card id) -> the six income deltas of that build plus the player's collection count when it was built
     * (index 6), until the game ends.
     */
    private final Map<String, int[]> deltas = new ConcurrentHashMap<>();
    /** player uuid -> income collections so far in that player's game. */
    private final Map<String, Integer> collections = new ConcurrentHashMap<>();
    private final Path path;
    private final CardService cardService;
    private final WinPointsService winPointsService;
    private final Object lock = new Object();
    private BufferedWriter writer;

    public CardYieldWriter(Path directory, CardService cardService, WinPointsService winPointsService) {
        this.path = directory.resolve("card_yields.csv");
        this.cardService = cardService;
        this.winPointsService = winPointsService;
    }

    public static void setCurrent(CardYieldWriter writer) {
        current = writer;
    }

    public static void clearCurrent() {
        current = null;
    }

    /**
     * Called by the build processor with the six income channels before and after one build. Never throws into the game.
     */
    public static void noteIncome(MarsGame game, String playerUuid, int cardId, int mc, int plants, int heat,
                                  int cards, int steel, int titanium) {
        CardYieldWriter writer = current;
        if (writer == null || playerUuid == null || !isReal(game)) {
            return;
        }
        writer.deltas.put(playerUuid + "/" + cardId, new int[]{mc, plants, heat, cards, steel, titanium,
                writer.collections.getOrDefault(playerUuid, 0)});
    }

    /**
     * Called by the income processor once per income collection (L661): how many times a build's income actually paid is an
     * observed quantity, not `totalRounds - roundBuilt`. Never throws into the game.
     */
    public static void noteCollection(MarsGame game, String playerUuid) {
        CardYieldWriter writer = current;
        if (writer == null || playerUuid == null || !isReal(game)) {
            return;
        }
        writer.collections.merge(playerUuid, 1, Integer::sum);
    }

    /** The seat index the engine appends to a player uuid ("...uuid0"/"...uuid1"); empty when the uuid is a plain one. */
    static String seatOf(String playerUuid) {
        if (playerUuid == null || playerUuid.isEmpty()) {
            return "";
        }
        char last = playerUuid.charAt(playerUuid.length() - 1);
        return Character.isDigit(last) ? String.valueOf(last) : "";
    }

    /** A stable per-player key for a file written OUTSIDE a game context (`scores.csv` from an external caller). */
    static String gameOf(String playerUuid) {
        if (playerUuid == null) {
            return "";
        }
        String seat = seatOf(playerUuid);
        return seat.isEmpty() ? playerUuid : playerUuid.substring(0, playerUuid.length() - 1);
    }

    /** Called once per finished game, next to the decision log's own finish. Never throws into the game loop. */
    public void record(MarsGame game) {
        try {
            StringBuilder block = new StringBuilder();
            int totalRounds = game.getTurns();
            for (Map.Entry<String, Player> entry : game.getPlayerUuidToPlayer().entrySet()) {
                Player player = entry.getValue();
                if (player == null || player.getPlayed() == null) {
                    continue;
                }
                String playerUuid = entry.getKey();
                String gameKey = currentGameToken(game);
                String seat = seatOf(playerUuid);
                int collectionsTotal = collections.getOrDefault(playerUuid, 0);
                for (Integer cardId : player.getPlayed().getCards()) {
                    Card card = cardService.getCard(cardId);
                    if (card == null) {
                        continue;
                    }
                    int built = player.getPlayed().getCardToTurn().getOrDefault(cardId, 0);
                    int[] delta = deltas.getOrDefault(playerUuid + "/" + cardId, new int[7]);
                    int builtAt = delta[6];
                    int collectionsAfter = Math.max(0, collectionsTotal - builtAt);
                    int resourcesOnCard = player.getCardResourcesCount().getOrDefault(card.getClass(), 0);
                    int resourceBank = card.getCollectableResource() != null ? 1 : 0;
                    int resourcePoints = winPointsService == null ? 0 : winPointsService.resourcePointsOfCard(player, game, card);
                    block.append(gameKey).append(',')
                            .append(seat).append(',')
                            .append(playerUuid).append(',')
                            .append(player.getDifficulty()).append(',')
                            .append(cardId).append(',')
                            .append(built).append(',')
                            .append(totalRounds).append(',')
                            .append(collectionsAfter).append(',')
                            .append(card.getWinningPoints()).append(',')
                            .append(resourcePoints).append(',')
                            .append(resourcesOnCard).append(',')
                            .append(resourceBank).append(',')
                            .append(card.getPrice())
                            .append(',').append(delta[0])
                            .append(',').append(delta[1])
                            .append(',').append(delta[2])
                            .append(',').append(delta[3])
                            .append(',').append(delta[4])
                            .append(',').append(delta[5])
                            .append('\n');
                }
                // the game is over: its deltas are written, drop them so a long run does not grow
                deltas.keySet().removeIf(key -> key.startsWith(playerUuid + "/"));
                collections.remove(playerUuid);
            }
            if (block.length() == 0) {
                return;
            }
            synchronized (lock) {
                if (writer == null) {
                    Files.createDirectories(path.getParent());
                    boolean fresh = !Files.exists(path);
                    writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8, StandardOpenOption.CREATE,
                            StandardOpenOption.APPEND);
                    if (fresh) {
                        writer.write("game,seat,player,difficulty,cardId,roundBuilt,totalRounds,collectionsAfter,points,"
                                + "resourcePoints,resourcesOnCard,resourceBank,price,dMc,dPlants,dHeat,dCards,dSteel,"
                                + "dTitanium\n");
                    }
                }
                writer.write(block.toString());
                writer.flush();
            }
        } catch (IOException | RuntimeException ignored) {
            // a yield log that fails must never fail the corpus: the corpus is the primary artifact.
        }
    }

    public void close() {
        synchronized (lock) {
            try {
                if (writer != null) {
                    writer.close();
                    writer = null;
                }
            } catch (IOException ignored) {
                // closing a log is not worth a failure
            }
        }
    }

    /**
     * A card DRAW that leaves no decision row: the phase-3 reveal (three cards, only blue/red kept) and the card-income draw.
     * Review 28: without these the census cannot tell "not seen" from "seen and not chosen".
     */
    public static void noteDraw(MarsGame game, String playerUuid, String difficulty, String source,
                                java.util.List<Integer> dealt, java.util.List<Integer> kept) {
        CardYieldWriter writer = current;
        if (writer == null || !isReal(game)) {
            return;
        }
        writer.recordDraw(playerUuid, difficulty, source, dealt, kept);
    }

    public void recordDraw(String playerUuid, String difficulty, String source, java.util.List<Integer> dealt,
                           java.util.List<Integer> kept) {
        if (dealt.isEmpty()) {
            return;
        }
        StringBuilder line = new StringBuilder();
        String gameKey = REAL_TOKEN.get() != null ? REAL_TOKEN.get() : gameOf(playerUuid);
        String seat = seatOf(playerUuid);
        for (Integer card : dealt) {
            boolean keptNow = kept != null && kept.contains(card);
            line.append(gameKey).append(',').append(seat).append(',').append(playerUuid).append(',')
                    .append(difficulty).append(',').append(source).append(',').append(card).append(',')
                    .append(keptNow ? 1 : 0).append('\n');
        }
        append("card_draws.csv", "game,seat,player,difficulty,source,cardId,kept\n", line.toString());
    }

    /** The final score, channel by channel - the resources-on-cards half is the largest and is absent from every decision row. */
    public void recordScore(String playerUuid, String difficulty, int terraformingRating, int forests, int cards,
                            int resourceCards, int milestones, int awards, int extra) {
        String gameKey = REAL_TOKEN.get() != null ? REAL_TOKEN.get() : gameOf(playerUuid);
        String seat = seatOf(playerUuid);
        String line = gameKey + "," + seat + "," + playerUuid + "," + difficulty + "," + terraformingRating + ","
                + forests + "," + cards + "," + resourceCards + "," + milestones + "," + awards + "," + extra + "\n";
        append("scores.csv", "game,seat,player,difficulty,terraformingRating,forests,cards,resourceCards,milestones,"
                + "awards,extra\n", line);
    }

    /** One file per kind, appended and flushed; a failure never reaches the game. */
    private void append(String file, String header, String block) {
        try {
            Path target = path.getParent().resolve(file);
            synchronized (lock) {
                java.io.BufferedWriter out = Files.newBufferedWriter(target, StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE, StandardOpenOption.APPEND);
                if (Files.size(target) == 0) {
                    out.write(header);
                }
                out.write(block);
                out.close();
            }
        } catch (IOException | RuntimeException ignored) {
            // instrumentation must never fail a corpus
        }
    }

    /** The writer of the run in progress, for the engine paths that record draws and scores. */
    public static CardYieldWriter active() {
        return current;
    }

    public String describe() {
        return path.toString();
    }
}
