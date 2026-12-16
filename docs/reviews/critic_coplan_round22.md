# Review 53 - round 22: the co-planner's plan (`docs/COPLAN_round22.md`)

Adversarial critic (METHOD 27/28), round 22. Read in full: `docs/COPLAN_round22.md`; `docs/COPLAN_round21.md`;
`docs/reviews/critic_coplan_round21.md`; `docs/LEDGER.md` rows L762-L794; `docs/METHOD.md`; read-only code:
`OnePlySearch.java` (`search` / `rankThis` / `stopId` / `gatesMenu` / `blueReturnedIndex` / report counters),
`AgentDecisionService.java` (`choose`, `standardAction`, `addEquipment`/`saveProbeIndex` paths),
`StandardActionDecisions.java`, `NeuralPolicy.java`, `MlpPhaseModel.java`,
`src/main/java/com/terraforming/ares/selfplay/{RelabelGreedy,SelfPlayMain}.java`, `ml/stop_label_common.py`,
`ml/stop_label_collect.py`, `ml/stop_label_probe.py`, `ml/train_stop_policy.py`, `ml/phase_model.py`, and read-only
artefacts: `C:/ares/bundles/zero_world/{RUN.json,models/policy/STANDARD_ACTION/model.json,
models/policy/MODEL_INFO.json}`, `C:/ares/tmp/coplan20/preflight.json`, `C:/ares/tmp/coplan21/preflight.json`,
`C:/ares/tmp/coplan21/stoplabel_pilot*`, `D:/ares/tmp/names_2026-12a.json` (read-only). No code, plan, ledger, cell,
generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES.** The central code defect is real and correctly diagnosed: under `zero_world`'s
flags, `rankThis` is true, `OnePlySearch.search` computes `stopId = STANDARD_ACTION ? 0 : 65535` for scoring, but
the policy-STOP gate at `OnePlySearch.java:2861` compares `options.get(policy).id() == BuildCardDecisions.STOP`
(65535), so a `STANDARD_ACTION` policy argmax of STOP id 0 is ignored and the code falls through to the V-best
non-STOP `bestCard` whenever one exists. `STANDARD_ACTION` menus always append STOP kind 0, `AgentDecisionService`
turns STOP into `Optional.empty()` (the phase-3 fallback), `STANDARD_ACTION` has candidate width 20, and the model
metadata matches the plan (obs 1282 / candFeatures 20 / hidden [256,128] / weightsCount 369157 / schemaHash
`0d05f00f83333ee9` / modelHash `cb4435f2c565373b`; `zero_world/RUN.json` has the exact 16-key flag set with
`rank` absent so `rank=true` default and no `policyChoice`/`fullTypes`/`stopMargin`/`mustBuild`). The plan's
direction (paired counterfactual STOP-vs-deployed-ACT quality labels for a live stop gate, pilot first, held-out
TEST screen, one-head policy swap cell, self-play only, no corpus/pack spend) is aligned with the owner's
off-policy critique and RULE ZERO. **However, the plan as drafted has a blocking evidence/prevalence gap: its
"0 STOP0 choices in 85 055 count>=2 rows" is mechanically forced by the very bug it fixes and is NOT evidence
that the parent policy never predicts STOP0; the plan nevertheless makes `rejectedDeployedStop=0` a brittle
VOID and assumes a no-op baseline shift without measuring parent STOP0 prediction prevalence first. There are
also exactness defects around `forceId=0` sentinels, the continuous loss's saturation/masking contract, pilot
cost/early-stop, script guards/log lines, and the audit record.** Exact required changes are in §E.

---

## A. Scientific judgment: new information, mechanism, prior, owner steer

1. **What the primary creates is genuinely new action-conditioned counterfactual information.** Paired STOP vs
   forced deployed ACT terminal-margin labels at live `zero_world` self-play `STANDARD_ACTION` count>=2 menus in
   K shared determinized worlds, with both arms forced (STOP id 0 vs recorded deployed non-STOP id), the same
   snapshot/world seeds/equivalent hooks, `Force.uses==1` per arm/world, and terminal win-point margins. The
   consumer is one existing policy head (`STANDARD_ACTION`), with the other 13 policy heads and all value/phase/
   mulligan bricks byte-identical; this is not off-policy value augmentation (rounds 19/20), not raw forced-STOP
   imitation, not search-score distillation (round 18), and not a same-data single-brick tweak. Self-play only:
   both seats AGENT on `zero_world`, no champion/NETWORK games/models/data/corpus/teacher, no external corpus,
   no hand-written deployed rule (generic stop-id comparison is correctness; pilot `RelabelGreedy/SelfPlayMain`
   flags are not in RUN.json).

