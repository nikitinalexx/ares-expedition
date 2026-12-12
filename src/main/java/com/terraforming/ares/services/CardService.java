package com.terraforming.ares.services;

import com.terraforming.ares.mars.MarsGame;
import com.terraforming.ares.model.*;
import org.springframework.stereotype.Service;
import org.springframework.util.CollectionUtils;

import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

/**
 * Created by oleksii.nikitin
 * Creation date 25.04.2022
 */
@Service
public class CardService {
    private final ShuffleService shuffleService;
    private final Map<Expansion, Map<Integer, Card>> projects;
    private final Map<Integer, Card> baseCorporations;
    private final Map<Integer, Card> discoveryCorporations;
    private final Map<Integer, Card> buffedCorporations;
    private final Map<Integer, Card> buffedProjects;
    private final Map<Integer, Card> buffedCorporationsMapping;
    private final Map<Integer, Card> buffedProjectsMapping;
    private final Set<Integer> crysisExcludedCards;
    private final Map<Integer, CrysisCard> crysisCards;
    private final Map<Integer, Card> specialDummyCards;
    /** Flat id -> card table (see {@link #buildById}): the hot-path lookup. */
    private final Card[] byId;

    private final Set<Integer> crysisCardsTier1;
    private final Set<Integer> crysisCardsTier2;
    private final Set<Integer> crysisCardsTier3;
    private final Set<Integer> crysisCardsTier4;
    private final Set<Integer> crysisCardsTier5;


    public CardService(CardFactory cardFactory, ShuffleService shuffleService) {
        this.shuffleService = shuffleService;
        projects = cardFactory.createAllProjects();
        baseCorporations = cardFactory.createBaseCorporations();
        discoveryCorporations = cardFactory.createDiscoveryCorporations();
        buffedCorporations = cardFactory.createBuffedCorporations();
        buffedProjects = cardFactory.createBuffedProjects();
        buffedCorporationsMapping = cardFactory.getBuffedCorporationsMapping();
        buffedProjectsMapping = cardFactory.getBuffedProjectsMapping();
        crysisExcludedCards = cardFactory.getCrysisExcludedCards();
        this.crysisCards = cardFactory.getCrysisCards().stream().collect(
                Collectors.toMap(CrysisCard::getId, Function.identity())
        );
        this.specialDummyCards = cardFactory.getSpecialDummyCards();

        this.crysisCardsTier1 = getCrysisCardsByTier(cardFactory, CardTier.T1);
        this.crysisCardsTier2 = getCrysisCardsByTier(cardFactory, CardTier.T2);
        this.crysisCardsTier3 = getCrysisCardsByTier(cardFactory, CardTier.T3);
        this.crysisCardsTier4 = getCrysisCardsByTier(cardFactory, CardTier.T4);
        this.crysisCardsTier5 = getCrysisCardsByTier(cardFactory, CardTier.T5);
        this.byId = buildById();
    }

    /**
     * One flat id -> card table, built once at startup.
     *
     * <p>Why (owner, 20/11): `getCard` was iterating every expansion's map plus four more maps per call, and the observation builder calls it for
     * every card in the hand and on the table, tens of thousands of times per game. A single array index removes the eight hash lookups and the
     * boxing on the hottest path in the simulator. The fill order mirrors the check order of {@link #slowGetCard}: the source checked first is
     * written LAST, so it wins where two sources carry the same id.
     */
    private Card[] buildById() {
        int max = 0;
        for (Map<Integer, Card> cards : projects.values()) {
            for (Integer id : cards.keySet()) {
                max = Math.max(max, id);
            }
        }
        for (Map<Integer, Card> cards : List.of(discoveryCorporations, baseCorporations, buffedProjects,
                specialDummyCards, buffedCorporations)) {
            for (Integer id : cards.keySet()) {
                max = Math.max(max, id);
            }
        }
        Card[] table = new Card[max + 1];
        for (Map.Entry<Integer, Card> entry : buffedCorporations.entrySet()) {
            table[entry.getKey()] = entry.getValue();
        }
        for (Map.Entry<Integer, Card> entry : specialDummyCards.entrySet()) {
            table[entry.getKey()] = entry.getValue();
        }
        for (Map.Entry<Integer, Card> entry : buffedProjects.entrySet()) {
            table[entry.getKey()] = entry.getValue();
        }
        for (Map.Entry<Integer, Card> entry : baseCorporations.entrySet()) {
            table[entry.getKey()] = entry.getValue();
        }
        for (Map.Entry<Integer, Card> entry : discoveryCorporations.entrySet()) {
            table[entry.getKey()] = entry.getValue();
        }
        for (Map<Integer, Card> cards : projects.values()) {
            for (Map.Entry<Integer, Card> entry : cards.entrySet()) {
                table[entry.getKey()] = entry.getValue();
            }
        }
        return table;
    }

