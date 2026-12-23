package com.terraforming.ares.mars;

import com.terraforming.ares.services.ScopedRandom;

import com.fasterxml.jackson.annotation.JsonIgnore;
import com.terraforming.ares.cards.blue.SelfReplicatingBacteria;
import com.terraforming.ares.model.*;
import com.terraforming.ares.model.awards.*;
import com.terraforming.ares.model.milestones.*;
import com.terraforming.ares.services.CardService;
import com.terraforming.ares.services.ShuffleService;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.springframework.util.CollectionUtils;

import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

/**
 * Created by oleksii.nikitin
 * Creation date 25.04.2022
 */
@Getter
@NoArgsConstructor
public class MarsGame {
    private static final int INITIAL_CORPORATIONS_SIZE = 2;

    private Long id;
    private Map<String, Player> playerUuidToPlayer;
    private Deck projectsDeck;
    private Deck corporationsDeck;
    private Planet planet;
    private Planet planetAtTheStartOfThePhase;
    private StateType stateType;
    @Setter
    private int currentPhase = -1;
    @JsonIgnore
    private int updateCounter;
    private int turns;
    @Setter
    private List<BaseAward> awards;
    @Setter
    private List<Milestone> milestones;
    private boolean hasAi;
    private List<Expansion> expansions;
    @Setter
    private boolean dummyHandMode;
    private List<Integer> dummyHand;
    private List<Integer> usedDummyHand = new ArrayList<>();
    private CrysisData crysisData;
    private String stateReason;

    public MarsGame(List<String> playerNames,
                    int[] extraPoints,
                    int playerHandSize,
                    Deck projectsDeck,
                    Deck corporationsDeck,
                    Planet planet,
                    boolean mulligan,
                    List<BaseAward> awards,
                    List<Milestone> milestones,
                    List<PlayerDifficulty> computers,
                    List<Expansion> expansions,
                    boolean dummyHandMode,
                    List<Integer> dummyHand,
                    CrysisData crysisData) {
        this.projectsDeck = projectsDeck;
        this.corporationsDeck = corporationsDeck;
        this.planet = planet;
        this.awards = awards;
        this.milestones = milestones;
        this.expansions = expansions;
        this.hasAi = (computers.stream().anyMatch(item -> item != null && item != PlayerDifficulty.NONE));
        this.dummyHandMode = dummyHandMode;
        this.dummyHand = new ArrayList<>(dummyHand);
        this.crysisData = crysisData;

        List<Player> players = new ArrayList<>();

        java.util.Random random = ScopedRandom.current();

        for (int i = 0; i < playerNames.size(); i++) {
            Player player = Player.builder()
                    // A DETERMINISTIC id from the pinned source, not `UUID.randomUUID()` (SecureRandom): the uuid keys the player
                    // map, its HashMap iteration order drives the milestone/award tie-break, and a random uuid made a seeded run
                    // irreproducible - so no cell could ever be paired (review 12, 08/12).
                    .uuid(new UUID(random.nextLong(), random.nextLong()).toString() + i)
                    .name(playerNames.get(i))
//                            .hand(Deck.builder().cards(new LinkedList<>(List.of(374))).build())
                    .hand(projectsDeck.dealCardsDeck(playerHandSize))
                    .extraPoints(extraPoints != null && extraPoints.length > i ? extraPoints[i] : 0)
                    .corporations(corporationsDeck.dealCardsDeck(INITIAL_CORPORATIONS_SIZE))
//                    .corporations(Deck.builder().cards(new LinkedList<>(List.of(10108, 10108))).build())
                    .played(Deck.builder().build())
                    //.heat(100)
                    .mulligan(mulligan)
                    .difficulty(computers.get(i))
                    .build();
            players.add(player);
        }

        playerUuidToPlayer = players.stream().collect(Collectors.toMap(Player::getUuid, Function.identity()));

        this.stateType = StateType.PICK_CORPORATIONS;
        this.currentPhase = Constants.PICK_CORPORATIONS_PHASE;
        this.planetAtTheStartOfThePhase = new Planet(planet);
    }


