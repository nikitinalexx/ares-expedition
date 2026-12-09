# Plan: the layout bump that carries BUILDER (rev 4, SIGNED with three conditions)

**Status: SIGNED by the critic (10/12) after four rounds**, conditional on three edits that the execution commands below already
implement: **C1** the mask comes BEFORE the ON names/dual-encode (the mask bootstrap is circular otherwise), **C2** the mask entry
is derived **by name** from the old one, never by data (`KEEP = dropLegacy(loadMask())`, so with the flag ON and no entry `loadMask()`
throws and no observation exists - and `audit_features`' duplicate detection is data-dependent, so a short recording would let it
drop a column that is merely all-zero there), **C3** the four `NORMALIZATION_VECTOR` values are **inserted at index 43-46**
(after Terraformer's three + nine milestone types x 4, GARDENER at 39-42), never appended - an appended array still has length 906,
so nothing would catch the shift; the dual-encode is what proves it.

**Rev 4 after the critic's third refusal (10/12), which was right on the decisive fact: there is no steel/titanium stock in this
game** - `Player` carries only `steelIncome`/`titaniumIncome`, and `DiscountService` turns them into a discount (2 MC per point on
building cards, 3 on space cards). `mc`, `plants`, `heat` stocks are already encoded. L622's 33.4 % is `resourceCards` (resources on
animal/microbe cards), already encoded by `TableResourcesFeature`. **The record is corrected in L640 and in `NOW.md`.** The bump
therefore carries BUILDER alone, and it is a correctness fix, not a strength lever.

## Problem (measured)

The milestone pool has **11** types (`AchievementsFactory.createMilestones`), the observation encodes **10**
(`AiConstants.MILESTONE_TYPES`); `BUILDER` (8 building tags) has no columns. At rounds 0-1, **72.9 %** of rows show three
milestones in play and **27.1 %** show two - exactly 3/11 - so in a quarter of games the agent cannot see that milestone's
progress, the opponent's progress toward it, or the Austellar cue placed on it, while the corporation candidate features know 15
milestone types and can choose that slot. Expected strength effect ~0.2-0.3 points (the whole milestone channel is +0.78 +- 0.95,
L627), i.e. below an 8 000-game resolution: **this is paid for by the owner's correctness rule (L625), and the acceptance reports
the new level rather than testing a gain.**

## The arithmetic (BUILDER only)

`MilestonesAwardsFeature` is registered in **both** `CompleteTableEncoder` and `CompleteHandEncoder`, so four columns appear twice
and the mask drops the hand-side copies:

| constant | now | after |
|---|---|---|
| `TABLE_VECTOR_SIZE` | 417 | **421** |
| `HAND_VECTOR_SIZE` | 481 | **485** |
| `TOTAL_SIZE` | 898 | **906** |
| `HAND_BIT_MASKS_OFFSET` | 534 | **538** |
| mask `baseSize` | 898 | **906** |
| observation width | 1256 | **1260** |

Both sizes are **derived from the block list**, not edited as literals. There is no `CompleteTableEncoder.OFFSET`: the assertion is
against the hand block's own name index. **Insertion point pinned: BUILDER's four columns go immediately after GARDENER**, so the
existing 40 milestone columns keep their order and the insert is one contiguous run (one edge for the golden diff and the remap).

## Steps, in order (the corpus is the SEVENTH command)

**1. OFF reproduction.** `mvn -q -DskipTests compile`; `--mode names` must print `[NAMES] 1256` and `--mode schemas` must read
`99e231bd30b9cf8e` for every decision type. Otherwise stop: the default path moved and nothing after is comparable.

**2. The layout behind one property** (`-Dares.obs.layout=2026-12`, default OFF): BUILDER's four columns after GARDENER.

