# Review 42 - 16/12, round 11: the co-planner's plan (`docs/COPLAN_round11.md`)

Adversarial critic (METHOD 27/28), round 11. Read in full: `docs/COPLAN_round11.md`; `docs/LEDGER.md` L38, L63, L165-200,
L225, L516, L531, L590-601, L702, L751-779; my review 41; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and the code/artefacts the
plan cites (read-only): `OnePlySearch.java` (current tree/treeProbe/tree report/startup checks), `TreeDriver.java`,
`ObservationBuilder.java`, `BuildCardDecisions.java`, `BlueActionDecisions.java`, `CardFeatures.java`,
`SimulationCompareController.java`, `ml/sequential.py`, `ml/treatment_cell.py`, `ml/train_value.py`,
`ml/history_probe.py`, `ml/arch_probe.py`, `ml/pack_dataset.py`, `ml/ares_data.py`, `ml/gen_corpus.py`,
`C:/ares/pack/cycle8` manifest/labels/candidate arrays, `C:/ares/tmp/coplan10/{blue_base.log,blue_treat.log}`,
`zero_world`/`zero_world_treat` RUN files and value `train_metrics.json`. No code, plan, ledger, cell or generation was
started. C: has 187.7 GiB free; `zero_world_treat` is byte-identical to `zero_world` (sha256 prefix
`2f4deb816e136062`); `ml/weight_probe.py` and `ml/action_token_probe.py` do not exist; `ml/sequential.py` exists and
`ml/arch_probe.py` **does exist** (it is the old outcome/BCE architecture A/B, not an action-token probe).

**VERDICT: SIGNED WITH CHANGES.** The Stage 1 cost closure is sound in substance, the Stage 2 weighted-loss idea is a real
test on an existing pack with a clean one-brick slot, and the Stage 3 action-token question is legitimate to pilot before a
Java build. **But the Stage 2 play cell as proposed confounds weighting with a fresh random seed (the old `v_c8` was seed 1),
the Stage 3 pilot's chosen card token is exactly the hidden-hand identity that the 1014-column value snapshot masks and is
chosen by the search, so a GO can be a leakage/selection artefact rather than action-conditioned value, and the plan's
commands/controls need tightening before either implementation.** Fix the changes below before implementing.

---

## A. Stage 1 - the blue-action line tree cost closure

**The cost reasoning is confirmed.** Current `treeTurnChoice` (OnePlySearch lines 1576-1740) calls `rootSeeds` before any
iteration; `rootSeeds` (lines 1747-?) loops over the decision's candidates and calls `leafValue` (which projects to the next
decision with `projectToNextDecision`; the stop candidate uses `valueAt`), independent of `iterations` and `breadth`. Each
of the `iterations` lines copies the game, runs `Determinizer.shuffle(copy, ..., baseSeed + i)` (lines 1600-1607) and a
`processSimulation` through `depth` decisions, then `leafValue` at `baseSeed + i`; the worlds differ per line. `TreeDriver`
keeps the root's top-`breadth` candidates by policy prior and expands any subsequent decision of our seat of any type;
`rootType` pins only the root, and `tree.round` is false by default. So a 4-iteration, breadth-2, depth-2 line is a
single-world sample per leaf with STOP/third actions surviving only if inside the top-2 prior, plus root-seed projections
paid for every root candidate; a cell at that budget cannot test the blue sequencing/extra-activation mechanism. The
measured `blue_treat.log`/`blue_base.log` verify the 20-game preflight did not complete in 900 s versus the 23.5 s baseline
(>38×) at iterations 24/breadth 3; L531's old 2 948 s row is VOID by symmetric treatment and predates the repaired
root-seeded tree, so it is not cost evidence for today's code. The cost-closure conclusion and the no-4-iteration-cell rule
are right.

**Small corrections to the closure procedure and wording:**

