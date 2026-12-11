package com.terraforming.ares.services;

import com.terraforming.ares.cards.blue.*;
import com.terraforming.ares.cards.buffedCorporations.BuffedArclightCorporation;
import com.terraforming.ares.cards.corporations.ArclightCorporation;
import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.*;
import com.terraforming.ares.model.winPoints.WinPointsInfo;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * Created by oleksii.nikitin
 * Creation date 17.05.2022
 */
@Service
@RequiredArgsConstructor
public class WinPointsService {
    public final CardService cardService;

    public int countWinPointsWithoutResources(Player player, MarsGame game) {
        if (game.isCrysis()) {
            return countCrysisWinPoints(game);
        }
        int winPoints = player.getTerraformingRating();

        winPoints += player.getForests();

        List<Card> cards = player.getPlayed()
                .getCards()
                .stream()
                .map(cardService::getCard).toList();

        winPoints += cards
                .stream()
                .mapToInt(Card::getWinningPoints)
                .sum();

        winPoints += milestonesWinPoints(player, game);

        winPoints += awardsWinPoints(player, game);

        return winPoints + player.getExtraPoints();
    }


    /**
     * The points of a finished position split into the terms the game scores: terraforming rating, forests, the printed
     * points of the played cards, points from resources on cards, milestones and awards. Win rate says who lost; this says
     * by how many points and in which term, which is what a training decision can be aimed at.
     */
    public record ScoreBreakdown(int terraformingRating, int forests, int cards, int resourceCards,
                                 int milestones, int awards, int extra) {
        public int total() {
            return terraformingRating + forests + cards + resourceCards + milestones + awards + extra;
        }
    }

    public ScoreBreakdown scoreBreakdown(Player player, MarsGame game) {
        List<Card> cards = player.getPlayed().getCards().stream().map(cardService::getCard).toList();
        return new ScoreBreakdown(
                player.getTerraformingRating(),
                player.getForests(),
                cards.stream().mapToInt(Card::getWinningPoints).sum(),
                getWinPointsFromResourceCards(player, cards),
                milestonesWinPoints(player, game),
                awardsWinPoints(player, game),
                player.getExtraPoints());
    }

    public int countWinPoints(Player player, MarsGame game) {
        List<Card> cards = player.getPlayed()
                .getCards()
                .stream()
                .map(cardService::getCard).toList();

        return countWinPointsWithoutResources(player, game) + getWinPointsFromResourceCards(player, cards);
    }

    public float countWinPointsWithFloats(Player player, MarsGame game) {
        float winPoints = player.getTerraformingRating();

        winPoints += player.getForests();

        List<Card> cards = player.getPlayed()
                .getCards()
                .stream()
                .map(cardService::getCard).collect(Collectors.toList());

        winPoints += cards
                .stream()
                .mapToInt(Card::getWinningPoints)
                .sum();


        winPoints += getWinPointsFromResourceCardsWithFloats(game, player, cards);

        winPoints += milestonesWinPoints(player, game);

        winPoints += awardsWinPoints(player, game);

        return winPoints + player.getExtraPoints();
    }

    public int countCrysisWinPoints(MarsGame game) {
        int winPoints = game.getCrysisData().getCrisisVp();

        for (Player player : game.getPlayerUuidToPlayer().values()) {
            winPoints += player.getForests();

            List<Card> cards = player.getPlayed()
                    .getCards()
                    .stream()
                    .map(cardService::getCard).collect(Collectors.toList());

            winPoints += cards
                    .stream()
                    .mapToInt(Card::getWinningPoints)
                    .sum();

            winPoints += getWinPointsFromResourceCards(player, cards);
        }

        return winPoints;
    }

    private int milestonesWinPoints(Player player, MarsGame game) {
        return (int) game.getMilestones().stream().filter(milestone -> milestone.isAchieved(player)).count() * 3;
    }

    private int awardsWinPoints(Player player, MarsGame game) {
        return game.getAwards().stream().mapToInt(award -> award.getPlayerWinPoints(player)).sum();
    }

