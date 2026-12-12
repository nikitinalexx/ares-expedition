package com.terraforming.ares.services.ai;

import com.terraforming.ares.cards.blue.*;
import com.terraforming.ares.cards.corporations.GenericDummyCard;
import com.terraforming.ares.cards.green.BusinessNetwork;
import com.terraforming.ares.model.Card;
import com.terraforming.ares.model.CardAction;
import com.terraforming.ares.model.awards.AwardType;
import com.terraforming.ares.model.milestones.MilestoneType;
import com.terraforming.ares.services.agent.ObservationLayout;
import com.terraforming.ares.validation.action.FibrousCompositeActionValidator;

import java.util.List;
import java.util.Set;

public final class AiConstants {
    private AiConstants() {

    }

    public static final int BACTERIAL_AGGREGATES_COUNT_FOR_MICROBE_PUT = 4;

    /**
     * The V2 block sizes, per layout (10/12, L641): the eleventh milestone adds four columns to the table block and four to the
     * hand block, so 417/481 become 421/485 and the total 898 becomes 906. The mask's baseSize must equal TOTAL_SIZE.
     */
    public static final int TABLE_VECTOR_SIZE = ObservationLayout.BUILDER ? 421 : 417;
    public static final int HAND_VECTOR_SIZE = ObservationLayout.BUILDER ? 485 : 481;

    /** The four hand-side milestone columns sit after this many table columns; the offset must move with the layout. */
    public static final int HAND_BIT_MASKS_OFFSET = ObservationLayout.BUILDER ? 538 : 534;

    /**
     * The shapes NETWORK's own trained files were built with (`iter4_epoch_2_93.zip` and friends). They are a property of THOSE
     * FILES, not of our encoder, so they must not follow the layout switch: with 421/485 the loader computed 1 515 521 parameters
     * for a file that has 1 511 425 and refused to start (L641 execution).
     */
    public static final int NETWORK_TABLE_SIZE = 417;
    public static final int NETWORK_HAND_SIZE = 481;

    public static final int TOTAL_SIZE = TABLE_VECTOR_SIZE + HAND_VECTOR_SIZE;


    /** The 898-value normalisation of the first layout; the effective vector is built from it below. */
    private static final float[] NORMALIZATION_2026_01 = new float[]{
            1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 4.3307333f, 4.3307333f, 1.0f, 4.465908f, 4.465908f, 1.0f, 4.0430512f, 4.0430512f, 1.0f, 2.944439f, 2.944439f, 1.0f, 4.0775375f, 4.0775375f, 1.0f, 2.8903718f, 2.8903718f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 52.0f, 20.0f, 13.0f, 5.666667f, 100.0f, 52.0f, 121.0f, 13.0f, 11.0f, 30.0f, 56.0f, 10.0f, 393.0f, 83.0f, 200.0f, 58.0f, 25.0f, 31.0f, 34.0f, 20.0f, 14.0f, 19.0f, 18.0f, 14.0f, 16.0f, 27.0f, 7.0f, 9.0f, 15.0f, 1.0f, 1.0f, 1.0f, 2.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 45.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 23.0f, 48.0f, 31.0f, 26.0f, 38.0f, 39.0f, 36.0f, 36.0f, 19.0f, 42.0f, 30.0f, 34.0f, 36.0f, 33.0f, 15.0f, 60.0f, 5.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 52.0f, 20.0f, 13.0f, 5.666667f, 100.0f, 52.0f, 121.0f, 13.0f, 11.0f, 30.0f, 56.0f, 10.0f, 393.0f, 83.0f, 200.0f, 58.0f, 25.0f, 31.0f, 34.0f, 20.0f, 14.0f, 19.0f, 18.0f, 14.0f, 16.0f, 27.0f, 7.0f, 9.0f, 15.0f, 1.0f, 1.0f, 1.0f, 2.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 45.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 23.0f, 48.0f, 31.0f, 26.0f, 38.0f, 39.0f, 36.0f, 36.0f, 19.0f, 42.0f, 30.0f, 34.0f, 36.0f, 33.0f, 15.0f, 60.0f, 5.0f, 1.0f, 1.0f, 1.0f, 52.0f, 58.0f, 25.0f, 31.0f, 4.3307333f, 83.0f, 30.0f, 5.3033047f, 4.0430512f, 10.0f, 13.0f, 11.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 4.3307333f, 4.3307333f, 1.0f, 4.465908f, 4.465908f, 1.0f, 4.0430512f, 4.0430512f, 1.0f, 2.944439f, 2.944439f, 1.0f, 4.0775375f, 4.0775375f, 1.0f, 2.8903718f, 2.8903718f, 20.0f, 14.0f, 19.0f, 18.0f, 14.0f, 16.0f, 27.0f, 7.0f, 9.0f, 15.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 2.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f
};

    /**
     * The normalisation of the ACTIVE layout. The 2026-12 layout inserts four {@code 1.0f} at index 43 (after Terraformer's three
     * columns and the first nine milestone types' 4 x 9 = 36, GARDENER ending at 42; BUILDER follows), and the four inserted
     * columns are raw counts, so their scale is 1.0 like every other milestone column.
     *
     * <p>Why it is built and not pasted: appending the four values to the literal would keep the array at 906 entries and shift
     * every column after 46 by four with nothing to catch it (the critic's C3, 10/12).
     */
    public static final float[] NORMALIZATION_VECTOR = buildNormalization(NORMALIZATION_2026_01);

