# COPLAN round 13 - the zero lineage: the direct blue second-action pair scorer (16/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` rows L761-782 (especially L769 owner decision,
L771/L776 NO-GOs, L777-779 round 10, L780-781 round 11, L782 round 12), `docs/COPLAN_round12.md`,
`docs/reviews/critic_coplan_round12.md`, `docs/COPLAN_round11.md`, `docs/reviews/critic_coplan_round11.md`,
`docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`, and code/instruments: `OnePlySearch.java`
(`search`, `applyOn`, `scorePair`, `applyPairScores`, `topPairSlots`, `valueAt`, `score`, `chooseCorporation`,
constructor dead checks/report), `BlueActionDecisions.java`, `BlueInputDecisions.java`, `PerformBlueActionState.java`,
`AiThirdPhaseActionProcessor.java`, `GuaranteedActions.java`, `ml/treatment_cell.py`, `ml/gen_corpus.py`,
`ml/sequential.py`, `ml/train_value.py`, `ml/set_probe.py`, `ml/weight_probe.py`, `ml/action_token_probe.py`,
`ml/history_probe.py`, `ml/sequence_probe.py`, `ml/ares_data.py`. Read-only checks: `C:/ares/pack/cycle8`
manifest/PERFORM_BLUE_ACTION labels/candidates, `C:/ares/bundles/zero_world/RUN.json`,
`C:/ares/tmp/coplan10/pairs_cell.log`, `C:/ares/tmp/coplan11/{blue_base,blue_treat}.log`, and C: free **187.7 GiB**.
No code, ledger, cell, generation or training was written or started by the co-planner; this file is the only write.

## 1. State read and the data verification that decides the plan

1. **Real best and rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (L762);
   **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765); served champion 65.3-66.6. Search is
   the carrier: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Every non-search lever measured since is
   closed/null: own-play ladder (+1.4), PS-0 world paid once (+3.65) then `zero_world2` -8.24 vs `zero_world`, worlds
   profiles null, contested-economy clean 49.64, champion-brick donors value 47.89 / policy 50.65 / phase 50.85 over
   16k, policy lap 49.81, junkMargin 50.0, mulligan noise, card rotation dead, target-clip +0.6,
   `determinizeSamples=4` 58.64, `playoutExtra=STANDARD_ACTION` 58.43, DRAFT playout invalid, `corpPlayout` 48.45,
   search-off policy-only corpus null 47.94/49.29, history 40-col delta NO-GO (L771), sequence-of-snapshots GRU K=16
   NO-GO (L776), row-distribution weighting NO-GO (L780), candidate-token action-conditioned NO-GO (L781), structured
   hand/card-token set encoder NO-GO (L782). The blue-action depth-2 line tree is **CLOSED BY COST** (L780: 2-game
   treated did not finish in 120 s, >12x baseline; reopening only a new signed design with iterations>=8, blue-only
   child, kept-candidate rootSeeds and <=2.5x preflight). `pairsTop=3` is a null (50.51, L778, BUILD_CARD only).
   `ml/sequential.py` is a calibrated ruler, not a strength lever; it is not used post-hoc here (fixed 4k cell).
2. **Owner constraint (L769), unchanged.** Self-play only; develop as if no stronger teacher exists; champion/NETWORK
   only fixed external rulers/diagnostic partners; no champion games/models/data as teacher or corpus; no external
   opponent corpora; no hand-written rules in the deployed player; old-vs-new parked; no push to `main`; no
   served-player edit; never delete models/bundles; keep a pack only while a brick of the current best trio/seed was
   trained on it (live packs `cycle8` 13.5, `world_ps0` 6.9, `seed_zero` 8.6 GiB + small rulers).
