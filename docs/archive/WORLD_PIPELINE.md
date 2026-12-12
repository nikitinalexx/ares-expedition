# The world pipeline: how a plan can actually be tested

Owner, 01/12: *"ты не просил брать в оборот конкретный план… пересмотри пайплайн, что он логически целостен. И по итогу
нужен также критик."* This file is the answer: what was incoherent, and the loop that is coherent. A plan is an INPUT here,
not a conclusion.

## What was incoherent (all found on 01/12, each with its ledger row)

| # | the defect | row |
|---|---|---|
| 1 | the policy axis was trained with `train_all.py` (BCE on the outcome, a Q-head) while the engine consumes `train_policy_ce` (candidate cross-entropy) | L410 |
| 2 | `train_all.py --prev` warm-started NOTHING from an exported bundle and said nothing: a "fine-tune" was bit-identical to the from-scratch run | L410 |
| 3 | the night loop trained each policy from scratch, though the champion is a five-link `--prev` chain | L415 |
| 4 | a candidate trio was trained without the hand masking the deployed trio uses (268 columns, ~+1.6 points) | L416 |
| 5 | acceptance subtracted a 500-game mirror's point estimate and ignored its 2.2-point error | L412 (METHOD 29: the A/B swap) |
| 6 | a plan was tested by nudging the CURRENT player's phase pick - a behaviour-only treatment read as a verdict on the plan | L417, withdrawn by L418 |
| 7 | the phase decision - the core of any plan - was judged by the CHAMPION's phase critic, because `valueModel.phase` was global | fixed: `valueModel.phase2` + `SeatCritics` + 3 tests |

## The loop (parameterised by a plan profile P and its rate r)

```
iteration i:
  1. corpus   = play(current_bundle, profile=P, rate=r_i)     # the WORLD, written by the current player
  2. pack(corpus)                                             # the pack is the dataset; raw deleted after the pack
  3. trio     = train_value(pack, mask=cards:in_my_hand_, champion recipe)   # card critics of the world
  4. phase    = train_phase_value(pack)                        # the PLAN's critic (a plan is a phase policy)
  5. policy   = train_policy_ce(pack, --prev current_policy)   # the fine-tuning chain, not from scratch
  6. guard    = play(policy, trio, phase, NO flag)             # the plan must live in behaviour, not in a switch
                pass iff L1(player mix, corpus mix) < L1(player mix, champion mix)
  7. verdict  = A/B swap: candidate (its own trio + phase) vs champion (its own), 2 500 games per direction
  8. current_bundle = candidate if the verdict improves, else keep; r_{i+1} <= r_i
```

Why every step exists:

* **1-2**: the corpus is generated, so the plan exists as data. A nudge without data is the swimmer on the running track.
* **3-4**: the player is search + critic. A plan priced by a critic from another world cannot be executed, so the phase
  critic is trained on the same corpus and given to the candidate's seat only (`valueModel.phase2`).
* **5**: the champion is a chain; one link is what L414 tested and it added nothing (+0.7 [49.3, 52.1]).
* **6**: the guard is the difference between "learned the plan" and "still the old player". Without it a cell measures the
  old player again (L418).
* **7**: METHOD 29 - both seats, no borrowed bias, and each side keeps its own critics.
* **8**: iteration is the point. The first corpus is written by a player that cannot play P yet, so its games are a *bad*
  world; only when the plan player writes the next corpus does the world become one the value can price.

## The rate schedule (design decision, recorded before the first run)

* `r_1 = 0.5` - the corpus must BE the world, otherwise the policy learns the old plan with a sprinkle of the new one.
* `r_{i+1} = max(0.1, r_i - 0.2)` - as the player carries the plan by itself, the flag recedes; the final cells are always
  played with no flag at all.

## What a result means

* **guard fails** -> the plan was not learned at this volume/recipe. Not a verdict on the plan; the next lever is a longer
  chain or a stronger lean, and it says so.
* **guard passes, swapped lower bound <= 50 %** -> the plan was learned and is not stronger *yet*; the next iteration's
  corpus (written by the plan player) is the honest continuation.
* **guard passes, lower bound > 50 %** -> a plan lever exists, and the bundle enters the league.
