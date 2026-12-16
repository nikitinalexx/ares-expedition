# COPLAN round 11 - the zero lineage: close the blue line tree by cost, then a weighted value member and (if it closes) the action-token architecture pilot (16/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` L761-779 (especially L769, L771-776, L777-779),
`docs/COPLAN_round10.md`, `docs/reviews/critic_coplan_round10.md`, `docs/COPLAN_round9.md`,
`docs/reviews/critic_coplan_round9.md`, `docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`, and the code/instruments:
`OnePlySearch.java` (`treeTurnChoice`, `rootSeeds`, `leafValue`, `projectToNextDecision`, `treeProbe`, startup checks),
`TreeDriver.java`, `ObservationBuilder.java`, `ml/sequential.py`, `ml/treatment_cell.py`, `ml/train_value.py`,
`ml/history_probe.py`, `ml/sequence_probe.py`, `ml/arch_probe.py`. Read-only checks: `C:/ares/pack/cycle8/manifest.json`
(36 000 games; `PERFORM_BLUE_ACTION` 288 000 rows / 852 151 candidate rows, mean 2.96, max 15; rows at the per-type cap of
8/game, so a lower bound), `C:/ares/tmp/coplan10/blue_treat.log` (startup lines and killed preflight),
`C:/ares/tmp/coplan10/blue_base.log`, `zero_world/RUN.json` and the three value slots' `train_metrics.json`
(`value_1` cycle7 36k, `value_2` cycle8 36k, `value_3` world_c8 54k), and the live packs `cycle8`, `world_ps0`,
`seed_zero` + small rulers. No code, ledger, cell or generation was written or started by the co-planner; this file is the
only write. C: ~188 GiB free per the stated state; no D: writes.

## 1. State read and the two facts that decide the plan