3. **The blue menu data (read-only `C:/ares/pack/cycle8`, decisive for opportunity frequency).**
   - `PERFORM_BLUE_ACTION`: **288 000 rows / 36 000 games = exactly 8.00 rows/game** (the per-type cap is reached in
     every game, i.e. actual blue menus per game are **at least 8**), 852 151 candidate rows, mean **2.96**
     candidates/menu, max 15; kept rows **271 793 (94.37 %)**.
   - Candidate-count distribution (incl. the mandatory STOP, id 65535, always the last entry): non-stop count 0:
     **81 278 (28.22 %)**, 1: 65 321 (22.68 %), 2: **48 756 (16.93 %)**, 3: 35 043 (12.17 %), 4: 24 051 (8.35 %),
     5+: 28 551 (9.91 %). Thus **49.10 % of recorded blue rows have >=2 non-stop candidates** and **32.17 % have >=3**;
     the chosen candidate is STOP in **28.22 %** of recorded rows.
   - The observation's `ctx:my_extra_blue_activations` column (index 715) is nonzero in **30.43 %** of all blue rows
     (max 1); extra activation was used greedily in 84.3 % of games (L516), and a card activated once remains legal
     again when an extra activation is left (`BlueActionDecisions.available` lines 57-80).
   - The cap samples the first 8 blue rows per game, so 49.10 % is a lower-bound/recorded sample, not the full-menu
     distribution; the 20-game preflight will print the actual treated-seat pair-opportunity menu count.
   - **Why this is a new, cheap search mechanism.** The deployed search ranks each blue candidate by single-ply
     `V(afterstate(a))` (`score()` lines 2818-2949, `applyOn` lines 2738-2815) and never looks at a second blue action.
     The old blue *round playout* (policy continuation to the next phase pick) was null (50.36, L529/L601): policy noise
     dominated. The old blue *line tree* is closed by cost because `rootSeeds` projects every candidate through
     `simulationProcessorService.processSimulation`/determinizers and each line runs a full `processSimulation`
     (L780). A **direct two-action V afterstate pair scorer** — apply `a` then `b` on one copy with the existing
     `applyOn` (which already resolves blue inputs exactly as the deployed single-ply search does), read
     `valueAt(copy, me, observationBuilder.build(copy, me))`, no simulation, no determinization, no policy projection —
     is the blue-action analogue of the **already-deployed** `BUILD_CARD` pair mechanism (`pairs=true`,
     `applyPairScores`/`scorePair` lines 3741-3796) and is bounded to top-K pairs (K=2 default: at most 4 ordered
     checks per menu, 2 of them distinct and up to 2 diagonal extra-activation checks). It is the only candidate that
     reaches a direct play verdict on the best player inside 2-4 h, no generation, no new corpus, no new brick.

## 2. Recommendation

**Primary spend (the first 2-4 h): implement and test the one-seat direct blue second-action pair scorer
(`ares.agent.search.bluePairs`, top K=2, default OFF), prove liveness and <=2.5x cost in a 20-game same-seed preflight,
then run ONE 4 000-game pooled (2 000/direction) one-seat A/B swap treatment cell against `zero_world` at seed 31101.
This is a search-mechanism treatment on the current best player (METHOD 1: a statement about `zero_world`), using only
the existing learned V and no hand-written card/rule knowledge. It is not the cost-closed line tree and not the null
policy-continuation blue playout.** If it passes, confirm on fresh seed 31110 and read the two fixed anchors
(NETWORK and `champion_nosell_l5`); no push/deploy in this plan. If it closes, the named next attempts are ranked in
§4; the queue is never left empty (RULE ZERO).

Ordered and clocked (one cell at a time; no generation and no cell overlapping; the 20-game preflights are tiny smoke
corpora, not cells):

| clock | stage | output / decision |
|---|---|---|
| 0:00-0:15 | Stage 0 read-only preflight: `ml/disk_audit.py`, confirm `cycle8` + `zero_world` RUN/hashes, confirm `zero_world_treat` byte-identical, confirm no JVM/cell running | clean state, free GiB, baselines |
| 0:15-1:30 | Stage 1 implement `bluePairs`/`bluePairsTop`/`bluePairsProbe` in `OnePlySearch.java` + loud startup checks + `SearchConfigLivenessTest` tests; compile and run the tests | instrument live; default OFF identical; tests pass |
| 1:30-1:45 | Stage 2 locked 20-game same-seed baseline vs treated preflight (4 threads): wall ratio <=2.5x, zero failed, treated pair-opportunity menus >0, pair calls >0, changed >0; else cost closure/VOID | GO to cell, or stop per pre-registered preflight rule |
| 1:45-2:30 | Stage 3 one-seat 4k pooled swap cell (`treatment_cell.py`, seed 31101, 2 000 games/direction, ~26 min): PASS/NULL/band verdict + counters + JSON/log; implementer records ledger rows | direct play verdict on `zero_world` |
| 2:30-4:00 (only if PASS; soft overrun) | Stage 4 fresh-seed 4k confirm (seed 31110, ~26 min) then anchors: 4k NETWORK (~40 min) and 4k/direction champion anchor (~26 min), declared ruler-side gate-off only as L765; record anchors, no main/served edit | confirmed strength finding or NO-GO/band fail |

If implementation slips, time-box Stage 1 and do not alter the locked design, K, thresholds or bars; a pipeline,
startup, build or missing-counter failure is **VOID (implementation)** (METHOD 14), fixed and rerun with the identical
locked config, never recorded as a scientific NO-GO.

## 3. Ranked alternatives (honest priors, costs, verdict rule)

| # | spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Direct blue second-action pair scorer, one-seat 4k swap (this plan)** | Search carries (`zero_world` 58.6 vs policy-only 15.8); blue menus occur >=8 times/game (cap) and 49.10 % of recorded rows have >=2 non-stop cards, 30.43 % have extra activation live; deployed search ranks only single blue afterstates; deployed `BUILD_CARD` already uses pair scoring (`pairs=true`); the old blue playout was a noisy policy continuation and the old tree is closed by cost because of `processSimulation` projections. This applies `a` then `b` with existing `applyOn` + `valueAt`, no simulation/determinization, top-K=2, treated-seat only; new flags fail loudly. | 1-1.5 h Java/tests + 15 min preflight + ~26 min cell (2.5-3 h total including Stage 0/analysis); zero generation/training/corpus/pack; logs <10 MB. | **PRIMARY.** Preflight: same-seed 20-game wall <=2.5x baseline, treated pair-opportunity menus >0, pair calls >0, changed >0, other-seat counters 0, 0 failed. Cell: PASS pooled >=52.0 % & 95 % CI low >50.0; NULL <51.5; band 51.5-52.0 repeat fresh seed 31102 and adopt only combined 8k >=52.0 & CI low >50.0. Prior small/moderate; direct play verdict. |
| **2** | **Per-type dedicated value critic offline pre-screen on existing `cycle8`** | `valueModel.types` exists and lets a menu use its own net. But prior is **low**: `M0_cap` wider masked MLP gains in the action-token pilot (R2 +0.0101 on BUILD_CARD / +0.0117 on blue) had AUC ~0 (+0.0006/+0.0012) and were width/capacity, not type; on the full cycle8 set probe `M0_cap` was R2 **-0.00162** / AUC -0.00046, and `M_perm` itself gained +0.00510 R2/+0.00203 AUC, showing the offline R2 noise floor; a type specialist trains on 271 793 blue or 283 311 build rows vs the generalist's 2 619 207 (10x less data) and big nets overfit small pools (METHOD 33); the old-line BLUE_INPUT specialist was neutral (L182b). Menus are decision states while search reads afterstates. | 1-2 h offline GPU pre-screen (zero generation, zero Java); only if GO: one-brick member/gate + 4k cell (~1.5 h more). | **Named next if primary closes; cheap but low prior.** Pre-registered GO: specialist beats the generalist on its own held-out menu rows on **both** R2 >= +0.005 and AUC >= +0.002, 200-resample game-clustered CI low >0 both, both game halves positive both, and beats a capacity/width-matched generalist control on both; is trained/evaluated on the same game-disjoint split. NO-GO closes per-type critics for those menus on cycle8, not all critic architectures. |
| **3** | **Stateful online recurrence trained game-interleaved with truncated BPTT per game on a new uncapped self-play corpus** | Not a true test yet in that exact form, but two direct sequence/history NO-GOs stand: L771 (40-col public last-round delta: round R2 +0.00244/AUC -0.00151; step +0.00343/+0.00016) and L776 (GRU K=16 strictly previous snapshots on 4 000-game uncapped `seq4k`: `M_seq-M0` R2 **-0.00125** [-0.01473,+0.01386], AUC +0.00145 [-0.00701,+0.01016]; `M_seq-M0_cap` +0.01778/+0.00433 but M0_cap was far below M0). A recurrent hidden state is a strictly larger hypothesis than K=16; deployment inside one-ply search needs forked/hidden state across candidate copies, determinizations and afterstates (multi-day Java semantics); `cycle8` is capped 8 rows/type/game and cannot give clean trajectories. | New ~4k uncapped corpus: ~12.7 MB/game raw ≈ 50 GB deleted at pack, ~35-40 min at ~1.8 games/s + pack; offline pilot 3-6 h; Java stateful build days if GO. | **Not worth a new corpus now; named later only after a cheaper measured history deficit.** GO would require beating masked M0, capacity-matched and shuffled-history controls on held-out R2 >= +0.005 & AUC >= +0.002 with clustered CI low >0 both and both halves positive; GO licenses only a separate signed Java stateful design. Prior low given L771/L776 and snapshot saturation. |
| **4** | **Generalised direct pair search beyond blue menus / K extensions** | Only meaningful after the primary runs: if blue pair PASS, K=3 or the same direct pair on `STANDARD_ACTION`/other sequential menus are follow-on variants; if blue pair NULL, extending the same mechanism elsewhere has low prior. Not a separate parallel spend. | separate signed design if warranted | **Follow-on only; no simultaneous tuning of K or menu set.** |
| **5** | **New public feature block / world / corpus / policy / brick edit / closed flags** | Own-play ladder, PS-0/worlds/profiles, contested-economy, search-off policy-only, league corpus kind, policy lap, junkMargin/mulligan/card rotation/sell, determinize/playout flags, corpPlayout, DRAFT, pairsTop, target-clip, donor bricks, row weighting, candidate token, hand set encoder, history delta, sequence K=16 are all measured closed/null (L761-782) or owner-declined (L769). A new world/corpus needs a new measured deficit/mechanism; none is identified here. No new feature block without a measured deficit (engine bump L701 already priced/0 info; hand identities already tested L309/L782). | — | **Rejected; do not recycle without a new mechanism.** |

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB (expected ~187.7 GiB; live packs `cycle8`, `world_ps0`, `seed_zero` +
  small rulers). No deletion planned; no D: writes.
