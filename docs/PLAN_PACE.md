# The PACE world: a learned terraforming-clock player (plan, 15/12; for the critic)

Status: **for the critic's signature.** The owner's critique: every method so far optimizes the champion's own basin; the
new champion needs a genuinely different, strong world whose signal can be measured. The pace is the one axis the
self-mirror **cannot contain by construction**.

## The mechanism (game-specific)

The game ends when the three globals max. Every TR step is +1 to its actor and **-1 round to both seats**; income and
phases are shared, and so is the clock (length = the sum of both rates). In a mirror both seats have the same pace, so
"raise a global to end the game before the opponent's engine pays" is worth exactly **zero** and is never generated. The
packs confirm it: `champ1282sp` has p1 19 / median 23 / p99 29 rounds, only **2.9 % of games below round 20** (L53: the
"brutal tempo" plan is absent from every corpus). The stakes: resources on cards are **33.4 %** of the margin variance
(the engine is a long-game asset), TR 12 %, printed points 3 %; the opponent's engine depth is worth 7-9 win-rate points.
A pace player trades the 33 % channel for TR+forests **and truncates the opponent's accrual** - a trade the record has
never generated.

## Data / teacher (self-play only, no rule in the player)

One generator flag, **seat B only, not deployed**: `-Dares.agent.preferTerraform2=true` (`--preferTerraform2Rate r`) -
when the STANDARD_ACTION menu offers OCEAN / FOREST / TEMPERATURE and the nudge fires, take it; the card side stays the
champion's own engine. Opponent = the served champion (seat A). Corpus = the world **+ the champion's own 20k**
(`champ1282_20k_0/1/2`), trained on **seat B's rows only** (L559), the deployed recipe, the hand mask. The labels are the
world's terminal margins - the only teacher.

## Pre-screen (<= 2-4 h, existing packs, no training)

- **P1 the clock's worth.** On `champ1282sp`: per game-seat, the table-resource sum and the live score at each round; the
  share accruing after round 18 and the late-minus-early per-round slope. **Licence:** the late share >= 0.35 and the
  estimated 5/6-round denial >= +2.5 margin points. **Close:** < 0.20 or < +1.0.
- **P2 the gift.** The same grid: regress the opponent's resource accrual on the global pace, game-clustered; the rush
  fires on-rise effects (oceans). **Close** if the gift eats the denial.
- **P3 the no-op guard (200 games).** The flag must move the length: standard take-rate >= 0.5, >= 80 % of games <= 20
  rounds, seat B >= 45 % vs the champion. A flag that fires but does not move the length is a silent no-op - stop.

## The cell and the bar

One **value member** (pace world + own 20k) in the champion's real trio (`value_1` slot), everything else byte-identical;
A/B swap vs the served champion, 4 000/direction, both seats, 0 failed; the gate (`ml/comparable.py`) first.

- **New-peak bar:** pooled **>= 52.5 % [CI low > 50.5]**, both seats >= 50, **and the shape signature**: the candidate's
  games >= 3 rounds shorter, its TR channel >= +4 points (from `scores.csv`), the gain concentrated in the early-ending
  games. 50.0-51.5 with the length moved = a within-basin null (report, do not ship).
- >= 52.5 -> the policy chain (`train_policy_ce --prev`) and the level: two independent 16 000-game arms vs NETWORK
  (700/701), unpaired CI low > 0 and absolute >= 67.0 (L574), league clean.
- Cost: pre-screen 2-4 h; flag + smoke 3-4 h; world 4-5 h; member/gate minutes; cell 4-6 h ~ **1.5 days** to the first
  read.

## The owner's seed insight (the second arm, not a replacement)

The current packs are the champion's own mirror/engine play (no pace). The initial random-player base `rand20k` (phase
mix 22/21/18/9/30, the most diverse) is the **seed** of the champion's lineage; the champion's phase-3 bias (9/31/38/6/16)
was learned from it and every cycle stayed near it. The random base is therefore the second seed axis: a **from-scratch**
lineage on `rand20k` with the current strong recipe (not warm-started from the champion) - the "re-seed" the owner named.
It is a separate arm (the pace world first; the re-seed second), not a replacement.

## Failure mode and RULE ZERO

Most likely: the pace is a **gift** (on-rise triggers feed the opponent's resources) or the standard projects convert MC
worse than cards, so the world's seat B is weak (the fat-opponent failure shape, L708). Then the axis closes with P1/P2's
numbers, and the next attempt is the **slow half of the same axis** (does declining a terraforming step pay at round
12-16? `RelabelQ`/`pair_check`), or the **paired margin ruler** so the next 1-2-point peak is measurable at all.

## Why it is not a reheated line

- **L638/L639 league:** the opponent varied; our plan was still the champion's. A league cannot contain a pace the
  champion never plays. **L708 fat opponent:** the treatment was the opponent's engine by a reckless rule; here the
  opponent is the champion and the treatment is our own spending, coherent, at a rate. **L488/L492 plan worlds:** phase
  profiles (which phase is called); this is the spending channel and the game's length, which every plan world held
  fixed. **L168 exploration:** uniform noise destroys the teacher; this is a legal coherent spending preference at a
  rate, the games near 50/50. **PPO/GAE/Q/horizon/opponent model:** untouched.