    public MarsGame(MarsGame copy) {
        this.id = copy.id;
        this.playerUuidToPlayer = copy.getPlayerUuidToPlayer().values().stream().map(Player::new).collect(Collectors.toMap(Player::getUuid, Function.identity()));
        this.projectsDeck = new Deck(copy.projectsDeck);
        this.planet = new Planet(copy.planet);
        this.planetAtTheStartOfThePhase = new Planet(copy.planetAtTheStartOfThePhase);
        this.stateType = copy.stateType;
        this.currentPhase = copy.currentPhase;
        this.turns = copy.turns;
        this.awards = copyAwards(copy);
        this.milestones = copyMilestones(copy);
        this.hasAi = copy.hasAi;
        this.expansions = copy.expansions;
        this.dummyHandMode = copy.dummyHandMode;
        this.crysisData = copy.crysisData == null ? null : new CrysisData(copy.crysisData);
        this.updateCounter = copy.updateCounter;
        this.stateReason = copy.stateReason;
        if (copy.dummyHandMode) {
            this.dummyHand = new ArrayList<>(copy.dummyHand);
            this.usedDummyHand = new ArrayList<>(copy.usedDummyHand);
        }
    }

    private List<BaseAward> copyAwards(MarsGame marsGame) {
        List<BaseAward> otherAwards = new ArrayList<>();
        for (BaseAward award : marsGame.getAwards()) {
            BaseAward anotherAward;
            if (award.getType() == AwardType.INDUSTRIALIST) {
                anotherAward = new IndustrialistAward();
            } else if (award.getType() == AwardType.PROJECT_MANAGER) {
                anotherAward = new ProjectManagerAward();
            } else if (award.getType() == AwardType.GENERATOR) {
                anotherAward = new GeneratorAward();
            } else if (award.getType() == AwardType.CELEBRITY) {
                anotherAward = new CelebrityAward();
            } else if (award.getType() == AwardType.COLLECTOR) {
                anotherAward = new CollectorAward();
            } else if (award.getType() == AwardType.RESEARCHER) {
                anotherAward = new ResearcherAward();
            } else if (award.getType() == AwardType.BOTANIST) {
                anotherAward = new BotanistAward();
            } else if (award.getType() == AwardType.FLORA_HARVEST) {
                anotherAward = new FloraHarvestAward();
            } else if (award.getType() == AwardType.BUILDER) {
                anotherAward = new BuilderAward();
            } else if (award.getType() == AwardType.GARDENER) {
                anotherAward = new GardenerAward();
            } else if (award.getType() == AwardType.CRITERION) {
                anotherAward = new CriterionAward();
            } else {
                throw new IllegalStateException("Invalid award type " + award.getType());
            }
            anotherAward.setWinPoints(new ConcurrentHashMap<>(award.getWinPoints()));
            otherAwards.add(anotherAward);
        }
        return otherAwards;
    }

    private List<Milestone> copyMilestones(MarsGame marsGame) {
        List<Milestone> otherMilestones = new ArrayList<>();
        for (Milestone milestone : marsGame.getMilestones()) {
            Milestone anotherMilestone;
            if (milestone.getType() == MilestoneType.BUILDER) {
                anotherMilestone = new BuilderMilestone();
            } else if (milestone.getType() == MilestoneType.DIVERSIFIER) {
                anotherMilestone = new DiversifierMilestone();
            } else if (milestone.getType() == MilestoneType.ENERGIZER) {
                anotherMilestone = new EnergizerMilestone();
            } else if (milestone.getType() == MilestoneType.FARMER) {
                anotherMilestone = new FarmerMilestone();
            } else if (milestone.getType() == MilestoneType.LEGEND) {
                anotherMilestone = new LegendMilestone();
            } else if (milestone.getType() == MilestoneType.MAGNATE) {
                anotherMilestone = new MagnateMilestone();
            } else if (milestone.getType() == MilestoneType.PLANNER) {
                anotherMilestone = new PlannerMilestone();
            } else if (milestone.getType() == MilestoneType.SPACE_BARON) {
                anotherMilestone = new SpaceBaronMilestone();
            } else if (milestone.getType() == MilestoneType.TERRAFORMER) {
                anotherMilestone = new TerraformerMilestone();
            } else if (milestone.getType() == MilestoneType.TYCOON) {
                anotherMilestone = new TycoonMilestone();
            } else if (milestone.getType() == MilestoneType.GARDENER) {
                anotherMilestone = new GardenerMilestone();
            } else if (milestone.getType() == MilestoneType.ECOLOGIST) {
                anotherMilestone = new EcologistMilestone();
            } else if (milestone.getType() == MilestoneType.MINIMALIST) {
                anotherMilestone = new MinimalistMilestone();
            } else if (milestone.getType() == MilestoneType.TERRAN) {
                anotherMilestone = new TerranMilestone();
            } else if (milestone.getType() == MilestoneType.TRIAD_MASTERY) {
                anotherMilestone = new TriadMasteryMilestone();
            } else {
                throw new IllegalStateException("Unknown milestone type");
            }

            anotherMilestone.getAchievedByPlayers().addAll(milestone.getAchievedByPlayers());
            anotherMilestone.getPlayerToValue().putAll(milestone.getPlayerToValue());

            otherMilestones.add(anotherMilestone);
        }
        return otherMilestones;
    }

