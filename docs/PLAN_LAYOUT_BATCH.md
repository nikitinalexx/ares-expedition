# The layout batch: BUILDER + resource stocks (queued, critic's conditions)

**Status: queued by the owner (10/12, "when there is time"). Not signed yet.** The first draft was refused by the critic with
five conditions; this file is the revision checklist, so the next attempt starts from the ruling and not from scratch.

## What is measured (L636)

- The milestone pool has **11** types (`AchievementsFactory.createMilestones`), the observation encodes **10**
  (`AiConstants.MILESTONE_TYPES`): `BUILDER` (8 building tags) has **no columns** - not its progress, not the opponent's, not the
  Austellar cue.
- At rounds 0-1, **72.9 %** of rows show three milestones in play and **27.1 %** show two - exactly the 3/11 chance that BUILDER
  was drawn. The corporation candidate features DO know 15 milestone types, so the search can choose "cube on BUILDER" while the
  afterstate cannot represent it.
- The scales themselves are fine: one column per type, normalised by that type's own target (measured: Gardener 0/1/3/2/3/1,
  Energizer 1/10 steps, Farmer 1/5, SpaceBaron 1/7, Magnate 1/8, Terraformer continuous).
- The second gap in the same block: **steel and titanium stocks are absent** (only their incomes); `mc`, `plants`, `heat` stocks
  exist (`mc` max 0.50, `plants` 0.25, `heat` 0.41 in `fresh20k`). L622 measured resources-on-cards as 33.4 % of the margin's
  variance against the milestone channel's 1.3 %, so the stocks are the bigger item and ride in the same layout bump.

## The critic's conditions (10/12, REFUSE with five named edits)

1. **The 4 columns are not append-only.** `MilestonesAwardsFeature` sits INSIDE the V2 vector (column 3, `CompleteTableEncoder`
   `//total 61`), so the edit moves everything after column 61: `TABLE_VECTOR_SIZE 417 -> 421`, `TOTAL_SIZE 898 -> 902`,
   `NORMALIZATION_VECTOR` needs four values INSERTED at index 61, and **`HAND_BIT_MASKS_OFFSET = 534` must become 538` - it is a
   literal with no assertion, and missing it scrambles NETWORK's hand bits silently.
2. **The mask is regenerated, never shifted** (`observation/v3_mask.json` baseSize = TOTAL_SIZE); `pad_model.py`'s
   append-only premise becomes false and must be forbidden, `remap_model.py` is the tool.
3. **The champion must be remapped first** (`remap_model.py`), because every brick fails to load at a different `obsSize`
   (`MlpValueModel` throws). The bundle has **six** models: policy, value_1..3, phase, mulligan - and the mulligan carries a
   different deployed hash (`bc449b70`), so it must be retrained or explicitly remapped, not silently reused.
4. **Acceptance pre-declared**: k=3 seeds, each anchor clearing the champion's **66.6 +- 1.0** (L627); a mirror against the
   remapped champion >= 50 as a guard; RANDOM sanity within 5 points.
5. **The reset is paid once**: BUILDER alone is not worth a new lineage (the whole milestone channel is worth +0.78 +- 0.95), so
   the bump carries the stocks too, and the attribution is by zeroing one block at a time in training on the same pack and seed.
6. **No-ops to avoid**: a new `names_builder.json` (never overwrite `names_now.json`, which ~25 scripts read); the guard is a
   startup assertion that the encoded set is a superset of the factory's base pool plus a per-game counter of unencoded types
   that FAILS the corpus run (an exception on the encoder's hot path would break 64 % of games under EXPANSION_EXPERIMENTAL);
   `milestone_scale.py` reads "no row < 3 and no row > 3" at rounds 0-1 and prints BUILDER's marginal (must be ~27.2 %).
7. Assert `names().length == 1260` (not assume 1260: the block is registered in `CompleteTableEncoder` AND `CompleteHandEncoder`,
   so the naive edit adds 8 raw columns and the mask must drop the four hand-side duplicates).

## Cost (critic's estimate, accepted)

Code 4-6 h (five coupled constants, mask, guard, a golden test), corpus 2-3 h (6 000 games), pack+train ~1 h, gates 3-6 h
(three trios with their own anchors and the remapped-champion control). Total **10-14 h**, i.e. a night and a half, and the
league resets: no old-layout bundle can sit in the same JVM cell as a new-layout one.

## The check that must pass before the first game

- off: 1256 columns and hash exactly `99e231bd30b9cf8e`; on: 1260 and a different hash;
- `names()` on the new layout equals the old names with exactly four insertions at the printed positions;
- the mask is regenerated and `HAND_BIT_MASKS_OFFSET` is asserted, not remembered;
- `ml/milestone_scale.py` on the new corpus: every round 0-1 row shows exactly three milestones in play, BUILDER marginal ~27 %.

## What this document refuses

To start the bump for BUILDER alone, to reuse the old league as a ruler for the new lineage, to hand-shift the mask, or to
overwrite the shared names file. Each of those is a night lost in a way this record has already paid for once.
