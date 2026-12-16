# Review 48 - 17/12, round 17: the co-planner's plan (`docs/COPLAN_round17.md`)

Adversarial critic (METHOD 27/28), round 17. Read in full: `docs/COPLAN_round17.md`; `docs/LEDGER.md` L761-L788; my
review 47; `docs/PLAN_ZERO.md`, `docs/NOW.md`; and the code/instruments/artefacts the plan cites (read-only):
`ml/train_value.py` (`--drop-hand-identity`, `--drop-hand-all`, `hand_mask_columns`,
`verify_hand_identity_duplicates`, `mask_features`, per-column export invariance), `ml/pack_merge.py`,
`ml/brick_gate.py`, `ml/comparable.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`, `ml/make_bundle.py`,
`ml/distill.py`, `ml/tests/test_hand_mask.py`, `ml/tests/test_pack_merge.py`, `C:/ares/pack/{world_ps0,cycle8}` manifests,
labels, recipes and sizes, `C:/ares/runs/{zero_cycle8/v_c8,zero_cycle7/v_c7,zero_world/v_world,zero_world/phase,
zero_world_handmask/v_c8_hm,zero_world_phasemask/phase_w8_hm}`, `C:/ares/bundles/zero_world/RUN.json`,
`C:/ares/bundles/champion_nosell_l5/RUN.json`, `C:/ares/tmp/coplan15/hand_mask_probe.json`,
`C:/ares/tmp/coplan16` artefacts, and `C:/ares/spl/junk_treat/RANKING.000001.jsonl`. No code, plan, ledger, cell,
generation or training was started. `C:/ares/pack/world_c8`, `C:/ares/runs/zero_world_handall`,
`C:/ares/bundles/zero_world_handall`, `C:/ares/runs/zero_world_worldmask`, `C:/ares/bundles/zero_world_worldmask`,
`C:/ares/tmp/coplan17` are absent; the round-15/16 artefacts (`zero_world_handmask`, `zero_world_phasemask`,
`phase_w8_hm`, `v_c8_hm`, `C:/ares/tmp/coplan16`) exist; C: has **187.56 GiB** free; `ml/distill.py` exists.

**VERDICT: SIGNED WITH CHANGES.** The plan is a clean, cheap closing pair for the two remaining deployable true-mask
variants, the primary `M_truehand` (`--drop-hand-all`, 556 columns) is pre-registered with exact recipe/metrics/gate/cell
bars, the optional `v_world_hm` (`--drop-hand-identity`, 536) is honestly priced and separately pre-registered, and the
data/count/recipe/probe claims are verified. **Required corrections are small but concrete: the Stage 4 label path
`world_c8/types/*.lab.npz` is wrong (pack labels are at `world_c8/<TYPE>.lab.npz`); the Stage 6 anchors use an
unresolved `<winner>` placeholder and the NETWORK script does not persist a full JVM log, so the exact final commands and
log capture must be written; the conditional Stage 4 trigger needs an explicit clock origin/state (including after a
Stage 3 band repeat); and the Stage 3/4 bundle/run output refusal and Stage 4 `pack_merge` overwrite-free guard should be
listed as executable pre-checks. The handover §7 claims about `ml/distill.py` (read_rankings header crash, silent
`shutil.rmtree`, copied `MODEL_INFO.json` provenance) were verified.** Fix the changes below and implement.

---

## A. Verified counts, recipes, probe numbers and assets

