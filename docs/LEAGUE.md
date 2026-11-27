# The league and the long run — pre-registered before starting

Written 27/11/2026, before the first league update, so that the decision rules cannot be fitted to whatever comes out.
The owner's challenge, verbatim: *"what if the step happens after 100-200k games, and we need 10 iterations of 20k? You
will reject everything and say 20k does not work."* This document exists so that cannot happen by accident.

## 1. The arithmetic (honest triple, 16 cores)

| item | value | source |
|---|---|---|
| generation | 1.35 games/s at 8 threads, ~2.2 at 14 | measured 26/11 |
| one update (20 000 games) | 2.5-4 h generation + ~20 min PPO + ~25 min screen | — |
| 5 updates (100 000 games) | ~18-25 h | `PLAN.md`: this is the **signal** stage |
| 10 updates (200 000 games) | ~35-50 h | — |
| 20-50 updates (0.4-1M) | the **scaling** stage; a plateau there is a finding about the method | `PLAN.md` |
| corpus size | 1.8 MB/game at 8 rows/type → 20k ≈ 36 GB raw ≈ 9 GB packed | measured: 145 GB / 80k games |

**Consequence accepted in advance: the effect may not appear before 100-200k games.** A single 20k update is not a
verdict, and a valley in the curve is expected (the policy passes through worse play while its preferences move).

## 2. Therefore: no per-step win-rate gate

The failure mode the owner predicted happens exactly when a step is judged by its own win rate. The rules are:

| per step | instrument | used for | may it reject the step? |
|---|---|---|---|
| safety | KL(new‖old), entropy, top1 per type, sanity vs RANDOM ≥ 0.85 | "did it break the player" | **yes, only on breakage** |
| signal | **teacher agreement** on a fixed 5 000-position battery: does the new policy's argmax match the search's choice more often than the old policy's? | "did the policy move toward the teacher" | no |
| **policy strength** | **instrument C: the two policies play each other with the SEARCH OFF** (`--a AGENT --b AGENT_V2`, `models` vs `models2`, no search flags), 2 000 games ≈ 12 min | "did the policy itself get stronger" | no, but it is the line's primary number |
| guard | 1 000-game screen vs NETWORK | recorded, plotted | **no** |
| verdict | the slope over the whole run (≥5 points), then the finalists at 2 000 and 4 000 games | "did the line work" | at the end only |