    private int getWinPointsFromResourceCards(Player player, List<Card> cards) {
        return cards.stream()
                .filter(card -> card.getCardMetadata().getWinPointsInfo() != null)
                .mapToInt(
                        card -> {
                            WinPointsInfo winPointsInfo = card.getCardMetadata().getWinPointsInfo();

                            int resources = (winPointsInfo.getType() == card.getCollectableResource())
                                    ? player.getCardResourcesCount().getOrDefault(card.getClass(), 0)
                                    : 0;

                            if (winPointsInfo.getType() == CardCollectableResource.FOREST) {
                                resources = player.getForests();
                            } else if (winPointsInfo.getType() == CardCollectableResource.JUPITER) {
                                resources = cardService.countPlayedTags(player, Set.of(Tag.JUPITER));
                            } else if (winPointsInfo.getType() == CardCollectableResource.BLUE_CARD) {
                                resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE));
                            } else if (winPointsInfo.getType() == CardCollectableResource.ANY_CARD) {
                                resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE, CardColor.GREEN, CardColor.RED));
                            } else if (winPointsInfo.getType() == CardCollectableResource.EARTH) {
                                resources = cardService.countPlayedTags(player, Set.of(Tag.EARTH));
                            }

                            return getWinPoints(resources, winPointsInfo.getPoints(), winPointsInfo.getResources());
                        }
                ).sum();
    }

    private static final List<Class<?>> CARDS_TO_EXCLUDE_FROM_FLOAT_WIN_POINTS_CHECK = List.of(
            ArclightCorporation.class,
            BuffedArclightCorporation.class,
            EcologicalZone.class,
            Herbivores.class,
            PhysicsComplex.class,
            SmallAnimals.class,
            BuffedBirds.class,
            Birds.class,
            Penguins.class,
            Fish.class,
            Livestock.class,
            FilterFeeders.class,
            Tardigrades.class
    );

    private float getWinPointsFromResourceCardsWithFloats(MarsGame game, Player player, List<Card> cards) {
        Map<Class<?>, Integer> collectableResources = player.getCardResourcesCount();

        int halfPointResources = collectableResources.getOrDefault(ArclightCorporation.class, 0) + collectableResources.getOrDefault(BuffedArclightCorporation.class, 0) + collectableResources.getOrDefault(EcologicalZone.class, 0)
                + collectableResources.getOrDefault(Herbivores.class, 0)
                + collectableResources.getOrDefault(PhysicsComplex.class, 0)
                + collectableResources.getOrDefault(SmallAnimals.class, 0);

        int onePointAnimals = collectableResources.getOrDefault(Birds.class, 0)
                + collectableResources.getOrDefault(BuffedBirds.class, 0)
                + collectableResources.getOrDefault(Fish.class, 0)
                + collectableResources.getOrDefault(Livestock.class, 0)
                + collectableResources.getOrDefault(Penguins.class, 0);

        int oneThirdPointResources = collectableResources.getOrDefault(FilterFeeders.class, 0) + collectableResources.getOrDefault(Tardigrades.class, 0);

        if (collectableResources.containsKey(GhgProductionBacteria.class) && !game.getPlanetAtTheStartOfThePhase().isTemperatureMax()) {
            oneThirdPointResources += collectableResources.getOrDefault(GhgProductionBacteria.class, 0);
        }

        if (collectableResources.containsKey(NitriteReductingBacteria.class) && !game.getPlanetAtTheStartOfThePhase().isOceansMax()) {
            oneThirdPointResources += collectableResources.getOrDefault(NitriteReductingBacteria.class, 0);
        }

        if (collectableResources.containsKey(RegolithEaters.class) && !game.getPlanetAtTheStartOfThePhase().isOxygenMax()) {
            oneThirdPointResources += collectableResources.getOrDefault(RegolithEaters.class, 0);
        }

        return halfPointResources * 0.5f + onePointAnimals + oneThirdPointResources * 0.33f + cards.stream()
                .filter(card -> card.getCardMetadata().getWinPointsInfo() != null)
                .filter(card -> !CARDS_TO_EXCLUDE_FROM_FLOAT_WIN_POINTS_CHECK.contains(card.getClass()))
                .mapToInt(
                        card -> {
                            WinPointsInfo winPointsInfo = card.getCardMetadata().getWinPointsInfo();

                            int resources = (winPointsInfo.getType() == card.getCollectableResource())
                                    ? player.getCardResourcesCount().getOrDefault(card.getClass(), 0)
                                    : 0;

                            if (winPointsInfo.getType() == CardCollectableResource.FOREST) {
                                resources = player.getForests();
                            } else if (winPointsInfo.getType() == CardCollectableResource.JUPITER) {
                                resources = cardService.countPlayedTags(player, Set.of(Tag.JUPITER));
                            } else if (winPointsInfo.getType() == CardCollectableResource.BLUE_CARD) {
                                resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE));
                            } else if (winPointsInfo.getType() == CardCollectableResource.ANY_CARD) {
                                resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE, CardColor.GREEN, CardColor.RED));
                            } else if (winPointsInfo.getType() == CardCollectableResource.EARTH) {
                                resources = cardService.countPlayedTags(player, Set.of(Tag.EARTH));
                            }

                            return getWinPoints(resources, winPointsInfo.getPoints(), winPointsInfo.getResources());
                        }
                ).sum();
    }


    private int getWinPoints(int resources, int pointsRatio, int resourcesRatio) {
        if (pointsRatio >= resourcesRatio) {
            return resources * pointsRatio / resourcesRatio;
        } else {
            return pointsRatio * (resources / resourcesRatio);
        }
    }

    /**
     * The win points THIS card contributes in the final position (the same rule the total uses, one card at a time).
     * <p>
     * It exists for the paired-label work (29/11): the terminal margin is dominated by the game's own variance (one card
     * moves it by less than the worlds disagree with each other), so a label that asks "what did THIS card actually
     * produce" needs the card's own component - its points from its resource, its Jupiter/forest/earth multipliers -
     * not the sum over everything.
     */
    /**
     * The points THIS card's resources contribute in the final position (L661). `winPointsOfCard` above excludes the
     * half-point/animal cards because it exists for the float-vs-int check; this one is the SAME rule the final score uses
     * (`getWinPointsFromResourceCards`, the integer rule), one card at a time, so a sum over a player's cards equals the score
     * breakdown's `resourceCards` term. It is the yield instrument's 33 % channel.
     */
    public int resourcePointsOfCard(Player player, MarsGame game, Card card) {
        WinPointsInfo winPointsInfo = card.getCardMetadata().getWinPointsInfo();
        if (winPointsInfo == null || winPointsInfo.getResources() <= 0) {
            return 0;
        }
        int resources = winPointsInfo.getType() == card.getCollectableResource()
                ? player.getCardResourcesCount().getOrDefault(card.getClass(), 0)
                : 0;
        if (winPointsInfo.getType() == CardCollectableResource.FOREST) {
            resources = player.getForests();
        } else if (winPointsInfo.getType() == CardCollectableResource.JUPITER) {
            resources = cardService.countPlayedTags(player, Set.of(Tag.JUPITER));
        } else if (winPointsInfo.getType() == CardCollectableResource.BLUE_CARD) {
            resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE));
        } else if (winPointsInfo.getType() == CardCollectableResource.ANY_CARD) {
            resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE, CardColor.GREEN, CardColor.RED));
        } else if (winPointsInfo.getType() == CardCollectableResource.EARTH) {
            resources = cardService.countPlayedTags(player, Set.of(Tag.EARTH));
        }
        return getWinPoints(resources, winPointsInfo.getPoints(), winPointsInfo.getResources());
    }

    public int winPointsOfCard(Player player, MarsGame game, Card card) {
        WinPointsInfo winPointsInfo = card.getCardMetadata().getWinPointsInfo();
        if (winPointsInfo == null || CARDS_TO_EXCLUDE_FROM_FLOAT_WIN_POINTS_CHECK.contains(card.getClass())) {
            return 0;
        }
        int resources = winPointsInfo.getType() == card.getCollectableResource()
                ? player.getCardResourcesCount().getOrDefault(card.getClass(), 0)
                : 0;
        if (winPointsInfo.getType() == CardCollectableResource.FOREST) {
            resources = player.getForests();
        } else if (winPointsInfo.getType() == CardCollectableResource.JUPITER) {
            resources = cardService.countPlayedTags(player, Set.of(Tag.JUPITER));
        } else if (winPointsInfo.getType() == CardCollectableResource.BLUE_CARD) {
            resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE));
        } else if (winPointsInfo.getType() == CardCollectableResource.ANY_CARD) {
            resources = cardService.countPlayedCards(player, Set.of(CardColor.BLUE, CardColor.GREEN, CardColor.RED));
        } else if (winPointsInfo.getType() == CardCollectableResource.EARTH) {
            resources = cardService.countPlayedTags(player, Set.of(Tag.EARTH));
        }
        return getWinPoints(resources, winPointsInfo.getPoints(), winPointsInfo.getResources());
    }


}
