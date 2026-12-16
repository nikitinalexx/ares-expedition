# Review 58 - round 27: the co-planner's plan (`docs/COPLAN_round27.md`)

Adversarial critic (METHOD 27/28), round 27. Read in full: `docs/COPLAN_round27.md`; `docs/COPLAN_round26.md`;
`docs/reviews/critic_coplan_round26.md`; `docs/LEDGER.md` rows L762-L799; `docs/METHOD.md`; `docs/DESIGN.md`; code
`ml/train_value.py`, `ml/cue_twin_common.py`, `ml/cue_twin_screen.py`, `ml/decision_audit_common.py`,
`ml/decision_value_audit.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`; artifacts
`C:/ares/runs/coplan26/v_cue_twin/{train_metrics.json,history.json,model.json,weights.bin}`,
`C:/ares/tmp/coplan26/{preflight.json,cue_twin_pilot.json,cue_twin_pilot.json.log,cue_twin_pilot.json.log.meta.json,train_cue_twin_run.log}`,
`C:/ares/bundles/zero_world/{RUN.json,models/value_3/*}`, `C:/ares/pack/{cycle8,world_ps0}/manifest.json`,
`D:/ares/tmp/names_2026-12a.json` (read-only), and read-only path/existence checks. No code, plan, ledger, training,
generation or cell was run or edited by the critic; this file is the only write.

**VERDICT: SIGNED WITH CHANGES (Stage 0 read-only preflight may proceed; Stages 1-4 are NOT signed as written until
the blocking changes below are incorporated).** The direction is the cheapest honest completion of round 26: a frozen-
parent A2 cue-Jacobian preservation term added to the same clip-aware score-twin fine-tune of `value_3`, on the same
two zero-lineage packs, with a fresh held-out game-disjoint screen, gate and single 4 k swap cell. The factual state
and round-26 numbers largely check out. However, three things are wrong or under-specified as written: (i) the new
`0.50` margin-point preserve bar is **neither necessary nor sufficient** for the locked A2 safety rule (the parent
member sits only `0.367` margin pts from the firing threshold on `heat_own`/`heat_op`), and the plan claims a "round-26
precedent" for A2-insufficient cues that does not exist in `cue_twin_screen.py`; (ii) the preserve loss / counter /
schema definitions leave silent-no-op and implementation-ambiguity gaps; (iii) the screen report schema ("disclosures")
and one Stage-2 log redirection and the Stage-4 champion-bricks anchor gate procedure are underspecified or known to
fail. All are fixable before the instruments are built.

---

## A. Verified state, artifacts, arithmetic and tooling

All checks below were done read-only against the actual files.

1. **Repository and zero_world state verified.** HEAD is `0a38e7ea35bbb525c5fb53af4dd2e321f3f4bd9c` (the plan's
   `0a38e7ea`); pre-existing dirty items are `M ml/gen_corpus.py`, deleted `TerraformingWindowUnitsTest.java`, and
   untracked historical docs plus `docs/COPLAN_round27.md`; no other worktree change. `C:/ares/bundles/zero_world/RUN.json`
   has the exact 16 flags (12 non-model + 4 model-path flags: `ares.agent.models`, `ares.agent.valueModel` with three
   comma paths, `ares.agent.valueModel.phase`, `ares.agent.valueModel.mulligan`), stored commit `fb944acb`, policy 14
   heads. Round-26 `preflight.json` records all model tree hashes/weights SHA as in §1.1 (value_1/2/3, phase, mulligan,
   policy); value/phase/mulligan metadata is `value_mlp`, obs 1282, hidden [512,256], clip 40, 791045 weights, hash
   `bb5a02d3f816b7bb`. `C:/ares/tmp/coplan27`, `C:/ares/runs/coplan27`, and
   `C:/ares/bundles/zero_world_cue_preserve` are absent today; `served_net1282`, `2026-12-12_ach1282/models`,
   `champion_nosell_l5/models`, `zero_world`, `cycle8` and `world_ps0` exist.