2. **The live mechanism is verified in code, with two important qualifications the plan must state honestly.**
   - `NeuralPolicy` temperature defaults to 0 (`ares.agent.temperature` absent), so `choose` is deterministic
     first-max argmax (`pick` uses strict `>`); Python `numpy_forward` over the real `count` candidates matches
     this tie-break. `StandardActionDecisions.options` always appends STOP kind 0 after legal actions;
     `count>=2` means at least one non-STOP action. `StandardActionDecisions.STOP == 0`, `CANDIDATE_FEATURES == 20`
     (11 kind one-hots + 3 costs + 4 parameter flags + cargoHeat + stop). `AgentDecisionService.standardAction`
     returns `Optional.empty()` for STOP, so the choice changes live play (phase-3 fallback to blue/leftover
     builds/skip); a forced STOP is not a no-op on the engine turn.
   - Changing line 2861 from `BuildCardDecisions.STOP` to the already-computed `stopId` is a real generic
     correctness fix. For every non-`STANDARD_ACTION` type `stopId == 65535` == the old constant, so behavior is
     logically byte-identical there; for `STANDARD_ACTION` only count>=2 menus where the policy argmax is STOP0
     change (old returns V-best `bestCard`, new returns policy index = STOP; count==1 STOP-only returns policy
     either way). No engine/model/layout/score change, no hand rule. `blueReturnedIndex` at line 4253 still has the
     old hard-coded constant, but it is only the `bluePairs` diagnostic with `PERFORM_BLUE_ACTION` on zero_world
     (`bluePairs=false`), so it is not a live path; note it so it is not repeated later.
   - **Qualification 1 (blocking): the "no-op on the parent" premise is unverified and the cited count is
     tautological.** In cycle8, `0 STOP0 chosen on all 85 055 count>=2 rows` follows mechanically from the bug:
     line 2861 never accepts id 0 on that path, so the deployed player could not choose STOP0 there even if the
     policy argmax were STOP0 100 % of the time. It is evidence for the bug's existence, not for the parent's
     prediction distribution. The parent `STANDARD_ACTION` head was trained on `world_c8` with CE; its STOP
     behavior on count>=2 menus after the fix is unmeasured. The round-21 pilot log (`C:/ares/tmp/coplan21/
     stoplabel_pilot.json.log`) shows `[SEARCH] ... policy declined 77873 of them (6.6%)` for stop-bearing menus
     broadly (and the plan itself notes SELL_LAST/MULLIGAN stop heavily), so policy STOP predictions are not
     interdict in general; but that counter mixes types and does not measure `STANDARD_ACTION` STOP0. The plan
     says a nonzero `rejectedDeployedStop` in smoke/pilot/full is a VOID implementation stop, meaning the plan
     can burn up to ~46 min (pilot) or ~2.5-3 h (full) and then VOID on an unmeasured prevalence; worse, if the
     true parent STOP0 rate is nonzero, the shared fix changes `zero_world` behavior and the plan's screen
     `parent predicted STOP count == 0` becomes a filtered-by-construction consistency check rather than an
     independent no-op test. A cheap measurement must precede the pilot, and the decision rule must be explicit.

3. **Prior and owner alignment.** Prior low-moderate is honest: on average STOP may be worse than taking a
   standard action (L724 clock take-rate 99.4 % under the current always-act behavior; round-21 BUILD_CARD mean
   STOP-ACT -3.17); positive-stop opportunity may be a minority tail; K=16 paired margins remain noisy
   (SE ~4.7 vs K=8 6.6); old stop-gate substitutions were harmful (L95/L606); policy distillation was NO_GO
   (L791). The plan says a NO_GO/NULL closes only this variant and hands to ranked §6 attempts, with no closure
   endpoint (RULE ZERO satisfied). No new corpus/pack/merge; disk <0.1 GiB; C: only; names read-only from D:.

---

## B. Design/label/math/loss/screen audit

1. **Paired protocol (Java pilot tools): mostly right, but `forceId=0` sentinel hazards are real.**
   - Existing `RelabelGreedy.java` already implements round-21 Row fields (`positionKey`, `turn`, `seat`,
     `count`, `menuIds`, `menuFeatures`, `deployedChosenIndex/Id`, `stopIndex`, `stopWorlds`, `actWorlds`,
     `worldSeeds`), `ExploreCapture`, `Force` (by id, one-shot, search-busy/other-seat guarded), `playOut` with
     `Determinizer.shuffle` and `ScopedRandom.push(new Random(seed ^ PLAYOUT_SALT))`, and `requireForceUse`
     (`uses==1`). The plan's generalization to `STANDARD_ACTION` (stop id 0, width 20, count>=2, exactly one id 0,
     deployed id non-STOP, ACT arm forced by recorded deployed non-stop id in every world, both arms `Force.uses
     ==1`, equivalent hooks so no DecisionLogs asymmetry) is mechanically feasible.
   - **Defect:** several current code sites use `forceId > 0` as the "force enabled / valid id" sentinel. For
     `STANDARD_ACTION` the valid stop id is **0**, so these silently misbehave if merely parameterized:
     `RelabelGreedy.eligibility(...)` skips its contains-id check when `forceId > 0` is false; `ExploreCapture`
     uses `forceId > 0 && noneMatch` and `chosenId = forceId > 0 ? forceId : ids[random.nextInt(count)]` (for
     forceId=0 the legacy `chosenId` would be a random candidate, not STOP 0); `captureWithRetry` checks
     `deployedChosenId <= 0` as invalid (conflating invalid with STOP 0 unless the target-stop branch is
     explicit); `SelfPlayMain.relabel` collapses `effectiveForce = forceId > 0 ? forceId : forcePhase`, so
     "require explicit `--forceId 0`" is not enforceable with that code shape. Also the current
     `captureWithRetry` silently retries on missing `afterChoice`/invalid chosen id and returns empty after 10
     attempts; the plan must make these loud/counted as it claims. Replace positive-sentinel logic with explicit
     label-type/target `stopId` state, validate `forceId == targetStopId`, and define legacy Row fields
     (`chosen`, `forcedBuild`, `forcedBuiltGreen`, `position`) for `STANDARD_ACTION` or omit/validate them.
   - `captureWithRetry`'s build-only branch (`if (buildCard) { paired forced arms } else { unforced greedy }`)
     must be generalized as `if (labelType)`, not by making `buildCard` true, preserving legacy non-label tests.
     Both arms must set Force hook (not null) and assert `Force.uses==1`; existing code only does this in the
     buildCard branch. Good that plan states this; pin in tests.