1. **Real best and rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (mean
   100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (8 000 pooled, gap 6.76,
   L765). Search is the carrier: as-is 58.6, search=off 15.8, sell=true 0.8 (L762). Served champion 65.3-66.6.
2. **Owner's constraint (L769), unchanged.** Self-play only; develop as if no stronger teacher exists; champion/NETWORK
   only fixed external rulers/diagnostic partners; no champion games/models as teacher/opponent corpus; no external-opponent
   corpora; no hand-written rules in the deployed player; old-vs-new comparison parked; no push to main; never delete
   models/bundles; keep a pack only while a brick of the current best trio/seed was trained on it (live packs `cycle8`,
   `world_ps0`, `seed_zero` + small rulers).
3. **Blue-action depth-2 line tree: the cheap-budget re-pilot is not both affordable and informative.**
   - Cost code read (`OnePlySearch.treeTurnChoice` lines 1576-1736): before any iteration, `rootSeeds` loops over **every**
     candidate of the root menu and runs `applyOn` + `leafValue` -> `projectToNextDecision` (a policy simulation to the next
     decision/phase change) for each, independently of `iterations` and `breadth`; each of the `iterations` lines then
     copies/determinizes the game, runs `processSimulation` through `depth` decisions of our seat, and runs another
     `projectToNextDecision`. `TreeDriver` keeps the root's top `breadth` candidates by policy prior and consults
     `chooseIndex` for our next decision of **any** type (`rootType` pins only the root; `tree.round` defaults false, so a
     depth-2 child can be `STANDARD_ACTION`/`BUILD_CARD`/`PICK_PHASE`, not only a second blue action); STOP survives only
     if it is in the prior top-`breadth`.
   - Measured cost at 24/3/2: 20-game treated preflight did not finish in 900 s against a 23.5 s baseline (>38x, killed;
     L777). The old L531 5 k-game cell (2 948 s vs ~1 300 s, ~2.3x) is **VOID by symmetric treatment** (L590) and predates
     the repaired/root-seeded tree; it is not cost evidence for the current code.
   - **Why depth=2/breadth=2/iterations=4 is not a meaningful test.** A 2x2 tree has at most four leaves, and 4 iterations
     visit each leaf at most once, each under its own determinization seed `baseSeed + i` (the root seeds share one seed,
     the lines do not): the leaves are compared across different worlds, one sample per leaf, with `breadth=2` pruning
     STOP and every third blue action by the weak policy prior (15.8 % raw policy, L762). A NULL at 4 iterations would
     close only a single-world, 4-line, prior-pruned variant, not the blue sequencing/extra-activation mechanism; a PASS
     would be one-world noise. Even if its cost passed, it should not be celled.
   - **No budget is both affordable and informative on this implementation.** From >38x at 24 lines, cutting to 4 lines
     saves at most ~6x on line cost while `rootSeeds` (mean 2.96 candidates, each a projection) remains; the same work
     plus the menu frequency (at least 8 blue-action rows/game at the cap) puts even 4/2/2 well above the 2.5x cap
     (conservative lower bound ~6-8x; a 2-game smoke will measure it). An informative blue line tree needs at least ~8-12
     lines over shared worlds, `breadth >= 2` with the child restricted to `PERFORM_BLUE_ACTION`, and seed projections
     limited to the kept root candidates - a new design, not the re-pilot named in L779.
   - **Therefore Stage 1 is a bounded cost-only smoke that closes the blue line tree by cost (not a strength null) unless
     a new design with iterations >= 8 and blue-only children passes a <= 2.5x preflight.** No cell is run at 4/2/2.
4. **Every other measured lever is closed or null (L761-778).** Own-play ladder +1.4 closed; PS-0 world paid (+3.65) then
   world2 regressed -8.24 vs zero_world and world4 +1.2 below bar; different-profile world3 -2.8 vs world2; contested-
   economy clean seat-0 49.64; champion-brick donors value 47.89 / policy 50.65 / phase 50.85 over 16 k; policy lap 49.81;
   junkMargin 50.0; mulligan noise; card rotation dead; target-clip +0.6; `determinizeSamples=4` 58.64;
   `playoutExtra=STANDARD_ACTION` 58.43; DRAFT playout invalid; `corpPlayout` 48.45; search-off policy-only value corpus
   null at 18k (47.94) and 36k (49.29); history-delta and sequence-of-snapshots GRU NO-GO (L771/L776); blue tree VOID by
   cost (L777); `pairsTop=3` 50.51 (L778). The sequential ruler is built and calibrated (L779) but is a ruler, not a
   strength lever.
5. **What is genuinely new, cheap and player-side.**
   - **Row-distribution weighting in value training.** L38 measured that the busiest decile of rounds holds 26 % of rows
     (decision-rich rounds over-weighted ~2.6x in the tail) and concluded "per-round normalisation of the target/loss is
     justified" - never tested. L63 showed row distribution *does* move play: all rows vs the 16-row cap on the same games
     changed play by 5 points (cap better). Cycle8 has cap 8 per type per game (78.5 rows/game average) but still unequal
     rows per game/round. Per-game and per-round equal weighting is a new, measured-defect mechanism using an existing
     pack, an existing trainer recipe, and a one-brick bundle; it reaches a direct play verdict in ~1-1.5 h after a 30-min
     offline pilot. Offline R2/AUC is only a screen (L172/L668 warn it is not play strength); the screen is followed by a
     pre-registered one-brick cell, not a claim.
   - **Action-token / menu-conditioned value representation.** Every corpus row stores the candidate feature vectors of
     the menu and the chosen index; the deployed search ranks candidates by a state-only value V(s') and the observation
     carries green/red table cards only through aggregates. A new pilot on existing `cycle8` asks whether the chosen
     action's candidate token adds held-out information about the final margin beyond the 1014-column snapshot, with
     capacity and permutation controls. It is offline, zero generation, zero Java; GO licenses only a next pre-screen, not
     a build. This is the named architecture/representation line from L779, kept as Stage 3 (named next strength attempt if
     Stage 2 closes).
6. **Honest prior.** Neither Stage 2 nor Stage 3 is a likely +7-point jump; both are small/medium bets made because the
   record's larger levers are closed and the owner's rules exclude the teacher/data escape. Stage 2 has a measured
   motivating defect and a direct play readout; Stage 3 tests a real representational gap before any Java spend. If both
   close, Stage 4 names the next pilot (structured card/hand-token encoder) rather than stopping.

## 2. Recommendation

**Primary strength spend (after a 35-minute cost closure): Test a new value member trained with per-game/per-round
equal-weighted loss on the existing `cycle8` pack, offline pilot first, then a one-brick swap cell against `zero_world`.
If that closes, run the new action-token/menu-conditioned offline pilot (Stage 3); no Java build without its GO and a
decision-level pre-screen. The blue line tree is closed by cost in Stage 1 unless a new cheaper design clears 2.5x.**

Ordered and clocked (one cell at a time, no generation during a cell; the 2-5 game smokes are tiny generation/smoke runs,
not cells, never overlapping a cell):

| clock | stage | output / decision |
|---|---|---|
| 0:00-0:15 | Stage 0 read-only preflight: disk audit, hashes, live packs, baselines, no cell running | clean state, free GiB, hashes |
| 0:15-0:50 | **Stage 1 blue-tree cost closure**: 2-game baseline vs 2-game treated at depth=2 breadth=2 iterations=4 (treeProbe, model-path override), hard timeout 120 s; if not <=2.5x or missing lines -> close blue line tree by cost, no cell; even a pass does not license a 4-iteration cell (needs a new design with iterations >= 8, blue-only child, kept-candidate seeds and <=2.5x preflight) | blue line tree closed by cost (recorded, not a null) or a named new design |
| 0:50-1:20 | **Stage 2a `ml/weight_probe.py`** on `cycle8`: M0 vs M_game vs M_round vs M_perm (existing rows, split by game, same recipe) | GO / NO-GO on row weighting (offline screen) |
| 1:20-2:45 | **Stage 2b (only if GO)**: train `v_w` with winning weighting on `cycle8`; bundle `zero_weight` (value_2 <- v_w, cycle 9, 3 distinct corpora); authoritative gate; one-brick 4k swap vs `zero_world` (seed 31101, 2 000 games/direction) | PASS / band / NULL on a direct play readout |
| 2:45-4:00+ | **Stage 3 (if Stage 2 NO-GO or NULL)**: new `ml/action_token_probe.py` on `cycle8` (BUILD_CARD primary, PERFORM_BLUE_ACTION replication; M_act / M0 / M0_cap / Mperm; ~2-4 h offline) | GO to a decision-level pre-screen, or NO-GO; no Java build |
| after | record rows; if PASS confirm fresh seed + NETWORK/champion anchors; if both close hand to Stage 4 named pilot | signed verdict, queue not empty |

If Stage 2 PASSES, skip Stage 3: confirm on a fresh seed, measure the two anchors, and hand the confirmed weighting to the
next plan.

## 3. Ranked alternatives (evidence vs speculation, cost, verdict rule)

| # | spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Stage 2: per-game/per-round equal-weighted value member + one-brick cell** | L38 measured decision-rich rounds over-weighted ~2.6x and called per-round normalisation justified; L63 showed row distribution moves play by 5 points on the same games. Cycle8 is an existing pack; no new data, no layout/Java change, no pack. One-brick membership keeps the two known-good members and replaces `value_2` (same corpus `cycle8`, same 36k volume, 3 distinct corpora preserved). Offline R2/AUC is only a screen; the cell is the verdict. | ~30-45 min GPU offline pilot; if GO ~10-15 min train + 5 min bundle/gate + 35-60 min cell (2.5-3 h total with Stage 0/1). 0 new corpora; small run/logs only. | **PRIMARY.** Offline GO: `M_game` or `M_round` vs `M0` held-out R2 >= +0.005 and AUC >= +0.002, game-clustered 95 % CI low > 0 both, both game halves positive both metrics, `M_perm` <= +0.002 both. Cell: PASS pooled >=52.0 % & CI low >50.0; NULL <51.5 closes this weighting variant; band 51.5-52.0 fresh-seed repeat, adopt only combined 8k >=52.0 & CI low >50.0. |
| **2** | **Stage 3 (named next if Stage 2 closes): candidate-token action-conditioned value pilot** | Search ranks by state-only V(s'); candidate feature vectors are logged for every menu and the chosen action. No ledger row tests whether an action-conditioned representation (state + chosen candidate token) adds held-out outcome information on zero-lineage data. Offline, zero generation; capacity + permutation controls; GO is only a pre-screen licence. | ~2-4 h offline: script ~1-1.5 h + GPU runs ~30-60 min; 0 new data/disk beyond JSON/logs. If GO: later separate signed Java/harness design + cell (not built here). | **Stage 3 only if Stage 2 closes.** GO: BUILD_CARD `M_act-M0` R2 >= +0.005 & AUC >= +0.002, clustered CI low >0 both, both halves positive, `M_perm-M0` <= +0.002 both, `M_act` beats `M0_cap` on both metrics; PERFORM_BLUE_ACTION reported and must not contradict (R2 and AUC gains > 0). Else NO-GO falsifies chosen-action token augmentation on `cycle8`; no Java build. |
| **3** | **Structured hand/card-token set encoder pilot (later architecture line)** | The masked snapshot hides hand identity; raw unmask-alone was CLOSED as a strength lever (L309) and the card objective axis closed (L614), but a structured permutation-invariant card-token/set encoder with shared per-card embeddings is a different mechanism, not raw unmask. Must beat both masked M0 and raw-unmask control and a shuffled-card control on existing `cycle8`; GO only licenses a Java model-format design. | ~2-4 h offline pilot; 0 new data; Java multi-day only if GO (separate sign). | **Not this 4 h; named backup if Stage 3 NO-GO.** Requires M_set - M0 R2 >= +0.005 & AUC >= +0.002 and M_set - M_unmask >= +0.002 both with both halves positive and perm control <= +0.002; a NO-GO closes this encoder on this data, not all card architectures. |
| **4** | **Per-type dedicated value critic (e.g. BUILD_CARD/STANDARD_ACTION) on existing pack** | `valueModel.types` exists; a menu specialist could sharpen the ranking where the search spends decisions. Old record: BLUE_INPUT dedicated critic neutral (L182b), type specialists gave little; priority low. Uses existing pack; one-brick treatment with a new brick or flag. | ~1.5-2.5 h: train specialist (existing `--types`) + bundle/gate + one-seat cell; 0 new data. | **Not chosen now; backup.** Offline specialist must beat generalist on its own held-out menu rows (same-game split) before a cell; one-seat cell same PASS/NULL rule. |
| **5** | **Model soup / weight averaging; adaptive determinization; multi-past-self league; PS-0 world/profile; search-as-teacher; policy lap; hand unmask; 2-column engine feature** | Model soup/aggregation is in the closed mean/median/ensemble-saturation family (L177/L651/L438); adaptive determinization inherits the closed determinization-sample nulls (L170/L194/L598/L768) and determinization variance is not the main error; multi-past-self is already the cycle8 kind (`zero_cycle7` vs `zero_cycle6`, L751 c10 regression, world2 -8.24); world/profile lever closed by its own decay rule; search-as-teacher/Expert Iteration old-line negative (L200) and policy lap null (L763); raw unmask closed (L309), 2-column engine bump closed by algebra and empirical pricing (L701). | — | **Rejected; do not recycle without a new mechanism.** |

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB and classes (expected ~188 GiB; live packs `cycle8`, `world_ps0`,
  `seed_zero` + small rulers). No deletion planned; if any later run refuses space, run the audit FIRST and delete only
  per the retention classes; never delete models/bundles; no D: writes.
- Confirm `C:/ares/bundles/zero_world/RUN.json` (cycle 9; flags: search=oneply, symmetric=true, pairs=true,
  phasePlayout=true, playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117, determinize=true, samples=1, 13 types,
  sell=false; value trio `zero_cycle7/v_c7` 36k, `zero_cycle8/v_c8` 36k, `zero_world/v_world` 54k; policy chain 9) and
  that `zero_world_treat` is byte-identical to `zero_world` (`sha256` printed by `ml/treatment_cell.py`).
- Record baselines in the plan/row: `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4 000 (seed 18101); 43.24 %
  [42.16, 44.33] vs `champion_nosell_l5` 4 000/direction (L765); cell SE 0.79 at 4 000 pooled; sequential ruler
  report `C:/ares/tmp/coplan10/sequential_calibration.json` type-I 0.0489 ± 0.0010, power 0.937 at p=0.52 (statement only,
  not used for a post-hoc sequential claim on these cells).
- Check no cell/JVM is running and no generation overlaps a cell (one cell at a time; kill abandoned JVM by command line).
- No owner question expected: L769 already declined champion/NETWORK as teacher/data; all stages use existing
  `zero_world`/self-play bricks and packs; nothing runs on `main` or edits the served player.

## 5. Stage 1 - blue-action line tree: bounded cost closure (0:15-0:50, **no cell**)

**Question:** does the existing blue-action depth-2 line tree have a budget that is both affordable (<=2.5x baseline) and
mechanistically informative? The code read says no; this stage records a bounded measurement rather than trusting the
projection.

**Why 4/2/2 is only a cost smoke, never a cell:** as in section 1.3 — 4 leaves / 4 lines with one world each, policy-prior
breadth 2 pruning STOP and third actions, arbitrary child type, and rootSeeds projecting every candidate regardless of
budget. A cell at this budget would not test the blue-sequencing mechanism and would mislabel a NO-GO as a mechanism null.

**Smoke (2 games each, 4 threads, seeds fresh e.g. 31000 baseline / 31001 treated):**
- Baseline: 2-game mirror of `zero_world` (`--matchups AGENT:AGENT_V2:1 --games 2 --threads 4 --max-rows-per-game-type 8
  --set ares.agent.sell=false --set ares.selfplay.noSwap=true`), record wall seconds and 0 failed.
- Treated: `zero_world_treat` vs `zero_world` with `--set ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy`
  (required: the copied RUN.json still names zero_world paths), `--set ares.agent.search.treatPolicy=.../zero_world_treat/
  models/policy`, `--set ares.agent.search.tree=PERFORM_BLUE_ACTION`, `tree.turn=true`, `tree.depth=2`, `tree.breadth=2`,
  `tree.iterations=4`, `treeProbe=true`, `sell=false`, `noSwap=true`; hard timeout 120 s.
- Required log checks (else VOID/time-box, not a null): `[CONFIG]` tree/treatPolicy/model paths; `[SEARCH] tree
  [PERFORM_BLUE_ACTION] turn=true depth=2 breadth=2 iterations=4 flatBudget=32`; `[SEARCH] treatments apply to the policy
  under .../zero_world_treat/models/policy only`; `[TREE] ... treated>0, other=0`; `[TREE-PROBE] ... menus>0` with the
  changed count and child decision types printed; 0 failed games. (The startup `treatPolicy` mismatch check and
  `treeProbe` checks are existing from L777; no new code is needed for this smoke.)
- **Pre-registered cost rule:** if the treated 2-game smoke does not finish inside 120 s, or its wall time exceeds 2.5x the
  2-game baseline, record **BLUE ACTION LINE TREE CLOSED BY COST** (not a strength null) and end Stage 1. The record must
  carry the measured ratio, menus, probe and child types.
- **What would reopen it (RULE ZERO #2):** a NEW signed design with depth>=2, breadth>=2, iterations>=8 (shared-world
  lines or a cheaper leaf), child restricted to `PERFORM_BLUE_ACTION` (tested and reported), and rootSeeds computed only
  for the prior-kept root candidates, whose 20-game preflight finishes <=2.5x baseline (baseline 23.5 s at 4 threads) with
  treated-seat tree menus >0, treeProbe changed>0, 0 failed. Even if the 4/2/2 smoke unexpectedly clears 2.5x, **no cell
  runs at 4 iterations**; the only next step would be that new design. Otherwise the blue line tree stays closed by cost.

## 6. Stage 2 - row-distribution weighted value member (primary strength spend, 0:50-2:45)

**Question:** does equalising the contribution of games or (game, round) cells in the value loss - instead of uniform
row weights over a decision-density-skewed corpus (L38) - produce a value member that plays better inside `zero_world`?

### 6.1 New offline pilot `ml/weight_probe.py` (~30-45 min GPU, zero generation)

- Input: existing `C:/ares/pack/cycle8` (read-only): kept rows (~2.62 M), 1014 snapshot columns (same mask: drop the 268
  `cards:in_my_hand_` prefix as every value critic), labels `game/seat/step/round/margin/keep`; split by game 90/10,
  max99 scaling fit on train only, target `clip(margin/20, -3, 3)`, hidden 512x256, Adam 1e-3, wd 1e-3, batch 4096,
  epochs 4, same seed for every arm; 3070 Ti.
- Arms (same rows/split/seed/epochs):
  1. `M0`: uniform row weights (the deployed recipe).
  2. `M_game`: weight `1 / rows_in_game` for each training row, normalised to mean 1 (each game equal total weight).
  3. `M_round`: weight `1 / rows_in_(game, round)` for each training row, normalised to mean 1 (each game-round cell
     equal total weight).
  4. `M_perm`: the `M_round` weight vector permuted across training rows within the split (same weight marginal, pairing
     broken) - capacity/batch-statistics control.
  - Weights are applied as per-example loss weights normalised per batch to mean 1 (so effective learning rate and epoch
    count are unchanged); validation loss/R2/AUC is always unweighted on the same held-out games.
  - Print for every arm: parameter count, rows/games, weight mean/max/min, overall held-out R2/AUC, by game-row-count
    terciles and by round bands, both disjoint halves of held-out games, 200-resample game-clustered bootstrap 95 % CI on
    the paired difference vs M0 (R2 and AUC); write JSON `C:/ares/tmp/coplan11/weight_probe.json` and log.
- **GO (pre-registered):** `M_game` or `M_round` minus `M0`: held-out R2 >= **+0.005** AND AUC >= **+0.002**; clustered
  95 % CI low > 0 for both; both game halves positive for both metrics; `M_perm` minus `M0` <= **+0.002** on both. Else
  **NO-GO**: record the JSON and close the weighting variant for this lineage; proceed to Stage 3. Exit non-zero on
  missing labels/columns, NaN, wrong width, overlapping game split, <10 000 rows, or if `M_perm` weights are identical
  to the real arm.

### 6.2 One-brick bundle, gate, cell (only if GO; ~1-1.5 h)

- Add `--weight-by` to `ml/train_value.py` with choices `off` (default), `game`, `round`; refuse unknown; compute the
  same weights as the pilot; print weight stats; tests: `off` reproduces existing training identical on a fixture, each
  arm weights sum to the row count (mean 1), a weighted fixture changes the loss/weights in the expected direction.
- Train `v_w` on `C:/ares/pack/cycle8` with the winning `--weight-by` and a fresh seed (e.g. 31100), same deployed recipe
  otherwise; record `train_metrics.json`.
- Build `C:/ares/bundles/zero_weight` with `make_bundle.py --flags-from zero_world/RUN.json`, replacing **only
  `value_2`** (the `cycle8` 36k member) with `v_w`, keeping `value_1` (cycle7 36k), `value_3` (world_c8 54k), phase,
  policy, mulligan, flags; declare lineage cycle 9 / policy chain 9; three distinct corpora remain
  (`cycle7`, `cycle8`, `world_c8`) and the slot volume is unchanged (36k vs 36k). Do not edit `zero_world` or the served
  player.
- Authoritative gate: `ml/league_run.py --axis bundle --pairs zero_weight:zero_world --swap --games 2000 --seed 31101
  --out C:/ares/tmp/coplan11/league_weight --members zero_weight=C:/ares/bundles/zero_weight/models,zero_world=C:/ares/
  bundles/zero_world/models` (or the equivalent comparable call first). It must print COMPARABLE with the mask/volume/
  three-distinct-corpora/chain rows; `--gate-off` is never used to hide a candidate; a gate refusal is recorded/fixed, not
  a result.
- **Cell rule (pre-registered, same as rounds 9-10):** 2 000 games/direction = 4 000 pooled, SE 0.79, A/B swap, swap
  guard prints both directions and pooled with direction gap <=5. PASS = pooled >= 52.0 % and 95 % CI low > 50.0 %;
  NULL = pooled < 51.5 % closes this weighting variant; band 51.5-52.0 = repeat fresh seed 31102 (4 000 pooled), adopt
  only if combined 8k pooled >= 52.0 % with CI low > 50.0 %. No rerun of a lucky seed.
- If PASS (or combined band PASS): fresh-seed 4k repeat (seed 31110) must also clear 52.0/CI low >50; then one 4k NETWORK
  arm (baseline 58.6) and one champion-brick anchor (baseline 43.24, `champion_nosell_l5` alignment) on a copy bundle
  carrying the weighting recipe/flag in RUN.json (not a silent edit of `zero_world`). No 16k deploy gate until NETWORK
  >= 65. A NULL closes only this row-weighting variant (game/round equalisation), not every data-distribution idea
  (METHOD 12).

## 7. Stage 3 - candidate-token action-conditioned representation pilot (if Stage 2 closes, 2:45-4:00+ offline)

**Question:** does telling the value model **which candidate action** produced a state add held-out information beyond
the state-only snapshot? This is the "new architecture/representation pilot with its own offline go/no-go" named in L779,
kept concrete and cheap on the existing `cycle8` pack.

**Mechanism and prior.** Every search leaf applies a candidate and evaluates V(s') on a state that no longer names the
action; green/red table cards have no identity bits (only aggregates, owner's rule), while candidate feature vectors
(6-303 columns by type; BUILD_CARD 269 features, 288 000 rows) are logged for every menu with the chosen index. A
state-action token model `Q(s, a_chosen)` may learn that an action's mechanics/identity predicts the game margin beyond
the snapshot. The pilot tests *identifiability and held-out predictive gain*, not counterfactual ranking: cycle8 labels
only the chosen action, so unchosen candidates are an extrapolation; a GO is not a play licence and a NO-GO closes only
this chosen-action token augmentation on this pack.

**New script `ml/action_token_probe.py` (offline, reuse `history_probe.py` loader/split/bootstrap):**
- Input: `C:/ares/pack/cycle8`; primary menu `BUILD_CARD`, replication `PERFORM_BLUE_ACTION`; kept rows; snapshot 1014
  columns (same drop-prefix mask); candidate feature vector of the **chosen** candidate from the pack's `cand.npz`
  arrays (verify keys/shapes/chosen range/keep at runtime; print feature width).
- Arms (same rows/split/seed/epochs; target `clip(margin/20,-3,3)`, max99 train-only, batch 4096, epochs 4):
  1. `M0`: snapshot MLP 1014 -> 512 -> 256 -> 1.
  2. `M0_cap`: wider snapshot-only MLP with first hidden width chosen to match `M_act` parameter count (print exact
     counts; sequence probe showed extra width overfits, report both).
  3. `M_act`: snapshot branch 1014 -> 512 -> 256 (ReLU) + candidate branch f -> 128 -> 64 (ReLU, candidate features
     standardized/clipped train-only) concatenated 256+64 -> 1.
  4. `M_perm`: `M_act` with chosen-candidate feature vectors shuffled across rows within the split (same marginals and
     capacity, pairing broken).
- Readout: held-out R2/AUC overall, both disjoint held-out game halves, 200-resample game-clustered bootstrap 95 % CI on
  the paired differences vs M0/M0_cap; print param counts; write `C:/ares/tmp/coplan11/action_token_probe.json` and log.
  Exit non-zero on missing candidate features/chosen/keep/labels, width mismatch, NaN, split overlap, <10 000 rows, or
  coverage failure.
- **GO (pre-registered):** on BUILD_CARD, `M_act - M0` held-out R2 >= **+0.005** AND AUC >= **+0.002**, clustered CI low
  > 0 for both, both game halves positive for both, `M_perm - M0` <= **+0.002** both, and `M_act` beats `M0_cap` on both
  metrics (R2 > 0 and AUC > 0); PERFORM_BLUE_ACTION reported with `M_act - M0` R2 > 0 and AUC > 0 (if it contradicts on
  both, NO-GO for the general claim and record it). Else **NO-GO**: no Java/engine/layout change.
- **If GO (not a build licence):** next is a separate signed 2 h pre-screen on held-out decisions in the pack: verify the
  candidate-feature distribution of chosen vs unchosen candidates is not out-of-distribution, print the share of candidate
  menus where scoring all candidates with `M_act` changes the argmax vs the chosen candidate/V ranking, and require a
  meaningful divergence before designing a Java `MlpActionValueModel` export + one-seat treatment + preflight + 4k cell
  (critic-signed design first; no silent multi-day build; layout stays 2026-12a unless a new layout is separately
  justified).

## 8. Stage 4 - RULE ZERO hand-over, owner decisions, and what is NOT done

- **Exhausted-queue hand-over.** If Stage 1 closes by cost and Stages 2-3 close NO-GO/NULL, the next named strength
  attempt is **Stage 4a: the structured hand/card-token set-encoder pilot** on existing `cycle8` (2-4 h offline, zero
  generation): a permutation-invariant set/attention encoder over the 268 hand-identity bits and 83 blue-table identities
  with shared per-card embeddings, compared against masked M0, a raw-unmask MLP control (the closed L309 lever), and a
  shuffled-card control; GO requires beating both M0 and the unmask control on held-out R2/AUC with clustered CI low >0,
  both halves positive and permutation control <= +0.002. A GO licenses a Java model-format design, not a build. If that
  pilot also fails, Stage 4b is a fresh co-planner/critic for another representation/constraint change (the untested
  architecture space still includes stateful online recurrence trained game-interleaved, which is not the falsified
  fixed-K=16 sequence-of-snapshots pilot; and a new public feature block requires its own measured deficit first). The
  data-source/teacher option is declined (L769) and is not re-proposed; "closed, therefore done" is not a verdict.
- **What the owner needs to decide:** none expected. No champion/NETWORK games, models or opponents as teacher/data; no
  external-opponent corpora; no hand-written rules in the deployed player; no main push; no served-player edit; no
  deletion of models/bundles. If any future stage wanted a data-source or teacher rule change it would be a new owner
  question, not assumed here.
- **What is NOT done in this plan:** no cell at 4-iteration blue tree; no re-run of the step-24 blue preflight; no new
  corpus/pack generation in Stages 1-3; no layout bump; no sequence-of-snapshots rebuild; no recycling of closed levers
  (own-play cycle, PS-0 world/profile, contested-economy, policy lap, junkMargin/mulligan/card rotation, sell,
  determinize/playout flags, corpPlayout, DRAFT invalid playout, projectBuilds, pairsTop, phase line, target-clip, donor
  bricks, width/ensemble/aggregation); no `--gate-off` to hide a candidate; no single-seed accept; no post-hoc sequential
  analysis (the calibrated `ml/sequential.py` ruler is not a strength lever and is used only prospectively if a future
  multi-arm plan signs its first use); no edits to `zero_world` or the served player; no ledger edits by the co-planner;
  no writes on D:; no deletion of models/bundles/packs.
- **Disk/retention:** Stages 1-2 create no pack or corpus; `v_w` training output and JSON/logs are small; `zero_weight`
  bundle is ~54 MiB; the existing `zero_world_treat` copy (~54 MiB) is already on C:. If later stages create a mix pack,
  it dies the moment its member exists (L521); `py -3 ml/disk_audit.py` runs before any space response; C: stays ~188
  GiB free throughout; no D: writes.

## 9. Pre-registered stop rules, disk, and no-silent-no-op table (METHOD 4)

- **Stop rules:** one cell at a time; no generation during a cell; 4 000 pooled = 2 000 games/direction; PASS >=52.0 %
  and 95 % CI low >50.0 %; NULL <51.5 %; band 51.5-52.0 repeats a fresh seed and adopts only combined 8k >=52.0 % with CI
  low >50.0 %; a VOID/no-op/time-box (missing print, zero treated menus, zero probe changes, failed games, cost over cap,
  startup refusal) is fixed or time-boxed and is never recorded as a strength null; direction gap >5 refused by the swap
  guard; `--gate-off` never used to hide a candidate (the only legitimate gate-off is the declared champion-ruler anchor,
  not this plan); no push to main; no served-player change; no ledger edits by the co-planner.
- **New-property restoration:** any new `train_value.py` property (`--weight-by`) and new script flags are added to the
  relevant `TOUCHED` property-restoration/test lists and default OFF matches existing behavior; the offline probes do not
  touch production properties.

| path / flag | loud check / test |
|---|---|
| Stage 1 blue smoke (existing flags) | `[CONFIG]` shows tree/treatPolicy and `ares.agent.models=.../zero_world_treat/models/policy`; non-matching `treatPolicy` refuses (existing L777 check); `[SEARCH] tree [PERFORM_BLUE_ACTION] turn=true depth=2 breadth=2 iterations=4 flatBudget=32`; `[TREE] ... treated>0, other=0`; `[TREE-PROBE] ... menus>0` with changed/fallback counts and child decision types; 0 failed; hard timeout 120 s; missing line/zero treated/zero probe changed -> VOID/time-box, never a cell; wall time >2.5x baseline -> recorded cost closure, not a null |
| `ml/weight_probe.py` | exits non-zero on missing labels/columns, NaN, wrong width, split overlap, <10 000 rows, or `M_perm` identical to real weights; prints rows/games, weight mean/max/min, arm parameter counts, overall + terciles + round bands, both halves, game-clustered CIs, perm control; writes JSON; no silent arm substitution |
| `train_value.py --weight-by` | accepts only `off` (default), `game`, `round`; unknown/invalid value throws; `off` reproduces the existing unweighted training on a fixed fixture; each arm's weights have mean 1 over rows (sum equals row count); weighted-loss fixture changes as expected; prints weights stats; `train_metrics.json` records the weighting mode |
| `zero_weight` bundle / gate / cell | `make_bundle.py` builds from `zero_world/RUN.json` flags with only `value_2` replaced; lineage cycle 9, policy chain 9, 3 distinct corpora (`cycle7`/`cycle8`/`world_c8`), mask 268; authoritative league gate prints COMPARABLE; refusal recorded, never `--gate-off`; swap guard prints both directions and pooled gap <=5; cell logs show `[CONFIG]`/one-ply/model paths and 0 failed games |
| `ml/action_token_probe.py` | exits non-zero on missing/changed candidate features, invalid chosen index, missing labels/keep, width mismatch, NaN, split overlap, <10 000 rows, low coverage; prints candidate width, parameters, both halves, clustered CIs, M0_cap/Mperm controls; writes JSON; no Java/engine/layout change; GO only licenses a separately signed pre-screen |
| disk/ledger | `disk_audit.py` in Stage 0; no new pack/corpus in Stages 1-2; no D: writes; no model/bundle deletion; co-planner writes only this plan file; implementer appends ledger rows after each verdict |

## The one number

**Stage 1 (35 min): the 2-game depth=2/breadth=2/iterations=4 blue-tree smoke, pre-registered to close the blue line tree
by cost unless it finishes within 120 s and <=2.5x the 2-game baseline - and even then no cell at 4 iterations (4 lines,
one world each, breadth-2 prunes STOP/third actions; the mechanism is not tested). Stage 2 (primary, ~1.5-2 h after a
30-45 min offline screen): per-game/per-round equal-weighted value member trained on existing `cycle8`, one-brick
`value_2` swap into `zero_world`, authoritative gate, 4 000-game pooled swap (PASS >=52.0 % with CI low >50.0, NULL
<51.5). If it closes, Stage 3 (2-4 h offline, zero generation): the candidate-token action-conditioned representation
pilot on `cycle8` (M_act vs M0/M0_cap/Mperm, R2 >=+0.005 & AUC >=+0.002 bars, CI low >0, both halves, perm <=+0.002);
GO licenses a decision-level pre-screen, not a build; NO-GO hands to the structured hand/card-token set-encoder pilot.