2. **Round-26 result verified exactly.** `C:/ares/tmp/coplan26/cue_twin_pilot.json` sha256 is
   `fb70ed7bf8a491c5cf0387822cc0a621ad8e740407edf830164745f23ee7179c`; verdict `CUE_TWIN_FILTER_REJECT`, code 3;
   16 conditions pass, only `S_collateral_A2_member` fails with new fires
   `[milestone_DIVERSIFIER_op, milestone_LEGEND_me, milestone_SPACE_BARON_me, milestone_SPACE_BARON_op]` against
   `parent_member_fires=[]`; `candidate_trio_fires=[]` = `parent_trio_fires=[]`. Candidate A1 means/CI, trio shifts,
   fit dR2/dAUC, pooled CIs and the A2 per-cue means/deltas all match §1.1 (e.g. `LEGEND_me` +1.3698 -> -0.7267,
   `SPACE_BARON_me` +1.5220 -> -0.5624, `DIVERSIFIER_op` -1.1701 -> +0.4825, `SPACE_BARON_op` -1.1103 -> +0.6079;
   max |delta| 3.6357 cycle8, 3.5301 world_ps0; all 32 cues status `ok`, 8000 sampled rows, games 2416/1585).
   `C:/ares/runs/coplan26/v_cue_twin/train_metrics.json` has `rows_train=3548053`, `rows_val=394870`, `games=54000`,
   `dropped_columns=268`, `best_epoch=1`, `val_r2=0.597`, `auc=0.9256`, `export_check=4.1866e-7`,
   `weightsSha256=4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b`, `cue_twins` saturated-train rows
   427100 / fraction 0.1203759; `history.json` (not a top-level `history` in `train_metrics.json`) has one epoch row with
   finite `twin_loss=0.00090014`, `twin_weight=50.0`. The plan's claim that "existing top-level fields (`history`, ...)"
   remain is inaccurate: round-26 stores history in `history.json`; the validator reads `metrics["history"]` if present
   else `history.json`.

3. **Held-out split and sampling verified.** Preflight records kept 2 619 207 (cycle8) + 1 323 716 (world_ps0) =
   3 942 923, heldout 262 427 (3 600 games) + 132 443 (1 801 games) = 394 870 = parent `v_world` `rows_val`, and
   cross-pack game-id overlap 0. In the round-26 screen report the minimum held-out count among the 10 cue types is
   3 600 (PICK_CORPORATION) / 1 801 (PICK_CORPORATION), confirming the plan's feasibility claim for 400 rows/type/pack
   (other non-cue types such as COLLECT_INCOME are smaller and excluded from sampling). Names length 1282,
   cols 727/728 exact, 11 milestone pairs at 1260..1281, resource indices 81/87/88/89/259/265/266/267 and scales
   121/393/83/200 verified.

4. **Round-26 trainer and screen capabilities verified.** `ml/train_value.py` has `--cue-twins`/`--cue-twin-weight`
   with locked-recipe validation, clip-aware per-row twin deltas, output-absent-before-`os.makedirs` checks, strict
   init-from metadata+SHA validation, conditional `cue_twins` metrics, and `fit_value(..., cue_twin=None)`. It has **no**
   `cue_preserve` argument or `--cue-preserve-a2`/`--cue-preserve-weight` flags yet, so those are genuinely new code.
   `--target-clip` is wired on the packed path (line 1525). `load_packed` zeroes `drop_columns` via `PackedObs`;
   dropped columns do not touch any A2 cue column or 727/728. `cue_twin_screen.py` has the 12 `V_*` ids, 17 `S_*` ids,
   game-cluster ratio bootstrap and paired delta-R2 bootstrap with the A2 rule `expected_sign*mean <= -0.25` and CI
   excluding 0 in the violating direction (`e=+1: ci_high<0; e=-1: ci_low>0`), firing only when both packs violate.
   **It does not VOID on an insufficient A2 cue**: `a2_safety` marks `per_pack_ok=False` and the cue is simply
   non-firing; only A1 own/op insufficient rows trigger `V_internal_bootstrap`. The plan's §3.2c "if any A2 cue status
   not ok -> VOID `V_internal_bootstrap` per round-26 precedent" is **factually wrong**; round 27 may adopt that
   stricter rule (because its preserve bar needs all 30 means), but must state it as a new round-27 validity rule and
   test it.