    private Set<Integer> getCrysisCardsByTier(CardFactory cardFactory, CardTier tier) {
        return cardFactory.getCrysisCards()
                .stream().filter(card -> card.tier() == tier)
                .map(CrysisCard::getId).collect(Collectors.toSet());
    }

    public Deck createProjectsDeck(List<Expansion> expansions) {
        Stream<Integer> cardIdsStream = expansions.stream()
                .filter(projects::containsKey)
                .map(projects::get)
                .flatMap(cards -> cards.keySet().stream());

        if (expansions.contains(Expansion.CRYSIS)) {
            cardIdsStream = cardIdsStream
                    .filter(cardId -> !crysisExcludedCards.contains(cardId));
        }
        if (expansions.contains(Expansion.EXPERIMENTAL)) {
            cardIdsStream = cardIdsStream.map(cardId -> {
                if (buffedProjectsMapping.containsKey(cardId)) {
                    return buffedProjectsMapping.get(cardId).getId();
                } else {
                    return cardId;
                }
            });
        }
        return createAndShuffleDeck(cardIdsStream);
    }

    public Deck createCorporationsDeck(Set<Expansion> expansions) {
        Map<Integer, Card> corporations = new HashMap<>();
        if (expansions.contains(Expansion.BASE)) {
            corporations.putAll(this.baseCorporations);
        }

        if (expansions.contains(Expansion.BUFFED_CORPORATION)) {
            corporations.putAll(this.buffedCorporationsMapping);
        }

        if (expansions.contains(Expansion.DISCOVERY)) {
            corporations.putAll(this.discoveryCorporations);
        }

        corporations = corporations.values()
                .stream()
                .filter(card -> card.isSupportedByExpansionSet(expansions))
                .collect(Collectors.toMap(Card::getId, Function.identity()));

        return createAndShuffleDeck(
                corporations.values().stream().map(Card::getId)
        );
    }

    public Deck createCrysisDeck(List<Expansion> expansions, int playerCount) {
        if (!expansions.contains(Expansion.CRYSIS)) {
            return Deck.builder().build();
        }

        LinkedList<Integer> crysisDeck = new LinkedList<>();

        crysisDeck.addAll(prepareCrisisTier1Cards(playerCount));
        crysisDeck.addAll(prepareCrisisTier2Cards(playerCount));
        crysisDeck.addAll(prepareCrisisTier3Cards(playerCount));
        crysisDeck.addAll(prepareCrisisTier4Cards(playerCount));
        crysisDeck.addAll(prepareCrisisTier5Cards(playerCount));

        return Deck.builder()
                .cards(crysisDeck)
                .build();
    }

    private List<Integer> prepareCrisisTier1Cards(int playerCount) {
        final List<Integer> tier1CardsByPlayer = filterCrysisCardsByPlayerCount(crysisCardsTier1, playerCount);
        removeRandomCards(tier1CardsByPlayer, 1);
        shuffleService.shuffle(tier1CardsByPlayer);
        return tier1CardsByPlayer;
    }

    private List<Integer> prepareCrisisTier2Cards(int playerCount) {
        final List<Integer> tier2CardsByPlayer = filterCrysisCardsByPlayerCount(crysisCardsTier2, playerCount);
        removeRandomCards(tier2CardsByPlayer, 2);
        shuffleService.shuffle(tier2CardsByPlayer);
        return tier2CardsByPlayer;
    }

    private List<Integer> prepareCrisisTier3Cards(int playerCount) {
        final List<Integer> tier3CardsByPlayer = filterCrysisCardsByPlayerCount(crysisCardsTier3, playerCount);
        removeRandomCards(tier3CardsByPlayer, 2);
        shuffleService.shuffle(tier3CardsByPlayer);
        return tier3CardsByPlayer;
    }

    private List<Integer> prepareCrisisTier4Cards(int playerCount) {
        final List<Integer> tier4CardsByPlayer = filterCrysisCardsByPlayerCount(crysisCardsTier4, playerCount);
        shuffleService.shuffle(tier4CardsByPlayer);
        return tier4CardsByPlayer;
    }

