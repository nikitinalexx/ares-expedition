# COPLAN round 26 (revised after Review 57) - the zero lineage: a clip-aware counterfactual score-cue repair pilot on ONE value member (`value_3`), held-out game-disjoint pre-screen, brick gate, and one 4 k pooled A/B-swap cell (16/12)

Co-planner proposal for the adversarial critic and the main agent, revised after Review 57
(`docs/reviews/critic_coplan_round26.md`; every blocking/required change §E1-6 / C.1-C.6 is incorporated below). This
plan is built jointly for round 26 under the owner's self-play-only, new-information/mechanism-first, cheap-pilot-
before-large-spend rules and the owner's demand for real strength gains rather than same-data tweaks. No code, ledger,
test, training, generation or cell was edited or run by the co-planner; this plan file is the only write. Per METHOD
27/28 the main agent implements only after the critic signs this revision. Per Review 57: **Stage 0 read-only preflight
may proceed; Stages 1-4 require sign-off on this revised file.**

Read for this plan: `docs/WHAT_IS_TRUE.md`, `docs/METHOD.md`, `docs/DESIGN.md`, `docs/NOW.md`, `docs/LEDGER.md`
(L762-L798, especially L762/L765/L787-L798), `docs/COPLAN_round25.md`, `docs/reviews/critic_coplan_round25.md`,
`docs/reviews/critic_coplan_round26.md`, `C:/ares/tmp/coplan25/{decision_profile.json,audit_report.json,preflight.json}`;
read-only code/artefacts: `ml/train_value.py`, `ml/ares_data.py`, `ml/train_phase.py`,
`ml/decision_audit_common.py`, `ml/decision_value_audit.py`, `ml/brick_gate.py`, `ml/comparable.py`,
`ml/league_run.py`, `ml/bundle_vs_network.py`, `ml/tests/`, `C:/ares/bundles/zero_world/{RUN.json,models/*}`,
`C:/ares/runs/{zero_cycle7/v_c7,zero_cycle8/v_c8,zero_world/v_world}/train_metrics.json`,
`C:/ares/pack/{cycle8,world_ps0}/manifest.json`, `C:/ares/tmp/coplan23/{build_bundle.py,brick_gate_vstop.log}`;
disk read-only check `py -3 ml/disk_audit.py`: free C: **187.2 GiB**.

**Withdrawn / not proposed here:** a V-gap STOP teacher retrain or KD repair (refuted L797); a second read-only
audit-only round; policy listwise distillation / policy-loop repeats (L791, saturated); true-mask single-brick repeats
(L787-L790); fresh-corpus/world treadmill without a new mechanism (own-play ladder saturated L747, worlds exhausted
L758); any new deployed hand-written rule or generator-only flag; any champion/NETWORK/served data or model as
teacher/corpus; any Java/engine/layout/model-format change (the primary keeps the existing `value_mlp` format and pure
Java inference untouched); no `--gate-off` / `--extra-mask` on candidate cells; no model/bundle deletion; no D: writes;
no push to `main` or served-player/bundle edits.

---

## 1. State read, new information, mechanism, prior

### 1.1 Best and rulers (unchanged)

- Best zero-lineage player `zero_world`: **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (L762); **43.24 % [42.16, 44.33]**
  vs the frozen champion-bricks opponent `champion_nosell_l5` at 4 000/direction (L765); served champion 66.3 %. Search
  carries the player: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762).
- `zero_world` RUN.json exact 16 flags: `ares.agent.search=oneply`, `search.symmetric=true`, `search.pairs=true`,
  `search.phasePlayout=true`, `search.playout=MULLIGAN`, `search.junkGate=MULLIGAN`, `search.junkMargin=117`,
  `search.determinize=true`, `search.determinizeSamples=1`,
  `search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,
  SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN`,
  `ares.obs.layout=2026-12a`, `ares.agent.sell=false`, plus the four model-path flags; stored commit `fb944acb`; repo HEAD
  at plan time `41bdc201` (if implementation changes HEAD, record actual HEAD and source-diff hash in all meta while
  keeping the bundle's `zero_world_stored_commit=fb944acb`). Pre-existing dirty items (`M ml/gen_corpus.py`, deleted
  `TerraformingWindowUnitsTest.java`, untracked older docs) are not ours and must not be touched/reverted.
- Zero-lineage self-play packs (the only packs allowed as training/pilot inputs in this round):
  `C:/ares/pack/cycle8` (36 000 games, 13.5 GiB, 2 825 738 raw / 2 619 207 kept rows, generator `zero_cycle7`,
  matchups `AGENT:AGENT_V2:1`, noSwap, sell=false) and `C:/ares/pack/world_ps0` (18 000 games, 6.9 GiB, 1 422 675 raw /
  1 323 716 kept rows, generator `zero_cycle8`, phase profile PS-0, matchups `AGENT:AGENT:1`, sell=false). Both: obsSize
  1282, observationHash `bb5a02d3f816b7bb`, layout `2026-12a`, 12 present types (SELL_CARDS absent under sell=false).
  Together 54 000 games / 3 942 923 kept rows; `world_c8` was the 54 000-game merge of these two packs (temporary,
  deleted). Game ids are distinct 64-bit hashes across packs (cycle8 starts `7280031259630239744...`, world_ps0
  `816141642774872064...`), cross-pack game-id overlap **0**, so game-disjoint splits are clean across packs. Pack
  labels: `margin` = decision maker's final winning points minus opponent's; observation columns 727/728 =
  `WinPointsService.countWinPoints(player,game)` / `...countWinPoints(opponent,game)` raw scale 1; the packed training
  target is `y = clip(margin/20, -3, 3)` i.e. flat beyond ±60 margin points. On kept rows **7.89 % of cycle8** and
  **20.19 % of world_ps0** have `|margin| >= 60` (Review 57 measurement; Stage 0 re-measures and records exact
  fractions/counts).
- `zero_world` model mapping (verified read-only; this is the exact slot mapping the plan locks):
  | slot | source run | corpus in train_metrics | weightsSha256 (64) | tree hash (16) |
  |---|---|---|---|---|
  | value_1 | `zero_cycle7/v_c7` | `C:/ares/pack/cycle7` | `0fe15677...` | `47408ad3d8dbe26a` |
  | value_2 | `zero_cycle8/v_c8` | `C:/ares/pack/cycle8` | `18b3bf4b...` | `7cc7ce88f97ffd06` |
  | value_3 | `zero_world/v_world` | `C:/ares/pack/world_c8` | `7fe7c243...` | `a84efd15882153b1` |
  | phase | `zero_world/phase` | world_c8 (member lineage) | `06e9bd82...` | `facae1db0518a6bf` |
  | mulligan | `zero_cycle1/mulligan_nomask` | historical | `6c830503...` | `7ea08f1e7264ec3a` |
  | policy | `zero_world/policy` (14 heads) | world_c8 | — | `0b0b921b7f7b06f5` |
  Full `model.json` hashes: value_1 `0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831`, value_2
  `18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249`, value_3
  `7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378`, phase
  `06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7`, mulligan
  `6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478`; all five value/phase/mulligan nets are
  `value_mlp`, obsSize 1282, hidden [512,256], clip 40.0, weightsCount 791045, observationHash `bb5a02d3f816b7bb`.
  Known zero_world weightsSha set for the candidate-distinctness check: all five listed hashes
  `{0fe15677..., 18b3bf4b..., 7fe7c243..., 06e9bd82..., 6c830503...}`.
- **Canonical held-out games already exist and are game-disjoint from parent gradient training:** `train_value.py`'s
  `is_validation_game(game, 0.1)` is the deterministic game-hash split
  `mixed=(game.astype(uint64)*0x9E3779B97F4A7C15)>>40; (mixed%1000)<100`. Counting the actual packs gives cycle8 kept
  rows 2 619 207 with **262 427** in the 10 % split (3 600 games) and world_ps0 kept rows 1 323 716 with **132 443** in
  the split (1 801 games); 262 427 + 132 443 = **394 870**, exactly `v_world`'s `rows_val=394870` and `v_c8`'s
  `rows_val=262427`; game-id overlap across packs 0. Parent `train_metrics.json` do **not** record a `val_fraction`
  field; the proof is counts + formula + code: `train_value.load_packed` sets `"validation": is_validation_game(game,
  val_fraction)`, `train_mask = ~validation`, training permutations/stats use `train_idx` only, and `init_from`
  overrides mean/std from the source. Record this proof in preflight (formula + code references + recomputed counts +
  parent rows_val), not as a recorded field. Disclose honestly: all three parents have `best_epoch=1`, selected on this
  validation loss (no gradient training on it), so the held-out comparison is conservative for the candidate **only
  because** the candidate uses locked `--epochs 1` with no validation-based early-stop choice; the 4 k cell is the
  unbiased outcome arbiter.
- Round-25 audit result (L798, read-only, no training/cell): live profile 200 games seed 45100, 14 threads, 80.7 s:
  138 571 menus, 97 324 count>=2, 10 037 direct-path, 87 287 search-published/ranked, 0 errors; Gate C clean; Gate B
  top-5 `SELL_CARDS_LAST_ROUND` headroom 143.875 (freq 146.885, lowConf .9795), `DRAFT_CARDS` 55.975 (58.4/.9585),
  `PERFORM_BLUE_ACTION` 41.08 (71.235/.5767), `STANDARD_ACTION` 28.895 (50.98/.5668), `DISCARD_CARDS` 9.345
  (9.355/.9989), `MULLIGAN` 2.0 (precedence after cue). Offline audit (400 rows/type/pack, seed 45110, cycle8 +
  world_ps0, all kept rows not heldout) verdict **AUDIT_TARGET_CUE (exit0), target `score_my_points`**:
  - Gate A1 fires `score_my_points` in both packs: ensemble +1 own VP derivative = **+0.2473 margin pts**
    CI [+0.2454,+0.2492] (cycle8), **+0.2388** CI [+0.2367,+0.2409] (world_ps0), below the +0.25 floor / +0.50 CI
    ceiling. Per model: cycle8 v_c7 0.2429, v_c8 0.2579, v_world 0.2412; world_ps0 0.2364, 0.2504, 0.2296.
    `score_op_points` is also under-scaled: cycle8 -0.2518, world_ps0 -0.2437 (did not fire Gate A1 because cycle8 was
    not > -0.25; disclose it is the same class of defect). Gate A2 (8 resource/income + 22 milestone cues) fired none.
    Calibration in-sample descriptive: cycle8 R2 .6179/AUC .8998/slope 1.096; world_ps0 R2 .5835/AUC .9140/slope 1.282
    (standalone decision-state forwards with assigned critic, NOT live symmetric search score; both packs in-sample for
    at least one member). The audit's derivatives were measured on **all kept rows sampled**, not heldout-only; the
    screen's parent derivatives on heldout-only rows may differ slightly from these audit numbers.
  - In-sample disclosure: cycle8 is training data for value_2 (`v_c8`) and value_3 (`v_world` on world_c8); world_ps0 is
    training data for value_3; value_1 (`v_c7`) trained on cycle7. Module B is a standalone decision-state forward, not
    the live symmetric candidate score, and the local perturbation of the score column is off the manifold of states
    produced by real actions (current winning points are redundant with encoded TR/cards/milestones/awards).

### 1.2 New information and mechanism (honest scope; clip-aware; same-corpus regularizer)

