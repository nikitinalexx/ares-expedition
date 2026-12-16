# COPLAN round 27 (revised after Review 58) - the zero lineage: collateral-preserving clip-aware score-twin repair of ONE value member (`value_3`), held-out game-disjoint pre-screen, brick gate, and one 4 k pooled A/B-swap cell (16/12)

Co-planner proposal for the adversarial critic and the main agent, revised after Review 58
(`docs/reviews/critic_coplan_round27.md`; every blocking/required change E1-6 / C.1-C.4 is incorporated below). This plan
is built jointly under the owner's self-play-only, new-information/mechanism-first, cheap-pilot-before-large-spend rules
and the owner's demand for real strength gains rather than same-data tweaks. Per METHOD 27/28 the main agent implements
only after the critic signs this revision. Per Review 58, Stage 0 read-only preflight may proceed; Stages 1-4 require
sign-off on this revised file. The co-planner edited no code, ledger, test, model, bundle, training, generation or cell;
this plan file is the only write.

**Withdrawn / not proposed here:** any V-gap STOP teacher or KD repair (L797); a read-only audit-only round; policy
listwise distillation / policy-loop repeats (L791, saturated); true-mask single-brick repeats (L787-L790); fresh
corpus/world/league treadmill without a new mechanism and pre-screen (L792/L793); any new deployed hand-written rule or
generator-only flag; any champion/NETWORK/served model or data as teacher/corpus (gate/ruler only after the offline
screen); any Java/engine/layout/model-format change; any post-hoc retuning of lr/weight/seed/rows/sample/bars after a
FILTER_REJECT; no `--gate-off` / `--extra-mask` on candidate cells (and no `--gate-off` anywhere in this revision; the
Stage-4 champion anchor is forward-only); no model/bundle/pack deletion; no D: writes; no push to `main` or served-
player/bundle edits.

---

## 1. State read, new information, mechanism, prior

### 1.1 State verified for this plan (read-only)

- Best zero-lineage player unchanged: **`zero_world` 58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (L762); **43.24 %
  [42.16, 44.33]** vs frozen `champion_nosell_l5` bricks at 4 000/direction (L765); served champion 66.3 %. Search=off
  15.8 %, sell=true 0.8 % (L762). `zero_world` exact 16 flags, stored commit `fb944acb`, repo HEAD at plan time
  `0a38e7ea` (full `0a38e7ea35bbb525c5fb53af4dd2e321f3f4bd9c`; record actual implementation HEAD/source-diff hash in meta;
  keep `zero_world_stored_commit=fb944acb`). Model tree hashes: value_1 `47408ad3d8dbe26a`, value_2
  `7cc7ce88f97ffd06`, value_3 `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan `7ea08f1e7264ec3a`, policy
  `0b0b921b7f7b06f5`; weightsSha256 value_1 `0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831`,
  value_2 `18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249`, value_3
  `7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378`, phase
  `06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7`, mulligan
  `6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478`. All five value/phase/mulligan nets:
  `value_mlp`, obsSize 1282, hidden [512,256], clip 40.0, weightsCount 791045, observationHash `bb5a02d3f816b7bb`.
- Zero-lineage packs only: `C:/ares/pack/cycle8` 36 000 games, kept 2 619 207/raw 2 825 738, heldout 262 427 rows
  (3 600 games), saturated |margin|>=60 0.07888; `C:/ares/pack/world_ps0` 18 000 games, kept 1 323 716/raw 1 422 675,
  heldout 132 443 rows (1 801 games), saturated 0.20191. Total kept 3 942 923, heldout 394 870 = parent `v_world`
  rows_val; 54 000 games; cross-pack game-id overlap 0; both obs1282/hash bb5a02d3f816b7bb/layout 2026-12a, no
  SELL_CARDS. `D:/ares/tmp/names_2026-12a.json` read-only 1282 names, score columns 727/728.
- **Round 26 mechanism result (L799; artifacts frozen under `C:/ares/tmp/coplan26/` and
  `C:/ares/runs/coplan26/v_cue_twin`):** the clip-aware paired score-twin fine-tune of `value_3` trained cleanly
  (59.4 s cuda, exit0, weightsSha `4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b`, export_check
  4.1866e-7, val_r2 .597, AUC .9256, twin_loss .00090014, twin_weight 50.0, saturated train rows 427 100 = 12.0376 %;
  `train_metrics.json` has 22 `config` keys and NO top-level `history`; history is `history.json`, one-row list).
  Held-out game-disjoint screen (`ml/cue_twin_screen.py`, seed 46110, 400 rows/type x 10 types/pack = 4 000/pack,
  8 000 pooled, B=4000, seeds 46120/46121; report `C:/ares/tmp/coplan26/cue_twin_pilot.json`, sha256
  `fb70ed7bf8a491c5cf0387822cc0a621ad8e740407edf830164745f23ee7179c`, 128 668 B) exited **3 `CUE_TWIN_FILTER_REJECT`
  on ONE condition `S_collateral_A2_member`; all 16 other conditions passed**. Candidate A1 own/op derivatives
  +0.8188 CI[+0.8119,+0.8255] / +0.7689 CI[+0.7590,+0.7773] (cycle8/world_ps0), op -0.8280 CI[-0.8344,-0.8212] /
  -0.7739 CI[-0.7829,-0.7650]; trio shifts +0.192/+0.179 own, -0.191/-0.177 op; member fit dR2 +0.00549/+0.00943,
  dAUC -0.00242/-0.00178, pooled dR2 +0.00801 CI[+0.00500,+0.01077]; trio dR2 +0.00303/+0.00513, pooled +0.00438
  CI[+0.00340,+0.00529]. **All 30 A2 cue derivatives of the candidate member changed materially** (resource/income
  ~0.04-0.08 margin pts, milestones ~1.0-3.6; worst |delta| 3.6357 cycle8 / 3.5301 world_ps0), producing four new member
  A2 fires `[milestone_DIVERSIFIER_op, milestone_LEGEND_me, milestone_SPACE_BARON_me, milestone_SPACE_BARON_op]`
  against `parent_member_fires=[]`; the trio did not fire (`candidate_trio_fires=[]`, other two members unchanged).
  Per the locked rule no bundle/gate/cell/confirm/anchors were run; `zero_world` untouched.
- Reading of round 26: the clip-aware twin mechanism is trainable and generalizes on held-out games for the A1 score
  columns and slightly improves held-out fit; it failed member-level safety on the 30 A2 directions because the loss
  constrained only columns 727/728. **Round 27 is a direct, same-corpus repair of round 26's single failed A2 collateral
  condition**: it differs from the round-26 candidate only by adding the frozen-parent A2 cue-Jacobian preservation
  term (same init `value_3`, same seed/batches/lr/twin weight).

### 1.2 New information and mechanism (honest scope)

**What this objective is, stated honestly:** like round 26, this adds **no new games, no new teacher, no new corpus,
no external opponent, and no new observational information**. It is an offline hand-specified counterfactual-sensitivity
regularizer on one deployed learned MLP (`value_3`, initialized from `zero_world/models/value_3`), trained on the same
54 000-game zero-lineage corpus (cycle8 + world_ps0). The motivating audit was in-sample for at least one member and
measured standalone decision-state forwards, not the live symmetric search score. The score perturbation is an
off-manifold counterfactual assumption (current VP is redundant with other encoded state and the test-time continuation
is held fixed), not an exact game-semantics identity. **The preserve weight `50.0`, the 256-row per-batch subset, and the
`0.50` margin-point preserve bar are hand-set pre-registered choices, not independently tuned or validated:** `50.0`
mirrors the locked twin weight; `0.50` was chosen after seeing round 26 and is 7.3x below the observed worst round-26
delta (3.64). A FILTER_REJECT ends this round with no retune.

**Objective (locked):** keep the round-26 clip-aware paired score-twin term exactly, and add a frozen-parent A2
Jacobian-preservation term over all 30 non-target cue directions from the round-25/26 cue table. For a state `x`,
parent `f_p` = frozen `C:/ares/bundles/zero_world/models/value_3` (same mean/std/clip 40, eval, no grad), candidate `f`,
raw label `m` (margin points), `L = target_clip * margin_scale = 60`:

```
L_mse      = mean((f(x) - clip(m, -L, L)/20)^2)

Δ_own(m)   = (clip(m+1, -60, 60) - clip(m, -60, 60))/20      # raw col 727 += 1
Δ_op(m)    = (clip(m-1, -60, 60) - clip(m, -60, 60))/20      # raw col 728 += 1
L_twin     = mean((f(x+e727) - f(x) - Δ_own(m))^2)
           + mean((f(x+e728) - f(x) - Δ_op(m))^2)