2. **Continuous loss math is sound as a binary pair objective, with important caveats.**
   - `z_i = logit(stopIndex) - logit(deployedChosenIndex)`; `loss_i = softplus(z_i) - p_i z_i`,
     `d/dz = sigmoid(z) - p`, strictly convex, optimum `z = logit(p) = clip(delta/tau, -3, 3)` since
     `p=sigmoid(t)`. Correct. Softmax differences are indeed shift-invariant, so the logit difference is the
     binary log-odds if STOP vs deployed ACT were the only two candidates.
   - **Caveat 1:** at play the policy emits STOP only if STOP is the **argmax over all real `count`
     candidates**, not merely above the deployed action. The loss pushes `logit(STOP) - logit(deployed)` toward
     `t`, without directly penalizing another non-STOP candidate's logit. This is a defensible warm-start
     binary-gate objective (parent was trained to prefer deployed V-best), but the plan must not claim it
     "trains the STOP argmax"; the held-out screen's `stop_rate >=0.02`, `n_pred_STOP>=10` and precision/gain
     measures the actual first-max argmax result. Mask padded candidates/rows and compute logits over real
     `count` candidates only; tie-break first-max (strict `>`) matching `NeuralPolicy.pick`.
   - **Caveat 2:** `tau=2.0` with `clip_t=3.0` gives soft targets `p = sigmoid(clip(delta/2, -3, 3))`; all
     states with `|delta| > 6` margin points are saturated at `p≈0.9526/0.0474`. If standard-action delta
     dispersion resembles round-21 BUILD_CARD (state sd ~9.5, world-diff sd ~18.6), a large fraction will be
     saturated, so "uses both sign and magnitude" is true only inside (-6,+6) margin points. This is not a
     reason to reject a locked a-priori loss, but the probe/metrics must report the empirical saturation share,
     mean/median/sd of `t` and `p`, and the plan must not oversell "continuous advantage" as calibrated
     magnitude learning. Do not tune tau/clip after seeing pilot labels.
   - **Caveat 3:** the objective is still a one-step counterfactual under the deployed continuation (both arms
     play the corrected deployed player after the forced decision), so a PASS licenses the whole-player effect
     of the fine-tuned head under the shared parity fix, not global equilibrium or all standard-action choices.

3. **Pilot/filter/power/noisiness.** Round-21 progress: at K=8 measured state delta sd 9.49, median world-diff
   sd 18.64, median SE(delta_i)=6.59, split-half r 0.184/Spearman-Brown 0.311, MDE at 160 TEST states 2.10;
   doubling to K=16 gives expected SE ~4.66 and full-mean reliability ~0.47 (the plan's K=32 ~0.69 is a bit
   optimistic by the same split-half algebra: ~0.64; recompute from observed K=16 data rather than copy). The
   pilot liveness floors (rows>=200, both seats, turn<=8>=50, turn>=9>=50, K=16 constant, arrays differ>=10%,
   unique positionKeys, deployed non-STOP) and the two locked quality bars (split-half sign agreement>=0.60;
   positive-stop share delta>+2 AND both halves>0 >=0.20) are sensible and have teeth against noise, and the
   full/TEST screen's two-level bootstrap (resample TEST states, then within state resample K paired world
   differences; precision excludes/counts zero-predicted-STOP resamples; expected gain uses all B; exact
   denominators/valid counts; GO bars TEST>=120, parent STOP==0, stop_rate [0.02,0.50], n_pred_STOP>=10,
   valid_precision_resamples>=3800, precision>=+3.0 with CI low>0, expected gain>=+0.5 with CI low>0, candidate
   val loss<parent val loss) is the right pre-registered shape. However:
   - The plan runs a 240×K16 pilot (~46 min) with **no measured prevalence/mean-delta pre-screen** for this
     new target; L724 (clock take-rate 99.4%) actually suggests taking standard actions is often chosen/valuable
     and positive-STOP states may be a minority, exactly the risk that killed round 21's pilot (positive-stop
     share 0.129, mean -3.17). Spending ~46 min blind is better than 2.5-3 h blind, but a cheap pre-screen and
     explicit early-stop/time-box rule is required (§E.3). Do not change the locked 240×K16 pilot bars in
     response to the pre-screen data; keep the pilot as the authoritative filter or declare a fresh plan.
   - The screen's `parent predicted STOP count == 0 on TEST else VOID` is, once collector rejects deployed STOP
     positions, guaranteed by construction on written rows (it checks Java/Python agreement/integrity, not that
     the parity fix was a no-op on live play). If parent STOP0 prevalence is nonzero in the preflight, this
     criterion must be redefined alongside the baseline-shift decision (§E.1), not left to VOID after full
     collection. Similarly the trainer's "parent predicts non-STOP on every TEST state else VOID" is an
     export/integrity check, not an independent scientific gate.
   - The screen reads candidate/parent val loss from `adv_metrics.json`; require it to verify the metrics hashes
     against the loaded policy trees or recompute the val losses with `numpy_forward` on the VAL split, so a
     stale/mismatched metrics file cannot pass the val-loss gate.