- **"`breadth=2` pruning STOP and every third blue action"** is true only when STOP/the third action falls outside the
  policy-prior top-2; the plan itself says so later, but the earlier sentence should not be absolute. The policy prior is
  the raw policy measured at 15.8 % vs NETWORK (L762); that is why pruning is severe, not a guarantee.
- **Two games with different seeds are a noisy cost comparison.** The baseline and treated smoke use seeds 31000/31001
  while the threshold is a 2.5× wall-time ratio; JVM startup and two-game noise can dominate a 2-game baseline (~2-3 s).
  Use the **same seed** for baseline and treated (they are not a strength comparison), or report total games/s and the
  time-box outcome; the hard 120 s timeout is the decisive measurement. If no `PERFORM_BLUE_ACTION` menu appears in the
  2-game treated run, the run has `[TREE] treated=0` and is a VOID, **not** a cost closure (the plan should say: re-run
  with a seed/sample known to contain blue menus or more games inside the same time-box, subject to the same rule). The
  menu is very likely present (cycle8 has 288 000 `PERFORM_BLUE_ACTION` rows with the cap 8/game exactly reached, i.e.
  every recorded game had at least 8 blue decisions), but the smoke must handle the zero case explicitly.
- **Current log line formats:** `treeProbe` already prints `[TREE-PROBE] TYPE menus=... changed=... fallbacks=...` and
  separate `[TREE-PROBE-CHILD] TYPE lines=...` lines (OnePlySearch lines 3877-3885), and `[TREE] ... treated/other` now
  prints whenever a tree menu was seen (lines 3854-3861). The plan's required-check list should expect
  `[TREE-PROBE-CHILD]` as its own line (as L777 says), and should record the exact seeds/commands for both baseline and
  treated; the plan currently writes the smoke as bullets rather than complete commands. Existing startup checks
  (tree type ⊆ types, treeProbe requires tree.turn, non-matching treatPolicy refused, model override) are verified in the
  current constructor (lines 690-727).
- The reopening conditions (iterations ≥ 8, child restricted to `PERFORM_BLUE_ACTION` tested/reported, rootSeeds only for
  kept root candidates, 20-game preflight ≤ 2.5× with treated menus > 0 / changed > 0 / 0 failed) are the right bar. The
  35-minute Stage 1 window is plausible because the smoke is expected to hit the 120 s timeout; leave it time-boxed, not a
  truncated cell.

---

## B. Stage 2 - row-distribution weighted value member