5. **Preserve loss formula and cost.** The perturbation units match the screen: resources use raw-observation
   `delta_obs = 1/scale` (mc 1/393, plants 1/83, heat 1/200, mc_income 1/121), milestones use `delta_obs = 1.0` with
   `base < 0.5` eligibility; model outputs are in margin/20 units, so `(cand_delta - parent_delta)^2` is consistent
   with MSE and twin units, and `weight=50` is comparable to `twin_weight=50`. With 3 548 053 train rows / batch 4096,
   there are 867 batches and the last batch has 917 rows (so `min(256, len) = 256` on every batch). A naive loop that
   calls `model(xb_sub)` and `parent(xb_sub)` inside all 30 cue iterations adds up to 120 small forwards per batch
   (30 candidate perturbed + 30 candidate base + 30 parent perturbed + 30 parent base), roughly 2-3x the main
   forward/backward work (56.5-59.4 s CUDA in round 26); it is still feasible within the 40-min time-box, and much
   cheaper if the base logits/parent base are computed once per batch and the 30 perturbations are stacked or looped
   without redundant base passes. The plan must pin that implementation and require a timing/RSS observation.

6. **Gate/cell/anchor tooling verified, with one known Stage-4 defect.**
   - `brick_gate.py C:/ares/bundles/zero_world_cue_preserve --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9
     --champion C:/ares/bundles/2026-12-12_ach1282/models` is the same contract as previous zero-lineage cycles; the
     candidate keeps zero_world's 9-lap policy and 14 heads, value_3 `data` is `cycle8,world_ps0` (three distinct
     corpora: cycle7 / cycle8 / cycle8,world_ps0), games 54000 >= 18000, masked 268. No `--gate-off`/`--extra-mask`.
   - `league_run.py --axis bundle --pairs a:b --swap --games 2000 --seed ... --members a=...,b=... --out DIR` runs both
     directions with the same seed, gates `a` strictly against `b`'s models and `b` leniently (own-corpus proof only),
     and `check_swap_pair` computes `a_forward`, `1 - reverse aScore`, pooled `p` and refuses direction gap > 5 pts.
     `--games 2000` per direction = 4 000 pooled; PASS `p >= 0.520` and normal 95 % CI low > 0.500, NULL `< 0.515`,
     else INCONCLUSIVE is consistent. **Caveat:** `run_cell` silently `skip (done)`s a direction whose JSON already
     exists in `--out` (and `main` calls `os.makedirs(out, exist_ok=True)`), so pre-existence checks must cover the
     entire output directory and both direction JSONs/logs, not only the directory name/log redirection.
   - **Champion-bricks anchor defect:** the Stage-4 command
     `league_run --pairs zero_world_cue_preserve:champion_nosell_l5 --swap ...` runs the reverse direction with
     `champion_nosell_l5` as the strictly gated `a`; L765 documented that the champion control bundle cannot pass the
     strict distinct-corpora gate (its remapped value_2/3 have no `data` proof) and the 4 k champion anchor was run
     with a declared `--gate-off` for the ruler side. The plan's command will exit in the reverse gate, and the plan
     simultaneously says "no `--gate-off` anywhere". This is Stage-4 report-only, but must be fixed so the conditional
     anchor does not fail unexpectedly (see Required change 4).
   - `bundle_vs_network.py` supports `--opponent RANDOM`, `--games`, `--concurrency`, `--seed`, `--out`; it does not
     write a separate log and its JVM overwrites `--out`; external pre-existence checks + redirection are the right
     workaround. Its net-count guard expects `[3]` from the bundle's `ares.agent.valueModel` flag (3 value paths).

---

## B. Scientific judgment and owner constraints

1. **Primary is acceptable with honest framing and after the blocking fixes.** It uses only the two zero-lineage
   self-play packs, writes C: only, makes no Java/engine/layout/model-format/deployed-flag change, keeps pure-Java
   inference untouched, uses no champion/NETWORK/served data or models as teacher/corpus (those are gate/ruler only
   after the offline screen), places no `--gate-off`/`--extra-mask` on any candidate cell, runs one cell at a time with
   no generation/training during a cell, pre-registers fresh seeds and bars, keeps the regression suites, and ends
   every closure/null with named RULE ZERO attempts (the type-focused `SELL_CARDS_LAST_ROUND` / `DRAFT_CARDS` /
   `PERFORM_BLUE_ACTION` live decision pilot first, residual-target model, trio-wide preservation, blue STOP outcome
   validation, priced owner constraint change). The value-Jacobian preservation term is an offline training regularizer
   on a deployed learned MLP, not a deployed hand-written rule.

