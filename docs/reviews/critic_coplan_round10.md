# Review 41 - 16/12, round 10: the co-planner's plan (`docs/COPLAN_round10.md`)

Adversarial critic (METHOD 27/28), round 10. Read in full: `docs/COPLAN_round10.md`; `docs/LEDGER.md` L140-200, L225,
L484, L516, L531, L590-601, L702, L751-776; my review 40; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and the code/artefacts the
plan cites (read-only): `OnePlySearch.java` (tree, pairs, `rootSeeds`, `scorePair`, `report`, startup checks),
`TreeDriver.java`, `SimulationCompareController.java`, `SelfPlayMain.java`/`SelfPlayRunner.java`, `TreeFlagLivenessTest.java`,
`SearchConfigLivenessTest.java`, `ml/treatment_cell.py`, `ml/cell_design.py`, `ml/league_run.py`, `ml/paired_cell.py`,
`ml/gen_corpus.py`, `ml/disk_audit.py`, the `zero_world`/`zero_world_treat` RUN files, and `C:/ares/pack/cycle8/manifest.json`.
No code, plan, ledger, cell or generation was started. C: has 187.7 GiB free; `zero_world_treat` is byte-identical to
`zero_world` (`sha256` `2f4deb816e136062...`); `ml/sequential.py` does not exist; `ml/treatment_cell.py` is already generalized
with `--bundle`.

**VERDICT: SIGNED WITH CHANGES.** Stage 1's question (a one-seat blue-action line tree, never measured since the VOID
symmetric row L531/L590) is legitimate and the repaired `treeAllowed` does check `treatedSeat`; Stage 2 is a real, small
extension of the existing pairs code; the owner constraints are respected; the Stage 3 sequential-ruler design is the right
constraint-change candidate *if its paired-outcome statistics are fixed*. **But the plan's Stage 1 preflight/cell gate line
cannot print as written** (the line tree never increments `treeMenus`, the report's `[TREE]` line tests `treeMenus > 0`, and
the preflight command's `treatPolicy` matches no seat because the `_treat/RUN.json` flags still point at zero_world),
**the depth-2 line is not restricted to blue decisions**, `rootSeeds` is not "one-ply afterstate V", the Stage 2 preflight
has the same model-path bug, and the sequential ruler as worded ignores that the A/B swap directions are seed-paired rather
than independent.** Fix the changes below before implementing.

---

## A. Stage 1 - the blue-action line tree

**Record claim confirmed with two corrections.** L531 marks the old `tree=PERFORM_BLUE_ACTION` 49.4 % row **VOID (see
590)**: `treeAllowed` honoured only `tree.seat`, so a cell keyed to `treatPolicy` ran the tree on both seats. L590 fixed
`treeAllowed` to require `treatedSeat(player)` (verified in `OnePlySearch.java` lines 1132-1138) and L599 pinned the root
menu; L601's corrected blue **round playout** is a null (50.5 % pooled) and tests a different estimator (policy continuation
to the next phase pick, not search at our next decision). The one-seat blue line tree is therefore genuinely open.
**Correction:** the plan repeats L590's sentence that `TreeFlagLivenessTest.aTreatmentKeyedToTheOtherSeatChangesNothing`
pins the tree gate. It does **not**: its `treatment(seat)` helper (TreeFlagLivenessTest lines 241-298) switches on
`playoutExtra=BUILD_CARD` and `projectBuilds=true` and its comment explicitly says "no tree: the two menus overlap"; no
test currently samples a tree menu and checks that a tree keyed to the other seat leaves choices unchanged. A tree-specific
one-seat test is required.

**The line-tree mechanics - what it actually plans.** In `search()` (lines 2181-2192), `treeTypes.contains(type) &&
treeAllowed(player)` calls `treeTurnChoice` when `tree.turn=true`; `TreeDriver` pins the **root** by type and candidate
ids (`rootType`, `expectedRootIds`, `isRootMenu`, `root.matches`) and expands the root's candidates using the **policy
prior top-`breadth`** (`TreeDriver.expand`, top 3). Two consequences the plan must state and test:

- **`depth=2` spans the root plus one subsequent decision of our seat, of any decision type**, not necessarily two
  `PERFORM_BLUE_ACTION` decisions. Once the root exists, `TreeDriver.chooseIndex` is consulted for every `choose()` of our
  seat (`AgentDecisionService.choose` line 1491); `nodeFor` creates a child of whatever `Decision` arrives next (it only
  pins the root, not the child type). A blue menu whose root action finishes the blue phase may have `STANDARD_ACTION` or
  another decision as its child; if it is the last activation of the round it may be another menu. The line is still a
  two-our-decision line over `PERFORM_BLUE_ACTION`'s root, but it is not "two of our blue decisions" as lines 48-55 /
  125-127 say. Either restrict the driver's child type to `PERFORM_BLUE_ACTION` (and test it) or describe the mechanism
  accurately and have the probe/test report the child decision types.
- **STOP is included only if it survives the policy-prior top-3.** `expand()` keeps the top `breadth` candidates by prior
  and `rootSeeds` only seeds the kept root candidates (`seedRoot`); a low-prior STOP can be pruned out of the root tree
  even if V(stop) is high. That is the existing line-tree mechanism, but the plan should not claim it tests all STOP
  options; the test fixture should include a STOP candidate and the report can count its presence/pruning.

**The `[TREE]` counter is dead for a line-tree cell - blocking gate check.** `search()` increments
`treeMenusTreated`/`treeMenusOther` when a tree menu is allowed (lines 2181-2182), and `treeChoice` (flat PUCT)
increments `treeMenus` (line 1471). **`treeTurnChoice` (the line path) never increments `treeMenus`;** it only increments
`treeRootMenus` (line 1593). `report()` prints
`[TREE] N menus (X on the treated seat, 0 on the other)` only when `treeMenus.get() > 0` (lines 3686-3689); the separate
`[TREE-LINE]` line prints root menus without the treated/other split (lines 3691-3696). In a successful line-tree cell
`treeTurnChoice` returns >= 0 on every root menu (no fallback to `treeChoice`), so `treeMenus` stays 0 and the required
`[TREE] N menus (X treated, 0 other)` **never prints**; the plan's preflight/cell precondition ("missing line => VOID")
would fail a live treatment. Fix `report()` to emit the treated/other split whenever `treeRootMenus > 0`, or increment
the shared menu counter in `treeTurnChoice` as well; add a test that a line-tree fixture prints it.

**Commands/preflight: the `treatPolicy` path matches neither seat.** `zero_world_treat/RUN.json` was copied verbatim
from `zero_world/RUN.json`; its flags still point `ares.agent.models` (and `valueModel`, phase, mulligan) at
`C:/ares/bundles/zero_world/models/...`. `gen_corpus.py` reads those flags verbatim (lines 44-53) and `--opponent-bundle
zero_world` only adds the `models2`/`valueModel2`/`phase2`/`mulligan2` flags (lines 146-158). Thus the Stage 1 preflight
command (lines 153-162) with `--bundle zero_world_treat --opponent-bundle zero_world --set
ares.agent.search.treatPolicy=C:/ares/bundles/zero_world_treat/models/policy` gives **both seats** policy path
`C:/ares/bundles/zero_world/models/policy`: `treatedSeat(player)` is false for both, `treeAllowed` false for both, the
preflight shows no treated tree menus and (with the current report) no `[TREE]` line. It will VOID rather than test the
mechanism. Add `--set ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy` to the preflight (the opponent's
`models2` remains zero_world), or run the preflight through the treatment runner that sets per-seat model paths; verify in
the log that AGENT uses the `_treat` path and AGENT_V2 zero_world. The Stage 2 preflight has the same defect.