- Confirm `C:/ares/bundles/zero_world/RUN.json`: search=oneply, symmetric=true, pairs=true, phasePlayout=true,
  playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117, determinize=true, samples=1, 13 types (incl.
  `PERFORM_BLUE_ACTION`), sell=false; value trio `zero_cycle7/v_c7`, `zero_cycle8/v_c8`, `zero_world/v_world`; layout
  `2026-12a`. Confirm `zero_world_treat` exists and `ml/treatment_cell.py` prints byte-identical sha256
  `2f4deb81...` (regression check: `_same_tree` fails loudly if the copy differs).
- Confirm baselines in the row: `zero_world` 58.6 % [57.1,60.1] vs NETWORK 4 000 (seed 18101, L762); 43.24 %
  [42.16,44.33] vs `champion_nosell_l5` 4 000/direction (L765); cell SE ~0.79 at 4 000 pooled; sequential ruler
  `C:/ares/tmp/coplan10/sequential_calibration.json` type-I 0.0489±0.0010, power 0.937 at p=0.52 (statement only, not
  used post-hoc).
- Confirm no JVM cell/generation is running (kill/avoid overlap; one cell at a time). No owner question: L769 governs;
  all work uses the existing self-play bundle and pack; nothing edits `main` or the served player.

## 5. Stage 1 - the locked `bluePairs` Java design (0:15-1:30)

### 5.1 New flags and exact semantics (default OFF, byte-identical deployed config)

In `OnePlySearch.java` add instance fields (read from `System.getProperty` in the constructor, like `pairs`):
1. `ares.agent.search.bluePairs` (boolean, default `false`): enable the direct blue second-action pair scorer on the
   treated seat only.
2. `ares.agent.search.bluePairsTop` (int, default 2, allowed **2..4**): how many top single-scored non-stop blue
   candidates are considered as first/second pair actions.
3. `ares.agent.search.bluePairsProbe` (boolean, default `false`): preflight-only treated-seat counters comparing the
   pair winner with the single-ply winner (the existing `[BLUE-PAIRS]` counters stay always-on when `bluePairs=true`).

**Exact scoring rule (mirrors the deployed `BUILD_CARD` pair block at lines 2460-2484 and `applyPairScores`/
`scorePair` at 3741-3796):**
- Run only when `bluePairs && treatedSeat(player) && rankThis && decision.type() == DecisionType.PERFORM_BLUE_ACTION`
  (i.e. after single-ply `scores[]` and `bestOfStop` are computed, after `scoreBatch`, before `bestCard`/winner and the
  policy gate). Only **non-STOP** candidates with finite single scores enter `topPairSlots(options, scores, stopId,
  bluePairsTop)`; the STOP score is never changed. For a menu with one non-stop card + STOP, the diagonal check (below)
  still allows "same card twice" when an extra activation makes the card legal again.
- For each first slot `a` (id `firstId`): make one copy of the current game and `applyOn(copy, me, firstId,
  PERFORM_BLUE_ACTION, seed)`. Apply `a` once and reuse that after-first copy for all second candidates `b` (fresh
  `new MarsGame(afterFirst)` per `b`).
- **Legality of the second action:** after `a`, require `!copy.gameEndCondition()`,
  `copy.getStateType() == StateType.PERFORM_BLUE_ACTION`, `copy.getCurrentPhase() == game.getCurrentPhase()`, and
  `secondId` appears in `blueActionDecisions.available(copy, me)` (the existing `BlueActionDecisions.available`
  checks activated-once/twice, extra-activation left, power-infrastructure heat and `BlueInputDecisions.canActivate`).
  If any check fails (or the state changes/ends), no pair is scored for that `(a,b)` and the single-ply score stands.
  Inject `BlueActionDecisions` into the `OnePlySearch` constructor (it is a Spring `@Service` with no dependency on
  `OnePlySearch`; update the constructor call in `SearchConfigLivenessTest.base` too).