4. **Model export/trainer contract is mostly exact and matches live files.** Actual `STANDARD_ACTION/model.json`
   matches every quoted field; `MODEL_INFO.json` prev is `C:/ares/runs/zero_cycle8/policy`; policy has 14 head
   dirs (13 non-target + `STANDARD_ACTION`); `phase_model.export_from_arrays` accepts `decision_type` and
   `model_hash_value`, preserves `schemaHash`/`modelHash`, `weightsCount` layout includes mean/std (1282×2) etc.
   `StopHead` already parameterizes `cand_features`, so a `STANDARD_ACTION` generalization is straightforward.
   Required exactness still to pin: warm-start only `STANDARD_ACTION`, frozen parent mean/std byte-unchanged,
   loss/val-selection uses TRAIN/VAL only and rejects empty/malformed/nonfinite splits (VOID exit 1), best epoch
   by lowest VAL loss, TEST never used, export preserves modelHash/schemaHash/obs/cand/hidden/clip/weightsCount,
   target weights hash distinct, 13 non-target head dirs byte-identical (assert tree hashes), MODEL_INFO
   truthful with prev chain 9, omit stale `ce_metrics.json`, write `adv_metrics.json`+`DONE`, `--out` refuses
   existing and leaves no partial output on any failure (including late export failure), forward-equivalence
   check on reference rows (max abs diff<=1e-4). `--out` C:-only canonical guard, no D: writes.

---

## C. Commands/paths/tests/clock/retention

1. **Verified live artefacts/flags/hashes:** `C:/ares/bundles/zero_world/RUN.json` exact 16 flags (12 non-model +
   4 model paths), `[SEARCH] ... rankOnly true`, `ares.agent.search.types` includes `STANDARD_ACTION`, no
   generator/explore/opponent/noSwap/policyChoice/fullTypes/stopMargin/mustBuild keys; `STANDARD_ACTION` meta
   exactly as plan; `BUILD_CARD` meta matches coplan20 preflight; policy tree hash `0b0b921b7f7b06f5`, values
   and phase/mulligan hashes match preflight; names file exists read-only with `1282` entries and indices 87 `mc`,
   1236 `hand:cards/10`, 1255 `hand:affordable_cards/10`, 997 `extra:round/40`; C: free ~187.34 GiB matches
   "~187.3"; `stop_label_*` existing scripts and round-21 pilot archives exist. Plan's path/absence/preflight
   checks are consistent with actual environment.
2. **Script/log exactness gaps:**
   - Existing `stop_label_collect.validate_log` allows the extra valid `[CONFIG] ares.haltOnOutOfMemory=true`
     line emitted by SelfPlayMain; the new `adv_label_collect.py` plan says "no generator-only `[CONFIG]` keys"
     and tests "missing/extra config" — explicitly allow `ares.haltOnOutOfMemory=true` (or document its exact
     check) so every real run does not fail on a legitimate extra key, while still rejecting all unexpected
     `ares.*`/generator keys. Its `EXPECTED_FLAG_KEYS` check must require `STANDARD_ACTION` in `search.types`
     (the old collector requires `BUILD_CARD`), and check `[SEARCH]` policy lines if new log line is added.
   - `stop_label_collect` only refuses existing `<out>` and `<out>.log`; it writes `<out>.log.meta.json`
     without refusing an existing meta file. New collector must refuse existing `<out>`, `<out>.log`, and
     `<out>.log.meta.json` (and plan Stage 0 absence list must include the meta files), or write metadata only
     after absence checks; same for every other writer (`probe`, `trainer`, `screen`, bundle) preserving
     sentinels. Require absolute canonical C: paths under `C:/ares/tmp/coplan22/` for outputs (names D: file
     read-only allowed), refuse relative/D:/escape paths, capture stdout+stderr to log, require Java exit 0,
     JSON list non-empty, all 16 `[CONFIG]` exact, no generator-only keys, `[SEARCH] one-ply on`,
     `[POLICY] models=14` with exact `--bundle` model path, `[ADV-LABEL] type=STANDARD_ACTION` and
     `rejectedDeployedStop` behavior as revised in §E.1.
   - `[ADV-LABEL]` line field naming should distinguish `rows` from `requested` and rejected events vs rejected
     positions, and tests should pin both zero and nonzero/handled cases. Plan's `positions=<rows>` wording is
     confusing; print exact `rows=`, `requested=`, `rejectedDeployedStop=` and parse exact fields.
   - `stop_label_probe.py` currently hardcodes K=8 (`selected_worlds_K8`); new `adv_label_probe.py` must use
     K=16 constant/check and reuse/validate all row fields (obs1282 finite, menuFeatures count×20 finite, menuIds
     contains exactly one 0, stopIndex matches id0, deployedChosenId=menuIds[index]!=0, unique positive
     positionKey, seat in {0,1}, turn range, K=16 constant, arrays length K finite). `--stats-only` must not
     import torch and must have PASS_STATS 0 / VOID 1 only; no quality FILTER_REJECT path. Do not use the old
     `stop_label_common` split/label logic with `BUILD_CARD` constants; the new helper's single-source import
     claim must hold across probe/trainer/screen.