2. **Honesty / owner skepticism:** the plan correctly says it adds no new games, teacher, corpus or observational
   information; it is a same-corpus offline counterfactual-sensitivity regularizer on `value_3`, and the motivating
   audit was in-sample/standalone-forward. It labels the play-gain prior low-moderate and ranks the type-focused live
   lever as the first non-twin next attempt. Two additions are needed: (a) say plainly that round 27 **is a direct
   repair of round 26's single failed A2 condition**; the preserve weight `50.0`, the 256-row subset and the `0.50`
   margin-point bar are hand-set pre-registered values (50 mirrors the twin weight; 0.50 is 7.3x below the observed
   worst round-26 delta 3.64 and was chosen after seeing round 26), not independently tuned or validated; (b) state
   that round-27 candidate differs from the round-26 candidate only by this preserve term (same init `value_3`, same
   seed/batches/lr/twin weight) and that a FILTER_REJECT ends the round with no retune. The claim "the parent derivative
   is a function the candidate can preserve exactly while changing only the two score-column derivatives" should be
   softened to "has enough parameters that the constraint is not structurally contradictory; trade-off against repair
   and fit is the measured risk".

3. **A note on effective cue weighting (mechanism honesty):** `L_preserve` is a mean of squared output-unit
   derivative differences. Because milestone perturbations are `delta_obs=1.0` while resource perturbations are
   `1/393..1/121`, the squared resource terms are ~10^-6 versus ~10^-2 for milestones; the nominal "equal weight per
   active cue" is in loss units, but gradient/kernel pressure is dominated by the 22 milestone cues. That is acceptable
   for the locked bar (resource shifts in round 26 were only 0.04-0.08 margin pts, far below 0.50), but the plan should
   disclose it rather than imply all 30 cues receive equal numeric pressure.

---

## C. Blocking defects and required precision

### C.1 Preserve loss definition, implementation, silent-no-op and cost (blocking)

1. **Counters and per-cue activity are underspecified.** §3.2a pins keys `active_cue_terms` and `active_cue_rows` but
   not their exact formulas, and only requires each `> 0`. Pin:
   `active_cue_terms = sum over batches of #{c : n_eligible(c, batch_sub) > 0}` and
   `active_cue_rows = sum over batches, active c of n_eligible(c, batch_sub)`. Record (or test from a reproducible
   fixture) that **all 30 cues are active with > 0 eligible row-evaluations** across the epoch, not only the sum; with
   256 random rows/batch this should hold with certainty, and a per-cue zero means that cue's preservation is a silent
   no-op (METHOD 4). Also require at least one active cue in every batch (refuse/raise if zero active, never divide by
   zero or silently skip the term). `batches` must be computed/validated as 867 and `rows_per_batch=256` enforced on
   every batch (min(256, len) is 256 here; pin the last-batch behavior).

2. **Pin the exact differentiable path and refusals.** State explicitly that:
   - `sub = slice_[:min(256, len(slice_))]` is taken from the same seeded permutation batch (no extra RNG draw);
   - `xb_sub` is the float32 tensor from `obs[sub]` (raw units, before model mean/std/clip/drop; dropped cue columns are
     validated disjoint), `x_pert = xb_sub.clone(); x_pert[:, idx] += float32(delta_obs)`;
   - for each cue, `cand_delta` is computed with **gradient enabled through both `model(x_pert)` and the base
     candidate forward** (reusing `logits[:n_sub]` from the batch's base forward is equivalent and must be stated and
     tested); `parent_delta` is computed under `torch.no_grad()` with the frozen parent in eval mode;
   - for milestones, eligibility is `xb_sub[:, idx] < 0.5` and masking is applied to both candidate and parent
     derivatives before the mean; resources are all-true; `term_c = mean((cand_delta - parent_delta)^2)` over eligible
     rows; `L_preserve = mean(term_c over active cues)`;
   - `preserve_loss` recorded in history is the **pre-weight** mean (same convention as round-26 `twin_loss`), finite
     >= 0, with `preserve_weight=50.0`; validation rows never enter any preserve term (and validation loss remains
     real-row MSE only).