    private static float[] buildNormalization(float[] base) {
        if (!ObservationLayout.BUILDER) {
            return base;
        }
        if (base.length != 898) {
            throw new IllegalStateException("the 2026-01 normalisation is " + base.length + " values, expected 898");
        }
        // the four columns go into BOTH blocks (the milestone feature is registered in the table and the hand encoder), so the
        // array grows twice: after GARDENER in the table block (43) and after GARDENER in the hand block (421 + 43 = 464, once
        // the first insertion has shifted everything after it by four)
        float[] grown = insert(base, 43, 4);
        grown = insert(grown, TABLE_VECTOR_SIZE + 43, 4);
        if (grown.length != TOTAL_SIZE) {
            throw new IllegalStateException("the normalisation is " + grown.length + " values, the layout wants " + TOTAL_SIZE);
        }
        return grown;
    }

    private static float[] insert(float[] base, int at, int count) {
        float[] grown = new float[base.length + count];
        System.arraycopy(base, 0, grown, 0, at);
        for (int i = 0; i < count; i++) {
            grown[at + i] = 1.0f;
        }
        System.arraycopy(base, at, grown, at + count, base.length - at);
        return grown;
    }

    public static final int CEOS_FAVORITE_PROJECT_DUMMY_ID = 20000;
    public static final int SYNTHETIC_CATASTOPHY_DUMMY_ID = 20001;
    public static final int PRIVATE_INVESTOR_BEACH_DUMMY_ID = 20002;
    public static final int RESEARCH_GRANT_DUMMY_ID = 20003;
    public static final int GENERIC_DUMMY_ID = 20100;
    public static final int SYNTHETIC_CATASTROPHY_CARD_ID = 218;

    public static final Card GENERIC_DUMMY_CARD = new GenericDummyCard(AiConstants.GENERIC_DUMMY_ID);
    public static final Card RESEARCH_GRANT_DUMMY_CARD = new ResearchGrantDummy(AiConstants.RESEARCH_GRANT_DUMMY_ID);

    /**
     * The milestone types the observation encodes, in the order the feature writes them. BUILDER is appended LAST (after
     * GARDENER) so the existing forty milestone columns keep their positions and the insertion is one contiguous four (10/12).
     */
    public static final List<MilestoneType> MILESTONE_TYPES = ObservationLayout.BUILDER
            ? List.of(
                    MilestoneType.DIVERSIFIER,
                    MilestoneType.ENERGIZER,
                    MilestoneType.FARMER,
                    MilestoneType.LEGEND,
                    MilestoneType.MAGNATE,
                    MilestoneType.PLANNER,
                    MilestoneType.SPACE_BARON,
                    MilestoneType.TERRAFORMER,
                    MilestoneType.TYCOON,
                    MilestoneType.GARDENER,
                    MilestoneType.BUILDER)
            : List.of(
                    MilestoneType.DIVERSIFIER,
                    MilestoneType.ENERGIZER,
                    MilestoneType.FARMER,
                    MilestoneType.LEGEND,
                    MilestoneType.MAGNATE,
                    MilestoneType.PLANNER,
                    MilestoneType.SPACE_BARON,
                    MilestoneType.TERRAFORMER,
                    MilestoneType.TYCOON,
                    MilestoneType.GARDENER);

    public static final List<AwardType> AWARD_TYPES = List.of(
            AwardType.CELEBRITY,
            AwardType.COLLECTOR,
            AwardType.GENERATOR,
            AwardType.INDUSTRIALIST,
            AwardType.PROJECT_MANAGER,
            AwardType.RESEARCHER
    );

    public static final Set<Class<?>> ACTIONS_WITHOUT_INPUT_PARAMS = Set.of(
            AquiferPumping.class,
            ArtificialJungle.class,
            AssetLiquidation.class,
            Birds.class,
            BuffedBirds.class,
            Penguins.class,
            BrainstormingSession.class,
            CaretakerContract.class,
            CircuitBoardFactory.class,
            CommunityGardens.class,
            DevelopedInfrastructure.class,
            Sawmill.class,
            InterplanetarySuperhighway.class,
            DevelopmentCenter.class,
            FarmersMarket.class,
            HydroElectricEnergy.class,
            IronWorks.class,
            MatterManufactoring.class,
            BusinessNetwork.class,
            SolarPunk.class,
            Steelworks.class,
            Tardigrades.class,
            ThinkTank.class,
            VolcanicPools.class,
            WaterImportFromEuropa.class,
            WoodBurningStoves.class,
            ProgressivePolicies.class,
            DroneAssistedConstruction.class,
            FibrousCompositeActionValidator.class,
            SoftwareStreamlining.class,
            CityCouncil.class,
            CommunityAfforestation.class,
            GasCooledReactors.class
    );

    public static final Set<CardAction> CARD_ACTIONS_WITH_PHASE_UPGRADE_EFFECT = Set.of(
            CardAction.UPDATE_PHASE_CARD,
            CardAction.SOFTWARE_STREAMLINING
    );

    public static final boolean ENABLE_AI_EXPLORATION = false;
    public static final boolean EXPLORATION_ON_CORP_PICK = false;
    public static final boolean COLLECT_CARD_RANK_STATS = false;
}