- **Second action:** `applyOn(secondCopy, me2, secondId, PERFORM_BLUE_ACTION, seed)` then
  `valueAt(secondCopy, me2, observationBuilder.build(secondCopy, me2))`; pair score
  `Math.round(v * 1000f)` (same units as `score()`/`scorePair`). Update `scores[top[a]]` only upward:
  `if (pairScore > scores[top[a]]) scores[top[a]] = pairScore;` (exactly `applyPairScores`' max rule). Second slots
  iterate over the filled `top[]` slots including the diagonal (`b == a`) only when `firstId` is still in the
  after-first menu (extra activation); distinct ordered pairs are both directions (a→b and b→a).
- **Hidden-information / draw safety:** wrap each pair application with `MarsGame.resetDealMark()` /
  `MarsGame.dealMark()`. If either application draws from the unknown deck (`dealMark() > 0`), discard that pair and
  fall back to the single score; increment `bluePairsDrawFallbacks`. This avoids peeking at the actual deck order and
  avoids a mismatch with the single-ply draw-sensitive determinization path. Any `RuntimeException` or non-finite
  `valueAt` likewise discards the pair, increments `bluePairsFailFallbacks`, and leaves the single score.
- **Counters / printing:** `[SEARCH] blue pairs top=N (treated seat only; other seat single-ply)` at startup when
  enabled; in `report()` print
  `[BLUE-PAIRS] top=N treatedMenus=... otherMenus=... pairMenus=... calls=... legalPairs=... drawFallbacks=...
  failFallbacks=... changed=...` (menus = blue menus seen by the block; pairMenus = menus where >=1 legal non-draw pair
  was scored; calls = pair evaluations attempted; changed = overall winner changed vs single-ply) and, when
  `bluePairsProbe=true`, `[BLUE-PAIRS-PROBE] top=N menus=... pairMenus=... calls=... changed=...
  drawFallbacks=...`. `otherMenus` counts menus seen on the non-treated seat and must be 0 in the one-seat cell.
- **What it does NOT do:** no `processSimulation`/`processRound`/`roundScore`, no `Determinizer`, no policy
  continuation, no change to `BUILD_CARD` pairs, no change to STOP, no new model/brick/layout, no card properties or
  hand rules; only two `applyOn` applications and the existing learned `V` (`valueAt`, symmetric as configured).

### 5.2 Loud startup checks (METHOD 4; every new flag must fail, never silently no-op)

Parse all three early, before the `ares.agent.search=off` early return (same pattern as `corpPlayout` lines 631-650
and `pairsTop` 655-695). Throw `IllegalStateException` naming the flag when:
- `bluePairs=true` with `ares.agent.search` != `oneply` (flag would never run);
- `bluePairs=true` without a seat gate (`ares.agent.search.treatPolicy` or `ares.agent.search.seat` non-empty) — this
  is a one-seat treatment; a global blue-pair flag would treat both seats and make a mirror cell a symmetric no-op
  (same rule as `pairsTop!=2`); the `treatPolicy` path must still match `ares.agent.models` or `models2` (existing
  check lines 721-727);
- `bluePairs=true` with `PERFORM_BLUE_ACTION` not in `ares.agent.search.types`;
- `bluePairs=true` with `ares.agent.search.rank=false` or `fullTypes` containing `PERFORM_BLUE_ACTION` (the block is
  inside `rankThis`, so it would be skipped);
- `bluePairs=true` with `tree` containing `PERFORM_BLUE_ACTION` (tree returns before the rank/pairs block), with
  `playout` or `playoutExtra` containing `PERFORM_BLUE_ACTION` (score uses `roundScore`; pair uses `valueAt` — scale
  mismatch), with `horizon>0` where `horizonTypes` is empty or contains `PERFORM_BLUE_ACTION` (same mismatch), with
  `shuffle=true`, or with `policyChoice` containing `PERFORM_BLUE_ACTION` (final pick would revert to policy);
- `bluePairsTop` set while `bluePairs=false`, not an integer, or outside `2..4`;
- `bluePairsProbe=true` while `bluePairs=false` (probe would print nothing).
When `bluePairs=false` and none of the auxiliary flags are set, behavior is bit-identical to today.

### 5.3 Tests (`src/test/java/com/terraforming/ares/services/agent/SearchConfigLivenessTest.java`)

- Add `ares.agent.search.bluePairs`, `bluePairsTop`, `bluePairsProbe` to the `TOUCHED` property-restoration list
  (Java system properties only).
- Tests (Spring context, same `base(...)` helper as the existing pairs/tree tests): `bluePairs=true` with search=off
  refused; without seat gate refused; without `PERFORM_BLUE_ACTION` in types refused; with rank=false / fullTypes
  containing blue / tree=PERFORM_BLUE_ACTION / playout or playoutExtra blue / horizon (empty or blue) / shuffle=true /
  policyChoice blue all refused with the flag named; `bluePairsTop`/`Probe` without `bluePairs=true` refused;
  `bluePairsTop` 1 and 5 and non-int refused; valid treated config accepted and prints `[SEARCH] blue pairs top=2`;
  `bluePairs=false` default does not print/change behaviour. Add a small pure-helper test if the implementer extracts
  candidate-legality/pair-slot selection, otherwise the 20-game preflight below is the mandatory functional liveness
  proof before any cell.
- Compile/test: `mvn -s .mvn/settings.xml -Dtest=SearchConfigLivenessTest test` (fallback `mvn test` if the local
  `~/.m2/settings.xml` is already the right repository; JDK 21).

## 6. Stage 2 - locked 20-game same-seed preflight (1:30-1:45, **no cell**)

Question: is the flag live on one seat, does it change choices on pair-opportunity menus, and is it <=2.5x the baseline
wall time? Use **the same seed 31000** for baseline and treated (cost comparison, not a strength comparison), 4
threads, 20 games, 20 games/chunk, cap 8 rows/type/game; raw corpora ~20 games each (~<100 MB) under
`C:/ares/spl/coplan13_bluepairs_{base,treat}` and deleted after the preflight (no pack created).

Baseline:
```
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan13_bluepairs_base --games 20 --games-per-chunk 20 \
  --matchups AGENT:AGENT_V2:1 --threads 4 --max-rows-per-game-type 8 \
  --bundle C:/ares/bundles/zero_world --seed 31000
```
Treated (model override is required because the copied RUN.json still names `zero_world` paths; same as L777/L780):
```
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan13_bluepairs_treat --games 20 --games-per-chunk 20 \
  --matchups AGENT:AGENT_V2:1 --threads 4 --max-rows-per-game-type 8 \
  --bundle C:/ares/bundles/zero_world --seed 31000 \
  --set ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy \
  --set ares.agent.search.treatPolicy=C:/ares/bundles/zero_world_treat/models/policy \
  --set ares.agent.search.bluePairs=true \
  --set ares.agent.search.bluePairsTop=2 \
  --set ares.agent.search.bluePairsProbe=true
```
Required log lines/checks (missing line or zero counters = VOID/time-box, not a null):
- `[CONFIG] ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy`, `treatPolicy=...`, `bluePairs=true`,
  `bluePairsTop=2`, `bluePairsProbe=true`; `[SEARCH] blue pairs top=2 (treated seat only; other seat single-ply)`;
- `[BLUE-PAIRS]` with `treatedMenus>0`, `otherMenus=0`, `pairMenus>0`, `calls>0`, `changed>0` (and
  `[BLUE-PAIRS-PROBE]` with `menus>0`, `pairMenus>0`, `changed>0`); 0 failed games; wall time <=2.5x the baseline
  wall time, hard timeout 180 s. Record both wall times, ratio, counters and `[SEARCH]`/`[CONFIG]` lines in
  `C:/ares/tmp/coplan13/bluepairs_preflight.json` + `.log`.
- **Pre-registered preflight rule:** if the treated run does not finish inside 180 s or exceeds 2.5x baseline, record
  **BLUE DIRECT PAIR SCORER CLOSED BY COST** (not a strength null), end the plan's primary path, no cell; do not shrink
  K or retry a smaller budget without a new signed design. If treated pair-opportunity menus are 0 (no pair seen),
  that is VOID, not a null: retry once with seed 31001 inside the same time-box; if still 0, record NO PAIR
  OPPORTUNITY on this distribution (no cell). If pair menus and calls >0 but `changed=0` across both seeds, record
  NO-OP ON PREFLIGHT (the scorer would not change play; no cell). Only a clean liveness+cost pass licenses the cell.

## 7. Stage 3 - the locked one-seat 4 000-game pooled swap cell (1:45-2:30)

Command (uses the existing generalized `ml/treatment_cell.py`; the copy is verified byte-identical and declared
`design.treatment=True`; no `--gate-off` anywhere on the candidate):
```
py -3 ml/treatment_cell.py --bundle C:/ares/bundles/zero_world --name bluepairs --games 2000 \
  --seed 31101 --out C:/ares/tmp/coplan13/bluepairs_cell \
  --flag ares.agent.search.bluePairs=true --flag ares.agent.search.bluePairsTop=2 \
  --question "does the direct blue second-action pair scorer pay on one seat?"
```
Expected wall ~26 min (pairs_top3 cell log: 753 s per 2 000-game direction at concurrency 12; one cell at a time, no
generation during the cell). Required checks in the cell log: `[TREAT] models byte-identical ... sha256
2f4deb81...`; `[GATE] DECLARED treatment cell ...`; `[CONFIG]` with `treatPolicy` and `bluePairs=true`/`top=2` on the
treated side; `[BLUE-PAIRS] treatedMenus>0 otherMenus=0 pairMenus>0 calls>0 changed>0`; 0 failed games; swap guard prints
both directions and pooled with direction gap <=5. Missing/zero counters, failed games, `otherMenus>0` or guard failure
= VOID (fix/rerun identical config), never a null.

**Pre-registered verdict rule (same as rounds 9-11; 4 000 pooled = 2 000/direction, SE ~0.79):**
- **PASS:** pooled >= **52.0 %** and 95 % CI low **> 50.0 %**.
- **NULL:** pooled < **51.5 %** closes this variant (direct blue second-action pair scorer, K=2, top-K from the current
  menu, single un-determinized two-apply V afterstate, no policy continuation) on `zero_world`. Not "all blue
  sequencing is dead" (METHOD 12).
- **Band 51.5-52.0 %:** repeat a fresh seed 31102 with the same command/out `C:/ares/tmp/coplan13/bluepairs_cell2`
  (4 000 pooled), adopt only if the combined 8 000-game pooled >= 52.0 % with CI low > 50.0 %; otherwise NULL. No
  rerun of a lucky seed, no single-seed accept.

**If PASS (Stage 4, 2:30-4:00 soft, only after PASS):**
1. Fresh-seed confirmation with seed **31110** (2 000/direction, same command, out `bluepairs_confirm`): must also
   reach pooled >= 52.0 % with CI low > 50.0 % before any strength claim; otherwise the result is a band/not confirmed.
2. Anchors (fixed rulers only; never training data, L769):
   - NETWORK 4 000, same seed 18101 as L762, with the treated player's seat gated by `treatPolicy` on its own policy
     path:
     `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --games 4000 --seed 18101 --out C:/ares/tmp/coplan13/net_bluepairs.json --set ares.agent.search.bluePairs=true --set ares.agent.search.bluePairsTop=2 --set ares.agent.search.treatPolicy=C:/ares/bundles/zero_world/models/policy`
     (baseline 58.6 % [57.1,60.1]); report only, no deploy gate invoked.
   - Champion-brick anchor at 2 000 games/direction swap vs `champion_nosell_l5` using the L765 design (baseline
     43.24 % [42.16,44.33]): create a small ~54 MB copy bundle `C:/ares/bundles/zero_world_bluepairs` (models
     byte-identical to `zero_world`, RUN.json flags add `bluePairs=true`, `bluePairsTop=2`, `treatPolicy` on that copy's
     own `models/policy`), `ml/league_run.py --axis bundle --pairs zero_world_bluepairs:champion_nosell_l5 --swap
     --games 2000 --seed 31111 --members ...` with the declared ruler-side `--gate-off` only as L765 requires (the
     champion control cannot pass the strict gate); no `--gate-off` on the treatment cell. Record forward/reverse and
     pooled; no main/served edit and no deployment in this plan.

## 8. If the primary closes - RULE ZERO hand-over (never "closed, therefore done")

1. **Stage 4a (cheapest; ranked #2 above): per-type dedicated critic offline pre-screen on `cycle8`** (1-2 h GPU,
   zero generation, zero Java; scripts reuse `weight_probe.py`/`set_probe.py` split/bootstrap machinery; `--types` in
   `train_value.py` exists): compare generalist M0 (all 2 619 207 kept rows, 1014 masked cols, 512x256, 4 epochs) vs
   specialist on `PERFORM_BLUE_ACTION` (271 793 kept rows) and `BUILD_CARD` (283 311 kept rows) on the **same files'
   held-out menu rows** (game-disjoint split, max99 train-only, target clip(margin/20,-3,3), same epochs/seed), plus a
   capacity-matched wider generalist control and M_perm/permuted-label control. Pre-registered GO only if the
   specialist beats the generalist on its own held-out rows on **both** R2 >= +0.005 and AUC >= +0.002, 200-resample
   game-clustered CI low >0 both, both game halves positive both, and beats the capacity control on both; a GO
   licenses only a separate signed one-brick member/gate/4k cell design, not a build. NO-GO closes per-type dedicated
   critics for these menus on `cycle8` (METHOD 12) and moves to Stage 4b. Prior **low** (reasons in §3 row 2).
2. **Stage 4b (only with a fresh signed pilot + separate corpus decision): stateful online recurrence trained
   game-interleaved with truncated BPTT per game** on a new uncapped self-play corpus (4 000 games, seed 26001,
   `--max-rows-per-game-type 0`, ~50 GB raw deleted at pack, ~35-40 min generation at ~1.8 games/s; `seq4k` statistics
   from L776: ~671.6 rows/game, 12.7 MB/game raw). Pilot must beat masked M0, capacity-matched M0_cap and a
   cross-game shuffled-history control on held-out R2 >= +0.005 & AUC >= +0.002 with clustered CI low >0 both and both
   halves positive; GO licenses only a separate multi-day Java stateful model/search design (hidden-state forking
   across candidates/determinizations/afterstates), not a build. Prior **low** given L771/L776; do not spend the
   corpus before a cheaper history signal exists.
3. **If both close:** name a constraint change (a new label/data source requires the owner, who declined the
   champion/teacher option in L769; a new architecture needs its own measured deficit; the ruler is built and is not a
   strength lever). Never "nothing left": the next plan is a fresh co-planner/critic round.

## 9. Stop rules, disk, and no-silent-no-op table (METHOD 4)

- **Stop rules:** one cell at a time; no generation during a cell (only the two 20-game preflight smokes; never
  overlapping a cell); preflight fails cost >2.5x or 180 s timeout -> close this design BY COST, no cell; preflight
  zero pair opportunity -> VOID/retry once within time-box; preflight changed=0 on both seeds -> NO-OP, no cell; cell
  PASS/NULL/band exactly as §7; no single-seed accept; direction gap >5 refused by swap guard; VOID != NO-GO; no
  `--gate-off` on the treatment cell (treatment design + byte-identical copy hash is the gate proof; only the L765
  champion-ruler anchor uses the declared ruler-side gate-off); no post-hoc sequential use; no K/top/seed tuning after
  seeing validation; no rerun of a lucky seed; no main/served edit; no ledger edits by the co-planner (implementer
  appends rows after each verdict).
- **Disk/retention:** `cycle8` read-only; no new pack/corpus/mix (the two 20-game preflight raw dirs ~<100 MB are
  deleted after preflight; no pack is made); no deletion of models/bundles; only JSON/logs under
  `C:/ares/tmp/coplan13/` (<10 MB); C: stays ~187.7 GiB free; no D: writes; if PASS only, the anchor copy bundle is
  ~54 MB on C:.
- **What is NOT done:** no generation/training/new corpus/pack; no stateful recurrence corpus; no per-type critic
  pilot unless Stage 4a; no new Java model/layout/bundle change; no change to `zero_world`, the served player or
  `main`; no champion/NETWORK games/data/teacher/opponent (L769); no external-opponent corpus; no hand-written card
  properties/mechanics/tags/prices/decision rules (the pair scorer only applies legal blue actions and reads the
  existing learned V; legality is the existing `BlueActionDecisions.available` + engine `applyOn`); no recycling of
  closed levers (own-play/PS-0 worlds/contested-economy/policy lap/target-clip/score-breakdown/row weighting/hand
  unmask/history delta/sequence K=16/candidate token/set encoder/width-capacity-ensemble/determinize-playout
  flags/pairsTop-3/blue tree/corpPlayout/junkMargin/mulligan/card rotation/sell/donor bricks); no `--gate-off` hiding;
  no old-vs-new champion comparison; no model/bundle deletion; no post-hoc sequential analysis.

| path / check | loud check / test |
|---|---|
| `OnePlySearch.java` new flags | `bluePairs`/`bluePairsTop`/`bluePairsProbe` parse early before search=off return; `bluePairs` refused without oneply, without a seat gate (`treatPolicy`/`search.seat`), without `PERFORM_BLUE_ACTION` in types, with rank=false, with fullTypes containing blue, with tree/playout/playoutExtra/horizon/shuffle/policyChoice applying to blue; auxiliary flags without `bluePairs` refused; top outside 2..4/non-int refused; default OFF bit-identical; startup prints `[SEARCH] blue pairs top=... (treated seat only ...)` |
| pair scorer semantics/counters | treated-seat only (`treatedMenus`/`otherMenus`; `otherMenus` must be 0 in cell), STOP never overwritten, scores only raised via max, legal second action checked by `BlueActionDecisions.available` + same phase/state/not-ended, draw (`resetDealMark`/`dealMark>0`) and exception/NaN fall back to the single score and increment `drawFallbacks`/`failFallbacks`, `pairMenus>0` required; report prints `[BLUE-PAIRS]` and `[BLUE-PAIRS-PROBE]`; missing/zero line -> VOID |
| `SearchConfigLivenessTest` | new properties in `TOUCHED`; tests for every refusal above + accepted config + default OFF; `mvn -s .mvn/settings.xml -Dtest=SearchConfigLivenessTest test` passes |
| 20-game preflight | `/CONFIG/` model override + treatPolicy + bluePairs/top/probe; `/BLUE-PAIRS/` treatedMenus>0 otherMenus=0 pairMenus>0 calls>0 changed>0; `/BLUE-PAIRS-PROBE/` changed>0; 0 failed; same seed 31000; wall <=2.5x baseline and <180 s hard timeout; JSON/log written; missing line/zero -> VOID, cost fail -> cost closure |
| treatment cell | `ml/treatment_cell.py` `ensure_copy` byte-identical sha256; `design.treatment=True`; `[CONFIG]` treated path + bluePairs; `[BLUE-PAIRS] otherMenus=0 changed>0`; swap guard prints both directions/pooled gap <=5; 0 failed; verdict.json PASS/NULL/band; no `--gate-off` on candidate; no stale output reuse (fresh out dir per seed) |
| anchors (if PASS) | fresh-seed 31110 cell before anchors; NETWORK 4k seed 18101 with treatPolicy gate vs 58.6 baseline; champion 4k/direction L765 design vs 43.24 baseline; declared ruler-side gate-off only; no main/served edit |
| owner/disk/record | self-play `zero_world` only; zero generation/training/corpus/pack; no D: writes; no model/bundle deletion; co-planner writes only this file; implementer appends ledger rows after verdict |

## The one number

**52.0 %** — the one-seat 4 000-game pooled swap must read >= 52.0 % with 95 % CI low > 50.0 % (NULL < 51.5 %) for the
direct blue second-action pair scorer (`bluePairs=true`, K=2) to pass, only after a 20-game same-seed preflight proves
it is live on the treated seat (`treatedMenus>0`, `pairMenus>0`, `changed>0`, `otherMenus=0`) and within 2.5x baseline
cost; a NO-GO closes only this variant and hands to the per-type critic pre-screen, then the stateful recurrence
pilot.