3. **Frozen parent assertion is tautological as written.** "Clone the initialized model into a frozen parent copy ...
   assert maximum absolute parameter difference from the initialized model is 0" compares a clone to itself. Require
   the assertion to compare the parent copy's `w1,b1,w2,b2,w3,b3,mean,std` (and clip) against the loaded `init_from`
   source parameters (`load_exported_value(LOCKED_INIT_FROM)`) **and** against the model's parameters before the first
   step, all exactly 0; require a test that a corrupted/mutated parent copy fails loudly.

4. **Efficiency/timing.** Do not recompute `model(xb_sub)`/`parent(xb_sub)` inside the 30-cue loop; reuse base
   candidate logits and compute parent base once, and either stack the active cue perturbations into one batched
   forward per model or pin the loop cost. Require a measured timing/RSS line in the training log or a tiny smoke
   before the locked run; the 40-min Stage-2 time-box is adequate if this is done. Memory of a stacked
   `[30*256,1282]` float32 tensor is ~39 MB; pin that the implementation does not materialize a large graph over
   the full 4096-row batch for preserve.

### C.2 The `0.50` preserve bar is not an A2-safety guarantee; fix statistic, claims and precedence (blocking)

Measured on the round-26 held-out screen, the parent `value_3` member's distance from the A2 firing boundary
(`e*mean + 0.25`, positive means safe) is only:
`heat_own` world_ps0 +0.1173 (safety 0.3673), cycle8 +0.1226 (0.3726); `heat_op` -0.1215/-0.1292 (0.3715/0.3792);
`mc_own` +0.1379/+0.1418 (0.3879/0.3918); `mc_op` -0.2138/-0.2225 (0.4638/0.4725); parent trio similar
(`heat_own` safety ~0.377-0.383). Therefore:
- A candidate can **pass** `max_c |mean_cand - mean_parent| <= 0.50` and **still fire** an A2 cue: e.g. `heat_own`
  moving from +0.1173 to -0.3827 (delta -0.50) satisfies `e*mean <= -0.25` with CI high < 0 (the CI width is ~0.002),
  so `S_collateral_A2_member` fails while the preserve bar passes. The same holds for `mc_own`, `heat_op`, `mc_op`.
- A candidate can **fail** the preserve bar while being A2-safe: a milestone derivative moving >0.50 in the safe
  direction (e.g. `ENERGIZER_me` +3.95 -> +3.2) fails the bar without creating a fire, and could even be an
  improvement.
The plan must stop implying the preserve bar guarantees A2 safety. Require:
1. **Conjunctive design stated:** round-26's 16 conditions (especially `S_collateral_A2_member/trio`) remain the
   safety gate; the new bar is an additional derivative-preservation condition, not a replacement or proof of safety.
2. **Exact statistic pinned:** per pack, over all 30 A2 cues with `status=="ok"`,
   `max_c |mean_cand_member(c,pack) - mean_parent_member(c,pack)| <= 0.50` margin points, where means are the screen's
   eligible-row ratio-bootstrap point estimates for `candidate_value_3` vs `parent_value_3` (not per-row max, not CI
   endpoints, not cross-pack max). Report in `a2_safety.member_delta_vs_parent.{cycle8,world_ps0}`: per-cue
   `{parent_mean, candidate_mean, delta, abs_delta, n_rows, n_games, parent_ci, candidate_ci}`, `max_abs_delta`, and
   `argmax` cue; boundary test exactly 0.50 passes and >0.50 fails per pack.
3. **Correct the "round-26 precedent" falsehood:** `cue_twin_screen.py` treats an insufficient A2 cue as non-firing and
   VOIDs only A1 insufficient rows. If round 27 requires all 30 A2 cues `ok` to evaluate the max-delta bar, state a
   new validity rule `V_internal_bootstrap` (or a dedicated `V_*`) for any A2 `status != ok`, with precedence VOID >
   FILTER_REJECT > GO, fixture tests, and a declared value for how the bar is reported on VOID (no valid report).
4. **Honest report wording:** state in the screen output/disclosures that the 0.50 bar is a pre-registered
   preservation bound, not a necessary/sufficient condition for A2 non-firing; `S_collateral_A2_*` is the fire gate.

### C.3 Schema pinning: train_metrics and screen report (blocking for implementation unambiguity)