3. **Disk/time/clock/retention:** No raw/pack/merge/new corpus; label JSONs are larger than the plan's "<5 MB
   total" estimate (round-21 240-row BUILD_CARD pilot was 2.62 MB even with width 269; 1 040 new rows with
   width 20 features but 1282 obs will be roughly ~10-15 MB total) — correct the estimate and record actual
   bytes; still tiny, C: free >180 GiB expected. No model/bundle/pack deletions; keep `runs/zero_world_advstop/
   policy` and labels/logs as evidence; no D: writes; `ml/disk_audit.py` if any space refusal. Clock box 8 h:
   Stage 0 0:00-0:15, Stage 1 0:15-2:00 (feasible but new Java+5 Python modules/tests is tight; keep time-box),
   Stage 2 smoke+pilot 2:00-3:15 (pilot time-box 75 min; start full only if pilot GO and elapsed<=3:15; if GO
   late record and hand full to next signed step), Stage 3 3:15-6:45 (full time-box 180 min; train/screen
   ~30 min), Stage 4 6:45-7:30 (bundle/gate/cell ~45 min), confirm+anchors 7:30-8:15 if PASS (do not start a
   cell without ~60 min left; hand anchors if box ends). One cell at a time, no generation/training during a
   cell; exact gate/cell/confirm/anchor commands, seeds 41103/41104/41110/18101/0, no `--gate-off` on candidate
   cell or forward/reverse? Reverse champion anchor uses ruler-side `--gate-off` only as L765 declares; no
   `--extra-mask` on this cell; `[LEAGUE] net counts [3,3]`, `failedGames=0`, swap gap<=5, both gates
   comparable. Define the verdict for the boundary `pooled>=52.0 but CI low<=50.0` (not covered explicitly by
   PASS/NULL/band wording) and make band/confirm rules deterministic.
4. **Record/commit truthfulness:** §3.5 says "preserve `commit` or update truthfully" and "verify the shared
   `OnePlySearch.search` fix is present in `RUN.json.commit`/repo". A hash string in a copied RUN.json cannot
   verify an uncommitted Java change. State explicitly how the repo/working-tree version is recorded for the
   candidate bundle and gate/cell logs (commit the fix before the cell if feasible, or record base commit + diff
   hash/build timestamp in candidate RUN and logs), keep `zero_world` RUN.json untouched, and ensure both cell
   arms, gate and anchors run the same compiled classes (same classpath/build). Do not silently leave the old
   `zero_world` commit as if the candidate had the fix.

5. **Tests:** Plan's Java tests (`StandardActionStopGateTest`, `StandardActionLabelHarnessTest` or extensions)
   should add: (a) under zero_world-like flags, STANDARD_ACTION policy STOP0 returns STOP index, non-STOP
   returns V-best bestCard; count==1 unchanged; BUILD_CARD policy STOP65535/non-STOP unchanged; a test pinning
   for every other decision type that `stopId == 65535`/old behavior unchanged (no accidental id0 stop matching);
   (b) `junkGate=MULLIGAN` does not gate STANDARD_ACTION; (c) captured menu validation (exactly one STOP0,
   duplicate/missing throws, width20 finite, obs1282 finite, turn/seat/positionKey), deployed STOP0
   rejected/counted never written as ACT, ACT forced in all K worlds, STOP forced id0, same worldSeeds/snapshot,
   `Force.uses==1` failure detection, unforced/double-use failure, legacy default preserved, `--seed0`/turn
   bounds, Row JSON round-trip, `[ADV-LABEL]` log with rejected count, `--forceId 0` explicit/legacy conflict.
   Python tests: validation truth table every VOID class; split by recorded positionKey/manifest SHA256
   determinism; exact continuous target sigmoid/clipping at tau2/clip3; two-level bootstrap with zero-stop
   resamples/valid counts/determinism/percentile; liveness/quality truth table and exit codes VOID 1 /
   FILTER_REJECT 3 / GO 0 / PASS_STATS 0; trainer synthetic tiny model (loss formula, masked candidates,
   parent-val loss, only target head trained/frozen buffers/byte-identical other 13/prev9/MODEL_INFO truth/
   weights&modelHash&schemaHash&counts preserved/export forward equiv/deterministic seed/out refusal/NO partial
   on failure/failure after late export); screen synthetic truth table (GO/NO_GO/VOID, parent STOP nonzero VOID,
   manifest mismatch VOID, stop_rate/n_stop/precision/expected-gain formulas, two-level bootstrap, val-loss gate,
   metrics hash/recomputation, out refusal, C: guard). No mocking/Assumptions skips. Include all new tests plus
   existing tests in the pre-use gate before Stage 3/4.

