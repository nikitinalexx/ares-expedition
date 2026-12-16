# COPLAN round 28 - the zero lineage: residual-target value trio with exact score-difference addition (new `value_mlp_residual` kind, pure Java), held-out game-disjoint screen, brick gate, liveness, and one 4 k pooled A/B-swap cell (16/12)

Co-planner proposal for the adversarial critic and the main agent. This plan is built under the owner's self-play-only,
new-information/mechanism-first, cheap-pilot-before-large-spend, and "real strength gains, not same-data regularizer
tweaks" rules. Per METHOD 27/28 the main agent implements only after the critic signs this file. The co-planner edited no
code, ledger, test, model, bundle, training, generation or cell; this plan file is the only write. All new writes are on
C: only; `D:/ares/tmp/names_2026-12a.json` is read-only.

**Withdrawn / not proposed here:** repeat of the round-26/27 clip-aware score-twin / A2-preservation regularizer on
`value_3` or on the trio (same-data regularizer; round-26 FILTER_REJECT L799, round-27 4 k NULL L800); repeat of the
V-gap STOP teacher (L797) or naive per-state terminal paired labels (L344/L354/L794/L795/L797); policy
`policyChoice` on hand menus (L175/L192 closed: -7); junkGate on `SELL_CARDS_LAST_ROUND` (L606/L607: -3.4); true-mask
single-brick variants (L787-L790: null); per-type from-scratch masked value specialists (L785: NO-GO); listwise policy
distillation (L791: NO_GO); forced-STOP/league value corpora (L792/L793: FILTER_REJECT); any audit-only round without a new
mechanism; any champion/NETWORK/served model or data as teacher/corpus (gate/ruler only after the offline screen); any
hand-written rule in the deployed player; ND4J/DL4J/CUDA in `pom.xml` (offline torch in `ml/` only); any `--gate-off` or
`--extra-mask` on the candidate cell/gate; model/bundle/pack deletion; D: writes; `main` push or served-player/bundle edit.

---

## 1. State read, new information, mechanism, prior

### 1.1 State verified for this plan (read-only at plan time)

- Best zero-lineage player unchanged: **`zero_world` 58.6 % [57.1, 60.1]** vs NETWORK 4 k (L762); **43.24 %
  [42.16, 44.33]** vs frozen `champion_nosell_l5` bricks 4 k/direction (L765); served champion 66.3 %. Search=off 15.8 %,
  sell=true 0.8 % (L762). `zero_world` exact 16 flags, stored commit `fb944acb`, HEAD now `c72992c5` (record the actual
  implementation HEAD/source-diff hash in meta; keep `zero_world_stored_commit=fb944acb`).
- Model tree/weights identities (L800 preflight): value_1 tree `47408ad3d8dbe26a` weights
  `0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831`; value_2 `7cc7ce88f97ffd06` /
  `18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249`; value_3 `a84efd15882153b1` /
  `7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378`; phase `facae1db0518a6bf` /
  `06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7`; mulligan `7ea08f1e7264ec3a` /
  `6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478`; policy `0b0b921b7f7b06f5`. Value nets:
  `value_mlp`, obsSize 1282, hidden [512,256], clip 40.0, weightsCount 791045, observationHash
  `bb5a02d3f816b7bb`.
- Zero-lineage packs only: `C:/ares/pack/cycle8` 36 000 games kept 2 619 207/raw 2 825 738 heldout 262 427 rows
  (3 600 games) saturated |margin|>=60 0.07888; `C:/ares/pack/world_ps0` 18 000 games kept 1 323 716/raw 1 422 675
  heldout 132 443 rows (1 801 games) saturated 0.20191; total kept 3 942 923, heldout 394 870 = parent `v_world`
  rows_val; 54 000 games; cross-pack game-id overlap 0; both obs1282/hash `bb5a02d3f816b7bb`/layout `2026-12a`, no
  `SELL_CARDS`. `D:/ares/tmp/names_2026-12a.json` read-only 1282 names; raw scores at columns 727/728
  `score:my_winning_points` / `score:opponent_winning_points` (scale 1.0; written raw by `ObservationBuilder` as
  `winPointsService.countWinPoints(player,game)`).
- Parent training data: value_1 `C:/ares/pack/cycle7` (36 k, deleted), value_2 `C:/ares/pack/cycle8` (36 k), value_3
  `C:/ares/pack/world_c8` (54 k, merge of cycle8+world_ps0, deleted). Live packs are cycle8 and world_ps0 only.
- Round-27 result (L800, just closed): A2-preserving clip-aware score-twin repair of `value_3` (`--cue-preserve-a2
  --cue-preserve-weight 50`) trained cleanly and passed all 19 held-out screen conditions (`CUE_PRESERVE_GO`), brick gate
  COMPARABLE, RANDOM sanity 99.5/100 %, but the locked 4 k pooled swap cell vs `zero_world` was **NULL 49.85 %
  [48.30, 51.40]** (direction gap 0.5, failed 0) -> no confirm/anchors. Frozen artifacts under
  `C:/ares/tmp/coplan27/`, `C:/ares/runs/coplan27/v_cue_preserve`, `C:/ares/bundles/zero_world_cue_preserve`.
- Round-25 audit (L798): `decision_value_audit` on held-out game-disjoint rows found Gate A1 fires `score_my_points`:
  deployed value trio prices +1 own VP at only +0.2473 margin pts cycle8 / +0.2388 world_ps0 (both < +0.25, CI high <
  +0.50); per-member own-point derivatives value_1/2/3 = 0.243/0.258/0.241 (cycle8) and 0.236/0.250/0.230 (world_ps0).
  Gate B headroom top: `SELL_CARDS_LAST_ROUND` 143.875 (freq 146.885 menus/game, lowConfRate .9795, deployed STOP .2045),
  `DRAFT_CARDS` 55.975, `PERFORM_BLUE_ACTION` 41.08, `STANDARD_ACTION` 28.895, `DISCARD_CARDS` 9.345. Gate C clean.
- Record on hand-card/sale levers: `policyChoice` on hand menus -7 pts (L175/L192); junkGate on the forced sale -3.4 pts
  (L606/L607); true-mask variants all null (L787-L790); from-scratch per-type masked value specialists NO-GO (L785);
  paired per-state STOP/ACT terminal labels unreliable (L344/L354/L794/L795) and V-gap STOP anti-predictive (L797);
  unmask-only null (L309). Gate B headroom is a frequency x low-confidence proxy, not a measured play gain.

### 1.2 New information, mechanism and honest scope

**Primary mechanism: exact additive decomposition of the final margin into the observable current score difference
plus a learned remaining margin, enforced by a new model kind loaded by the same pure-Java value inference.**

For a state `s`, let `S(s) = ownPoints(s) - oppPoints(s)` from raw observation columns 727 and 728, and let
`M(s) = final own score - final opponent score` be the game-label margin used by every deployed margin critic. Train a
value network `f_r` to predict

```
R(s) = M(s) - S(s)          (remaining margin), target = clip(R(s) / 20, -3, 3)
```

on the same zero-lineage self-play packs (`cycle8`, `world_ps0`), with the two score columns **excluded from the network
input** in addition to the existing 268 `cards:in_my_hand_` columns. At inference, for every observation `obs`:

```
logit_abs(obs) = raw_network_logit(obs) + (obs[727] - obs[728]) / 20.0
```

This is an exact algebraic identity, not a hand-tuned regularizer: the derivative of the deployed critic with respect
to own winning points is exactly `+1` (and opponent points exactly `-1`) in margin units for every state, with no
off-manifold perturbation, no hand-set weight, no 256-row subset and no frozen-parent Jacobian. It removes a measured
function-form bias (Gate A1: the deployed trio gives only ~0.24 margin pts per own VP because the network must
reconstruct an exactly visible linear quantity through correlated features and a clipped nonlinear MLP) and it lowers
target variance by removing the current score level from the regression label. The named live consumer is the existing
pure-Java search path (`OnePlySearch` -> `MlpValueModel.logit`/`batchLogits` -> `logit`, `valueAt`, `symmetricScore`,
`projectToNextDecision`, mulligan value and all diagnostics): candidate afterstates that differ in current winning points
(immediate scoring/TR/points gains, milestones, standard projects, blue actions, end-game) are re-ranked by the exact
score difference instead of the attenuated one. **The skip is inert across any candidate menu whose afterstates share
the same current score difference** (the added `(S - S)` cancels exactly); for those menus any live change comes only
from the retrained residual network weights, not from the skip. The skip itself changes ranking only that subset of
menus whose candidates differ in current `ownPoints - oppPoints` (or in the opponent-public mirror through
`symmetricScore`). Symmetric-score compatibility: `buildPublic` swaps the public score columns for the opponent, so
`(S_mine - S_opp_public)/2 = S_mine` with `opponentWeight=1`. All other bricks, the 16 deploy flags, the observation layout
and the policy/phase/mulligan weights are unchanged.

**What this adds and what it does not.** It adds no new games, no new teacher, no new corpus, no external opponent, no
observation layout change and no deployed hand-written rule. It is a new model kind (`value_mlp_residual`) and new
functional form with exact score semantics; the three value members are retrained coherently as one value-trio brick
(the trio is one brick in DESIGN §1). Honest owner caveat: it is still trained on the same two zero-lineage self-play
packs, and round 26/27 showed that a one-member same-corpus derivative repair did not move 4 k play; this is a
trio-wide, exact, architecture/function-form change, not a weighted loss tweak, but the play-gain prior is only
low-to-moderate. Target clipping note: the residual target is clipped at `|R|=|M-S|<=60` while inference adds the
unclipped score difference; absolute predictions can exceed the ±3 (`±60` margin pts) clipped target on saturated final
margins (observed `|margin|>=60` fraction ~7.9 % cycle8 / ~21.2 % world_ps0 in sampled rows; `|M-S|>=60` ~4.9 %/~13.1 %).
The screen therefore reports saturated vs unsaturated fit splits for both absolute and residual targets so a
FILTER_REJECT is not mistaken for a clipping artifact. A NULL or FILTER_REJECT is a legitimate finding about this recipe
and hands to RULE ZERO.

**Locked trio and data provenance (three distinct corpus strings, disclosed overlap):**

| slot | run dir | data | games | rows_train / rows_val |
|---|---|---|---|---|
| value_1 | `C:/ares/runs/coplan28/res_c8` | `C:/ares/pack/cycle8` | 36 000 | 2 356 780 / 262 427 |
| value_2 | `C:/ares/runs/coplan28/res_world` | `C:/ares/pack/world_ps0` | 18 000 | 1 191 273 / 132 443 |
| value_3 | `C:/ares/runs/coplan28/res_both` | `C:/ares/pack/cycle8,C:/ares/pack/world_ps0` | 54 000 | 3 548 053 / 394 870 |

`res_both` includes the rows of both live packs (the same overlap pattern as parent value_3 `world_c8`); the gate's
distinct-corpora rule is satisfied by three distinct `data` provenance strings (cycle8 / world_ps0 / cycle8+world_ps0).
Disclose this overlap plainly; do not call the three corpora disjoint. No new pack/merge/mix/raw corpus is created.

**Locked recipe:** same deployed margin recipe as the zero lineage (`--target margin --target-clip 3.0 --margin-scale
20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1
--rows-per-game 0 --seed 1 --drop-prefix cards:in_my_hand_`), plus `--residual-score`; no init-from (from scratch), no
tuning, no seed shopping. All three runs sequential, one process at a time.

**Questions the round answers:** does replacing the value trio with exact residual-target models with score-difference
addition (a) pass the held-out game-disjoint mechanism/safety/fit screen and gate COMPARABLE with live behavior change
(GO), and if so (b) change zero-lineage strength in one locked 4 k pooled A/B-swap cell vs `zero_world`?

### 1.3 Prior and honest risks

- Prior for screen GO: **low-to-moderate overall**; high on exact derivative/liveness by construction if the artifact
  contract holds; moderate on fit (residual target lower variance, but retraining all three from scratch on available
  packs; `res_world` has only 18 k games); **A2 preservation is a strict, untested bar for from-scratch members**: the
  `S_preserve_A2_trio_delta <= 0.50` value was calibrated against the warm-started round-27 candidate (max delta 0.084)
  and has not been validated for three from-scratch members, one trained on 18 k world games against a 36 k-game parent
  slot; an A2 FILTER_REJECT is a finding about this from-scratch recipe, not evidence that residual scoring fails.
  Prior for play gain: low-to-moderate; owner skepticism of same-data work is warranted; a NULL is likely and goes to
  RULE ZERO.
