# Strength plan v2 (critic's six edits applied, 13/12): a candidate-aware phase Q, licensed by a learner

Status: **revised after the critic's REFUSAL; resubmitted for signature.** None of the six edits changes the mechanism.

## The signal: a ceiling, not a licence

`ml/judge_crossfit.py` on the L702 pilot log (146 PICK_PHASE decisions, 4 paired worlds): choose the best candidate on
two worlds, score it on the other two.

| estimate | mean margin points / decision | positive | median |
|---|---:|---:|---:|
| oracle (choose and score on the same 4 worlds) | +3.39 | 58.9 % | +2.00 |
| within-game cross-fit (choose on 2, score on 2) | +2.74 | 50.0 % | +0.125 |
| decision-level CI | [+2.04, +3.51] | | |

What this **is**: the phase decision's terminal ordering is **stable** (split-half reliability 78.8 %, chance 20 %) and
**not** two blowout games (Lorenz top-5 22.3 %; drop-top-1/3/5/10 +2.60/+2.35/+2.17/+1.80; winsorised-5 % +2.50).

What this **is not**:
- **It is an oracle, not a learner.** The within-game cross-fit lets the pick see *this deal's* interaction, which a
  state-only `Q(s,c)` cannot. It is the **ceiling**; the licence is the learner's **game-disjoint** gain.
- **The baseline is not the deployed one.** `applyOn(PICK_PHASE)` -> `applyPhaseChoice` ->
  `performStateTransferFromPhase(copy, 0)` = the start of the resolved phases, with the opponent assigned a **random
  legal phase** (common random numbers). The pilot declared `phasePlayout=false`. The deployed picker is the **round
  playout** (`roundScore`, both seats policy-playable, +5.9 over plain `v`). The +2.74 is over a baseline the player
  **does not use**, and it is weaker than the plan first said.
- **The population is the depth line's divergent states**, not the uniform one. +2.74 is **not** a prior for P0's
  uniform sample.
- **The record's base rate is ~0**: L585 (draft, over the deployed picker) +0.04, median 0, positive 27 %; L49/L50
  (same estimator, 400 decisions, 8 worlds) -0.26/-0.24/+0.56, se ~0.79. The plan must be able to return 0, and its
  prior is 0.

The band is **exposure, not signal** (per-treated gain flat in T: +2.74 at T=0.02, +2.67 at T=0.05, +2.74 overall).

## The object and the treatment