---

## D. What the plan gets right

- Correctly identifies and verifies a real live generic stop-id parity bug in `OnePlySearch.search` (`rankThis`
  line 2861 hard-codes 65535 instead of `stopId` 0 for `STANDARD_ACTION`), which changes deployed zero_world
  behavior only for count>=2 STANDARD_ACTION policy-STOP argmax; no hand-written rule, no engine/layout/value
  change; other types unchanged by construction.
- New information type: paired shared-world counterfactual STOP-vs-deployed-ACT quality labels at live
  `zero_world` self-play STANDARD_ACTION menus, continuous delta/tau soft target replacing round-21's binary
  threshold, consumed by one existing policy head; other 13 heads and all critics byte-identical; self-play only,
  no corpus/pack/merge, no external teacher/champion data.
- Cheap-ish pilot-first ladder with pre-registered liveness/reliability/positive-stop bars, full-set stats gate,
  deterministic positionKey split/manifest, held-out TEST two-level bootstrap precision/expected-gain screen
  before any bundle/gate/cell; clear exit-code mapping VOID 1 / FILTER_REJECT or NO_GO 3 / GO 0 / PASS_STATS 0;
  honest policy-conditional attribution caveat; RULE ZERO ranked hand-over (§6); correct flags/paths/rulers/
  commands/gate/cell/confirm/anchors, no `--gate-off` on candidate cell, no D: writes, no model/bundle deletion.

---

## E. Required changes before implementation (blocking unless marked optional)

1. **Measure parent STOP0 prevalence before any pilot and fix the tautological "no-op" evidence/pre-registered
   guard (blocking; §1.2/§1.3/§1.4/§3.2a/§3.2c/§3.2e/§3.5).** Remove the claim that `0 STOP0 chosen on
   85 055 count>=2 cycle8 rows` shows the parent never predicts STOP0 or that the parity fix is a no-op: under
   the bug line 2861 makes STOP0 mechanically unselectable, so that count is vacuous as evidence of policy
   behavior. Add a cheap Stage 0/1 read-only/quick measurement of the exported `zero_world` `STANDARD_ACTION`
   head on real count>=2 STANDARD_ACTION menus (e.g., a small self-play/capture instrument counting policy argmax
   == STOP0 on all such menus, or head evaluation on captured menus/corpus rows if available; time-box a few
   minutes, record exact command/counters), plus frequency of count>=2 menus and whether any deployed STOP0 occurs.
   Pre-register the decision rule: (a) if the measured parent STOP0 argmax rate is zero (bounded with explicit
   sample size), keep zero-reject semantics only as a consistency check; (b) if it is nonzero, explicitly decide
   whether to treat the generic parity fix as a declared shared baseline change and re-anchor/record baseline
   (both cell arms share the fix; cell attribution remains one-head swap, but historical 58.6/43.24 baselines are
   pre-fix and anchors must be re-run or marked stale), drop the brittle `rejectedDeployedStop=0` VOID for small
   rates with a pre-registered tolerance and retry/count logging, and redefine the screen/trainer
   `parent STOP count == 0` criterion (rows are already filtered on parent-deployed STOP, so it is a
   Java/Python consistency check, not an independent no-op test). Do not let an unmeasured rate cause a late VOID
   after 46 min/2.5-3 h; document both the smoke and full consequences. Also distinguish rejected-deployed-STOP
   events/positions from no-capture/missing-afterChoice retries in logs.

2. **Remove `forceId > 0` sentinel assumptions for stop id 0 and pin the generalized harness contract (blocking;
   §3.2a).** In `RelabelGreedy`/`SelfPlayMain`, replace positive-sentinel checks for force enablement/ID presence
   with an explicit label-type/target `stopId`: for supported label types validate `forceId == targetStopId`
   (0 for STANDARD_ACTION, 65535 for BUILD_CARD), require/validate the target id is present exactly once in the
   captured menu (missing/duplicate throws), update `Eligibility.eligible` (currently skips its contains check
   when `forceId <= 0`), `ExploreCapture.chosenId` (currently `forceId > 0 ? forceId : random` — would record a
   random candidate for forceId=0; set forced id semantics truthfully or omit legacy fields), `captureWithRetry`
   deployed-STOP detection (compare to target stopId explicitly, not `<=0`; count rejected positions/events), and
   `SelfPlayMain.relabel`'s `forceId > 0 ? forceId : forcePhase` folding/conflict logic (define explicit
   `--forceId 0` handling or simply validate effective id; reject conflicting legacy `--forcePhase`). Generalize
   the paired forced-arm branch with `labelType` (not `buildCard` boolean) so STANDARD_ACTION never falls into the
   legacy unforced-greedy branch; keep legacy non-label behavior for existing tests; make missing/invalid
   afterChoice and Force.uses!=1 loud/counted, not silent retries. Validate observation length/finiteness (1282)
   and width 20 in Java capture or make clear Python validator is the only gate and test both.