- No same-data retune: one locked screen + bundle/gate/liveness/RANDOM + one 4 k cell; confirm/anchors only after PASS.
- Risks named for the critic: (i) the residual target clips remaining margin at ±60 while inference adds unclipped score
  difference; defined, reported as saturated/unsaturated fit splits, not retuned; (ii) the residual model output is no
  longer bounded by training target clip, matching the existing parent model's unclipped inference; (iii) model-kind/mask
  gate changes must not weaken the champion mask guard (explicit 270 = 268 hand + 2 score rule for residual kind only; no
  `--extra-mask`); (iv) Java/Python forward parity, raw-score/reference inputs, and old-model byte-identity are blocking
  tests; (v) A2 safety can FILTER_REJECT before cell; (vi) the 4 k ruler resolves ~±1.55 pts; a true gain below ~1 pt
  may be NULL; (vii) same-data/no-new-information skepticism stands.

---

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Residual-target value trio with exact score-difference addition (`value_mlp_residual`, pure Java) + held-out screen + gate/liveness + one 4 k pooled swap cell (THIS PLAN)** | Directly fixes the measured Gate A1 function-form defect (own VP derivative ~0.24 instead of ~1) by exact algebraic decomposition `M = (M-S)+S`; new model kind with exact +1/-1 score derivative for all three members, lower-variance residual label, named live consumer (search ranking on VP-changing candidates), no new corpus/teacher, cheap held-out screen before bundle/cell. | Stage 0 ~20 min; instruments+tests ~3.5 h; 3 GPU trains ~2-8 min + screen ~30-60 s; bundle/gate/liveness/random ~15 min; 4 k cell ~35 min; total box ~10 h, artifacts <200 MB C:. Screen GO prior moderate; play gain low-to-moderate. | **PRIMARY.** Cleanest in-constraint mechanism that is not a hand-tuned same-data regularizer; exact, falsifiable, all-trio coherent, no teacher-validity trap. |
| **2** | **Type-focused live decision pilot on `SELL_CARDS_LAST_ROUND` (headroom 143.9; 29 377 count>=2 menus/200; lowConf .9795; deployed STOP .2045), then `DRAFT_CARDS`/`PERFORM_BLUE_ACTION`** | High live decision mass and large frequency; but Gate B headroom is frequency x lowConf proxy, not outcome gain. Needs a new cheap outcome-validated teacher screen (not V-gap STOP, not naive per-state terminal labels) and likely a new read-only Java capture/fork (`SellLastRoundDiagnostic`/`SelfPlayMain --mode selllast`: capture mandatory-sale menus STOP absent, force top1 vs alt card in K shared worlds, no live change; tests). Record: policyChoice hand menus -7 (L175/L192), sale junkGate -3.4 (L606/L607), per-state terminal labels noisy (L344/L354/L794/L795), V-gap STOP refuted (L797), per-type specialists NO-GO (L785). | Harness ~2 h + teacher-validity pilot ~1-2 h; prior low-moderate until a low-variance non-terminal teacher/aggregate outcome is demonstrated. | Not primary: no validated cheap teacher exists today; a real pilot must first solve teacher validity. Named first non-value RULE ZERO next attempt after this line closes/owner priority; do not launch a teacherless sale training run. |
| **3** | **Trio-wide twin+A2 preservation** (same clip-aware twin + frozen-parent A2 preservation loss on all three value members; moves ensemble derivative ~0.48 toward ~0.9) | Reuses round-26/27 instruments; no Java/format change. But it is the same-data weighted regularizer the owner is skeptical of, round-27 one-member cell was NULL 49.85 %, 3 bricks with parent-specific frozen Jacobians and the 3-corpora provenance friction (only 2 live packs); no new information. | 3x train + adapted 3-candidate screen ~1 h; prior low. | Not primary; fresh signed plan only if owner explicitly wants ensemble scaling of the regularizer. |
| **4** | **Blue STOP gate outcome validation (`PERFORM_BLUE_ACTION` STOP 65535) with `guaranteedActions.freeBlueAction` exclusion** | Headroom 41.1; blue menus 14 247 count>=2/200; prior stop-gate teacher V-gap and paired terminal labels both refuted (L794/L795/L797); needs a new reliability/teacher screen; policy STOP on blue is 0 currently. | ~2 h harness/tests + ~30-40 min pilot; prior low-moderate. | Not primary; later RULE ZERO attempt only with new reliability screen and freeBlueAction exclusion. |
| **5** | **New self-play corpus/world/teacher/architecture only with genuine new mechanism + named live consumer + cheap pre-screen** | Own-play ladder saturated (L747), worlds exhausted (L758), forced-STOP/league value corpora FILTER_REJECT (L792/L793), policy loop/listwise NO_GO/saturated (L791/L617), search levers and per-type critics closed; history/sequence recurrence or new observation features would need a measured deficit + multi-day Java/corpus cost. | Multi-hour to days; prior low without a new mechanism/consumer. | Not primary; only via a fresh signed plan with mechanism + cheap pilot first. |
| **6** | **Explicit priced owner constraint-change proposal (data source/teacher/ruler/compute)** | Self-play-only stands (L769); champion/NETWORK/served data or models as teacher/corpus declined; owner's games not re-proposed; ruler below ~1 point unresolved. Priced options: longer-horizon/sequence encoder, deeper-search teacher compute, new ruler (paired/sequential), or explicit owner-sign data source. | Proposal with cost/sign; no unilateral prior. | Never an endpoint; named in RULE ZERO if all in-constraint attempts close. |

**Rejected tweaks (not this plan):** one-member residual replacement or residual only `value_3` (round 26/27 showed a
0.19 ensemble-derivative move is too small and single-member swaps are noisy); adding score-derived hand features or
post-hoc scalar calibration of the parent trio (calibration does not fix the functional score derivative and changes no
training data; less clean than exact residual retrain); `policyChoice`, `junkMargins`, hand-mask/unmask repeats; any
post-hoc retune after FILTER_REJECT.