**Motivating evidence and cycle8 skew.** L38's statistic was measured on a probe pack (`1.92 rows per (game,seat,round)`,
p90/p10 4.0, busiest decile of rounds 26 %, "per-round normalisation justified"); L63 compared an old-line 16-row cap against
all rows on the same games (40.51 % vs 35.30 %, 5 points, cap better). Both are old-line/old-corpus evidence, not a measured
zero-lineage defect; the plan should label them as priors. On **cycle8** (kept rows, our read-only count): 2 619 207 rows,
36 000 games, **72.76 rows/game** (min 49, max 89, p10/p90 67/79); **rows/(game,seat,round)** mean 2.01, p10/p90 1/4, max
13, busiest decile **23.5 %**; **rows/(game,round)** mean 3.20, p10/p90 1/6, max 17, busiest decile **22.7 %**. So the
round skew is real (if milder than L38's old probe), while the per-game skew is modest — `M_game` should be expected to be
close to uniform; the stronger arm is `M_round`. Note the plan defines `M_round` as `1 / rows_in_(game, round)` **combining
both seats**, whereas L38's measured cell was `(game, seat, round)`; either align to `(game, seat, round)` (and state it)
or explicitly test both, because equalizing game-round cells still leaves seat imbalance inside a round. The plan's line
"cycle8 ... 78.5 rows/game" is the unkept pack average (2 825 738/36 000); the kept-row count used by the pilot is 72.76/game
— state which is used in the weights/denominators.

**`train_value.py` has no weighted loss today; the new flag needs exact semantics.** There is no `--weight-by` and
`fit_value` uses unweighted `loss_fn(logits, tensor(target, slice_))` (line 391) with MSE/BCE. The plan says add
`--weight-by off|game|round` and mirrors the pilot, but must specify and test:
- weight denominators computed from **training rows only** (after `keep`, seat filter, and split), never validation rows;
  validation loss/R2/AUC/epoch selection remain unweighted; `M_perm` permutes training weights within the training split;
- per-batch weighting formula exactly (`per-example loss -> * w / w.mean() -> mean`) for both regression and BCE, with
  the `off` path taking the original unweighted expression so "bit-identical" is genuinely bit-identical (not just close
  after multiplying by ones); the test should assert exact choice/predictions or weight tensors, not approximate;
- raw `--data` and `--stream` paths: either implement the same weighting there or refuse `--weight-by` loudly on paths
  that do not support it (METHOD 4); `fit_value` is also called by `ml/arch_probe.py` and other callers — keep the default
  signature backward-compatible;
- record `weight_by`, weight mean/min/max and group definition in `train_metrics.json`; weight stats and a weighted-loss
  fixture test as planned. CLI parsing: add the choice parser, not a free string that silently falls back to off.
  `--weight-by` is a **train_value CLI argument, not a JVM property** — the plan's line 295 "add `--weight-by` to the
  relevant `TOUCHED` property-restoration/test lists" mixes two kinds of test; only Java system properties belong in
  `TOUCHED` (Stage 1/2 use existing properties; Stage 3 is offline).
- Pilot/trainer parity: the pilot's 90/10 split and the trainer's `--val-fraction 0.1` split must use the **same split
  algorithm** (the trainer uses its game-hash validation, `load_packed`/`is_validation_game`), not a separate random
  split; otherwise the pilot's GO is on different validation games than the member it licenses. Also print/use the same
  `max99` train-only scaling, target `clip(margin/20,-3,3)`, hidden 512×256, Adam lr 1e-3 wd 1e-3 batch 4096, epochs 4;
  the plan lists these for the pilot but the actual `v_w` training command is **missing** — write the full command
  (including `--packed C:/ares/pack/cycle8 --target margin --names D:/ares/tmp/names_2026-12a.json
  --drop-prefix cards:in_my_hand_ --epochs 4 --batch 4096 --scale max99 --clip 40 ...`) and not merely "same deployed
  recipe otherwise". `train_value` defaults target `outcome`; if `--target margin`/`--names`/`--drop-prefix` are omitted
  the member is wrong.

**The play-cell seed confound is real and easy to remove.** `v_c8` (the member `zero_weight` replaces) was trained with
`seed 1` on `cycle8` (metrics config `seed: 1`, 36 000 games, 2 356 780 train rows). The plan proposes `v_w` with a "fresh
seed (e.g., 31100)". Then the one-brick cell compares `zero_weight` vs `zero_world` with both the loss weighting **and**
a new random initialization/data order/seed changed; a PASS cannot be attributed to weighting, and a NULL <51.5 closes
"the weighting variant" while it may be seed noise. Two clean fixes: (i) train `v_w` with **seed 1** and the same recipe as
`v_c8` (same initialization and row order; only the loss weights differ) — the cleanest control and no extra cell; or
(ii) if a fresh seed is required, train an **unweighted same-seed control** (`v_ctl`, seed 31100, `--weight-by off`) and
compare the weighted member against `v_ctl` (or include it as a second one-brick cell/pre-registered attribution), so the
weighting is isolated. The plan's offline pilot already compares M0 vs weighted arms at the same seed/init; the play cell
should preserve that isolation. Keep the `value_2` slot choice: replacing `value_2` (cycle8, 36k) with `v_w` (cycle8,
36k) keeps the other two members (`value_1` cycle7, `value_3` world_c8) untouched and the three candidate corpus strings
`cycle7`/`cycle8`/`world_c8` distinct; gate shape/volume/mask/chain 9 should pass (the candidate member sharing cycle8
with the old opponent member is not a distinct-corpora failure, as the corpora check is within the candidate trio), but
give the exact `make_bundle` command and value paths; "replacing only `value_2`" prose is not a recipe. The cell's
pre-registered PASS/NULL/band rule and anchor reads are fine; remember offline R2/AUC is only a screen (L172/L668) and the
cell is the verdict (the plan says this).

---

## C. Stage 3 - candidate-token action-conditioned pilot

**Pack data verified.** `cycle8` has the candidate arrays the plan needs, with the documented +1 padding row:
`BUILD_CARD.cand.npz` keys `count/chosen/offset` (288 000 rows, 1 112 147 real candidates, 269 features, maxCount 17;
`chosen < count` for every row; 283 311 kept rows); `PERFORM_BLUE_ACTION` (288 000 rows, 852 151 candidates, 269 features,
maxCount 15, `chosen < count` everywhere; 271 793 kept rows); `cand.f16`/`cids.u2` have `sum(count)+1` rows; `choose` index
and `keep` align. `ares_data.PackedCandidates.chosen(index)` already returns the chosen feature vectors; the new script
should use that/memmap layout and verify keys, chosen bounds, and width at runtime as planned. `ml/arch_probe.py` exists
but is an old outcome/BCE architecture A/B (no candidate tokens, no margin target); it cannot be reused as the action-token
probe. `ml/action_token_probe.py` is new.

**The critical interpretation trap: candidate features are one-hot card identity, not action mechanics, and BUILD_CARD's
chosen card is private-hand information.** `BuildCardDecisions` and `BlueActionDecisions` both use
`CardFeatures.of(...)` (`CANDIDATE_FEATURES = CardFeatures.LENGTH = IDENTITY + 1 = 269`): the first 268 columns are the
one-hot card identity, the last is the STOP flag; there are **no** mechanics/feature columns beyond identity. The value
snapshot used in M0 is the 1014-column masked observation, which drops the **268 `cards:in_my_hand_...` columns** — the
hand-card identities. For a BUILD_CARD row, the chosen candidate feature vector is the one-hot identity of the card the
policy/search chose out of the private hand; `M_act` therefore receives information that the masked snapshot deliberately
withheld, and the token is endogenous (chosen by the policy/search from the full hand and state). A `M_act > M0` gain can
come from (a) card-identity/hand-composition leakage/selection ("a hand containing/waiting-to-build this card wins more"),
(b) the fact that the chosen card is a scoring card itself, or (c) genuine action-conditioned value — and the current
controls do not separate them:
- `M0_cap` (wider snapshot) does not get hand identities;
- `M_perm` shuffles chosen features across rows within the split, which destroys row pairing but does not give the model the
  hidden-hand context; it also still exposes marginal card-identity/outcome correlation;
- the plan itself notes chosen-action-only labels and unchosen extrapolation, which is honest, but then a GO is only
  "chosen-token association" unless a leakage control rules (a)/(b) out.

Before treating a GO as evidence for the action-token representation, add and pre-register leakage/selection controls:
a masked-snapshot baseline **with the 268 hand identities unmasked** (`M_hand` / unmasked control) and/or a
**within-menu random-candidate-token** control (same state, replace the chosen token with a random candidate's token from
the same menu, not a cross-row shuffle), and require `M_act` to beat those too; inspect the per-card/per-type breakdown
and the share of rows where the token is STOP (`chosen` can be the STOP candidate — report it). For PERFORM_BLUE_ACTION the
candidate identity is a played blue card (public table identity bits are already in the observation), so the replication
may be weaker and should not be forced to "contradict"; the wording on lines 249-250 is also contradictory ("must not
contradict (R2 and AUC gains >0) ... if it contradicts on both, NO-GO") — choose one exact rule (e.g., require not both
point gains ≤ 0, or require both >0, and say what a mixed sign means).

**Observation semantics and what a GO can mean.** `cycle8` rows are **decision states** (`DecisionLogs` records
`Decision.observation()` before the action), while the deployed search evaluates state-only `V(afterstate)` for candidates
(`OnePlySearch.score` / `valueAt` on afterstates; `projectBuilds`/playout off for these menus in `zero_world`). `M_act`
is therefore a decision-state `Q(s, a_chosen)`/chosen-token augmentation, not the deployed `V(s')`; the plan should state
that explicitly (it says it tests identifiability, not counterfactual ranking). A chosen-action-only pilot cannot show
that ranking **unchosen** candidates improves; the proposed "2 h pre-screen" (chosen-vs-unchosen feature distribution and
argmax divergence vs chosen/V) is only a distribution/divergence check, not a ranking-quality falsifier, and "meaningful
divergence" has no pre-registered bar. Before any Java model design, require a pre-registered held-out decision-level
**ranking/counterfactual** criterion (or explicitly state the pilot is associational and no build can be licensed from it
without a separate counterfactual label design). The GO bars and `M0_cap`/`M_perm` construction are otherwise sensible;
make M0/M0_cap/M_act/M_perm share the exact same rows/split/seed/epochs and standardize candidate features train-only as
planned; report STOP share and per-card identity overlap; the script exits non-zero on missing/invalid candidate data as
planned.

---

## D. Stage 4, owner constraints, commands, costs, and no-silent-no-op checks

- **Stage 4 hand-over is now concrete enough:** Stage 4a names a structured hand/card-token set-encoder pilot on existing
  `cycle8` (permutation-invariant shared-card embeddings over the 268 hand-identity bits and 83 blue-table identities,
  compared against masked M0, raw-unmask control, shuffled-card control), with GO bars, and Stage 4b hands a failed pilot
  to a fresh co-planner/critic for another representation/constraint change (stateful online recurrence, new public
  feature block with a measured deficit). This satisfies RULE ZERO better than round 10's blank fallback. Note the
  structured hand encoder re-admits private hand identity intentionally (the closed L309 raw-unmask result is a control,
  not a ban); keep the raw-unmask control and the owner's no-hand-written-rules constraint explicit. No owner decision is
  asked; the data-source/teacher option is correctly not re-proposed (L769). All stages use existing self-play packs and
  `zero_world` bricks; no champion/NETWORK training data or opponents; rulers only for post-PASS readings; no main/served
  edits; no deletions; C: 187.7 GiB free; no D: writes.
- **Commands/fields:** Stage 1's smoke needs complete `gen_corpus` commands (both baseline and treated; include `--out`,
  `--bundle`, `--opponent-bundle`, `--games 2`, `--games-per-chunk 2`, `--matchups`, `--threads`, `--seed`,
  `--max-rows-per-game-type 8`, `--set` list including `ares.agent.models=.../zero_world_treat/models/policy` and
  `treatPolicy`), and the baseline/treated seeds should be the same or the cost comparison justified. Stage 2's `v_w`
  training command and `make_bundle` command are missing (see B); the gate/cell command with `--members` is present and
  valid; `--gate-off` is correctly not used. Stage 2's "same deployed recipe" must explicitly include `--target margin`,
  `--names`, `--drop-prefix`, `--scale max99`, `--clip 40`, `--batch 4096`, `--epochs 4`, `--param/seed`; the pilot's
  `weight_probe.py` / action-token script are new and absent as expected (`ml/arch_probe.py` exists; no missing-file
  objection).