**Why instrument C exists (owner's question, 27/11).** A critic trained on policy A's states is *native* to A and out of
distribution for B, so using it to judge B is biased — and no critic is neutral, because every critic has a native
distribution. The answer is not a better ruler but a measurement with **no ruler at all**: with the search off the player
is the pure policy, so two policies can play each other directly. Measured cost: 2 000 games in 738 s (2.7 games/s) for
the pure-policy match, half the cost of the deployed one. Its limitation is stated in the same breath: policy-only is not
the deployed player (the search adds +15), so C answers "is the policy growing", never "is the product stronger".

**The pyramid of evidence, and which comparison is allowed where:**

| question | instrument | critic |
|---|---|---|
| does the policy line grow? | C: policy vs policy, search off | none |
| does the policy learn what the search knows? | B: agreement on a battery | one frozen ruler for the whole line |
| is the PLAYER stronger (promotion)? | deployed vs deployed, **each side with its own critics**, 4 000 games | native to each — and that is the definition of "the player as deployed" |
| is any win rate believable? | A: the noise floor (2-3 points at 2 000) | — |

So "the same critic for both policies" applies to B (the teaching signal) and never to the promotion test: a promotion
compares two products as they would actually be deployed, each with its native critic. Mixing those two is what would
make the comparison meaningless.

Teacher agreement is the cheap precise instrument: 5 000 positions, no game outcomes, so its noise is fractions of a
percent instead of ±2 points. It answers "is the policy learning what the search knows" long before the win rate can.

## 3. The league

Purpose: give the policy **states it does not create itself**. Self-play only contains the current style, so the search
re-evaluates the same positions and the policy learns nothing new; the benchmark's style is out of distribution by
construction (L187 showed the two policies play the same profile).

Version 1 (no code change, starts first):

| member | weight | why |
|---|---|---|
| current policy vs itself | 45% | keeps the policy coherent; both seats are the same policy, so every row is trainable |
| NETWORK | 40% | the benchmark's style IS the target distribution; these rows are exactly "positions that must not lose to it" |
| RANDOM | 15% | "do not lose to anything"; cheap states, not a teacher |

### 3.1 The curriculum — how members enter and leave (owner's question, 27/11)

A fixed mix is a v1 convenience, not a design. The league is a **schedule with triggers**, and the end state is a league
of **our own players only**:

| step | current | NETWORK | past checkpoints | RANDOM |
|---|---|---|---|---|
| 1 | 45% | 40% | — | 15% |
| 2 | 45% | 40% | 10% (`past_1`, needs the attribution fix) | 5% |
| 3 | 40% | 30% | 30% (`past_1`, `past_2`) | 0% |
| 4-5 | 35% | 20-0% | 45-65% | 0% |
| 6+ | 30% | 0% once the trigger fires | 70%, weighted by the frontier rule | 0% |

Triggers, each measured and pre-registered:

- **RANDOM leaves after step 2, or immediately once the sanity gate is in place.** It is not a teacher: it is a smoke
  test, and a smoke test belongs in the gate (`sanity vs RANDOM ≥ 0.85` every step), not in the corpus. Keeping it for
  more than the first iteration mixes pure noise into the data.
- **NETWORK's weight halves when the WIP's win rate against it reaches 52%, and reaches 0 at 55%** (measured with the
  deployed player at 2 000 games; the noise floor is 2-3 points, so the trigger is read on two consecutive steps, not
  one). After that NETWORK stays as the **measurement anchor** — it leaves the league, never the benchmark.
- **Our own checkpoints enter as soon as two exist** (`past_1`, `past_2`, ...), because they are the only opponents that
  carry the frontier forward. They need the attribution fix first: `AGENT_V2` rows are recorded as ours and seats swap, so
  `--seat` cannot separate them. The fix is a per-row flag ("this row belongs to the seat we train"), not a workaround.

### 3.2 Which opponent, and how often: the frontier rule (PFSP)

Weights are not chosen by hand once the league has our own players. For each member, keep a measured win rate `p` of the
current WIP against it, and weight it by how close the match is:

```
w(p) = 0                    if p < 0.10 or p > 0.90   # no learning signal: hopeless or trivial
w(p) = 1 - |2p - 1|         otherwise                 # peaks at p = 0.5, the frontier
```

then normalise over the members and cap the league at **5 members** (drop the oldest at weight 0). A member is measured
**on entry** (policy-only head-to-head, 2 000 games ≈ 12 min) and the table is refreshed **every 3 steps** — the costs are
real, so the schedule is explicit rather than continuous.

This is the mechanism that "phases out" both RANDOM and NETWORK automatically: a member whose match leaves the
[0.10, 0.90] band stops being sampled, whether it is too weak (RANDOM at step 3) or no longer the frontier (NETWORK once
our players beat it).


Version 2 (attribution done 27/11, commit `638ef90`): add one frozen **past checkpoint** at 15-20% through
`-Dares.agent.models2` + `AGENT_V2`. Rows of a league member are written with **`seat = 3`** and the trainer drops them with
`train_policy_ce.py --drop-seat 3`, so the new policy is never taught to copy the old one. Verified live: a 20-game
`AGENT` vs `AGENT_V2` corpus gave seat counts 3:48, ours 0/1:32, opponent 2:0.

Exploration (both versions): **25% on `PICK_PHASE`, `BUILD_CARD`, `DRAFT_CARDS`** (the menus that decide the plan — this
is the only way the corpus contains alternatives to the champion's habit), **5% elsewhere**. Guided (softmax over the
search's own scores) where the search exposes them.

## 4. What counts as "the line works" (pre-registered)

All three must hold:
1. **the teacher-agreement slope over ≥5 updates is positive** (regression slope > 0, one-sided p < 0.05 on 10 points)
   **for a CE (distillation) line only** — a PPO step optimises the outcome and may move against the teacher, so for PPO
   the primary criterion is instrument C (27/11, L207);
2. **at least one checkpoint reaches base + 1.0 point at 2 000 games**, and the best reaches at least the base at 4 000
   games (the 4 000-game confirmation is the shipping criterion — 26/11 taught that 2 000-game winners evaporate);
3. **no step broke** (KL/entropy/top1 in band, sanity vs RANDOM ≥ 0.85).

If (1) holds but (2) does not: **the policy learned and the search cannot cash it** — that is a critic/valuator result,
not a policy failure, and the work moves to the critик line with numbers. If (1) fails, diagnose in the recorded order:
(a) advantage correlation with the chosen action's later value, (b) baseline calibration on the current policy's states,
(c) exploration share and entropy, (d) lr/KL — one variable at a time, on the **same packed corpora** (that is why packs
are kept).

## 5. What is measured BEFORE the long run (so the slope can be read)

1. **Noise floor**: the same bundle, 2 000 games, three repeats → the SD of one measurement (expected ±1.1-1.5). Without it
   no slope is interpretable.
2. **Teacher-agreement floor**: the same policy on two disjoint halves of the battery → the SD of that instrument.
3. **Throughput**: games/s at 8 and at 14 threads, so the run's duration is known before committing the machine.

### Instrument A (noise floor) — measured, 27/11 11:30

The same frozen bundle (`2026-11-27_five_it1`), 2 000 games vs NETWORK, three repeats: **47.35%, 49.175%, 46.70%** — mean
47.74, **SD 1.28 points** against a binomial expectation of 1.12. So there is no large extra variance: one 2 000-game
number carries ±2.5 points (95%), and a **difference of two carries ±3.5 points**. Consequences:

- the earlier "49.9 vs 47.35" reading was a ~2σ draw, not a systematic drift (this corrects the first note in this file);
- the night's PPO steps (+1.0 / 0.0 / −3.3) were inside ±3.5 — they were never evidence of anything;
- a slope over 5 steps carries ~±1.6/√5 ≈ 0.7 points per step, so ~+1 point per step is detectable at the end of a five-step
  block, and nothing smaller is;
- instrument C (2 000 games) has the same statistical size, so the policy line is read the same way: five points, then the
  slope.

### Instrument C is validated (27/11, 12:30)

The base policy played **itself** through instrument C (`--a AGENT --b AGENT_V2`, `models` = `models2` = `five_it1`, no
search flags), 4 000 games: **50.175% [48.6, 51.7]** — no bias toward either seat, and the interval is the binomial
±1.6. So the critic-free head-to-head is a fair ruler for the policy line, and a difference of two 4 000-game arms carries
about ±2.2.

### Instrument B is built and calibrated (27/11)

`ml/agree.py --pack <battery> --models <bundle,bundle>` reads a pack built with `--candidates` and prints, per decision
type, the policy's **top1 against the search's choice** and the mean rank of that choice. Measured on a 150-game battery
(`D:/ares/pack/battery_champ`), with the noise estimated as the difference between the two halves of the battery:

| menu | top1 (five_it1) | half-gap (instrument noise) | rows |
|---|---|---|---|
| BUILD_PAYMENT | 0.828 | 0.028 | 816 |
| STANDARD_ACTION | 0.761 | 0.022 | 3 567 |
| BUILD_CARD | 0.664 | 0.020 | 5 178 |
| PICK_CORPORATION | 0.647 | 0.040 | 150 |
| PICK_PHASE | 0.597 | 0.019 | 4 410 |
| PERFORM_BLUE_ACTION | 0.578 | 0.000 | 9 684 |
| BUILD_INPUT | 0.566 | 0.077 | 888 |
| MULLIGAN | 0.477 | 0.058 | 816 |
| DRAFT_CARDS | 0.378 | 0.007 | 4 329 |
| BLUE_INPUT | 0.313 | 0.011 | 2 897 |
| SELL_CARDS_LAST_ROUND | 0.272 | 0.013 | 13 189 |
| DISCARD_CARDS | 0.114 | 0.007 | 544 |
| SELL_CARDS | 1.000 | 0.000 | 22 138 |

Two facts follow. **(a) The instrument is precise enough**: on the large menus its own noise is 0.007-0.028, so a 20k update
that moves the policy toward the search by 0.02-0.03 is visible long before the win rate (whose noise is ±1.4 points).
**(b) The training targets are the menus with the biggest gap** — discard (0.11), last-round sells (0.27), blue inputs
(0.31), drafts (0.38) — which is exactly where the search overrides the policy most (the teacher matrix: 90% of discards,
70% of last-round sells). A step that raises agreement there is doing what the loop is supposed to do, even if the win
rate has not moved yet.

## 6. Invariants

- Every checkpoint is saved as a bundle (`tools/bundle_snapshot.ps1`); the base is never overwritten; the final choice is
  made from the saved checkpoints, never only from "the last one".
- Every step's corpus is packed and kept (`D:/ares/pack/<id>`), raw chunks dropped — corpora are evidence (`PLAN.md`,
  owner 25/11).
- Every run prints `[CONFIG]`; every result carries its bundle, its game count and its date.
- The product (champion + masked trio) is not touched until a checkpoint beats it at 4 000 games.
