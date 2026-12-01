# NOW - the live line, the queue, and what blocks what

Updated 01/12, 15:10. Older day-notes are in `docs/archive/`.

## The line

**Can a plan be learned and is it stronger?** A plan is a phase distribution. Testing it means training a player IN a
world that plays it (L418), not nudging the current player. The loop and its rules are in `DESIGN.md` §3.

## Running

- **Lap 1 of the plan world** (`w1`): 4 arms x 5 000 games = **20 000**, profile
  `5:0.35, 1:0.25, 2:0.20, 4:0.10, 3:0.10` at rate 1.0, then trio + phase critic + mulligan + policy (`--prev` champion).
  The profile keeps **every** phase (3 at 10 %) because a world without a phase cannot teach a critic to price it (L421).

## The queue after lap 1

1. `ml/comparable.py --laps 1 ...` - the brick gate. At lap 1 it will still fail on the chain (>= 3 laps) unless the
   comparison is declared as the **k=1 isolate**: A = champion + 1 link on the PLAN corpus vs B = champion + 1 link on
   CHAMPION corpora (`ft20k_ce`, L414), same volume, same recipe. That isolate is legitimate at k=1 and answers "does the
   plan corpus teach more than the champion corpus".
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