# 30 A2 cues c, same ids/order/steps/eligibility as the screen cue_table:
#   8 resource/income: own/op mc (idx 87/265, scale 393, δ=1/393),
#                      plants (88/266, scale 83, δ=1/83),
#                      heat (89/267, scale 200, δ=1/200),
#                      mc_income_plus_tr (81/259, scale 121, δ=1/121); all rows eligible
#  22 milestones: own/op of the 11 MILESTONE_NAMES at cols 1260..1281, δ=1.0;
#                 eligible rows where base x[:, col] < 0.5
# For each training batch, sub = slice_[:min(256, len(slice_))] (no extra RNG draw):
#   candidate-base logits reused as logits[:len(sub)] from that batch's base forward;
#   parent-base logits computed ONCE per batch under torch.no_grad() on xb_sub;
#   for each active cue c (n_eligible > 0): x_pert = xb_sub.clone(); x_pert[:, idx_c] += float32(δ_c);
#     cand_delta = f(x_pert) - f(xb_sub)   (gradient enabled through both candidate perturbed and base)
#     parent_delta = f_p(x_pert) - f_p(xb_sub)   (torch.no_grad(), frozen parent, eval)
#     mask_c = all-true for resource cues; xb_sub[:, idx_c] < 0.5 for milestone cues
#     term_c = mean over mask_c of (cand_delta - parent_delta)^2
#   L_preserve = mean(term_c over active cues c)
```

- **Exact implementation (blocking, efficient):** reuse candidate base logits `logits[:n_sub]` from the batch base
  forward (equivalence to a separate `model(xb_sub)` forward is unit-tested); compute parent base once per batch; build
  one stacked `[K*n_sub, 1282]` float32 tensor of the active-cue perturbations (max 30*256 rows ~39 MB) and run one
  candidate perturbed forward (grad) and one parent perturbed forward (`no_grad`), reshape `[K, n_sub]`, apply masks,
  then compute per-cue masked means. Do NOT recompute `model(xb_sub)`/`parent(xb_sub)` 30 times, and do NOT materialize
  a preserve graph over the full 4096-row batch. `xb_sub` is the float32 tensor of raw observation rows `obs[sub]`
  before model mean/std/clip; `x_pert[:, idx_c] += float32(delta_obs)` is applied in raw float32 before normalization.
  The candidate base gradient path must be live; parent forwards use `torch.no_grad()` with the frozen parent in eval
  mode. `L_preserve` uses equal weight per active cue in loss units.
- **Milestone dominance disclosure:** because resource perturbations are `1/393..1/121` while milestone perturbations
  are `1.0`, the squared resource derivative errors in output units are ~`(1/scale)^2` smaller (roughly 1e-4 to 1e-6 of
  milestone squared errors); the nominal equal-per-active-cue mean is therefore numerically dominated by the 22
  milestone cues, though resource shifts also receive some pressure. The screen's `0.50` max-delta bar covers both
  classes; this weighting is disclosed, not hidden.
- **Why this can work:** a 512x256 MLP has enough parameters that preserving the 30 A2 derivative directions while
  changing the two score-column derivatives is **not structurally contradictory**; whether the trade-off against A1
  repair and fit is acceptable is exactly what the held-out screen measures. It cannot be a silent no-op: all 30 cue
  indices/scales/eligibility are validated at startup, the frozen parent copy is asserted equal to the loaded `init_from`
  source weights/mean/std/clip and to the candidate pre-step values, per-cue activity counters must show all 30 cues
  active with >0 row-evaluations and >=1 active cue per batch, `L_preserve` is recorded pre-weight in `history.json`,
  and the held-out screen measures every A2 cue independently.
- **Locked treatment:** init-from `value_3` (`7fe7c243...`), same packs (cycle8, world_ps0), same recipe (target margin,
  target-clip 3.0, margin-scale 20.0, hidden [512,256], scale max99, clip 40, epochs 1, batch 4096, lr 3e-4,
  weight-decay 1e-3, val-fraction 0.1, rows-per-game 0, seed 1, drop-prefix cards:in_my_hand_, 268 dropped columns,
  optimizer adam, momentum 0.9, stats random), twin weight 50.0, preserve weight 50.0, 256 preserve rows/batch. Under
  `--cue-preserve-a2`, `--out` is locked to canonical `C:/ares/runs/coplan27/v_cue_preserve` and must be absent. No
  lr/weight/seed/slot/rows retune in this round; FILTER_REJECT ends the round's pipeline.

**Questions the round answers:** does adding frozen-parent A2 cue-Jacobian preservation to the round-26 clip-aware
score-twin fine-tune (a) keep the candidate member's 30 A2 cue derivatives within the pre-registered bound and avoid
new A2 fires on held-out game-disjoint rows while repairing own/op VP sensitivity and preserving/improving held-out fit
(pilot GO), and if so (b) change zero-lineage live strength in one 4 k pooled A/B-swap cell vs `zero_world`?

**Slot locked:** `value_3` (same member as round 26; no slot search). All other five models byte-identical.

### 1.3 Prior and honest risks

- **Prior for pilot GO: moderate-to-good.** Round 26 cleared 16/17 conditions; the new regularizer directly targets the
  30 directions that moved. Risks: preserving A2 derivatives can trade off against A1 repair or fit; the 0.50
  max-delta bar is pre-registered and could be tight; resource cues receive numerically small pressure (milestone
  dominance) so resource drift is possible; a bar failure is a legitimate FILTER_REJECT.
- **Prior for a play gain: low-moderate, and the owner's same-data skepticism is warranted.** It is a same-corpus
  offline regularizer on one value member (1/3 of ensemble), and single-member value swaps have mostly been null
  (L787-L790); the partial audit does not prove live-search mispricing. The plan is justified as the cheapest sharp
  completion of a mechanism that just passed 16/17 held-out conditions, not as a promised strength gain; a NULL is
  likely and goes to RULE ZERO. The type-focused live decision pilot (`SELL_CARDS_LAST_ROUND` etc.) ranks next and is
  named for handover because it targets a larger live lever, but needs a new outcome-validated teacher screen first.
- **No-endless-analysis boundary:** exactly one locked training run + one locked held-out screen + (only after GO) one
  bundle, one brick gate, one RANDOM sanity, one 4 k swap cell, and only after PASS one confirm + report-only anchors.
  No post-hoc tuning; VOID fixes/reruns identical config once; FILTER_REJECT stops all later stages and hands off.

---

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Collateral-preserving clip-aware score-twin repair of ONE value member (`value_3`): round-26 twin + frozen-parent 30-A2-cue Jacobian preservation + held-out screen + gate + one 4 k pooled swap cell (THIS PLAN)** | Directly repairs round 26's single failed A2 condition (L799) with a differential safety regularizer anchored to the frozen parent; no new data/teacher/Java/layout/format change; fresh held-out game-disjoint screen; cheap pilot before bundle/gate/cell. | Stage 0 ~20 min; instruments+tests ~2 h; pilot train ~2-6 min GPU + screen ~30-60 s; gate/random ~10 min; 4 k cell ~30-40 min; artifacts <200 MB on C:. Pilot GO prior moderate-to-good; play gain prior low-moderate. | **PRIMARY.** Cheapest mechanism with real interventional prior and locked falsifiers on every relevant cue before spend; direct completion of round 26 without retuning. |
| **2** | **Type-focused live decision pilot on Gate B's highest-headroom search-path type: `SELL_CARDS_LAST_ROUND` (headroom 143.9, 29 377 count>=2 menus/200 games, lowConf .9795, deployed STOP .2045), then `DRAFT_CARDS` (56.0) / `PERFORM_BLUE_ACTION` (41.1)** | Potentially larger real strength lever (live decision mass), but no validated low-noise teacher exists: paired terminal labels noisy (L794/L795), V-gap STOP refuted (L797). Requires a new cheap teacher-quality/outcome validation screen (variance-reduced paired counterfactual or search-consistent teacher with named live consumer) and likely new read-only Java capture for the type. | Harness ~1.5-2 h + outcome-validation pilot (hours); prior low-moderate until a valid teacher passes its own screen. | Not primary because no validated outcome-valid teacher exists yet and the twin repair is a cheap direct completion; named first non-twin RULE ZERO attempt after this line closes or on owner priority. |
| **3** | **Residual-target ("remaining margin") value model with exact score-difference addition at inference** | Train `V_res(s) = final_margin - (ownVP - oppVP)` without score columns and add `(ownVP - oppVP)` at inference (or clipped equivalent); makes own/opp score derivative exact ±1 by construction for an unclipped objective. Requires NEW model kind/skip connection in pure-Java inference (`MlpValueModel`), export/format/tests, observation/flag plumbing, engine re-gating; clipped-vs-unclipped addition must be decided; A2 collateral still needs preservation/checking. | ~1 day+ engine+trainer+tests; prior moderate for cue semantics, low-moderate for play. | Not primary (engine/format change disproportionate before cheap twin pilot); RULE ZERO attempt if twin line closes or score semantics reopen. |
| **4** | **Trio-wide paired score-twin repair (all three value members, with or without A2 preservation)** | Moves ensemble own-VP derivative from ~0.24 toward ~0.92/0.80 instead of ~0.48-0.50; same loss on v_c7/v_c8/v_world. But changes three bricks in one treatment (breaks one-brick isolation, 3x training); without preservation every member risks A2 collateral (worse trio safety); with preservation it is the same regularizer three times. | 3x ~2-6 min GPU + same screen/cell; prior low-moderate for play. | Not primary (one brick first); RULE ZERO attempt if single-member GO/PASS or if single-member is neutral and ensemble repair is worth its 3-brick change via fresh signed plan. |
| **5** | **Blue STOP gate outcome validation (`PERFORM_BLUE_ACTION` STOP 65535)** | Parent never STOPs count>=2 blue menus; `guaranteedActions.freeBlueAction` runs before `choose`, so eligibility must exclude free-action states and policy STOP cannot suppress guaranteed free actions; paired terminal labels noisy. Gate B headroom 41.1. | ~1.5-2 h harness/tests + 240xK16 pilot ~40 min; prior low-moderate; needs new reliability screen. | Not primary; RULE ZERO attempt only with a new reliability screen (never repeat noisy labels/V-gap). |
| **6** | **New information / corpus / world / teacher / architecture only with genuine new mechanism and cheap pre-screen** | Own-play ladder saturated (L747), worlds exhausted (L758), forced-STOP/league value corpora FILTER_REJECT (L792/L793); policy loop/listwise distill NO_GO/saturated (L791); masks/architecture probes negative. Fresh self-play corpus/world/league or search-amplified label teacher needs named live consumer + offline pre-screen before spend. | Multi-hour to days; prior low without a new mechanism and consumer. | Not primary; only a fresh signed plan with mechanism + cheap pilot first. |
| **7** | **Explicit owner constraint-change proposal (data source / teacher / ruler / compute)** | Self-play-only stands; owner declined champion/NETWORK teacher/corpus (L769); owner's games not re-proposed; no cheaper ruler below ~1 point (L703; sequential ruler exists L779). A priced proposal could be larger counterfactual-teacher compute (e.g. K~200 per state, days at measured arithmetic), a new data source/layout, or a ruler change requiring explicit owner sign. | Proposal with cost/sign; no unilateral prior. | Never an endpoint; named in RULE ZERO if all in-constraint attempts close. |

**Rejected/not-primary tweaks:** lowering round-26 twin weight, changing lr/seed/slot, or rows without the A2 mechanism
are post-hoc same-data tweaks; not this plan, and a FILTER_REJECT does not license them in-round.

---

## 3. Locked primary design

### 3.0 Clock, paths, invariants

- Declared box: **6 h total for Stages 0-4 plus handoff**, origin `C:/ares/tmp/coplan27/plan_start.txt`. All new writes
  on **C: only**: repo code/tests in `ml/` and `ml/tests/`, training run under `C:/ares/runs/coplan27/`, bundle under
  `C:/ares/bundles/zero_world_cue_preserve/`, all reports/logs/meta/preflight/partial archives under
  `C:/ares/tmp/coplan27/`. No new pack, merge, mix, raw corpus, or generation anywhere. `D:/ares/tmp/names_2026-12a.json`
  read-only (never written); no D: writes. Never touch/delete models, bundles, live packs, `zero_world`, round-26 frozen
  artifacts (`C:/ares/runs/coplan26/`, `C:/ares/tmp/coplan26/`), or frozen `coplan21-25` artifacts. Pre-existing dirty
  worktree items (`M ml/gen_corpus.py`, deleted `TerraformingWindowUnitsTest.java`, untracked older docs) untouched. No
  `main` push, no served-player/bundle edit, no `system.properties`/`pom.xml` edit.
- No new Java/engine/observation/layout/model-format/flag changes. Repo code changes are Python only:
  - extend `ml/train_value.py` with `--cue-preserve-a2` / `--cue-preserve-weight`, conditional A2 preservation loss,
    config/cue_preserve/history schema, strict validation and refusal matrix;
  - add `ml/cue_preserve_common.py` and `ml/cue_preserve_screen.py` (torch-free), reusing pure helpers from
    `decision_audit_common`/`cue_twin_common` without modifying `cue_twin_common.py` or `cue_twin_screen.py` (round-26
    frozen modules/tests stay byte-identical);
  - add tests `ml/tests/test_cue_preserve_train.py`, `ml/tests/test_cue_preserve_common.py`,
    `ml/tests/test_cue_preserve_screen.py`;
  - create `C:/ares/tmp/coplan27/build_bundle.py` in Stage 3 only (template round-26/round-23 bundle builders; single
    pinned tmp path).
- Keep existing stop-gate/profile/VSTOP/Vgap/replay/comparable/train_value/cue_twin and Python/Java suites green and
  untouched. If a space refusal ever occurs: run `py -3 ml/disk_audit.py` first; never delete models/bundles or shrink
  an experiment.

### 3.1 Stage 0 - read-only preflight (0:00-0:20; C: only; may proceed per Review 58)

- Run `py -3 ml/disk_audit.py`; require free C: ~187 GiB (>180); write `C:/ares/tmp/coplan27/plan_start.txt`; confirm
  these target paths are absent before every later writer: entire directories `C:/ares/runs/coplan27/`,
  `C:/ares/runs/coplan27/v_cue_preserve/`, `C:/ares/bundles/zero_world_cue_preserve/`, and under
  `C:/ares/tmp/coplan27/`: `preflight.json`, `preflight.log`, `train_cue_preserve_run.log`,
  `cue_preserve_screen_run.log`, `cue_preserve_pilot.json`, `cue_preserve_pilot.json.log`,
  `cue_preserve_pilot.json.log.meta.json`, `build_bundle.py`, `build_bundle.log`, `bundle_build.json`,
  `brick_gate_cue_preserve.log`, `zero_world_random_base.json`, `zero_world_random_base_run.log`,
  `cue_preserve_random.json`, `cue_preserve_random_run.log`, entire cell/confirm/anchor directories
  `cue_preserve_cell_4k`, `cue_preserve_confirm_4k`, `cue_preserve_anchor_champion_bricks`, their `.log`s, and all
  `members*.json`/direction JSONs, `cue_preserve_anchor_network.json`, `cue_preserve_anchor_network_run.log`; partial
  archive destinations `v_cue_preserve_partial_attempt<N>` and `zero_world_cue_preserve_partial_attempt<N>` for any N
  intended (require destination absent at archive time). Record pre-existence assertions.
- Verify `C:/ares/bundles/zero_world/RUN.json`: exact 16 flag keys/values (12 non-model + 4 model-path flags); stored
  commit `fb944acb`; policy 14 head dirs (`BUILD_CARD`, `DRAFT_CARDS`, `PICK_PHASE`, `STANDARD_ACTION`,
  `PERFORM_BLUE_ACTION`, `DISCARD_CARDS`, `SELL_CARDS`, `SELL_CARDS_LAST_ROUND`, `BUILD_PAYMENT`, `PICK_CORPORATION`,
  `BLUE_INPUT`, `BUILD_INPUT`, `MULLIGAN`, `UNMI_RT`), `STANDARD_ACTION/model.json` schemaHash
  `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`, weightsCount 369157.
- Verify model identities in BOTH ways for `value_1`, `value_2`, `value_3`, `phase`, `mulligan`, `policy`: (1) canonical
  tree hash over sorted dirs/files (relative path + bytes) equals expected 16-char §1.1 values (record full 64-char
  too); (2) recomputed `sha256(weights.bin)` equals `model.json.weightsSha256` and exact §1.1 hashes; value_mlp
  metadata obsSize 1282, hidden [512,256], clip 40.0, weightsCount 791045, observationHash `bb5a02d3f816b7bb`. Record
  `zero_world` full tree hash (or file-list SHA) for pre/post untouched assertion. Verify run provenance `value_1 <-
  zero_cycle7/v_c7`, `value_2 <- zero_cycle8/v_c8`, `value_3 <- zero_world/v_world` (world_c8), all
  `dropped_columns=268`, `v_world rows_train=3548053/rows_val=394870/games=54000`, `v_c8 rows_val=262427`, all
  `best_epoch=1`. Confirm round-26 candidate/report frozen hashes match L799 (`C:/ares/runs/coplan26/v_cue_twin`
  weightsSha `4ccff5c8...4615b`; `cue_twin_pilot.json` sha256 `fb70ed7b...679c`) and remain untouched; do not use them
  as parent/init. Record `champion_nosell_l5` is lineage cycle 5, cannot pass strict distinct-corpora gate (L765) —
  Stage-4 anchor is forward-only with it as opponent.
- Verify packs `cycle8` and `world_ps0`: manifests obsSize 1282, observationHash `bb5a02d3f816b7bb`, layout contains
  `2026-12a`, source starts `C:/ARES/SPL/`, SELL_CARDS absent, zero-lineage self-play recipes as §1.1; kept row counts,
  total 3 942 923, canonical 10 % heldout counts via the exact hash split on labels: cycle8 262 427 rows / 3 600 games,
  world_ps0 132 443 rows / 1 801 games, total 394 870 = `v_world rows_val`; cross-pack game-id overlap 0; per-type
  heldout kept counts (all 10 cue types >= 3 600 cycle8 / >= 1 801 world_ps0; other types such as COLLECT_INCOME may
  be smaller and are excluded from sampling); saturated |margin|>=60 fractions 0.07888/0.20191. Record parent
  `rows_val` proof (counts + formula + code: `train_value.load_packed` validation mask, train_idx-only
  permutations/stats, init_from overrides stats; `best_epoch=1` disclosure).
- Verify names/scales: `D:/ares/tmp/names_2026-12a.json` length 1282, names[727]=`score:my_winning_points`,
  names[728]=`score:opponent_winning_points`, locked cue indices/scales per `decision_audit_common.verify_names` /
  `ObservationBuilder.scales`: mc 393, mc_income(+tr) 121, plants 83, heat 200, score raw 1, milestone cols 1260-1281
  raw 0/1, 11 milestone order `DIVERSIFIER, ENERGIZER, FARMER, LEGEND, MAGNATE, PLANNER, SPACE_BARON, TERRAFORMER,
  TYCOON, GARDENER, BUILDER`; resource indices 81/87/88/89/259/265/266/267; extra round/40 997. Record presence of
  `C:/ares/pack/served_net1282`, `C:/ares/bundles/2026-12-12_ach1282/models`,
  `C:/ares/bundles/champion_nosell_l5/models` (gate/ruler only, never teacher/corpus); verify champion_nosell_l5
  non-model flags match zero_world for anchor only.
- Record nominal baselines 58.6 % vs NETWORK (L762), 43.24 % vs champion bricks (L765), and L765 forward-only champion
  anchor 43.31 % [41.78, 44.85] (different seed/run; report-only comparison); repo HEAD, stored commit, pre-existing
  dirty items; confirm no JVM/cell/training running (`Get-Process java` empty) and no locks. Write
  `C:/ares/tmp/coplan27/preflight.json` and `preflight.log` with hashes/counts/booleans/formula proof/saturated fractions.
- Build/test preflight: `mvn -s .mvn/settings.xml -q -DskipTests compile` (fallback `mvn -q -DskipTests compile`);
  targeted Java suite green; existing Python suites green (exclude frozen-dir tests `test_parent_stop_preflight.py`
  using coplan22 and `test_stop_label_collect.py` using coplan21 from execution; record exclusion honestly; no new test
  may write into coplan21-27 frozen dirs).

### 3.2 Stage 1 - instruments + tests (0:20-2:15; no training/cell/generation before pre-use gate passes)

#### 3.2a Extend `ml/train_value.py` with A2 cue-Jacobian preservation (`--cue-preserve-a2`, `--cue-preserve-weight`)

- Add CLI flags: `--cue-preserve-a2` (`store_true`, default off); `--cue-preserve-weight` (float default `0.0`).
- **Legacy compatibility (blocking):** when `--cue-preserve-a2` is off, round-26 behavior, output weights, and metrics
  schema stay exactly as round 26: exact 22 `config` keys
  (`batch,epochs,lr,optimizer,momentum,weight_decay,seed,rows_per_game,games_limit,include_afterstates,scale,clip,
  target_clip,margin_scale,val_fraction,drop_prefix,drop_hand_identity,drop_hand_all,drop_unprefixed,hidden,cue_twins,
  cue_twin_weight`), NO `cue_preserve_a2`, `cue_preserve_weight`, or `cue_preserve`; history row has `twin_loss`/
  `twin_weight` and no preserve keys; `--cue-preserve-weight != 0.0` without `--cue-preserve-a2` refuses;
  `--cue-preserve-a2` without `--cue-twins` refuses. Tests verify legacy non-twin and `--cue-twins` schemas and
  weights bit-identical on a tiny fixture.
- **Preserve-on validation (all before `os.makedirs(args.out)`, output path stays absent on every refusal):**
  - require `--cue-twins` and ALL round-26 locked checks unchanged (`--cue-twin-weight == 50.0`; exact packed pair/order
    `C:/ares/pack/cycle8,C:/ares/pack/world_ps0`; no data/stream/games-limit/seat/types/token-twins/td-bootstrap/
    td-steps!=1/include-afterstates/weight-by/balance-outcome; target margin/target-clip 3.0/margin-scale 20.0;
    adam/momentum 0.9/hidden 512,256/scale max99/clip 40/rows-per-game 0/val-fraction 0.1/epochs 1/lr 3e-4/batch 4096/
    seed 1/weight-decay 1e-3/stats random/dropouts 0; drop-prefix `cards:in_my_hand_`; names exact
    `D:/ares/tmp/names_2026-12a.json` with length 1282/727/728; drop set 268 non-score columns disjoint from 727/728
    and all 30 A2 cue columns; refuse `--train-columns`, hand-drop flags, unprefixed drop; init-from exact
    `C:/ares/bundles/zero_world/models/value_3` with full metadata + recomputed weights SHA == `7fe7c243...d378`);
  - require `--cue-preserve-weight` finite and exactly `50.0` (loud refusal otherwise);
  - **lock `--out` under `--cue-preserve-a2` to canonical `C:/ares/runs/coplan27/v_cue_preserve`** (normalized exact
    string; refuse any other path, non-absolute, D:, or existing path before output creation);
  - validate all 30 A2 cues at startup against shared cue table: exact 8 resource/income indices/scales/delta_obs and
    22 milestone indices (1260..1281) in `MILESTONE_NAMES` order, δ=1.0, base<0.5 eligibility; refuse any mismatch/
    duplicate/out-of-range/score-column overlap.
- **Exact loss implementation in `fit_value(..., cue_preserve=None)`** (default `None` preserves all existing paths):
  - When `cue_preserve` is set, after init_from loading and before the first optimizer step, build a frozen parent copy
    (same ValueNet, eval mode, `requires_grad_(False)`); assert max absolute difference of parent copy's
    `w1,b1,w2,b2,w3,b3,mean,std` and `clip` against the loaded `init_from` source (`load_exported_value(LOCKED_INIT_FROM)`)
    is exactly 0 AND against the candidate model's parameters/buffers/clip before the first step is exactly 0. A
    mutated/corrupted parent copy must fail loud (tested).
  - Per training batch (`slice_` from seeded permutation, len >=2; on this dataset 867 batches, last batch 917 rows):
    `sub = slice_[:min(256, len(slice_))]` (on locked data min=256 on every batch; assert `len(sub)==256` on every locked
    batch, raise if not; no extra RNG draw). `xb_sub = xb[:len(sub)]` float32 raw rows; candidate base logits reused as
    `logits[:len(sub)]` from the batch's base forward (gradient through candidate base retained; equivalence tested).
    Parent base logits computed once per batch under `torch.no_grad()`: `parent_base = parent(xb_sub)`.
    Determine active cues `{c: n_eligible(c,sub) > 0}` where `mask_c` is all-true for resources and
    `xb_sub[:, idx_c] < 0.5` for milestones. **Require >=1 active cue per batch; raise loud if zero active (never
    divide by zero or silently skip).** For at least one active cue, build stacked `x_pert` `[K*len(sub), 1282]`
    float32 (clone `xb_sub` per active cue; `x_pert_block[:, idx_c] += float32(delta_obs_c)` in raw units before
    normalization/clip); run one candidate perturbed forward with grad (`model(x_pert)`) and one parent perturbed
    forward under `no_grad` (`parent(x_pert)`); reshape `[K, len(sub)]`; for each active cue compute
    `cand_delta = cand_pert - cand_base`, `parent_delta = parent_pert - parent_base`, apply `mask_c` to both and
    compute `term_c = mean((cand_delta - parent_delta)^2)`; `L_preserve = mean(term_c over active cues)`; require finite.
    `loss = L_mse + 50.0 * L_twin + 50.0 * L_preserve` (twin term exactly round-26 clip-aware own/op).
  - **Counters exact formulas (blocking):**
    `active_cue_terms = Σ_batches K_b` where `K_b = #{c : n_eligible(c, sub_b) > 0}`;
    `active_cue_rows = Σ_batches Σ_{active c} n_eligible(c, sub_b)`;
    `per_cue_active_rows[c] = Σ_batches n_eligible(c, sub_b)`;
    `active_cues_nonzero = #{c : per_cue_active_rows[c] > 0}`.
    Require `batches == 867`, every batch `len(sub)==256` and `K_b>=1`, `active_cues_nonzero == 30`, and every one of
    the 30 `per_cue_active_rows[c] > 0`; otherwise raise loud before final artifacts (a zero cue would be a silent
    no-op, METHOD 4).
  - `preserve_loss` recorded in `history.json` is the **pre-weight** mean train term (same convention as round-26
    `twin_loss`), finite >=0, with `preserve_weight=50.0`; validation rows never enter any preserve term (and
    validation loss remains real-row MSE only). History row adds `preserve_loss`/`preserve_weight` only when enabled.
  - **Timing/RSS observation:** trainer prints a final `[CUE-PRESERVE] batches=867 active_cues_nonzero=30
    active_cue_terms=<int> active_cue_rows=<int> elapsed_s=<float> peak_memory_mb=<float>` line (peak CUDA allocated via
    `torch.cuda.max_memory_allocated()` on CUDA, or process RSS on CPU) and records `seconds` in metrics; Stage 2
    requires this line and `seconds` < 40-min box (expected a few minutes; no hyperparameter change if slow — stop and
    hand off OPEN).