1. **`train_metrics.json` schema:** correct the plan's statement that top-level `history` is an existing field -
   round-26 metrics has no top-level `history`; history is `history.json`, with a one-row list. Pin:
   - when `--cue-preserve-a2` is off: exact round-26 keys unchanged (21 config keys; no `cue_preserve_a2`,
     `cue_preserve_weight`, `cue_preserve`; history row has `twin_loss`/`twin_weight` and no preserve keys); weights
     bit-identical on a tiny fixture; test this explicitly for both `--cue-twins` and no-twin legacy paths.
   - when on: config is the round-26 21 keys plus exactly `"cue_preserve_a2": true` and `"cue_preserve_weight": 50.0`
     (total 23); top-level `cue_preserve` has exactly the 20 keys in §3.2a; pins `rows_per_batch=256`, `batches=867`,
     `train_rows=3548053`, `val_rows=394870`, full parent path/hash, exact mode/target_policy/row_selection/delta_policy/
     eligibility strings, counters with the exact formulas from C.1 and per-cue activity evidence. Pin `history.json`
     row contains finite `twin_loss>=0`, `twin_weight==50.0`, `preserve_loss>=0` (pre-weight), `preserve_weight==50.0`,
     and `best_epoch==1`. Pin full 64-char round-26 candidate SHA
     `4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b` in the excluded-known set.
2. **Screen report schema:** replace the vague "disclosures (held-out, in-sample, offline-regularizer; ...)" with
   exact required top-level keys and exact disclosure strings, mirroring round-26's `validate_screen_report`:
   `type:"cue_preserve_screen"`, `schema:"cue_preserve_screen_v1"`, `verdict`, `code`, exact `heldout_disclosure`,
   `in_sample_disclosure`, `offline_regularizer_disclosure` (each with explicit same-corpus/no-new-data wording),
   `liveness` (all 12 `V_*` true), `candidate` (path/weightsSha256/tree_sha256/metrics_checks/weights_distinct_known),
   `parent_models`, `sampling` (packs, rows_per_type=400, seed=47110, types, rows_per_pack, heldout_fraction, games_per_pack,
   per_type_heldout_counts), `fit_scope` exact text, `cue_audit` (step_table/cues/expected_clipped_target_derivative),
   `fit` (cycle8/world_ps0/pooled, delta_member/delta_trio, bootstrap CIs/means, clusters_G), `a2_safety` (parent/candidate
   member/trio fires, `series_means_cis`, and the exact `member_delta_vs_parent` schema of C.2), `gates`
   (`conditions` length 19 with exact `{id,passed,value,bar}` order, `fires`, `condition_order`), `bootstrap` exact
   block (`cue_seed=47120`, `fit_seed=47121`, `n_resamples=4000`, `cluster:"game"`, `percentile:[2.5,97.5]`,
   `insufficient_consumes_draw:false`, exact `rng_order`), `power_disclosure`, `hashes` (exact keys including candidate
   train_metrics/model_json/weights, parent metadata, pack manifests, names), and exact verdict/code mapping
   (`CUE_PRESERVE_GO`/0, `CUE_PRESERVE_FILTER_REJECT`/3, VOID/1). Pin log/meta behavior: round-26 writes `<out>.log`
   and `<out>.log.meta.json` only after a valid report; on VOID no report/log/meta, temp removed, pre-existing sentinel
   untouched. `validate_screen_report` truth table must cover missing/extra keys, wrong condition order/ids, wrong
   code/verdict, wrong disclosure text, NaN/Inf, and `member_delta_vs_parent` schema. Candidate validator must reject
   legacy round-26 schema, missing preserve keys, wrong counters/parent hash/weight, history predict keys, and a
   candidate whose SHA equals parent/known/round26.

### C.4 Ops/path/command contradictions (blocking/required)

1. **Stage-2 screen log missing:** §3.1 lists `cue_preserve_screen_run.log` in the absent-target list, but the Stage-2
   screen command has no `> C:/ares/tmp/coplan27/cue_preserve_screen_run.log 2>&1` redirection. Add the redirection
   (and assert absent before running), or remove the log from the target list; pin which.
2. **Trainer out path:** under `--cue-preserve-a2`, lock `--out` to the canonical
   `C:/ares/runs/coplan27/v_cue_preserve` (or at least require absolute C: path under `C:/ares/runs/coplan27/` and
   absent before creation), matching the screen's locked `RUN_DIR`; a typo path currently trains elsewhere and then
   the screen refuses after the spend. Test refusal before output creation.
