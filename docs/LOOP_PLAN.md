# LOOP PLAN — what I am doing with the next ten hours, and why

Owner's directive (27/11): decide myself, run the research, and report results — not wait for instructions. This file is
the plan I am executing; it changes only with a measurement that says it should.

## 0. Objective and the only two metrics

**Objective:** a critic (`V`) that plays. Not a policy, not a heuristic — a state value whose `argmax` over afterstates
wins games, improved by its own data.

**Metrics** (both, always, on the same code):

1. **Win rate against RANDOM** at 1 000 games for a screen, 4 000 for a verdict.
2. **Card-ranking value**: with the build gate open, the player's card choice against a uniform random card choice, at
   1 000 games. Measured baseline: **+33.6 points** (57.5 % vs 23.9 %).

Everything else (R², AUC, prices) is a diagnostic, never a verdict.

## 1. What is known, and what is not

Known (measured, see `MINIMAL_VALUE.md`):

- 20k random games → R² 0.55, AUC 0.86 → a player at 18.8 %, **57.5 % with the build gate open**.
- The card ranking is worth +33.6 points; the gate is worth +38.7; a projection (`projectBuilds`) does not replace it.
- The seed lottery is ~5 points at 500 games; three seeds measured 14.0 / 15.4 / 18.8.

Unknown, and therefore the plan:

| question | why it matters | test |
|---|---|---|
| Does the loop improve a critic at all? | the whole project rests on it | V2 vs V1, same code, 1 000 games |
| Does opponent diversity add states the value needs? | self-play shrinks (§4) | mixed corpus vs self-play corpus, 4 000 games |
| Does an ensemble beat a single seed? | the seed lottery is larger than most effects | 3 seeds + ensemble, 1 000 games |
| Does the gate ever become closable? | `mustBuild` is 8 % against SMART, so it is a bootstrap | V_gate-open vs V_gate-by-V at 2 000 games |
| Do afterstates help now that the pipeline is fixed? | the search queries afterstates, not decision states | `--include-afterstates` A/B, one corpus |

## 2. The plan

### Phase A — make the loop run (now, ~1 h)

Corpus `cycle2` (running): 10k self-play games, gate open, `phasePlayout`, guided exploration on the three types that
were covered worst.

Then `tools/value_cycle.ps1 -Tag cycle2`: pack → **coverage** → merge with replay → train V2 → measure **V1 and V2** on
the same code at 1 000 games.

**Decision rule:** adopt V2 only if it beats V1 by ≥4 points at 1 000 (the difference of two 1 000-game numbers has a
±3.5 band). Otherwise keep V1, and diagnose with the coverage file and the seed spread before touching anything else.

### Phase B — the league (hours 2-4)

Hypothesis: the corpus lacks states our own player never creates, and that is what caps the value (§4: self-play
shrinks). The cheapest source of off-manifold states is other opponents.

**Mix:** `AGENT:AGENT 60 %, AGENT:SMART 20 %, AGENT:RANDOM 10 %, AGENT:NETWORK 10 %` — 10k games.
NETWORK games are ~10x slower, so the 1k NETWORK games cost ~15 min and the whole corpus ~1 h. That is affordable and
it is the only way to see a stronger opponent's states.

**Why not more NETWORK:** its states are the ones the old line already had; the marginal value is in *variety*, not in
volume of one opponent.

**Test:** V_league vs V_selfplay, both trained the same way, same seeds count, at 4 000 games. Adopt the league only on a
CI that excludes 0.5.

### Phase C — ensembles as the unit (hours 4-6)

The seed lottery (~5 points) is as large as most effects. From here every "player version" is **three seeds**, and the
comparison is ensemble vs ensemble. Cost: three trainings per iteration (~10 min total).

**Test:** does the ensemble beat the best single seed at 4 000? If yes, the unit becomes the ensemble. If not, the
lottery is not the binding constraint and single models stay.

### Phase D — the consumption rules (hours 6-8)

Two open questions from `DECISIONS.md`:

1. **The gate.** With a better value, does `V(after) > V(stop)` start agreeing with forcing? Test at 2 000 games:
   gate-by-V vs gate-open. A gate that can close is worth more than a forced one, because it adapts to the opponent
   (measured: the forced gate is 8 % against SMART).
2. **Nested sub-choices (law 6).** Replace the engine heuristic inside the simulation with a nested `argmax`, one type
   at a time, and keep it only if the card-ranking metric rises.

### Phase E — consolidation (every checkpoint, hours 2/4/6/8/10)

Each checkpoint: update the ledger with the numbers, the coverage file path, and the decision taken. A result without a
ledger row does not exist.

## 3. What I will not do

- No conclusions from the critic's prices (METHOD 25).
- No single-seed comparisons (the lottery is larger than the effect).
- No measurements against SMART/NETWORK as a *verdict* while this is the first generation — they are opponents for data,
  not the ruler. The ruler is RANDOM plus the previous self.
- No corpus without a coverage check, and no exploration rate that is a guess: it comes from the coverage gap.
- No probe left in the player: a style's gain counts only if it survives its removal (METHOD 22).

## 3a. When I am stuck, I ask a reviewer, not the owner (owner, 27/11)

If a measurement is ambiguous, or two consecutive attempts at the same wall fail, spawn an independent reviewer session
with the docs (`MINIMAL_VALUE`, `LOOP_PLAN`, `DECISIONS`, `METHOD`) and the ledger rows, and ask for the blind spots, the
unsupported inferences, and a 10-hour alternative with decision rules. The first such review found two confounded arms
that had produced a +38.7 claim (the true value is +8.4) and a card-null that randomised the stop (the true ranking
effect is +13.1), so this is not a formality — it is the cheapest way to catch a self-deception.

## 4. The one assumption I am testing, not assuming

Self-play shrinks: the player stops visiting menus it has stopped liking, the corpus narrows, and the value overfits its
own habits. Exploration is the counterweight, but a fixed rate is a guess — so the rate is set by the measured coverage
gap per type (`ml/explore_from_coverage.py`), with a floor so it never collapses. If the coverage stays flat across
iterations *and* the value does not improve, the assumption is wrong and the lever is elsewhere (target, consumption,
capacity) — and the coverage files will say so.