**`treeProbe` is a useful liveness counter but its stated baseline is not one-ply V.** `rootSeeds` (lines 1635-1663)
is real and already computed at the start of `treeTurnChoice`, but each seed is `leafValue(copy, me, seed)`, and
`leafValue` calls `projectToNextDecision` (lines 1666-1670, 3334-3360): it applies the candidate, determinizes, and
plays the policy forward until our next decision/phase change before reading `valueAt`. The deployed non-tree one-ply for
`PERFORM_BLUE_ACTION` in `zero_world` (no `projectBuilds`, no blue playout) reads `valueAt` at the **afterstate** in
`score()` (lines 2685-2690). So "argmax of existing one-ply `rootSeeds`" is not the deployed one-ply choice; it is the
policy-projected root-seed baseline. For a liveness probe ("the tree/root choice differs from the seeded root argmax"),
fine, but name it that; if the plan wants to claim the tree changed the deployed one-ply decision, compare against the
plain `score()` argmax (extra copies) or state the distinction. Also `rootSeeds` is computed with `TreeDriver.clear()`
and is **not** on the flat path; `treeProbe=true` should require `tree.turn=true` (otherwise `rootSeeds` is never computed
and the probe cannot work), and the probe must count `fallbacks`/NaN seeds and compare ids on fresh copies. The `[TREE]`
config startup line should print `treeTurn`/depth/breadth/iterations (the current line 983 prints only
`treeTypes budget treeBudget`; `tree.budget` is the flat-PUCT budget and is 32 even when `tree.iterations=24` drives the
line - the new line must make that unambiguous).