3. **Whole-cell output pre-existence:** require the entire output directories (`cue_preserve_cell_4k`,
   `cue_preserve_confirm_4k`, `cue_preserve_anchor_champion_bricks`), both direction JSONs, their `.log`s, and any
   `members*.json` absent before each `league_run` call; `league_run` silently skips existing direction JSONs and
   `os.makedirs(..., exist_ok=True)`. Same for RANDOM outputs (already planned externally) and include the output
   directory check in preflight/Stage-3/4 logs.
4. **Stage-4 champion-bricks anchor:** fix the known L765 gate refusal. Either (a) run only the forward direction
   `zero_world_cue_preserve` vs `champion_nosell_l5` without `--swap` (candidate strictly gated, ruler as opponent),
   or (b) declare `--gate-off` **only on the ruler-side reverse anchor** with the explicit L765 justification and never
   on the candidate cell. Record actual games/directions honestly; do not simultaneously promise "no `--gate-off`
   anywhere" and issue a swap command whose reverse is documented to fail. This is report-only Stage 4; the candidate
   cell, confirm, brick gate and RANDOM sanity must still use no `--gate-off`/`--extra-mask`.
5. Build-script contract: ensure the partial-bundle archive destination
   `C:/ares/tmp/coplan27/zero_world_cue_preserve_partial_attempt<N>` is asserted absent and only the newly created
   bundle is moved (never delete/overwrite a pre-existing bundle); same for partial trainer run dir. The plan already
   states most of this; pin the destination-absent check.

---

## D. What the plan gets right

- Correct locked state, HEAD/stored commit, hashes, pack/heldout counts, and round-26 result; no use of the round-26
  candidate as parent/init; round-26 frozen artifacts untouched; fresh screen seeds 47110/47120/47121 and fresh
  cell/confirm/anchor seeds 47133-47136; no new packs/generation/teacher/corpus; C:-only, <~170 MB retention.
- Correct A1/A2 cue table indices/scales/deltas and eligibility matching `cue_twin_common.cue_table()`; clip-aware
  round-26 twin term preserved exactly; output-unit consistency; equal active-cue mean with no extra RNG draw; first
  256 rows of each seeded batch; frozen parent in `no_grad`/eval; validation loss real-row MSE only.
- Correct loud-refusal philosophy (`--cue-preserve-a2` requires `--cue-twins`; preserve weight finite exactly 50.0;
  non-zero preserve weight without flag refused; round-26 locked checks unchanged; all validation before `os.makedirs`;
  `--out` absent; legacy schema bit-identical when off).
- Correct screen structure: torch-free new modules; held-out game-disjoint 10 cue types, 400/type/pack = 8000 pooled;
  12 `V_*` + 19 `S_*` ids in order; round-26 bars unchanged; new per-pack preserve bar; full A2 means/CIs and firing
  sets; clustered bootstraps with locked seeds/order; VOID/FILTER_REJECT/GO separation; candidate distinct from all
  five zero_world hashes + round26; atomic report/log/meta; refusal of existing outputs/prefix escapes.
- Correct conditional pipeline: GO -> bundle (GO-gated, refuses existing, asserts only value_3 changed, zero_world
  untouched) -> brick gate without bypass -> RANDOM sanity pins seeds 47130/47131 and external out checks -> one 4 k
  pooled swap cell seed 47133 with PASS >=0.520 & CI low >0.500, NULL <0.515, else INCONCLUSIVE; confirm 47134 only
  after PASS; anchors 47135/47136 report-only; one cell at a time; no training/generation during cell; regression
  suites kept green with honest frozen-dir test exclusions.
- Correct RULE ZERO handover and low-moderate play prior; named next attempts (type-focused live decision pilot first,
  residual-target model, trio-wide preservation, blue STOP validation, priced constraint change); no endpoint.

---

## E. Required changes before Stage 1+ implementation (blocking unless marked)

1. **Pin preserve loss implementation and no-silent-no-op checks (blocking; C.1).** Exact formulas for
   `active_cue_terms`/`active_cue_rows`; require all 30 cues active >0 (record per-cue activity or assert), at least
   one active cue per batch; pin reuse of base candidate logits/parent base once, grad path through candidate
   perturbed+base, `no_grad` parent, float32 raw δ before normalization, milestone mask `base<0.5`, masked means,
   pre-weight `preserve_loss` in history, val exclusion; assert parent copy equals loaded `init_from` source
   weights/mean/std/clip (not a clone tautology); require efficient batched/loop implementation and a timing/RSS
   observation inside the 40-min box; disclose that milestone cue terms numerically dominate the loss units.