- **Costs/timeline:** Stage 1 35 min is a time-box (the smoke may hit 120 s); Stage 2a 30 min is at the low end of the
  stated 30-45 min for 2.62 M rows × 1014 × 4 arms on the 3070 Ti, and the pilot must stream/memmap rather than
  materialise float32 copies of the whole pack (2.62 M × 1014 × 4 bytes ≈ 10.6 GiB; f16 backing is ~5.3 GiB); Stage 2b
  ~1-1.5 h after GO; Stage 3 2-4 h offline; the clock table reaches 4:00+ with Stage 3, which is fine as a soft budget
  but say so. No new corpus/pack/layout is created; `v_w`/logs small and `zero_weight` ~54 MiB; no disk risk.
- **No-silent-no-op table gaps:** add (i) Stage 1 zero-blue-menu smoke is VOID/retry, not a cost closure; same-seed or
  justified baseline/treated timing; exact log lines including `[TREE-PROBE-CHILD]`; (ii) Stage 2 weight definitions
  (train-only denominators, `(game,round)` vs `(game,seat,round)`, per-batch normalization formula, off branch exact,
  stream/data refusal or support, split parity, `v_c8` seed-1/unweighted-control, exact training/make_bundle commands);
  (iii) Stage 3 hand-identity/selection controls (unmasked/hand control, within-menu random token, STOP share, per-card/
  type breakdown), exact chosen-token observation semantics (`decision state` not afterstate), exact PERFORM_BLUE_ACTION
  contradiction rule, and a real ranking/pre-screen falsifier rather than "meaningful divergence"; (iv) correct the
  `TOUCHED` note (`--weight-by` is not a JVM property).