**3. ON controls + the dual-encode test.** `[NAMES] 1260`, a new hash, the four names at the printed positions. Then one fixed
seeded game encoded OFF and ON: **every shared name bit-identical, `len(shared) == 1256`, and the ON layout differs by exactly the
four inserted names** (without the `len(shared)` assert, a layout that LOSES a column passes - the critic's D5).

**4. The mask, regenerated.** A second `observation/v3_mask.json` entry **keyed by the property value `2026-12`** (Java computes no
layout hash today; keying by hash would need it to reproduce `pack_dataset.py`'s `sha256(layout.split("; candidate=")[0])[:16]`
rule, which is a second coupling for no gain), with `baseSize == 906`. Produced by `audit_features.py --write-mask` over an
**unmasked** recording - and the recorder needs its own control: **the recorded row's first `TOTAL_SIZE` values must equal
`collectData(game, uuid)`** (D6), else the mask silently drops the wrong columns and only step 6 would notice.
`loadMask()` learns to select an entry by property value; the OFF path takes the old entry. `pad_model.py` asserts and refuses.

**5. The remap, with the hash fixed, as a BUNDLE.** `remap_model.py` writes `schemaHash` while `MlpValueModel` reads
`observationHash` - the patch sets **both** to the new layout hash and the golden test asserts all six models carry it. Remapped:
the champion, **the four past selves** (they sit in `models2`, where a 1256 model throws against a 1260 encoder) and the mulligan
**in both arms**. Each remap is assembled into a real bundle with a `RUN.json` (`flags` from the champion, `built_from` naming the
champion, empty `measurement`): `brick_gate` refuses "a bundle without a recipe" and `gen_corpus` reads `RUN.json["flags"]` (D3).

**6. The control's anchor, before any brick.** The remapped champion against NETWORK, 4 000 games: its interval must **overlap
[65.6, 67.6]** (the champion's 66.6 +- 1.0 at 8 000 is +-1.5 at 4 000 - the band is stated at the width the sample can carry). If
it does not, the lineage is invalid (mask, remap or hash) and the diagnosis comes before any training. This is the guard the
mirror cannot be: both arms share the new encoder, so a scrambled vector hurts both equally and a mirror stays ~50 while both are
worse than the champion.

**7. The corpus**: 10 000 games, the four past selves (remapped), `--max-rows-per-game-type 16` (L639: volume is what the phase
brick was starved of), on C:, raw deleted at pack time. No old pack can be replayed into this lineage (`pack_merge` refuses a
different `obsSize`).

**8. The guards.** Startup: the encoded milestone set is a superset of `AchievementsFactory`'s pool **and so is the award set**
(five EXPERIMENTAL awards against six encoded - the same bug class, out of scope only if said so). A synthetic-game value test:
BUILDER drawn, known progress, the four columns' values asserted. A per-game counter of unencoded types written into the chunk
manifest, and **`gen_corpus.py` exits non-zero when it is non-zero or missing**.

**9. The bricks.** Trio (three seeds) and phase on the new layout. BUILDER's contribution is read offline (`milestone_scale` in-play
counts, the probe's spread) - no games are spent on it.

## Acceptance (demoted, as the critic required)

- **the control's anchor** (step 6) is the only pass/fail gate: the remapped champion must reproduce the champion's level against
  NETWORK;
- the **new lineage's level is REPORTED**, not tested for a gain: 8 000 games per trio, the L563/L564 pooled form, all three point
  estimates stated with their intervals; RANDOM sanity measured in the same run (METHOD 15);
- the league cells use the one-way protocol against the remapped champion (same function, so the comparison is exact).

## The owner's decision, recorded

This costs **17-21 h** (code 4-6 h for four derived constants, the unmasked mode, the mask entry + loader, the remap hash fix and
two tests; controls 1 h; corpus 5-6 h at cap 16; pack + three trios + phase 2.5-3 h; the control anchor 40 min; the trios' anchors
4 h) and it resets the league. The gain is ~0.3 points that an 8 000-game anchor cannot resolve. Two honest options: **pay it as a
correctness fix** under L625, or **defer it** until a real layout gap forces a new lineage and carry BUILDER in that bump. Both are
consistent with the record; what is not consistent is pretending the old "no bankroll" argument justified it.

## What this plan refuses

The metal-stock columns (there is no such stock); a hand-shifted mask; a mask keyed by a hash Java cannot compute; a remapped brick
without the new hash or without a `RUN.json`; a retrained mulligan inside the mirror; the old league as the new ruler; and any cell
before steps 1-6 pass.

## The signed execution order (the critic's commands, to be run in this order, each with its stop condition)

1. **Patched build, flag UNSET**: `--mode names` -> `[NAMES] 1256`. Stop on any other number: the default path moved.
2. Flag unset: `--mode schemas` -> `99e231bd30b9cf8e` for **every** decision type. Stop on any other hash.
3. `RawNamesTest` (two encoders' name lists, never `ObservationBuilder`), flag ON -> `[RAWNAMES] 906`, with
   `milestone_BUILDER_isInGame` at **index 43** and its three siblings contiguous. Stop if the width is not 906 or the run is not
   one contiguous four.
4. `ml/mask_from_names.py --old v3_mask.json --names names_off.json --raw raw_names_on.json --layout 2026-12` ->
   `[MASK] 2026-12 keep 692 of 906 (old 688 + 4)`. Stop if `keep != 692` or an old kept name has no new index.
5. Flag ON: `--mode names` + `--mode schemas` + `LayoutGoldenTest` -> `[NAMES] 1260`, a new hash, and
   `[GOLDEN] shared=1256 identical=true inserted=4`. Stop on any mismatch - `shared < 1256` means a column was lost.
6. The remap assembled as a bundle, gated by `brick_gate`: all six bricks at the champion's level.
7. `ml/bundle_vs_network.py --bundle ..._remap --games 4000`: the interval must overlap **[65.6, 67.6]** - a gross-break detector,
   not a faithfulness measurement (at 4 000 it tolerates a ~2.5-point remap; column faithfulness is the dual-encode's job).
8. The corpus (10 000 games, cap 16, four remapped selves, on C:, raw deleted at pack time); then the bricks; then the level is
   REPORTED.

The reported level is either 8 000 on one trio plus 4 000 on the other two (k=3 for the spread, one precise sample for the level,
~2.7 h) or 8 000 on each (4 h) - whichever is run, it is stated with its game count, and it becomes the next candidate's bar.
