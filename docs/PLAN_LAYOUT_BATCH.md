# Plan: the layout bump that carries BUILDER and the metal stocks (rev 3, for signature)

**Rev 3 after the critic's second REFUSE (10/12).** Rev 2's shape was accepted; the arithmetic, three code facts and the acceptance
bar were not. Every item below is one of those edits, with the number or the command it needs. Nothing executes until this is
signed.

## Problem (measured, unchanged)

- **BUILDER is invisible** (L636): the pool has 11 milestone types, the observation encodes 10; 27.1 % of games have BUILDER in play
  (measured: 72.9 % of round 0-1 rows show three in play, 27.1 % show two), so a quarter of games hide one milestone's progress,
  the opponent's progress and the Austellar cue on it - while the corporation candidate features know 15 types.
- **Metal stocks are invisible**: `steel`/`titanium` exist only as incomes; `mc`, `plants`, `heat` stocks exist. L622: resources on
  cards are 33.4 % of the margin's variance against the milestone channel's 1.3 %.
- The milestone scales are correct and untouched (one column per type, normalised by that type's own target; measured L636).

## The exact arithmetic (rev 2 was short)

`MilestonesAwardsFeature` is registered in **both** `CompleteTableEncoder` and `CompleteHandEncoder`; the stocks belong in
`PlayerIncomesFeature` (a PLAYER_TABLE block encoded for both seats). So:

| constant | now | after |
|---|---|---|
| `TABLE_VECTOR_SIZE` | 417 | **425** (+4 milestones, +4 stocks) |
| `HAND_VECTOR_SIZE` | 481 | **485** (+4 milestones) |
| `TOTAL_SIZE` | 898 | **910** (+12) |
| `HAND_BIT_MASKS_OFFSET` | 534 | **542** |
| mask `baseSize` | 898 | **910** |
| observation width | 1256 | **1264** (+8: the four hand-side milestone copies are exact duplicates and the mask drops them) |

`TABLE_VECTOR_SIZE` and `HAND_VECTOR_SIZE` are **derived from the block list**, not edited as literals; the patch prints the five
values and the test asserts them. There is no `CompleteTableEncoder.OFFSET` - the assertion is against the hand block's own name
index (`names().indexOf("hand:...")`), which is the value the constant must equal.

## Steps, in order (the corpus is the SEVENTH command, not the second)

**1. The OFF reproduction.** `mvn -q -DskipTests compile`, then `--mode names` and `--mode schemas` on the default path. Expected:
`[NAMES] 1256` and every decision type's schema hash `99e231bd30b9cf8e`. If either differs, stop: the default path moved and
nothing after it is comparable to the record.

**2. The layout, behind one property** (`-Dares.obs.layout=2026-12`): BUILDER's four columns and the two metal stocks (my/opponent)
with **`log1p` encoding, no guessed divisor** (the award block and the hand heat already use log1p; a guessed max that the corpus
later contradicts costs a second layout bump). Placement: BUILDER in the milestone block by type order; the stocks in
`PlayerIncomesFeature` immediately after the heat stock.

**3. The ON controls**: `[NAMES] 1264`, a new hash, and the eight new names at the printed positions - and **the dual-encode
equality test**: a fixed seeded game encoded with the flag OFF and ON must give bit-identical values for every name present in
both layouts. This is the only check that catches `names()` and `encode()` disagreeing (the names list is built from `KEEP` while
the values are written in block order, so a names-only golden test passes on a vector that is off by four).

**4. The mask is regenerated, never shifted**: a second entry in `observation/v3_mask.json` keyed by the new layout (baseSize 910),
produced by `audit_features.py --write-mask` over an **unmasked** recording (a temporary mode, or the 898-prefix corpus the tool
needs - budgeted), and `loadMask()` learns to select an entry by layout hash (today it reads a single `baseSize`/`keep`; the OFF
path takes the old entry). `pad_model.py` asserts and refuses from this point (its append-only premise is false).

**5. The remap, with the hash fixed**: `remap_model.py` writes `schemaHash` and `MlpValueModel` reads `observationHash` - so a
remapped value model keeps `99e231bd...` while being 1264 wide, plays fine (only `obsSize` is checked at load and the trio only
compared to each other) and is then classified as an old-layout brick by every tool. The patch sets **both** fields to the new
layout hash, and the golden test asserts all six models carry it. Remapped: the champion **and the four past selves** (the selves
sit in `models2`, where `MlpValueModel` throws on 1256 vs 1264 - the corpus would die at launch), and the **mulligan in both arms**
(a remapped mulligan is at the champion's level, so the gate has no reason to refuse it; retraining it is a separate brick test,
not a second treatment inside the mirror).

**6. The control's anchor, before any brick.** The remapped champion against NETWORK, 4 000 games, must reproduce **66.6 +- 1.0**
(L627) - a player that does not use our encoder at all. This single number tests the mask, the remap and the hash together, and it
is the guard the mirror cannot provide: both arms share the new encoder, so a scrambled vector hurts both equally and a mirror
stays ~50 while both are worse than the champion. If the control reads 63, the lineage is invalid and no mirror number means
anything.

**7. The corpus** (10 000 games, not 6 000 - 96k phase rows is starved by L639's own numbers; at cap 16, 10 000 games is ~160k):
four past selves (remapped), `--max-rows-per-game-type 16`, on C:, raw deleted at pack time. No replay of old packs is possible in
this lineage: `pack_merge` refuses a different `obsSize`, so a 1256 pack cannot join a 1264 one.

**8. The guard, so the class of bug cannot recur.**
- startup: the encoded milestone set is a superset of `AchievementsFactory`'s pool **and so is the award set** (`AchievementsFactory`
  adds five EXPERIMENTAL awards against `AiConstants.AWARD_TYPES`'s six - the identical bug class, out of scope only if said so);
- a **synthetic-game value test**: a game with BUILDER drawn and known progress, asserting the four columns' values (a presence
  check cannot catch `FEATURE_NAMES` and `encode()` disagreeing);
- per-game counter of milestone/award types present but unencoded, written into the chunk manifest, and **`gen_corpus.py` exits
  non-zero when it is non-zero or missing** (a counter that is merely written is a no-op).

**9. The bricks and the attribution.** Trio (three seeds) and phase on the new layout; the attribution by zeroing one block at a
time on the same pack and seed (`--drop-prefix` acts on observation columns and is gated by the export invariance check), so no
games are spent separating BUILDER from the stocks.

## Acceptance (pre-declared, in the record's form)

- the remapped control's anchor: **66.6 +- 1.0** at 4 000 games (step 6), before anything else;
- the k=3 trios: **8 000 games each**, the L563/L564 form - pooled at least **+1.0** over 66.6 with the interval excluding it, and
  all three point estimates above 66.6;
- RANDOM sanity measured **in the same run**, not quoted (METHOD 15);
- the phase/league cells use the one-way protocol with the champion in the same cell (L637) - against the REMAPPED champion, which
  is the same function, so the comparison is exact.

## Cost (rev 3)

Code 5-7 h (the five derived constants, the log1p stocks, the unmasked mode, the mask entry + loader, the remap hash fix, the
guards, two tests), the OFF/ON dual-encode controls ~1 h, the corpus 4-5 h (10 000 games at cap 16), pack+train ~1 h, the control
anchor 40 min, the trios' anchors ~4 h. **~16-19 h**, and the league resets.

## What this plan refuses

BUILDER alone; reusing the old league as the new lineage's ruler; hand-shifting the mask; overwriting `D:/ares/tmp/names_now.json`
(a `names_<layout>.json` per layout, named explicitly in every command); a remapped brick without the new hash; a retrained
mulligan inside the mirror; and any cell before steps 1-6 pass.