**What the twin objective is, stated honestly (Review 57 B.1/B.2, C.1):** This plan does **not** add new games, a new
teacher, a new corpus, external opponents, or new observational information. It adds an **offline, hand-specified
counterfactual-sensitivity regularizer** on the deployed learned MLP, trained on the **same 54 000-game zero-lineage
corpus** (cycle8 + world_ps0). The motivating audit was in-sample on at least one member and measured standalone
decision-state forwards, not the live symmetric search score; nothing here claims proof of live-search mispricing.

For any state observation `x` with score columns `x[727]=ownVP`, `x[728]=oppVP` and raw margin label `m`, the
counterfactual sensitivity **assumption** is: holding all other state features and the continuation fixed, raising own
VP by `d` raises final margin by `d`, and raising opponent VP by `d` lowers it by `d`. For unclipped margin this would
give `M(x+e_727)=M(x)+1` and `M(x+e_728)=M(x)-1`; this is a modeling assumption about an **off-manifold**
counterfactual (on legal trajectories current VP is a deterministic summary of other encoded features and the
continuation is not held fixed by a real action), not "exact game-semantics local identity". Moreover the deployed
model is trained on the **clipped** target `y = clip(m/MARGIN_SCALE, -TARGET_CLIP, TARGET_CLIP) =
clip(m, -60, 60)/20`, flat beyond ±60 margin points on 7.89 % / 20.19 % of kept rows. A constant ±0.05 twin target would
directly conflict with the MSE anchor on saturated rows (the clipped target's derivative is 0 there). Therefore the twin
target is **clip-aware per row**:

```
L = TARGET_CLIP * MARGIN_SCALE = 3.0 * 20 = 60 margin points
y(m)      = clip(m, -L, L) / MARGIN_SCALE
Δ_own(m)  = (clip(m + 1, -L, L) - clip(m, -L, L)) / MARGIN_SCALE   # raw obs col 727 += 1
Δ_op(m)   = (clip(m - 1, -L, L) - clip(m, -L, L)) / MARGIN_SCALE   # raw obs col 728 += 1
twin_loss = mean((f(x+e_727) - f(x) - Δ_own(m))^2) + mean((f(x+e_728) - f(x) - Δ_op(m))^2)
loss      = MSE(f(x), y(m)) + cue_twin_weight * twin_loss
```

In output units `+1` own VP corresponds to `+1/20=+0.05` where the clipped target is linear and `0` where the target is
saturated in that direction (boundary values at m=±59/60/61 are pinned in §3.2a/tests); the evaluated raw-observation
derivative in margin points per VP point is `20 * Δ` and its expected clipped-target average is ≈ **0.92 on cycle8** and
≈ **0.80 on world_ps0** before model error (Review 57 C.1), not 1.0. The locked screen band [0.75,1.25] / CI floors
±0.60 is explicitly pre-registered against those expected clipped-target averages and the semantic ±1: it demands a
large move toward the clipped-target sensitivity, and is deliberately tight on world_ps0 (expected ≈0.80, only 0.05
above the 0.75 floor before model error); screen reports the observed expected clipped-target mean per pack beside the
candidate derivative so the reading is exact.

**Question the round answers:** does training ONE value member with this clip-aware paired score-twin consistency
objective (a) move its own/opponent VP derivative into the pre-registered band out of sample while preserving held-out
margin R2/AUC (pilot GO), and if so (b) change zero-lineage live strength in a 4 k pooled A/B swap cell vs `zero_world`?
**Slot choice locked before training:** replace **`value_3`** (`v_world`, weightsSha `7fe7c243...`), because it has the
lowest own-VP derivative in both audit packs (cycle8 0.2412, world_ps0 0.2296 vs value_1/value_2) and its parent was
trained on the combined 54 000-game world_c8; no per-seed or per-run slot search.

### 1.3 Prior and honest risks

- **Prior for pilot GO:** moderate. The clip-aware twin consistency term directly targets the measured defect and a
  512x256 MLP can represent a local slope along two raw input columns; but off-manifold constraints can conflict with
  on-manifold fit, the locked weight/lr/1-epoch configuration may miss the [0.75,1.25] derivative band or degrade
  R2/AUC, and the world_ps0 band is tight against its ~0.80 clipped-target expectation. The held-out screen falsifies
  cheaply before any cell.
- **Prior for a play gain:** low-moderate. One repaired member is only 1/3 of the deployed ensemble (expected trio own-VP
  derivative rises from ~0.24 toward ~0.50, not 1.0), the audit's partial derivative is not the live symmetric
  afterstate score, and single-member value swaps have mostly been null (L787-L790). A NULL is an honest likely outcome
  and is handed to RULE ZERO, not presented as closure. The 4 k cell SE ~0.79 gives a real but not huge test; PASS bar
  52.0 is the owner's historical bar.
- **No-endless-analysis boundary:** exactly one locked fine-tune run + one locked screen + (only after GO) one bundle,
  one gate, one RANDOM sanity, one 4 k swap cell; no post-hoc tuning of lr/weight/seed/sample/thresholds/bars; VOID
  means fix/rerun identical config; FILTER_REJECT ends the pipeline for this round and hands the named next attempts.

---

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Clip-aware paired score-twin consistency fine-tune of ONE value member (`value_3`) + held-out game-disjoint offline screen + brick gate + one 4 k pooled swap cell (THIS PLAN)** | Directly acts on the measured A1 cue defect (L798) with a clip-aware counterfactual sensitivity regularizer on the same 54 000-game corpus; no new games/teacher/data/Java/layout/format change; first clean screen on the canonical 10 % games never gradient-trained by parents; cheap pilot before bundle/gate/cell. | Stage 1 instruments+tests ~2 h; pilot fine-tune ~2-4 min GPU + screen ~1-2 min; bundle/gate/random ~5 min; 4 k swap cell ~30 min; artifacts <100 MB on C:. Prior moderate for pilot GO, low-moderate for play gain. | **PRIMARY.** Cheapest mechanism with real new interventional prior and locked falsifiers before spend; exactly the round-25 `AUDIT_TARGET_CUE` next template. |
| **2** | **Trio-wide paired score-twin repair (all three value members)** | Would move ensemble derivative from ~0.24 toward ~0.92/0.80 instead of ~0.50; same clip-aware twin objective applied to v_c7/v_c8/v_world (or from-scratch trio on same recipe). But changes three bricks in one treatment (breaks one-brick isolation); 3x training; still same-corpus regularizer. | 3x ~10-15 min GPU + same screen/cell; prior low-moderate for play but larger ensemble effect. | Not primary (isolation: one brick first). Named RULE ZERO next attempt if single-member repair GO but 4 k cell is NULL/inconclusive. |
| **3** | **Residual-target ("remaining margin") value model with exact score-difference addition at inference** | Train V_res(s)=final_margin-(ownVP-oppVP) without score columns and add current (ownVP-oppVP) at inference; makes the own/opp score derivative exactly ±1 by construction for an unclipped objective and may reduce target noise. Requires a NEW model kind/skip connection in pure-Java inference (`MlpValueModel`), new export/format/tests, new observation/flag/config plumbing, and re-gating the engine build; also would need deciding clipped vs unclipped score addition. | ~1 day+ engine+trainer+tests; prior moderate for cue/semantics, low-moderate for play. | Not primary (engine change is disproportionate before the cheap twin pilot). Named RULE ZERO attempt if twin objective fails pilot or if score-semantics repair is reopened. |
| **4** | **Type-focused live decision pilot on Gate B's highest-headroom search-path type: `SELL_CARDS_LAST_ROUND` (headroom 143.9, 29 377 count>=2 menus/200 games, lowConf .9795, deployed STOP .2045), then `DRAFT_CARDS` (56.0) / `PERFORM_BLUE_ACTION` (41.1)** | New live decision target with huge menu mass and thin margins (round-25 profile). Needs its own cheap teacher-quality/outcome pre-screen with low-noise paired/counterfactual design (per-state terminal paired labels were noisy: L794/L795; V-gap teacher refuted L797) before any labels/head/value training; may require new Java capture/replay support for the type. | Harness ~1.5-2 h + pilot; prior low-moderate. | Not primary because verdict precedence selected cue first and no outcome-valid teacher exists yet; named first non-twin RULE ZERO attempt after this line closes or owner priority. |
| **5** | **Blue STOP gate outcome validation (`PERFORM_BLUE_ACTION` STOP 65535)** | Parent never STOPs count>=2 blue menus; but `guaranteedActions.freeBlueAction` runs BEFORE `choose`, so eligibility must exclude free-action states and policy STOP cannot suppress guaranteed free actions; paired terminal labels noisy. | ~1.5-2 h harness+tests + 240xK16 pilot ~40 min; prior low-moderate. | Not primary; named RULE ZERO attempt only with a new reliability screen (no repeat of noisy terminal labels unchanged). |
| **6** | **Search-amplified label teacher quality screen / fresh self-play corpus / policy or architecture change** | Policy non-STOP heads are inert under `rankThis`; listwise distill NO_GO L791; search teacher fixed point METHOD 17; own-play ladder saturated L747; worlds exhausted L758; exploration null; set/sequence/action-token/true-mask probes NO-GO L776/L781/L782/L787-L790; fresh corpora need genuine behavioural contrast and an offline pre-screen. | Multi-hour to days; prior low without a new named live consumer/mechanism. | Not primary; kept in RULE ZERO only with a new mechanism and cheap pre-screen first. |
| **7** | **Explicit owner constraint-change proposal (data source / teacher / ruler / compute)** | Self-play-only stands; owner declined champion/NETWORK teacher/corpus (L769); owner's games not re-proposed; no cheaper ruler below ~1 point (L703; sequential ruler exists L779). A priced proposal could be a much larger counterfactual-teacher compute budget (e.g., K~200 per state, days at measured arithmetic) or a new data source/layout/experiment requiring explicit owner sign. | Proposal with cost/sign; no unilateral prior. | Never an endpoint; named in RULE ZERO if all in-constraint attempts close. |

---

## 3. Locked primary design

### 3.0 Clock, paths, and invariants

- Declared box: **6 h total for Stages 0-4 plus handoff**, origin `C:/ares/tmp/coplan26/plan_start.txt`. All new writes
  on **C:** only: repo code/tests in `ml/` and `ml/tests/`, training run under `C:/ares/runs/coplan26/`, bundle under
  `C:/ares/bundles/zero_world_cue_twin/`, all reports/logs/meta/preflight/partial archives under
  `C:/ares/tmp/coplan26/`. No new pack, merge, mix, raw corpus, or generation anywhere.
  `D:/ares/tmp/names_2026-12a.json` is read-only input (never written); no D: writes. Never touch/delete models, bundles,
  live packs, or frozen `coplan21/22/23/24/25` artefacts. Pre-existing dirty worktree items untouched. No `main` push, no
  served-player/bundle edit, no `system.properties`/`pom.xml` edit.
- No new Java/engine/observation/layout/model-format/flag changes. The only repo code change is Python: extend
  `ml/train_value.py` with the paired-twin objective flags/validation/config keys and add `ml/cue_twin_common.py`,
  `ml/cue_twin_screen.py` and their tests. The existing stop-gate/profile/VSTOP/Vgap/replay Java and Python tests are
  kept green and untouched.
- If a space refusal ever occurs: run `py -3 ml/disk_audit.py` first; never delete models/bundles or shrink an experiment.

### 3.1 Stage 0 - read-only preflight (0:00-0:15; C: only; may proceed per Review 57)

- Run `py -3 ml/disk_audit.py`; require free C: ~187 GiB; write `C:/ares/tmp/coplan26/plan_start.txt`; confirm target
  paths absent before every later writer: `C:/ares/runs/coplan26/` and `C:/ares/runs/coplan26/v_cue_twin/`,
  `C:/ares/bundles/zero_world_cue_twin/`, and under `C:/ares/tmp/coplan26/{train_cue_twin_run.log,cue_twin_pilot.json,
  cue_twin_pilot.json.log,cue_twin_pilot.json.log.meta.json,cue_twin_pilot_run.log,build_bundle.log,bundle_build.json,
  brick_gate_cue_twin.log,zero_world_random_base.json,zero_world_random_base_run.log,cue_twin_random.json,
  cue_twin_random_run.log,cue_twin_cell_4k,cue_twin_confirm_4k,cue_twin_anchor_network.json,
  cue_twin_anchor_network_run.log,cue_twin_anchor_champion_bricks,cue_twin_anchor_champion_bricks.log,...}`; record
  pre-existence assertions; preserve sentinels.
- Verify `C:/ares/bundles/zero_world/RUN.json`: exact 16-key flag set and exact values in §1.1; stored commit
  `fb944acb`; policy 14 head dirs (`BUILD_CARD`, `DRAFT_CARDS`, `PICK_PHASE`, `STANDARD_ACTION`,
  `PERFORM_BLUE_ACTION`, `DISCARD_CARDS`, `SELL_CARDS`, `SELL_CARDS_LAST_ROUND`, `BUILD_PAYMENT`,
  `PICK_CORPORATION`, `BLUE_INPUT`, `BUILD_INPUT`, `MULLIGAN`, `UNMI_RT`) and `STANDARD_ACTION/model.json` schemaHash
  `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`, weightsCount 369157; policy `MODEL_INFO.json` unchanged.
- Verify model identities in BOTH ways for `value_1`, `value_2`, `value_3`, `phase`, `mulligan`: (1) canonical tree hash
  over sorted dirs/files of relative path + bytes, expected 16-char values policy `0b0b921b7f7b06f5`, value_1
  `47408ad3d8dbe26a`, value_2 `7cc7ce88f97ffd06`, value_3 `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan
  `7ea08f1e7264ec3a` (record full 64-char too); (2) recompute `sha256(weights.bin)` and require equality with
  `model.json.weightsSha256` and the exact 64-char hashes in §1.1; model.json metadata kind/value_mlp, obsSize 1282,
  hidden [512,256], clip 40.0, weightsCount 791045, observationHash `bb5a02d3f816b7bb`. Record run provenance from
  `train_metrics.json`: `value_1 <- zero_cycle7/v_c7` data `C:/ares/pack/cycle7`; `value_2 <- zero_cycle8/v_c8` data
  `C:/ares/pack/cycle8`; `value_3 <- zero_world/v_world` data `C:/ares/pack/world_c8`; all `dropped_columns=268`,
  `target=margin`, `games` 36000/36000/54000; `v_world` `rows_train=3548053`, `rows_val=394870`, `token_twins=0`;
  `v_c8` `rows_val=262427`; all `best_epoch=1`. Confirm `zero_world_vstop` read-only hash unchanged (checkpoint only;
  not used). Record zero_world full tree hash (or file-list SHA) for the later untouched pre/post assertion.
- Verify packs `cycle8` and `world_ps0`: manifests obsSize 1282, observationHash `bb5a02d3f816b7bb`, layout contains
  `2026-12a`, source starts `C:/ARES/SPL/`, SELL_CARDS absent, recipes zero-lineage self-play as §1.1; verify kept row
  counts, total 3 942 923, canonical 10 % heldout counts via recomputing the exact hash split on labels: cycle8 262 427
  rows / 3 600 games, world_ps0 132 443 rows / 1 801 games, total 394 870 = `v_world` `rows_val`, cycle8 total =
  `v_c8` `rows_val`; record cross-pack game-id overlap 0; record per-type heldout kept counts (all cue types must be
  enough for 400 sampled rows: cycle8 >=3 600, world_ps0 >=1 801 heldout rows per cue type; record exact counts). Record
  saturated-target counts/fractions on kept rows (`|margin|>=60`; Review 57 measured 7.89 % cycle8 / 20.19 % world_ps0)
  and boundary-row counts. Record parent rows_val proof as counts+formula+code per §1.1 (no recorded val_fraction field
  exists). Any mismatch -> VOID.
- Verify names `D:/ares/tmp/names_2026-12a.json` read-only length 1282 with exact `score:my_winning_points` index 727,
  `score:opponent_winning_points` index 728, and locked cue indices/scales per `decision_audit_common.verify_names` /
  `ObservationBuilder.scales()`: `mc` 393, `op_mc` 393, `mc_income` 121, `op_mc_income` 121, `plants` 83, `op_plants`
  83, `heat` 200, `op_heat` 200, `win_points`/`op_win_points` 100, score columns raw scale 1, achievement columns
  1260-1281 raw 0/1, `extra:round/40` 997; milestones order DIVERSIFIER, ENERGIZER, FARMER, LEGEND, MAGNATE, PLANNER,
  SPACE_BARON, TERRAFORMER, TYCOON, GARDENER, BUILDER. Record existing `champion_nosell_l5` bundle path/non-model flags
  match `zero_world` (for the conditional anchor only; ruler only, never teacher/corpus) and `served_net1282` pack
  presence/hash (gate/ruler only); verify `C:/ares/bundles/champion_nosell_l5/models` and
  `C:/ares/bundles/2026-12-12_ach1282/models` exist.
- Record nominal baselines 58.6 % vs NETWORK (L762), 43.24 % vs champion bricks (L765); record truthfully repo HEAD,
  `zero_world` stored commit, pre-existing dirty items; confirm no JVM/cell/training running (`Get-Process java` empty)
  and no locks. Record `C:/ares/tmp/coplan26/preflight.json` and `preflight.log` with hashes/counts/booleans/formula
  proof/saturated fractions.
- Build/test preflight: `mvn -s .mvn/settings.xml -q -DskipTests compile` (fallback `mvn -q -DskipTests compile`);
  existing targeted Java suite green; existing Python suites green (except the two frozen-dir tests excluded from
  execution as in round25: `test_parent_stop_preflight.py` uses coplan22, `test_stop_label_collect.py` uses coplan21 -
  do not modify or run them into frozen dirs; record exclusion honestly). No new test may write into coplan21-25.

### 3.2 Stage 1 - instruments + tests (0:15-2:30; no training/cell/generation before pre-use gate passes)

#### 3.2a Extend `ml/train_value.py` with clip-aware paired score-twin consistency (`--cue-twins`, `--cue-twin-weight`)

- Add CLI flags: `--cue-twins` (`store_true`, default off; legacy behavior off bit-identical in weights/results) and
  `--cue-twin-weight` (float default `0.0`; finite and >0 required when `--cue-twins` set; non-zero without
  `--cue-twins` refuses).
- **Fix `--target-clip` on the packed path (blocking):** wire the effective clip into the packed target line
  (`np.clip(pool["margin"] / args.margin_scale, -float(TARGET_CLIP), float(TARGET_CLIP))` with
  `TARGET_CLIP = args.target_clip`; default 3.0 preserves existing output exactly; test packed default bit-identity and
  a changed-clip target test). Under `--cue-twins` require exact `--target-clip == 3.0` and `--margin-scale == 20.0`
  (loud refusal otherwise), so `L = TARGET_CLIP * MARGIN_SCALE = 60` and `delta_obs=1.0` raw point. Record/validate
  `target_clip=3.0` and `margin_scale=20.0`.
- **All validation in `train_value.main` must happen before `os.makedirs(args.out)` and before any file/dir write; on
  every refusal the output path stays absent.** Under `--cue-twins`, validate and loudly refuse any violation:
  1. `--cue-twins` weight finite >0; `--cue-twin-weight >0` without `--cue-twins` refused.
  2. `--packed` normalized exact pair/order `["C:/ares/pack/cycle8","C:/ares/pack/world_ps0"]`; no `--data`, no
     `--stream`; no `--games-limit`/`--seat`/`--seats` overrides (all default 0/-1/empty); no `--types` filter.
  3. `--names` normalized exact `D:/ares/tmp/names_2026-12a.json`; file exists; JSON list length 1282; exact
     `names[727]=="score:my_winning_points"` and `names[728]=="score:opponent_winning_points"` (no name search
     elsewhere). `--drop-prefix` must be exactly `cards:in_my_hand_` (comma list length 1); compute drop set before
     output creation, require `len(drop)==268`, no duplicate/out-of-range indexes, and 727/728 not in drop. Refuse
     `--drop-hand-identity`, `--drop-hand-all`, `--drop-unprefixed` under `--cue-twins`. Refuse `--train-columns`
     nonempty under `--cue-twins` (freezing/projecting would project the twin gradient away or change the treatment).
  4. `--init-from` normalized exact `C:/ares/bundles/zero_world/models/value_3`; load its `model.json` and `weights.bin`
     and validate kind `value_mlp`, obsSize 1282, hidden `[512,256]`, clip 40.0, weightsCount 791045, observationHash
     `bb5a02d3f816b7bb`, `model.json.weightsSha256 == 7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378`,
     recomputed `sha256(weights.bin)` equals that exact hash, and weights file length equals weightsCount*4 (then load
     existing `load_exported_value` after validation). Any missing/corrupt/mismatched init-from refuses before output
     creation. Remove any question mark: exact locked init-from is required under `--cue-twins`; the screen also
     re-validates parent path/hash.
  5. Refuse conflicting/unsupported flags under `--cue-twins`: `--token-twins`, `--td-bootstrap` nonempty, `--td-steps
     != 1`, `--include-afterstates`, `--weight-by != off`, `--balance-outcome`, `--target != margin`, `--optimizer !=
     adam`, `--momentum != 0.9`, `--hidden != 512,256`, `--scale != max99`, `--clip != 40.0`, `--rows-per-game != 0`,
     `--val-fraction != 0.1`, `--epochs != 1`, `--lr != 3e-4`, `--batch != 4096`, `--seed != 1`, `--weight-decay !=
     1e-3`, `--stats != random`, `--device != auto`? Keep `--device` allowed (`auto` in plan; CPU/GPU is runtime, not
     treatment; screen does not validate device; record actual device in metrics). `--out` (normalized) must not exist
     for the `--cue-twins` run: refuse existing output (no stale reuse, no overwrite); do not create `args.out` until
     all checks pass.
  6. Validate/record new `config` keys and `cue_twins` schema (below); only then `os.makedirs(args.out)`/train.
- **Clip-aware twin objective in `fit_value(..., cue_twin=None)`** (default `None` preserves every existing code path and
  weights/results bit-for-bit): with `TARGET_CLIP`, `MARGIN_SCALE`, `L = TARGET_CLIP * MARGIN_SCALE = 60`,
  per training row raw label `m` and target `y = clip(m, -L, L) / MARGIN_SCALE`:
  ```
  x_own = xb.clone(); x_own[:, 727] += 1.0   # raw observation units BEFORE model mean/std/clip
  x_op  = xb.clone(); x_op[:, 728]  += 1.0
  delta_own = (torch.clamp(m + 1.0, -L, L) - torch.clamp(m, -L, L)) / MARGIN_SCALE
  delta_op  = (torch.clamp(m - 1.0, -L, L) - torch.clamp(m, -L, L)) / MARGIN_SCALE
  logits = model(xb)
  twin_loss = ((model(x_own) - logits - delta_own)**2).mean() + ((model(x_op) - logits - delta_op)**2).mean()
  loss = mse_loss(logits, y) + weight * twin_loss
  ```
  (here `m` is the batch's raw `margin` in margin points from `pool["margin"]`; equivalent output-unit linear values are
  `+0.05` own / `-0.05` op where the clipped target is linear, `0` on saturated rows). Keep optimizer/adam/weight-
  decay/clip-grad-norm 5/batch/epoch/seed mechanics unchanged. Validation loss/early-stop metric remains **real-row MSE
  only** (no twin term on val rows); history rows add `twin_loss` (mean train twin term; finite >=0) and `twin_weight`
  when enabled. Twin twins are never added to dataset rows/labels/val indices/row counts. Unit boundary expectations
  (margin-scale units `20`): for m=59: `(Δown,Δop)=(+0.05,-0.05)`; m=60: `(0,-0.05)`; m=61: `(0,0)`; m=-59:
  `(+0.05,-0.05)`; m=-60: `(+0.05,0)`; m=-61: `(0,0)` (test exact values/gradients at all six).
- **Config/metrics schema pinned (blocking Review 57 C.2):** `train_metrics.json` `config` adds always (actual values,
  defaults preserve legacy outputs; existing keys retained): `"target_clip": args.target_clip`, `"margin_scale":
  args.margin_scale`, `"val_fraction": args.val_fraction`, `"drop_prefix": args.drop_prefix`,
  `"drop_hand_identity": bool(args.drop_hand_identity)`, `"drop_hand_all": bool(args.drop_hand_all)`,
  `"drop_unprefixed": bool(args.drop_unprefixed)`, `"cue_twins": bool(args.cue_twins)`, `"cue_twin_weight":
  float(args.cue_twin_weight)`. Top-level `cue_twins` object exact schema:
  `{"enabled": bool, "mode": "clip_aware_paired_score_vp_consistency", "target_policy":
  "per_row_clipped_target_derivative", "own_column": 727, "op_column": 728, "delta_obs": 1.0, "margin_scale": 20.0,
  "target_clip": 3.0, "clip_bounds_margin": 60.0, "delta_formula": "own=(clip(m+1,-60,60)-clip(m,-60,60))/20;
  op=(clip(m-1,-60,60)-clip(m,-60,60))/20", "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
  "weight": float(args.cue_twin_weight), "train_rows": 3548053, "val_rows": 394870, "saturated_abs_margin_ge": 60.0,
  "saturated_train_rows": int, "saturated_train_fraction": float, "nonlinear_target_train_rows": int,
  "nonlinear_target_train_fraction": float}` (counts computed on `train_idx` only; when disabled `enabled:false`,
  weight 0.0, counts 0/0.0; tests pin schema). Existing top-level fields `rows_train=3548053`, `rows_val=394870`,
  `games=54000`, `target="margin"`, `dropped_columns=268`, `masked_gain=0.0`, `token_twins=0`, `data` exact packed
  string, `init_from` `{"path":..., "weights_sha256":...}`, `weightsSha256`, `export_check`, `val_r2`, `auc`,
  `history` (first row has finite `twin_loss`) remain; `weightsSha256` equals `model.json`.
- **Partial-output lifecycle (blocking):** for `--cue-twins`, `--out` must be absent before invocation; no silent reuse
  of stale/partial output. If a crash/instrument bug/VOID happens after `args.out` was created: before an identical-
  config rerun, verify the path is the newly created `C:/ares/runs/coplan26/v_cue_twin` (absent at Stage 2 start; never a
  parent/frozen bundle), move/rename it (not delete) to a fresh `C:/ares/tmp/coplan26/v_cue_twin_partial_attempt<N>`
  (destination must be absent; C: only; preserves evidence), assert the source is gone, then rerun the exact locked
  command; never touch `C:/ares/bundles/zero_world*`, `C:/ares/runs/zero_*`, or frozen coplan dirs. Only one identical-
  config VOID retry; persistent failure hands off as OPEN (implementation). If `args.out` exists at invocation the
  trainer refuses loudly and creates nothing. Record exact cleanup/archive in log/preflight if used.

#### 3.2b `ml/cue_twin_common.py` (new, torch-free shared constants/validation/helpers)

- Exact constants: `COP26_DIR="C:/ares/tmp/coplan26"`, `RUN_DIR="C:/ares/runs/coplan26/v_cue_twin"`,
  `BUNDLE="C:/ares/bundles/zero_world_cue_twin"`, `PACKS=("C:/ares/pack/cycle8","C:/ares/pack/world_ps0")`,
  `PARENT_MODELS="C:/ares/bundles/zero_world/models"`, `NAMES="D:/ares/tmp/names_2026-12a.json"`,
  `OWN_COL=727`, `OP_COL=728`, `DELTA_OBS=1.0`, `MARGIN_SCALE=20.0`, `TARGET_CLIP=3.0`, `CLIP_BOUNDS=60.0`,
  `WEIGHT=50.0`, `CUE_TYPES=("BUILD_CARD","DRAFT_CARDS","STANDARD_ACTION","PERFORM_BLUE_ACTION","DISCARD_CARDS",
  "SELL_CARDS_LAST_ROUND","BUILD_PAYMENT","PICK_CORPORATION","BLUE_INPUT","BUILD_INPUT")`, `PRESENT_TYPES` 12,
  `SCALES` locked per `decision_audit_common`/`ObservationBuilder.scales`, `MILESTONE_NAMES` exact 11, expected parent
  `weightsSha256`/tree hashes from §1.1 (value_1/2/3 incl. tree `47408ad3d8dbe26a`,`7cc7ce88f97ffd06`,
  `a84efd15882153b1`; known zero_world weights set `{0fe15677...,18b3bf4b...,7fe7c243...,06e9bd82...,6c830503...}`),
  locked candidate screen values (`ROWS_PER_TYPE=400`, `SEED=46110`, `CUE_BOOT_SEED=46120`, `FIT_BOOT_SEED=46121`,
  `BOOT_N=4000`, heldout fraction `0.1`, expected heldout counts `cycle8=262427/world_ps0=132443/total=394870`),
  locked training config expectations (`epochs=1`, `batch=4096`, `lr=3e-4`, `weight_decay=1e-3`, `seed=1`,
  `target=margin`, `target_clip=3.0`, `margin_scale=20.0`, `hidden=[512,256]`, `scale=max99`, `clip=40.0`,
  `rows_per_game=0`, `val_fraction=0.1`, `drop_prefix=cards:in_my_hand_`, `dropped_columns=268`, `masked_gain=0.0`,
  `drop_hand_identity=false`, `drop_hand_all=false`, `drop_unprefixed=false`, `cue_twin_weight=50.0`, `optimizer=adam`,
  `momentum=0.9`), exact GO bars/condition ids.
- Pure helper `heldout_mask(game_ids, fraction=0.1)` reproducing `train_phase.is_validation_game` exactly, including
  uint64 wrap for high-bit ids: `g=np.asarray(game_ids,dtype=np.uint64); mixed=(g*np.uint64(0x9E3779B97F4A7C15)) >>
  np.uint64(40); return (mixed % np.uint64(1000)) < np.uint64(int(fraction*1000))`. Duplicated torch-free so analyzer
  never imports `train_value`/`train_phase`; tests compare exact equality with `train_phase.is_validation_game` on
  high-bit ids (`0x8000000000000000`, `0xFFFFFFFFFFFFFFFF`, pack ids) and boundary hashes where `mixed%1000` is 99 vs
  100. `heldout_counts_from_pack(pack)` helper for Stage 0/screen cross-check.
- `check_coplan26_out(path)`: absolute C: path under `C:/ares/tmp/coplan26/` only, normalize, refuse `..`, reject other
  prefixes/D:/relative. `validate_candidate_metrics(candidate_dir, expected)` exact `train_metrics.json` validator for
  every locked field/row count/init_from path+hash/cue_twins object/config keys including `target_clip`, `margin_scale`,
  `val_fraction`, `drop_prefix`, hand-drop flags, `weightsSha256` match; `validate_parent_models(parent_dir)` checks
  expected weightsSha AND exact expected tree hash for value_1/2/3; `validate_names_scales(names)`;
  `validate_screen_report(doc)` exact schema/identities/no NaN/Inf/verdict-code match/condition ids/order.
  No torch import in this module or screen.

#### 3.2c `ml/cue_twin_screen.py` (new, torch-free offline pilot analyzer)

- Exact CLI (all flags explicit; tied values validated loud):
```
py -3 ml/cue_twin_screen.py --candidate C:/ares/runs/coplan26/v_cue_twin --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 46110 --boot-seed 46120 --out C:/ares/tmp/coplan26/cue_twin_pilot.json
```
  Refuse existing `<out>`, `<out>.log`, `<out>.log.meta.json`; canonical out under `C:/ares/tmp/coplan26/` only; lock
  `--packs` exact pair/order, `--parent-models` exact zero_world models, `--candidate` canonical run dir (any other path
  loud refusal), `--rows-per-type=400`, `--seed=46110`, `--boot-seed=46120`. Analysis-only, numpy/math; import
  `decision_audit_common` for torch-free `load_value_model`/`forward_value`/constants (never `critic_probe`/`train_value`/
  `train_phase`); torch must be irrelevant (test blocks torch import).
- **VOID vs FILTER_REJECT (blocking Review 57 C.4):** validity errors are **VOID (exit 1, no valid report; temp
  removed; sentinel preserved)**; substantive candidate checks/bars are **FILTER_REJECT (exit 3, valid report written)**.
  Exact condition ids/order and precedence `VOID > FILTER_REJECT > GO`:
  - **VOID validity ids (`V_*`, checked before any bar; any failure aborts to exit1):**
    `V_cli_args_paths_out` (exact locked flags/paths/prefix/out-log-meta absent/output atomic), `V_candidate_model`,
    `V_candidate_weights_distinct_known` (recomputed candidate weightsSha from model.json and require it differs from
    **all five** known zero_world weightsSha `{0fe15677...,18b3bf4b...,7fe7c243...,06e9bd82...,6c830503...}` and
    candidate tree hash differs from all known parent value/phase/mulligan tree hashes; candidate model metadata
    value_mlp/obs1282/hidden[512,256]/clip40/weightsCount791045/hash bb5a02d3f816b7bb; metadata/SHA recompute exact),
    `V_candidate_train_metrics` (exact locked schema/config/cue_twins/row counts/init_from path+hash/weightsSha match/
    export_check<=5e-3/masked_gain=0/dropped_columns=268/target_clip/margin_scale/val_fraction/drop_prefix/hand flags,
    history first row finite twin_loss >=0), `V_parent_models` (exact parent value_1/2/3 metadata, expected weightsSha
    AND exact expected tree hashes `47408ad3d8dbe26a`, `7cc7ce88f97ffd06`, `a84efd15882153b1`), `V_names_scales`, `V_packs_manifest`, `V_heldout_split_proof` (recomputed heldout counts match 262 427 /
    132 443 / 394 870 = parent rows_val proof; cross-pack game ids disjoint), `V_sampling` (seed/order, 400 rows/type/
    pack, 4000 rows/pack, all sampled games heldout, per-type counts; structure/liveness not outcome),
    `V_finite_inputs` (sampled obs/margin/outcome finite; non-finite inputs), `V_internal_bootstrap` (SST/AUC both
    classes/non-degenerate CI finite/output finite), `V_output_atomic` (JSON/log/meta/atomicity/no partial/sentinel).
  - **Substantive FILTER_REJECT condition ids (`S_*`, all evaluated in locked order; report `conditions:[{id,passed,
    value,bar}]`; `fires` true if any fails; valid report written even when failing):**
    `candidate_predictions_differ` (candidate value_3 predictions not array_equal parent value_3 on base sampled rows;
    report `max_abs_diff > 0`; if identical -> substantive fail),
    `trio_shift_own_cycle8`, `trio_shift_own_world_ps0` (`cand_trio_own_mean - parent_trio_own_mean >= +0.10`),
    `trio_shift_op_cycle8`, `trio_shift_op_world_ps0` (`cand_trio_op_mean - parent_trio_op_mean <= -0.10`),
    `cue_repair_own_cycle8`, `cue_repair_own_world_ps0` (candidate member own mean ∈ [0.75,+1.25] AND 95 % CI low
    >= 0.60), `cue_repair_op_cycle8`, `cue_repair_op_world_ps0` (candidate member op mean ∈ [-1.25,-0.75] AND CI high
    <= -0.60),
    `fit_member_cycle8`, `fit_member_world_ps0` (`dR2 >= -0.010` AND `dAUC >= -0.005`),
    `fit_member_pooled` (`dR2 >= -0.005` AND pooled bootstrap delta-R2 95 % CI low >= -0.015),
    `fit_trio_cycle8`, `fit_trio_world_ps0` (`dR2 >= -0.010` AND `dAUC >= -0.005`),
    `fit_trio_pooled` (`dR2 >= -0.005` AND pooled bootstrap delta-R2 95 % CI low >= -0.015),
    `collateral_A2_member`, `collateral_A2_trio` (no new A2 firing cue vs parent series per §A2 mapping below).
  - Verdict/exit: **GO** (`CUE_TWIN_GO`, exit0) iff all `V_*` valid and all `S_*` pass; **FILTER_REJECT**
    (`CUE_TWIN_FILTER_REJECT`, exit3) iff all `V_*` valid and any `S_*` fails (report exact failing ids/values);
    **VOID** (exit1) on any `V_*` failure (fix/rerun identical config; no valid report written, temp removed, sentinel
    preserved).
- **Held-out sampling (locked):** for each pack in order `cycle8`, `world_ps0`, for each type in `CUE_TYPES` order:
  load `<TYPE>.lab.npz`, take `keep & heldout_mask(game, 0.1)` indices, deterministic
  `np.random.default_rng(46110)` created once across packs/types; sample up to 400 without replacement (`rng.choice`
  then sort; take all if <=400; if `<400` -> VOID `V_sampling`; require exactly 400 rows/type/pack and 4000 total
  rows/pack, each type present, all games satisfy heldout_mask true, finite obs/margin/outcome, game ids valid). Load
  only sampled rows from memmap `<TYPE>.obs.f16` into float32; check finite. Cross-check pack held-out totals equal
  canonical counts 262 427 / 132 443 / 394 870 and parent `rows_val` matches; require `cycle8`/`world_ps0` sampled game
  ids disjoint; record `sampling.per_type_heldout_counts` for both packs (heldout kept rows per type; all cycle8 cue
  types >=3 600 and world_ps0 >=1 801 so 400 feasible). Record proof rows are game-disjoint from training (complement
  games never sampled; candidate locked epoch1 no selection; parent best_epoch=1 disclosure).
- **Fit scope disclosure (required):** fit comparison uses only the 10 cue types: 400 rows/type = **4 000 rows/pack,
  8 000 rows pooled**; `PICK_PHASE`/`MULLIGAN` use dedicated phase/mulligan critics and are excluded; `SELL_CARDS` is
  absent under sell=false. State this explicitly in `fit`, `sampling`, and `power_disclosure` as not the full
  validation distribution.
- **Scoring and bootstraps:**
  - Models: `parent_value_1`, `parent_value_2`, `parent_value_3`, `candidate_value_3`; critiques computed as standalone
    `forward_value(params,40.0,obs)*20.0` (margin points), exactly as round-25 Module B; parent trio mean and candidate
    trio mean (replace slot 3 with candidate) reported too.
  - **Cue table and real-unit deltas:** reproduce round-25 32-cue table exactly (A1 `score_my_points` idx727
    `step_real=1`, `delta_obs=+1.0`; A1 `score_op_points` idx728 `step_real=1`, `delta_obs=+1.0`; A2 8 resource/income
    columns + 22 milestone 0->1 columns with `base<0.5` eligibility). For every pack/cue compute deltas
    `pred(obs perturbed)-pred(obs base)` on eligible rows; per series (each model + parent trio + candidate trio)
    report `n_rows`, `n_games`, cluster count G, mean and 95 % game-clustered ratio bootstrap CI, plus
    `expected_clipped_target_derivative` per pack (own/op mean = average of `20*Δ(m)` over the sampled eligible rows
    per the clip-aware formula, saturated fraction) beside candidate/parent derivatives. Bootstrap exact: clusters = distinct
    sampled games with >=1 eligible row; per-cluster `(sum_delta, count)`; one `rng = np.random.default_rng(46120)`
    created once, consumed in locked order pack (`cycle8`,`world_ps0`) then cue order (A1 own, A1 op, 8 resource/
    income in mc_own,mc_op,plants_own,plants_op,heat_own,heat_op,mc_income_plus_tr_own,mc_income_plus_tr_op, then 22
    milestone own/op in MILESTONE_NAMES order). **Insufficient rows/games (<100 eligible rows or <20 games in either
    pack): status `insufficient_rows`, non-firing, and it consumes NO cue RNG draw (skipped); only status `ok`
    (pack,cue) pairs draw `idx = rng.integers(0,G,size=(4000,G))` once for all series.** Ratio estimator
    `sum(sum_c)/sum(count_c)`; percentiles 2.5/97.5 linear.
  - **Fit comparison (held-out, 10 cue types):** on all 4000 sampled rows per pack and pooled 8000 rows (clusters =
    distinct games, sorted unique; cross-pack disjoint): R2 = 1 - SSE/SST of margin predicted vs actual, rank AUC
    (ties average, both classes required else VOID), OLS slope, mean predicted/actual, RMSE for `parent_value_3`,
    `candidate_value_3`, `parent_trio`, `candidate_trio`; per-type descriptive too. Exact cluster sufficient statistics
    for paired `delta_R2`: per cluster g `n_g`, `Y_g=Σy_i`, `Y2_g=Σy_i^2`, `E_parent_g=Σ(y_i-p_parent_i)^2`,
    `E_cand_g=Σ(y_i-p_cand_i)^2`; for each resample index array `I` (B=4000 draws, G clusters with replacement):
    `N=Σ n_g`, `Sy=ΣY_g`, `Sy2=ΣY2_g`, `SST=Sy2 - Sy^2/N`, `R2_m = 1 - ΣE_{m,g}/SST` for m=parent,candidate,
    `delta = R2_cand - R2_parent`; require `N>0,SST>1e-12`, finite else VOID. One `rng =
    np.random.default_rng(46121)` created once; consumed once per dataset in locked order `cycle8`, `world_ps0`,
    `pooled`: one `idx=(4000,G_dataset)` per dataset shared by member and trio resamples (so both deltas use same
    cluster draw). Point delta = full-sample `R2_cand - R2_parent`; CI = linear percentiles 2.5/97.5 of resampled
    deltas for **both member and trio** (no missing CI exception). AUC delta point computed full-sample, no bootstrap
    CI, disclosed.
  - **A2 safety mapping (required):** use the round-25 A2 two-pack rule for each series separately, same eligible
    rows/status: `parent_member=parent_value_3`, `candidate_member=candidate_value_3`, `parent_trio=parent_trio`,
    `candidate_trio=candidate_trio`. Per pack a series violates an A2 cue iff status `ok` and
    `expected_sign*mean <= -0.25` AND 95 % CI excludes 0 in the violating direction (`e=+1`: `ci_high<0`; `e=-1`:
    `ci_low>0`); a cue fires for a series iff status `ok` in both packs and it violates both packs; `insufficient_rows`
    cues are non-firing. Require `set(candidate_member_A2_fires) <= set(parent_member_A2_fires)` (condition
    `collateral_A2_member`) AND `set(candidate_trio_A2_fires) <= set(parent_trio_A2_fires)` (condition
    `collateral_A2_trio`); report all A2 means/CIs for all four series and both firing sets. (A1 own/op are handled by
    repair conditions.)
  - **Locked GO bars recap (substantive conditions match §3.2c ids):** candidate predictions differ from parent; trio
    own/op shifts >=+0.10/<=-0.10 on each pack; candidate member own mean ∈[0.75,1.25] with CI low>=0.60 and op mean
    ∈[-1.25,-0.75] with CI high<=-0.60 on each pack (justified against expected clipped-target averages ~0.92
    cycle8/~0.80 world_ps0; deliberately tight on world_ps0); member per-pack dR2>=-0.010 & dAUC>=-0.005, pooled
    dR2>=-0.005 & pooled CI low>=-0.015; trio same including pooled CI low>=-0.015; no new A2 firing for member or
    trio. Bars are arbitrary pre-registered choices, never tuned after data.
  - **Concrete power disclosure in output:** sampling 400/type×10 types=4000 rows/pack / 8000 pooled, heldout games
    exact G reported (round-25 measured 3,777/3,590 games on a 4,000-row/pack sample; heldout sample thousands of
    games; G per dataset recorded), index/rows cluster bootstrap on ~4k rows is close to a row bootstrap and does not
    create precision beyond the sample; round-25 derivative CI widths were ~0.002-0.004 margin pts; fit dR2 bar
    0.010 / pooled CI -0.015 pre-registered; 50 %/20 % saturated fractions make clipped-target expected averages
    ~0.92/~0.80; cell 4k SE≈0.79 gives 95 % CI ±1.55 pts and PASS bar 52.0 (at true p=0.52 PASS probability ≈0.50;
    p=0.525 ≈0.74; p=0.53 ≈0.90); no post-hoc threshold/cue/seed tuning.
- **Output/atomicity/log/meta:** atomic write via `.tmp` only after all computations/validation to
  `C:/ares/tmp/coplan26/cue_twin_pilot.json`; log `<out>.log`; meta `<out>.log.meta.json` after refusal checks with
  command, elapsed, sha256 of files, candidate/parent weights/tree hashes, source-diff sha256 over plan-touched files,
  HEAD, `zero_world` stored commit. Exact JSON top-level schema pinned by `cue_twin_common.validate_screen_report`:
  `{"type":"cue_twin_screen","schema":"cue_twin_screen_v1","verdict":"CUE_TWIN_GO|CUE_TWIN_FILTER_REJECT","code":0|3,
  "heldout_disclosure":...,"in_sample_disclosure":...,"offline_regularizer_disclosure":...,
  "liveness":{...V_* booleans/counts...},
  "candidate":{path,weightsSha256,tree_sha256,metrics_checks:{...},weights_distinct_known:true},
  "parent_models":{value_1:{weightsSha256,tree_sha256},value_2:...,value_3:...},
  "sampling":{packs,rows_per_type,seed,types,rows_per_pack,heldout_fraction,games_per_pack,
  per_type_heldout_counts:{cycle8:{...},world_ps0:{...}}},
  "fit_scope":"10 cue types (BUILD_CARD,...,BUILD_INPUT); PICK_PHASE/MULLIGAN excluded dedicated critics; SELL_CARDS absent",
  "cue_audit":{"step_table":{...},"expected_clipped_target_derivative":{cycle8:{own_mean,op_mean,saturated_fraction},
  world_ps0:{...}},"cues":{cue_id:{pack:{n_rows,n_games,clusters_G,status,series:{
  parent_value_1:{mean,ci_low,ci_high},...,candidate_value_3:{...},parent_trio:{...},candidate_trio:{...}}}}}},
  "fit":{"scope.disclosure":...,"cycle8":{parent_value_3:{...},candidate_value_3:{...},parent_trio:{...},
  candidate_trio:{...},delta_member:{dR2,dAUC},delta_trio:{dR2,dAUC}},"world_ps0":{...},"pooled":{...,
  bootstrap_delta_member_r2_ci:[lo,hi],bootstrap_delta_trio_r2_ci:[lo,hi]}},
  "a2_safety":{"parent_member_fires":[...],"candidate_member_fires":[...],"parent_trio_fires":[...],
  "candidate_trio_fires":[...],"series_means_cis":{...}},
  "gates":{"conditions":[{"id":"S_...","passed":bool,"value":...,"bar":...}],"fires":bool,"condition_order":[...]},
  "bootstrap":{"cue_seed":46120,"fit_seed":46121,"n_resamples":4000,"cluster":"game","percentile":[2.5,97.5],
  "insufficient_consumes_draw":false,"rng_order":"locked pack/cue; ok only; fit pack,pooled order"},
  "power_disclosure":{...}, "hashes":{candidate_train_metrics_sha256,candidate_model_json_sha256,
  candidate_weights_sha256,parent_metadata_sha256,packs_manifest_sha256,names_sha256}}`; no NaN/Inf; one
  `[CUE-TWIN-SCREEN]` log line cross-checked to JSON; sentinel/no-partial/refusal tests like round25.

#### 3.2d Build script contract (created in Stage 3 only after screen GO)

- Single pinned path **`C:/ares/tmp/coplan26/build_bundle.py`** (never under `C:/ares/runs/`); mirrors
  `C:/ares/tmp/coplan23/build_bundle.py`. It first reads `C:/ares/tmp/coplan26/cue_twin_pilot.json` and requires
  `verdict=="CUE_TWIN_GO"` and `code==0` (else refuses, builds nothing); refuses if
  `C:/ares/bundles/zero_world_cue_twin/` already exists (never deletes/overwrites a pre-existing bundle); records
  `zero_world` full tree hash/RUN.json pre-hash; copies `zero_world` tree to `C:/ares/bundles/zero_world_cue_twin`;
  replaces `models/value_3` contents with the exported run dir `C:/ares/runs/coplan26/v_cue_twin` (copy all runtime/
  metrics files: `model.json`, `weights.bin`, `reference.json`, `model.pt`, `train_metrics.json`, `history.json`);
  verifies candidate `models/value_3` tree hash == run dir tree hash and weights.bin SHA == model.json.weightsSha256 ==
  candidate metrics `weightsSha256`; updates `RUN.json`: exact same 16 flag keys, model-path keys point to new bundle's
  `models/{policy,value_1,value_2,value_3,phase,mulligan}`, all 12 non-model flags equal `zero_world` and no generator/
  explore/opponent/noSwap/phaseProfile/prefer/policyChoice/fullTypes/stopMargin/mustBuild/rank keys; `built_from.value =
  ["C:/ares/runs/zero_cycle7/v_c7","C:/ares/runs/zero_cycle8/v_c8","C:/ares/runs/coplan26/v_cue_twin"]`,
  `built_from.policy/phase/mulligan` retained; `lineage.cycle=9`, name `"zero"`; record `engine_base_commit`/HEAD,
  `zero_world_stored_commit="fb944acb"`, classpath/classes tree hashes, timestamp; assertions: value_1/value_2/phase/
  mulligan/policy tree hashes equal `zero_world` byte-for-byte, only value_3 differs, policy 14 head dirs,
  `STANDARD_ACTION/model.json` unchanged, `zero_world` RUN.json and tree hash untouched pre/post, exact 16 keys,
  `RUN.json` written UTF-8. Writes `C:/ares/tmp/coplan26/bundle_build.json` and log; any assertion failure archives the
  newly created partial bundle to `C:/ares/tmp/coplan26/zero_world_cue_twin_partial_attempt<N>` (never deletes
  pre-existing bundles) and exits loud before cell.

#### 3.2e Required tests and pre-use gate (all pass before Stage 2; no Assumptions skip/mocking of new checks)

- New Python suites:
  - `ml/tests/test_cue_twin_train.py`: refusal matrix for `--cue-twins`/`--cue-twin-weight` (missing packed/names/
    target margin/init-from; stream/data; token-twins conflict; td-bootstrap; td-steps!=1; include-afterstates;
    weight-by; balance-outcome; `--train-columns` nonempty; drop_hand_identity/all/unprefixed; wrong drop_prefix;
    weight<=0/nonfinite; weight>0 without flag; names wrong length/index/duplicate; dropped cue column; wrong packed
    order/extra pack; wrong names/init-from path; `--target-clip != 3.0`; `--margin-scale != 20`; existing `--out`;
    locked lr/epoch/seed/batch/wd/hidden/scale/clip/rows-per-game/val-fraction/optimizer/momentum deviations) all loud
    BEFORE output creation, with assertion output path absent on every refusal; init-from corruption/mismatched SHA/
    wrong metadata refusal before output creation; exact twin perturbation +1 raw at col 727 and col 728 before model
    normalization; exact clip-aware per-row deltas at m=59/60/61/-59/-60/-61 for both own and op, plus saturated-row
    zero delta and unsaturated ±0.05; `twin_loss` zero iff model difference equals clip-aware deltas on a synthetic
    fixture; gradient moves own/op derivative toward clip-aware targets; MSE anchor still fits real labels and
    saturated rows do not conflict; validation loss excludes twin term and val rows unchanged; flag-off `fit_value`/
    export weights/reference bit-identical same seed to legacy (documented new config keys only); `--target-clip` wired
    on packed default bit-identity and changed-clip target test; exact `config`/`cue_twins`/history metrics fields
    (incl. saturated counts/fractions/nonlinear counts) and row counts; legacy `--token-twins` path untouched;
    export/numpy reference check passes; existing `test_train_value.py` green.
  - `ml/tests/test_cue_twin_common.py`: constants/paths/prefix guard/escape refusals; `heldout_mask` exact equality with
    `train_phase.is_validation_game` on high-bit uint64 ids (`0x8000000000000000`, `0xFFFFFFFFFFFFFFFF`, pack ids) and
    boundary hashes where `mixed%1000` is 99 vs 100; scales/names/cue constants exact; candidate metrics validator
    truth table for every locked config/cue_twins field (epochs/lr/batch/seed/target/clip/margin_scale/val_fraction/
    drop_prefix/hand flags mismatch, rows_train!=3548053, rows_val!=394870, games!=54000, data wrong pair,
    dropped_columns!=268, masked_gain!=0, init_from path/hash wrong, cue_twins mode/formula/weight/columns/deltas/
    fractions wrong, weightsSha mismatch, candidate==parent, token_twins!=0, export_check>5e-3); parent validator
    requires exact tree hashes + weights hashes; candidate distinctness against all five known hashes; screen report
    schema validator truth table; non-finite refusal; no torch import for common.
  - `ml/tests/test_cue_twin_screen.py`: no-torch import test (block torch and assert screen/common never import
    `torch`/`train_value`/`train_phase`/`critic_probe`); deterministic held-out sampling on tiny synthetic pack
    fixtures (all sampled rows heldout; seed/order; 400/type/pack; <400/VOID; 4000 total; game-disjoint proof;
    per-type heldout counts recorded; parent/child count cross-check); cue arithmetic exact (`delta_obs=+1.0` raw col
    727/728, forward*20 margin points, per-model/trio means, milestone `base<0.5` eligibility, expected clipped-target
    derivative reported, insufficient rows/games); game-cluster ratio bootstrap exact small fixture and seed/stream
    order/determinism including insufficient_rows consumes NO draw while ok pairs do; A2 violation/fire truth table
    for member and trio series separately and no-new-fire subset rule incl. insufficient non-firing; fit metrics
    R2/AUC/slope/RMSE exact tiny arrays (including ties/half outcomes); additive game-cluster dR2 bootstrap exact
    sufficient-statistic formulas for member and trio pooled CIs; all locked GO bar boundary truth tables (derivative
    0.75/1.25/CI 0.60, -0.75/-1.25/CI -0.60; R2 -0.010/-0.005/CI -0.015; AUC -0.005; trio shift ±0.10; predictions
    differ exact); VOID vs FILTER_REJECT condition-id/precedence truth tables (including candidate predictions
    identical -> FILTER_REJECT; trio shift <0.10 -> FILTER_REJECT; schema/hash/heldout/sample/bootstrap errors ->
    VOID); verdict/exit-code mapping 0/3/1; output JSON schema/no NaN/atomic temp-move/sentinel/refusal tests; CLI
    path/out/packs/seed/rows-per-type guards; all fixtures under cleaned temp dir outside frozen coplan dirs.
- Existing suites kept green (run selected suites; exclude the two frozen-dir tests `test_parent_stop_preflight.py`
  and `test_stop_label_collect.py` from execution and record the exclusion):
  - Java compile `mvn -s .mvn/settings.xml -q -DskipTests compile`; targeted Java:
    `DecisionProfileDiagnosticTest`, `StandardActionStopGateTest`, `VStopLabelCollectorTest`,
    `RelabelVgapDiagnosticTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`, `RelabelHarnessTest`,
    `RelabelStopPilotTest`, `SearchConfigLivenessTest`, `RankingCompletenessTest`, `DecisionLogsTest` (all exit0;
    keep them green, do not edit them).
  - Python: `test_stop_gate_source_guard.py`, `test_vstop_common.py`, `test_vstop_collect.py`, `test_vstop_probe.py`,
    `test_train_vstop_policy.py`, `test_vstop_screen.py`, `test_vstop_liveness_check.py`, `test_vstop_outcome_replay.py`,
    `test_vstop_outcome_validate.py`, `test_adv_label_common.py`, `test_adv_label_collect.py`, `test_adv_label_probe.py`,
    `test_train_adv_policy.py`, `test_adv_label_screen.py`, `test_stop_label_common.py`, `test_stop_label_probe.py`,
    `test_train_stop_policy.py`, `test_stop_label_screen.py`, `test_decision_audit_common.py`,
    `test_decision_profile_collect.py`, `test_decision_value_audit.py`, `test_hand_mask.py`, `test_pack_merge.py`,
    `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`,
    `test_distill.py`, `test_train_value.py`, `test_comparable.py`, plus the 3 new cue-twin suites. All pass; new tests
    use pure functions/synthetic fixtures or a cleaned temp dir under approved C: temp; never write frozen coplan
    dirs; no `--gate-off`/`--extra-mask` anywhere in this round.

### 3.3 Stage 2 - cheap discriminating offline pilot (2:30-3:30; no cell/generation; one process at a time)

1. **Train the locked candidate** (out/log absent immediately before; trainer itself refuses existing out; time-box
   40 min; no tuning):
```
py -3 ml/train_value.py --packed C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --out C:/ares/runs/coplan26/v_cue_twin --names D:/ares/tmp/names_2026-12a.json --init-from C:/ares/bundles/zero_world/models/value_3 --cue-twins --cue-twin-weight 50.0 --target margin --target-clip 3.0 --margin-scale 20.0 --hidden 512,256 --scale max99 --clip 40 --epochs 1 --batch 4096 --lr 3e-4 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --drop-prefix cards:in_my_hand_ --device auto > C:/ares/tmp/coplan26/train_cue_twin_run.log 2>&1
```
   Capture/log stdout/stderr; require exit0, exact `rows_train=3548053`, `rows_val=394870`, `games=54000`,
   `dropped_columns=268`, `masked_gain=0.0`, `token_twins=0`, `cue_twins` object exact clip-aware schema/counts/
   fractions, `target=margin`, `config` supplied values exact (`target_clip=3.0`, `margin_scale=20.0`,
   `val_fraction=0.1`, `drop_prefix=cards:in_my_hand_`, hand flags false, `cue_twins=true`, `cue_twin_weight=50.0`,
   optimizer adam/momentum .9, hidden/scale/clip/epochs/lr/batch/seed/wd exact), `init_from.path` exact parent value_3
   path and `init_from.weights_sha256` parent value_3 hash, candidate `weightsSha256` != parent hash AND differs from
   all five known zero_world weightsSha, `export_check<=5e-3`, `val_r2>0`, no NaN, `model.json` metadata exact,
   `history[0].twin_loss` finite >=0. If training crashes/mismatches -> VOID; if output was partially created, move
   only the newly created `C:/ares/runs/coplan26/v_cue_twin` to a fresh
   `C:/ares/tmp/coplan26/v_cue_twin_partial_attempt<N>` per §3.2a, never reuse silently, rerun identical config once
   inside box; no changed hyperparameters/seeds; persistent failure hand off OPEN.
2. **Run the locked held-out pilot screen** (out/log/meta absent; time-box 20 min; exit0 GO / exit3 FILTER_REJECT /
   exit1 VOID):
```
py -3 ml/cue_twin_screen.py --candidate C:/ares/runs/coplan26/v_cue_twin --parent-models C:/ares/bundles/zero_world/models --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --names D:/ares/tmp/names_2026-12a.json --rows-per-type 400 --seed 46110 --boot-seed 46120 --out C:/ares/tmp/coplan26/cue_twin_pilot.json
```
   Require valid report; record verdict, all `S_*` conditions/values, cue derivative means/CIs for parent/candidate
   member and trios, expected clipped-target derivative per pack, fit R2/AUC/delta/CI, A2 firing sets, fit-scope
   disclosure, liveness/sampling counts/per-type heldout counts, hashes. **If FILTER_REJECT (exit3): STOP the pipeline
   here** - no bundle, no gate, no cell; archive artifacts, record exact failed condition ids, hand to §6 (never
   "closed, therefore done"; do not retrain with another lr/weight/seed in this round). **If VOID (exit1):** fix/rerun
   identical config inside the box; if persistent hand to critic as OPEN (implementation). **If GO (exit0):** proceed
   to Stage 3.

### 3.4 Stage 3 - bundle, brick gate, RANDOM sanity, 4 k pooled swap cell (3:30-4:45; one cell at a time; no training/generation during cell)

1. **Build the bundle** from the single pinned tmp script `C:/ares/tmp/coplan26/build_bundle.py` (§3.2d; requires
   screen verdict GO, refuses existing bundle, never deletes pre-existing bundle, verifies candidate value_3 tree/hash
   equals run dir, asserts zero_world untouched pre/post):
```
py -3 C:/ares/tmp/coplan26/build_bundle.py > C:/ares/tmp/coplan26/build_bundle.log 2>&1
```
   Require exit0, `bundle_build.json` written, all assertions of §3.2d passed (exact 16 flags, only value_3 tree changed,
   policy 14 heads, lineage cycle 9, zero_world untouched). If build fails -> VOID, no cell; archive only a newly
   created partial bundle under `C:/ares/tmp/coplan26/` (never delete pre-existing).
2. **Brick gate** (locked command; no `--gate-off`, no `--extra-mask`; time-box 5 min):
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_cue_twin --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models > C:/ares/tmp/coplan26/brick_gate_cue_twin.log 2>&1
```
   Require exit0 and `COMPARABLE`; log checks: `value(corpora) 3 distinct`, `lineage cycle 9 laps == 9`,
   `value[3] masked 268`, `value[3] games 54000 >= 18000`, `value[1/2/3] own-rows R2 > 0`, policy 14 heads, phase/mulligan
   shape rows pass, no `DECLARED extra mask`, no `GATE OFF`. `served_net1282` and champion models are **gate/ruler only**
   here, never teacher/corpus; cell lines are diagnostics in lineage mode, our held-out screen already enforced quality.
   If not COMPARABLE -> stop, no cell; fix build/instrument bug only if our script fault (same candidate), never bypass.
3. **Behavioral sanity vs RANDOM** (METHOD 15; sequential before the cell, no cell concurrent; time-box 5 min total).
   **Ops:** `bundle_vs_network.py` overwrites an existing `--out` and writes no separate log file, so before each command
   assert externally that `--out` and its redirected run-log do NOT exist (record in run log/preflight); if any exists,
   stop without overwriting; use distinct pinned seeds base **46130**, candidate **46131** (fresh). Run:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --opponent RANDOM --games 200 --concurrency 12 --seed 46130 --out C:/ares/tmp/coplan26/zero_world_random_base.json > C:/ares/tmp/coplan26/zero_world_random_base_run.log 2>&1
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_cue_twin --opponent RANDOM --games 200 --concurrency 12 --seed 46131 --out C:/ares/tmp/coplan26/cue_twin_random.json > C:/ares/tmp/coplan26/cue_twin_random_run.log 2>&1
```
   Require both exit0, `failedGames=0`, `[NET] net counts [3]` (candidate log check), candidate `aScore >= base aScore -
   0.05` and candidate `aScore >= 0.95`; seeds 46130/46131 recorded. If ALERT/abnormal/pre-existing out stop and inspect
   (a broken step is a bug, not a rollback).
4. **One 4 k pooled A/B swap cell vs `zero_world`** (seed 45103 fresh; out absent; `--games 2000` per direction =
   4 000 pooled; time-box 60 min, no other cell/training/generation concurrent; pre-existence check out/log absent):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_twin:zero_world --swap --games 2000 --concurrency 12 --seed 45103 --members zero_world_cue_twin=C:/ares/bundles/zero_world_cue_twin/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan26/cue_twin_cell_4k > C:/ares/tmp/coplan26/cue_twin_cell_4k.log 2>&1
```
   No `--gate-off`, no `--extra-mask`, no `--force`. Require: both direction JSONs exist with `games=2000`,
   `failedGames=0`, swap guard direction gap `<= 5.0` pts (league_run check), cell logs record candidate/opponent gate
   COMPARABLE on `served_net1282`, effective properties include all 16 flags (junkMargin 117 inherited) on both seats,
   net counts `[3]` expected `[3,3]`, `members-zero_world_cue_twin-vs-zero_world.json` candidate value string contains
   `C:/ares/bundles/zero_world_cue_twin/models/value_1,value_2,value_3` and candidate weights sha matches; record
   direction scores, pooled, CI, failed counts, elapsed. Define candidate pooled score `p = 0.5*(aScore_forward + (1 -
   aScore_reverse))` over both directions (draws half wins; matches `league_run.check_swap_pair`), 95 % CI normal
   `p ± 1.96*sqrt(p*(1-p)/4000)` (report direction 95 % CIs too). **Locked readout:** **PASS** iff `p >= 0.520` AND
   pooled 95 % CI low `> 0.500` AND guard/liveness pass; **NULL** iff `p < 0.515`; otherwise (`0.515 <= p < 0.520`, or
   `p >= 0.520` but CI low <= 0.500) **INCONCLUSIVE_NO_ACCEPT** (no confirm, no anchors; archive and hand to §6). On
   PASS only, proceed to Stage 4; on NULL/INCONCLUSIVE stop (no confirm seed, no anchors); if swap guard/direction gap/
   failedGames fails -> cell not valid evidence: inspect/VOID, do not silently rerun with a different seed.

### 3.5 Stage 4 - conditional confirm + anchors ONLY after PASS (4:45-6:00; may hand off if box ends)

- Confirm cell fresh seed 45104 (same design/out absent; pre-existence check; time-box 30 min):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_twin:zero_world --swap --games 2000 --concurrency 12 --seed 45104 --members zero_world_cue_twin=C:/ares/bundles/zero_world_cue_twin/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan26/cue_twin_confirm_4k > C:/ares/tmp/coplan26/cue_twin_confirm_4k.log 2>&1
```
  Require same PASS readout (`p >= 0.520` and CI low > 0.500, guard/liveness); if confirm NULL/INCONCLUSIVE -> do not
  promote, record; no third cell.
- Anchors (report level only, never redefine acceptance; `served_net1282`/champion models/opponent are rulers only;
  pre-existence check each out/log absent):
  - NETWORK anchor 4 000 games seed 45105 (time-box 15 min):
    `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_cue_twin --games 4000 --concurrency 12 --seed 45105 --out C:/ares/tmp/coplan26/cue_twin_anchor_network.json > C:/ares/tmp/coplan26/cue_twin_anchor_network_run.log 2>&1`
  - Champion-bricks anchor vs `C:/ares/bundles/champion_nosell_l5/models` (`zero_world` baseline 43.24 % at 4 000/dir,
    L765), seed 45106, report-only. The command below is 2 000 games/direction (not L765's 4 000/direction); run
    4 000/direction only if time remains in the box, and always record actual games honestly:
    `py -3 ml/league_run.py --axis bundle --pairs zero_world_cue_twin:champion_nosell_l5 --swap --games 2000 --concurrency 12 --seed 45106 --members zero_world_cue_twin=C:/ares/bundles/zero_world_cue_twin/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan26/cue_twin_anchor_champion_bricks > C:/ares/tmp/coplan26/cue_twin_anchor_champion_bricks.log 2>&1`
    If box ends, hand off command/artifacts; do not skip tests or rush.
- If confirm PASS: freeze candidate bundle as evidence (already frozen path; do not deploy/push main/change served
  bundle); record confirm + anchors; next fresh co-planner builds on new best and continues RULE ZERO. If not: record
  the measurement, keep candidate/artifacts as evidence, no promotion.

---

## 4. Stage table, time box, disk/retention, no-silent-no-op, what NOT to do

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (187.2 GiB); absent targets; zero_world 16 flags/hashes tree+weights; run provenance mapping value_1/2/3; pack kept/heldout counts 262427/132443/394870 = parent rows_val; per-type heldout counts; saturated fractions 7.89%/20.19%; names/scales; champion_nosell_l5/served_net1282 read-only presence; plan_start/preflight.json | existing Java/Python suites not touching frozen dirs pass; `mvn compile` exit0; assertions fail loud; no JVM running |
| 1 instruments+tests | 0:15-2:30 | `ml/train_value.py` `--cue-twins`/`--cue-twin-weight` + clip-aware `fit_value` twin objective + wired TARGET_CLIP + config/cue_twins schema + full refusal matrix/partial lifecycle; `ml/cue_twin_common.py`; `ml/cue_twin_screen.py`; 3 new test suites; `C:/ares/tmp/coplan26/build_bundle.py` template | refusal matrix before out creation/out stays absent; exact clip-aware deltas m=±59/60/61; twin loss/gradient/val-excludes-twin; legacy bit-identical + TARGET_CLIP default bit-identical; init-from corruption refusal; no-torch analyzer; heldout mask exact vs train_phase incl high-bit; sampled heldout only; exact bootstraps incl insufficient no-draw/R2 stats/pooled CIs; A2 mapping; exact S_ ids/VOID vs FILTER_REJECT/precedence/exit codes; atomic/sentinel/prefix guards; keep stop-gate/profile/VSTOP/Vgap/replay/comparable/train_value tests green; no frozen-dir test writes |
| 2 pilot | 2:30-3:30 | train command -> `C:/ares/runs/coplan26/v_cue_twin`, log `train_cue_twin_run.log`; screen command -> `C:/ares/tmp/coplan26/cue_twin_pilot.json` (+.log/.meta) | training exit0/metrics exact/weight differs all known/export ok; partial output never reused (archive to coplan26); screen exit0 GO or exit3 FILTER_REJECT or exit1 VOID; FILTER_REJECT stops all later stages; no hyperparameter/seed retuning |
| 3 bundle/gate/cell | 3:30-4:45 | `C:/ares/tmp/coplan26/build_bundle.py` -> `C:/ares/bundles/zero_world_cue_twin` + `bundle_build.json`; brick_gate log; RANDOM base/candidate JSONs/logs seeds 46130/46131 with external out refusal; 4k swap cell `cue_twin_cell_4k` (+log) | build requires screen GO/refuses existing/never deletes/zero_world pre-post untouched/candidate tree==run dir; brick gate exit0 COMPARABLE, no gate-off/extra-mask; RANDOM sanity candidate >= base-0.05 & >=0.95, failed0, nets [3]; cell failed0/guard<=5/gates/nets; PASS>=52.0 & CI low>50.0; NULL<51.5; else INCONCLUSIVE_NO_ACCEPT; one cell at a time; no training/generation during cell |
| 4 confirm/anchors | 4:45-6:00 (conditional) | only after PASS: confirm seed45104 `cue_twin_confirm_4k`; NETWORK anchor seed45105; champion-bricks anchor seed45106 (2000/direction; 4000 only if time permits) | same PASS bars for confirm; anchors report-only not acceptance; if box ends freeze artifacts and hand off commands; no deploy/push/main/served edit |
| handoff/ledger | end | archive `coplan26` artifacts; main agent later appends ledger row + updates WHAT_IS_TRUE one line in same change | verdict + exact bars/values/commands/hashes; every outcome names next attempt; never endpoint |

**Disk/retention:** new writes under C: only: `C:/ares/runs/coplan26/v_cue_twin` (~6.5 MB), bundle copy (~? <50 MB),
`C:/ares/tmp/coplan26` reports/logs/meta/cell JSONs/archived partial attempts (<100 MB); total < ~170 MB; free C:
stays ~187 GiB (keep >180 GiB); no new pack/raw/merge/mix; never delete models/bundles/live packs; frozen coplan21-25
read-only; D: names file read-only; if any space refusal run `py -3 ml/disk_audit.py` first and follow audit classes
(no model/bundle deletion, no D: writes, no shrinking the experiment). No pack/merge/mix/delete tools are called.

**No-silent-no-op table:** trainer validates *all* cue-twin flags/columns/drop/init-from/existing-out before output
dir; every conflicting flag refuses (incl. `--train-columns`, hand-drop flags, non-3.0 target-clip, wrong packed/names/
init-from); clip-aware per-row twin targets; val loss real rows only; config/cue_twins exact schema; partial new output
never silently reused; screen requires exact locked args/paths/hashes/parent tree hashes/candidate-distinct-all-known/
schema/liveness/sampling counts/heldout proof; screen refuses existing out/log/meta before writing; no torch import; all
S_/V_ conditions exact; GO/FILTER_REJECT/VOID exit codes 0/3/1; build bundle requires screen GO/refuses existing/never
deletes/assertions; brick gate no bypass flags; RANDOM sanity pre-existence checks + pinned seeds + ALERT stops; cell
readout computed from both direction files with guard/gates/net counts; any flag that could do nothing fails loud
(METHOD 4).

**What NOT to do:** no code edits by co-planner; no V-gap STOP/KD repair; no audit-only round; no champion/NETWORK/
served data or models as teacher/corpus (only `served_net1282` and champion models as gate/ruler in `brick_gate`/anchors
after the offline screen, never in training/pilot evaluation; `C:/ares/pack/cycle8` and `world_ps0` are the only pack
inputs to training/screen); no external opponent corpus; no new flag/hand-written rule in deployed player; no Java/
layout/model-format/engine change; no training/generation during a cell; no `--gate-off`/`--extra-mask`; no post-hoc
tuning of lr/weight/seed/rows/sample/bars; no retry after FILTER_REJECT with changed config in this round; no edits to
zero_world/zero_world_vstop/frozen coplan21-25; no delete models/bundles/packs; no D: writes; no push main/served edits;
no reverting pre-existing dirty items; no closure as endpoint.

---

## 5. What each verdict licenses, what it closes (METHOD 12)

- **`CUE_TWIN_FILTER_REJECT` (exit3):** this locked clip-aware paired-twin consistency fine-tune of `value_3` failed its
  pre-registered held-out substantive bars (including candidate-predictions-differ/trio-shift/repair/non-degradation/A2;
  or was not distinct from parent in predictions). It is a finding about **this objective/hyperparameter configuration on
  these zero-lineage packs**, not about the possibility of a stronger player or the whole family (METHOD 12/14). No
  bundle/gate/cell was run. Archive the exact candidate/model/artifacts and report which `S_*` id failed; hand to §6
  attempts; do not tune lr/weight/seed in the same round; no "closed, therefore done".
- **`CUE_TWIN_GO` + brick-gate fail/VOID:** offline repair generalized on held-out games but the candidate cannot enter a
  cell until the brick gate is COMPARABLE; fix only instrument/build bugs (same candidate), never bypass `--gate-off`/
  `--extra-mask`; if candidate provenance/shape itself fails, stop and hand off.
- **`CUE_TWIN_GO` + cell NULL (<51.5 %) or INCONCLUSIVE (51.5-52.0 / CI low <=50):** the one-member cue-repair mechanism
  was executable and passed its offline screen and gate but did not clear the 4 k strength bar; record as a measured
  null/inconclusive for **this one-member objective**, keep candidate/cell artifacts frozen as evidence, no confirm/anchors
  (no single-seed accept), hand to §6 (trio-wide twin repair first if member repair worked, plus type-focused and
  constraint-change options). Not closure of value/cue repair or the zero lineage.
- **`CUE_TWIN_GO` + cell PASS (>=52.0 %, CI low >50.0, guard/liveness pass):** licenses conditional confirm seed 45104
  and anchors; if confirm PASS freeze candidate as evidence and report level, no deploy/push/main/served edits; next
  fresh co-planner builds on new best and continues the search. A confirm null after a 4 k PASS is recorded honestly; no
  third cell in this round.
- **`VOID` (exit1):** schema/hash/model-metadata/names/pack/heldout/sample/sampling-count/finite-input/internal-
  consistency/training-metric/output/liveness-instrument guard or process failure: fix/rerun identical config inside the
  box; if persistent hand to critic as OPEN (implementation); no valid report written on VOID, sentinel preserved.
- **Stage 0/1 failures:** pre-use gate or compile/test failure stops before training; hand off rather than compress tests
  or skip suites.

---

## 6. RULE ZERO handover (ranked concrete next strength attempts; never "closed, therefore done")

1. **If pilot FILTER_REJECT (twin objective fails to repair/keep fit or is not distinct from parent):** next attempts,
   each with its own cheap pre-screen first:
   (a) **Residual-target/remaining-margin model with exact score-difference addition at inference** (alternative 3):
   train V_res(s)=final_margin-(ownVP-oppVP) without score columns and add current ownVP-oppVP at inference; derivative
   ±1 by construction for an unclipped objective; requires new pure-Java inference/model-kind support, export/tests,
   gate/cell; cost ~1 day+; prior moderate for semantics, low-moderate for play.
   (b) **Trio-wide paired score-twin repair** (alternative 2) if single-member repair's derivative moved but another bar
   narrowly failed; if derivative did not move at all, fix objective variants as a new signed plan, not seed fishing; if
   repair GO and cell NULL, trio-wide is the direct next test (ensemble derivative ~0.9/0.8 vs ~0.5).
   (c) **Type-focused live decision pilot** (alternative 4): `SELL_CARDS_LAST_ROUND` then `DRAFT_CARDS` /
   `PERFORM_BLUE_ACTION`; needs a cheap low-noise teacher-quality/outcome pre-screen (no repeat of noisy terminal paired
   labels L794/L795 or refuted V-gap teacher L797), new harness captured only through chosen menu paths, pre-registered
   quality bars before training, gate/liveness/4 k cell.
   (d) **Blue STOP outcome validation** (`PERFORM_BLUE_ACTION` STOP65535) with free-action eligibility exclusion and a
   new reliability screen; prior low-moderate.
   (e) **Explicit owner constraint-change proposal** with cost/sign if in-constraint levers remain weak: self-play-only
   stands; options include a much larger counterfactual-teacher compute budget (e.g., K~200 per state, days at measured
   arithmetic L615/L584) or a new data source/layout/experiment requiring owner sign; never an endpoint.
2. **If pilot GO but cell NULL/INCONCLUSIVE (one-member repair works offline, no play gain at 4 k):** hand to (b)
   trio-wide paired score-twin repair as the direct next test of the same measured mechanism on the ensemble; in
   parallel/after, type-focused `SELL_CARDS_LAST_ROUND`/`DRAFT_CARDS`/`PERFORM_BLUE_ACTION` teacher-quality pilot and
   residual-target alternative remain named; fresh corpus/architecture attempts only with a new mechanism and cheap
   offline pre-screen (own-play ladder saturated L747; worlds exhausted L758; policy listwise distill NO_GO L791;
   set/sequence/action-token/true-mask probes NO-GO L776/L781/L782/L787-L790; search teacher fixed point METHOD 17).
   Search-amplified teacher quality screen only if a live consumer is named first (non-STOP policy heads inert under
   `rankThis`; search flags closed); prior low without a named consumer.
3. **If cell PASS:** freeze candidate bundle as evidence, run confirm seed 45104 + anchors, record level; no deploy/push/
   main/served edits. Next fresh co-planner can build on new best (e.g., pick up the ensemble-derivative question /
   second member only if the mechanism shows real play gain, or move to the next highest-evidence lever), with the same
   cheap pilot -> gate -> cell discipline. Search continues (RULE ZERO).
4. **Never:** present FILTER_REJECT/NULL/VOID as an endpoint; run another audit-only round without a new mechanism/pilot;
   repeat same-data tweaks without a new mechanism and pre-registered affirmer; use champion/NETWORK/served data as
   teacher/corpus; bypass gates; edit served bundles/main; delete models/bundles; write D: for new work.

---

## The one number

**0 new games/packs, 0 Java/format changes, one locked clip-aware counterfactual score-twin consistency fine-tune of
one value member (`value_3`) with a locked held-out game-disjoint screen (400 rows/type × 10 cue types × 2 packs seed
46110, cue bootstrap seed 46120/B=4000 with insufficient cues skipped/no-draw, fit bootstrap seed 46121/B=4000 for
member and trio pooled CI) requiring own/opponent VP derivative in [0.75,1.25] / [-1.25,-0.75] with CI floors ±0.60
(against clipped-target expected averages ≈0.92 cycle8/≈0.80 world_ps0) and non-degraded held-out R2/AUC on both packs
(10 cue types only, 4 000 rows/pack/8 000 pooled), before any bundle, brick gate (`C:/ares/tmp/coplan26/build_bundle.py`
only, `--lineage-cycle 9 --champion 2026-12-12_ach1282/models`, no `--gate-off`/`--extra-mask`), RANDOM sanity
(seeds 46130/46131, external out refusal), and ONE 4 k pooled A/B-swap cell vs `zero_world` (seed 45103; PASS >=52.0 %
and CI low >50.0 %, NULL <51.5 %, else inconclusive; confirm seed 45104 + report-only anchors 45105/45106 only on
PASS)** — self-play only, C: only, pure-Java inference unchanged, no silent no-op, no closure as endpoint.