2. **Fix the preserve bar definition and claims (blocking; C.2).** Pin the exact per-pack statistic
   `max_c |mean_cand_member(c,pack) - mean_parent_member(c,pack)| <= 0.50` margin points over the 30 A2 cues' screen
   means; report full per-cue parent/candidate mean/CI/delta/abs_delta/n_rows/n_games + `max_abs_delta` + `argmax`;
   boundary tests at exactly 0.50 per pack; state that the bar is **neither necessary nor sufficient** for A2
   non-firing (parent `heat_own` is only 0.367 margin pts from firing) and that `S_collateral_A2_member/trio` remain
   the safety gate; correct the false "round-26 precedent" claim for insufficient A2 cues and pin the new round-27
   rule (all 30 A2 cues `ok` or VOID `V_internal_bootstrap`) with tests and precedence.
3. **Pin both schemas and validators (blocking; C.3).** Correct "top-level `history`" (history is `history.json`);
   pin exact round-27 `config` (23 keys when preserve on; exact 21 when off), `cue_preserve` 20-key object with exact
   counter formulas, `history.json` row fields, full 64-char excluded round-26 SHA; pin exact screen report top-level
   keys and disclosure strings (no vague "disclosures"), exact `member_delta_vs_parent`, `bootstrap`, `sampling`,
   `fit_scope`, `hashes`, `gates` condition ids/order/value/bar, log/meta behavior on VOID; truth-table tests for
   every field, legacy schema rejection, and candidate distinctness from all six hashes.
4. **Fix ops paths and commands (blocking/required; C.4).** Add the missing `cue_preserve_screen_run.log` redirection
   (or remove from absent list); lock trainer `--out` canonical under `C:/ares/runs/coplan27/v_cue_preserve`; require
   whole output directories and direction JSONs/logs absent before every league cell/confirm/anchor (avoid
   `league_run` silent skip); fix the Stage-4 champion-bricks anchor to forward-only or declared ruler-side
   `--gate-off` with L765 justification (never on candidate cell); assert absent partial archive destinations.
5. **Complete tests and pre-use gate (required).** Add tests for: per-cue active counters/all 30 cues active; parent
   copy vs `init_from` source; preserve_loss pre-weight/val excluded; refusals (flag combinations, preserve weight
   nonfinite/!=50, existing out, locked recipe deviations, bad init-from) with output path absent; legacy non-twin and
   cue-twin schemas/weights bit-identity; screen candidate rejection matrix (legacy/missing preserve/wrong counters/
   wrong parent hash/weights distinct); VOID vs FILTER_REJECT precedence incl insufficient A2 cue; 0.50 boundary and
   A2 fire truth table; VOID leaves no report/log/meta/temp; no-torch import guard; heldout_mask exactness; atomic
   output/prefix guards; keep all listed Java/Python suites green with honest frozen-dir exclusions.
6. **Honest framing (required).** Add to §1.2/screen output that round 27 is a direct same-corpus repair of round 26's
   failed A2 condition; preserve weight 50 / 0.50 bar / 256 rows are hand-set pre-registered choices (not tuned);
   round-27 differs from round-26 only by the preserve term; both bars are conjunctive; low-moderate play prior;
   FILTER_REJECT ends this round with no retune; RULE ZERO next attempts named; soften "can preserve exactly" to
   "not structurally contradictory, trade-off measured by the screen".

## The one number

**The round-27 preserve term is feasible and correctly scaled in margin/20 output units, but its pre-registered `0.50`
margin-point max-A2-delta bar is not an A2-safety proof: the parent member `heat_own` sits only `0.367` margin pts
above the locked firing threshold (`e*mean <= -0.25`, CI excludes 0), so a `-0.50` shift passes the preserve bar and
fires `S_collateral_A2_member`; the 17 round-26 conditions, including `S_collateral_A2_member/trio`, must stay
enforced conjunctively and the plan's "round-26 precedent" for insufficient A2 cues must be corrected.**