| claim | verified result |
|---|---|
| `cycle8` | 14 types, `obsSize` 1282, `observationHash bb5a02d3f816b7bb`, rows **2 825 738**, 36 000 games; all-type kept **2 619 207**; game-hash split **train 2 356 780 / val 262 427** (3 600 val games) |
| `v_c8` baseline | `data=C:/ares/pack/cycle8`, games 36 000, rows 2 356 780/262 427, dropped 268, best_epoch 1, val R2 **0.6341**, AUC **0.9225**, weights sha `18b3bf4bbf7e...` |
| `v_c8_hm` round 15 | `data=cycle8`, games 36 000, rows 2 356 780/262 427, dropped **536**, best_epoch 1, val R2 **0.6308**, AUC **0.9218**, sha `39ece5e97c74...` |
| `world_ps0` | 14 types, 1282, same hash `bb5a...`, rows **1 422 675**, 18 000 games; all-type kept **1 323 716**; file count **74**; total bytes **7 389 886 256** |
| `cycle8` pack bytes/files | **74** files; total bytes **14 464 805 919**; combined input bytes **21 854 692 175 = 20.35 GiB**; `world_ps0` + `cycle8` all-type kept **1 323 716 + 2 619 207 = 3 942 923** |
| `PICK_PHASE` reconstruction sanity | world_ps0 raw 144 000 / kept 132 861; cycle8 raw 288 000 / kept 264 181; combined raw 432 000 / kept 397 042 / 54 000 games; game overlap 0; split 357 280 train / 39 762 val / 5 401 val games |
| `v_world` baseline | `data=C:/ares/pack/world_c8`, games 54 000, rows **3 548 053 / 394 870**, dropped 268, best_epoch 1, val R2 **0.588**, AUC **0.9274**, sha `7fe7c2439734...`; config epochs 4, batch 4096, lr 1e-3, wd 1e-3, seed 1, rows_per_game 0, scale max99, clip 40 |
| `phase` baseline | `data=C:/ares/pack/world_c8`, games 54 000, rows 357 280/39 762, dropped 268, best_epoch 6, R2 0.5309, AUC 0.9105, sha `06e9bd82addb...`; round-16 masked `phase_w8_hm` exists, 536 dropped, R2 0.512/AUC 0.908, best_epoch 4, sha `b3b5ceb3c54f...` |
| probe `M_truehand` | 726 columns, **503 809** params, final-epoch probe; seed 35001 R2 **0.6468118** / AUC **0.9053174**, gain R2 -0.026734 [-0.031886,-0.022889], AUC -0.004772 [-0.006997,-0.002631]; seed 35002 R2 **0.6663551** / AUC **0.9078079**, gain R2 -0.006077 [-0.009595,-0.002102], AUC -0.000086 [-0.002197,+0.002255] — matches the plan (`M_visible` values .67355/.67243, .91009/.90789 also match) |
| `pack_merge.py` current state | fixed in round 16: default **refuses existing output** (`merge(..., overwrite=False)`), supports explicit `--overwrite`; checks `obsSize`, `observationHash` and `observationLayout` equality across inputs; refuses disk unless `needed*1.1 <= free`; writes manifest `source` list, `merged=true`, rows/types/hash/recipe, no top-level `kept`/`games` fields; inputs untouched |
| `train_value.py` current state | `--drop-hand-all` requires packed+names, calls `hand_mask_columns(include_summary=True)` (checks 536+20=**556**), calls `verify_hand_identity_duplicates` on raw packed rows before `load_packed` zeroing, records `dropped_columns=556`, `drop_hand_identity=true`, `drop_hand_all=true`, per-column `masked_gain`, exports width 1282/[512,256]/791045 via `mask_features` (`w1=0`, `mean=0`, `std=1`); `--drop-hand-identity` analogous 536; `--stream`/raw refused |
| `--extra-mask`/`brick_gate`/`league_run` state | round-15/16 code threads `allow_extra_mask` through `brick_gate.gate/_gate/gate_pieces`, `brick_gate.py --extra-mask`, `league_run.py --extra-mask` (both bundle/value branches), prints `[GATE] DECLARED extra mask ablation...`, accepts only dropped >268 without bypassing other gates; `comparable.check` phase/value masks allow extra >268 |
| live state | `C:/ares/pack/world_c8` absent; `C:/ares/pack/cycle7` absent; all round-15/16 outputs exist; `C:/ares/tmp/coplan16/gate_quality_check.txt` says `phase(rows) AUC 0.8919 >= 0.8818 PASS; gate exit 0; declared extra mask present`; probe JSON verdict GO, `M_truehand` params 503 809 |

