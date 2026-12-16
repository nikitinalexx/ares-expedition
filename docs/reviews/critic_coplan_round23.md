# Review 54 - round 23: the co-planner's plan (`docs/COPLAN_round23.md`)

Adversarial critic (METHOD 27/28), round 23. Read in full: `docs/COPLAN_round23.md`; `docs/COPLAN_round22.md`;
`docs/reviews/critic_coplan_round22.md`; `docs/METHOD.md`; `docs/LEDGER.md` recent rows L762-L795; read-only
code: `OnePlySearch.java` (`search`, `rankThis`, `score`, `scoreBatch`, `valueAt`, `symmetricScore`, `logit`,
`applyOn`, `stopIdOf`, `isBusy`, `choose`), `SearchScores.java`, `AgentDecisionService.java` (`choose`,
`standardAction`), `StandardActionDecisions.java`, `BlueActionDecisions.java`, `NeuralPolicy.java`,
`ParentStopPrevalence.java`, `RelabelGreedy.java`, `SelfPlayMain.java`, `DecisionProbe.java`,
`ml/parent_stop_preflight.py`, `ml/adv_label_common.py`, `ml/train_adv_policy.py`, `ml/adv_label_screen.py`,
`ml/adv_label_collect.py`, `ml/adv_label_probe.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`,
`ml/brick_gate.py`; read-only artefacts: `C:/ares/bundles/zero_world/{RUN.json,models/policy/MODEL_INFO.json,
models/policy/STANDARD_ACTION/model.json}`, `C:/ares/tmp/coplan22/{parentstop_preflight.json,
advlabel_pilot_stats.json}`; `git rev-parse --short HEAD` and `git status --short`. No code, plan, ledger, cell,
generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES.** The plan's mechanics are mostly real and the honest staged ladder (probe filter ->
one-head fine-tune -> held-out screen -> gate/liveness/RANDOM -> 2k pilot -> 4k confirm -> anchors, RULE ZERO hand-over,
no new deployed rule/flag, self-play only, C: only) is aligned with the owner and with Review 53. However, the central
scientific premise is overstated in a way the record already knows: under `zero_world` (`symmetric=true`), `bestOfStop`
is a **raw full-observation logit** (`Math.round(logit(stopObs) * 1000f)`, `OnePlySearch:2671`) while every non-STOP
candidate score is `valueAt` -> `symmetricScore = (V(me) - w*V(oppPublic))/2` (`OnePlySearch:3253-3283, 3959-3965,
1547-1557`). `gap = bestCardScore - bestOfStop` is therefore **not** "V best ACT minus V STOP on one scale" and the label
is not "V prefers STOP" - exactly the mixed-scale caveat recorded in L605/L791 and the separate afterstate/decision-state
scale caveat in the code comment at `OnePlySearch:2860`. The plan also has blocking accounting contradictions for
deployed-STOP0 rows / `eligibleMenus` / `policyArgmaxMismatch`, a legitimate live all-act-candidates-fail menu case it
would turn into a false VOID (STANDARD_ACTION `applyOn` does not support kinds 4,5,9,10), an exact Stage-4 command that
the existing `parent_stop_preflight.py` path guard (`c:/ares/tmp/coplan22/`) refuses, a brittle zero-parent-STOP screen
VOID that contradicts its own tolerance branch, and a weak/tautological screen (precision >= 0.50 and val loss < parent
only measure fitting the V labels, with no recall/fidelity bar). Exact required changes are in §E.

---

## A. Scientific judgment: new information, mechanism, prior, owner steer