    private List<Integer> prepareCrisisTier5Cards(int playerCount) {
        final List<Integer> tier5CardsByPlayer = filterCrysisCardsByPlayerCount(crysisCardsTier5, playerCount);
        shuffleService.shuffle(tier5CardsByPlayer);
        return tier5CardsByPlayer;
    }

    private void removeRandomCards(List<Integer> cards, int count) {
        if (cards.size() < count) {
            throw new IllegalStateException("Unable to create a Crisis deck");
        }
        java.util.Random random = ScopedRandom.current();
        for (int i = 0; i < count; i++) {
            cards.remove(random.nextInt(cards.size()));
        }
    }

    private List<Integer> filterCrysisCardsByPlayerCount(Set<Integer> cards, int playerCount) {
        return cards.stream().map(this::getCrysisCard)
                .filter(card -> card.playerCount() == playerCount)
                .map(CrysisCard::getId)
                .collect(Collectors.toList());
    }

    private Deck createAndShuffleDeck(Stream<Integer> cards) {
        LinkedList<Integer> cardsList = cards.collect(Collectors.toCollection(LinkedList::new));

        shuffleService.shuffle(cardsList);

        return Deck.builder().cards(cardsList).build();
    }

    public Card getCard(int id) {
        if (id >= 0 && id < byId.length) {
            Card fast = byId[id];
            if (fast != null) {
                return fast;
            }
        }
        return slowGetCard(id);
    }

    /**
     * The original lookup, kept for the ids the flat table does not carry (an unknown id must still return null rather than throw) and as the
     * reference the equivalence test compares the fast path against.
     */
    Card slowGetCard(int id) {
        Card card;

        for (Map.Entry<Expansion, Map<Integer, Card>> expansionEntry : projects.entrySet()) {
            card = expansionEntry.getValue().get(id);
            if (card != null) {
                return card;
            }
        }

        card = discoveryCorporations.get(id);
        if (card != null) {
            return card;
        }

        card = baseCorporations.get(id);
        if (card != null) {
            return card;
        }

        if (buffedProjects.containsKey(id)) {
            return buffedProjects.get(id);
        }

        if (specialDummyCards.containsKey(id)) {
            return specialDummyCards.get(id);
        }

        return buffedCorporations.get(id);
    }

    public CrysisCard getCrysisCard(int id) {
        return crysisCards.get(id);
    }

    public int countCardTagsWithDynamic(Card card, Player player, Set<Tag> tagsToCount) {
        int tagCount = 0;

        if (card == null) {
            System.out.println("Card is null");
        }

        if (card.getTags().contains(Tag.DYNAMIC) && player.getCardToTag().containsKey(card.getClass())
                && player.getCardToTag().get(card.getClass()).stream().anyMatch(tagsToCount::contains)) {
            tagCount++;
        }

        return tagCount + (int) card.getTags().stream().filter(tagsToCount::contains).count();
    }

    public int countCardTags(Card card, Set<Tag> tags, Map<Integer, List<Integer>> input) {
        int tagCount = 0;

        if (input != null && input.containsKey(InputFlag.TAG_INPUT.getId())) {
            List<Integer> tagInput = input.get(InputFlag.TAG_INPUT.getId());

            if (tags.contains(Tag.byIndex(tagInput.get(0)))) {
                tagCount++;
            }
        }

        return tagCount + (int) card.getTags().stream().filter(tags::contains).count();
    }

    public List<Tag> getCardTags(Card card, Map<Integer, List<Integer>> input) {
        List<Tag> result = new ArrayList<>(card.getTags());

        if (input != null && input.containsKey(InputFlag.TAG_INPUT.getId())) {
            List<Integer> tagInput = input.get(InputFlag.TAG_INPUT.getId());
            result.remove(Tag.DYNAMIC);
            result.add(Tag.byIndex(tagInput.get(0)));
        }

        return result;
    }

    public int countPlayedTags(Player player, Set<Tag> tagsToCheck) {
        if (player == null || player.getPlayed() == null || CollectionUtils.isEmpty(player.getPlayed().getCards())) {
            return 0;
        }

        int result = 0;

        for (var rawCard : player.getPlayed().getCards()) {
            var card = getCard(rawCard);

            var dynamicTags = player.getCardToTag().get(card.getClass());
            if (dynamicTags != null) {
                for (var tag : dynamicTags) {
                    if (tagsToCheck.contains(tag)) {
                        result++;
                    }
                }
            }

            for (var tag : card.getTags()) {
                if (tagsToCheck.contains(tag)) {
                    result++;
                }
            }
        }

        return result;
    }

