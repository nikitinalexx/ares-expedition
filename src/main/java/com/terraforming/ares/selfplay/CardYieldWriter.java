package com.terraforming.ares.selfplay;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.services.CardService;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;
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
 * <p><b>v2</b> (L618): the first version wrote only `points - price`, which is a property of the CARD and has no variance per game
 * (sd 0.00 over 111 576 builds). The variance lives in the INCOME a card adds and in how many rounds it then pays - so the build
 * processor snapshots the player's six income channels around each build and this writer carries the deltas:
 * {@code yield = points + sum(delta_income x rounds_left) - price}, computed downstream (the weights are the analyst's, not the
 * instrument's).
 *
 * <p>Format: `seat,cardId,roundBuilt,totalRounds,points,price,dMc,dPlants,dHeat,dCards,dSteel,dTitanium`.
 */
public final class CardYieldWriter {

    /** The writer of the run in progress. Set by {@link SelfPlayRunner}, read by the build processor. */
    private static volatile CardYieldWriter current;

    /** (player uuid, card id) -> the six income deltas of that build, until the game ends. */
    private final Map<String, int[]> deltas = new ConcurrentHashMap<>();
    private final Path path;
    private final CardService cardService;
    private final Object lock = new Object();
    private BufferedWriter writer;

    public CardYieldWriter(Path directory, CardService cardService) {
        this.path = directory.resolve("card_yields.csv");
        this.cardService = cardService;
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
    public static void noteIncome(String playerUuid, int cardId, int mc, int plants, int heat, int cards, int steel,
                                  int titanium) {
        CardYieldWriter writer = current;
        if (writer == null || playerUuid == null) {
            return;
        }
        writer.deltas.put(playerUuid + "/" + cardId, new int[]{mc, plants, heat, cards, steel, titanium});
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
                for (Integer cardId : player.getPlayed().getCards()) {
                    Card card = cardService.getCard(cardId);
                    if (card == null) {
                        continue;
                    }
                    int built = player.getPlayed().getCardToTurn().getOrDefault(cardId, 0);
                    int[] delta = deltas.getOrDefault(entry.getKey() + "/" + cardId, new int[6]);
                    block.append(entry.getKey()).append(',')
                            .append(player.getDifficulty()).append(',')
                            .append(cardId).append(',')
                            .append(built).append(',')
                            .append(totalRounds).append(',')
                            .append(card.getWinningPoints()).append(',')
                            .append(card.getPrice());
                    for (int value : delta) {
                        block.append(',').append(value);
                    }
                    block.append('\n');
                }
                // the game is over: its deltas are written, drop them so a long run does not grow
                int prefix = entry.getKey().length() + 1;
                deltas.keySet().removeIf(key -> key.startsWith(entry.getKey() + "/"));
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
                        writer.write("seat,difficulty,cardId,roundBuilt,totalRounds,points,price,dMc,dPlants,dHeat,"
                                + "dCards,dSteel,dTitanium\n");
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
    public void recordDraw(String playerUuid, String difficulty, String source, java.util.List<Integer> dealt,
                           java.util.List<Integer> kept) {
        if (dealt.isEmpty()) {
            return;
        }
        StringBuilder line = new StringBuilder();
        String seat = playerUuid != null && playerUuid.endsWith("0") ? "0" : "1";
        for (Integer card : dealt) {
            boolean keptNow = kept != null && kept.contains(card);
            line.append(seat).append(',').append(difficulty).append(',').append(source).append(',').append(card).append(',')
                    .append(keptNow ? 1 : 0).append('\n');
        }
        append("card_draws.csv", "seat,difficulty,source,cardId,kept\n", line.toString());
    }

    /** The final score, channel by channel - the resources-on-cards half is the largest and is absent from every decision row. */
    public void recordScore(String playerUuid, String difficulty, int terraformingRating, int forests, int cards,
                            int resourceCards, int milestones, int awards, int extra) {
        String seat = playerUuid != null && playerUuid.endsWith("0") ? "0" : "1";
        String line = seat + "," + difficulty + "," + terraformingRating + "," + forests + "," + cards + ","
                + resourceCards + "," + milestones + "," + awards + "," + extra + "\n";
        append("scores.csv", "seat,difficulty,terraformingRating,forests,cards,resourceCards,milestones,awards,extra\n",
                line);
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