1. **What the primary creates is real but modest, and must be framed honestly.** The prior policy head has zero STOP0
   choices on count>=2 `STANDARD_ACTION` menus because of the old stop-id comparison bug, and the measured 500-game
   preflight (seed 42000; 25 283 eligible count>=2 menus; parent STOP0 0; upper95 1.1848e-4; deployed STOP0 0;
   `baseline_mode=preflight_zero_consistency`, tol 0.01) is the right evidence. The plan creates dense binary
   STOP/ACT labels from an already-deployed quantity on live self-play states, at zero playout/corpus cost, and
   fine-tunes **one** policy head `STANDARD_ACTION` (other 13 policy heads and all value/phase/mulligan bricks
   byte-identical). This is not champion/NETWORK data as teacher/corpus, not an external corpus, not raw random
   forced-STOP imitation, and not a hand-written deployed rule. It is self-play-only.
   - **It is teacher distillation of an existing critic, not new outcome data.** No terminal outcome or counterfactual
     playout is measured; the teacher is the current value ensemble's own comparison of two state encodings. That can
     still be worth testing cheaply (the policy head lacks the supervision; owner expects retraining STOP could pay),
     but it does not create new ground-truth signal and must not be sold as such.
   - **The known mixed-scale mismatch is blocking as written.** The plan says the quantity already computed is
     `bestOfStop = Math.round(logit(stopObs) * 1000f)` ("the STOP candidate's V score") and `bestCardScore` is the
     highest V score among non-STOP candidates, then defines the "V gate" as "STOP iff V(STOP) > max non-STOP V".
     That gate is not what those two numbers compute when `symmetric=true` (`zero_world/RUN.json` has
     `ares.agent.search.symmetric=true`): candidate scores use `symmetricScore(me full, opp public)`, while STOP
     uses raw `logit(me full)` through `logit`/aggregate, with no opponent term and no `/2`. The ledger already names
     this (L791: "`bestOfStop` is raw full-observation logit while candidates use `symmetricScore`; search argmax
     teacher is a mixed-scale ranking"; L605: "the candidate is `symmetricScore`-shaped and `bestOfStop` is a plain
     aggregate"). In addition, the `rankThis` comment (`OnePlySearch:2860-2862`) explicitly says V(s) and
     V(after a build / mid-action) are off one scale, which is why rankThis lets V re-rank only cards and leaves
     build-or-stop to the policy. A teacher built on the sign of that gap may be dominated by a systematic scale
     offset, not by "STOP is better"; the plan acknowledges the afterstate caveat but not the symmetric mismatch and
     labels the gap "the STOP candidate's V score" / "V prefers STOP". **Required fix in §E.1.**
   - The read-only blue diagnostic (`bestCardScore - bestOfStop` aggregate on `PERFORM_BLUE_ACTION` count>=2 ranked
     menus, STOP 65535) is cheap and useful for the RULE ZERO blue alternative, but it has the same scale caveat and
     should be labeled a diagnostic of the search quantity, not of blue STOP value. Good that it is no rows/no
     consumer/no VOID on unranked free-blue paths.

2. **Mechanism check in code.** Verified accurate parts:
   - `SearchScores` is a thread-local `(OWNER, SCORES)` pair; `put(decision, scores.clone())` stores a copy;
     `peek(decision)` is non-consuming and returns the array only for the same decision identity; `take` consumes.
     With `DecisionProbe.Hook` installed, `AgentDecisionService.choose` calls `beforeChoice` before the policy/search,
     then after the returned index calls `afterChoice` (while the action has not been applied) and skips `record`
     (so no `DecisionLogs` path calls `take`). `peek` is safe and retained on the same thread. `AgentDecisionService`
     calls `onePlySearch.choose` after `beforeChoice` returns -1; `onePlySearch.search` calls
     `SearchScores.put(decision, scores.clone())` at `OnePlySearch:2857-2859` when `!models.isEmpty()` and **before**
     the `rankThis` early returns (`2863-2922`); the zero_world value model list is nonempty (3 value bricks), so
     `peek` will be non-null for a scored `STANDARD_ACTION` count>=2 menu. `scores` has length `candidates.size()`;
     the STOP slot is assigned `bestOfStop` (line 2700-2703; `scoreBatch` leaves the STOP slot untouched because its
     `mine[stop]` is null - batch path in any case is off by default, `ares.agent.search.batch` absent/false).
     Under zero_world, `playoutTypes` is MULLIGAN only, `horizonTurns=0`, `phasePlayout` is PICK_PHASE only,
     `pairs` applies only to BUILD_CARD, `policyChoice`/`fullTypes` empty, `stopMargin=0`, `junkGate=MULLIGAN`,
     `mustBuild=false`, so for `STANDARD_ACTION` the stop score is **not** playout/horizon-adjusted and V does not
     decide STOP; the policy argmax decides STOP only through the corrected `stopIdOf` comparison. Good.
   - `StandardActionDecisions` appends STOP kind 0 once and `CANDIDATE_FEATURES=20`; `features` has length 20;
     `NeuralPolicy.choose` at temperature 0 picks first-max strict `>`; `MODEL_INFO.prev` is
     `C:/ares/runs/zero_cycle8/policy`; `STANDARD_ACTION/model.json` matches obs 1282 / cand 20 / hidden [256,128] /
     weightsCount 369157 / schemaHash `0d05f00f83333ee9` / modelHash `cb4435f2c565373b`; `RUN.json` has the exact
     16-key flag set (12 non-model + 4 model paths) and `symmetric=true`; the working tree matches the plan's dirty
     items; HEAD `3b760eeb`. One small record note: `zero_world/RUN.json`'s stored `commit` is `fb944acb`, not
     `3b760eeb`; keep `zero_world` untouched and record the new candidate's base commit/diff/build truthfully as the
     plan says (§3.5).
   - **Hook/collector behavioral safety:** `DecisionProbe.Hook.beforeChoice` calling `neuralPolicy.choose` again is a
     deterministic inference read (temperature 0; no `ScopedRandom`), `beforeChoice` returns -1 (never forces), and
     the hook must ignore `search::isBusy` inner decisions exactly as `ParentStopPrevalence` does. `afterChoice`
     retrieves `SearchScores.peek(decision)` and must not call `take`/mutate the array. `finish` must fail on a
     pending decision. These are sound, but the plan must not claim the collector itself has no observable effect
     without testing one-scores-equal/no-RNG/never-forces and preserving sentinels.

3. **Prior and owner alignment.** Prior moderate-low remains honest: the teacher has no outcome validation yet; the
   round-22 terminal-margin labels on the same decision were near zero mean (+0.275 [CI -0.274, +0.841]) with
   split-half r -0.056 and failed quality bars; round-18 listwise distillation was NO_GO (L791); old stop-gate
   substitutions were harmful (L95/L606); the V gap may be dominated by scale offset and STOP-optimal states may be a
   small tail. The owner expects retraining the player to learn STOP can be a real lever, so testing it cheaply is
   appropriate, provided bars are honest and can reject. The plan's alternatives table and §6 hand-over name concrete
   next attempts (blue V-gap teacher, owner-signed direct V-STOP search gate, lower-variance/outcome labels,
   search-amplified/teacher-quality screen, fresh own-play/corpus/architecture, explicit owner constraint change)
   and never present closure as an endpoint; RULE ZERO is satisfied. It explicitly does not smuggle the direct V-GATE
   into deployment (alternative 2 is constrained out pending owner sign); the policy-head fine-tune is the
   constraint-compliant way to test whether learning STOP pays, though it adds a student-fidelity confound that the
   screen must control (§E.5).

---

## B. Design / label / teacher / loss / screen audit

1. **Label definition and availability.** The plan's strict sign convention is internally consistent:
   `gap = bestActScore - stopScore`; `labelStop = gap < 0`; tie `gap == 0` -> ACT (STOP needs strictly higher value).
   `bestActIndex` is V's best non-STOP candidate index; under `rankThis` with the policy non-STOP, search returns
   `bestCard` = that same index, so `bestActIndex` is the deployed ACT under the parent (when policy predicts STOP0
   it instead returns the policy STOP index; the row still records V's `bestActIndex` as ACT target). That target is
   mathematically matching the deployed action and is fine for the binary pair loss, **subject to the scale fix**.
   - **Blocking mismatch:** the plan validates `scores[stopIndex] == bestOfStop` and `bestCardScore` against
     `OnePlySearch.search`'s own loop, but that only proves internal consistency of a mixed-scale quantity. Either
     capture a matched symmetric stop score read-only (recommended; see §E.1) or drop all claims that this is
     "V(STOP) > V(best ACT)" and add a pre-registered teacher-validity caveat/falsifier. Do not make
     `scores[stopIndex] == bestOfStop` stand in for teacher validity.
   - **Failed/unscoreable candidates:** `OnePlySearch.applyOn` for `STANDARD_ACTION` handles only kinds 1,2,3,6,7,8
     and returns `false` (candidate score `-Infinity`) for kinds 4/5/9/10 (INCREASE_INFRASTRUCTURE_*,
     SP_INFRASTRUCTURE_*); if all non-STOP candidates in a count>=2 menu are unscoreable, `bestCard=-1`,
     `bestCardScore=-Infinity`, and `search` returns policy (it does not throw). The plan says "no finite non-STOP ->
     increment `invalidRows` and throw loudly" and calls `bestCardScore` "finite"; that converts a legitimate (if
     rare) engine menu into a false VOID. Mirror `OnePlySearch`: accept only finite scores or `-Infinity` (reject
     NaN/+Inf as invalid); define/count `unscoredActMenus` and exclude them from rows with explicit accounting, not
     as `invalidRows`; same for the blue aggregate (missing scores counted, no throw). Tests must pin both a menu
     with some failed candidates (finite best still chosen by strict `>` first-max) and all-failed non-STOP.
   - **Tie/first-max:** `OnePlySearch`'s `bestCardScore` loop is `if (options.get(i).id() != stopId && scores[i] >
     bestCardScore)`, starting at `-Infinity`; with integer-valued milli scores (round(...) stored as float) the
     first strict maximum is deterministic. Python/Java must implement exactly this loop (not `>=`, not finite-only
     that skips a possible +Inf without explicit rejection) and test tie-to-first behavior. `gap<0` strict label and
     exact arithmetic validation (`gap == bestActScore - stopScore` within 1e-6) are fine.

2. **Collector schema, accounting contradictions, and loudness (blocking).**
   - §3.2a says on a deployed STOP0 row: "increment `deployedStop0Menus` (never pretend it was ACT; row still
     records V's `bestActIndex` as the ACT target, and the tolerance below decides whether the run is valid)." §3.2d
     liveness says: "`eligibleMenus==rows+deployedStop0Menus` consistency". These cannot both be true: if deployed
     STOP0 rows are written, `eligible=rows` (plus unscored exclusions), not `rows+deployedStop0Menus`; if they are
     excluded, §3.2a's row description is false. Choose one contract and propagate it through counters, JSON
     validation, probe liveness, trainer/screen rows, tests. Given parent preflight 0 and tolerance 0.01, either can
     work if pre-registered and coherent, but the plan cannot leave both.
   - §3.2a says count==1 STOP-only menus are "counted but not rows", yet the output JSON counters have no
     `count1StopOnlyMenus` (or similar) field. Add explicit counters (e.g. `count1StopOnlyMenus`,
     `unscoredActMenus`, `excludedDeployedStop0Menus`) and define exact identities (`eligibleMenus = rowsWritten +
     ...`). `policyArgmaxMismatch` appears in counters and is required 0, but is never defined. Define it precisely
     and test it: under `rankThis` with the fixed stop id, expected deployed index is `policyIndex` if
     `policyId == stopId`, else `bestActIndex` (the V-best non-STOP returned by search); a mismatch is either an
     implementation error or an unexpected search path. Do not define it as "deployed != policy argmax" (which is
     normally true because rankThis re-ranks non-STOP).
   - The `[VSTOP-LABEL]` line omits `policyArgmaxMismatch`, `blueMenus`, `blueScoresMissing`, and any count1 field
     that the launcher/probe validates. Emit every validated counter or specify the exact parsed subset; test zero
     and nonzero values. Define JSON representation of `blueGap` when `blueRankedMenus == 0` (null/empty/explicit
     `available:false`) and validate it in `vstop_common`; don't emit NaN/infinity/undefined means. The launcher must
     refuse existing `<out>`, `<out>.log`, and `<out>.log.meta.json` and preserve sentinels; it must allow exactly
     the legitimate `[CONFIG] ares.haltOnOutOfMemory=true` line, require all 16 bundle flags exact, no unexpected
     generator keys, `[SEARCH] one-ply on`, `[POLICY] models=14` from exact `--bundle` path, `--mode vstop`, exact
     log/JSON counters, canonical C: output, and fail nonzero on any mismatch. Tests should cover tolerated nonzero
     deployed-STOP0 events too (not only zero).
   - Malformed eligible menu handling ("otherwise loud error", missing `SearchScores.peek`, bad widths/obs/candidate
     lengths, duplicate/missing STOP0, duplicate positionKey, turn/seat invalid) as loud failure/VOID is right, with
     tests.

3. **Split, leakage, and probe/filter.**
   - Splitting by `gameKey` with `key = uint64(gameKey)*2654435761 % 1000` (60/20/20) is game-disjoint **if**
     every row of a game shares the same `gameKey` and the manifest is a sorted gameKey list with row counts and a
     canonical SHA256; that is the right anti-leakage design (positions within a game are highly correlated).
     Define the 64-bit arithmetic explicitly (Python big-int vs explicit `& 0xFFFFFFFFFFFFFFFF` on the product; the
     existing round-22 `split_key` masks the input but not the product - don't inherit an ambiguity) and share one
     helper between probe/trainer/screen. `positionKey` formula `seed*1_000_000_000L + gameIndex*1_000_000L +
     rowOrdinal` is far from long overflow at seed 43100 / games 200 / <1e6 rows per game, but add explicit checks
     for positive seed/games/ordinal, uniqueness, and deterministic row ordering (futures merged in game-index order;
     per-game decision order deterministic). Verify TEST games disjoint from TRAIN/VAL in manifest and pin exact
     split boundaries/leakage tests.
   - Probe liveness (`rows>=6000`, both seats >=500, turn<=8 / >=9 >=500, all valid, TRAIN/VAL/TEST >=500, test
     games disjoint, `deployed_stop_rate <= tol`, zero missing/invalid/mismatch) and contrast floors
     (`n_stop>=100`, `n_act>=100`, `stop_share in [0.005,0.995]`, TEST both classes >=20) are sensible pre-registered
     filters, but **add per-split class floors** (at least TRAIN and VAL both classes present, e.g. >=20 each) so
     training/selecting cannot run on a one-class split; test VOID exit1 vs FILTER_REJECT exit3 vs GO exit0 and no
     torch in probe. `--names` validation of length 1282 and indices 87/1236/1255/997 is good; D: names path is
     read-only, no D: writes.
   - **Tolerance consistency across probe/trainer/screen (blocking):** the zero-branch preflight gives an upper95 of
     1.185e-4, not proof of zero. The collector allows `deployed_stop_rate <= tol` (1%), including tolerated
     nonzero deployed-STOP0 rows if rows are written. But the screen plan says `parent predicted STOP count != 0`
     (and trainer likely inherited "parent predicts non-STOP on every TEST state") is **VOID exit 1**. With a
     tolerated nonzero rate near the bound, a 10k-row collection or 2k TEST split can legitimately contain a parent
     STOP prediction and then VOID late after training. Align with the tolerance/baseline branch: use a
     pre-registered rate tolerance check (e.g. `parent_pred_STOP_rate <= tol`, and report/filter those rows
     consistently per the chosen contract) rather than exact-zero VOID; tests must pin tolerated nonzero and
     over-tolerance behavior. It is a consistency/Java-Python check, not independent proof the parity fix is a
     no-op.

4. **Trainer / loss / export.** The binary pair objective `z = logit(stopIndex) - logit(bestActIndex)`,
   `loss = mean(logaddexp(0,z) - y*z)` with `y = 1[gap<0]`, real-`count` candidate masking, TRAIN-only fit,
   VAL-only epoch selection, TEST never used, frozen parent mean/std, staging atomic move, `--out` refusal, model
   metadata preservation, 13 non-target head byte equality, truthful `MODEL_INFO` (`prev=C:/ares/runs/zero_cycle8/
   policy`, 9 laps preserved), `vstop_metrics.json` + `DONE`, no `ce_metrics.json`, forward equivalence <=1e-4, and
   deterministic CPU seed are all the right contract and match `train_adv_policy.py`/`phase_model` patterns.
   - Note and keep the plan's caveat: this is a binary STOP-vs-best-deployed-nonSTOP loss, **not** an argmax
     guarantee over all policy logits. At play the corrected search returns STOP only if STOP is the policy's
     first-max argmax over all real candidates; the screen must compute actual strict-first-max predictions over
     real candidates (not z>0), and should report the actual STOP rate / flips / precision / recall vs labels and
     not claim "trains the STOP argmax". `bestActIndex` need not be the policy's argmax non-STOP; a candidate can
     fit z but still never emit STOP as argmax (screen must be able to NO_GO that, as planned).
   - Require metrics/hash verification: trainer records parent/candidate `weightsSha256`, `heads_tree_hash`,
     label file SHA256, shared split manifest (splits + sha), modelHash/schemaHash/obs/cand/hidden/clip/weightsCount,
     parent/candidate val losses; screen independently recomputes VAL binary BCE loss with `numpy_forward` on the
     same TRAIN/VAL split and same labels (require match within 1e-3), rejects stale/mismatched metrics as VOID,
     verifies 13 non-target heads byte-identical and parent frozen mean/std bytes preserved, and validates
     `vstop_metrics.json` schema (not just existence). Tests should cover synthetic models, padding-masked loss
     equality (adding padded candidates does not change logits/loss), labels/ids bounds, tie/gap signs, no-op
     target weights refusal, and late-export failure cleanup.
   - Locked hyperparameters (`seed 1, epochs 10, lr 1e-3, weight_decay 1e-2, batch 64`) must be rejected loudly if
     changed (METHOD 4), with defaults/args exact and tests. Record `trainer`, objective, labels path, gap threshold
     0, hyperparams, split manifest, history, best epoch, parent/candidate val losses, `stop_share`/gap stats in both
     `MODEL_INFO.json` and `vstop_metrics.json`. Omitting stale `ce_metrics.json` and preserving `prev` 9 laps must
     be asserted, along with `policy_prev_guard`/gate checks. Stage 1 must not alter `zero_world` or `served`; bundle
     copy happens in Stage 4 only after screen GO.

5. **Held-out screen is currently weak/tautological (blocking).** `candidate_val_loss < parent_val_loss`,
   `candidate_stop_rate in [0.02,0.50]`, `n_pred_STOP >= 20`, `precision_vs_vlabel >= 0.50` are not enough to
   establish that the head learned a usable STOP gate, and none tests teacher validity:
   - The val-loss comparison is against a parent never trained on these binary labels (almost any fine-tune that fits
     the labels should lower val loss; no margin/effect size or early-stopping sanity is required).
   - `precision_vs_vlabel >= 0.50` is trivially satisfied if the teacher stop share is ~0.5; if the teacher stop share
     is tiny, it rewards an overly conservative head with near-zero recall, which can pass while changing almost no
     decisions (the stop_rate [0.02,0.50] floor only bounds the candidate's own rate, not recall). There is no recall,
     F1, teacher agreement/AUC, calibration, or actual flip-vs-parent report in the gate. State explicitly that the
     screen measures **imitation of the V-gap label only**, not play strength; a GO licenses only the Stage-4 cell;
     a screen NO_GO closes the recipe (not the teacher), and the direct V-gate remains untested pending owner sign.
   - **Required pre-registered sharpening now (before data):** report on TEST the teacher stop share, candidate
     predicted-STOP count/rate, precision, recall, F1/agreement, actual first-max flip count vs parent, and
     precision/recall by seat/turn/action-kind diagnostics; gate additionally on a non-trivial recall floor and
     precision floor above the trivial base rate (e.g. recall >= 0.20 and precision >= max(0.50, teacher stop share
     + 0.10) or a locked F1 improvement, with exact numbers chosen before collection), and on a minimum actual
     argmax STOP/flip count. Keep the exact test truth table and strict first-max tie-break. Do not tune these bars
     after seeing probe/screen data.
   - **Teacher validity / falsifier:** the plan does not correlate V-gap sign with real paired outcome deltas
     before training; the round-22 labels give context (mean +0.275 CI includes 0, sign agreement .371) but are
     not the same states/schema. Given that, the honest falsifier is the pre-registered staged ladder: (1) probe
     contrast floors (no degenerate teacher), (2) screen fidelity (the candidate truly implements the V gap on
     held-out games, not a no-op/random head), (3) 50-game candidate liveness (`deployedStop0Menus > 0` after the
     fixed stop gate, candidate actually returns STOP0 into the engine), (4) 2k pilot and 4k confirm/anchors with
     locked PASS/NULL bars. Make the plan say explicitly that Stage 4 is the first outcome-validity test of this
     teacher, and that a cell NULL after a fidelity-passing screen+liveness rejects the V-gap teacher (while a
     screen NO_GO rejects only the binary pair recipe). If the team wants teacher validity before any training/cell
     spend, add a small pre-registered paired-outcome check on a stratified sample of collected states (distinct
     seed, K=4/8, sign/direction diagnostic, time-boxed inside Stage 2/3); at minimum the plan must not spend the
     confirm/anchors without a fidelity-passing screen and liveness.

6. **Pilot/confirm bars, semantics, cost.**
   - `league_run.py --games 1000 --swap` plays 1000 games per direction = 2000 pooled; confirm `--games 2000
     --swap` = 4000 pooled; matches the plan's "pooled = 1 000/direction" wording. The pilot GO_TO_CONFIRM condition
     (`pooled >= 50.5%`, CI low > 48.0%, swap gap <=5, 0 failed) is a weak screen that will pass a substantial
     fraction of true-null candidates, but the locked 4k confirm (`PASS >= 52.0% AND CI low > 50.0%`, `NULL <
     51.5%`, explicit band/repeat combined-8k and fresh-seed 43110 confirm) has teeth and 4k SE ~0.79 pp is credible.
     State the null-pass probability honestly and do not describe pilot GO as evidence; confirm is the verdict. The
     fresh-seed 43110 confirm and anchors on PASS match the round-22 design and prior rulers (58.6% vs NETWORK 4k,
     43.24% vs champion bricks 4k/dir at seed 0, champion forward strict no gate-off, reverse ruler-side gate-off
     only as L765 declares). No `--extra-mask` on this candidate cell; no `--gate-off` on candidate cell; one cell at
     a time; no generation/training during a cell; seeds 43103/43104/43105/43110/18101/0 recorded; start confirm only
     if pilot GO and elapsed <=5:15; 6h box with hand-off of remainder to next signed step.
   - Disk/labels size estimate ~100-150 MB for ~10k rows×1282 floats is plausible; record actual bytes. No
     raw/pack/new corpus; only labels/logs/JSON/meta, run (~<50MB), bundle copy (<50MB); keep labels/run/bundle as
     evidence; never delete models/bundles/live packs; C: only; D: names read-only; `disk_audit.py` first on any
     space refusal. Good.

---

## C. Commands / paths / exactness / tests

1. **Blocking launcher path defect:** `ml/parent_stop_preflight.py` has
   `ALLOWED_OUTPUT_PREFIX = "c:/ares/tmp/coplan22/"` and its `validate_log` requires `--mode parentstop`. The plan
   runs it in Stage 4 with `--out C:/ares/tmp/coplan23/vstop_liveness.json` and `--bundle
   C:/ares/bundles/zero_world_vstop`; it will refuse the path before running unless the plan explicitly updates the
   launcher (constant/tests/new launcher for coplan23) or writes to a permitted path. Also the liveness requirement
   lists `byType.STANDARD_ACTION.parentStopArgmaxMenus > 0`, which counts count==1 STOP-only menus (always huge and
   trivially satisfied even by a no-op candidate); require the real count>=2 liveness fields
   `parentStop0Menus/top-level > 0` and `deployedStop0Menus/top-level > 0` (or their byType count>=2 equivalents) and
   `countGe2Menus > 0`; candidate `RUN.json` exact 16 flags/no generator keys and `[POLICY] models=14` path checks.
   Update Stage 0 absence list/tests and pre-use gate to include the launcher change.
2. **Stage 0 / command checks:** Plan's 16 flags match actual `zero_world/RUN.json`; model hashes/meta paths checked
   match actual files; `MODEL_INFO.prev` matches; preflight JSON fields match (`eligibleMenus 25283`, `parentStop0Menus
   0`, `deployedStop0Menus 0`, upper95 1.1848e-4, baseline_mode). Note the stored `zero_world` commit is `fb944acb`
   while repo HEAD is `3b760eeb`; keep `zero_world` untouched and record candidate base commit/diff/build truthfully.
   Existing `std` 18+1 Python suites and targeted Java tests are listed; include the new tests in the pre-use gate
   before Stage 3/4 and keep `test_stop_gate_source_guard.py` + `StandardActionStopGateTest` +
   `ParentStopPrevalenceTest` + stop-gate regression tests green. `vstop_collect.py` must reject existing out/log/meta
   before writing anything (including sentinels and meta), canonical C: under `C:/ares/tmp/coplan23/` only, allow
   only `[CONFIG] ares.haltOnOutOfMemory=true` extra line, require exact `--mode vstop`, `[SEARCH] one-ply on`,
   `[POLICY] models=14` exact bundle path, exact log/JSON cross-checks and tolerance; probe/screen/trainer output path
   guards and no-torch probe; trainer refuses existing out/staging and cleans staging on all failures including late
   export.
3. **Trainer/screen exactness:** check all of §B.4 contract in code/tests; screen must load both parent/candidate
   heads with metadata checks, recompute val loss independently, verify label SHA/manifest/shared game sets, weights
   and tree hashes against loaded dirs, 13 non-target byte equality, parent frozen buffers, reject stale metrics as
   VOID exit1, and map quality failures to NO_GO exit3 / GO exit0; all failures non-zero and no partial bundle.
   `vstop_metrics.json` schema should be validated (not just existence); `MODEL_INFO.json` must be truthful
   (trainer `train_vstop_policy`, objective, labels path, gap threshold 0, hyperparams, split manifest, history,
   parent/candidate val loss, prev 9 laps, no stale ce_metrics) and preserve schema/modelHash/obs/cand/hidden/clip/
   weightsCount; forward equivalence <=1e-4; 13 non-target heads byte-identical. Tests no mocking/Assumptions skip.
4. **Bundle/gate/cell/anchor exactness:** bundle `zero_world_vstop` copy only `STANDARD_ACTION` head + MODEL_INFO/
   vstop_metrics/DONE, update `built_from.policy`, keep non-model flags equal zero_world and exact 16 keys, keep all
   four model-path flags self-contained, record base commit/diff/build/classpath, never touch zero_world; gate command
   no `--gate-off`/no `--extra-mask`, require COMPARABLE + 3 distinct value corpora/volumes/own-rows/lineage 9/laps 9;
   RANDOM 200-game candidate+base sanity within 5 points (note both near ceiling so this is a bug check only); pilot
   and confirm commands/seeds/out paths/pkg names and `[LEAGUE] net counts [3,3]`, `failedGames=0`, swap gap <=5,
   both gates comparable, same compiled build/classpath; confirm strict no `--gate-off`; champion anchor reverse uses
   ruler-side `--gate-off` only as declared; anchors recorded under fixed build; no deploy/push/main/served edit.
5. **RULE ZERO:** §6 names concrete next attempts and no closure endpoint; every rejection (probe FILTER_REJECT,
   screen NO_GO, PILOT_STOP, NULL/band/confirm fail) states what is closed and what remains / next smallest thing.
   Keep that; explicitly note a screen NO_GO closes the binary-pair recipe and does not test the V-gate teacher, and
   that the owner sign requirement for the direct V-STOP search gate is a constraint change (alternative 2) with
   its prior/cost, not a silent endpoint.

---

## D. What the plan gets right

- Correctly identifies the live missing supervision (parent NEVER predicts STOP0 on count>=2 `STANDARD_ACTION`
  menus; preflight 0/25,283 with upper95 bound) and the one-head small-consumer design; self-play only; no corpus/
  pack/merge; C: only; no models/bundles deletion; no new deployed flag/rule; pure Java inference unchanged.
- Verifies and uses `SearchScores.put`/`peek` correctly in principle: thread-local non-consuming peek; publication
  before `rankThis` early returns; scores include the STOP slot at its index; zero_world `rankThis=true`, no
  playout/horizon STOP adjustment for `STANDARD_ACTION`, policy is the STOP decider; hook ordering in
  `AgentDecisionService` supports capture in `afterChoice` on the same decision without altering behavior; calling
  `neuralPolicy.choose` in `beforeChoice` is deterministic and non-forcing; hook ignores search-busy decisions.
- Good strict sign convention (`gap = bestActScore - stopScore`, strict `<0` STOP, tie ACT), game-disjoint split
  by gameKey/manifest, pre-registered probe contrast floors + VOID/FILTER_REJECT/GO codes, one-head warm-start with
  frozen buffers/13 byte-identical heads/metadata preservation/atomic export/refusal tests, held-out recomputed val
  loss screen, liveness requirement that candidate actually returns STOP0 via fixed search, RANDOM sanity, swap
  pilot/confirm with exact PASS/NULL/band/fresh-confirm boundaries, anchors and 6h box, disk/retention plan, and
  thorough RULE ZERO hand-over.

---

## E. Required changes before implementation (blocking unless marked optional)

1. **Fix the mixed-scale teacher premise (blocking; §1.3/§1.4/§2/§3.2a/§3.2d/§5).** Under `zero_world`,
   `symmetric=true`, so `bestOfStop`/`scores[stopIndex]` is raw full-observation `logit(stopObs)` while non-STOP
   candidate scores are `valueAt` -> `symmetricScore = (V(me)-w*V(oppPublic))/2`; `bestCardScore - bestOfStop` is a
   known mixed-scale quantity (L605/L791), and the code comment at `OnePlySearch:2860` separately warns stop/afterstate
   scales differ. Do not describe the gap as "V(STOP) vs V(best ACT)" or "V prefers STOP" without fixing it.
   **Preferred fix:** add a behavior-neutral read-only diagnostic method (or collector access) that computes the
   matched symmetric STOP score with the same nets/aggregation and the opponent public observation at the decision
   state (`symmetricScore(stopObs, buildPublic(game, opponent))`), record both raw `bestOfStop` and matched
   `symmetricStopScore`, and use `gap = bestActScore - matchedStopScore` for `labelStop = gap < 0` when
   `symmetric=true` (with `symmetric=false` fallback = raw logit); pin in tests that `OnePlySearch.search` live
   decisions/scores and existing stop-gate tests are unchanged. If the team instead keeps the raw `bestOfStop` gap,
   relabel the teacher everywhere as the existing mixed-scale search gap (never "V preference"), remove the
   score-equality claim as teacher validation, and add a pre-registered teacher-validity/outcome falsifier before
   spending the cell/confirm (small paired K=4/8 outcome diagnostic on stratified states or explicit staged cell
   plan with fidelity checks). In either case report both raw and matched gap distributions in the probe, disclose
   the afterstate/decision-state distribution-shift bias, and record the blue diagnostic under the same caveat.

2. **Handle legitimate failed/unscoreable non-STOP candidates and mirror `OnePlySearch`'s exact score loop
   (blocking; §3.2a/§3.2d).** `OnePlySearch.applyOn` supports only `STANDARD_ACTION` kinds 1,2,3,6,7,8 and returns
   `false` -> `-Infinity` for kinds 4,5,9,10. A count>=2 menu with all non-STOP candidates unscoreable yields
   `bestCard=-1`, `bestCardScore=-Infinity`, and `search` returns policy (no throw). Replace the plan's
   "no finite non-STOP -> invalidRows + throw loudly" with exact mirroring: accept finite scores or `-Infinity`
   only, reject NaN/+Infinity as invalid; compute `bestActIndex` by the same strict-`>` loop (or explicitly reject
   any nonfinite other than `-Infinity`); count and exclude all-unscored menus (e.g. `unscoredActMenus`) without
   VOID, with accounting identities and tests for partial-failure and all-failure menus. Define whether blue
   missing scores are counted/excluded (no throw on unranked free-blue paths).

3. **Make collector/probe accounting and counters coherent (blocking; §3.2a/§3.2c/§3.2d).** Resolve the
   contradiction between "deployed STOP0 row still written with bestActIndex target" (§3.2a) and
   "`eligibleMenus == rows + deployedStop0Menus`" (§3.2d). Choose one pre-registered contract (rows written for
   deployed-STOP0 states or excluded from rows) and propagate exact identities to JSON/counters/log/probe/trainer/
   screen/tests. Add missing counters (`count1StopOnlyMenus`, `unscoredActMenus`, exclusion counter if any), define
   `policyArgmaxMismatch` precisely (e.g. expected deployed index under `rankThis` is `policyIndex` if
   `policyId == stopId` else `bestActIndex`; any deviation is loud/VOID) and test both zero and nonzero cases; define
   `blueGap` JSON for zero ranked blue menus; make `[VSTOP-LABEL]` emit every validated counter (or specify the exact
   parsed subset) and cross-check log against JSON. Add tests for tolerated nonzero deployed-STOP0 events if rows can
   contain them. Also add per-split (TRAIN/VAL as well as TEST) class-presence floors in the probe/filter before
   training.

4. **Align zero-parent-STOP checks with the tolerance/baseline branch (blocking; §3.2d/§3.2e/§3.2f).** The preflight
   zero bound is 1.185e-4, not proof of zero; the plan allows `deployed_stop_rate <= tol` (1%) but the screen makes
   any parent STOP prediction on TEST a VOID exit1 (and the trainer may inherit "parent non-STOP on every TEST
   state"). With a tolerated rare parent STOP0 this can VOID late after training. Pre-register a rate-tolerant check
   (`parent predicted STOP rate <= tol`, report counts and filter/exclude consistently with item 3) instead of exact
   zero VOID in trainer/screen, and test tolerated-nonzero vs over-tolerance branches; keep it explicitly labeled a
   Java/Python consistency check, not independent proof the parity fix is a no-op.

5. **Strengthen the held-out screen from tautological imitation to usable-gate fidelity and state its scope
   (blocking; §3.2f/§3.3/§3.4/§5).** Report and gate on teacher stop share, candidate TEST predicted-STOP count/rate,
   precision, recall, F1/agreement, actual first-max strict-argmax STOP/flip count vs parent, and diagnostics by
   seat/turn/action kind; add pre-registered non-trivial fidelity bars (e.g. recall floor and precision floor above
   the trivial base rate / F1 improvement, exact values locked before data) in addition to val-loss improvement,
   stop_rate [0.02,0.50], and n_pred_STOP floor, with tests for sparse-stop/over-conservative/synthetic truth
   tables. State explicitly that the screen measures imitation of the V-gap labels only, that GO licenses only the
   Stage-4 cell, that screen NO_GO closes the recipe not the teacher, and that liveness + pilot/confirm cell is the
   first outcome-validity falsifier (or add a small pre-registered paired-outcome teacher check on stratified states
   before training/cell if spending the cell blind is unacceptable). Do not oversell the binary pair loss as training
   the argmax STOP; actual first-max behavior is the screen result.

6. **Fix the Stage-4 liveness command and check real count>=2 liveness (blocking; §3.4/§3.5).**
   `ml/parent_stop_preflight.py` hard-codes `ALLOWED_OUTPUT_PREFIX = "c:/ares/tmp/coplan22/"` and `validate_log`
   expects `--mode parentstop`, so the planned `--out C:/ares/tmp/coplan23/vstop_liveness.json` will be refused.
   Explicitly include the launcher update (prefix/coplan23 or a new launcher with tests) in Stage 1/pre-use gate and
   the Stage 0 absence list; run the 50-game candidate liveness and require `countGe2Menus > 0`, top-level
   `parentStop0Menus > 0`, and top-level `deployedStop0Menus > 0` (not `parentStopArgmaxMenus`, which counts
   count==1 STOP-only menus and is trivially positive); also assert candidate `RUN.json` exact 16 flags/no
   generator keys and `[POLICY] models=14` path. Test launcher path refusal/pass and nonzero liveness checks.

7. **Exact trainer/screen/export/tests corrections (required; §3.2e/§3.2f/§3.2b).** (a) Keep the locked
   hyperparameters exact-checked with loud refusal and include schema validation of `vstop_metrics.json` in the
   screen (not existence/hash only: verify label file SHA256, shared split manifest/game sets, weightsSha/tree hashes,
   parent/candidate val losses, modelHash/schemaHash/obs/cand/hidden/clip/weightsCount, 13 non-target hashes, frozen
   buffers, truthful `MODEL_INFO` prev 9 laps, no stale `ce_metrics.json`, forward equivalence <=1e-4, staging absent
   on every failure including late export, `--out` refusal). (b) Define the split-key arithmetic explicitly and use
   one shared helper (no cross-language product-wrap ambiguity), with deterministic ordering/positionKey/gameKey
   uniqueness/overflow checks and tests for exact split boundaries/manifest SHA256/game-disjointness. (c) Ensure
   `vstop_collect.py` exact log checks allow only the legitimate `ares.haltOnOutOfMemory=true` extra config line,
   require exact `--mode vstop`, `[SEARCH] one-ply on`, `[POLICY] models=14` exact bundle path, all 16 `[CONFIG]`
   flags, no generator/unexpected keys, refuse existing out/log/meta preserving sentinels; establish C:-only
   canonical paths for every writer; keep probe/screen numpy/no-torch and no Assumptions skips. (d) Confirm the
   existing `STANDARD_ACTION` metadata/hashes and record `zero_world` commit `fb944acb` vs repo HEAD `3b760eeb`
   truthfully; keep `zero_world` untouched and record candidate base commit/diff/build/classpath in gate/cell logs.

8. **Exact commands/bar wording and RULE ZERO clarity (required clarification; §3.5/§4/§5/§6).** State plainly that
   `GO_TO_CONFIRM` at 2k is only a weak screen (roughly coin-flip pass under a true null at the SD scale) and confirm
   is the verdict; keep the exact `51.5/52.0/CI-low-50.0` band/repeat/combined-8k/fresh-seed-43110 corners and
   `--games` semantics (`--swap` = per-direction); note RANDOM 200-game within-5-point check is a bug sanity near
   ceiling only; keep the 6h box/time-boxes, one cell at a time, no generation/training during cell, no
   `--gate-off`/`--extra-mask` on candidate cell, confirm strict no gate-off, reverse ruler-side gate-off only as
   L765 declares, no deploy/push/main/served edits, no model/bundle/live-pack deletions, no D: writes; and ensure
   every FILTER_REJECT/NO_GO/PILOT_STOP/NULL/confirm-fail statement names the next attempt (including that a screen
   NO_GO does not test the V-gate teacher and owner sign is required for the direct V-STOP search gate).

---

## The one number

**Not 0 - the scale gap is not zero.** Under `zero_world` (`symmetric=true`), `bestOfStop` (raw full-observation
`logit`, `OnePlySearch:2671`) and candidate scores (`symmetricScore=(V(me)-w*V(oppPublic))/2`, `3253-3283/3959-3965/
1547-1557`) are on different scales; the plan's step "STOP iff `bestCardScore - bestOfStop < 0`" is therefore not the
claimed matched V comparison (and the rankThis comment at `2860` separately warns the afterstate scale differs). Fix
the teacher quantity or relabel/validate it honestly, repair the deployed-STOP0/failed-candidate accounting and the
coplan22 path guard, and strengthen the imitation-only screen with recall/fidelity bars and tolerance-consistent
parent-STOP checks - then this is signable. (The data verify: `zero_world` exact 16 flags with `symmetric=true`,
`MODEL_INFO.prev`/`STANDARD_ACTION` metadata match; `SearchScores.peek` is non-consuming thread-local and published
before the `rankThis` early returns; `applyOn` lacks STANDARD_ACTION kinds 4/5/9/10; `parent_stop_preflight.py`
prefix is `c:/ares/tmp/coplan22/`; `ParentStopPrevalence` preflight 0/25,283 parent STOP0, upper95 1.1848e-4.)
