# The ZERO seed lineage - v2 (after Review 32; for the critic's second signature)

Status: **v1 was REFUSED** (Review 32, `docs/reviews/critic_plan_zero.md`). The refusal was about the seed, not the
axis: the launch inherited `five_it1`'s search, policy and four critics (mean final score **108.2** against the legacy
random world's 74.7), spoke the **1256** layout while the served champion speaks 1282, and compared a **normalised** `mc`
column with a raw MC floor, so the paid standard projects were banned at every MC. All three are now fixed and the
precondition **S1 is measured** (below). What follows is the plan with the critic's S1-S4 written into it.

The owner's spec: start from **absolute zero** - random decisions, no learned player anywhere - and from that zero reach a
new champion with the usual from-scratch flow; the old and the new champion meet ONLY at the very late optimized stage.

## S1 - the zero, measured (200 games, `C:/ares/spl/seed_s1`, 13/12)

The launch: `--zero --bundle 2026-12-12_ach1282` (the bundle is read for its layout and nothing else), the three rules
(`buildAlways`, `phase3MinActive=99`, `spMinMc=51`), 14 threads, 41 games/s, `recipe.json` recorded.

| check | the critic's guard | measured |
|---|---|---|
| the learned player | no `[POLICY] models=`, no `[SEARCH] oneply` | `[POLICY] NO MODEL LOADED`, `[SEARCH] OFF`, `fallback=110143` - every decision by `UniformRandomAgent` |
| the width | `layout=2026-12a`, `obs 1282` | `ares.obs.layout=2026-12a`, obs 1282, `mc` at column 87, scale 393 |
| seats' phase-3 picks | 0.0 % | **0.000 %** both seats (`extra:*_previous_phase_3`) |
| phase 3 resolved | ~20 % of rounds (the dummy cycles 1..5) | **16.9-19.0 %** of rounds carry a phase-3 menu; every `STANDARD_ACTION` row is phase 3 |
| paid SPs below 50 MC | none | **0.00 %** (0/133 at <25, 0/1 097 at 25-50) - the floor bites |
| paid SPs above 60 MC | taken | **85.5 %** (94.4 % at 50-60) |
| `BUILD_CARD` label | declared | **81.9 % stop**: the menu usually holds ONE affordable card (median 1 candidate), so the zero is money-starved; when it builds, 223 distinct cards |
| rows | rows > 0, per-type counts | 25 235 rows / 200 games = **126 rows/game**, 14 types, `DRAFT_CARDS`/`SELL_CARDS`/`BUILD_CARD`/`PICK_PHASE`/`STANDARD_ACTION`/`PERFORM_BLUE_ACTION` at the 16 cap |
| the world | mean score in 63-86 | **60.2** - below the band, explained: median **17 rounds** (the games end early) and the paid projects are deferred to MC>50 |

**The one deviation from the guard, declared:** the mean final score is 60.2, 19 % below the legacy random's 74.7. The
mechanism is the owner's own rules: phase 3 is never called by a seat (the dummy does, 17-19 % of rounds) and the paid
projects - the game's clock - start only at 50 MC, so the world terraforms less per round and the score is lower. The
critic's band assumed the legacy random's heuristics; the zero is not that player by design. The six mechanism numbers
above are the guard that matters; the score is reported as a fact.

**The endgame exception, declared:** `AgentDecisionService.endgame` builds a menu of the paid projects ALONE (the engine
forbids confirming while one is affordable), so there is no stop to fall back to; the floor is applied only to menus that
carry a stop. Endgame rows: 156 of 3 200, 100 % paid - the rule is about the phase-3 menu, not about the forced endgame.

**The bug the measurement found (fixed):** the floor's fallback returned the stop's ID (0) instead of its INDEX; in the
menu `[6,7,8,0]` that picked `SP_OCEAN`. Executable check: `ml/tests/test_gen_corpus_foreign.py` and the `ZeroLaunchTest`
in `ml/tests/test_plan_flags.py` pin the launch; the floor's behaviour is pinned by the S1 numbers above.

## S2 - the seed (generated; Z0 measured on all 20 000 games)