3. **Do not repeat a blind 46-minute pilot without a prevalence/early-stop rule (blocking; §3.2d/§3.3).** Add a
   cheap pre-screen for the new target or explicitly justify the 240×K16 pilot as the minimal reliable first
   filter with pre-registered early-stop/cost controls: e.g., after Stage 1 tests, a small K=2/4 mini-probe
   (≤8-10 min, ~40-60 positions, distinct seed0 namespace, no tuning of the locked 240×K16 bars) measuring
   approximate mean delta/direction and positive-stop frequency, with a pre-registered stop/continue rule (or
   explicitly state why its noise cannot support one and instead time-box the 240×K16 pilot at 75 min with
   fixed bars, no partial analysis, and hand-off). Report in probe/pilot the `[SEARCH]` policy-STOP counters,
   fraction of states with |delta|/tau saturated, mean/sd `t`/`p`, and deployed action/STOP kind distribution
   so the risk that positive-STOP states are a small minority is measured before full/training. Keep the locked
   pilot bars, K=16, seeds, turn range, tau/clip, and splits unchanged once chosen.

4. **Fix the continuous-target/loss/export/screen contract exactness (blocking; §1.3/§3.2b/§3.2d/§3.2e).**
   State explicitly (a) the soft target saturates at p=sigmoid(±3)≈0.9526/0.0474 when |delta|>6 margin points
   and report the saturation share/mean t/p in probe and metrics; do not overclaim calibrated magnitude outside
   (-6,+6); (b) the loss optimum `z=logit(p)` is a binary STOP-vs-deployed-ACT log-odds claim, not an argmax
   guarantee over all non-STOP candidates; play requires STOP > max all candidates, so screen's actual first-max
   argmax rates/precision/expected gain are the true test; (c) masked padded candidates/rows: compute logits only
   over real `count` candidates and z from recorded `stopIndex`/`deployedChosenIndex`, reject nonfinite/empty/
   malformed splits with VOID exit 1, select best epoch by lowest VAL loss only; (d) trainer records parent val
   loss on the same VAL labels/pairs and screen verifies/recomputes val losses (or checks weightsSha/tree hashes
   against metrics) instead of trusting stale `adv_metrics.json`; (e) export preserves `modelHash`
   `cb4435f2c565373b`, `schemaHash` `0d05f00f83333ee9`, obsSize 1282, candFeatures 20, hidden [256,128], clip 5.0,
   weightsCount 369157, frozen mean/std, prev chain 9 (`C:/ares/runs/zero_cycle8/policy`), truthful MODEL_INFO,
   no stale ce_metrics, target weights distinct, 13 non-target heads byte-identical, reference forward
   equivalence <=1e-4, `--out` absent on every failure/NO_GO/VOID, deterministic CPU seed; (f) test and document
   the `phase_model.export_from_arrays`/`load_exported` contract for `decision_type="STANDARD_ACTION"` and
   `model_hash_value`, including `weightsCount` including mean/std.

5. **Make collector/probe/script checks exact and guard sidecars/paths (blocking; §3.2c/§3.2d/§3.1/§3.4).**
   Allow the legitimate `[CONFIG] ares.haltOnOutOfMemory=true` line emitted by SelfPlayMain while requiring all
   16 `[CONFIG] ares.*` bundle lines exact, no generator-only keys, no unexpected keys, `[SEARCH] one-ply on`,
   `[POLICY] models=14` from exact `--bundle` model path, `STANDARD_ACTION` in `search.types`, `--mode relabel`
   and new `[ADV-LABEL] type=STANDARD_ACTION rows=... requested=... rejectedDeployedStop=...` parsed exactly;
   refuse existing `<out>`, `<out>.log`, **and** `<out>.log.meta.json` (and preserve sentinels; write meta only
   after refusal checks), require canonical C: path under `C:/ares/tmp/coplan22/` for every writer (names file
   D: read-only), and include meta files in Stage 0 absence checks. Fix the `positions=<rows>` log wording to
   separate rows/requested/rejected and test both zero and handled nonzero cases. New probe must use K=16
   liveness key/constant (not copy old `selected_worlds_K8`), validate names/indices, obs1282/menuFeatures
   count×20 finite, STOP0 unique/stopIndex match, deployed chosen non-STOP, positionKey uniqueness, turn/seat, and
   exact VOID 1 / FILTER_REJECT 3 / GO 0 / PASS_STATS 0 mapping with `--stats-only` PASS_STATS/VOID only and no
   torch import. Note: plan proposes a new `adv_label_common.py` duplicating `stop_label_common.py`; ensure
   single-source imports within the new stack or parameterize the existing helper (METHOD 29 spirit), and do not
   copy old BUILD_CARD constants/K=8.

