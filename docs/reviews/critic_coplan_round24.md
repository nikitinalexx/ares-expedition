# Review 55 - round 24: the co-planner's plan (`docs/COPLAN_round24.md`)

Adversarial critic (METHOD 27/28), round 24. Read in full: `docs/COPLAN_round24.md`; `docs/COPLAN_round23.md`;
`docs/reviews/critic_coplan_round23.md`; `docs/METHOD.md`; ledger rows L762-L796; read-only code:
`OnePlySearch.java` (`search`, `rankThis`, `diagnosticMatchedStopScore`, `valueAt`, `symmetricScore`, `stopIdOf`,
`applyOn`, `choose`), `SearchScores.java`, `AgentDecisionService.java` (`choose`), `StandardActionDecisions.java`,
`NeuralPolicy.java`, `ObservationBuilder.java`, `RelabelGreedy.java`, `VStopLabelCollector.java`,
`ParentStopPrevalence.java`, `SelfPlayMain.java`, `ml/{vstop_common.py,vstop_collect.py,vstop_probe.py,
train_vstop_policy.py,vstop_screen.py,parent_stop_preflight.py,vstop_liveness_check.py,phase_model.py,gen_corpus.py}`;
read-only artefacts: `C:/ares/tmp/coplan22/{advlabel_pilot.json,advlabel_pilot_stats.json,
advlabel_pilot.json.log.meta.json,advlabel_pilot.json.log,parentstop_preflight.json}`,
`C:/ares/tmp/coplan23/{vstop_labels.json,vstop_probe.json,vstop_screen.json,vstop_liveness.json,
vstop_liveness_check.json}`, `C:/ares/runs/zero_world_vstop/policy/vstop_metrics.json`, and both
`C:/ares/bundles/zero_world` and `zero_world_vstop` RUN/model trees. Read-only verification scripts imported
`ml/vstop_common.py`/`phase_model.py` and computed the TEST predictions from the exported heads; no code, plan,
ledger, cell, generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES (Stage 1 only after the exactness fixes below; Stage 2 is NOT signed as written
because its central consumer-repair premise is false under `zero_world`'s `rankThis` search).** Stage 1 is a genuine,
cheap, new-information falsifier of the matched V-gap teacher on the existing paired K=16 states, and the replay
mechanics are largely sound. The Stage 2 primary is built on a measured number whose meaning is wrong for deployed
play: under the exact 16 `zero_world` flags, search re-ranks every non-STOP policy choice to `bestCard`, so the
42.3 % non-STOP policy-argmax change cannot change a single deployed non-STOP action on a scored menu. The KD term
is therefore a head-internal regularizer on an unused policy distribution, not a repair of the round-23 pilot
confound; it is also a same-data retrain of the same labels/pair loss the owner has already counted as exhausted.
In addition there is a concrete expected-deployed-index bug for all-unscored menus, a diluted/tautological
non-STOP-preservation denominator, a wrong power statement, and several schema/counter/path details to fix.

---

## A. Scientific judgment

1. **Verified state and round-23 numbers.** `zero_world` exact 16 flags, `symmetric=true`, `commit=fb944acb`
   (stored) vs HEAD `a181b59b`; `zero_world_vstop` RUN `commit=8d157eed...`, `engine_base_commit=3b760eeb`;
   `diag`/source guard/VSTOP tests exist. `vstop_labels.json` sha256
   `904f0850bd419eb4809847ca6cb7eee1f1ebe282fac392a206b92d634e6ba64b`, 9 982 rows, stop 3 623/act 6 359,
   matched gap mean +516.4/median +547.7, raw mean +68.8, blue ranked 13 851 / stop-gap 4 831; round-23 screen
   TEST 1 923, teacher stop .3781, candidate STOP 747 (.3885), precision .7363/recall .7565/F1 .7463, flips 747;
   liveness 3 016/5 416 = 55.7 % STOP0; 2k pilot PILOT_STOP 48.70 % vs 50.5 bar. `advlabel_pilot.json` is a bare
   list of 240 rows (keys 4110001..4110240), K=16, delta mean +0.2747395833, state sd (ddof=1)
   4.453468079959885, median 0, 42 zero-delta rows; its `noCaptureRetries=7` and
   `rejectedDeployedStopPositions=0` live in the pilot log/meta, **not** in the pilot JSON (plan §3.1 wording must
   be corrected).

2. **Blocking: the "42.3 % consumer distortion" premise is false as a behavioural confound.** Read-only recomputation
   from `C:/ares/bundles/zero_world/models/policy` vs `C:/ares/runs/zero_world_vstop/policy` on the 1 923 TEST rows
   confirms the raw count: parent STOP 0, candidate STOP 747, both non-STOP 1 176, changed 498 (42.3 %), preserved
   678 (57.65 %). But under `zero_world`'s exact flags, `OnePlySearch` starts with `rank=true` (default), empty
   `policyChoiceTypes`, empty `fullTypes`, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN`; the pilot log
   confirms `[SEARCH] junk gate [MULLIGAN], policy choice [], stop margins {}, symmetric true, rankOnly true`.
   Therefore `rankThis` is true for `STANDARD_ACTION` and `OnePlySearch.search:2863-2922` returns:
   - policy argmax = STOP0 -> STOP0 (line 2912);
   - policy argmax = any non-STOP -> `bestCard` (V-best non-STOP, line 2921), **not** the policy's non-STOP argmax;
   - only if `bestCard < 0` (all non-STOP `-Infinity`) does it return the policy (line 2915-2917); round-23 labels
     have `unscoredActMenus=0/9 982`, so this path was not observed in live play.
   Thus all 498 changed non-STOP argmax rows deploy the **same V-best non-STOP action as the parent** (value nets
   and search are unchanged; only the `STANDARD_ACTION` policy head differs). The non-STOP argmax change is
   behaviourally inert on every scored menu; it cannot explain any of the pilot's -2.3-point loss, and the KD anchor
   targets a distribution the deployed search does not use for non-STOP actions. The real behavioural differences
   are (i) STOP0 is now emitted on ~38.9 % of TEST rows / 55.7 % of liveness menus and (ii) the resulting self-play
   state-feedback shift (55.7 % vs 38.9 %); KD addresses neither. The plan must delete the "wrecking 42 % of
   non-STOP action choices" confound claim and either (a) demote Stage 2 to an explicitly labelled head-fidelity
   regularized retrain of the same pair loss (not a repair, not expected to recover the pilot), or (b) replace it
   with a mechanism aimed at the actual STOP-rate/feedback confound. Under the owner's "same-data tweaks exhausted"
   steer, Stage 1 is the signable new-information primary; Stage 2 needs this correction before it can be signed.

3. **Stage 1 outcome validation is the right new information, with two honest caveats.** The teacher has never been
   tested against paired terminal outcomes; round-22 states (seeds 4110001..4110240) are independent of round-23
   training labels (seed 43100 games), so no train/test-state overlap. Caveats to state explicitly: (i) round-22
   captures **one** state per capture game at a random target turn, whereas round-23 labels capture **all** eligible
   menus per game, so the two distributions differ in weighting; do not call them "exactly the comparisons" without
   the sampling caveat; (ii) bars `mean_delta_stop >= +0.5`, `diff >= +1.0`, bootstrap CI low > 0 are pre-registered
   now, but were chosen knowing the overall pilot mean +0.2747 (they are stricter than the overall mean, so not
   permissive, but disclose the fact).

4. **Power statement is wrong.** With ~86 stop / ~154 act labels and state sd 4.45 (SE diff ~0.60), the 80 %-power
   two-sided-5 % MDE is ~1.67; power at a true diff of +1.0 is ~39-43 % (`P(Z > 1.96 - 1.67)`), not "~50 %", and
   the extra `mean_delta_stop >= +0.5` condition lowers joint GO power further. Correct §3.2c/§1.5 power numbers
   and state joint power honestly; a FILTER_REJECT is low power at N=240, not proof of zero value.

5. **Stage-2 TEST reuse and preservation-bar defects.** The 57.65 % figure (and the decision to add KD) was
   measured on the same TEST split the new screen will use; disclose TEST was inspected during planning and is not
   a pristine holdout — the fresh-seed 2k/4k cells are the outcome test. More concretely, among the 1 176
   candidate-non-STOP TEST rows, 326 are `count==2` menus with exactly one non-STOP candidate, where preservation is
   automatic (and `L_kd` is identically 0); on the 850 genuine multi-candidate TEST rows round-23 preserved only
   352/850 = 41.4 %. A pooled `>= 0.90` over 1 176 therefore requires only ~86.2 % on the rows where ordering
   actually exists (and `nonstop_candidate_rows >= 100` is implied by `stop_rate <= 0.50`). Require reporting
   pooled and `count>=3` preservation separately and gate on a genuine multi-candidate floor (or exclude count==2
   from the denominator) with tests. Also define preservation against parent's first-max over **non-STOP** candidates
   for the tolerated-parent-STOP rows (`parent_TEST_stop_rate <= tol`, not necessarily zero); comparing to parent's
   overall argmax breaks when parent predicts STOP. Label bar 7 a head-fidelity diagnostic only, not a play-strength
   repair, given the inertness above.

6. **Stage 2 `L_kd` is mathematically well-defined once implementation details are pinned (not blocking by itself).**
   The per-row cross-entropy target `q_parent = softmax(parent logits over real non-STOP candidates)`,
   `L_kd = -sum q log_softmax(student non-STOP logits)`, masking padding and excluding STOP, stop-gradient on q,
   temperature 1, lambda 1, `L = mean_rows(L_pair) + lambda * mean_rows(L_kd)` is clear. Note `L_kd` is
   H(q)+KL(q||p_student), not zero at parent init; `L_kd=0` for count==2 rows; specify the exact row denominator
   (whether count==2 rows count in `mean_rows`) and use identical implementation in trainer and screen. Require
   candidate weights hash != parent weights hash in both trainer and screen (not only tests), and tests for padding,
   count==2, constant-shift invariance (which also shows it anchors only non-STOP relative ordering, not the
   STOP-vs-ACT boundary), stop exclusion, and numpy recomputation of pair/KD/total losses.

7. **Owner constraints, cells, RULE ZERO.** Self-play only, no new deployed flags/rules, C: only, no model/bundle
   deletion, no D: writes, one cell at a time, no generation/training during cells, no `--gate-off`/`--extra-mask`
   on candidate cells (reverse champion anchor ruler-side `--gate-off` only as L765), exact seeds/bars/anchors
   (pilot 43203 2k pooled, confirm 43204 4k, band 43205 combined 8k, fresh 43210, NETWORK 18201, champion 0,
   liveness 42200, RANDOM 43202), disk/retention and §6 RULE ZERO hand-over are all sound. Stage 1 + Stage 2
   combined time boxes are tight but feasible; keep the hard box and hand-off.

---

## B. Stage 1 replay / validator audit

1. **Seeding chain verified against `RelabelGreedy.captureWithRetry` (lines 412-501).** `seed0=4110000`,
   `seed=seed0+i+1` (4110001..4110240); attempt 0..9; `ScopedRandom.push(new Random(seed*1_000_003L+attempt))`
   around `newGame()` and `simulation.processSimulation(game)`; hook `ExploreCapture` gets
   `seed*31+attempt`, `random = new Random(seed*31+attempt)`, and
   `drawTargetTurn(seed*31+attempt, minTurn=1, maxTurn=20)` = `1 + nextInt(20)`; rate 1.0 consumes one hook-local
   `nextDouble()` (separate Random, no game RNG effect); `require=any` passes for every `STANDARD_ACTION` menu since
   `StandardActionDecisions.options` always appends exactly one STOP0 (line 104); the capture game continues to
   completion under the hook; `noCaptureRetries` counts attempts with no snapshot; `checkDeployedChoice` rejects a
   deployed STOP by retrying the position (increments positions once / events each), and `Force` playouts are not
   needed to reproduce states. `SearchScores.peek` is non-consuming, `OnePlySearch.search` publishes
   `scores.clone()` before the `rankThis` early returns, `DecisionProbe.afterChoice` runs before the action is
   applied, and `diagnosticMatchedStopScore` is public, read-only, pure inference; `neuralPolicy.choose` at
   temperature 0 is pure first-max inference with no RNG. `ObservationBuilder`/`MlpValueModel` do not use RNG or
   mutate game state. Determinism is plausible; the validator's exact pilot-state drift check is the right test.

2. **Blocking correctness bug: expected deployed index on all-unscored menus.** Plan §3.2a says expected deployed
   index under `rankThis` with policy non-STOP is `bestActIndex` and any deviation throws `policyArgmaxMismatch`.
   That is wrong when `bestActIndex < 0` (all non-STOP scores `-Infinity`): `OnePlySearch.search:2915-2917` returns
   the **policy** index. Mirror `VStopLabelCollector.afterStandard:288`:
   `expected = (policyId == stopId || bestActIndex < 0) ? policyIndex : bestActIndex`, and mirror the exact
   precedence: validate deployed index/id, then deployed STOP0 -> retry/excluded counter, else `bestActIndex<0` ->
   `unscoredActMenus++` no row, else write row. The plan's own test list includes an all-non-STOP `-Infinity`
   fixture; as written it would falsely flag `policyArgmaxMismatch`. Add tests for partial-failure and all-failure
   menus, expected formula both branches, and classification precedence.

3. **Exact replay contract details to pin.** (a) Java mode should also refuse an existing `--out` (not only the
   Python launcher's out/log/meta refusal) and tests should pin sentinel preservation and no write on failure.
   (b) Mirror all `RelabelGreedy` details explicitly: `newGame()` parameters (names A/B, AGENT/AGENT, mulligan,
   BASE/DISCOVERY/BUFFED_CORPORATION, dummyHand), hook installed after game creation, `inSearch=search::isBusy`,
   `fired`/`afterSeen` guards so later decisions are ignored, full-game continuation, 10-attempt retry, rejected
   deployed-STOP retry/counters, and `strong = player.getDifficulty()!=null && isStrongAgent()` for
   `neuralPolicy.choose`. (c) Use `double` gap/label arithmetic like `VStopLabelCollector` (not `float gap < 0f`)
   to avoid any sign ambiguity; validate `labelStop == (gap < 0.0)`, tie ACT. (d) Validator must check top-level
   exact fields (`positions=240`, `seed0=4110000`, `minTurn=1`, `maxTurn=20`, `typeName=STANDARD_ACTION`,
   `require=any`, `rate=1.0`, `forceId=0`, positive threads) and row `type`/schema, not only row counts/drift;
   plan's "row `typeName`" is top-level, not a row field. (e) Check pilot stats with exact field names and
   `ddof=1` state sd (stats value 4.453468079959885 vs population 4.444180336628435; a population-sd recompute
   with 1e-6 tolerance would false-VOID); record file sha256s. (f) Specify exit mapping: schema/drift/counters
   VOID exit1, seat/turn floors VOID exit1 (or explicit choice), `n_stop/n_act<20` FILTER_REJECT exit3; count
   positions that fail to capture (`rowsWritten != positions` VOID). (g) Record `engine_base_commit`,
   source-diff sha, classpath/classes hash in replay meta; note that `fcb395c6..3b760eeb` contains one
   generator-only `stopExploreStopIndex` change (inert with `zero_world` flags) and `3b760eeb..a181b59b` contains
   only the read-only accessor/collector/mode-vstop changes — the plan's "only accessor and collector" wording is
   incomplete relative to the pilot-era tree but behaviour-neutral for `zero_world`; record it truthfully.

4. **Pilot/validator schema facts verified.** Pilot rows carry `positionKey,turn,seat,count,menuIds,menuFeatures,
   observation,stopIndex,deployedChosenIndex,deployedChosenId,stopWorlds,actWorlds,worldSeeds`; all K=16 arrays are
   finite, delta sign is STOP-ACT (positive = STOP better), row0 deployed kind 3 non-STOP; deployed-kind histogram
   contains only scoreable kinds {1:5,2:34,3:86,6:64,7:19,8:32} summing 240. The validator's planned checks
   (arrays length 16 finite, keys exact, drift exact on state fields, arithmetic) are right; add the meta/log
   counter attribution fix and exact stats check above.

5. **Launcher/validator guards.** `vstop_outcome_replay.py` exact 16 flags, log checks (allow only
   `ares.haltOnOutOfMemory=true`, require `[SEARCH] one-ply on`, `[POLICY] models=14 from <model_dir>`, exact args,
   one `[RELABEL-VGAP]` line cross-checked), `gen_corpus.classpath()`, `java -Xmx12g`, canonical C: path under
   `C:/ares/tmp/coplan24/`, refusal of out/log/meta before writing and no partial JSON on failure are all the
   right contract; tighten `vstop_outcome_validate.py` and `vstop_kd_screen.py` out guards to the same coplan24
   prefix (not merely C:-only) and test.

---

## C. Stage 2 trainer / screen / loss / bundle audit

1. **Premise / mechanism:** see A.2. Fix all claims that the pilot "confounds" learning STOP with non-STOP
   ordering, that KD "repairs" the consumer, or that TEST "verifies parent behaviour on non-STOP actions"; under
   `rankThis` the parent and candidate deploy identical non-STOP actions on scored menus. If Stage 2 survives,
   frame it honestly as a same-data regularized retrain (no new data; prior low; owner's same-data-tweak warning),
   or replace it with a design that targets the actual STOP execution/rate-feedback shift. Do not attribute any
   cell gain to "restoring non-STOP ordering".

2. **Trainer contract:** locked CLI/args (`--labels`, `--parent`, `--preflight` required,
   `--out C:/ares/runs/zero_world_vstop_kd/policy`, seed1 epochs10 lr1e-3 wd1e-2 batch64 lambda-kd1.0), refusal of
   changed values, parent metadata checks (obs1282/cand20/hidden[256,128]/clip5/weightsCount369157/schemaHash
   `0d05f00f83333ee9`/modelHash `cb4435f2c565373b`, prev chain 9), warm-start STANDARD_ACTION only, frozen
   mean/std bytes, 13 non-target heads byte-identical, shared split helper/manifest TRAIN5948/VAL2111/TEST1923
   with game-disjointness, TRAIN-only fit, VAL-only best epoch by VAL total loss, parent VAL STOP rate <= tol,
   target weights distinct from parent, atomic staging/cleanup on every failure incl. late export, no stale
   `ce_metrics.json`, truthful `MODEL_INFO.json`/`vstop_kd_metrics.json`/`DONE`, forward equivalence <=1e-4, all
   tests no Assumptions skip. Pin exact KD loss formula and row denominator; tests for pair loss sign/tie/
   linearity, KD padding mask/count==2/stop exclusion/constant-shift invariance/parent normalization, metadata and
   hashes, deterministic seed, failure cleanup, over-tol VOID vs tolerated nonzero.

3. **Screen contract:** full schema/hash verification of metrics against loaded policy dirs (labels path+sha,
   recomputed split manifest/game sets, weights/tree hashes, 13 heads, frozen buffers, truthful `MODEL_INFO`,
   no `ce_metrics.json`, forward eq <=1e-4), independent numpy recomputation of VAL pair/KD/total loss within
   1e-3, TEST size/class floors, parent TEST STOP rate tolerance, strict first-max `>` over real `count`
   candidates (not z>0), no torch, canonical coplan24 out, refusal. Add candidate weights distinct check. Fix the
   non-stop preservation metric/bar per A.5 (pooled + count>=3, parent non-STOP argmax baseline, tolerated parent
   STOP handling, count>=2 auto-preservation disclosure); report precision/recall/F1/stop rate/flips and
   per-seat/turn/count diagnostics; state screen measures imitation + head fidelity only, not play strength; GO
   licenses only Stage 3 cell; NO_GO closes this recipe only; VOID1/NO_GO3/GO0 and tests for every bar/VOID class.

4. **Bundle/gate/liveness/RANDOM/cells/anchors:** Stage 3/4 commands, seeds, outputs, bars, swap semantics
   (`--games N --swap` = N/direction), strict no `--gate-off` on candidate/confirm, reverse ruler-side `--gate-off`
   only for champion anchor, `brick_gate` no `--extra-mask`/`--gate-off`, liveness 50 games seed42200 + checker
   top-level fields, RANDOM 200+200 seed43202 within 5 pts (bug ceiling sanity only), one cell at a time/no
   generation during cell, 6h box, disk/retention, no deploy/push, §6 RULE ZERO are correct. Fix: update
   `ml/parent_stop_preflight.py` `ALLOWED_OUTPUT_PREFIXES` with `"c:/ares/tmp/coplan24/"` and tests, and avoid
   temp test dirs being written into frozen `C:/ares/tmp/coplan22/` (use a dedicated temp/test path); candidate
   bundle `RUN.json` should set `commit` truthfully to the engine base/current build (as `zero_world_vstop` did,
   keeping `zero_world_stored_commit=fb944acb`) instead of copying stale `fb944acb`; record source-diff sha,
   build tag, classpath/classes hash and use the same compiled classes across gate/cell/both arms/anchors; include
   all new Java + Python test suites in the pre-use gates; keep `zero_world`, `zero_world_vstop`, coplan22/23
   artefacts untouched.

---

## D. What the plan gets right

- Correctly identifies the teacher-outcome-validity gap and designs a genuinely new, cheap Stage 1 replay of the
  240 paired K=16 states with exact seeding/capture mirroring and a pre-registered GO/FILTER_REJECT/VOID
  validator; the replay proposal is feasible (~247 full capture games, no playouts, ~1-3 min).
- Correctly verifies the live stop-id parity fix, parent zero STOP prevalence, `symmetric=true` matched-score
  diagnostic, `SearchScores.peek` read-only publication, `rankThis`/`applyOn` failed-candidate handling, and the
  need to exclude unscored/deployed-STOP rows; round-23 artifacts/hashes/counters match.
- Good one-head fine-tune hygiene (parent metadata/buffers/13 heads, shared game-disjoint split, VAL-only
  selection, atomic export, truthful metrics/MODEL_INFO, forward equivalence), strict first-max TEST metrics,
  liveness/RANDOM/gate checks, locked 2k/4k/band/fresh-confirm seeds and bars, swap semantics, anchors, C:-only
  outputs, disk/retention, no hand-written deployed rule, and thorough RULE ZERO hand-over.

---

## E. Required changes before implementation (blocking unless marked)

1. **Remove the false consumer-repair premise (blocking; §1.3a/§1.4/§2/§3.3a/§5/§6).** Under `zero_world`
   `rankThis` returns `bestCard` for every non-STOP policy argmax (`OnePlySearch:2863-2922`; pilot log confirms
   `rankOnly true, policy choice [], stop margins {}`), so non-STOP argmax changes are behaviourally inert on all
   scored menus (0/9 982 round-23 rows had all-unscored ACT). Do not call the 42.3 % change a pilot confound or KD
   a consumer repair; do not attribute outcome gains to non-STOP ordering. Either demote Stage 2 to an explicitly
   same-data head-fidelity exploratory retrain with low prior, or replace it with a mechanism addressing the real
   STOP-rate/self-play-feedback shift. Stage 1 may proceed; Stage 2 needs a corrected rationale (and preferably
   the critic's re-sign) before spend.
2. **Fix the all-unscored expected-deployed bug and mirror precedence (blocking; §3.2a).** Expected deployed index
   must be `(policyId == STOP0 || bestActIndex < 0) ? policyIndex : bestActIndex`
   (`VStopLabelCollector:288`); validate deployed index/id, then deployed STOP0 retry/exclusion, else
   `bestActIndex<0` -> `unscoredActMenus` no row, else write row. Pin partial/all-unscored, first-max tie, and
   deployed-STOP retry tests; mirror exact retry/noCaptureRetries and afterChoice-once/later-decision-ignore
   semantics.
3. **Pin Stage-1 replay exactness and schema (blocking details; §3.1/§3.2a-c).** Add Java `--out` existing-file
   refusal + test; define explicit top-level/row schema and exact gold checks (`seed0`, positions, min/max turn,
   type, forceId, rate, require, thread count, `type` field, counters identities) in validator; use double
   gap/label arithmetic; check pilot stats fields with `ddof=1` sd (not population) and 1e-6 tolerance; fix the
   pilot-JSON-vs-log/meta counter attribution in Stage 0; record exact base/diff/classpath/classes hash and the
   behaviour-neutral generator-only `stopExploreStopIndex` delta; specify replay JSON/log checks and no-write on
   failure. Correct the sampling-weight caveat (one state/capture game vs all eligible menus).
4. **Correct the Stage-1 power statement (blocking; §1.5/§3.2c).** With ~86/154 labels and sd 4.45, SE diff
   ~0.60, MDE80 ~1.67, power at diff=+1.0 is ~39-43 % two-sided-5 %, not ~50 %; joint power with
   `mean_delta_stop>=+0.5` is lower. State this and the +0.2747-informed choice of bars honestly; keep the
   pre-registered bars/seed 43120/4000 and bootstrap determinism tests.
5. **Fix the KD screen's non-STOP preservation metric/bar (blocking; §3.3a-b).** Report pooled and `count>=3`
   preservation separately; gate with a count>=3 or non-trivial multi-candidate floor (e.g. exclude count==2 from
   the denominator, or require both pooled >=0.90 and count>=3 >=0.85 — lock exact numbers before Stage 2);
   count==2 automatic rows (326/1 176 TEST) must not dilute the bar (round-23 count>=3 is 352/850=41.4 %). Define
   preservation against parent's non-STOP first-max for tolerated parent-STOP rows; label bar 7 head-fidelity
   only, not play repair; disclose TEST was inspected to motivate KD/bar and is not pristine holdout (fresh-seed
   cells are the verdict); add tests.
6. **Pin KD objective/schema/integrity (required; §3.3a-b).** Specify exact per-row masked KD loss, padding/STOP
   exclusion, row denominator, count==2 zero behavior, stop-gradient, and identical trainer/screen implementation;
   require candidate weights hash != parent in trainer and screen; add tests for padding, count==2, constant-shift
   invariance, normalization, pair/KD/total sign and independent VAL recomputation; require `--preflight`, exact
   locked args/hyperparams, staging cleanup, truthful MODEL_INFO/metrics/DONE/no ce_metrics/forward equivalence.
7. **Fix paths/ops/build truthfulness (required; §3.1/§3.4-3.5).** Enforce `C:/ares/tmp/coplan24/` prefixes for
   validator/screen outputs and exact run-root for trainer staging; update `parent_stop_preflight.py` prefixes +
   tests without writing temp dirs into frozen coplan22/23; set candidate bundle `RUN.json.commit` truthfully to
   engine base/current build (keep `zero_world_stored_commit=fb944acb`) and record source-diff/classpath/classes
   hashes consistently across gate/liveness/RANDOM/pilot/confirm/anchors; include all new test suites in the
   pre-use gate; preserve all existing stop-gate/VSTOP/Java/Python tests and frozen artefacts; keep §6 RULE ZERO
   hand-over (never an endpoint).

## The one number

**0 deployed non-STOP action changes from 498 changed non-STOP policy argmaxes** — both parent and candidate deploy
`bestCard` under `rankThis`; 326 of 1 176 candidate-non-STOP TEST rows are count==2 auto-preserved, and count>=3
preserved 352/850 = 41.4 %. Stage 1's 240 paired K=16 states remain the genuinely new information; **fix the
Stage-1 formula/schema traps, correct the power statement, and remove the false consumer-repair confound/bar
dilution before Stage 2** — then Stage 1 is signable and the search continues.
