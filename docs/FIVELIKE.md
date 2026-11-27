# The Five-like flow — what it is, how it works, and how 200k games a day move it

Written 27/11/2026. This file is self-contained: a new session can read it with `KNOWLEDGE.md` and know what the loop is
for, what each piece does, and which numbers justify each choice. Everything here is either measured (with the ledger row)
or pre-registered before the run that tests it.

---

## 1. What the flow is, in one paragraph

A player is **policy + search + critics** (`KNOWLEDGE.md` 0.1, eight bricks). The flow improves the **policy** — the one
brick that is still weak (30.9% alone, `L179`) — by playing games with the *deployed* configuration, letting the **search**
choose the moves (it is +14.9 over the policy), turning those choices into a training signal with the **critic** as the
value, and then measuring the result with instruments that cannot be fooled by the win rate's noise. The critics are not
trained here; they are the ruler and a brick, and their own line is separate.

It is OpenAI Five's shape with two deliberate differences: the **search plays during generation** (Five's data came from
its own policy, ours comes from policy + search because the search is 15 points stronger), and the **opponent pool is a
league** (self-play plus the benchmark's style), because self-play alone only shows the policy its own habits
(`L187`: two different policies play the same profile against NETWORK).

---

## 2. One step, end to end (`tools/league_step.ps1`)

| # | stage | artifact | why |
|---|---|---|---|
| 1 | **generate** | corpus `C:/ares/data/<id>` (20 000 games, league mix, exploration) | the data must be the deployment distribution (`METHOD.md` 16-17) |
| 2 | **pack** | `D:/ares/pack/<id>` (1.8 MB/game) | corpora are evidence; the raw 36 GB is dropped after packing |
| 3 | **battery** | `D:/ares/pack/<id>_battery` (candidates, 1-2 chunks/type) | instrument B needs candidate features, not games |
| 4 | **agreement before** | `agree_before.json` | the precise signal before the update |
| 5 | **GAE** | `<id>_gae.npz` | per-decision advantage from the deployment critic (margin target) |
| 6 | **train** | `<id>_bundle` (policy), full log `D:/ares/tmp/<id>_train.log` | PPO clipped, per-type lr, warm start from the base |
| 7 | **agreement after** | `agree_after.json` | did the policy move toward the search? |
| 8 | **instrument C** | `<id>_h2h.json` | the two policies play each other **with the search off** — no critic, no ruler bias |
| 9 | **guard** | `<id>_eval.json` (1 000-2 000 games vs NETWORK) | recorded, never the verdict |
| 10 | **row** | `D:/ares/tmp/league.csv` | one line per step: agreement delta, C, guard, sanity |

Generation command shape (the flags are the deployment configuration, nothing else):

```
-Dares.agent.search=oneply  -Dares.agent.search.types=<13 types>
-Dares.agent.search.symmetric=true  -Dares.agent.search.pairs=true  -Dares.agent.search.phasePlayout=true
-Dares.agent.search.playout=MULLIGAN  -Dares.agent.search.junkGate=MULLIGAN  -Dares.agent.search.junkMargin=50
-Dares.agent.search.determinize=true  -Dares.agent.search.determinizeSamples=1
-Dares.agent.valueModel=<masked trio>  -Dares.agent.valueModel.phase=<phase>  -Dares.agent.valueModel.mulligan=<mulligan>
-Dares.agent.models=<base policy>
-Dares.agent.explore=BUILD_CARD:0.25,DRAFT_CARDS:0.25,PICK_PHASE:0.25
-Dares.agent.explore.guided=BUILD_CARD:1.0,DRAFT_CARDS:1.0
--mode play --matchups AGENT:AGENT:0.45,AGENT:NETWORK:0.40,AGENT:RANDOM:0.15
```

## 3. The league, and why it is not "self-play with extra steps"

The policy's habits are what it already knows; playing itself cannot show it a position it would not create. The league
puts **other styles** into the corpus. It is a **schedule with triggers**, not a fixed mix; the full table lives in
`docs/LEAGUE.md` 3.1-3.2. In short:

| member | starts at | leaves when | why |
|---|---|---|---|
| current policy | 45% | never | keeps the play coherent; both seats are the same policy, so every row is trainable |
| **NETWORK** | 40% | its weight halves at a 52% win rate for us and reaches 0 at 55% | the benchmark's style **is** the target distribution; after that it stays the *measurement* anchor, not a teacher |
| RANDOM | 15% | after step 2 | it is a **smoke test**, not a teacher: its job is the per-step sanity gate (≥0.85), not the corpus |
| our own past checkpoints | 10% at step 2, rising to 70% | never (weighted) | the only opponents that carry the frontier forward — available since 27/11: their rows carry `seat = 3` and are dropped by `--drop-seat 3` |

Opponent weights after our own players exist are set by the **frontier rule**: weight `1 - |2p - 1|` where `p` is the
current win rate against that member, and **zero outside [0.10, 0.90]** (hopeless or trivial opponents teach nothing).
That is exactly the mechanism that retires RANDOM and later NETWORK without a hand decision: a member whose match leaves
the band stops being sampled.


Exploration lives **only in the generator**, never in the deployed player: 25% on `PICK_PHASE`, `BUILD_CARD`,
`DRAFT_CARDS` (the menus that decide the plan), 5% elsewhere, guided (softmax over the search's own scores) where the
search exposes them. Without it the corpus contains only the search's argmax and the policy has nothing to learn from.

## 4. What the step is judged by (and what it is not)

| instrument | measures | noise | role |
|---|---|---|---|
| **A. noise floor** | the same bundle, 2 000 games, repeats | **±2.5 points (95%)** for one number, ±3.5 for a difference (SD 1.28, measured 27/11) | makes any win-rate claim honest |
| **B. teacher agreement** (`ml/agree.py`) | does the policy's argmax match the search's choice, per menu, on a fixed battery | **0.007-0.028** on the big menus | the step's **signal** |
| **C. critic-free head-to-head** | the two policies play each other with the search OFF | ±2.2 at 2 000, ±1.4 at 5 000 | the line's **primary number**: is the policy itself stronger |
| **promotion** | deployed WIP vs deployed champion, **each with its own critics**, 4 000 games | ±1.6 | shipping only |
| guard | deployed WIP vs NETWORK | 2-3 points | recorded, never a rejection |

Why C exists: **no critic is neutral** — a critic trained on policy A's states is native to A and out of distribution for
B (owner's question, 27/11). With the search off there is no critic in the player at all, so the comparison is between two
pure policies. Its stated limit: policy-only is not the deployed player (the search adds +15), so C answers "is the policy
growing", never "is the product stronger".

Why promotion uses native critics: a promotion compares two **products as deployed**, and a product's critic is part of
its strength (`KNOWLEDGE.md` 0.1). That is the only comparison in which different critics are allowed.

**Pre-registered decision rules** (`LEAGUE.md`): per step only breakage may reject (KL, entropy, top1, sanity ≥ 0.85);
the verdict is the slope over ≥5 steps; a valley is expected; if agreement rises but C does not, the policy learned what
the search cannot cash — that is a critic result, not a policy failure.

## 5. What 200 000 games a day actually buys

| fact | number | source |
|---|---|---|
| generation with the search, 8 threads | 1.18-1.35 games/s | measured 26-27/11 |
| generation with the search, 14 threads | ~2.2 games/s (projected from cores) | — |
| one 20k step | 3.5-4.7 h generation + ~20 min PPO + ~25 min instruments | — |
| **a day at ~2 games/s** | **~170-200k games**, 8-10 steps of 20k, or 3-4 of 50k | arithmetic |
| corpus cost | 1.8 MB/game → 36 GB per 20k raw, ~9 GB packed | measured (145 GB / 80k) |
| policy-only (no search) | 2.7 games/s | measured (2 000 games in 738 s) |
| detectable effect | C at 2 000 games: ~2 points; slope over 10 steps: ~1 point/step | from A |

So the honest answer to "does 200k a day move it": **200k games a day is 8-10 gradient steps a day**, which is enough to
read a slope of ~1 point per step within a day, and enough to change the policy's habits (a 20k corpus touches every
decision type). It is ~10x below Five's daily volume, but Mars is far simpler and our games carry ~300 decisions each, so
the comparable quantity is decisions per day, not games. What 200k a day does **not** buy: a guaranteed improvement — the
policy may plateau (`L197-199`), and the flow's job is to find that out cheaply and with numbers.

## 6. What the flow is not

- **Not a replacement for the search.** The search is the improvement operator and the deployed strength (+14.9); the
  flow only makes its proposals and its stop/act decisions better.
- **Not imitation.** CE on the search's choices was 2.9 points *below* the base (`L200`): the search wins by re-evaluating
  positions, not by a habit one can copy.
- **Not a critic trainer.** Critic data is closed on both sources (policy corpora best at 20k `L172`; deployment corpora
  39.2 `L203`; volume worse twice). The critic's open axes are features and target, and they are their own line.
- **Not a win-rate machine.** A per-step win-rate gate would reject the very steps that build a later gain; that is what
  the noise floor (2-3 points) makes obvious.
- **Not a mixed bag.** One step changes one brick; everything else is byte-identical (`KNOWLEDGE.md` 0.1).

## 7. Where to look

| need | file |
|---|---|
| what is closed / open, with ledger rows | `docs/KNOWLEDGE.md` |
| the pre-registered long-run plan and thresholds | `docs/LEAGUE.md` |
| freezing a player version | `docs/BUNDLES.md` + `tools/bundle_snapshot.ps1` + `docs/bundles/*.json` |
| one step, one command | `tools/league_step.ps1` |
| the teacher-agreement instrument | `ml/agree.py` |
| per-decision advantage | `ml/gae.py` |
| the policy update | `ml/train_policy_ce.py` (`--objective ppo|ce`) |
| the running loop (nightly) | `tools/ppo_loop.ps1` |
| the evidence | `docs/LEDGER.md` |

## 8. Current state of the flow (27/11, 11:00)

- base (WIP0) = `2026-11-27_five_it1`, **48.8% [47.3, 50.4]** deployed at 4 000 games (statistically the same as the
  masked honest base 48.93).
- instruments: A measured (2-3 points), B calibrated (0.007-0.028), C added to the step (critic-free, 12 min per 2 000).
- first league corpus: 20 000 games with 40% NETWORK, generating.
- pre-registered: promote only a checkpoint that beats the product at 4 000 games with its native critics.