    /** The projects deck's fingerprint, for a paired cell to verify that both arms saw the same deck. */
    public String deckFingerprint() {
        return projectsDeck.fingerprint();
    }

    public Player getPlayerByUuid(String playerUuid) {
        return getPlayerUuidToPlayer().get(playerUuid);
    }

    public void setId(long id) {
        this.id = id;
    }

    /**
     * Draw detector for the search's fairness (owner, 25/11): every draw from the unknown projects deck goes through
     * {@link #dealCards(int)}. The search probes a candidate on the real deck, reads this mark, and only when a draw
     * happened re-evaluates the candidate under determinized decks (the real order must not enter the score). Draw-free
     * actions pay nothing.
     */
    private static final ThreadLocal<Integer> DEAL_MARK = ThreadLocal.withInitial(() -> 0);

    public static int dealMark() {
        return DEAL_MARK.get();
    }

    public static void resetDealMark() {
        DEAL_MARK.set(0);
    }

    public List<Integer> dealCards(int count) {
        DEAL_MARK.set(DEAL_MARK.get() + 1);
        return projectsDeck.dealCards(count);
    }

    public void mergeDeck(Deck newDeck) {
        LinkedList<Integer> cards = newDeck.getCards();

        cards.removeAll(projectsDeck.getCards());

        playerUuidToPlayer.values().forEach(player -> {
            cards.removeAll(player.getPlayed().getCards());
            cards.removeAll(player.getHand().getCards());
        });

        projectsDeck.addCards(cards);
    }

    public void setStateType(StateType stateType, MarsContext context, String stateReason) {
        this.stateReason = stateReason;
        setStateType(stateType, context);
    }

    public void setStateType(StateType stateType, MarsContext context) {
        final CardService cardService = context.getCardService();

        playerUuidToPlayer.values().forEach(Player::clearPhaseResults);

        assignMilestones(context);
        if (stateType == StateType.GAME_END) {
            assignAwards(cardService);
        }

        this.stateType = stateType;
        switch (stateType) {
            case PICK_CORPORATIONS:
                currentPhase = Constants.PICK_CORPORATIONS_PHASE;
                break;
            case PICK_PHASE:
                currentPhase = -1;
                turns++;
                break;
            case BUILD_GREEN_PROJECTS:
                currentPhase = Constants.BUILD_GREEN_PROJECTS_PHASE;
                break;
            case BUILD_BLUE_RED_PROJECTS:
                currentPhase = Constants.BUILD_BLUE_RED_PROJECTS_PHASE;
                break;
            case PERFORM_BLUE_ACTION:
                currentPhase = Constants.PERFORM_BLUE_ACTION_PHASE;
                break;
            case COLLECT_INCOME:
                currentPhase = Constants.COLLECT_INCOME_PHASE;
                break;
            case DRAFT_CARDS:
                currentPhase = Constants.DRAFT_CARDS_PHASE;
                break;
            case SELL_EXTRA_CARDS:
                currentPhase = Constants.SELL_EXTRA_CARDS_PHASE;
                break;
            default:
                currentPhase = -1;
        }
        if (currentPhase != -1) {
            planetAtTheStartOfThePhase = new Planet(planet);
        }

    }

    private void assignAwards(CardService cardService) {
        awards.forEach(award -> award.assignWinners(playerUuidToPlayer.values(), cardService));
    }

    /** Assign award winners on a valuation copy (cf. refreshMilestonesForValuation) without changing stateType. */
    public void refreshAwardsForValuation(CardService cardService) {
        if (awards != null && cardService != null) {
            awards.forEach(award -> award.assignWinners(playerUuidToPlayer.values(), cardService));
        }
    }

