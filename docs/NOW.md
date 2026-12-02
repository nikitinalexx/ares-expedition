# NOW - the live line, the queue, and what blocks what

Updated 01/12, 15:10. Older day-notes are in `docs/archive/`.

## The line

**Can a plan be learned and is it stronger?** A plan is a phase distribution. Testing it means training a player IN a
world that plays it (L418), not nudging the current player. The loop and its rules are in `DESIGN.md` §3.

## Night 01/12 -> 02/12: the style line closed, a real lever found

| test | result |
|---|---|
| **E1** - one rotation member (mask fixed, plan-code shortcut removed) swapped into the deployed trio | **54.8 % [53.4, 56.1]** (L427) |
| **the control** - the same swap with a member trained on the champion's OWN corpus | **54.2 % [52.8, 55.6]** -> the gain is **diversity**, not styles (L429) |
| **a trio from two corpora**, then **three corpora**, then all three foreign | 55.1 %, 54.8 % (L430, L431): the effect doesn't grow past ~5 points |
| **the bundle** - champion policy/phase/mulligan + the three-corpus trio, against the champion, each side with its own critics | **53.3 % [51.9, 54.7] over 5 000** (L432) |
| **the phase forks** on the world player | +0.79 [−1.39, +2.99] / +0.47 [−1.56, +2.54]: bounded, not settled (L428) |

**The recipe that came out of it**: one value member per CORPUS, at least two corpora - not three seeds of one sample. The
deployed trio's members were interchangeable (L360) and any member from a different 20 000-game corpus decorrelates the
ensemble by 3-5 points. The corpus's content does not matter (styles and a fresh champion corpus are equivalent), so
this is not the style line coming back: it is an ensemble property.

**Deployed for the browser**: `D:/ares/bundles/2026-12-02_diverse`, and `tools/play_web.ps1` now serves it by default.
Its level against NETWORK is **not measured** - the +3.3 is against the champion bundle, which is itself 48.8 % vs NETWORK.

**Dropped**: the multi-lap plan world (L425). Its forks are bounded (L428) and its phase collapse is unexplained; it is not
worth another night.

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
