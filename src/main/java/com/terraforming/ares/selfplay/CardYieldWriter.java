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

/**
 * Per-card realised yield, written next to a corpus: one line per BUILT card.
 *
 * <p>Why (owner, 09/12): the value of a card cannot be taught through the end of the game - sd(level) is ~25 points and a card's
 * effect is 0.2-0.4, so a paired playout would need ~600 worlds PER CANDIDATE (4.8M games per 2 000 decisions, L615). The
 * low-noise object is the card's own realised yield in the game where it was built, and the corpus already contains thousands of
 * builds per card identity. This writer is the instrument for that target.
 *
 * <p>What is recorded, per (game, seat, card): the round it was built (from {@code Deck.cardToTurn}), its winning points, its
 * price, and the game's total rounds - so `points - price` is available immediately and the income half can be added later
 * without re-reading the games.
 *
 * <p><b>Known gap, stated rather than hidden</b>: the INCOME a card produces is not attributed per card by the engine (a built
 * card adds to the player's aggregate incomes through its effect), so this file does not carry it yet; the yield it supports is
 * the points-for-price half. The row that ordered this instrument says so, and a later version can capture the income delta at
 * build time.
 *
 * <p>Format: `game,seat,cardId,roundBuilt,totalRounds,points,price` - a header line first, UTF-8, appended and flushed per
 * chunk so a killed run keeps everything it finished.
 */
public final class CardYieldWriter {

    private final Path path;
    private final CardService cardService;
    private final Object lock = new Object();
    private BufferedWriter writer;

    public CardYieldWriter(Path directory, CardService cardService) {
        this.path = directory.resolve("card_yields.csv");
        this.cardService = cardService;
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
                    block.append(entry.getKey()).append(',')
                            .append(cardId).append(',')
                            .append(built).append(',')
                            .append(totalRounds).append(',')
                            .append(card.getWinningPoints()).append(',')
                            .append(card.getPrice()).append('\n');
                }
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
                        writer.write("seat,cardId,roundBuilt,totalRounds,points,price\n");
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

    public String describe() {
        return path.toString();
    }
}
