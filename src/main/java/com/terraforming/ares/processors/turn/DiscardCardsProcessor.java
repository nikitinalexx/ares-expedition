package com.terraforming.ares.processors.turn;

import com.terraforming.ares.services.ScopedRandom;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.Player;
import com.terraforming.ares.model.TurnResponse;
import com.terraforming.ares.model.turn.DiscardCardsTurn;
import com.terraforming.ares.model.turn.TurnType;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.CollectionUtils;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Created by oleksii.nikitin
 * Creation date 25.04.2022
 */
@Service
@RequiredArgsConstructor
public class DiscardCardsProcessor implements TurnProcessor<DiscardCardsTurn> {

    @Override
    public TurnResponse processTurn(DiscardCardsTurn turn, MarsGame game) {
        List<Integer> leftCards = turn.getCards();

        Player player = game.getPlayerUuidToPlayer().get(turn.getPlayerUuid());

        player.getHand().removeCards(leftCards);

        // The passing branch below is the effect of an expansion card, NOT the phase-5 draft (owner, 27/11). The draft
        // the game actually has is phase 5 itself: see 5 cards and keep 2 (8/2 or 4/3 with the phase upgrades, plus
        // special effects and Luna Project Office, see DraftCardsService). There the cards that are not kept are simply
        // removed and `alreadyDrafted` is empty, so this branch never runs for a real draft.
        List<String> alreadyDraftedPlayers = turn.getAlreadyDrafted();
        if (!CollectionUtils.isEmpty(alreadyDraftedPlayers)) {
            List<String> playersWhoDidntDraft = new ArrayList<>(game.getPlayerUuidToPlayer().keySet());
            playersWhoDidntDraft.removeAll(alreadyDraftedPlayers);

            if (!playersWhoDidntDraft.isEmpty()) {
                String nextPlayerUuid = playersWhoDidntDraft.get(ScopedRandom.nextInt(playersWhoDidntDraft.size()));

                Player nextPlayer = game.getPlayerByUuid(nextPlayerUuid);
                nextPlayer.getHand().addCards(leftCards);

                List<String> allWhoDrafted = new ArrayList<>(turn.getAlreadyDrafted());
                allWhoDrafted.add(nextPlayerUuid);

                nextPlayer.addNextTurn(
                        new DiscardCardsTurn(
                                nextPlayer.getUuid(),
                                new ArrayList<>(leftCards),
                                leftCards.size() - 1,
                                true,
                                true,
                                allWhoDrafted
                        )
                );
            }
        }

        return null;
    }

    @Override
    public TurnType getType() {
        return TurnType.DISCARD_CARDS;
    }
}