- **Schema (blocking; verified actual counts):**
  - `train_metrics.json`: round-26 has **no top-level `history`**; history lives in `history.json` as a one-row list.
    Round-27 preserve-on top-level keys = round-26 exact 30 keys plus exactly `cue_preserve` (no top-level `history`);
    `config` = round-26 exact 22 keys plus exactly `"cue_preserve_a2": true`, `"cue_preserve_weight": 50.0` (total 24);
    preserve-off top-level keys = round-26 exact 30 keys, `config` exact 22 keys, no preserve keys/cue_preserve.
  - Top-level `cue_preserve` exact **20 keys** (order pinned in common):
    `enabled` (true), `mode` ("parent_a2_cue_jacobian_preservation"), `target_policy`
    ("frozen_parent_per_row_a2_cue_derivative"), `cue_count` (30), `resource_income_cues` (8), `milestone_cues` (22),
    `rows_per_batch` (256), `row_selection` ("first_min_256_rows_of_seeded_batch"), `delta_policy`
    ("cue_table_real_unit_step_before_model_normalization"), `eligibility` ("resources_all_rows; milestones_base_lt_0.5"),
    `weight` (50.0), `parent_path` ("C:/ares/bundles/zero_world/models/value_3"), `parent_weights_sha256`
    ("7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378"), `train_rows` (3548053), `val_rows` (394870),
    `batches` (867), `active_cue_terms` (int), `active_cue_rows` (int), `active_cues_nonzero` (30),
    `per_cue_active_rows` (dict of all 30 cue ids in A2 cue-table order -> positive int).
  - `history.json` one-row list: round-26 fields (`epoch`, `train_loss`, `val_loss`, `constant_val_loss`, `auc`,
    `brier`, `batches`, `twin_loss`, `twin_weight`, plus any `seen_*` fields as round 26) plus when preserve-on
    `preserve_loss` (finite >=0 pre-weight), `preserve_weight` (50.0); `best_epoch==1`. Validator reads
    `metrics["history"]` if present else `history.json` (round-26 pattern) but requires `history.json` exists/one row
    and exact preserve keys presence/absence.
  - Existing fields require exact values: `rows_train=3548053`, `rows_val=394870`, `games=54000`, `target=margin`,
    `dropped_columns=268`, `masked_gain=0.0`, `token_twins=0`, `data` exact packed string, `init_from` exact
    path/hash, `weightsSha256` equals model.json, differs from all five known zero_world hashes AND from full 64-char
    round-26 candidate `4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b`, `export_check` in
    [0,5e-3], `val_r2>0`, no NaN/Inf; `cue_twins` exact round-26 20-key object/counts/fractions.