- **Record accuracy:** plan line 53's `zero_world2 ... -8.24 vs zero_world` is now correct (the round-10 `-4.12 vs
  zero_world` error is fixed); L38/L63 should be labelled old-line/old-probe priors, and cycle8's measured skew (above)
  should be quoted or recorded rather than implying L38's 26 % was measured on cycle8. `zero_world_treat` is verified
  byte-identical; the 2-game smoke uses existing `treeProbe`/startup checks from L777 as stated.

---

## The one number

**1 vs 268** — `M_act`'s BUILD_CARD candidate branch is 269 columns = a one-hot **card identity** (268 bits) + STOP,
and it is the chosen card's identity, whereas M0's snapshot is the 1014-column view with the 268 `cards:in_my_hand_`
identities masked. That is a private-hand/selection leak in `M_act`, not merely "action mechanics"; a GO must beat an
unmasked/hand-identity control and a within-menu token control before it can be read as action-conditioned value.

---

## What I sign, and what I refuse

**SIGNED:**

- Stage 1's cost-closure conclusion and the no-4-iteration-cell rule; the current measured >38× 20-game preflight
  (23.5 s baseline, 900 s timeout, `blue_treat.log`) and the reopening conditions (iterations ≥ 8, blue-only children,
  kept-candidate root seeds, 20-game ≤2.5× preflight with treated menus/changed/0 failed);
- Stage 2's weighted-loss question and offline pilot-first design; the `value_2` slot choice (same cycle8 corpus/36k
  volume, three distinct corpora preserved, other two members and bricks untouched); the PASS/NULL/band cell rule and
  anchors; the `--weight-by` default-off principle and tests;
- Stage 3's candidate-token question, offline-only status, capacity/permutation controls, and the explicit refusal to
  treat a GO as a build licence; the Stage 4a structured hand/card-token set-encoder pilot as the next concrete strength
  attempt after closure;
- the owner-constraint discipline and no-new-corpus/no-D:/no-deletion rules.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (10):**

1. **Stage 2 seed confound:** train `v_w` with the **same seed 1** and same recipe as `v_c8` (clean weighting-only
   change), or add an unweighted same-fresh-seed control member/cell; do not compare a fresh-seed weighted member
   directly to seed-1 `v_c8` and attribute the result to weighting alone. Give the exact `v_w` training command (including
   `--target margin --names ... --drop-prefix cards:in_my_hand_ --scale max99 --clip 40 --epochs 4 --batch 4096`) and the
   exact `make_bundle` command for `zero_weight`.
2. **Weighted-loss semantics:** define training-only denominators and exact grouping (`(game,round)` vs L38's
   `(game,seat,round)` — test/align), per-batch normalization formula, unweighted validation/epoch selection, exact
   `off` bit-identical branch, and support-or-refuse `--data`/`--stream`; keep `fit_value` backward-compatible; record
   weight stats in `train_metrics`; align the pilot split with `train_value`'s game split; do not put `--weight-by` in
   Java `TOUCHED` lists.
3. **Cycle8 skew evidence:** quote the measured cycle8 skew (rows/game mean 72.76, p10/p90 67/79; `(game,seat,round)`
   mean 2.01 p10/p90 1/4, busiest decile 23.5%; `(game,round)` mean 3.20 p10/p90 1/6, busiest decile 22.7%) and label
   L38/L63 as old-line/old-probe priors; expect `M_game` to be nearly neutral and `M_round` to be the substantive arm.
4. **Stage 1 smoke:** use the same seed (or justify the different-seed ratio) for the 2-game baseline/treated cost
   comparison; if the 2 treated games contain no `PERFORM_BLUE_ACTION` menu (`[TREE] treated=0`), record VOID and re-run
   within the time-box, not a cost closure; write the complete commands and expect `[TREE-PROBE-CHILD]` as a separate
   printed line.
5. **Stage 3 leakage/selection controls:** M_act's BUILD_CARD candidate token is the one-hot identity of the chosen
   private-hand card that M0 masks (`CardFeatures` 268 identity bits + STOP; 268 hand-identity columns dropped), and it
   is choice-endogenous. Add an unmasked/hand-identity control and a within-menu random-candidate-token control (plus
   STOP-share/per-card breakdown), and require M_act to beat them before a GO is read as action-conditioned value; state
   the chosen-only selection caveat prominently.
6. **Stage 3 semantics/GO rule:** state that cycle8 rows are **decision states** and M_act is a decision-state
   `Q(s,a_chosen)` augmentation, not deployed `V(s')`; choose one exact PERFORM_BLUE_ACTION contradiction rule (the
   current "R2 and AUC >0" vs "contradicts on both" is ambiguous); replace the vague 2 h pre-screen "meaningful
   divergence" with a pre-registered ranking/counterfactual falsifier and state that a chosen-only pilot alone cannot
   license a Java build.