20 000 games of the S1 launch into `C:/ares/spl/seed_zero` (seed 1201, cap 16, 171 games/s, **2 550 460 rows**,
**43.5 GB**, 40 chunks). Z0 (`ml/seed_report.py --data C:/ares/spl/seed_zero`):

| number | measured |
|---|---|
| rows / rows per game | 2 550 460 / **127.5** |
| `PICK_PHASE` rows | **320 000** (the champion's phase brick was trained on 214 131, L639) |
| seats' own phase-3 pick | **0.000 %** both seats |
| rounds with a phase-3 menu | **17.7 %** of 282 941 rounds seen |
| paid SP below 50 MC (phase-3 menus) | **0.00 %** - 0 of 125 866 rows |
| paid SP at 50-60 / above 60 | 93.19 % / 86.95 % |
| the endgame exception | 14 721 rows (4.6 %), 100 % paid (the engine's forced spend) |
| `BUILD_CARD` | 82.4 % stop, median 1 candidate, 268 distinct cards |
| the world | mean final score **59.6**, median rounds **17** |

Volume, for the critic's reason, not the basin's: the phase rows exceed the champion's own brick by 49 % on a world that
does not exist anywhere in the record, and the seed clears the gate's 18 000-game volume bar. The seed raw is deleted at
pack time; the pack is PROVENANCE (E below).

## S3 - the flow (the critic's conditions)

| cycle | corpus | generator | notes |
|---|---|---|---|
| 1 | the zero seed, 20k | the random | the seed's rules ON |
| 2 | **18k**, cumulative: the seed's games present via the pack + 18k new | player 1 | rules OFF; **asymmetric**: seat B = the cycle-1 player via `--opponent-bundle` |
| 3 | **18k**, cumulative | player 2 | rules OFF |

- **Volume ≥ 18 000 per cycle** (the gate's per-slot bar, `comparable.py`), **cumulative** so the volume grows 20k → 38k →
  56k and cycle 3 lands on the volume curve's 40k point (L676: 2k → 24.7-25.5 %, 20k → 36.29 %, 40k → 50 %).
- **The trio: three DISTINCT corpora** (`require_distinct_corpora`), never three seeds of one corpus (refused by the gate,
  L438/L444); the copy shape is allowed only for a deployed bundle, not for a fresh candidate.
- **`ml/comparable.py` runs on every cycle's trio BEFORE its cell** - the missing pre-screen (volume, distinct corpora, R2
  on the candidate's own rows ≥ 0.606). Minutes; a cycle whose trio is not comparable is not evaluated.
- **The runner is `ml/league_run.py --axis bundle`**, not `bundle_accept.py` (which gives one value trio to both seats and
  would measure the policy only).
- **The mulligan is trained ONCE** (cycle 1's pack) and carried: its AUC ceiling is 0.554-0.558 (L496) - three trainings on
  a coin flip is compute thrown away.
- **One asymmetric cycle** (L676: contrast is the untested variable; every corpus on disk has one policy on both seats).
- **The derivative with a stop rule:** cycle k must beat cycle k-1 by more than the seed spread (**2.76**, L560 - the last
  measured spread; L173's 7-9 between trios is the other bound) or the line hands the search to the named next attempt.
  The next attempt, named now: **the phase-3 menu the seed's own gate deletes** - a seed world where phase 3 is callable
  from round 1 (the deferral is learned, not imposed), and the asymmetric corpus. The stop rule is a stop for THIS line.

## The evaluation and the bar

- The candidate vs the SERVED champion (`2026-12-12_ach1282`), `league_run --axis bundle`, the **A/B swap, 4 000/direction**
  (8 000 pooled, SE 0.53).
- **The verdict: pooled swap >= 52.5 % with the CI low > 50.5.** The two directions are **diagnostics** (L718: a forward
  +2.3 that was pure seat effect), not bars - a per-direction floor fails a true +1 player half the time.
- **The power, stated:** against a true +2.5 the acceptance probability is ~50 %; against +1.5 ~15 %. The bar is set at the
  hoped-for effect and is a coin flip on detecting it - that is accepted for a new-basin candidate, and the ladder's
  derivative (above) is what protects the spend, not the single cell.
- **The shape signature, pre-registered numerically** (from instruments that exist - `phase_mix`, the phase-3 census,
  `scores.csv`, the pack's chosen-index histogram):
  1. our phase-3 PICK rate **<= 5 %** at cycle 1 and **>= 12 %** by cycle 3 (the deferral is a stage, not a law);
  2. the phase-3 menus **15-25 %** of rounds (the dummy's cycle);
  3. `BUILD_CARD` stop share **<= 70 %** by cycle 3 (the zero's 82 % is poverty, not policy);
  4. the score channel within **±5 points** of the seed's split (TR/forests/awards/resources).
  A winsorised margin is reported alongside, never as the verdict (L723).
- **The deploy gate unchanged:** two independent 16 000-game arms vs NETWORK (700/701), unpaired, **>= 67.0 with the CI low
  > 66.6** (L627's measured level), the league clean.
- **The old vs new:** the served champion vs the new champion at the very late stage - the qualitative two-strong-players
  data, not a verdict.

## E - the disk (the sequence, not a sentence)

| object | class | action |
|---|---|---|
| the seed raw (`seed_zero`, ~23 GB) | raw | **deleted at pack time** |
| the seed pack | PROVENANCE | **stays forever** (every brick of the lineage is trained on it) |
| each cycle's raw (~18 GB/cycle) | raw | deleted at pack time |
| each cycle's pack | PROVENANCE while the lineage lives | stays; a rejected candidate's pack goes with its row |
| any mix | EXPERIMENT | deleted the moment its member exists (L521) |

`py -3 ml/disk_audit.py` is printed **before** each cycle's pack step, never after a refusal; the 25 GiB floor is
`gen_corpus`'s own preflight. `disk_audit.py` must learn the new packs' class from `closed_branches.json` or its
PROVENANCE rule, or it will propose deleting the lineage's own provenance. Nothing new on D:.

## The pre-screen (replaces v1's PS-1)

v1's basin test (L1 >= 0.10) is refused: the phase mix is measured dead as an explanation (L552: the nearest mixes gave
+2.3 and -2.2), L1 0.109 paid nothing (L535), and no L1 noise floor exists in the record. What is checked instead:

- **Z0 (the zero):** S1's six numbers, on the finished seed (rows > 0, seats' phase-3 0 %, phase-3 menus 15-25 %, the SP
  floor, the width, the world's mean/median rounds). Fails -> the seed is not the seed.
- **Z1 (the decision mix):** the seed's state/decision mix printed (builds/round, the standard-action take-rate by MC band,
  blue activations, draft declines) - the novelty instrument Review 31 names; L1 reported, never a bar.
- **Z2 (METHOD 15 sanity):** the cycle-1 player 200 games vs RANDOM within 5 points of its own class; a ladder anchor so the
  zero is known to be a zero.
- **The ladder:** cycle 1 vs the champion, 2 500 one-way, then cycle by cycle; the series is the climb.

## Risks

- **L415:** a from-scratch policy loses (47.0 vs 49.9); the ladder is the mechanism, and its prior is two laps then flat
  (+1.45, +0.86, -0.17/-0.03, L617). The stop rule hands the search over at the named next attempt.
- **The zero is poor:** 60.2 mean, median 17 rounds, 82 % build stops - a broke world teaches "do not build". The
  signature's clauses 3 and 4 price the recovery; if cycle 3 is still at 82 %, the poverty is the line's finding.
- **The phase-3 offer is absent in cycle 1** (`PickPhaseDecisions.build` removes it): the phase brick's first member has
  never seen phase 3 - declared; cycle 2 must be checked for phase-3 picks before its phase brick is judged.
- **The gate's R2 on a random world:** the from-scratch trio may read below 0.606 on its own rows (the champion's members
  read ~0.55 on a 1282 pack) - `comparable.py` before the cell decides, and its refusal is a finding, not a failure.
- **The disk:** 23 GB seed + 18 GB/cycle, the sequence above; the audit prints at each step.

## The one number

**The seed's own six numbers at S1 (all pass except the legacy-score band, explained by the rules), then the LADDER's
derivative: cycle k beats k-1 by > 2.76 or the line hands over to the named next attempt (the callable phase-3 seed).**
The final bar is the pooled 52.5 % [CI low > 50.5] with the pre-registered signature; the deploy gate is 67.0 [CI low >
66.6] on two 16k arms.
