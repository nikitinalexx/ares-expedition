# NOW - the live line, the queue, and what blocks what

Updated 01/12, 15:10. Older day-notes are in `docs/archive/`.

## The line

**Can a plan be learned and is it stronger?** A plan is a phase distribution. Testing it means training a player IN a
world that plays it (L418), not nudging the current player. The loop and its rules are in `DESIGN.md` §3.

## Running (01/12, night)

| lap | who writes the corpus | profile rate | state |
|---|---|---|---|
| 1 | the champion | 1.0 | **done**: trio + phase reach parity on common rows, the mulligan broken by the cap-8 corpus (L422); the one-link isolate is a null (L423) |
| 2 | `w1_ce` (the lap-1 player) | 0.5 | running: 20 000 games, rows-per-type 16, `explore BUILD_CARD:0.1` |
| 3 | `w2_ce` | 0.3 | queued (`ml/world_lap.py`) |
| 4 | `w3_ce` | 0.1 | queued |
| 5 | `w4_ce` | 0.0, no exploration | queued: the "runner" - the plan must be carried with no flag at all |

After each lap `ml/make_bundle.py` assembles the player into `D:/ares/bundles/2026-12-01_<tag>`, so the next corpus is
written by the player rather than by the champion (the loop in `DESIGN.md` section 3). A lap ends at the guard; the brick
gate (`ml/comparable.py --common-pack fresh20k`) decides whether the player is comparable at all, and only then is there a
cell.

## The queue after lap 1

0. **The k=1 isolate** (the critic's fair comparison, `CRITIQUES.md` §Review 2 item 4): both policies have ONE link from
   the SAME ancestor (the champion), the same value/phase/mulligan, and differ only in **which corpus the link was trained
   on** - the plan world (`w1_ce`) versus the champion's own play (`ft20k_ce`, L414). That is a pure policy-corpus cell:

   ```
   py -3 ml/bundle_accept.py --candidate C:/ares/runs/policy/w1_ce \
       --incumbent C:/ares/runs/policy/ft20k_ce \
       --value D:/ares/bundles/2026-11-27_five_it1/models/value_1,.../value_2,.../value_3 --games 2500
   ```

   It answers "does the plan corpus teach more than the champion corpus at equal chain length and equal volume", and
   nothing about the full candidate - which is the point.
1. `ml/comparable.py` - the brick gate, with `--common-pack fresh20k` (same-rows dR2 >= -0.03). At lap 1 it will still
   fail on the chain (>= 3 laps) for a FULL bundle comparison; the k=1 isolate above is legitimate at k=1 and says so.
2. Guard + per-phase distance against the world player **under the cell's config** (not the 3-type profile).
3. A/B swap, 2 500 per direction, each side with its own critics (`valueModel.phase2`), 3 trios if the point is within
   2 points.
4. Only if that isolate is positive: laps 2-3 (rate 0.5 -> 0.3 -> 0.1 -> 0) until the guard converges, then the full
   comparison.

## Blocked / open

| item | why it blocks | next step |
|---|---|---|
| `mulligan2` does not exist | a bundle cell cannot give the candidate its own mulligan; the champion's is used for both seats | add the per-seat property like `valueModel.phase2`, with a test |
| `plan_accept.py` has no `--candidate-phase` | its printed "next step" judges the plan with the champion's phase critic | add the flag, default to the candidate's |
| the champion's corpus and ancestor are gone | a same-rows comparison must use a corpus neither side trained on (`fresh20k`) | use `fresh20k` for the dR2 check |
| the guard's protocol | `check_player.py` searches 3 types, the corpora are 13-type | measure the world player under the cell's config |
| the style line (L408) | PROVISIONAL: masking + plan-code shortcut (L416, L420); E1 (`style_member.py`) is prepared, cells not run | run E1 after the world lap |

## Facts to keep in hand

- Best honest player: **48.8 % [47.3, 50.4]** vs NETWORK at 4 000 games (`2026-11-27_five_it1`, L201). No parity exists;
  51.6 / 51.1 / 50.9 are peek-era numbers that do not reproduce.
- One 2 000-game cell carries **+-2.5**; four identically-trained trios span 42.2-50.9 (L173, L204).
- The policy axis at ONE iteration: **50.7 % [49.3, 52.1]** (L414) - a null at +-2, not a closure.
