# NOW - the live line, the queue, and what blocks what

Updated 01/12, 15:10. Older day-notes are in `docs/archive/`.

## The line

**Can a plan be learned and is it stronger?** A plan is a phase distribution. Testing it means training a player IN a
world that plays it (L418), not nudging the current player. The loop and its rules are in `DESIGN.md` §3.

## Stopped (01/12, night): the multi-lap plan world

The lap loop is **dropped** (L425). Its phase weights were the agent's own prior, never the owner's, and at 4-5 h per lap it
was two days for a belief that can fail. What the day established and keeps: a plan cannot be bolted on (L418), a
corpus that forces phases without work teaches a value that those phases are bad (L424), and the coarse profile check
cannot see a plan collapse (L424).

## Running instead: measurements that do not require inventing a player

| test | what it settles | cost |
|---|---|---|
| **E1** `ml/style_member.py --member rot_nocode_s1` | the style closure (L408) with the hand mask AND the plan-code shortcut held fixed - one member swapped into the deployed trio, both ways | ~1.5 h |
| **the search-budget curve** (0 / 3 / 13 search types, 2 000 games each) | how much of the search's +14.9 over the policy is COMPUTE rather than knowledge - i.e. whether "a policy as strong as the search" is even a coherent target (the owner's question) | ~1.5 h |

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