- **Partial-output lifecycle:** `--out` must be absent; trainer refuses existing output loudly and creates nothing. If
  crash/instrument bug/VOID happens after creating the new run dir, assert destination
  `C:/ares/tmp/coplan27/v_cue_preserve_partial_attempt<N>` is absent, move/rename ONLY the newly created
  `C:/ares/runs/coplan27/v_cue_preserve` there (C: only; preserve evidence; never touch parent/frozen dirs), assert
  source gone, rerun exact locked command once.

#### 3.2b `ml/cue_preserve_common.py` (new, torch-free shared constants/validation/helpers)

- Exact constants: `COP27_DIR="C:/ares/tmp/coplan27"`,
  `RUN_DIR="C:/ares/runs/coplan27/v_cue_preserve"`, `BUNDLE="C:/ares/bundles/zero_world_cue_preserve"`,
  `PACKS=("C:/ares/pack/cycle8","C:/ares/pack/world_ps0")`, `PARENT_MODELS="C:/ares/bundles/zero_world/models"`,
  `NAMES="D:/ares/tmp/names_2026-12a.json"`, `OWN_COL=727`, `OP_COL=728`, `DELTA_OBS=1.0`, `MARGIN_SCALE=20.0`,
  `TARGET_CLIP=3.0`, `CLIP_BOUNDS=60.0`, `TWIN_WEIGHT=50.0`, `PRESERVE_WEIGHT=50.0`, `PRESERVE_ROWS_PER_BATCH=256`,
  `A2_CUES` exact 30 entries matching `cue_twin_common.cue_table()` A2 ids/idx/scale/delta_obs/expected_sign/eligibility/
  order (tested exact equality), `CUE_TYPES` same 10, `OBS_SIZE=1282`, `OBS_HASH="bb5a02d3f816b7bb"`, expected parent
  weights/tree hashes §1.1, `KNOWN_WEIGHTS_SHA` = five zero_world hashes plus full round-26 candidate
  `4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b` (six excluded), locked screen values
  `ROWS_PER_TYPE=400`, `SEED=47110`, `CUE_BOOT_SEED=47120`, `FIT_BOOT_SEED=47121`, `BOOT_N=4000`, heldout fraction
  0.1, expected heldout counts 262 427/132 443/394 870, exact locked training config expectations, exact
  `CUE_PRESERVE_KEYS` 20 keys, exact 19 `CONDITION_IDS` in §3.2c order, exact 12 `LIVENESS_IDS` same as round 26.
- Pure helpers: `heldout_mask(game_ids, fraction=0.1)` exact equal to `train_phase.is_validation_game` (uint64 wrap
  for high-bit ids); `heldout_counts_from_pack`; `check_coplan27_out(path)` (absolute C: path under
  `C:/ares/tmp/coplan27/` only; refuse `..`/other prefixes/D:/relative); `validate_candidate_metrics(candidate_dir)`
  exact round-27 schema validator (config 22 vs 24 keys, cue_preserve exact 20 keys/counters/per-cue dict, cue_twins
  round-26 exact, history.json fields `twin_loss`+`preserve_loss` pre-weight/weights 50.0, candidate weightsSha distinct
  all six hashes, rejects legacy round-26 preserve-off schema and candidate equal parent/known/round26);
  `validate_parent_models(parent_dir)` exact weightsSha + tree hashes; `validate_names_scales`;
  `validate_screen_report(doc)` exact schema/identities/no NaN/Inf/verdict-code match/condition ids/order/exact
  disclosure strings/`a2_safety.member_delta_vs_parent`/bootstrap/sampling/fit_scope/hashes. No torch import here or
  in screen.

#### 3.2c `ml/cue_preserve_screen.py` (new, torch-free offline pilot analyzer)

- Exact CLI (all flags explicit; tied values validated loud):
```
py -3 ml/cue_preserve_screen.py --candidate C:/ares/runs/coplan27/v_cue_preserve --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 47110 --boot-seed 47120 --out C:/ares/tmp/coplan27/cue_preserve_pilot.json > C:/ares/tmp/coplan27/cue_preserve_screen_run.log 2>&1
```
  Refuse existing `<out>`, `<out>.log`, `<out>.log.meta.json`; canonical out under `C:/ares/tmp/coplan27/` only; lock
  exact candidate path, packs pair/order, parent models, names, `--rows-per-type 400`, `--seed 47110`,
  `--boot-seed 47120`; fit boot seed constant 47121. Analysis-only, numpy/math; import `decision_audit_common` for
  torch-free `load_value_model`/`forward_value`/constants and path-free helpers from its own module; never import
  `critic_probe`/`train_value`/`train_phase` (test blocks torch import).