    /**
     * Assigns the milestones that the CURRENT state already satisfies, without waiting for the next state transition.
     *
     * <p>Why (owner's observation, 09/12): the engine calls {@link #assignMilestones(MarsContext)} only from
     * {@code setStateType}, i.e. at a state CHANGE. A one-ply search evaluates a candidate on a copy mid-phase, where the
     * milestone the candidate just completed is still "not achieved" - so the +3 points (and the denial of the milestone to the
     * opponent) are invisible to the critic, and the player systematically undervalues the card that completes one. The census
     * agrees: milestones 3.8 against NETWORK's 5.4.
     *
     * <p>The card effects that fire on a milestone ({@code onMilestoneGained}) ARE run: Austellar Corporation's whole point is
     * +3 TR when its cube's milestone is gained, and Zoos adds an animal - a valuation that skips them is blind to exactly the
     * cards the owner asked about. The context is built by the caller with the services those effects use (game, card service,
     * card-resource service).
     */
    public void refreshMilestonesForValuation(MarsContext context) {
        boolean debug = Boolean.parseBoolean(System.getProperty("ares.agent.debugMilestones", "false"));
        java.util.Set<String> before = debug ? achievedNames() : null;
        assignMilestones(context.getCardService(), context);
        if (debug) {
            java.util.Set<String> after = achievedNames();
            after.removeAll(before);
            for (String name : after) {
                System.out.println("[MILESTONE-VALUATION] " + name + " newly achieved on a valuation copy (turn " + turns + ")");
            }
        }
    }

    /** The milestones achieved by anyone, by name - a diagnostic only. */
    private java.util.Set<String> achievedNames() {
        java.util.Set<String> names = new java.util.HashSet<>();
        for (Milestone milestone : milestones) {
            if (milestone.isAchieved()) {
                names.add(milestone.getType().name());
            }
        }
        return names;
    }

    private void assignMilestones(MarsContext context) {
        assignMilestones(context.getCardService(), context);
    }

    private void assignMilestones(CardService cardService, MarsContext context) {
        final CardService cards = cardService;
        milestones.stream()
                .filter(milestone -> !milestone.isAchieved())
                .forEach(milestone -> {
                            playerUuidToPlayer.values()
                                    .stream()
                                    .filter(player -> milestone.isAchievable(player, cards))
                                    .forEach(milestone::setAchieved);
                            if (milestone.isAchieved()) {
                                playerUuidToPlayer.values()
                                        .forEach(player -> {
                                            milestone.setValue(player, milestone.getValue(player, cards));
                                            if (milestone.isAchieved(player) && context != null) {
                                                player.getPlayed().getCards().stream().map(cards::getCard).forEach(card -> card.onMilestoneGained(context, player, milestone));
                                            }
                                        });
                            }
                        }
                );
    }

    public void iterateUpdateCounter() {
        this.updateCounter++;
    }

    public boolean timeToSave() {
        return this.stateType == StateType.GAME_END || this.updateCounter % 10 == 0;
    }

    @JsonIgnore
    public int getCurrentDummyHand() {
        if (!isDummyHandMode()) {
            throw new IllegalStateException("Dummy hand only available in dummy hand mode");
        }
        if (CollectionUtils.isEmpty(usedDummyHand)) {
            throw new IllegalStateException("Calling get from dummy hand before it was initialized");
        }
        return usedDummyHand.get(usedDummyHand.size() - 1);
    }

    public void updateDummyHand(ShuffleService shuffleService) {
        if (!isDummyHandMode()) {
            throw new IllegalStateException("Dummy hand only available in dummy hand mode");
        }
        if (CollectionUtils.isEmpty(dummyHand)) {
            dummyHand = IntStream.rangeClosed(1, 5).boxed().collect(Collectors.toList());
            shuffleService.shuffle(dummyHand);
            usedDummyHand = new ArrayList<>();
        }
        usedDummyHand.add(dummyHand.get(0));
        dummyHand.remove(0);
    }

    @JsonIgnore
    public boolean isCrysis() {
        return crysisData != null;
    }

    @JsonIgnore
    public boolean gameEndCondition() {
        return !isCrysis() && planet.isOceansMax() && planet.isTemperatureMax() && planet.isOxygenMax() && (!expansions.contains(Expansion.INFRASTRUCTURE) || planet.isInfrastructureMax());
    }
}