The plan's numbers, recipe flags, `v_c8`/`v_world`/`phase` baselines, probe arm numbers, mask-column geometry
(421..688 V2, 729..996 appended, 1236..1255 summary = 556), pack bytes/file counts, and `distill.py` observations are
verified. The plan correctly distinguishes the probe's sliced 726-column/final-epoch `M_truehand` from the deployed
`train_value.py` 1282-wide pool-zeroed/best-validation-epoch `v_c8_hall` (which records its own `best_epoch/val_r2/auc`);
the offline probe remains diagnostic, not a play gate (L524/L668). One scope caveat: `--drop-hand-all` masks all **288
`hand:` fields** (268 V2 + 20 summary), so it makes own-vs-public equal on those hand fields; it does **not** mask the 4
`plan:my_code_bit_*` columns (1256..1259) that `buildPublic` also zeroes. Say "all 288 hand fields", not "all private
fields", unless plan bits are zero in `cycle8` (verify/report); this does not invalidate the primary.

---

## B. Primary `M_truehand` (`v_c8_hall`) and conditional Stage 4 (`v_world_hm`)

- **Stage 1 `v_c8_hall` command is exact and supported:** `--packed cycle8 --names ... --drop-hand-all --target margin
  --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3
  --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1`. Expected metrics are exactly the verified
  `cycle8` counts (`games=36000`, `rows_train=2356780`, `rows_val=262427`, `dropped_columns=556`,
  `drop_hand_identity=true`, `drop_hand_all=true`, finite `best_epoch/val_r2/auc`); weights hash must differ from
  `v_c8`/`v_c8_hm`/trio; export width 1282/[512,256]/791045; `w1` zero on 421..688, 729..996, 1236..1255, `mean=0`,
  `std=1`, per-column invariance (`masked_gain <=1e-6`, expected 0). Add the explicit pre-launch check that the output
  run directory is absent (the plan says this correctly; make it executable because `train_value.py` `os.makedirs
  (exist_ok=True)` still overwrites if launched against an existing dir), and create `C:/ares/tmp/coplan17` after
  confirming it is absent so redirection to `train_handall.log` succeeds. Failure classes (`nonfinite`, wrong counts,
  missing `drop_hand_all` metrics, wrong export width/mask, collision) are VOID, not NULL; genuine `val_r2 <= 0` is a
  scientific STOP/NO-GO without cell as pre-registered.
- **Bundle `zero_world_handall` checks:** fresh copy, replace only `models/value_2` six files, assert exactly those six
  files/no stale, update all four model-path flags to the new bundle's own paths, `built_from.value[1]` -> new run,
  preserve `built_from.policy/value[0]/value[2]/phase/mulligan`, `flags_from`, `commit`, lineage cycle 9 note; assert
  non-model flags equal, unchanged tree hashes (policy/value_1/value_3/phase/mulligan/other files) equal, new value_2
  hash differs from all trio, corpora cycle7/cycle8/world_c8 distinct, games 36k/36k/54k; refuse existing bundle output.
  Gate command `brick_gate.py ... --common-pack served_net1282 --lineage-cycle 9 --champion
  2026-12-12_ach1282/models --extra-mask` is supported by current code; require exit 0, declared extra-mask line,
  COMPARABLE, value[2] masked 556 accepted only with flag, shape rows/volume/own-rows R2>0 sanity pass, diagnostics
  recorded; no `--gate-off`. Correct the plan's Stage 4 label-path typo as noted in D.
- **Cell:** `league_run.py --axis bundle --pairs zero_world_handall:zero_world --swap --games 2000 --concurrency 12
  --seed 33101 --extra-mask --members ... --out C:/ares/tmp/coplan17/handall_cell` is supported, fresh out dir, one
  cell at a time, ~25 min; require both gates comparable + declared line, `[LEAGUE] net counts [3,3]`,
  `failedGames=0`, swap guard both directions/pooled/gap<=5, sidecars; PASS >=52.0 & CI low>50.0, NULL <51.5, band
  51.5-52.0 repeat seed33102 combined 8k >=52.0 & CI low>50.0; PASS -> fresh confirm seed33110 then anchors; no
  `--gate-off`. Good.