- **Verdicts/precedence:** `VOID` (exit1, no valid report; temp removed; pre-existing sentinel untouched) on any
  validity (`V_*`) error; `FILTER_REJECT` (`CUE_PRESERVE_FILTER_REJECT`, exit3, valid report written) iff all V_* valid
  and any substantive `S_*` fails; `GO` (`CUE_PRESERVE_GO`, exit0) iff all V_* valid and all S_* pass.
- `V_*` validity ids same 12 as round 26 (`V_cli_args_paths_out`, `V_candidate_model`,
  `V_candidate_weights_distinct_known` [differs all five zero_world hashes + round-26 candidate + exact metadata],
  `V_candidate_train_metrics` [round-27 exact schema/config/cue_preserve/row counts/init_from/history], `V_parent_models`,
  `V_names_scales`, `V_packs_manifest`, `V_heldout_split_proof`, `V_sampling`, `V_finite_inputs`,
  `V_internal_bootstrap`, `V_output_atomic`).
- **New round-27 validity rule (correcting the false round-26 precedent):** in round 26 `cue_twin_screen.py` treated an
  insufficient A2 cue as non-firing per pack/pair and VOIDed only when A1 own/op rows were insufficient. Round 27
  requires all 30 A2 cues to have `status=="ok"` in BOTH packs so the preserve max-delta statistic is defined; if any
  A2 cue has `status != "ok"` in either pack, abort **VOID `V_internal_bootstrap`** before evaluating/reporting any
  conditions (no valid report/log/meta, temp removed, sentinel untouched); precedence VOID > FILTER_REJECT > GO; fixture
  tests cover insufficient A2 -> VOID and no report/log/meta. (A1 insufficient remains VOID as round 26.)
- Sampling/audit/fit/bootstraps identical in structure to round 26: held-out game-disjoint (`keep & heldout_mask`),
  400 rows/type x 10 cue types/pack = 4 000/pack, 8 000 pooled, 10 cue types disclosed (PICK_PHASE/MULLIGAN dedicated
  critics excluded, SELL_CARDS absent), deterministic `rng=default_rng(47110)` once across packs/types; 32-cue table
  reproduction; series `parent_value_1/2/3`, `candidate_value_3`, `parent_trio`, `candidate_trio`; game-cluster ratio
  bootstrap B=4000 seed 47120 in locked pack/cue order (only status-ok pairs draw; insufficient consumes no draw);
  fit R2/AUC/slope/RMSE and paired cluster delta-R2 bootstrap B=4000 seed 47121 in cycle8/world_ps0/pooled order (one
  draw per dataset shared member/trio); expected clipped-target derivative reported per pack.
- **Substantive `S_*` conditions exact order (19):** the 17 round-26 ids/bars unchanged:
  1 `S_candidate_predictions_differ` (`max_abs_diff > 0`),
  2-5 `S_trio_shift_own_cycle8`, `S_trio_shift_own_world_ps0` (`>= +0.10`), `S_trio_shift_op_cycle8`,
  `S_trio_shift_op_world_ps0` (`<= -0.10`),
  6-9 `S_cue_repair_own_cycle8`, `S_cue_repair_own_world_ps0` (candidate member own mean in [0.75,1.25], CI low
  >=0.60), `S_cue_repair_op_cycle8`, `S_cue_repair_op_world_ps0` (mean in [-1.25,-0.75], CI high <=-0.60),
  10-12 `S_fit_member_cycle8`, `S_fit_member_world_ps0` (`dR2 >= -0.010`, `dAUC >= -0.005`), `S_fit_member_pooled`
  (`dR2 >= -0.005`, pooled CI low >= -0.015),
  13-15 `S_fit_trio_cycle8`, `S_fit_trio_world_ps0` (`dR2 >= -0.010`, `dAUC >= -0.005`), `S_fit_trio_pooled`
  (`dR2 >= -0.005`, CI low >= -0.015),
  16-17 `S_collateral_A2_member`, `S_collateral_A2_trio` (round-25 A2 rule: per pack violation iff status ok and
  `expected_sign*mean <= -0.25` and 95 % CI excludes 0 in violating direction, firing iff both packs; candidate fires
  subset of parent fires). **These 16 round-26 conditions including `S_collateral_A2_member/trio` remain the safety
  gate.**
  **New** 18-19 `S_preserve_A2_member_delta_cycle8`, `S_preserve_A2_member_delta_world_ps0`: per pack, over the 30 A2
  cues (all status ok required), exact statistic `max_c |mean_cand_member(c,pack) - mean_parent_member(c,pack)| <= 0.50`
  margin points, where means are the screen's eligible-row ratio-bootstrap point estimates for `candidate_value_3` vs
  `parent_value_3` (not per-row max, not CI endpoints, not cross-pack max). Value reported as
  `{"max_abs_delta": float, "argmax": cue_id}`; bar string `"max over 30 A2 cues |candidate_member_mean -
  parent_member_mean| <= 0.50 margin pts"`; exactly `0.50` passes, `>0.50` fails, per pack. **The 0.50 bar is neither
  necessary nor sufficient for A2 non-firing:** parent member `heat_own` is only 0.367 margin pts from the firing
  threshold (+0.1173 world_ps0 / +0.1226 cycle8 vs threshold -0.25; heat_op safety ~0.371-0.379, mc_own ~0.388-0.392,
  mc_op ~0.464-0.473), so a -0.50 shift can pass the preserve bar and still fire `S_collateral_A2_member`, and a
  >0.50 safe-direction milestone shift can fail it without firing. The preserve bar and the fire gate are
  **conjunctive**; the 0.50 bar is a pre-registered preservation bound, not a safety proof.
- **Exact top-level report schema (19 keys, same as round-26 style; blocking):** `type:"cue_preserve_screen"`,
  `schema:"cue_preserve_screen_v1"`, `verdict`, `code`, `heldout_disclosure`, `in_sample_disclosure`,
  `offline_regularizer_disclosure`, `liveness`, `candidate`, `parent_models`, `sampling`, `fit_scope`, `cue_audit`,
  `fit`, `a2_safety`, `gates`, `bootstrap`, `power_disclosure`, `hashes`. Exact disclosure strings:
  - `heldout_disclosure`: `"Sampled rows are only keep & heldout_mask(game,0.1) games (game-disjoint from gradient training); parent and candidate evaluation uses the same sampled rows; no champion/NETWORK/served inputs."`
  - `in_sample_disclosure`: `"Both packs are zero-lineage self-play training packs for at least one parent member; the audit was in-sample descriptive, this held-out screen samples the canonical validation games for the held-out probe; any GO licenses only the bundle/gate/4k cell, not a play-strength claim."`
  - `offline_regularizer_disclosure`: `"This is an offline hand-specified clip-aware score-twin plus frozen-parent A2 cue-Jacobian preservation regularizer on the same 54,000-game zero-lineage corpus (a direct repair of round 26's single failed A2 collateral condition); no new games, no new teacher, no new corpus, no new observational data, no deployed hand-written rule; the score perturbation is an off-manifold assumption; preserve weight 50, 256 rows/batch and the 0.50 margin-pt preserve bar are hand-set pre-registered choices (not tuned); the 0.50 bar is neither necessary nor sufficient for A2 non-firing and S_collateral_A2_member/trio remain the fire gate; milestone cue terms numerically dominate preserve loss units."`
  - `fit_scope` exact same as round 26: `"10 cue types (BUILD_CARD,DRAFT_CARDS,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT); PICK_PHASE/MULLIGAN excluded dedicated critics; SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled"`.
  - `liveness`: dict all 12 V_* true. `candidate`: `{path,weightsSha256,tree_sha256,metrics_checks:{train_metrics_valid,rows_train,rows_val,cue_twins_enabled,cue_preserve_a2_enabled,init_from_verified},weights_distinct_known}`.
    `parent_models`: value_1/2/3 `{weightsSha256,tree_sha256}`. `sampling`: `{packs,rows_per_type:400,seed:47110,types,
    rows_per_pack:{cycle8:4000,world_ps0:4000},heldout_fraction:0.1,games_per_pack,per_type_heldout_counts}`.
    `cue_audit`: exact round-26 structure (`step_table`, `expected_clipped_target_derivative`, `cues` keyed by 32 cue
    ids in table order with `n_rows,n_games,clusters_G,status,series`). `fit`: exact round-26 structure
    (`scope.disclosure`, cycle8/world_ps0/pooled with parent/candidate member/trio calibration, `delta_member`,
    `delta_trio`, `bootstrap_delta_member_r2_ci`, `bootstrap_delta_trio_r2_ci`, means, `clusters_G`).
    `a2_safety`: exact keys `parent_member_fires`, `candidate_member_fires`, `parent_trio_fires`,
    `candidate_trio_fires`, `series_means_cis`, `member_delta_vs_parent`; `member_delta_vs_parent.{cycle8,world_ps0}`
    exact keys `per_cue` (30 cue ids in A2_CUES order, each `{parent_mean,candidate_mean,delta,abs_delta,n_rows,
    n_games,parent_ci:[lo,hi],candidate_ci:[lo,hi]}`), `max_abs_delta`, `argmax`. `gates`: `{conditions: [19 entries
    {id,passed,value,bar} in exact CONDITION_IDS order], fires: bool, condition_order: list(CONDITION_IDS)}`.
    `bootstrap`: `{cue_seed:47120,fit_seed:47121,n_resamples:4000,cluster:"game",percentile:[2.5,97.5],
    insufficient_consumes_draw:false,rng_order:"locked pack/cue; ok only; fit pack,pooled order"}`.
    `power_disclosure`: exact keys `sampling`, `cue_bootstrap`, `fit_bootstrap`, `preserve_bar`, `cell_prior` with
    round-27 seeds/0.50 disclaimer text pinned in common (no vague disclosures). `hashes`: exact keys
    `candidate_train_metrics_sha256`, `candidate_model_json_sha256`, `candidate_weights_sha256`,
    `parent_metadata_sha256`, `packs_manifest_sha256` (dict cycle8/world_ps0), `names_sha256`.
  - **Log/meta/atomic behavior:** report written atomically via temp only after all validation/computation; `<out>.log`
    (one `[CUE-PRESERVE-SCREEN]` line cross-checked to JSON) and `<out>.log.meta.json` written ONLY after a valid
    report (GO or FILTER_REJECT). On VOID: no report, no `<out>.log`, no `<out>.log.meta.json`, temp removed,
    pre-existing sentinel untouched; the external shell `cue_preserve_screen_run.log` captures stdout/stderr including the
    VOID line. Refuse existing out/log/meta before any work.

#### 3.2d Build script contract (created in Stage 3 only after screen GO)