**Dead-flag/startup checks are incomplete.** Existing checks refuse `tree.depth/breadth/iterations` with `tree.turn=false`
(lines 946-952), `tree` overlapping `playout`/`playoutExtra`/`policyChoice`/horizon, `tree=PICK_CORPORATION`, and
`pairs=true` with `tree=BUILD_CARD`; the line config with `tree=PERFORM_BLUE_ACTION, pair=true` is accepted. Add:
(a) `treeProbe` and all new checks **before the constructor's `mode != "oneply"` early return** (lines 723-789), or
explicitly refuse `treeProbe`/tree flags when search is off (Review 40's lesson; the plan says "fail startup if ... search
is not oneply" but does not say before the early return); (b) refuse a `treeTypes` entry **not in `search.types`** (today
that is a silent no-op; `PERFORM_BLUE_ACTION` is in zero_world's types, but the check is missing); (c) refuse
`treeProbe=true` with `tree.turn=false` as above; (d) verify a non-empty `treatPolicy` actually matches one of the two
loaded policy paths (the preflight bug above would have been caught by this), and `treeProbe` counts only the treated
seat; (e) check `treeProbe` with `treeTypes` empty and with search off in tests; (f) check `tree` plus `pairs` is not
silently refusing only BUILD_CARD while leaving pairs on; the current check is fine for BLUE tree (pairs block is
BUILD_CARD only), but the startup line should show both.

**Tests.** Existing `TreeFlagLivenessTest` samples only `BUILD_CARD` menus (`sampleMenus`, lines 119-149) and its
one-seat test does not use the tree. Add a `PERFORM_BLUE_ACTION` menu sampler (capture real blue menus, including one
with STOP and one with an extra activation) and tests: tree off = identical choice; tree on answers and can differ; the
tree keyed to the other seat changes nothing (tree-specific); deterministic under a fixed search seed; `treeProbe`
changed/fallback counts; child decision-type/report assertions; dead configs throw. The 20-game preflight wall-time cap
2.5× is a sensible time-box, but the plan's "~6 blue activations/game, old 5k cell 2 948 s" is the only cost evidence;
the preflight should report game throughput, not just average ms/decision, because the tree cost is concentrated on the
blue root and its `rootSeeds` projections (`projectToNextDecision` per candidate plus 24 lines each with policy
simulation). The cell budget 30-60 min / time-box 90 min is plausible only after that preflight.

---

## B. Stage 2 - `pairsTop=3` on BUILD_CARD

**Existing mechanism understood.** The pairs block (`OnePlySearch` lines 2348-2376) runs only when
`pairs && !projectBuilds && rankThis && type == BUILD_CARD && options.size() > 2`; it selects the top two non-stop
finite single scores, loops over the ordered pairs `(a,b)` with `a != b`, calls `scorePair` (new copy, `applyBuild`
first, `applyBuild` second, returns `valueAt(copy, me, observationBuilder.build(copy, me))*1000`, lines 3607-3628) and
updates `scores[top[a]]` with the better pair score. `scorePair` has no determinization and no milestone refresh (it is
the existing top-2 pair semantics; K=3 inherits them). The generalization to top K distinct non-stop finite candidates
and ordered pairs among them is sound in principle, and `K=2` equivalence on a normal fixture is realistic.

**Bugs/gaps to require:**
1. **Top-array initialization.** Existing code declares `int[] top = new int[min(2, options.size())]` (zero-initialized)
   and only fills as many slots as valid candidates; if fewer than 2 non-stop finite candidates exist, an unfilled
   `top[1]` stays `0` and the loop can pair with candidate 0 (possibly STOP). The top-K rewrite must initialize every
   slot to `-1` and skip unfilled/invalid slots; the K=2 equivalence test must include the `<2 valid candidates` edge
   and prove no change on a normal fixture (or state the bug fix explicitly).
2. **Seat gate is right in the cell, but the preflight path is wrong.** `int pairsK = treatedSeat(player) ? pairsTop : 2`
   is the correct pattern; `treatedSeat` uses `treatPolicy` (policy-path prefix) or `search.seat` (difficulty name) and
   returns true for all seats only when both are empty; production defaults `pairsTop=2` so no change. But the Stage 2
   preflight command (lines 226-232) has the same `zero_world_treat/RUN.json` path defect as Stage 1: without
   `--set ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy`, `treatPolicy` matches neither seat, the
   treated seat plays K=2, `pairsProbe` sees `changed=0` and the preflight cannot license the cell. Fix the command and
   add a startup check that a non-empty `treatPolicy` matches a loaded policy path, not merely that it is non-empty.
3. **Missing dead checks.** Refuse `pairsTop` set while `pairs=false`; refuse with `pairs=true` and
   `projectBuilds=true` (the pair block is skipped by `!projectBuilds`, so a global `pairsTop=3` there is a silent
   no-op; this is an existing gap for `pairs` too); refuse with `tree=BUILD_CARD` (existing `pairs+tree=BUILD_CARD`
   check only fires when `pairs=true`, which `pairsTop` requires, so verify the combination explicitly); refuse
   `pairsProbe=true` with `pairs=false` or `pairsTop<=2` (a top-2 probe cannot change); refuse `pairsTop` with
   `rank=false` (existing pairs+rank=false check covers only `pairs`, not if someone sets pairsTop alone - the
   pairs=false refusal covers, but test it); put all new parsing/checks **before** the `search=off` early return;
   reject non-integer/out-of-range values (accept only 2..4) and invalid booleans loudly. Also verify `pairsTop` alone
   (which inherits `pairs=true` from zero_world flags in the cell) in the preflight; the preflight sets only `pairsTop`
   and relies on zero_world's `pairs=true`, which is true (`zero_world` RUN flags `pairs=true`), but assert it in the
   log rather than assuming.
4. **Probe definition and denominator.** `pairsProbe` must compute the old top-2 winner and the new top-K winner on the
   same menu/seed without contaminating the live scores (fresh copies for pair scores; existing `scorePair` mutates only
   its copies); count the denominator explicitly as BUILD_CARD menus with `options.size() > 2` (or `>= 2` non-stop finite
   candidates, the exact eligibility of the pair block). The plan says ">=2 % of multi-candidate BUILD_CARD menus" and
   the timeline says "20-game preflight/100-game divergence probe" while section 6.2 asks only 20 games; 20 games can
   contain many build offers, but define the denominator and use the 100-game probe if the 20-game rate is near 2 %. If
   `pairsProbe` only measures the treated seat, preflight with the `_treat` path must prove the treated seat is the one
   probed; otherwise both seats K=2 would show zero.
5. **Cost/interpretation.** K=3 makes six ordered `scorePair` calls instead of two on every eligible BUILD_CARD menu,
   and `scorePair` does two full `applyBuild`s plus a V call; the deployed `zero_world` already runs top-2 pairs on the
   high-volume BUILD_CARD menu (L602's point that build menus are offered very often). The `<=2×` wall-time guard is the
   right preflight, but measure whole-game throughput, not only ms/decision, and time-box as planned. A NULL closes only
   K=3 (and the top-K extension) on this search, not "pairs are useless" (the plan says this; keep it). Also note
   `scorePair` does not project/determinize like single-card scoring; the K=3 difference inherits that known asymmetry,
   so state it in the interpretation.

---

## C. Stage 3 - the sequential ruler

**Design direction sound; four statistical/plumbing traps must be fixed before a single use.**

1. **A/B swap directions are seed-paired, not independent games.** `league_run.run_cell` passes the same `--seed` to
   both directions (`seed` propagates to the reverse recursive call, `league_run.py` lines 437, 363-364).
   `SimulationCompareController` pins game `i` to `Random(seed * 1_000_003 + i)` and alternates seats every game
   (`aFirst = i % 2 == 0`, lines 151-174); `ares.compare.pergame` writes `index,outcome,deckFingerprint` (lines
   132-134, 242-255). Therefore forward game `i` and reverse game `i` are the **same deck with bundles/seats swapped**, not
   two independent Bernoulli trials. `bundle_accept.swapped`'s CI and `SimulationCompareController`'s z use
   `sqrt(0.25 / played)` / Wilson as if all games were independent; for a paired swap the two outcomes per seed are
   correlated. The plan's "two-sided test of p=0.5 with draws half" and calibration under p=0.5 on pooled games are not
   automatically valid. Choose and pre-register one of:
   - **independent directions:** give forward and reverse disjoint seed streams (forward seed S, reverse seed S' with
     no shared decks), keep the 4 000-game pooled binomial analysis, and state the pairing dividend is given up; or
   - **paired directions:** keep the shared seed and use a pair-level/block statistic over matched deck fingerprints
     (each seed pair is the unit; equal games per direction at every look), with variance/cluster handling for the
     within-pair correlation, and calibrate under the actual paired outcome model (including draws and the real paired
     correlation, not independent Bernoulli draws).
   The `ares.compare.pergame` hook and `ml/paired_cell.py` already exist for per-game outcomes/deck verification; reuse
   them, extend `league_run`/the cell runner to pass `ares.compare.pergame` for both directions, and refuse a pair whose
   deck fingerprints do not match (or whose failed games are present). Looks must be matched blocks (both directions
   reach the same block before reading a look); stopping cannot leave one direction ahead. This also affects the
   "significance" of any sequential stop: use the same statistic across looks, never switch paired/unpaired post hoc.

2. **Spending function, boundaries, and futility must be exact.** "O'Brien-Fleming (or Lan-DeMets)" is two choices, not
   a pre-registration. Specify one exact two-sided cumulative spending function (e.g. Lan-DeMets OBF α*(t) with the
   explicit formula and t_k = k/8 for the 8 equally spaced looks at 500 games/direction through 4 000/direction),
   compute the sequential critical boundaries from the joint null distribution (not by comparing each look's naive
   p-value to α*(t) or by independent z); state that cumulative alpha at the last look is exactly 0.05 (the final
   nominal two-sided boundary is then ~1.96). Note there is no scipy on the box (see `ml/league.py`); implement the
   boundary solver (recursive numerical integration/multivariate normal quadrature or exact precomputed tables) and
   unit-test monotone boundaries and final alpha exhaustion. "Futility: conditional power < 0.10 or point below a
   pre-declared null line" is not one rule and conditional power is undefined without an assumed effect size; choose
   one exact futility criterion (e.g. non-binding conditional power at a declared p1, or a β-spending boundary),
   define efficacy-before-futility ordering, and state that futility stops cannot later reject and that stopping at a
   look ends data collection. No optional stopping: pre-register the look schedule before the first game, do not
   re-analyse an already completed 4k cell post hoc with boundaries, and if used across multiple arms pre-register the
   multiplicity/family-wise spending.

3. **Calibration criterion is achievable but noisy, and must simulate the actual statistic.** At 10 000 null trials,
   MC SE = sqrt(.05*.95/10000) ≈ 0.00218; [0.045, 0.055] is ±2.29 SE, so an exactly calibrated 0.05 rule will fail
   the calibration run roughly 2 % of the time. Pre-register the calibration seed and either use ≥50 000 trials or
   report the exact Monte-Carlo interval and accept a deterministic seeded run; also simulate the actual look statistic
   (paired or independent as chosen, draws half with the observed draw rate, failures excluded/refused, exactly 8 looks)
   and test known effects p=0.52/0.53 for power and expected stopping. The current plan says 10 000 and reports the MC
   interval; make the pass criterion robust to MC noise and pin the seed.

4. **Per-game plumbing and look blocks.** The existing runner writes only aggregate compare JSON; the `pergame` file is
   produced by `-Dares.compare.pergame=FILE` and `SimulationCompareController` (lines 132-134, 242-255), and
   `ml/paired_cell.py` already invokes it. The plan's "or deterministic chunk runs that append rows with seed + look
   index" needs a concrete design: either run each look block as fresh independent games with a pre-declared seed
   schedule, or extend the runner to continue a seeded stream (currently a `games=N` compare always regenerates indices
   `0..N-1` from seed; rerunning 1 000 games to read look 2 costs the early games again and risks duplicate index reuse).
   Refuse missing/non-monotone looks, failed games (`outcome=2` must be an error, not a draw), seed mismatch, deck
   mismatch, and outputs that were already read by a previous script; never overwrite a previous cell's files. The
   sequential script must be used prospectively on a new cell, not to post-process a saved 4k result.

---

## D. "Not chosen" corrections and the record

- **Verified:** `C:/ares/pack/cycle8/manifest.json` recipe is `generator=zero_cycle7`, `opponent_bundle=zero_cycle6`,
  `matchups=AGENT:AGENT_V2:1` - own-play cycles are indeed two-past-self league corpora, not a new kind. `zero_c10`
  (30 000 games of the world player against cycle8, L751) regressed heavily; old-line league L225 is a **negative point
  estimate inside noise** (-2.7 points, 58.05 vs 60.75 %); old past-champion own-play corpus L484 is 50.6 % [49.2, 52.0];
  L140-150 search-as-teacher positive for the old policy-only player, L157/L163 neutral under the deployed search, L200
  Expert Iteration -2.9; zero raw policy 15.8 % (L762), policy lap 49.81 % (L763). These are quoted substantially
  correctly. The phrase "multi-past-self league" is slightly broader than a two-past-self corpus (cycle8 is two past
  selves), but the plan's substantive point - the lineage has already run the league/own-play kind and weaker opponents
  are not a new mechanism - stands; keep the two-past-self precision and say old-line L225 is inside noise rather than a
  proven null.
- **Arithmetic correction the plan repeats from L762:** `zero_world2` (45.88 %) against `zero_world` (54.12 %) is
  **-8.24 points** (and 4.12 points below parity), not "-4.12 vs zero_world" as lines 32/105/107 say. L762's phrase
  "world2 = 45.88 % vs world (-4.12 regression)" conflates the below-50 margin with the gap to zero_world; L761's
  sign-audited pair gives the 54.12 vs 45.88 numbers. Correct the plan/row language.
- **Blue-tree history:** L531 VOID / L590 fix / L601 blue playout null are accurate; only the claim about
  `TreeFlagLivenessTest` covering the tree seat gate is wrong (see A). The blue one-seat line tree was indeed never
  re-measured; Stage 1 is a legitimate new measurement, not a recycling of the old null.

---

## E. Plan-level: ranking, costs, RULE ZERO, owner constraints, and no-ops

- **Ranking/order.** Testing a repaired search capability with no new corpus first is reasonable; Stage 2 only if
  Stage 1 closes; Stage 3 only if both close. The timeline goes to 4:15, not 4:00, and Stage 2's implementation +
  preflight + 4k cell (~2.5-3.5 h) is sequential after a ~1-1.5 h Stage 1, so "first 2-4 h" is really up to ~4.5 h if
  both run; state that. Costs otherwise plausible; Stage 1's cost estimate depends on the preflight wall-time and must
  account for `rootSeeds` projections and the 24-line depth-2 tree. No new corpus; C: 187.7 GiB free; no deletion;
  preflight raw dirs under `C:/ares/spl` should be deleted after reading or left to the audit; no D: writes.
- **Owner constraints.** All cells use `zero_world`/`zero_world_treat` self-play; no champion data/teacher/opponent
  corpus; champion/NETWORK only fixed rulers for post-PASS readings; `pairsTop`/`tree` are search capabilities on the
  existing carrier, not hand-written decision rules; no edit to `zero_world`, served player or `main`; copy under
  `C:/ares/bundles/zero_world_treat` is byte-identical (verified `_same_tree`, sha prefix `2f4deb816e136062`). Good.
- **RULE ZERO hand-over is too blank after Stage 3.** Stage 3 itself is only a ruler (lowers measurement cost; cannot
  raise 58.6), and the plan's own "not chosen" list rejects multi-past-self league, self-distillation, PS-0, and the
  old architecture/sequence family. The Stage 4 hand-over says "a fresh co-planner/critic chooses among a new architecture
  pilot and a new self-play-only mechanism from the survivor list" but names **no concrete next strength attempt**,
  trigger, or price, and Stage 4b is a rejected direction. RULE ZERO requires a closure to name the next attempt (even
  if the next step is "write a new pilot design for X with critic sign-off"): name at least one concrete candidate
  mechanism/constraint change, its hypothesis and cost/trigger, and what the owner/fresh co-planner must decide. Do not
  present the ruler or "fresh co-planner" as the strength answer.
- **No-silent-no-op table missing items:** (i) `[TREE]` report fix for line trees; treeProbe before the `search=off`
  early return; tree.turn required for treeProbe; tree types must be in `search.types`; preflight model-path override;
  tree one-seat test on blue menus; (ii) `pairsTop` before `search=off` early return; `pairsTop` with
  `projectBuilds=true`; top-array `-1` init; non-matching `treatPolicy` refusal; `pairsProbe` denominator / `pairsTop<=2`
  refusal; preflight model-path override; (iii) sequential: paired-vs-independent seed choice, deck-fingerprint
  verification, `ares.compare.pergame` plumbing, exact spending formula/boundary solver, exact futility rule/δ,
  calibration seed/size, no post-hoc sequential analysis, failed games not draws; (iv) record correction `-8.24` vs
  `-4.12`, L225 inside noise.
- **Commands/properties:** `ares.agent.search.tree.*`, `treeProbe`, `pairsTop`, `pairsProbe`, `pairs`, `treatPolicy`,
  `treatment_cell.py --bundle/--flag/--games/--seed/--out/--question/--rule` exist or are properly named as new;
  `treatment_cell.py` already checks `_same_tree` and registers the bundle; `cell_design` accepts `kind=flag`,
  `treatment=True`, `opponent_behaviour=none`; `check_swap_pair` and `run_cell` swap are present. The two gen_corpus
  preflight commands as printed are wrong only in the missing `--set ares.agent.models=.../zero_world_treat/models/policy`
  path; fix both. `joint` preflight baseline/treated 20-game runs are generation, not cells; do not overlap with cells.

---

## The one number

**0 printed tree menus** - `treeTurnChoice` never increments `treeMenus`; `report()` prints the required
`[TREE] N menus (X treated, 0 other)` only when `treeMenus > 0`, so a working line-tree cell prints no such line; the
preflight's `treatPolicy` also matches no seat until `--set ares.agent.models=.../zero_world_treat/models/policy` is
added. (And zero_world2 is **-8.24** vs zero_world, not -4.12.)

---

## What I sign, and what I refuse

**SIGNED:**

- the owner-constraint framing (self-play only; no champion data/opponent; fixed rulers; no hand rules; no main/served
  edits) and Stage 0 disk/preflight discipline;
- the Stage 1 **question** (the old blue-action line-tree cell is VOID by symmetric treatment; the repaired tree with a
  one-seat gate is worth one proper cell) and the one-seat `treatment_cell` pattern;
- the Stage 2 **question** (top-K pair extension on BUILD_CARD) subject to the K=2 equivalence, seat gate, probe and
  top-init fixes;
- the Stage 3 **ruler direction** (pre-registered group-sequential alpha spending with calibration), subject to the
  paired-outcome/statistics/exact-boundary changes; and the "not chosen" rejections with the record corrections above;
- Stage 4's no-single-seed-confirm/no-gate-off discipline and the requirement that closures name a next attempt.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (9):**

1. **Stage 1 gate instrumentation:** fix `[TREE]` report (`treeMenus` not incremented in `treeTurnChoice`; print
   based on `treeRootMenus` or increment both), print the full tree line settings (`turn/depth/breadth/iterations`,
   distinguishing `tree.budget`), add a tree-specific one-seat test on real `PERFORM_BLUE_ACTION` menus (existing
   `TreeFlagLivenessTest` does not test tree), and state that `rootSeeds` is a projected next-decision leaf, not the
   deployed one-ply afterstate; probe must use fresh copies, count fallbacks/NaN, require `tree.turn=true`, and run before
   the `search=off` early return.
2. **Preflight commands:** add `--set ares.agent.models=C:/ares/bundles/zero_world_treat/models/policy` (and verify the
   opponent path) to both the Stage 1 and Stage 2 20-game `gen_corpus` commands, or use the treatment runner's path
   wiring; otherwise `treatPolicy` matches neither seat (`zero_world_treat/RUN.json` flags still name zero_world paths).
   Add a startup dead check for non-matching `treatPolicy`/seat.
3. **Stage 1 mechanism wording/scope:** `depth=2` is root + one subsequent decision of our seat of any type, not
   necessarily two blue decisions; either restrict the child type or describe/report child types accurately; document
   that STOP is pruned if outside the policy-prior top-3; add `treeTypes ⊆ search.types` and `treeProbe` dead checks.
4. **Stage 2 fixes:** initialize top-K slots to `-1` and skip invalid candidates (K=2 equivalence incl. sparse menus);
   add dead checks (`pairsTop` without pairs, with `projectBuilds`, with `pairsProbe`/`pairsTop<=2`, before the
   `search=off` early return); define probe denominator/eligibility and use the 100-game probe if near 2 %; measure
   whole-game cost; keep the K=3-only closure wording.
5. **Stage 3 statistical unit:** decide paired vs independent directions explicitly. With same-seed swap directions,
   forward/reverse games share decks (`SimulationCompareController` same seed/`ares.compare.pergame`), so do not use
   independent-binomial p=0.5 calibration/tests without accounting for pairing; either use disjoint seeds per direction
   or pair-level/cluster-robust looks with matched deck fingerprints, calibrated under the actual process. Reuse/extend
   `ares.compare.pergame` and `ml/paired_cell.py`; looks must be equal matched blocks; stop collection at the boundary;
   no post-hoc sequential analysis; failures are errors not draws.
6. **Stage 3 exact rule:** choose one exact spending function (Lan-DeMets OBF or OBF), state formula/t_k/cumulative
   final alpha=0.05 and compute sequential boundaries from the joint null (no independent-p-z shortcut; no scipy on box,
   implement numerical solver); define one exact futility rule and assumed effect/δ; order efficacy/futility; pre-register
   multiplicity for multi-arm use. Make calibration robust: 10k MC SE ~0.0022 makes [0.045,0.055] ±2.29 SE (≈2 % false
   failure); pin seed and use ≥50k trials or report/accept exact MC interval; simulate the actual paired/draw/failure
   process and known p=0.52/0.53 effects.
7. **Record corrections:** `zero_world2` 45.88 vs `zero_world` 54.12 is **-8.24 points** (4.12 below parity), not
   "-4.12 vs zero_world" (lines 32/105/107; L762 wording); L225 old-line league is -2.7 inside noise, not a proven
   negative; cycle8 is a two-past-self league (exact claim), not literally "multi"-past; correct the `TreeFlagLivenessTest`
   cover claim (see change 1).
8. **RULE ZERO hand-over:** name a concrete next strength attempt/pilot and its trigger/cost (not just "a fresh
   co-planner chooses among a new architecture pilot/new self-play mechanism"); Stage 3's ruler cannot raise 58.6 and
   Stage 4b (multi-past-self) is rejected by the plan itself; ensure the closure names what comes after the ruler.
9. **Minor/operational:** fix the timeline to ~4.25-4.5 h if both Stage 1 and Stage 2 run; define the Stage 2 probe
   denominator and preflight sample size; delete/retain preflight raw dirs per audit; add all new properties/tests to
   `TOUCHED` property-restoration lists; keep the byte-identical `_treat` proof (verified) as the treatment gate.