**Fallback design only (not executed or implemented in round 28; requires its own fresh signed plan):** if a later round
takes alternative 2 (`SELL_CARDS_LAST_ROUND`), the new read-only Java instrument is pinned as
`src/main/java/com/terraforming/ares/selfplay/SellLastRoundDiagnostic.java` plus `SelfPlayMain --mode selllast`. Exact
args: `--out PATH` (absolute C: output, refuse existing, atomic write; path prefix chosen by that round's plan),
`--positions N`, `--worlds K`, `--seed0 S`, `--minTurn A`, `--maxTurn B`, `--threads T`. It must capture only live
non-search `SELL_CARDS_LAST_ROUND` menus with STOP absent (hand > 10), count >= 2, record full observation, menu ids/
features, deployed chosen card via `afterChoice`, search scores via `SearchScores.peek`; then in K shared determinized
worlds force the deployed card vs the search second-ranked (or policy-argmax) alternative, assert `Force.uses==1` per
arm/world and paired world seeds, no live choice change, no row for STOP-present/single-candidate menus, exact counters,
and no `--out` overwrite. Java test `SellLastRoundDiagnosticTest` covers force-use, paired seeds, STOP-present exclusion,
atomic refusal, and unchanged live choice. Before any training, a cheap pilot (~240 positions x K=8, ~20-30 min) must
pass an outcome-validated teacher screen: split-half reliability of the per-state paired delta, mean paired direction,
positive share, MDE, and a pre-registered `>=` bar; only a validated paired direction licenses a pairwise sale-card
teacher/consumer (never V-gap STOP, never naive single-game terminal labels, never policyChoice/reheated junkGate). This
is explicitly a future RULE ZERO instrument design, not part of round-28 implementation or spend.

---

## 3. Locked primary design

### 3.0 Clock, paths, invariants

- Declared box: **10 h total for Stages 0-4 plus handoff**, origin `C:/ares/tmp/coplan28/plan_start.txt` (if box ends,
  freeze artifacts and hand off exact next command; never skip tests or hurry a cell).
- All new writes on **C: only**: repo code/tests in `ml/` and `src/`; runs under `C:/ares/runs/coplan28/`; bundle
  `C:/ares/bundles/zero_world_residual/`; all reports/logs/meta/preflight/partial archives under `C:/ares/tmp/coplan28/`.
  No new pack, merge, mix, raw corpus or generation. `D:/ares/tmp/names_2026-12a.json` read-only; no D: writes.
- Never touch/delete models, bundles, live packs, `zero_world`, or frozen `coplan21-27` artifacts. Pre-existing dirty
  worktree items untouched. No `main` push, no served-player/bundle edit, no `system.properties`/`pom.xml` edit.
- No new deployed flag and no hand-written decision rule. New Java change is **model inference support only** for
  `value_mlp_residual` (the model metadata declares the exact score add); old `value_mlp` path byte-identical. Python
  changes are trainer/model tooling/screen/liveness/tests only.
- Keep all stop-gate/profile/VSTOP/Vgap/replay/comparable/train_value/cue-twin/cue-preserve suites green and untouched;
  do not edit frozen round 21-27 modules/tests. If a space refusal ever occurs: run `py -3 ml/disk_audit.py` first; never
  delete models/bundles or shrink an experiment.

### 3.1 Stage 0 - read-only preflight (0:00-0:20; C: only)

- Run `py -3 ml/disk_audit.py`; require free C: ~187 GiB (>180). Assert `C:/ares/tmp/coplan28/` and
  `C:/ares/tmp/coplan28/plan_start.txt` are absent before writing `plan_start.txt` (C: only); assert absent before every
  later writer: entire directories `C:/ares/runs/coplan28/`, `C:/ares/bundles/zero_world_residual/`, and under
  `C:/ares/tmp/coplan28/`: `plan_start.txt`, `preflight.json`, `preflight.log`, `build_bundle.py`, `bundle_build.json`,
  `residual_pilot.json` (+ `.log`/`.meta`), `residual_screen_run.log`, `decprofile_parent.json`,
  `decprofile_candidate.json`, `decprofile_parent_run.log`, `decprofile_candidate_run.log`,
  `residual_liveness_run.log`, `train_res_c8_run.log`, `train_res_world_run.log`, `train_res_both_run.log`,
  `build_bundle.log`, `brick_gate_residual.log`, `zero_world_random_base.json`, `zero_world_random_base_run.log`,
  `residual_random.json`, `residual_random_run.log`, `residual_anchor_network.json`,
  `residual_anchor_network_run.log`, cell/confirm/anchor dirs/logs (`residual_cell_4k`, `residual_confirm_4k`,
  `residual_anchor_champion_bricks` and their `.log`s, `members*.json`), and partial/void archive names
  `partial_<member>_attempt<N>`, `partial_<member>_attempt<N>.log`, `void_<member>_attempt<N>`,
  `void_<member>_attempt<N>.log`, `zero_world_residual_partial_attempt<N>` for any N intended (destination asserted
  absent at archive time). Record pre-existence assertions. Every external shell
  redirect destination is asserted absent immediately before its command; because `>` overwrites, a rerun after
  VOID/partial first moves the old external log to an absent `void_<name>_attempt<N>.log`/`partial_<name>_attempt<N>.log`
  under `C:/ares/tmp/coplan28/` before asserting the original redirect path absent again.
- Verify `C:/ares/bundles/zero_world/RUN.json`: exact 16 flag keys/values (12 non-model + 4 model-path flags), stored
  commit `fb944acb`, policy 14 head dirs (`BUILD_CARD`, `DRAFT_CARDS`, `PICK_PHASE`, `STANDARD_ACTION`,
  `PERFORM_BLUE_ACTION`, `DISCARD_CARDS`, `SELL_CARDS`, `SELL_CARDS_LAST_ROUND`, `BUILD_PAYMENT`, `PICK_CORPORATION`,
  `BLUE_INPUT`, `BUILD_INPUT`, `MULLIGAN`, `UNMI_RT`), `STANDARD_ACTION/model.json` schemaHash `0d05f00f83333ee9`,
  modelHash `cb4435f2c565373b`, weightsCount 369157.
- Verify model tree+weights hashes of value_1/2/3, phase, mulligan, policy against §1.1 (full 64-char + 16-char tree
  prefix); value_mlp metadata obsSize 1282, hidden [512,256], clip 40.0, weightsCount 791045, observationHash
  `bb5a02d3f816b7bb`; record zero_world full tree hash pre/post; verify parent provenance (`value_1 <- zero_cycle7/v_c7`,
  `value_2 <- zero_cycle8/v_c8`, `value_3 <- zero_world/v_world`); round-26/27 frozen candidate/report hashes match L799/
  L800 and remain untouched; `served_net1282` and `2026-12-12_ach1282/models` and `champion_nosell_l5/models` present
  read-only (gate/ruler only, never teacher/corpus); `champion_nosell_l5` is lineage cycle 5 and cannot pass strict
  distinct-corpora gate (L765) -> Stage-4 anchor forward-only.
- Verify packs `cycle8` and `world_ps0`: manifests obsSize 1282, observationHash `bb5a02d3f816b7bb`, layout contains
  `2026-12a`, exact manifest source strings **`C:/ares/spl/cycle8`** and **`C:/ares/spl/world_ps0`** (lowercase on disk;
  do not use an uppercase `C:/ARES/SPL/` startswith check), SELL_CARDS absent, zero-lineage self-play recipes as §1.1;
  kept/raw/heldout counts and canonical 10% split counts exactly 262 427/3 600 and 132 443/1 801 = 394 870 = parent
  `v_world` rows_val; cross-pack game-id overlap 0; per-type heldout counts; saturated fractions 0.07888/0.20191.
  Record parent `rows_val` formula/code proof (`train_value.load_packed` validation mask, train_idx-only
  permutations/stats, best-epoch selection; no leakage).
- Verify names/scales: `D:/ares/tmp/names_2026-12a.json` length 1282, names[727]=`score:my_winning_points`,
  names[728]=`score:opponent_winning_points`, raw scale 1.0; milestone cols 1260..1281, resource columns
  81/87/88/89/259/265/266/267, extra round col 997. Verify `ObservationBuilder.size()==1282` and
  `winPointsService.countWinPoints` raw values match columns 727/728 on sampled pack rows.
- Record nominal baselines 58.6 % vs NETWORK (L762), 43.24 % vs champion bricks (L765), L765 forward-only champion
  anchor 43.31 % [41.78,44.85] (different seed, report-only), repo HEAD c72992c5, dirty items, no JVM/cell/training
  running (`Get-Process java` empty), no locks. Write `C:/ares/tmp/coplan28/preflight.json` and `preflight.log`.
- Build/test baseline: `mvn -s .mvn/settings.xml -q -DskipTests compile` (fallback `mvn -q -DskipTests compile`);
  targeted Java suite and existing Python suites green (honest frozen-dir test exclusions if any, as round 27: exclude
  `test_parent_stop_preflight.py`/`test_stop_label_collect.py` only if they write frozen coplan dirs; record exact
  exclusion). Explicitly run and record `ml/tests/test_stop_gate_source_guard.py` and the complete existing suite list
  in §3.2d. No new test may write frozen coplan21-27 dirs.

### 3.2 Stage 1 - instruments + tests (0:20-4:00; no training/cell/generation before the pre-use gate passes)

#### 3.2a Java pure-Java inference: `MlpValueModel` new residual kind

File: `src/main/java/com/terraforming/ares/services/agent/MlpValueModel.java` (and doc comment). No change to
`OnePlySearch`, `NeuralPolicy`, `ObservationBuilder`, engine rules or deployed flags: residual addition lives inside
`MlpValueModel.logit`/`batchLogits`, so every existing consumer reads the exact absolute critic automatically.

- Accept two kinds with `version==1`: legacy `value_mlp` exactly as today (same metadata, same arithmetic, no residual
  field required; reject unknown kind), and new `value_mlp_residual`. For `value_mlp_residual`, require a `residual`
  JSON object with exact keys `ownColumn`=727, `oppColumn`=728, `marginScale`=20.0; validate integer columns in
  `[0,obsSize)`, distinct, `obsSize==ObservationBuilder.size()==1282`, finite positive `marginScale`, exact
  `observationHash`/`weightsCount`/weights SHA as today; reject missing/extra/wrong residual metadata or residual kind
  with legacy mask/columns. Legacy model metadata with a `residual` field is refused (prevents silent mislabeling).
- **Defense in depth at load for `value_mlp_residual` (blocking):** after reading `mean`, `std`, `w1T`, require at the
  score columns `ownColumn=727` and `oppColumn=728`: first-layer weights `w1[:,own]` and `w1[:,opp]` are **exactly zero**
  (all 512 first-hidden units), `mean[own]==0f`, `mean[opp]==0f`, `std[own]==1f`, `std[opp]==1f`; any violation refuses
  load (a mislabeled residual model that still reads the score columns would double-count and break the exact ±1
  derivative). Reject `value_mlp_residual` without `residual`, `value_mlp` with `residual`, wrong `version`, missing/
  extra/wrong residual keys, wrong column names/scale, column out-of-range, non-finite/zero/negative marginScale.
- Fields: `private final boolean residual; private final int residualOwnColumn, residualOppColumn; private final float
  residualMarginScale;` (false/0/0/1 for legacy).
- `logit(float[] obs)`: compute the existing raw network logit exactly as today; if `residual`, validate
  `Float.isFinite(obs[own])` and `Float.isFinite(obs[opp])`, add
  `(obs[own] - obs[opp]) / residualMarginScale` in float arithmetic, validate the **post-residual** result finite before
  returning, else return raw network logit unchanged bit-for-bit (with existing finite result check). `batchLogits(float[][]
  observations, int count)`: compute raw batch logits as today, then if `residual` validate both score observations per
  row finite, add the same term per row, validate every post-residual result finite, and return; must equal single-row
  `logit` bit-for-bit on synthetic residual models (tested). `reference.json` check compares **absolute** logit (raw +
  residual) to the trainer's reference logits; old models unaffected.
- Expose package-private or public getters `isResidual()`, `residualOwnColumn()`, `residualOppColumn()`,
  `residualMarginScale()` for diagnostics/tests only; no behavior flags.
- New Java test `src/test/java/com/terraforming/ares/services/agent/ResidualValueModelTest.java`:
  * synthetic `value_mlp` legacy model writes/loads and `logit` matches old formula bit-for-bit; legacy + `residual` field
    refused; residual kind missing/extra/wrong metadata refuses;
  * synthetic `value_mlp_residual` model JSON with reference absolute logits loads and passes reference check; raw
    network weights on score columns are zero and mean/std contract exact; **a synthetic residual model with nonzero
    `w1[:,own]` or `w1[:,opp]`, or non-0/j mean/std on score columns, is rejected at load**;
  * `logit(obs + e727)` increases by exactly `+1/20` (within `1e-6f`) and `obs + e728` decreases by exactly `1/20`, on
    sparse/dense/zero rows; combined `+3 own, -2 opp` gives `+5/20`;
  * `batchLogits` equals `logit` bit-for-bit (`Float.floatToIntBits`) on residual models across sparse/dense/mixed rows;
  * invalid residual metadata (missing keys, wrong columns, non-finite/zero marginScale, column out of range, duplicate
    own/opp, wrong obsSize/version) refuses at load with IOException/IllegalArgumentException; weights SHA/size mismatch
    refuses;
  * NaN/Inf in score columns or a non-finite post-residual result in `logit` and `batchLogits` refuses loudly
    (`IllegalStateException`);
  * `ObservationBuilder.size()==1282`, names[727]/[728] exact, and actual `ObservationBuilder` score columns are raw
    winning points (compare one fresh game row values to `WinPointsService.countWinPoints`).
- Keep existing `ValueBatchParityTest` untouched/green; add residual parity coverage in the new class. Keep
  `CriticHandBlindnessTest` and all stop-gate/search config tests green and untouched.

#### 3.2b Python trainer and model tooling: `--residual-score`

File: `ml/train_value.py` (default-off path untouched except shared residual-aware helpers). Add CLI flag
`--residual-score` (`store_true`, default False).

- **Legacy compatibility (blocking):** when off, existing behavior/output weights/metrics schema/config keys/history stay
  exactly as before (in particular round-27 cue-twin/preserve-on and legacy margin-off schemas); bit-identical on a tiny
  fixture test for legacy margin and `--cue-twins`; no `residual_score` config/top-level key when off;
  `--residual-score` conflicts are loud refusals before `os.makedirs(args.out)` and `--out` stays absent on refusal.
- **Flag contract and refusal matrix (all before `os.makedirs(args.out)`; `--out` stays absent on every refusal):**
  `--residual-score` is accepted only when **every accepted flag equals its locked value/default** and every
  behavior-changing flag has its locked value. Required/accepted flags and exact values:
  * `--packed` one of the three canonical strings below; `--out` the matching canonical path below; `--names
    D:/ares/tmp/names_2026-12a.json` exact (read-only), length 1282, names[727]/[728] exact; `--device auto|cpu|cuda`
    (record actual device).
  * `--target margin`, `--target-clip 3.0`, `--margin-scale 20.0`, `--hidden 512,256`, `--scale max99`, `--clip 40.0`,
    `--epochs 4`, `--batch 4096`, `--lr 1e-3`, `--weight-decay 1e-3`, `--val-fraction 0.1`, `--rows-per-game 0`,
    `--seed 1`, `--optimizer adam`, `--momentum 0.9`, `--drop-prefix cards:in_my_hand_` (REQUIRED, not refused),
    `--games-limit 0`, `--stats random` (explicitly locked; `--stats head` refused), `--train-eval-games 0`,
    `--train-eval-rows 0`, `--batch-probe 0`, `--steps 0`, `--val-every 10`, `--pool-ram-gb 8.0`, `--score-scale 30.0`
    (inactive default; any deviation refused), `--cue-twin-weight 0.0`, `--cue-preserve-weight 0.0`, `--td-steps 1`,
    `--seats ""`, `--seat -1`, `--weight-by off`, `--dropout-first 0.0`, `--dropout-second 0.0`, and default shuffle
    true (`--no-shuffle` refused).
  * Refused explicitly (loud before output creation): `--data`, `--stream`, `--types`, `--token-twins`, `--td-bootstrap`
    nonempty, `--include-afterstates`, `--balance-outcome`, `--train-columns` nonempty, `--init-from` nonempty,
    `--cue-twins`, `--cue-preserve-a2`, `--drop-hand-identity`, `--drop-hand-all`, `--drop-unprefixed`,
    `--scale-vector` nonempty, any non-default value of any option above, any unknown/existing `--out`, any missing/
    noncanonical/relative/D:/escape/`..`/case-alias path.
  * Exact canonical mapping (checked in trainer and `residual_common` tests):
    `C:/ares/pack/cycle8` -> `C:/ares/runs/coplan28/res_c8`, slot `value_1`, expected data
    `C:/ares/pack/cycle8`, rows_train `2 356 780`, rows_val `262 427`, games `36 000`;
    `C:/ares/pack/world_ps0` -> `C:/ares/runs/coplan28/res_world`, slot `value_2`, expected data
    `C:/ares/pack/world_ps0`, rows_train `1 191 273`, rows_val `132 443`, games `18 000`;
    `C:/ares/pack/cycle8,C:/ares/pack/world_ps0` -> `C:/ares/runs/coplan28/res_both`, slot `value_3`, expected data
    `C:/ares/pack/cycle8,C:/ares/pack/world_ps0` (that order only), rows_train `3 548 053`, rows_val `394 870`, games
    `54 000`. No other pack/order/out/slot accepted; existing output refused before creating anything.
- **Data and target implementation (exact; raw slice before masking):**
  * Let `hand_drop = dropped_columns(names, "cards:in_my_hand_")` (268) and `residual_cols = (727,728)`;
    `drop_all = sorted(set(hand_drop) | {727,728})` (270). Extend `load_packed(..., drop_columns=drop_all,
    score_columns=(727,728), residual_score_columns=(727,728))` with an explicit raw path: after the final
    `(game,seat,step)` `lexsort` fixes the selected global row order `index`, gather columns 727 and 728 directly from
    the source `f16` memmap arrays **before constructing/reading any drop-zeroed `PackedObs` view**, promote the exact
    f16 integers to float64, and compute `score_diff = raw[:,727].astype(float64) - raw[:,728].astype(float64)` in that
    same final selected-row order. Never compute residual `score_diff` from `PackedObs` after dropping 727/728; the
    existing `pool["score"]` path must be replaced/extended for residual rather than silently zeroed. Assert all sampled
    row counts/order align with labels (`len(score_diff)==len(margin)`) and that at least one sampled reference row has a
    nonzero raw score difference.
  * Zero/exclude all 270 columns from network inputs (`PackedObs` zero read of all 270 + `mask_features(params,
    drop_all)` at export); verify `dropped_columns == 270`, `masked_gain == 0.0` on all 270 columns (raw network output
    invariance), and exported `w1[:,727]==0`, `w1[:,728]==0`, `mean[727]=mean[728]=0`, `std[727]=std[728]=1`.
  * Residual target: `R_raw = margin.astype(float64) - score_diff` (margin points);
    `target = clip(R_raw / 20.0, -3.0, 3.0).astype(float32)` on **all rows**; validation rows use the same residual
    target only for residual-loss/best-epoch selection; validation rows never enter stats/split selection; no score
    columns enter the network.
  * `fit_value` trains the residual network on residual target with existing loss/recipe, unchanged seed/order, selects
    `best_epoch` by residual validation MSE (record actual selected epoch in `1..4`; never assume/force epoch 1), and
    writes `history.json` as **four epoch rows** (one per epoch 1..4) with exact keys `epoch, train_loss, val_loss,
    constant_val_loss, auc, brier, batches` (no `twin_loss`, `preserve_loss`, `seen_loss`, `seen_auc` because
    `--train-eval-games 0`/`--train-eval-rows 0`; `brier` remains the existing residual-logit sigmoid Brier).
    `val_loss` is residual validation MSE; `best_epoch` row has the minimum `val_loss` and `best_val_loss` matches it
    within 1e-9; `batches == ceil(rows_train/4096)` = 576 for `res_c8`, 291 for `res_world`, 867 for `res_both`
    (record exact per run and assert).
  * Export `params = mask_features(params, drop_all)`: `mask_features` sets first-layer `w1[:,columns]=0`, `mean=0`,
    `std=1` for all 270 columns; verify in the exported model all 270 columns have exact zero `w1`/`mean=0`/`std=1` and
    `masked_gain <= 1e-6` raw output.
- **Export/reference (exact):** `export_value` accepts optional `kind`/`extra_meta`; for residual write `model.json` with
  `kind:"value_mlp_residual"`, `version:1`, `observationHash`, `obsSize:1282`, `hidden:[512,256]`, `clip:40.0`,
  `weightsCount:791045`, `weightsSha256`, and exact
  `"residual":{"ownColumn":727,"oppColumn":728,"marginScale":20.0}`; weights.bin layout unchanged (mean/std/w1/b1/w2/b2/w3/b3).
  **Reference inputs must bypass the drop-masked view:** materialize the sampled validation rows for `reference.json`
  from the **raw source observation rows** (real 727/728 values, same selected validation row indices as the model
  sample, before any drop-zeroing), and write **absolute** logits (`raw residual forward + score_diff/20`) as
  `reference.logits`. Require a synthetic test asserting `reference.inputs[i][727] - reference.inputs[i][728] ==
  pool["score"][sampled_i]` for every sampled row, at least one sampled row with nonzero score difference, Python
  absolute forward vs reference <=5e-3, and Java `MlpValueModel.load` on the exported residual model passing its
  reference check. `export_check <= 5e-3`. `model.pt` stores residual network/state and `residual_score:true`.
- **Metrics (exact schema and statistics):**
  * **Full top-level `train_metrics.json` key set (32 keys, exact; no extra keys):** `rows_train`, `rows_val`, `target`
    (`"margin"`), `games`, `label_mean` (residual train-target mean, rounded 4), `config`, `constant_val_loss` (residual
    validation constant-predictor MSE = variance of residual validation target, rounded 4), `best_epoch`, `best_val_loss`
    (residual validation MSE of selected epoch, rounded 4), `val_r2`, `auc`, `brier` (`null`), `export_check`,
    `calibration`, `rows_per_game_cap`, `batch_probe` (`[]`), `data`, `observation_hash`, `dropped_columns` (`270`),
    `masked_gain` (`0.0`), `token_twins` (`0`), `drop_hand_identity` (`false`), `drop_hand_all` (`false`), `weight_by`
    (`"off"`), `weight_stats` (`null`), `device`, `seconds`, `weightsSha256`, `cue_twins` (exact legacy disabled
    20-key object as existing trainer, `enabled:false`), `residual_score`, `residual_val_r2`, `absolute_val_r2`. No
    `init_from`, no `cue_preserve`, no top-level `history`, no unexpected keys.
  * **`config` exact 23 keys:** the legacy 22 keys (`batch:4096`, `epochs:4`, `lr:0.001`, `optimizer:"adam"`,
    `momentum:0.9`, `weight_decay:0.001`, `seed:1`, `rows_per_game:0`, `games_limit:0`, `include_afterstates:false`,
    `scale:"max99"`, `clip:40.0`, `target_clip:3.0`, `margin_scale:20.0`, `val_fraction:0.1`,
    `drop_prefix:"cards:in_my_hand_"`, `drop_hand_identity:false`, `drop_hand_all:false`, `drop_unprefixed:false`,
    `hidden:[512,256]`, `cue_twins:false`, `cue_twin_weight:0.0`) plus `"residual_score": true`.
  * **R2 and statistics definitions:** validation split = canonical `is_validation_game(game,0.1)` rows (`split`);
    train split = `train_mask`; all rows = train ∪ val. Let `residual_pred = predict(params, val, squash=False)` (raw
    network output in margin/20 units), `score_diff_val = pool["score"][split]` in margin points,
    `abs_pred = residual_pred + score_diff_val/20.0`, `y_abs = clip(pool["margin"][split]/20, -3, 3)`,
    `target_res = clip((pool["margin"][split] - score_diff_val)/20, -3, 3)`. Then
    `val_r2 = 1 - MSE(abs_pred, y_abs)/Var(y_abs)` (absolute clipped-margin R2, rounded 4),
    `residual_val_r2 = 1 - MSE(residual_pred, target_res)/Var(target_res)` (residual-target R2, rounded 4),
    `absolute_val_r2 = val_r2` (same rounded 4); `auc` computed on `abs_pred` vs outcome signs; top-level
    `residual_val_r2` and `absolute_val_r2` equal the identical keys inside `residual_score` (validated equality);
    `calibration` computed from `abs_pred` (not residual_pred) using existing round-band/context groups and existing
    `observed = y_val` convention.
  * **`residual_score` exact 41-key object (order pinned in common/validator):** `enabled:true`,
    `mode:"exact_additive_score_difference"`, `own_column:727`, `opp_column:728`,
    `own_name:"score:my_winning_points"`, `opp_name:"score:opponent_winning_points"`, `score_scale:1.0`,
    `margin_scale:20.0`, `target_clip:3.0`,
    `target_policy:"clip((final_margin - (own_points - opp_points))/20, -3, 3)"`,
    `inference_policy:"raw_network_logit + (own_points - opp_points) / 20"`,
    `score_columns_masked_in_network:true`, `hand_prefix_dropped:268`, `residual_score_columns_dropped:2`,
    `dropped_columns_total:270`, `network_weights_on_score_columns_zero:true`, `train_rows:int`, `val_rows:int`,
    `all_rows:int` (=train+val), `train_score_diff_mean`, `train_score_diff_sd`, `val_score_diff_mean`,
    `val_score_diff_sd`, `all_score_diff_mean`, `all_score_diff_sd`, `train_residual_target_mean`,
    `train_residual_target_sd`, `val_residual_target_mean`, `val_residual_target_sd`, `all_residual_target_mean`,
    `all_residual_target_sd`, `train_residual_saturated_rows`, `train_residual_saturated_fraction`,
    `val_residual_saturated_rows`, `val_residual_saturated_fraction`, `all_residual_saturated_rows`,
    `all_residual_saturated_fraction`, `all_abs_margin_saturated_rows`, `all_abs_margin_saturated_fraction`,
    `residual_val_r2`, `absolute_val_r2`. Formulas/rounding locked: each split's `score_diff` is
    `margin_points` `own-opp`; each split's residual target is `clip((margin-score_diff)/20,-3,3)`; means and sds are
    float64 `np.mean`/`np.std(ddof=0)` rounded 6 decimals; `residual_saturated` means `|R_raw| >= 60.0` with
    `R_raw = margin - score_diff`; `abs_margin_saturated` means `|margin| >= 60.0`; fraction = count/rows rounded 6
    decimals; `residual_val_r2`/`absolute_val_r2` rounded 4 and equal top-level values. All numeric finite, no NaN/Inf.
  * Log line: `[RESIDUAL] rows_train=... rows_val=... dropped=270 score_diff_mean=... score_diff_sd=... target_mean=...
    target_sd=... best_epoch=... residual_val_r2=... absolute_val_r2=... seconds=... peak_memory_mb=...`; Trainer
    refuses completion/schema if any required counter/schema check fails (no silent partial export).
  * Partial-output lifecycle: `--out` absent; trainer refuses existing output before creating anything; if
    crash/VOID after creating run dir, assert `C:/ares/tmp/coplan28/partial_<member>_attempt<N>` and
    `partial_<name>_attempt<N>.log` destinations absent, move ONLY the newly created run dir and old external log there
    (C: only; preserve evidence; never touch parent/frozen dirs), source gone, rerun exact locked command once inside box.
- **Python loaders/forwarders updated for residual metadata (blocking; no silent raw scoring):**
  * New torch-free `ml/residual_common.py`: constants/paths, `validate_residual_metadata(meta)`,
    `validate_train_metrics(meta_or_doc)`, `is_residual(meta)`, `absolute_from_raw(meta, raw_outputs, obs)` implementing
    `raw + (obs[...,own]-obs[...,opp])/margin_scale` (numpy float64/float32 consistent with Java), candidate/report
    validators, heldout mask equal to `train_phase.is_validation_game`, cue table/A2 rules reused from
    `cue_preserve_common` or `decision_audit_common` without modifying frozen round-27 modules (import pure helpers or
    duplicate exact constants with equality tests), path prefix guard for `C:/ares/tmp/coplan28/`, exact condition ids/
    schemas, excluded hashes (parent value_1/2/3 weights/tree prefixes, all five known zero_world weights, round-26
    `4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b`, round-27
    `5cbcd0539ee1c130391a3aac253b8121f09e85f81212ecb65eb46df375f00c19`). No torch import here or in screen/liveness;
    no circular import with `decision_audit_common`.
  * **Every Python entry that can read `weights.bin`/`model.json` must either implement exact absolute scoring with
    metadata validation or refuse `value_mlp_residual` loudly before returning a score.** `value_rows.py`,
    `critic_probe.py`, `common_pack_score.py`, `decision_audit_common.py`, `train_value.py`, `train_policy_ce.py`
    (`load_value_params`), `value_oracle.py`, `value_calibration.py`, `clip_probe.py`, `diagnostics.py`, `value_check.py`,
    `value_auc.py`, and `card_*`/other value consumers are audited; unsupported ones raise explicit
    `SystemExit/ValueError("residual model unsupported; refusing raw scoring")`. In `value_rows.py`,
    `predict(params, obs, meta)` **requires** validated `meta` for residual models and must never expose a default
    `meta=None` that silently drops the residual add; `score()` loads/validates `model.json` and passes `meta`, so
    `comparable.same_rows`/brick gate score residual models absolutely on `served_net1282`. Legacy models keep
    bit/behavior-identical prediction.
  * `ml/train_value.py`: `numpy_forward` raw unchanged; add `numpy_forward_absolute(meta, params, clip, obs)` using
    `residual_common.absolute_from_raw`; `load_exported_value`/`load_value_params` accept both kinds, validate residual
    metadata, and residual-aware `predict`/helpers require meta; export reference absolute. Tests prove a residual
    model cannot be scored raw by any pipeline entry used by trainer/gate/screen and legacy output is identical.
  * `ml/critic_probe.py`: keep `load_model` returning `(meta, params)`; add `forward_model(meta, params, obs)` and make
    main use residual-aware forward; `forward(params, obs, clip)` must not be callable on a residual model without
    metadata (require meta or refuse); token probe result on residual is absolute. `ml/common_pack_score.py`: use
    `numpy_forward_absolute(meta, params, clip, row)` and validate kind/metadata/observation hash/width.
  * `ml/decision_audit_common.py`: `load_value_model` accepts `value_mlp` and `value_mlp_residual`, validates residual
    metadata exact, keeps expected hashes only for legacy parent names; `forward_value` raw unchanged for legacy; add
    `forward_value_absolute(meta, params, clip, obs)`; existing callers use absolute for residual; no change to frozen
    round-27 modules.
  * `ml/comparable.py` / `ml/brick_gate.py`: for value bricks require exact residual kind `value_mlp_residual` + exact
    `residual` metadata + `dropped_columns==270` + `masked_gain==0.0` + exact `residual_score` object +
    `network_weights_on_score_columns_zero==true` **and** actual exported first-layer weight check (`w1[:,727]` and
    `w1[:,728]` all exactly zero; `mean[727/728]==0`; `std[727/728]==1`) via `residual_common`; reject residual with
    268/other mask, legacy with 270, missing/extra keys, or nonzero score-column weights; legacy kinds still require
    exactly 268. `--extra-mask` must NOT admit an invalid residual/legacy mask or weaken slot/volume/corpora checks
    (residual requires no `--extra-mask` and none is used). Explicit gate rows include the residual score-mask contract.
    `value_rows.score` uses its existing unclipped `margin/20` target while the screen uses clipped
    `clip(margin/20,-3,3)`; disclose this difference consistently and test both residual and legacy same-rows scoring
    (the screen's fit report includes its clipped target; gate comparisons stay on `value_rows` same target for both
    sides like-for-like). `effective_volume` no init-from -> own games.
- **New `ml/residual_screen.py` (torch-free offline pilot analyzer) and `ml/residual_liveness.py`:**
  * `residual_screen.py` exact CLI locked:
    ```
    py -3 ml/residual_screen.py --candidates C:/ares/runs/coplan28/res_c8,C:/ares/runs/coplan28/res_world,C:/ares/runs/coplan28/res_both --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 48110 --boot-seed 48120 --out C:/ares/tmp/coplan28/residual_pilot.json > C:/ares/tmp/coplan28/residual_screen_run.log 2>&1
    ```
    Lock exact candidate order/path mapping (res_c8->slot1, res_world->slot2, res_both->slot3), parent models, packs,
    names, `--rows-per-type 400`, `--seed 48110`, `--boot-seed 48120`; refuse existing out/log/meta; canonical C: prefix;
    no torch/train_value/critic_probe imports (test blocks torch); analysis numpy/math; atomic report/log/meta; on VOID
    no report/log/meta/temp, sentinel untouched. Fail loud if any validation fails.
  * Verdicts/precedence: `VOID` (exit1, no valid report; temp removed) on any validity `V_*` error or insufficient A2
    cue/sampling bootstrap (all 30 A2 cues must be `status=="ok"` in both packs; A1 own/op rows must be sufficient too);
    `RESIDUAL_FILTER_REJECT` (exit3, valid report written) iff all `V_*` valid and any substantive `S_*` fails; `RESIDUAL_GO`
    (exit0) iff all `V_*` valid and all `S_*` pass. **Exact ordered `V_*` tuple (12 ids, mirroring round 27):**
    `V_cli_args_paths_out`, `V_candidate_model`, `V_candidate_weights_distinct_known`,
    `V_candidate_train_metrics`, `V_parent_models`, `V_names_scales`, `V_packs_manifest`,
    `V_heldout_split_proof`, `V_sampling`, `V_finite_inputs`, `V_internal_bootstrap`, `V_output_atomic`.
    `V_candidate_model` validates all 3 slot paths/order, `kind=="value_mlp_residual"`, exact residual metadata, weights
    count/SHA/tree hash, actual first-layer zero-score-weight/mean-0/std-1 contract and reference absolute logit check;
    `V_candidate_weights_distinct_known` validates each candidate weights SHA distinct from the three parent value
    weights (and all five known zero_world weights), the round-26 candidate `4ccff5c8...4615b`, the round-27 candidate
    `5cbcd053...0c19`, and each other; `V_candidate_train_metrics` validates the exact 32-key top-level / 23-key config /
    41-key `residual_score` / 4-row 7-key history schemas, canonical data/rows/games/dropped270/masked_gain0/val_r2>0,
    no init_from/cue_preserve; `V_parent_models` validates parent hashes/tree/metadata; `V_heldout_split_proof` exact 0.1
    game-disjoint mask; `V_sampling` deterministic 400/type x10 types/pack = 4000/pack 8000 pooled, seed 48110 once,
    per-type counts match; `V_internal_bootstrap` requires all 32 cue types (including all 30 A2 cues and 2 A1) `ok` in
    both packs, cluster ratio bootstrap B=4000 seed 48120 and paired delta-R2 bootstrap B=4000 seed 48121 with locked
    pack/pooled order and `insufficient_consumes_draw:false`; `V_output_atomic` report temp/atomic/existing-output
    guards.
  * Sampling/fit/audit: same 10 cue types as round 27 (`BUILD_CARD,DRAFT_CARDS,STANDARD_ACTION,PERFORM_BLUE_ACTION,
    DISCARD_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT`; PICK_PHASE/MULLIGAN
    dedicated critics excluded; SELL_CARDS absent), heldout game-disjoint rows only (`keep & heldout_mask(game,0.1)`),
    400 rows/type x10 per pack = 4000/pack, 8000 pooled; deterministic RNG seed 48110 once across packs/types in locked
    type order. Parent values = legacy absolute forward; candidate values = absolute forward (`raw + score_diff/20` using
    validated residual metadata, score_diff from raw obs columns 727/728); screen target `y_abs = clip(margin/20,-3,3)`;
    residual target `y_res = clip((margin - score_diff)/20,-3,3)`. All fit R2/AUC use these clipped targets and report
    slope/RMSE; per-pack R2 computed on that pack's 4000 rows; pooled R2 computed on all 8000 pooled rows as `1-SSE/SST`
    (never an average of pack R2s); paired game-cluster delta-R2 bootstrap B=4000 seed 48121 in locked pack then pooled
    order, one draw per game cluster shared across models. Report saturated/unsaturated fit splits: partition rows by
    `|margin|>=60` (absolute clipped target) AND separately by `|margin-score_diff|>=60` (residual clipped target);
    report rows, parent/candidate trio R2/AUC for each saturated and unsaturated subset per pack/pooled; these splits
    are reported, not separate acceptance bars (all acceptance bars use all rows).
  * **Substantive `S_*` conditions exact order (17):**
    1 `S_candidate_predictions_differ`: max abs `abs_pred(candidate_trio) - parent_trio` > 0 over 8000 pooled rows
    (report per-slot max diff too);
    2-5 `S_derivative_own_cycle8`, `S_derivative_own_world_ps0`, `S_derivative_op_cycle8`,
      `S_derivative_op_world_ps0`: **every candidate member (slots value_1, value_2, value_3) AND the candidate trio**
      must have absolute-margin derivative (in margin points = `20 * (abs_logit(obs+e_col)-abs_logit(obs))`) of
      `+1.0` on own col727 / `-1.0` on opp col728 within `1e-4` max abs error on all sampled rows of that pack; report
      per-member and trio max/mean errors; synthetic test with one failing member must fail;
    6-9 `S_fit_trio_r2_cycle8` (`dR2 >= -0.005`), `S_fit_trio_auc_cycle8` (`dAUC >= -0.002`),
      `S_fit_trio_r2_world_ps0` (`dR2 >= -0.005`), `S_fit_trio_auc_world_ps0` (`dAUC >= -0.002`), trio vs parent same
      rows clipped target;
    10 `S_fit_trio_pooled`: pooled dR2 >= -0.005 AND cluster-bootstrap 95% CI low >= -0.015 (B=4000 seed 48121);
    11 `S_fit_residual_pooled`: exact definitions `target_res=clip((margin-score_diff)/20,-3,3)`,
       `pred_cand_res = raw residual network forward` of candidate slots average (also validated equal to
       `candidate_abs_pred - score_diff/20` within 1e-5), `pred_parent_res = parent_abs_pred - score_diff/20`; pooled
       R2 = `1 - SSE/SST` over all 8000 pooled rows (units margin/20); pass iff
       `R2(pred_cand_res)-R2(pred_parent_res) >= -0.005`; report per-pack and pooled values, bootstrap CI seed 48121,
       and saturated/unsaturated residual split;
    12-13 `S_fit_members_pooled_r2`: for each slot value_1/2/3 on 8000 pooled rows recompute candidate member R2 vs
       same-slot parent member R2 on clipped target; pass iff **all three** `slot_dR2 >= -0.010` (report all three and
       exact boundary); `S_fit_members_pooled_auc`: same pooled per-slot rule, pass iff all three `slot_dAUC >= -0.005`;
    14-15 `S_collateral_A2_member` (each of 3 candidate members: firing A2 cue set subset of same-slot parent member;
       fire rule per pack expected_sign*mean <= -0.25 with 95% CI excluding 0 in violating direction, fires iff both
       packs; parent fires all empty) and `S_collateral_A2_trio` (candidate trio fires subset parent trio fires);
    16-17 `S_preserve_A2_trio_delta_cycle8`, `S_preserve_A2_trio_delta_world_ps0`: per pack over all 30 A2 cues
       `max_c |mean_candidate_trio(c,pack) - mean_parent_trio(c,pack)| <= 0.50` margin pts; report per-cue table, per-slot
       and trio max/argmax; disclose this 0.50 is a warm-start-derived hand-set bound from round 27, untested for
       from-scratch members, neither necessary nor sufficient for non-firing; `S_collateral_A2_*` remain the fire gate.
    All 17 conditions must pass for GO; FILTER_REJECT stops pipeline with no retune.
  * **Exact report schema (top-level keys in this order, 19 keys):** `type` (`"residual_screen"`), `schema`
    (`"residual_screen_v1"`), `verdict`, `code`, `heldout_disclosure`, `in_sample_disclosure`,
    `offline_mechanism_disclosure`, `liveness`, `candidate`, `parent_models`, `sampling`, `fit_scope`, `cue_audit`,
    `fit`, `a2_safety`, `gates`, `bootstrap`, `power_disclosure`, `hashes`. Nested keys pinned in `residual_common`:
    * `liveness`: dict exactly the 12 ordered `V_*` ids above, all true.
    * `candidate`: `slots` list of 3 objects in fixed order with keys `slot`, `path`, `weightsSha256`, `tree_sha256`,
      `data`, `rows_train`, `rows_val`, `games`, `kind`, `residual`, `metrics_valid`; plus `weights_distinct_known`
      bool and `excluded_hashes` dict `{parent_value_1,parent_value_2,parent_value_3,round26_candidate,round27_candidate,
      candidate_slots:[3 hashes], all_distinct:true}`.
    * `parent_models`: keys `value_1,value_2,value_3`, each `{path,weightsSha256,tree_sha256}`.
    * `sampling`: keys `packs`, `rows_per_type:400`, `seed:48110`, `types` (10 exact), `rows_per_pack:{cycle8:4000,
      world_ps0:4000}`, `heldout_fraction:0.1`, `games_per_pack`, `per_type_heldout_counts`.
    * `fit_scope`: exact string `"10 cue types (BUILD_CARD,DRAFT_CARDS,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT); PICK_PHASE/MULLIGAN excluded dedicated critics; SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled; targets clipped at +/-3 (margin/20 or (margin-score_diff)/20)"`.
    * `cue_audit`: `step_table`, `expected_clipped_target_derivative`, `saturated_split_definition`, `cues` keyed by
      the 32 cue ids in table order, each `{n_rows,n_games,clusters_G,status,series}` with exact 8 series
      `parent_value_1,parent_value_2,parent_value_3,parent_trio,candidate_value_1,candidate_value_2,candidate_value_3,
      candidate_trio` each `{mean,ci_low,ci_high}` in margin points per real unit.
    * `fit`: keys `cycle8,world_ps0,pooled`; each has `rows,games,clusters_G,parent_trio,candidate_trio,parent_members,
      candidate_members` (metric objects `{r2,auc,slope,rmse}`), `delta_trio:{r2,auc}`, `delta_members:
      {value_1:{r2,auc},value_2:{r2,auc},value_3:{r2,auc}}`, `residual:{target_policy,parent_res_r2,candidate_res_r2,
      delta_r2,bootstrap_ci}` and `saturated_split:{abs_margin:{saturated:{rows,parent_trio_r2,candidate_trio_r2,
      parent_trio_auc,candidate_trio_auc},unsaturated:{...}},residual:{saturated:{...},unsaturated:{...}}}`;
      `pooled` also carries `bootstrap_delta_trio_r2_ci` and `bootstrap_delta_residual_r2_ci`.
    * `a2_safety`: keys `parent_member_fires` (dict value_1/2/3 -> list), `candidate_member_fires` (same),
      `parent_trio_fires`, `candidate_trio_fires`, `series_means_cis:{cycle8:{cue_id:{parent_value_1..candidate_trio:
      {mean,ci_low,ci_high}}},world_ps0:{...}}`, `member_delta_vs_parent:{cycle8:{per_slot:{value_1:{cue_id:{parent_mean,
      candidate_mean,delta,abs_delta,n_rows,n_games}},...},per_trio:{cue_id:{...}},max_abs_delta_member_by_slot:
      {value_1:{max_abs_delta,argmax},...},max_abs_delta_trio:{max_abs_delta,argmax}},world_ps0:{...}}`.
    * `gates`: `{conditions:[17 objects in exact order {id,passed,value,bar}],condition_order:[17 ids],
      fires: bool(any condition failed)}`.
    * `bootstrap`: exact keys `cue_seed:48120`, `fit_seed:48121`, `n_resamples:4000`, `cluster:"game"`,
      `percentile:[2.5,97.5]`, `insufficient_consumes_draw:false`, `rng_order:"locked pack/cue ok-only; fit pack then
      pooled"`.
    * `power_disclosure`: exact keys `sampling`, `cue_bootstrap`, `fit_bootstrap`, `saturated_split`, `a2_bar`,
      `cell_prior` with pinned texts.
    * `hashes`: exact keys `candidate_train_metrics_sha256`, `candidate_model_json_sha256`, `candidate_weights_sha256`
      (each dict value_1/2/3), `parent_metadata_sha256`, `packs_manifest_sha256:{cycle8,world_ps0}`, `names_sha256`.
    * Exact disclosure strings pinned in `residual_common` and tests: `heldout_disclosure="Sampled rows are only keep & heldout_mask(game,0.1) games (game-disjoint from gradient training); parent and candidate evaluation uses the same sampled rows; no champion/NETWORK/served inputs."`; `in_sample_disclosure="Both packs are zero-lineage self-play training packs for at least one member; the held-out probe samples canonical validation games; any GO licenses only bundle/gate/liveness/4k cell, not a play-strength claim."`; `offline_mechanism_disclosure="This is a from-scratch residual-target value trio (new value_mlp_residual kind) trained on the same two zero-lineage self-play packs with exact raw score-difference addition at inference; no new games, no new teacher, no new corpus, no observational layout change, no deployed hand-written rule; the added score term is inert across candidate afterstates that share the same current score difference and changes ranking only where candidates differ in current score difference (other changes come from retrained weights); the 0.50 margin-pt A2 preservation bound is warm-start-derived and untested for from-scratch members; residual target +/-60 clipping plus unclipped inference addition can exceed the +/-3 clipped target and saturated vs unsaturated fit splits are reported; no play-strength claim."`
    Validator truth tables cover missing/extra keys, wrong order/ids/code/verdict/disclosures, NaN/Inf, exact boundary
    values (0.50 per pack; member fit -0.010/-0.005; residual -0.005), A2 fire truth table, residual metadata rejection,
    and VOID leaving no `<out>`, `<out>.log`, `<out>.log.meta.json`, temp, sentinel intact.
  * Log/meta: `<out>.log` one `[RESIDUAL-SCREEN]` line cross-checked to JSON; `<out>.log.meta.json` only after valid
    report; on VOID no report/log/meta/temp/sentinel preserved; external `residual_screen_run.log` captures stdout and
    must be absent before command (or old log moved to `void/` archive on rerun).
  * **`residual_liveness.py` exact CLI and contract:**
    ```
    py -3 ml/residual_liveness.py --parent C:/ares/bundles/zero_world --candidate C:/ares/bundles/zero_world_residual --games 20 --threads 14 --seed 48100 --out-parent C:/ares/tmp/coplan28/decprofile_parent.json --out-candidate C:/ares/tmp/coplan28/decprofile_candidate.json > C:/ares/tmp/coplan28/residual_liveness_run.log 2>&1
    ```
    Locks prefix `C:/ares/tmp/coplan28/`, exact games=20/threads=14/seed=48100, exact 16 flags from each bundle's
    RUN.json (candidate model paths point at candidate bundle; parent at zero_world; no generator keys), runs
    `SelfPlayMain --mode decprofile` sequentially (not a cell; no training/generation). **Logs writers pinned:** the
    script itself refuses existing `out_parent`, `out_candidate`, `decprofile_parent_run.log` (as
    `C:/ares/tmp/coplan28/decprofile_parent_run.log`), and `decprofile_candidate_run.log`, captures each JVM's
    stdout/stderr, writes the two per-profile logs atomically after each run, and validates each log against its JSON;
    the outer shell redirect `residual_liveness_run.log` must be absent before the command (archive old to `void/` on
    rerun). **Validation pinned:** call `decision_audit_common.validate_profile(doc, check_liveness=False)` (NOT default
    `check_liveness=True`, which requires 200 games/seed45100/menu floors), then explicitly require for both profiles:
    `games==20`, `seed==48100`, `threads==14`, structural schema `type=="decprofile"`, `schema=="decprofile_v1"`,
    exact `byType` keys/order, zero error counters (`policyArgmaxMissing==0`, `invalidChoiceErrors==0`,
    `missingAfterChoiceErrors==0`, `nonFiniteErrors==0`), `noFiniteMenus==0`, all numeric values finite, exact candidate/
    parent model paths in the `[CONFIG] ares.agent.valueModel` and `[SEARCH] one-ply on ... value model ...` log lines,
    exact flags; compare `counters` and `byType` dictionaries by deep equality; PASS exit0 iff both valid and
    `(candidate_counters != parent_counters or candidate_byType != parent_byType)`, STOP exit3 iff both valid and both
    dicts identical, VOID exit1 on any invalid/refusal. Mocked-subprocess tests (no JVM) cover PASS/STOP/error/refusal,
    absent/overwrite of both per-profile logs and JSONs, and log/JSON cross-check; no live behavior change.

#### 3.2c Build script contract (created in Stage 3 only after screen GO)

- Single pinned tmp path `C:/ares/tmp/coplan28/build_bundle.py` (never under `C:/ares/runs/`), mirrors round-27 builder.
  Reads `residual_pilot.json`, requires `verdict=="RESIDUAL_GO"` and `code==0` (else refuses, builds nothing); refuses
  existing bundle `C:/ares/bundles/zero_world_residual/` (never deletes/overwrites); records zero_world full tree hash/
  RUN.json pre-hash; copies zero_world tree; replaces `models/value_1`, `value_2`, `value_3` with exported run dirs
  `res_c8`, `res_world`, `res_both` (copy `model.json`, `weights.bin`, `reference.json`, `model.pt`,
  `train_metrics.json`, `history.json`); verifies each candidate model tree hash == run dir tree hash and weights.bin SHA
  == model.json.weightsSha256 == train_metrics weightsSha256; verifies exact residual metadata, exact 32-key metrics /
  41-key `residual_score` / 23-key config / 4-row 7-key history, exact raw reference inputs/logits and non-reference
  load; updates `RUN.json`:
  exact same 16 flag keys, model paths point to new bundle's `models/{policy,value_1,value_2,value_3,phase,mulligan}`,
  all 12 non-model flags equal zero_world, no generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/
  fullTypes/stopMargin/mustBuild/rank keys; `built_from.value = ["C:/ares/runs/coplan28/res_c8",
  "C:/ares/runs/coplan28/res_world","C:/ares/runs/coplan28/res_both"]`, policy/phase/mulligan retained; `lineage.cycle=9`,
  name `"zero"`, note records round-28 residual-target value trio exact score addition; record engine_base_commit/HEAD,
  `zero_world_stored_commit="fb944acb"`, classpath/classes tree hashes, timestamp; assertions: only value_1/2/3 changed,
  policy/phase/mulligan tree hashes equal zero_world byte-for-byte, policy 14 head dirs,
  `STANDARD_ACTION/model.json` unchanged, zero_world RUN.json/tree hash untouched pre/post, exact 16 keys, UTF-8. Writes
  `C:/ares/tmp/coplan28/bundle_build.json` and log; on assertion failure assert destination
  `C:/ares/tmp/coplan28/zero_world_residual_partial_attempt<N>` absent, move ONLY newly created partial bundle there,
  exit loud before cell.

#### 3.2d Required tests and pre-use gate (all pass before Stage 2; no Assumptions skip/mocking of new checks)

- Java: new `ResidualValueModelTest` as §3.2a; compile `mvn -s .mvn/settings.xml -q -DskipTests compile`; targeted Java:
  `ResidualValueModelTest`, `ValueBatchParityTest`, `DecisionProfileDiagnosticTest`, `StandardActionStopGateTest`,
  `VStopLabelCollectorTest`, `RelabelVgapDiagnosticTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`,
  `RelabelHarnessTest`, `RelabelStopPilotTest`, `SearchConfigLivenessTest`, `RankingCompletenessTest`, `DecisionLogsTest`,
  `PolicyHeadCoverageTest`, `ChampionBundleFlagsTest`, `ProcfileConfigTest`, `CriticHandBlindnessTest` (if its D:
  fixture absent, it remains skipped as today, not a new assumption), all exit0; do not edit existing tests except
  adding any residual-focused assertions only in new test class.
- New Python suites:
  * `ml/tests/test_residual_train.py`: legacy off margin/twin/preserve schema/weights bit-identical on tiny fixture;
    residual flag refusal matrix **exact** (all conflicts, required `--drop-prefix cards:in_my_hand_`, locked
    `--stats random`/`--stats head` refusal, `--train-eval-games/rows 0`, `--batch-probe 0`, `--steps 0`, `--val-every 10`,
    `--pool-ram-gb 8.0`, `--score-scale 30.0`, `--cue-twin-weight 0.0`, `--cue-preserve-weight 0.0`, `--td-steps 1`,
    `--no-shuffle`, recipe deviations, wrong names/columns, per-slot canonical pack->out/data/rows/games mapping,
    order/`..`/case-alias/D:/relative/escape/existing out) all loud before `os.makedirs(args.out)` with output absent;
    residual target math exact on synthetic pack (`R=(margin-score_diff)/20`, clip ±3); **raw-vs-masked alignment and
    f16->float promotion test** (`score_diff` computed from source f16 arrays in final `(game,seat,step)` order before
    drop, not from zeroed `PackedObs`; `reference.inputs[:,[727,728]]` equal raw source values aligned to sampled
    validation rows, `inputs[:,727]-inputs[:,728]==pool["score"]`, at least one sampled row nonzero diff, exported model
    passes Java-style/absolute reference and Python absolute forward <=5e-3); dropped columns exact 270 = 268+2 with
    per-column raw invariance; `masked_gain<=1e-6`; `config` exact 23 keys with `residual_score:true`; top-level
    32-key metrics / 41-key `residual_score` exact placement/keys/rounding/splits (`train/val/all` mean/sd ddof0 6 dp,
    saturation formulas, `val_r2`/`residual_val_r2`/`absolute_val_r2` 4 dp equal top-level); `history.json` exactly 4
    rows with exact 7 keys each, `best_epoch` = argmin residual val MSE (not assumed 1) and row matches; `model.json`
    kind/metadata/reference absolute; finite guards; partial output + external log move; log line `[RESIDUAL]` exists.
  * `ml/tests/test_residual_common.py`: constants/paths/prefix guard; `validate_residual_metadata` truth table; exact
    candidate metrics validator truth table (accepts only residual exact schema; rejects legacy 22-key/268-mask/kind
    value_mlp/missing residual metadata/wrong score cols/wrong 270/41/32/23/7-row schemas/NaN/Inf/weight outliers/
    nonzero score weights); `absolute_from_raw` numpy exact derivative ±1/20; heldout mask exact equality with
    `train_phase.is_validation_game` high-bit/boundary; names/scales; excluded known hashes exact round26/27/parents;
    report validator truth table incl exact 12 V_* tuple, 19 top-level keys, nested keys/order, disclosures, NaN/Inf,
    boundary 0.50 per pack, A2 fire rule, VOID artifacts; no torch import/no circular import.
  * `ml/tests/test_residual_screen.py`: no-torch/no-train_value import guard; candidate rejection/VOID matrix; deterministic
    heldout sampling on synthetic pack fixtures; 400/type/pack counts/order/seed; insufficient A2 -> VOID with no
    report/log/meta/temp/sentinel intact; cue arithmetic own/op exact ±1 margin pt; **per-member derivative bar test**
    (one failing member rejects even if trio average passes); pooled residual R2 formula test (`pred_cand_res`,
    `pred_parent_res`, `target_res`, 8000-row SSE/SST not average); saturated/unsaturated split report; A2 firing truth
    table incl subset rule; pooled member R2/AUC all-three rule boundaries; pooled delta-R2 bootstrap exact; all 17 S_*
    ids/order/bars; GO/FILTER_REJECT/VOID exit mappings 0/3/1; atomic output/existing-out/pre-prefix refusal.
  * `ml/tests/test_residual_liveness.py`: path locks/no overwrite/flag mismatch refusal; liveness calls
    `validate_profile(doc, check_liveness=False)` plus explicit games=20/seed48100/threads14/error/noFinite checks;
    mocked subprocess parent/candidate profiles identical -> exit3, differing -> exit0, malformed -> VOID exit1;
    per-profile `decprofile_{parent,candidate}_run.log` atomic writers/absence/overwrite; log/JSON cross-check; no JVM.
  * **Loader silent-raw-scoring tests** (`test_residual_common.py`/`test_train_value.py`/`test_decision_audit_common.py`/
    `test_comparable.py`/`test_brick_gate.py`): every residual-capable Python loader returns exact absolute scoring or
    refuses loudly; `value_rows.predict` cannot silently drop residual (meta required/detected); legacy scoring
    bit/behavior-identical; second-layer/other consumers guarded.
  * Update existing tests only where needed for residual support: `test_train_value.py`, `test_comparable.py`,
    `test_brick_gate.py`, `test_decision_audit_common.py`; keep all existing suites green. **Complete existing Python
    suite list to run and record (honest frozen-dir exclusions recorded only where unavoidable):**
    `test_stop_gate_source_guard.py` (explicitly run/record), `test_vstop_common.py`, `test_vstop_collect.py`,
    `test_vstop_probe.py`, `test_train_vstop_policy.py`, `test_vstop_screen.py`, `test_vstop_liveness_check.py`,
    `test_vstop_outcome_replay.py`, `test_vstop_outcome_validate.py`, `test_adv_label_common.py`,
    `test_adv_label_collect.py`, `test_adv_label_probe.py`, `test_train_adv_policy.py`, `test_adv_label_screen.py`,
    `test_stop_label_common.py`, `test_stop_label_probe.py`, `test_train_stop_policy.py`, `test_stop_label_screen.py`,
    `test_decision_audit_common.py`, `test_decision_profile_collect.py`, `test_decision_value_audit.py`,
    `test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py`,
    `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`, `test_distill.py`, `test_train_value.py`,
    `test_comparable.py`, `test_cue_twin_train.py`, `test_cue_twin_common.py`, `test_cue_twin_screen.py`,
    `test_cue_preserve_train.py`, `test_cue_preserve_common.py`, `test_cue_preserve_screen.py`, plus the 4 new residual
    suites. Honest exclusion only if frozen-dir writes occur: `test_parent_stop_preflight.py` (coplan22) and
    `test_stop_label_collect.py` (coplan21); record exact exclusion and that no new test writes frozen coplan21-27 dirs.

### 3.3 Stage 2 - locked training + cheap discriminating held-out film/pilot (4:00-6:00; one process at a time; no cell/generation)

1. **Train the three residual members** (each out/log absent immediately before every run; trainer refuses existing out;
   time-box 15 min each; sequential; no tuning; capture stdout/stderr; shell `>` must never overwrite an existing log -
   if rerunning, move old log to an absent `C:/ares/tmp/coplan28/partial_<name>_attempt<N>.log` first):
```
py -3 ml/train_value.py --packed C:/ares/pack/cycle8 --out C:/ares/runs/coplan28/res_c8 --names D:/ares/tmp/names_2026-12a.json --residual-score --target margin --target-clip 3.0 --margin-scale 20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --stats random --train-eval-games 0 --train-eval-rows 0 --drop-prefix cards:in_my_hand_ --device auto > C:/ares/tmp/coplan28/train_res_c8_run.log 2>&1
py -3 ml/train_value.py --packed C:/ares/pack/world_ps0 --out C:/ares/runs/coplan28/res_world --names D:/ares/tmp/names_2026-12a.json --residual-score --target margin --target-clip 3.0 --margin-scale 20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --stats random --train-eval-games 0 --train-eval-rows 0 --drop-prefix cards:in_my_hand_ --device auto > C:/ares/tmp/coplan28/train_res_world_run.log 2>&1
py -3 ml/train_value.py --packed C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --out C:/ares/runs/coplan28/res_both --names D:/ares/tmp/names_2026-12a.json --residual-score --target margin --target-clip 3.0 --margin-scale 20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --stats random --train-eval-games 0 --train-eval-rows 0 --drop-prefix cards:in_my_hand_ --device auto > C:/ares/tmp/coplan28/train_res_both_run.log 2>&1
```
   Require each exit0; exact `rows_train/rows_val/games`: res_c8 2 356 780/262 427/36 000; res_world 1 191 273/132 443/
   18 000; res_both 3 548 053/394 870/54 000; `dropped_columns=270`, `masked_gain=0.0`, `target=margin`, `games` exact,
   `config` exact 23 keys; top-level 32-key metrics exact, `residual_score` exact 41-key object and formulas/rounding,
   `residual_val_r2`/`absolute_val_r2` equal top-level vs inside object; `history.json` **four rows** with exact 7 keys
   (`epoch,train_loss,val_loss,constant_val_loss,auc,brier,batches`), epochs 1..4, no `seen_*`/`twin_*`/`preserve_*`,
   `best_epoch` equals argmin residual `val_loss` in 1..4 and `best_val_loss` matches; model.json
   `kind=value_mlp_residual`, residual metadata exact (727/728/20.0), weightsCount 791045, actual `w1[:,727/728]==0`,
   `mean[727/728]==0`,`std[727/728]==1`, reference inputs raw (real 727/728, at least one nonzero sampled diff) and
   logits absolute, Java/Python reference check, export_check<=5e-3, val_r2>0; candidate weights SHA distinct from all
   five parent hashes, from each other, and round26/27 candidate hashes; log line `[RESIDUAL]`, `seconds < 900`, finite
   metrics; partial crash -> assert `partial_<member>_attempt<N>` and old log archive destinations absent, move ONLY the
   newly created run dir/log there, rerun identical once; persistent failure -> VOID/OPEN. If any member fails
   validation -> VOID (fix instrument only; same recipe) or FILTER_REJECT only per screen.
2. **Run the locked held-out screen** (out/log/meta/external redirect log absent before command; time-box 20 min; exit0
   GO / exit3 FILTER_REJECT / exit1 VOID; if rerun, archive old external log first so `>` cannot overwrite evidence):
```
py -3 ml/residual_screen.py --candidates C:/ares/runs/coplan28/res_c8,C:/ares/runs/coplan28/res_world,C:/ares/runs/coplan28/res_both --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 48110 --boot-seed 48120 --out C:/ares/tmp/coplan28/residual_pilot.json > C:/ares/tmp/coplan28/residual_screen_run.log 2>&1
```
   Require valid report; record verdict, exact 12 `V_*` liveness ids, all 17 `S_*` conditions/values, derivative exactness
   per member and trio, fit/trio/residual R2/AUC/CIs, saturated/unsaturated splits, A2 fire sets per slot/trio and
   per-cue max delta/argmax, sampling counts/games/per-type counts, hashes, disclosures. **FILTER_REJECT (exit3): STOP
   pipeline here** - no bundle/gate/liveness/cell/anchors; archive artifacts, record exact failed ids, hand to §5 (no
   retune). **VOID (exit1):** move old external log to absent `void_..._attempt<N>.log`, fix/rerun identical config once
   inside box; persistent -> OPEN implementation handoff; on VOID no report/log/meta. **GO (exit0):** proceed Stage 3.

### 3.4 Stage 3 - bundle, brick gate, liveness, RANDOM sanity, one 4 k pooled swap cell (6:00-8:30; one cell at a time; no training/generation during cell)

1. **Build bundle** via `C:/ares/tmp/coplan28/build_bundle.py` (§3.2c; requires GO; refuses existing bundle; never
   deletes pre-existing; verifies candidate trees/hashes/zero_world untouched):
```
py -3 C:/ares/tmp/coplan28/build_bundle.py > C:/ares/tmp/coplan28/build_bundle.log 2>&1
```
   Require exit0, `bundle_build.json` written, all assertions passed (exact 16 flags, only value_1/2/3 changed,
   residual metadata exact, policy 14 heads, lineage cycle 9, zero_world untouched). Failure -> VOID, no cell; archive
   only newly created partial bundle under `C:/ares/tmp/coplan28/zero_world_residual_partial_attempt<N>`.
2. **Brick gate** (locked; no `--gate-off`/`--extra-mask`; time-box 5 min; log path absent before command):
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_residual --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models > C:/ares/tmp/coplan28/brick_gate_residual.log 2>&1
```
   Require exit0 `COMPARABLE`; log records `value(corpora) 3 distinct`, lineage cycle 9 laps==9, value[1/2/3] residual
   kind exact metadata + mask 270 + `masked_gain=0` + actual score-column weights zero/mean0/std1 contract accepted with
   no `--extra-mask`/`GATE OFF`/no bypass, games 36000/18000/54000 >= bar, own-rows R2 >0, policy 14 heads, phase/
   mulligan shape rows pass; `served_net1282`/champion models/ruler only; disclose `value_rows.score` unclipped target
   vs screen clipped target disclosure. Not COMPARABLE -> stop/no cell; fix only build/instrument bug (same candidate),
   never bypass.
3. **Behavioral liveness probe** (read-only; time-box 2 min; `decprofile_parent.json`, `decprofile_candidate.json`,
   `decprofile_parent_run.log`, `decprofile_candidate_run.log`, and outer `residual_liveness_run.log` all absent before
   command; archive old logs to absent `void_..._attempt<N>.log` on rerun):
```
py -3 ml/residual_liveness.py --parent C:/ares/bundles/zero_world --candidate C:/ares/bundles/zero_world_residual --games 20 --threads 14 --seed 48100 --out-parent C:/ares/tmp/coplan28/decprofile_parent.json --out-candidate C:/ares/tmp/coplan28/decprofile_candidate.json > C:/ares/tmp/coplan28/residual_liveness_run.log 2>&1
```
   Require exit0; script calls `decision_audit_common.validate_profile(doc, check_liveness=False)` plus explicit
   `games==20`, `seed==48100`, `threads==14`, structural/zero-error/noFinite checks, exact model paths in logs, and
   writes the two per-profile logs atomically; both profiles valid and `(counters, byType)` deep-differ between
   candidate and parent (identical -> STOP exit3 no cell; invalid/existing output -> VOID exit1). Do not change behavior.
4. **Behavioral sanity vs RANDOM** (METHOD 15; sequential before cell; time-box 5 min; external out/log absent before
   each; archive old logs/JSONs to absent `void/partial` paths on any rerun; fresh seeds base **48130**, candidate **48131**):
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --opponent RANDOM --games 200 --concurrency 12 --seed 48130 --out C:/ares/tmp/coplan28/zero_world_random_base.json > C:/ares/tmp/coplan28/zero_world_random_base_run.log 2>&1
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_residual --opponent RANDOM --games 200 --concurrency 12 --seed 48131 --out C:/ares/tmp/coplan28/residual_random.json > C:/ares/tmp/coplan28/residual_random_run.log 2>&1
```
   Require both exit0, `failedGames=0`, `[NET] net counts [3]` candidate/base, candidate `aScore >= base aScore - 0.05`
   and >=0.95. ALERT/abnormal/pre-existing -> stop inspect.
5. **One 4 k pooled A/B swap cell vs `zero_world`** (fresh seed **48133**; time-box 60 min; no other cell/training/
   generation concurrent; whole-cell pre-existence check: entire dir `C:/ares/tmp/coplan28/residual_cell_4k` absent plus
   `.log`, both direction JSONs/logs, `members*.json`, `league.json` absent; `league_run` silently skips existing sums;
   external `.log` absent before command and never overwritten on rerun):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_residual:zero_world --swap --games 2000 --concurrency 12 --seed 48133 --members zero_world_residual=C:/ares/bundles/zero_world_residual/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan28/residual_cell_4k > C:/ares/tmp/coplan28/residual_cell_4k.log 2>&1
```
   No `--gate-off`/`--extra-mask`/`--force`. Require both direction JSONs games=2000 failed0, swap guard direction gap
   <=5.0, gates COMPARABLE on `served_net1282`, exact 16 flags on both seats, net counts `[3,3]`, candidate value
   paths point to residual bundle and weights SHA match. Readout `p=0.5*(forward aScore + (1-reverse aScore))` (draws
   half wins; matches `league_run.check_swap_pair`), pooled 95% CI normal `p ±1.96*sqrt(p(1-p)/4000)`; report direction
   CIs. **Locked readout: PASS iff p >= 0.520 and pooled CI low > 0.500 and guard/liveness pass; NULL iff p < 0.515;
   otherwise (0.515<=p<0.520 or p>=0.520 with CI low<=0.500) INCONCLUSIVE_NO_ACCEPT.** On PASS only -> Stage 4; on
   NULL/INCONCLUSIVE stop (no confirm seed, no anchors); guard/failed failure -> inspect/VOID not alternate seed.

### 3.5 Stage 4 - conditional confirm + anchors ONLY after PASS (8:30-10:00; may hand off if box ends)

- Confirm cell fresh seed **48134**, same design/whole-cell pre-existence check on `residual_confirm_4k` (+log/JSONs/
  members absent); time-box 30 min:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_residual:zero_world --swap --games 2000 --concurrency 12 --seed 48134 --members zero_world_residual=C:/ares/bundles/zero_world_residual/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan28/residual_confirm_4k > C:/ares/tmp/coplan28/residual_confirm_4k.log 2>&1
```
  Same PASS readout (p>=0.520, CI low>0.500, guard/liveness); confirm NULL/INCONCLUSIVE -> no promotion, no third cell.
- Anchors (report only; never redefine acceptance; whole-cell pre-existence check each; served_net1282/champion models/
  opponent rulers only):
  * NETWORK 4 000 games fresh seed **48135** (external out/log absent):
    `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_residual --games 4000 --concurrency 12 --seed 48135 --out C:/ares/tmp/coplan28/residual_anchor_network.json > C:/ares/tmp/coplan28/residual_anchor_network_run.log 2>&1`
  * Champion-bricks anchor vs `C:/ares/bundles/champion_nosell_l5/models`, fresh seed **48136**, report-only,
    **forward-only** (no `--swap`, no `--gate-off`, fixing L765 reverse-gate refusal): 2 000 games forward-only; dir
    `C:/ares/tmp/coplan28/residual_anchor_champion_bricks` absent + JSON/log/members absent:
    `py -3 ml/league_run.py --axis bundle --pairs zero_world_residual:champion_nosell_l5 --games 2000 --concurrency 12 --seed 48136 --members zero_world_residual=C:/ares/bundles/zero_world_residual/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan28/residual_anchor_champion_bricks > C:/ares/tmp/coplan28/residual_anchor_champion_bricks.log 2>&1`
    If forward gate unexpectedly refuses, stop/inspect (do not add `--gate-off`); if box ends hand off command/artifacts.
- If confirm PASS: freeze candidate bundle as evidence (already frozen; do not deploy/push main/change served bundle);
  record confirm + anchors; next fresh co-planner builds on new best and continues RULE ZERO. Else record exact values,
  keep candidate/artifacts as evidence, no promotion.

---

## 4. Stage table, time box, disk/retention, no-silent-no-op, what NOT to do

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:20 | `ml/disk_audit.py` free >180 GiB; absent targets incl whole dirs/logs incl `plan_start.txt` asserted absent before write; zero_world hashes/16 flags; packs kept/heldout 262427/132443/394870 = rows_val; lowercase manifest source exact `C:/ares/spl/{cycle8,world_ps0}`; names/scales cols727/728; round26/27 frozen hashes; served_net1282/champion presence; `preflight.json` | compile + existing Java/Python green incl `test_stop_gate_source_guard.py`; assertions fail loud; no JVM running |
| 1 instruments+tests | 0:20-4:00 | `MlpValueModel` `value_mlp_residual` support (weight zero/mean/std contract, finite post-residual); `ResidualValueModelTest`; `train_value.py --residual-score` (refusal matrix, raw score_diff/ref inputs, 4-row history, exact 32/23/41 schemas); `residual_common/screen/liveness`; update all residual-capable Python loaders/comparable/brick_gate; tests | legacy bit-identical; raw score/reference alignment non-zero; every member derivative ±1±1e-4; exact `V_*` 12 and `S_*` 17; `history` 4x7; loader no raw scoring; refusal matrix before makedirs; 270 mask + actual zero weights no extra-mask; screen VOID/FILTER_REJECT/GO; liveness `check_liveness=False` + explicit 20/48100/14 + differing profiles; all suites green |
| 2 train+screen | 4:00-6:00 | 3 locked train commands (`--stats random --train-eval-games 0 --train-eval-rows 0`) -> `C:/ares/runs/coplan28/{res_c8,res_world,res_both}`; screen command -> `C:/ares/tmp/coplan28/residual_pilot.json` (+log/meta) | exact counts/32-key metrics/41-key residual_score/23-key config/4-row 7-key history/dropped270/masked_gain0/raw reference nonzero+Java ref/val_r2>0/weights distinct/`[RESIDUAL]`; screen exit0/3/1; FILTER_REJECT stops all later stages; no retune; redirect logs absent/archived |
| 3 bundle/gate/liveness/random/cell | 6:00-8:30 | build script -> `C:/ares/bundles/zero_world_residual` + `bundle_build.json`; brick_gate log; liveness decprofiles + per-profile logs; RANDOM base/candidate JSONs/logs seeds 48130/48131; 4k swap cell `residual_cell_4k` seed 48133 | build requires GO/refuses existing/only value_1/2/3 changed/zero_world untouched; gate exit0 COMPARABLE residual kind+metadata+270+zero weights no gate-off/extra-mask; liveness deep-different profiles no error; RANDOM >=base-0.05 & >=0.95 failed0 nets[3]; whole cell absent before; cell failed0/guard/gates/nets; PASS>=52.0 & CI low>50.0; NULL<51.5; else INCONCLUSIVE_NO_ACCEPT; one cell at a time; no training/generation during cell |
| 4 confirm/anchors | 8:30-10:00 (conditional) | only after PASS: confirm seed48134 `residual_confirm_4k`; NETWORK anchor seed48135; champion anchor seed48136 forward-only (2000, no swap/gate-off, report-only) | whole-cell dirs/files/logs absent; same PASS bars confirm; anchors report-only; if box ends freeze/handoff; no deploy/push/main/served edit |
| handoff/ledger | end | archive coplan28 artifacts; main agent later appends ledger + WHAT_IS_TRUE one line | verdict/exact bars/values/commands/hashes; every outcome names next attempt; never endpoint |

**Pre-registered power disclosure (in report):** sampling 400/type x10 types = 4 000 rows/pack, 8 000 pooled; held-out
games ~2 400/1 600 (exact G reported); index/rows cluster bootstrap on ~4-8k rows; derivative exact so CI width is
float noise; **A2 0.50 bar is warm-start-derived/hand-set (round-27 max 0.084) and untested for from-scratch members**,
neither necessary nor sufficient for non-firing; saturated vs unsaturated fit splits (`|margin|>=60`, `|margin-score_diff|
>=60`) reported because ±60 residual clipping plus unclipped addition can exceed ±3 clipped target; fit dR2 tolerance
-0.005/-0.010, dAUC -0.002/-0.005; `value_rows.score` unclipped target vs screen clipped target disclosed; 4 k cell SE
≈0.79 gives 95% CI ±1.55 pts; PASS 52.0 ~50% power at true 52.0, ~74% at 52.5, ~90% at 53.0; no post-hoc
threshold/seed/cue tuning.

**Disk/retention:** new writes C: only: `C:/ares/runs/coplan28/res_{c8,world,both}` (~3-4 MB each with model.pt/weights),
bundle copy (<50 MB; zero_world models + 3 new members), `C:/ares/tmp/coplan28` reports/logs/meta/decprofiles/cell JSONs/
archived partial attempts (<100 MB); total <200 MB; free C: stays ~187 GiB (keep >180 GiB); no new pack/raw/merge/mix;
never delete models/bundles/live packs; frozen coplan21-27 read-only; D: names file read-only; if any space refusal run
`py -3 ml/disk_audit.py` first and follow audit classes (no model/bundle deletion, no D: writes, no shrinking experiment).

**No-silent-no-op table:** Java loader validates kind/residual metadata/columns/scale/weights SHA/ref absolute logit,
requires actual `w1[:,727/728]==0`/`mean0`/`std1`, and finite post-residual results in `logit`/`batchLogits`; old path
bit-identical; Python trainer validates every accepted/refused flag/default/column/recipe/canonical-out/absent-out before
`os.makedirs`; raw `score_diff` read from source f16 arrays in final selected order before masking; `reference.json`
inputs raw with real 727/728 and nonzero sampled diff, logits absolute; target residual exact; dropped columns 270 =
268+2 verified per-column raw invariance; history 4 rows exact 7 keys; metrics exact 32/23/41/7 verdicts; export
reference absolute; every residual-capable Python loader implements absolute scoring with metadata or refuses loudly (no
raw silent scoring); validators reject legacy/wrong-kind/missing/extra/NaN; gate/comparable accept residual kind only
with exact metadata+270+masked_gain0+zero score weights (no `--extra-mask` bypass); screen exact 12 `V_*` + 17 `S_*`
order/bars; VOID no report/log/meta/temp/sentinel preserved; liveness calls `validate_profile(check_liveness=False)` +
explicit 20/48100/14/deep-different profile and writers for both per-profile logs; build requires GO/refuses
existing/only value members changed; brick gate no bypass; RANDOM pre-existing checks + ALERT; whole-cell pre-existence
checks before every league_run; external redirect logs absent before each command or archived to absent void/partial
path; any flag that can do nothing fails loud (METHOD 4).

**What NOT to do:** no code edits/ledger edits by co-planner; no repeat twin/preserve regularizer; no V-gap STOP or naive
paired terminal STOP labels; no audit-only round; no champion/NETWORK/served data or models as teacher/corpus (only
`served_net1282` and champion models as gate/ruler after offline screen; cycle8/world_ps0 only training/screen inputs);
no external opponent corpus; no new deployed flag/hand-written rule; no engine/observation/layout change beyond the Java
value model kind; no training/generation during a cell; no `--gate-off`/`--extra-mask` anywhere on candidate; no
post-hoc lr/seed/rows/bars/recipe tuning; no retry after FILTER_REJECT with changed config in this round; no edits to
zero_world/zero_world_cue_preserve/round-26/27 frozen artifacts/coplan21-27; no delete models/bundles/packs; no D: writes;
no push main/served edits; no reverting dirty items; no closure as endpoint.

---

## 5. What each verdict licenses, what it closes (METHOD 12), and RULE ZERO handover

- **`RESIDUAL_FILTER_REJECT` (exit3):** the locked residual-target value-trio training recipe failed one or more
  pre-registered held-out mechanism/fit/A2 bars (exact derivative, fit non-degradation, member fit, A2 fire or
  max-A2-delta <=0.50). It is a finding about **this residual-target recipe on these zero-lineage packs**, not about the
  possibility of a stronger player or the whole model family (METHOD 12/14). No bundle/gate/liveness/cell run. Archive
  exact models/artifacts, report exact failed `S_*` ids; do not tune lr/seed/slot/rows/bars in this round. **Next
  attempts named:** (a) type-focused `SELL_CARDS_LAST_ROUND` live decision pilot only with a new read-only Java capture
  + cheap outcome-validated teacher screen that solves label validity (not V-gap STOP / naive per-state terminal labels);
  (b) trio-wide twin+A2 preservation or alternate residual initialization only via fresh signed plan; (c) blue STOP
  outcome validation with `freeBlueAction` exclusion and new reliability screen; (d) new self-play corpus/world/teacher/
  architecture with genuine new mechanism + named live consumer + cheap pre-screen; (e) explicit priced owner
  constraint-change proposal (data/teacher/ruler/compute; self-play-only stands; no champion/NETWORK teacher/corpus
  without owner sign). Never "closed, therefore done."
- **`RESIDUAL_GO` + build/gate/liveness fail/VOID:** offline residual models passed held-out screen but candidate cannot
  enter a cell until build assertions, brick gate COMPARABLE and liveness probe PASS; fix only instrument/build bugs
  (same candidate/recipe), never bypass `--gate-off`/`--extra-mask`; if provenance/shape itself fails, stop/OPEN handoff.
- **`RESIDUAL_GO` + cell NULL (<51.5 %) or INCONCLUSIVE (51.5-52.0 / CI low <=50):** the residual-target value trio with
  exact score addition was executable, passed screen/gate/liveness/RANDOM, but did not clear the 4 k strength bar; record
  as measured null/inconclusive statement about this exact residual trio recipe on `zero_world` (not a ceiling). No
  confirm/anchors. **Next attempts:** (a) type-focused `SELL_CARDS_LAST_ROUND` live decision pilot with new read-only
  capture + outcome-validated teacher screen; (b) apply residual score decomposition to phase/mulligan critics or other
  score-related heads only via fresh signed plan; (c) blue STOP outcome validation; (d) new self-play corpus/world/
  teacher/architecture with genuine mechanism + consumer + cheap pre-screen; (e) explicit priced owner constraint-change
  proposal (self-play-only stands; no champion/NETWORK teacher/corpus without owner sign). Never endpoint.
- **`RESIDUAL_GO` + 4 k PASS, confirm PASS:** genuine measured strength gain candidate; freeze bundle/artifacts (no
  deploy/push/served edit); anchors reported; next fresh co-planner builds on new best and continues RULE ZERO (type-
  focused SELL_LAST pilot, phase/mulligan residual, blue STOP validation, new mechanism or priced constraint change).
- **`RESIDUAL_GO` + 4 k PASS, confirm NULL/INCONCLUSIVE:** no promotion; record non-replication/exact values; next
  attempts as above (no third cell, no retune in-round).
- **VOID (exit1) or implementation failure:** fix/rerun identical config once inside box; persistent failure hand off
  OPEN with exact command/logs; never silently reuse partial output; never change config to escape VOID.
- **Owner constraint changes (never unilateral):** self-play-only stands; champion/NETWORK/served data or model as
  teacher/corpus is refused without explicit owner sign (L769); owner's own games not re-proposed; a priced proposal for
  more compute/data/teacher/ruler is named only as a signable request, never as an endpoint or self-authorized.

### What this plan gets right / the one number

- The one number: **own/opponent winning-point derivative = +1.000 / -1.000 margin points by exact construction**
  (Gate A1 measured parent ~0.24), enforced in pure-Java `MlpValueModel.logit`/`batchLogits` via
  `raw_network_logit + (obs[727]-obs[728])/20`, with held-out fit/A2 screen gates and one locked 4 k pooled swap cell.
- A residual FILTER_REJECT is a valid finding about this recipe; a 4 k NULL is a valid finding about this brick; neither
  ends the search. The next named attempt is always ready.