- **Conditional Stage 4 `v_world_hm`:** only if Stage 3 final verdict NULL/band fail and elapsed <=2:00; same sitting,
  separate pre-registered bars/no combined test. `pack_merge.py` now refuses an existing `world_c8` unless
  `--overwrite` (plan command omits it, correct); require absent target, input snapshot (74 files each, bytes
  7 389 886 256 / 14 464 805 919, manifest hashes), matching `obsSize=1282`, `observationHash=bb5a...` and identical
  `observationLayout`; output manifest checked for `merged=true`, both absolute `source` paths, rows **4 248 413**, 14
  types, `PICK_PHASE.rows=432000`; **manifest has no `kept`/`games` fields — read the root label files
  `C:/ares/pack/world_c8/<TYPE>.lab.npz` (e.g. `PICK_PHASE.lab.npz`, or all 14 type `.lab.npz`), not
  `world_c8/types/*.lab.npz`, which does not exist**; verify all-type kept 3 942 923 and PICK 397 042/54 000/val 5 401
  sanity; input packs bytes/manifests untouched; archive manifest, train `v_world_hm` with `--packed world_c8
  --drop-hand-identity` and the locked 4-epoch `v_world` recipe (verified config matches: batch4096/lr1e-3/wd1e-3/
  seed1/rows0/max99/clip40), require `data=world_c8`, `games=54000`, `rows_train=3548053`, `rows_val=394870`,
  `dropped_columns=536`, `drop_hand_identity=true`, `drop_hand_all=false`, finite `val_r2>0`, 1282/[512,256]/791045,
  `w1` zero on 536, `mean=0`, `std=1`, invariance, distinct hash; output dir absent pre-check; delete **only** exact
  temp `C:/ares/pack/world_c8` after export checks/archive; bundle `zero_world_worldmask` value_3 only with all
  flag/hash/corpus/lineage assertions; gate `--extra-mask` (value[3] masked 536 accepted) and cell seed33103/out
  `worldmask_cell`; same bars (band seed33104, confirm seed33120). All sound.
- **Clock/time-box:** define "elapsed <=2:00" explicitly from the plan's Stage 0 start (e.g., record a start timestamp
  in `C:/ares/tmp/coplan17/`), and state the handling after a Stage 3 band repeat: if the repeat/verdict pushes elapsed
  past 2:00, stop cleanly and leave Stage 4 as the first named next attempt; do not silently skip/alter bars or start a
  conditional cell past the box. The total ~45-60 + 40-60 min is consistent with the 2-4 h budget if checked.
- **Peak disk estimate:** actual temp mix is ~20.35 GiB (values 7 389 886 256 + 14 464 805 919 bytes); `pack_merge`'s
  guard needs `~22.4 GiB`; free ~187.56 -> ~167.2 GiB after output, not ~165.7 GiB (a conservative estimate, no
  blocker). Keep the guard and record actual free before/after.

---

## C. Anchors, handover and plan-level checks

- **Anchors (only after fresh-seed confirm PASS):** the NETWORK command shape is right (`ml/bundle_vs_network.py
  --bundle C:/ares/bundles/<winner> --games 4000 --seed 18101 --out C:/ares/tmp/coplan17/net_<winner>.json`); resolve
  `<winner>` explicitly to `zero_world_handall` (primary PASS) or `zero_world_worldmask` (Stage 4 PASS) and capture the
  JVM stdout to a saved log because `bundle_vs_network.py` itself only prints RESULT/CRASH and net counts (no persisted
  full log). For the champion anchor: `league_run.run_cell` gates candidate `a` with `strict=True` and opponent `b`
  with `strict=False`; `strict=False` filters failures to only `value(corpora`/`value: cannot prove`, so the
  `champion_nosell_l5` opponent's missing `train_metrics.json` on value_2/3/phase is filtered; the forward anchor with
  candidate `--extra-mask` should gate on, and only the reverse direction (champion as candidate) needs the declared
  ruler-side `--gate-off` because the champion control cannot pass strict distinct-corpora provenance. Keep the plan's
  recording caveat if a forward opponent gate unexpectedly refuses (record and use declared L765 ruler-side `--gate-off`
  for that ruler anchor only; never on Stage 3/4/confirm), but write the concrete full commands with `--axis bundle`,
  `--members <winner>=.../models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models`, `--seed 0` unseeded,
  distinct `--out` dirs, and saved logs/JSONs; record 0 failed, forward/reverse/pooled/gap. `champion_nosell_l5` RUN
  search flags equal `zero_world` (verified), and the `2026-12-12_ach1282/models` path exists. No deploy/main/served edit.