7. **Commands/fields:** complete the Stage 1 baseline/treated `gen_corpus` commands (`--out`, `--bundle`,
   `--opponent-bundle`, `--games-per-chunk`, seeds, model override, treatPolicy, tree flags, treeProbe); complete the
   Stage 2 training and `make_bundle` commands; keep `--members` on the league cell (it is present) and keep `--gate-off`
   off; add `M_perm`/control/split checks and the exact script outputs (`C:/ares/tmp/coplan11/...`).
8. **Action-token data checks:** use `ares_data` `PackedCandidates`/cand.npz layout (count/chosen/offset, +1 padded
   sentinel row) and verify all chosen indices/keep/widths at runtime; report candidate feature width/type (269 for both
   BUILD_CARD and PERFORM_BLUE_ACTION), STOP-chosen rows, and per-type coverage; do not claim `ml/arch_probe.py` is a
   candidate-token probe (it exists but is an old architecture/BCE A/B).
9. **No-silent-no-op table:** add the Stage 1 zero-menu/VOID rule, Stage 2 weight/seed/split/stream checks, Stage 3
   hand-identity/within-menu controls/STOP share/ranking falsifier, and exact KeyError-free checks for the new scripts;
   include `ml/weight_probe.py`/`ml/action_token_probe.py` as new and `ml/arch_probe.py` as existing.
10. **Timeline/cost honesty:** the clock table's Stage 3 ends at 4:00+ (soft budget); the 30-minute weight pilot is at
    the low end for 2.62 M rows × 1014 × 4 arms — state the memory/streaming plan and allowable overrun; confirm no new
    corpus/pack/layout and C: headroom (~188 GiB) with logs.