- Single pinned path **`C:/ares/tmp/coplan27/build_bundle.py`** (never under `C:/ares/runs/`), mirrors round-26/23
  builder. Reads `C:/ares/tmp/coplan27/cue_preserve_pilot.json`, requires `verdict=="CUE_PRESERVE_GO"` and `code==0`
  (else refuses, builds nothing); refuses if `C:/ares/bundles/zero_world_cue_preserve/` exists (never deletes/
  overwrites pre-existing bundle); records `zero_world` full tree hash/RUN.json pre-hash; copies `zero_world` tree to
  `C:/ares/bundles/zero_world_cue_preserve`; replaces `models/value_3` contents with exported run dir
  `C:/ares/runs/coplan27/v_cue_preserve` (copy `model.json`, `weights.bin`, `reference.json`, `model.pt`,
  `train_metrics.json`, `history.json`); verifies candidate `models/value_3` tree hash == run dir tree hash and
  weights.bin SHA == model.json.weightsSha256 == candidate metrics weightsSha256; updates `RUN.json`: exact same 16
  flag keys, model paths point to new bundle's `models/{policy,value_1,value_2,value_3,phase,mulligan}`, all 12
  non-model flags equal `zero_world` and no generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/
  fullTypes/stopMargin/mustBuild/rank keys; `built_from.value = ["C:/ares/runs/zero_cycle7/v_c7",
  "C:/ares/runs/zero_cycle8/v_c8","C:/ares/runs/coplan27/v_cue_preserve"]`, policy/phase/mulligan retained;
  `lineage.cycle=9`, name `"zero"`, note records round-27 A2-preserving score-twin repair; record
  engine_base_commit/HEAD, `zero_world_stored_commit="fb944acb"`, classpath/classes tree hashes, timestamp; assertions:
  value_1/value_2/phase/mulligan/policy tree hashes equal `zero_world` byte-for-byte, only value_3 differs, policy 14
  head dirs, `STANDARD_ACTION/model.json` unchanged, `zero_world` RUN.json and tree hash untouched pre/post, exact 16
  keys, `RUN.json` UTF-8. Writes `C:/ares/tmp/coplan27/bundle_build.json` and log; any assertion failure asserts
  destination `C:/ares/tmp/coplan27/zero_world_cue_preserve_partial_attempt<N>` absent, moves ONLY the newly created
  partial bundle there (never deletes pre-existing) and exits loud before cell.

#### 3.2e Required tests and pre-use gate (all pass before Stage 2; no Assumptions skip/mocking of new checks)

- New Python suites:
  - `ml/tests/test_cue_preserve_train.py`: refusal matrix for new flags (`--cue-preserve-a2` without `--cue-twins`;
    `--cue-preserve-weight` non-zero without `--cue-preserve-a2`; preserve weight <=0/nonfinite/!=50.0; existing
    `--out`; non-canonical/relative/D: `--out` under preserve; all round-26 conflicts still refused when preserve on;
    locked recipe deviations; bad init-from metadata/SHA corrupted) all loud BEFORE output creation with assertion
    output path absent; legacy non-twin and `--cue-twins` schemas/weights bit-identical on tiny fixture (22 config
    keys, no preserve keys/top-level cue_preserve, no preserve history keys); preserve loss unit tests on synthetic
    tiny ValueNet + frozen parent: exact 30 cue table match `cue_preserve_common.A2_CUES`/`cue_twin_common.cue_table()`
    indices/scales/δ/eligibility; parent copy equals loaded `init_from` source weights/mean/std/clip and candidate
    pre-step exactly; mutated/corrupted parent copy fails loud; `L_preserve==0` when candidate==parent; gradient steps
    reduce mismatch; candidate base gradient live (`logits[:n_sub]` reuse equivalence to separate base forward tested);
    parent no_grad/no parent parameter grad; resource δ exact 1/scale in float32 raw before normalization; milestone
    `base<0.5` mask; first-256-row subset/no extra RNG draw; last-batch behavior; zero-active-cue batch raises;
    per-cue activity counters exact formulas/all 30 cues active/`active_cues_nonzero==30`/per_cue dict keys; non-finite
    guard; `preserve_loss` pre-weight in history.json; validation rows exclude preserve term and val loss real-row MSE
    only; exact 24-config-key + 20-key cue_preserve schema/counters; timing/RSS line exists; export/numpy reference
    passes; existing `test_train_value.py` green.
  - `ml/tests/test_cue_preserve_common.py`: constants/paths/prefix guard/escape refusals; `heldout_mask` exact equality
    with `train_phase.is_validation_game` on high-bit uint64 ids and boundary mixed%1000=99/100; names/scales/A2 cue
    table exact; candidate metrics validator truth table: preserve-on exact 24 config keys/20 cue_preserve keys/counters/
    per-cue dict/history `preserve_loss` pre-weight/weights/best_epoch, rejects legacy round-26 22-key preserve-off
    schema, missing/extra keys, wrong preserve keys/counters/parent hash/weight/rows/batches, history preserve keys on
    legacy or missing on preserve-on, candidate SHA equals parent/any five known/round-26 candidate, rows/games/dropped/
    masked/export/val_r2; parent tree+weights hashes; report schema validator truth table incl missing/extra top-level
    keys, wrong disclosure strings/fit_scope/type/schema/verdict/code/conditions order/ids/`member_delta_vs_parent`
    schema/bootstrap/sampling/hashes, NaN/Inf refusal; no torch import.
  - `ml/tests/test_cue_preserve_screen.py`: no-torch/no-train_value import test; candidate rejection matrix (legacy
    round26 schema, missing preserve keys, wrong counters/parent hash/weight, candidate equal parent/known/round26 ->
    VOID mapping); deterministic held-out sampling on tiny synthetic pack fixtures (all sampled rows heldout; seed/order;
    400/type/pack; <400 VOID; 4000 total; game-disjoint; counts recorded); cue arithmetic exact (own/op +1 raw,
    forward*20 margin pts, per-model/trio means, milestone eligibility, expected clipped-target derivative, insufficient
    rows); game-cluster ratio bootstrap exact small fixture/seed stream/insufficient consumes no draw; A2 firing truth
    table incl. subset rule and parent heat/mc safety numeric example (pass preserve bar but fire vs fail preserve bar
    without fire both possible); new `S_preserve_A2_member_delta_*` boundary truth table exactly 0.50 passes and >0.50
    fails per pack, statistic uses max over 30 cue mean deltas not CI; new rule A2 insufficient -> VOID
    `V_internal_bootstrap` with precedence VOID > FILTER_REJECT > GO and no report/log/meta/temp; fit metrics and
    pooled delta-R2 bootstrap exact; all locked GO bar boundary truth tables; 19 condition order/ids/values/bars; output
    schema/no NaN/atomic temp-move/sentinel/refusal tests; CLI path/out/packs/seed/rows guards; fixtures under cleaned
    temp dirs outside frozen coplan dirs.
- Existing suites kept green (exclude frozen-dir tests `test_parent_stop_preflight.py` and
  `test_stop_label_collect.py` from execution and record exclusion):
  - Java compile `mvn -s .mvn/settings.xml -q -DskipTests compile`; targeted Java:
    `DecisionProfileDiagnosticTest`, `StandardActionStopGateTest`, `VStopLabelCollectorTest`,
    `RelabelVgapDiagnosticTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`, `RelabelHarnessTest`,
    `RelabelStopPilotTest`, `SearchConfigLivenessTest`, `RankingCompletenessTest`, `DecisionLogsTest` (all exit0; keep
    them green, do not edit them).
  - Python: `test_stop_gate_source_guard.py`, `test_vstop_common.py`, `test_vstop_collect.py`, `test_vstop_probe.py`,
    `test_train_vstop_policy.py`, `test_vstop_screen.py`, `test_vstop_liveness_check.py`, `test_vstop_outcome_replay.py`,
    `test_vstop_outcome_validate.py`, `test_adv_label_common.py`, `test_adv_label_collect.py`, `test_adv_label_probe.py`,
    `test_train_adv_policy.py`, `test_adv_label_screen.py`, `test_stop_label_common.py`, `test_stop_label_probe.py`,
    `test_train_stop_policy.py`, `test_stop_label_screen.py`, `test_decision_audit_common.py`,
    `test_decision_profile_collect.py`, `test_decision_value_audit.py`, `test_hand_mask.py`, `test_pack_merge.py`,
    `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`,
    `test_distill.py`, `test_train_value.py`, `test_comparable.py`, `test_cue_twin_train.py`, `test_cue_twin_common.py`,
    `test_cue_twin_screen.py`, plus the 3 new cue-preserve suites. All pass; new tests use pure functions/synthetic
    fixtures or cleaned temp dirs on C:; never write frozen coplan dirs; no `--gate-off`/`--extra-mask` anywhere.

### 3.3 Stage 2 - cheap discriminating offline pilot (2:15-3:15; no cell/generation; one process at a time)

1. **Train the locked candidate** (out/log absent immediately before; trainer refuses existing out; time-box 40 min;
   no tuning; capture stdout/stderr):
```
py -3 ml/train_value.py --packed C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --out C:/ares/runs/coplan27/v_cue_preserve --names D:/ares/tmp/names_2026-12a.json --init-from C:/ares/bundles/zero_world/models/value_3 --cue-twins --cue-twin-weight 50.0 --cue-preserve-a2 --cue-preserve-weight 50.0 --target margin --target-clip 3.0 --margin-scale 20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 1 --batch 4096 --lr 3e-4 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --drop-prefix cards:in_my_hand_ --device auto > C:/ares/tmp/coplan27/train_cue_preserve_run.log 2>&1
```
   Require exit0; exact `rows_train=3548053`, `rows_val=394870`, `games=54000`, `dropped_columns=268`,
   `masked_gain=0.0`, `token_twins=0`, `target=margin`; `config` exact 24 keys with `cue_preserve_a2=true`,
   `cue_preserve_weight=50.0`; `cue_twins` exact round-26 20-key clip-aware schema/counts/fractions; `cue_preserve`
   exact 20-key schema with `batches=867`, all 30 per-cue active rows >0, `active_cues_nonzero=30`, counters match
   formulas; `init_from.path` exact parent value_3, `init_from.weights_sha256 == 7fe7c243...d378`; candidate
   `weightsSha256` differs from all six excluded hashes; `export_check<=5e-3`, `val_r2>0`, no NaN; `model.json`
   metadata exact; `history.json` one row with `epoch==1`, finite `twin_loss>=0`, `twin_weight==50.0`,
   `preserve_loss>=0` (pre-weight), `preserve_weight==50.0`; `best_epoch==1`; log contains `[CUE-PRESERVE]` line with
   elapsed/RSS/peak-memory and `seconds < 2400`. If crash/mismatch -> VOID; assert absent partial archive destination,
   archive only newly created partial per §3.2a; rerun identical config once inside box; persistent failure hand off
   OPEN.