6. **Add explicit tests/assertions that non-STANDARD_ACTION behavior is unchanged and pin the live STOP gate
   (required; §3.2a/§3.2e/§3.5).** Add Java tests asserting `stopId==BuildCardDecisions.STOP`/identical policy
   STOP behavior for `BUILD_CARD` and other stop-bearing types (including id 0 non-STOP kinds not treated as stop
   for non-STANDARD_ACTION), plus STANDARD_ACTION STOP0 vs non-STOP and count==1 cases, and test `junkGate=MULLIGAN`
   does not gate STANDARD_ACTION. Keep/comment the remaining hard-coded `BuildCardDecisions.STOP` in
   `blueReturnedIndex` (diagnostic only) or fix it to `stopId` without changing behavior; verify no other live
   path compares to 65535 for STANDARD_ACTION. Require bundle/gate/cell checks that 12 non-model flags equal
   zero_world, no generator/policyChoice/fullTypes/stopMargin/mustBuild keys, 14 heads, 13 non-target policy
   dirs byte-identical, value/phase/mulligan hashes equal, model metadata preserved, and cell/gate use the same
   fixed compiled classes.

7. **Exactness/record corrections (required; §3.1/§3.4/§3.5/§4/§5).** (a) Correct the label JSON size estimate
   ("<5 MB total" is too low; round-21 240-row pilot was 2.62 MB with width-269 features; likely ~10-15 MB for
   1 040 new rows — record actual bytes); (b) fix the commit/working-tree truthfulness wording for candidate
   RUN.json/gate/cell logs and keep zero_world untouched; (c) define the cell verdict for pooled>=52.0 with CI
   low<=50.0 and exact 51.5/52.0 band/combined-8k/confirm boundaries rather than leaving an unspecified corner;
   (d) state that the screen `parent STOP count==0` and trainer `parent predicts non-STOP on every TEST state`
   are consistency checks on already-filtered rows, not independent proof the parity fix is a no-op; (e) ensure
   every closure/NO_GO/NULL paragraph names a concrete next attempt/constraint change (RULE ZERO hand-over is
   good; retain it) and no endpoint language.

8. **Prior/mechanism framing and exact pilot bars (required clarification; §1/§2/§3.3/§5).** State plainly that
   L724's 99.4 % clock take-rate under the buggy always-act behavior is NOT evidence that STOP is beneficial,
   that positive-STOP states may be rare, and that the pilot bars (split-half sign agreement>=0.60, positive-stop
   share>=0.20 with both halves>0) may reject; keep them locked and pre-register no post-hoc strata/bar changes.
   Keep the 8 h box/time-boxes (Stage 0 15 min, Stage 1 to 2:00, smoke<=10 min, pilot 75 min, full 180 min;
   start full only if pilot GO and elapsed<=3:15; no cell without ~60 min left; hand anchors if box ends), one
   cell at a time, no generation/training during a cell, C:-only outputs, no D: writes, no model/bundle/pack
   deletion, no main/served push/deploy. Correct the §2 alternative 2 K=32 reliability quote (~0.64 by the same
   split-half algebra, not 0.69) and recompute power numbers from observed data in future plans.

---

## Optional notes (non-blocking)

- Future/separate plan: consider a loss that directly targets the policy STOP argmax margin over the maximum
  non-STOP candidate logit (or a listwise soft target for STOP vs the pool), since the current binary difference
  vs only `deployedChosenIndex` can leave another non-STOP candidate above STOP; current locked design is sound
  as a first test and the screen measures actual argmax behavior.
- `blueReturnedIndex` still hard-codes `BuildCardDecisions.STOP`; fix or comment for consistency in a future
  Java hygiene plan.
- Reuse/parameterize `ml/stop_label_common.py` for shared validation/split/bootstrap primitives if practical,
  rather than maintaining two near-duplicate helpers; at minimum test both and keep them consistent.
- The round-21 pilot log's `[SEARCH] ... policy declined 77873/1177436 (6.6%)` mixes stop-bearing decision types
  in `menuDecisions`; if a parent-stop diagnostic is added, report per-type counters (`BUILD_CARD`,
  `STANDARD_ACTION`, blue, sell_last, mulligan) rather than the mixed aggregate.

---

## The one number

**0** — the number of `STANDARD_ACTION` count>=2 rows in cycle8 with STOP0 chosen is **mechanically forced by the
line-2861 bug** (the branch compares to 65535, so id 0 is never recognized), and therefore is NOT evidence that
the parent policy never predicts STOP0. The number this plan needs but does not yet have is the measured
parent `STANDARD_ACTION` STOP0-argmax prevalence on count>=2 menus (and the fraction of positive-delta STOP
opportunities); measure it cheaply before the 46-minute pilot, fix the `forceId=0` sentinel and screen/collector
exactness, and keep the pre-registered pilot/TEST/cell bars — then this is signable.