    public int countCardsWithoutTags(Player player) {
        if (player == null || player.getPlayed() == null || CollectionUtils.isEmpty(player.getPlayed().getCards())) {
            return 0;
        }

        return (int) (
                player.getPlayed().getCards().stream().map(this::getCard)
                        .filter(card -> CollectionUtils.isEmpty(card.getTags()))
                        .count()
        );
    }

    public int[] countPlayedTags(Player player) {
        if (player == null
                || player.getPlayed() == null
                || CollectionUtils.isEmpty(player.getPlayed().getCards())) {
            return new int[Tag.values().length];
        }

        int[] counts = new int[Tag.values().length];

        // 1. Теги из cardToTag
        Map<?, List<Tag>> cardToTag = player.getCardToTag();
        if (cardToTag != null && !cardToTag.isEmpty()) {
            for (List<Tag> tags : cardToTag.values()) {
                if (tags == null) continue;
                for (Tag tag : tags) {
                    counts[tag.ordinal()]++;
                }
            }
        }

        // 2. Теги из played cards
        for (int cardRef : player.getPlayed().getCards()) {
            Card card = getCard(cardRef);
            if (card == null) continue;

            List<Tag> tags = card.getTags();
            if (tags == null) continue;

            for (Tag tag : tags) {
                counts[tag.ordinal()]++;
            }
        }

        return counts;
    }


    public Map<Tag, Long> countTagsOnCards(List<Card> cards) {
        return cards.stream().flatMap(card -> card.getTags().stream()).collect(Collectors.groupingBy(tag -> tag, Collectors.counting()));
    }

    public int countUniquePlayedTags(Player player) {
        return countUniquePlayedTags(player, Arrays.stream(Tag.values()).filter(tag -> tag != Tag.DYNAMIC).collect(Collectors.toSet()));
    }

    public int countUniquePlayedTags(Player player, Set<Tag> tagsToCheck) {
        if (player == null || player.getPlayed() == null || CollectionUtils.isEmpty(player.getPlayed().getCards())) {
            return 0;
        }

        return (int)
                Stream.concat(
                        player.getPlayed().getCards().stream().map(this::getCard)
                                .filter(card -> player.getCardToTag().containsKey(card.getClass()))
                                .flatMap(card -> player.getCardToTag().get(card.getClass()).stream())
                                .filter(tagsToCheck::contains),
                        player.getPlayed()
                                .getCards()
                                .stream()
                                .map(this::getCard)
                                .flatMap(card -> card.getTags().stream())
                                .filter(tagsToCheck::contains)
                ).distinct().count();

    }

    public int countPlayedCards(Player player, Set<CardColor> colors) {
        if (player == null || player.getPlayed() == null || CollectionUtils.isEmpty(player.getPlayed().getCards())) {
            return 0;
        }

        return (int) player.getPlayed()
                .getCards()
                .stream()
                .map(this::getCard)
                .map(Card::getColor)
                .filter(colors::contains)
                .count();
    }

    public List<Integer> dealCards(MarsGame game, int count) {
        int size = game.getProjectsDeck().size();
        if (size < count) {
            Deck newProjectsDeck = createProjectsDeck(game.getExpansions());
            game.mergeDeck(newProjectsDeck);
        }
        return game.dealCards(count);
    }

    public Integer dealCardWithTag(Tag tag, MarsGame game) {
        // THE CARDS PASSED ON THE WAY GO TO THE BOTTOM, NOT OUT OF THE GAME (12/13). This loop used to deal until it found the
        // tagged card and drop everything it revealed: the deck is a finite, fully accounted set of cards, so every build of
        // ProcessingPlant / BuffedEcoline / BuffedMiningGuild silently deleted a handful of cards from the game.
        List<Integer> passed = new ArrayList<>();
        try {
            while (true) {
                List<Integer> cards = dealCards(game, 1);
                if (CollectionUtils.isEmpty(cards)) {
                    break;
                }
                Integer cardId = cards.get(0);

                final Card card = getCard(cardId);

                if (card.getTags().contains(tag) || card.getTags().contains(Tag.DYNAMIC)) {
                    return cardId;
                }
                passed.add(cardId);
            }
        } finally {
            for (Integer cardId : passed) {
                game.getProjectsDeck().addCard(cardId);   // addCard appends: the bottom of the LinkedList deck
            }
        }
        throw new IllegalStateException("Unable to find a card with tag");
    }

}