2. **Run the locked held-out pilot screen** (out/log/meta absent; time-box 20 min; exit0 GO / exit3 FILTER_REJECT /
   exit1 VOID; capture stdout/stderr):
```
py -3 ml/cue_preserve_screen.py --candidate C:/ares/runs/coplan27/v_cue_preserve --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 47110 --boot-seed 47120 --out C:/ares/tmp/coplan27/cue_preserve_pilot.json > C:/ares/tmp/coplan27/cue_preserve_screen_run.log 2>&1
```
   Require valid report; record verdict, all 19 `S_*` conditions/values, cue derivative means/CIs for parent/candidate
   member and trios, expected clipped-target derivative per pack, fit R2/AUC/delta/CI, A2 firing sets plus per-cue
   `member_delta_vs_parent` table/max/argmax, fit-scope/offline disclosure, liveness/sampling counts/per-type heldout
   counts, hashes. **FILTER_REJECT (exit3): STOP the pipeline here** - no bundle, no gate, no cell, no anchors; archive
   artifacts, record exact failed condition ids, hand to §5 (never "closed, therefore done"; do not retune lr/weight/
   seed/sample/bars in this round). **VOID (exit1):** fix/rerun identical config inside box; persistent -> OPEN
   implementation handoff; on VOID no valid report/log/meta expected (see §3.2c). **GO (exit0):** proceed Stage 3.

### 3.4 Stage 3 - bundle, brick gate, RANDOM sanity, 4 k pooled swap cell (3:15-4:45; one cell at a time; no training/generation during cell)

1. **Build the bundle** from single pinned tmp script `C:/ares/tmp/coplan27/build_bundle.py` (§3.2d; requires screen
   verdict GO, refuses existing bundle, never deletes pre-existing, verifies candidate value_3 tree/hash equals run
   dir, asserts zero_world untouched pre/post):
```
py -3 C:/ares/tmp/coplan27/build_bundle.py > C:/ares/tmp/coplan27/build_bundle.log 2>&1
```
   Require exit0, `bundle_build.json` written, all §3.2d assertions passed (exact 16 flags, only value_3 tree changed,
   policy 14 heads, lineage cycle 9, zero_world untouched). If build fails -> VOID, no cell; assert destination absent
   and archive only newly created partial bundle under `C:/ares/tmp/coplan27/` (never delete pre-existing).
2. **Brick gate** (locked command; no `--gate-off`, no `--extra-mask`; time-box 5 min):
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_cue_preserve --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models > C:/ares/tmp/coplan27/brick_gate_cue_preserve.log 2>&1
```
   Require exit0 `COMPARABLE`; log checks: `value(corpora) 3 distinct`, `lineage cycle 9 laps == 9`, `value[3] masked
   268`, `value[3] games 54000 >= 18000`, `value[1/2/3] own-rows R2 > 0`, policy 14 heads, phase/mulligan shape rows
   pass, no `DECLARED extra mask`, no `GATE OFF`. `served_net1282`/champion models gate/ruler only, never teacher/
   corpus; held-out screen already enforced quality. If not COMPARABLE -> stop, no cell; fix build/instrument bug only
   if our script fault (same candidate), never bypass.
3. **Behavioral sanity vs RANDOM** (METHOD 15; sequential before cell, no cell concurrent; time-box 5 min total).
   Ops: `bundle_vs_network.py` overwrites existing `--out` and writes no separate log file, so before each command
   assert externally `--out` and redirected run-log do NOT exist (record in preflight/run log); if either exists stop
   without overwriting; fresh pinned seeds base **47130**, candidate **47131**:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --opponent RANDOM --games 200 --concurrency 12 --seed 47130 --out C:/ares/tmp/coplan27/zero_world_random_base.json > C:/ares/tmp/coplan27/zero_world_random_base_run.log 2>&1
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_cue_preserve --opponent RANDOM --games 200 --concurrency 12 --seed 47131 --out C:/ares/tmp/coplan27/cue_preserve_random.json > C:/ares/tmp/coplan27/cue_preserve_random_run.log 2>&1
```
   Require both exit0, `failedGames=0`, `[NET] net counts [3]` (candidate log check), candidate `aScore >= base aScore
   - 0.05` and candidate `aScore >= 0.95`; seeds recorded. If ALERT/abnormal/pre-existing out stop and inspect.
4. **One 4 k pooled A/B swap cell vs `zero_world`** (fresh seed **47133**; time-box 60 min; no other cell/training/
   generation concurrent). **Whole-cell pre-existence check (blocking):** require the entire output directory
   `C:/ares/tmp/coplan27/cue_preserve_cell_4k` absent (not just a file), plus its `.log`, both direction JSONs
   `members-zero_world_cue_preserve-vs-zero_world.json` and `members-zero_world-vs-zero_world_cue_preserve.json`,
   their `.log`s, `members.json`, `members-*.json` all absent (league_run silently `skip (done)`s existing direction
   JSONs and `os.makedirs(..., exist_ok=True)`); record check:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_preserve:zero_world --swap --games 2000 --concurrency 12 --seed 47133 --members zero_world_cue_preserve=C:/ares/bundles/zero_world_cue_preserve/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan27/cue_preserve_cell_4k > C:/ares/tmp/coplan27/cue_preserve_cell_4k.log 2>&1
```
   No `--gate-off`, no `--extra-mask`, no `--force`. Require both direction JSONs with `games=2000`, `failedGames=0`,
   swap guard direction gap <=5.0 pts (`league_run` check), cell logs record both gate COMPARABLE on `served_net1282`,
   effective properties include all 16 flags (junkMargin 117 inherited) on both seats, net counts `[3]` expected
   `[3,3]`, candidate members JSON value string contains `C:/ares/bundles/zero_world_cue_preserve/models/value_1,
   value_2,value_3` and candidate weights sha matches; record direction scores, pooled, CI, failed counts, elapsed.
   Candidate pooled score `p = 0.5*(aScore_forward + (1 - aScore_reverse))` over both directions (draws half wins;
   matches `league_run.check_swap_pair`), 95 % CI normal `p ± 1.96*sqrt(p*(1-p)/4000)` (report direction 95 % CIs
   too). **Locked readout:** **PASS** iff `p >= 0.520` AND pooled 95 % CI low `> 0.500` AND guard/liveness pass;
   **NULL** iff `p < 0.515`; otherwise (`0.515 <= p < 0.520`, or `p >= 0.520` but CI low <=0.500)
   **INCONCLUSIVE_NO_ACCEPT** (no confirm, no anchors; archive and hand to §5). On PASS only proceed Stage 4; on
   NULL/INCONCLUSIVE stop (no confirm seed, no anchors); if guard/direction gap/failedGames fails -> cell not valid
   evidence: inspect/VOID, do not silently rerun with a different seed.

### 3.5 Stage 4 - conditional confirm + anchors ONLY after PASS (4:45-6:00; may hand off if box ends)

- Confirm cell fresh seed **47134** (same design; **whole-cell pre-existence check**: whole dir
  `C:/ares/tmp/coplan27/cue_preserve_confirm_4k`, `.log`, both direction JSONs/logs, `members*.json` all absent;
  time-box 30 min):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_preserve:zero_world --swap --games 2000 --concurrency 12 --seed 47134 --members zero_world_cue_preserve=C:/ares/bundles/zero_world_cue_preserve/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan27/cue_preserve_confirm_4k > C:/ares/tmp/coplan27/cue_preserve_confirm_4k.log 2>&1
```
  Require same PASS readout (`p >= 0.520` and CI low > 0.500, guard/liveness); if confirm NULL/INCONCLUSIVE -> do not
  promote, record; no third cell.
- Anchors (report level only, never redefine acceptance; `served_net1282`/champion models/opponent rulers only;
  whole-cell pre-existence check each out dir/files/log absent):
  - NETWORK anchor 4 000 games fresh seed **47135** (time-box 15 min; external out/log absence check):
    `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_cue_preserve --games 4000 --concurrency 12 --seed 47135 --out C:/ares/tmp/coplan27/cue_preserve_anchor_network.json > C:/ares/tmp/coplan27/cue_preserve_anchor_network_run.log 2>&1`
  - Champion-bricks anchor vs `C:/ares/bundles/champion_nosell_l5/models`, fresh seed **47136**, report-only,
    **forward-only** (no `--swap`, no `--gate-off`, fixing the known L765 reverse-gate refusal): candidate
    `zero_world_cue_preserve` is `a` (strictly gated against ruler models), ruler is `b` opponent (gated leniently).
    Pre-existence check whole directory `C:/ares/tmp/coplan27/cue_preserve_anchor_champion_bricks`, `.log`,
    `members-zero_world_cue_preserve-vs-champion_nosell_l5.json`, its `.log`, `members.json`, `members-*.json` all
    absent. Command is 2 000 games forward-only (not L765's 4 000/direction pooled swap; record direction/games
    honestly; L765 forward-only comparison 43.31 % [41.78, 44.85] is on a different seed, report-only):
    `py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_preserve:champion_nosell_l5 --games 2000 --concurrency 12 --seed 47136 --members zero_world_cue_preserve=C:/ares/bundles/zero_world_cue_preserve/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan27/cue_preserve_anchor_champion_bricks > C:/ares/tmp/coplan27/cue_preserve_anchor_champion_bricks.log 2>&1`
    If forward gate unexpectedly refuses, stop and inspect (do not add `--gate-off`); if box ends hand off command/
    artifacts; do not skip tests or rush.
- If confirm PASS: freeze candidate bundle as evidence (already frozen path; do not deploy/push main/change served
  bundle); record confirm + anchors; next fresh co-planner builds on new best and continues RULE ZERO. If not: record
  measurement, keep candidate/artifacts as evidence, no promotion.

---