**Candidate-aware, exactly.** Phase afterstates are **not comparable positions** - `OnePlySearch`'s docstring: entering
phase 1 or 2 hands a build slot at once, while income and the draft pay only when the phase is played; that is why the
deployed picker needs `phasePlayout` (+5.9). A state-only head reads *the start of a phase* and relearns, per
candidate, the bias the playout exists to remove. Candidate-aware reads `(s,c)` **at the decision point**, shares
`z(s)` so the candidate is a within-state contrast (the label's structure), and costs one 1282 projection plus six
small ones. `MlpPhaseModel.logits(obs, List<Candidate>)` is already this shape in pure Java; `PickPhaseDecisions`'
candidate features are **6** (5 phase one-hot + upgraded).

**Exact target.** `y_{d,c} = mean_{w} margin_{d,c}(w)` from the **paired** worlds; `yt = (y_c - mean_{c'} y_{c'}) /
margin_scale`, **winsorised at +-3 sd of the menu**; MSE on `yt`. The label is never a max; cross-fitting is the
*evaluation* only.

**Treatment: a hard switch in the band, on the playout's gap.** If `playout_top - playout_second < T`, pick
`argmax_c Q(s,c)`, else keep the playout's pick. `T` is **pre-registered from the flatness of the P0 curve** (the
smallest T whose treated set is >= N), never the argmax on the licence sample; the P1 sweep ships its own T. Default
OFF (`-Dares.agent.search.phaseQBand=T`); `phaseQ` set with `phasePlayout=false` **fails startup** (the band is the
playout's gap). Property: `-Dares.agent.valueModel.phaseQ=DIR` (`MlpPhaseModel`, `decisionType=PICK_PHASE`), loaded
next to `typeModels`; startup throw when set and nothing loads. **A liveness test is mandatory**: a Q that always picks
one candidate must flip inside the band (`[PHASEQ] band=N flips=M`), because the startup throw does not prove the Q is
read.

## P0 - the pre-screen (instrument ~0.5 day; run + training <= 2 h; no cell, no corpus)

### The dump (the three things the first draft missed)

500 games of the served bundle, **one PICK_PHASE per game drawn uniformly by a per-game seed** (the per-game sampler
gates the *call* at 1953; `judgeMax` raised to >= 500; not "the first near-tie", which selects early rounds and selects
on the ranking under test). `judgeAudit` on PICK_PHASE, 4 worlds. Per decision:
- **game id, seat, round**, the 1282 observation, each candidate's id + 6 features, the determinization seeds;
- **the full per-world margin matrix [4][5]** (not the means);
- **(i) a post-choice line** with the **playout's pick**, the **policy's pick** and **argmax v** - the audit runs *before*
  the score loop (1953), so this needs a line at `search`'s return joined by the audit id (the `[TREE-PICK]` pattern);
  the dump **asserts and logs `phasePlayout=true`**, and the line records **which picker produced `best`** (the
  `roundScore` argmax only when the flag is on, `OnePlySearch:2437` - a flag drift would silently make the "playout's
  pick" the phase-start `v`, the exact wrong baseline this edit exists to remove);
- **(ii) a top-2 accumulator** - the rank loop keeps only `best`, so `playout_top - playout_second` does not exist and
  must be captured;
- each candidate's phase-start `v`.

### P0-A - the ceiling (first, no training)

The **within-game** cross-fitted gain **over the playout's pick**, game-clustered, with drop-top-k and Lorenz.
**Bar to proceed to P0-B: >= +1.0** (a +0.5 ceiling cannot carry a +0.5 learner). If the ceiling is weak, the
**tail diagnosis** comes first (100 mean-carrying decisions at 16 worlds, 2 h), not the learner.

### P0-B - the licence (the learner, game-disjoint)

A **capacity-matched** learner - linear/logistic on the 6 candidate features plus a small, pre-registered set of state
summaries (round, phase-4 clock, oceans/temperature/oxygen, MC, TR, plants/heat, blue count, hand size/price), or a
tiny regularised MLP (<= 2k parameters). 512x256 is P1's (5 000 games); at 350 games it overfits by construction and a
failure would be an estimator-shape artefact (the L659/L665/L669/L682 class). Train 350 games, validate 150 **disjoint**
games. Readouts, **both** (i) **inside the pre-registered band** `playout_top - playout_second < T` and (ii) over all
decisions; the licence's statistics are the **band's**, and "treated" is **defined as the band's treated decisions** (a
Q strong outside the band and worthless inside would otherwise pass and gain nothing where it is deployed):
- the **learner's** game-disjoint paired terminal gain over the playout's pick, game-clustered, inside the band;
- agreement with the fold-B pick (bar: >= the dump's split-half reliability - 0.10, and >= 45 % raw);
- the winsorised-5 % mean, the positive share, drop-top-5, all inside the band.

**Licence** (all, band): clustered CI low > 0; mean >= +0.5 / treated; winsorised-5 % >= +0.25; positive >= 45 %;
drop-top-5 > 0; agreement as above. The all-decisions readout is reported as a diagnostic, not a licence. **Kill on any
one.** Prior ~0.

## P1 - only if P0-B passes

- 5 000 judged games (~9 h; one sampled PICK_PHASE per game, 4 worlds x candidates), 512x256 at the policy recipe.
- Load via `-Dares.agent.valueModel.phaseQ` (plumbing: `RUN.json`, `ProcfileConfigTest`, `collectHashes` - named cost).
- Sweep T on fixed states, ship the sweep's T, report the liveness counter.
- Gate on `served_net1282`; mirror 2 000/dir (reject < 49.5) and the league guard; **level: two independent 16 000-game
  arms vs NETWORK (seeds 700/701), the unpaired difference CI low > 0, and the absolute point >= 67.0** (L574: the
  paired estimator is noisier; 66.6 against 65.83 does not clear with LB > 0). Report the sign pre-registered from P0,
  not an additive magnitude (the ~23 phase decisions of one game sit on one trajectory and the label already includes
  the rest of the game).

## Stop rules and the named next attempt (RULE ZERO)

- **P0-A weak (< +1.0)**: the tail diagnosis (100 mean-carrying decisions, 16 worlds, 2 h) first; if it survives, the
  label is real and the corpus needs 16 worlds (x4); if not, the mechanism is dead.
- **P0-A strong but P0-B fails**: the failure may be **capacity**, so the next attempt is a **capacity/corpus-matched
  learnability run** (2 000 games, 1 decision/game, matched width, ~2 h) **before** the mechanism is called dead.
- **All fail**: the named **constraint change** (proposed, priced) is the **continuation teacher** - the judge's playout
  continues with the blind player, so the label prices what our policy can convert, not what is best; a card-aware
  continuation teacher is ~2 days of Java plus one judged corpus.

## Cut, with the row that cuts it

- **A hand-visible or candidate-aware critic for the card menus**: L585 (+0.04) and L663 (yield by rule). The diagnosis
  stands; the next constraint change targets the *continuation*, not the state.
- **A 30-minute diagnostic, not a strength line**: the tie rate on the card-set menus (`dumpcandidates`, 200 games). If
  >= 20 %, a *correctness* row (draft labels trained on a coin flip), fixed without a cell, prior +0.04; if < 5 %, the
  blindness framing is refuted for the menu.

## What this is not

Not PPO/GAE, not a target swap, not deeper search (L702), not the worlds/risk/two-head/observation axes. It is the one
place the record has a **stable** cross-fitted signal - and the one honest prior that it may be **already captured by
the playout**, which is exactly what P0-A and P0-B measure.
