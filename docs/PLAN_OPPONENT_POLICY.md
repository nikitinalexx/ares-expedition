# v4.1 - the phase playout's opponent model: POLICY, first (plan, 14/12; critic's five conditions applied)

Status: **resubmitted for signature.** The terminal-playout label is dead at affordable cost (L712-L717). The one part of
v4 that is a **free live search change** is the opponent's phase pick; the K=8 averaging is a measured null
(L170/L193; `determinizeSamples=2` 64.9 vs 65.8). So the first experiment is the **live opponent model**, not a Q and not
a corpus.

## The mechanism (a real defect in the deployed playout)

`applyPhaseChoice` draws the opponent's phase **uniformly** among its legal phases (`OnePlySearch:3264`,
`legal.get(floorMod(seed, legal.size()))`). The real opponent's pick is concentrated (phase 3 ~30 %, phase 4 ~12 %), and
the phase pick is **simultaneous**: our phase's value depends on the opponent's likely pick - the income clock (phase 4
resolves for both seats; if we do not pick it, the opponent or the dummy might) and the joint activation when both pick
3. Uniform overstates "income resolves anyway" and misprices the joint activation - the asymmetry the record names at
L501 ("the player does not price the opponent's engine"). This is a defect in the **deployed search**, not a learned
brick: fixing it changes the phase playout's value with no training and no corpus.

## The instrument

`-Dares.agent.search.opponentPick=UNIFORM|POLICY` (default UNIFORM = today):
- POLICY samples the opponent's phase from `NeuralPolicy.probabilities(opponentDecision, strongSeat(opponent))`, where
  `opponentDecision = pickPhaseDecisions.build(copy, other)` (`PickPhaseDecisions.build`, the same menu rules: legal
  phases, the phase-3 gate, the forbidden phase, the 6 candidate features). The opponent's `strongAnswer` flag is the
  **opponent's** seat flag (per-seat model sets; in the served AGENT-vs-AGENT self-play it is harmless, but a production
  AGENT_V2 seat must read its own).
- POLICY with no policy loaded **fails startup**; the dummy's pick stays the engine's public draw.
- Liveness: `[OPPONENT-PICK] policy=N uniform=M` and a test that POLICY vs UNIFORM changes the chosen opponent phase on
  a fixed state.
- The `PickPhaseDecisions` bean is injected into `OnePlySearch` (the build is an instance method).

## The cell: the league is the ruler, NETWORK is the deploy gate

One seat (the treated seat), `.opponentPick=POLICY`, on the served bundle:
1. **The mechanism test: the league** (`ml/league_run.py`, the past selves) - NETWORK's phase 3 is empty (L475/L501),
   so a NETWORK match cannot show an opponent-response lever. The league is the only ruler where an opponent plan
   exists. Report the paired difference and its CI.
2. **The mirror guard:** 2 000/dir, reject < 49.5 (the saturated mirror is a guard, not the readout).
3. **The deploy gate: NETWORK, two independent 16 000-game arms (700/701), unpaired difference CI low > 0 and the
   absolute >= 67.0** (L574). It is the **gate**, not the mechanism ruler.
4. **Attribution (cheap, if needed):** the 2x2 (K=1/K=8 x UNIFORM/POLICY) on the banded gain; the expected gain is the
   POLICY term (K ~0 by L170/L193).

Cost: ~4-6 h for the flag + the league/mirror; the level only if the league shows a gain.

## The Q and the corpus are deferred

The Q captures this live fix (a distilled version of the same opponent response); it adds only the K-averaging, a
measured null. Pursue it **only if** the live fix is blocked (e.g., the policy forward pass too slow in the live search)
or if a distillation pilot shows the policy opponent's **fidelity to the 64-world ordinal** is at least the ordinal's own
reliability (0.468 at 32/32, L717) minus 0.1, with no ties. A fidelity bar of 0.40 against a 0.468-reliable truth is
below the truth's own noise and is not a licence.

## RULE ZERO: the failure branch, priced

If the live `opponentPick=POLICY` does not move the league: the phase lever is not the opponent model, and the next
constraint change is the **owner's own games** - priced as a first task, not a deferral: his games would be a new
self-play-exempt corpus (a rule change), and the first task is a 500-game pilot of his recorded games scored by the same
level ruler (~1 day of extraction + 6-12 h of scoring); if his games are not available, the **ruler** (sequential
stopping / a lower-variance paired design) is the next constraint, priced before it is proposed.

## Why not AlphaZero/PPO in disguise

No learning at all in the first experiment: it is the deployed search's own phase playout, whose opponent is drawn from
the opponent's actual policy instead of uniformly. The simultaneous phase pick and the public income clock are the game's
own structure; the fix is one flag and one forward pass, and the league is the ruler that has an opponent plan.