## 4. Stage table, time box, disk/retention, no-silent-no-op, what NOT to do

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:20 | `ml/disk_audit.py` (free >180 GiB); absent targets incl whole dirs/logs; zero_world 16 flags/hashes tree+weights; run provenance; pack kept/heldout 262427/132443/394870 = parent rows_val; per-type heldout; saturated 7.89 %/20.19 %; names/scales; round-26 frozen hashes; served_net1282/champion read-only presence; `plan_start.txt`/`preflight.json` | existing Java/Python suites not touching frozen dirs pass; `mvn compile` exit0; assertions fail loud; no JVM running |
| 1 instruments+tests | 0:20-2:15 | `ml/train_value.py` `--cue-preserve-a2`/`--cue-preserve-weight` + frozen-parent A2 preservation loss + conditional schema/refusals/partial lifecycle; `ml/cue_preserve_common.py`; `ml/cue_preserve_screen.py`; 3 new test suites; round-26 modules untouched; `C:/ares/tmp/coplan27/build_bundle.py` template | refusal matrix before out creation/out absent incl non-canonical out; exact 30 A2 cue table match; parent copy vs loaded init_from source + mutated-parent failure; stacked implementation/base reuse/grad path/no_grad parent; preserve loss zero for identical parent/gradient reduces mismatch/eligibility mask/first-256 no extra RNG/per-cue activity/all 30 active/>=1 per batch; pre-weight preserve_loss + val exclusion; legacy non-twin/twin schema+weight bit-identity; no-torch analyzer; heldout mask exact vs train_phase; sampled heldout only; exact bootstraps/pooled CIs; A2 insufficient -> VOID new rule; 0.50 boundary and A2 fire truth tables; 19 S_ ids; VOID vs FILTER_REJECT/precedence/exit codes/no report-log-meta on VOID; atomic/prefix guards; keep all listed suites green; no frozen-dir test writes |
| 2 pilot | 2:15-3:15 | train command -> `C:/ares/runs/coplan27/v_cue_preserve`, log `train_cue_preserve_run.log`; screen command (+`cue_preserve_screen_run.log`) -> `C:/ares/tmp/coplan27/cue_preserve_pilot.json` (+`.log`/`.meta`) | training exit0/metrics exact/weight differs all six excluded/export ok/preserve_loss pre-weight finite/counters all 30 active/timing line/seconds<2400; partial output never reused (destination absent, archive to coplan27); screen exit0 GO or exit3 FILTER_REJECT or exit1 VOID (no report/log/meta on VOID); FILTER_REJECT stops all later stages; no hyperparameter/seed retuning |
| 3 bundle/gate/cell | 3:15-4:45 | `C:/ares/tmp/coplan27/build_bundle.py` -> `C:/ares/bundles/zero_world_cue_preserve` + `bundle_build.json`; brick_gate log; RANDOM base/candidate JSONs/logs seeds 47130/47131 with external out refusal; 4k swap cell `cue_preserve_cell_4k` (+log) seed 47133 | build requires screen GO/refuses existing/never deletes/zero_world pre-post untouched/candidate tree==run dir/partial archive destination absent+move only new; brick gate exit0 COMPARABLE no gate-off/extra-mask; RANDOM sanity candidate >= base-0.05 & >=0.95, failed0, nets [3]; whole cell dir/JSONs/logs/members absent before cell; cell failed0/guard<=5/gates/nets; PASS>=52.0 & CI low>50.0; NULL<51.5; else INCONCLUSIVE_NO_ACCEPT; one cell at a time; no training/generation during cell |
| 4 confirm/anchors | 4:45-6:00 (conditional) | only after PASS: confirm seed47134 `cue_preserve_confirm_4k`; NETWORK anchor seed47135; champion-bricks anchor seed47136 forward-only (no swap, no gate-off, 2000 games; report-only) | whole-cell output dir/files/logs absent before confirm/anchor; same PASS bars for confirm; anchors report-only not acceptance; if box ends freeze artifacts and hand off commands; no deploy/push/main/served edit |
| handoff/ledger | end | archive coplan27 artifacts; main agent later appends ledger row + updates WHAT_IS_TRUE one line in same change | verdict + exact bars/values/commands/hashes; every outcome names next attempt; never endpoint |

**Pre-registered power disclosure (in report):** sampling 400/type x 10 types = 4 000 rows/pack, 8 000 pooled;
held-out games ~2 400/1 600 from round-26 sample scale (exact G reported); index/rows cluster bootstrap on ~4k rows is
close to row bootstrap; derivative CI widths ~0.002-0.01 margin pts; A2 delta bar 0.50 margin pts is >20x typical
parent CI width and 7x smaller than worst round-26 collateral (3.64) but neither necessary nor sufficient for A2
non-firing because parent `heat_own` sits only 0.367 from threshold; round-26 measured candidate own/op repair CIs
~0.004-0.008 wide; fit dR2 bar -0.010/-0.005/pooled CI -0.015 as before; 4 k cell SE ≈0.79 gives 95 % CI ±1.55 pts;
PASS bar 52.0 has ~50 % power at true 52.0, ~74 % at 52.5, ~90 % at 53.0; no post-hoc threshold/cue/seed tuning.

**Disk/retention:** new writes under C: only: `C:/ares/runs/coplan27/v_cue_preserve` (~6.5 MB), bundle copy (~<50 MB),
`C:/ares/tmp/coplan27` reports/logs/meta/cell JSONs/archived partial attempts (<100 MB); total <~170 MB; free C: stays
~187 GiB (keep >180 GiB); no new pack/raw/merge/mix; never delete models/bundles/live packs; frozen coplan21-26
read-only; D: names file read-only; if any space refusal run `py -3 ml/disk_audit.py` first and follow audit classes
(no model/bundle deletion, no D: writes, no shrinking experiment). No pack/merge/mix/delete tools are called.

**No-silent-no-op table:** trainer validates all flag/column/cue/init-from/existing-out/canonical-out conditions before
output dir creation; every conflicting flag refuses; 30 A2 cue indices/scales/eligibility validated at startup; frozen
parent copy asserted equal loaded init_from source and candidate pre-step; stacked perturbed forward/base reuse pinned;
`L_preserve` pre-weight finite and exact counters/per-cue activity all 30 >0 and >=1 active cue per batch; val loss real
rows only; conditional 24-key config/20-key cue_preserve exact schema; history.json not top-level history; partial new
output never silently reused (archive destination asserted absent); screen requires exact locked args/paths/hashes/
parent tree hashes/candidate-distinct-all-six/schema/liveness/sampling/heldout proof; A2 insufficient -> VOID new rule;
screen refuses existing out/log/meta before writing; no torch import; all V_/S_ conditions exact; GO/FILTER_REJECT/VOID
exit 0/3/1; on VOID no report/log/meta/temp/sentinel preserved; build bundle requires GO/refuses existing/never
deletes/asserts/partial archive destination absent; brick gate no bypass; RANDOM sanity pre-existence checks + pinned
seeds + ALERT stops; whole-cell dir/JSON/log pre-existence checks before every league_run; cell readout from both
direction files with guard/gates/net counts; champion anchor forward-only; any flag that could do nothing fails loud
(METHOD 4).

**What NOT to do:** no code edits by co-planner; no V-gap STOP/KD repair; no audit-only round; no champion/NETWORK/
served data or models as teacher/corpus (only `served_net1282` and champion models as gate/ruler in `brick_gate`/
anchors after the offline screen, never in training/pilot evaluation; `C:/ares/pack/cycle8` and `world_ps0` are the
only pack inputs to training/screen); no external opponent corpus; no new flag/hand-written rule in deployed player;
no Java/layout/model-format/engine change; no training/generation during a cell; no `--gate-off`/`--extra-mask` anywhere;
no post-hoc tuning of lr/weight/seed/rows/sample/bars; no retry after FILTER_REJECT with changed config in this round;
no edits to zero_world/zero_world_vstop/round-26 frozen artifacts/coplan21-25; no delete models/bundles/packs; no D:
writes; no push main/served edits; no reverting pre-existing dirty items; no closure as endpoint.

---

## 5. What each verdict licenses, what it closes (METHOD 12), and RULE ZERO handover

- **`CUE_PRESERVE_FILTER_REJECT` (exit3):** this locked collateral-preserving clip-aware twin fine-tune of `value_3`
  failed one or more pre-registered held-out substantive bars (repair, fit, A2 fire gate, or max-A2-delta <=0.50). It
  is a finding about **this objective/hyperparameter configuration on these zero-lineage packs**, not about the
  possibility of a stronger player or the whole family (METHOD 12/14). No bundle/gate/cell was run. Archive exact
  candidate/model/artifacts, report exact failed `S_*` ids, do not tune lr/weight/seed/slot/sample/bars in this round.
  **Next attempts named:** (a) type-focused live decision pilot on `SELL_CARDS_LAST_ROUND` (headroom 143.9) with a
  fresh cheap outcome-validated teacher screen (never V-gap STOP) and read-only capture if needed; (b) residual-target
  model with exact score-difference addition (new Java/format, ~1 day, only via fresh signed plan); (c) blue STOP
  outcome validation with `freeBlueAction` exclusion and a new reliability screen; (d) trio-wide twin repair with A2
  preservation only via fresh signed plan; (e) explicit owner constraint-change proposal (data/teacher/ruler/compute;
  self-play-only stands; no champion/NETWORK teacher/corpus without owner sign; priced). Never "closed, therefore done."
- **`CUE_PRESERVE_GO` + brick-gate fail/VOID:** offline repair/preservation generalized on held-out games, but the
  candidate cannot enter a cell until brick gate COMPARABLE; fix only instrument/build bugs (same candidate), never
  bypass `--gate-off`/`--extra-mask`; if candidate provenance/shape itself fails, stop and hand off as OPEN.
- **`CUE_PRESERVE_GO` + cell NULL (<51.5 %) or INCONCLUSIVE (51.5-52.0 / CI low <=50):** the one-member
  collateral-preserving cue-repair mechanism was executable, passed its offline screen and gate, but did not clear
  the 4 k strength bar; record as measured null/inconclusive statement about this one-member same-corpus regularizer
  (not a ceiling). No confirm/anchors. **Next attempts:** (a) type-focused live decision pilot on
  `SELL_CARDS_LAST_ROUND` / `DRAFT_CARDS` / `PERFORM_BLUE_ACTION` with new outcome-validated teacher screen and named
  live consumer (first non-twin priority); (b) residual-target exact score-difference value model; (c) trio-wide
  twin+A2 preservation repair if single-member point estimate worth ensemble scaling, via fresh signed plan; (d) blue
  STOP outcome validation; (e) fresh self-play corpus/world/league or search-amplified teacher only with genuine new
  mechanism + named consumer + cheap pre-screen; (f) explicit owner constraint-change proposal (self-play-only stands;
  no champion/NETWORK teacher/corpus without owner sign; priced). Never an endpoint.
- **`CUE_PRESERVE_GO` + 4 k PASS, confirm PASS:** genuine measured strength gain candidate; freeze bundle/artifacts
  (no deploy/push/served edit); anchors reported; next fresh co-planner builds on new best and continues RULE ZERO
  (type-focused decision pilot, residual-target model, trio-wide repair with A2 preservation, or owner constraint
  change).
- **`CUE_PRESERVE_GO` + 4 k PASS, confirm NULL/INCONCLUSIVE:** no promotion; record non-replication/exact values; next
  attempts as above (no third cell, no retune in-round).
- **VOID (exit1) or implementation failure:** fix/rerun identical config once inside box; persistent failure hand off
  OPEN with exact command/logs; never silently reuse partial output; never change config to escape VOID.
- **Owner constraint changes (never unilateral):** self-play-only stands; champion/NETWORK/served data or model as
  teacher/corpus is refused without explicit owner sign (L769); owner's own games not re-proposed; a priced proposal
  for more compute/data/teacher/ruler is named only as a signable request, never as an endpoint or self-authorized.