- **`RULE ZERO` handover §7 is accurate and concrete:** the `distill.py` claims are verified read-only:
  `read_rankings` indexes `row["step"]` on every JSON line and will raise on the real breakdown header
  `{"game":..., "breakdown":...}` (first line of `C:/ares/spl/junk_treat/RANKING.000001.jsonl`); export does silent
  `shutil.rmtree(args.out)` if output exists; export copies the parent's `MODEL_INFO.json`/`DONE` unchanged (and
  `prev`/trainer/chain depth semantics need a declared fix before bundle gate). The handover order (fix instrument +
  pilot on fresh self-play RANKING corpus, then coherent all-member mask only with regenerated `cycle7`/fresh signed
  corpus, Stage 4b deferred, owner constraint explicit) is complete and ranked. `ml/distill.py` exists; no corpus is
  generated in this plan; no owner question needed.
- **Owner constraints/disk/retention:** self-play `cycle8`/`world_ps0` only; no generation/new corpus/pack; no
  champion/NETWORK data/teacher; fixed rulers only (`served_net1282`, `champion_nosell_l5`, `bundle_vs_network`);
  no hand-written rules; no Java/layout/model-format change; no deletion of models/bundles/input packs; temp mix
  created/deleted only on exact path after archive/checks; no D: writes; C: ~187.56 GiB; small outputs; one cell at a
  time; no JVM/GPU overlap. Good. No new instrument code is required for Stages 1-4; the `distill.py` fixes are future
  handover work, not part of this plan.
- **Loud checks/table additions:** add to the table/prechecks (1) exact root-level label paths
  `C:/ares/pack/world_c8/<TYPE>.lab.npz` (remove the nonexistent `types/` path); (2) explicit `train_value` output-dir
  absent guard before Stage 1/4 and bundle/output absent guards; (3) explicit `world_c8` absent + `pack_merge`
  no-`--overwrite` guard/test and input manifest hash/layout checks; (4) concrete `<winner>` mapping and full Stage 6
  commands/saved NETWORK stdout log; (5) Stage 4 elapsed-clock origin/handling after band repeat; (6) M_truehand scope
  note (masks all 288 hand fields, not the 4 plan bits unless zero/checked); (7) disk estimate correction
  (~20.35 GiB temp, ~22.4 GiB guard, peak free ~167 GiB). All other planned checks (names 1282/columns 536/556 suffix
  equality, tests `test_hand_mask.py`/`test_pack_merge.py`, metrics/export/invariance, gate/extra-mask/no-gate-off,
  cell logs/net counts/failed 0/swap gap, handover rank) are present.

---

## The one number

**556** — the primary `v_c8_hall` (`M_truehand`) mask: 268 V2 `hand:*_hand` (421..688) + 268 appended
`cards:in_my_hand_*` (729..996) + 20 summary (1236..1255), matching the probe's `M_truehand` arm (726 sliced columns,
503 809 params) as the deployed width-1282 pool-zeroed/exported 791 045-value member; the verified `cycle8` train/val
rows are **2 356 780 / 262 427** and `v_world`/`phase` reconstruction counts/bytes match (4 248 413 rows; all-type kept
3 942 923).

---

## What I sign, and what I refuse

**SIGNED:**

- the primary `M_truehand` full-hand-parity value_2 variant (`--drop-hand-all`, 556 columns) on existing `cycle8`,
  trained with the deployed 4-epoch recipe (best-validation epoch, 36 000 games, rows 2 356 780/262 427,
  `dropped_columns=556`, 1282-wide export 791 045, mask/invariance checks), bundle `zero_world_handall` replacing only
  value_2, gate with declared `--extra-mask`, one fresh-seed 4k one-brick swap cell seed 33101 with PASS >=52.0 & CI
  low>50.0 / NULL <51.5 / band seed33102 combined 8k, fresh confirm seed33110 and anchors if PASS;
- the conditional Stage 4 `v_world_hm` (`--drop-hand-identity`, 536) on reconstructed `world_c8` (`world_ps0`+`cycle8`,
  4 248 413 rows / all-type kept 3 942 923 / PICK 397 042 kept / 54 000 games), correct `v_world` recipe/config
  (4 epochs seed1), temp-mix guard/archive/delete, bundle `zero_world_worldmask` value_3, gate `--extra-mask`, cell
  seed33103 and same bars (band seed33104, confirm seed33120), separately pre-registered and timed;
- the verified counts/baselines (v_c8 .6341/.9225, v_world .588/.9274, phase .5309/.9105, cycle8/world_ps0 manifests,
  bytes/file counts, probe M_truehand numbers/params, `pack_merge` fixed refusal/hash/layout checks, current
  `train_value` `--drop-hand-all` and `--extra-mask` plumbing), owner constraints/disk/no-generation/self-play scope,
  exact anchors/no main/served edits, and the RULE ZERO handover including the verified `distill.py` prerequisites and
  coherent-all-member/Stage4b/owner-constraint alternatives.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (5):**

1. **Fix the Stage 4 label path:** packs store labels at `C:/ares/pack/world_c8/<TYPE>.lab.npz` (e.g.
   `PICK_PHASE.lab.npz`; all-type arrays), not `world_c8/types/*.lab.npz` (no `types/` directory). Read the root
   `<TYPE>.lab.npz` files to verify all-type kept 3 942 923 / PICK 397 042 / 54 000 games / split; the manifest has no
   kept/games fields. Keep the exact print/record of those checks and input-pack byte/manifest snapshots.
2. **Make output/overwrite guards executable:** assert `C:/ares/runs/zero_world_handall/v_c8_hall`,
   `C:/ares/bundles/zero_world_handall`, `C:/ares/runs/zero_world_worldmask/v_world_hm`,
   `C:/ares/bundles/zero_world_worldmask`, `C:/ares/pack/world_c8`, `C:/ares/tmp/coplan17/handall_cell`,
   `.../worldmask_cell` are absent before launching/creating (`train_value.py` `os.makedirs(exist_ok=True)` would
   silently overwrite; copy/pack code may rmtree); create `C:/ares/tmp/coplan17` after confirming it is absent (needed
   before log redirection/archive), and in Stage 4 never pass `pack_merge --overwrite` (current default refuses
   existing output) while asserting input `obsSize=1282`, `observationHash=bb5a...`, equal `observationLayout`.
3. **Write concrete Stage 6 anchor commands/logging:** replace `<winner>` with the actual bundle name
   (`zero_world_handall` or `zero_world_worldmask`) in every path/`--pairs`/`--members` argument; include full
   `py -3 ml/league_run.py --axis bundle ...` commands and explicit `--members` paths for champion forward
   (`--extra-mask`, seed 0/unseeded) and reverse (declared ruler-side `--gate-off` only); capture the NETWORK
   `bundle_vs_network.py` JVM stdout to a log (script itself does not persist one) and all JSONs; keep the forward
   opponent-gate fallback declaration only for the ruler anchor and never on Stage 3/4/confirm; no deploy/main edit.
4. **Define the conditional Stage 4 clock:** record the plan clock origin (Stage 0 start) and state that if a Stage 3
   band repeat/verdict pushes elapsed past 2:00, Stage 4 is not run and becomes the first named next attempt; do not
   change bars/seeds or silently skip the clock check. Correct the temp free estimate (~20.35 GiB mix, `needed*1.1`
   ~22.4 GiB guard, peak free ~167 GiB rather than 165.7).
5. **Clarify scope/record in the no-silent table:** `--drop-hand-all` masks all 288 `hand:` fields (268 V2 + 268 appended
   + 20 summary) but not the 4 `plan:my_code_bit_*` columns (1256..1259) that `buildPublic` also zeroes — state that
   scope (or verify plan bits are zero in cycle8) rather than saying all private fields; add the path/guard/clock/anchor
   corrections above to the Stage 0/Stage 1/Stage 4/anchor table rows, and keep the rest of the verified numbers and
   handover as written.
