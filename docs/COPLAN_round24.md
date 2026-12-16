# COPLAN round 24 (revised after Review 55) - the zero lineage: outcome-validate the matched V-STOP teacher on the existing 240 paired-world states, then (only if it passes) self-play-feedback relabeling and one-head STOP retraining for the live STOP-rate/feedback shift, 16/12

Co-planner proposal for the adversarial critic, revision of `docs/COPLAN_round24.md` after Review 55
(`docs/reviews/critic_coplan_round24.md`; every blocking change §E1-7 is incorporated below). This plan is built jointly
with the main agent for round 24 under the owner's self-play-only, new-information-first, pilot/filter-before-spend rules.
No code, ledger, cell, generation or training was edited or started by the co-planner; this file is the only write.
Read for this plan: `docs/WHAT_IS_TRUE.md`, `docs/METHOD.md`, `docs/NOW.md`, `docs/DESIGN.md`, `docs/COPLAN_round23.md`,
`docs/reviews/critic_coplan_round23.md`, `docs/reviews/critic_coplan_round24.md`, ledger rows L762-L796 (especially
L787-L796), and read-only code/artefacts listed in Review 55. Read-only inspection confirms: `zero_world` exact 16 flags
with `symmetric=true`; `advlabel_pilot.json` is a bare 240-row list; its `noCaptureRetries=7` and
`rejectedDeployedStopPositions=0` live in the pilot log/meta; `vstop_labels.json` sha256
`904f0850bd419eb4809847ca6cb7eee1f1ebe282fac392a206b92d634e6ba64b`; repo HEAD `a181b59b`; stored `zero_world.commit`
`fb944acb`.

**Withdrawn from the first draft:** the KD "consumer-repair" Stage 2 and its 42.3 % confound premise are removed. Under
`zero_world`'s exact flags (`rank=true`, empty `policyChoice`, empty `fullTypes`, `stopMargin=0`, pilot log
`rankOnly true`), `OnePlySearch.search` returns `bestCard` for every non-STOP policy argmax, so all 498 changed non-STOP
policy argmaxes deploy the identical V-best non-STOP action; only STOP0 changes play. The KD target was an unused policy
distribution, could not repair the pilot loss, and is not retained. Stage 2 below is replaced by a distinct
self-play-feedback mechanism aimed at the measured live STOP-rate/state-feedback shift.

## 1. State read, new information, mechanism, prior

1. **Best and rulers unchanged.** `zero_world` (zero lineage cycle 9, exact 16 flags) is **58.6 % [57.1, 60.1]** vs
   NETWORK at 4 000 (L762) and **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765); served
   champion 66.3 %. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Recent nulls: true-mask
   variants L787-L790; policy listwise distillation NO_GO L791; forced-STOP corpus FILTER_REJECT L792; league corpus vs
   `zero_cycle8` FILTER_REJECT L793; paired STOP/ACT terminal-margin labels FILTER_REJECT L794/L795; round-23 matched
   V-STOP teacher learned imitation but the locked 2 000-game pooled pilot was **PILOT_STOP** (L796): candidate
   `zero_world_vstop` **48.70 %** vs `zero_world` (forward 49.85 % [46.76, 52.94], reverse 47.55 % [44.47, 50.65], gap
   2.3 pts, 0 failed) below the pre-registered GO_TO_CONFIRM point >= 50.5 & CI low > 48.0; no confirm, no anchors.
2. **What round 23 actually created.** 200 zero_world self-play games seed 43100 produced 9 982 `STANDARD_ACTION`
   count>=2 rows (stop 3 623 = 36.30 %, act 6 359; matched gap mean +516.4/median +547.7; raw gap mean +68.8; blue
   ranked 13 851, matched stop-gap 4 831 = 34.9 %). One-head pair-loss fine-tune (`seed1 epochs10 lr1e-3 wd1e-2
   batch64`) reached val loss 0.362 vs parent 16.608; TEST fidelity GO (1 923 rows: teacher share .3781, candidate STOP
   747 = .3885, precision .7363, recall .7565, F1 .7463, flips 747). Real liveness (50 games seed 42100): candidate
   STOP0 **3 016 / 5 416 eligible = 55.7 %** (parent 0). The repaired stop gate executes STOP into the engine. Yet the
   pilot read 48.70 %.
3. **Read-only check of the 42.3 % non-STOP policy-argmax change - behaviourally inert, not a pilot confound.**
   Recomputed from the exported `STANDARD_ACTION` heads on the 1 923 TEST rows: parent STOP 0, candidate STOP 747,
   both non-STOP 1 176, non-STOP argmax changed 498 (42.3 %), preserved 678 (57.65 %). But under `zero_world`'s exact
   flags, `OnePlySearch.search:2863-2922` has `rankThis=true` for `STANDARD_ACTION`: policy argmax == STOP0 -> STOP0;
   policy argmax == any non-STOP -> returns `bestCard` (the V-best non-STOP), **not** the policy's non-STOP argmax;
   only if `bestCard < 0` (all non-STOP `-Infinity`) does it return the policy, and the round-23 labels had
   `unscoredActMenus=0/9 982` (all-unscored edge not observed in live play). Thus all 498 changed non-STOP argmax rows
   deploy the **same V-best non-STOP action** as the parent; value nets and search are unchanged, only the
   `STANDARD_ACTION` policy head differs. The 42.3 % change is head-internal on a distribution the deployed search does
   not use for non-STOP actions; it cannot explain any of the pilot's -2.3-point loss. Disclosed context: of the 1 176
   candidate-non-STOP TEST rows, **326 are count==2** menus (one non-STOP candidate -> automatic preservation); on the
   850 genuine multi-candidate TEST rows preservation was **352/850 = 41.4 %**. The real behavioural differences are
   (i) STOP0 is emitted on ~38.9 % of TEST rows / 55.7 % of liveness menus and (ii) the resulting self-play
   state-feedback shift. No "consumer repair" claim is made anywhere; the withdrawn KD idea is not in this plan.
4. **The teacher's outcome validity has never been tested on paired worlds.** Round-22's
   `C:/ares/tmp/coplan22/advlabel_pilot.json` is a **bare list of 240 rows** (positionKey 4110001..4110240), each with
   K=16 shared determinized worlds and paired terminal-margin deltas `delta_i = mean(stopWorlds_i) - mean(actWorlds_i)`,
   where STOP is forced id 0 and ACT is the deployed V-best non-STOP candidate (preflight zero: parent never chose STOP;
   deployed-kind histogram only scoreable kinds {1:5, 2:34, 3:86, 6:64, 7:19, 8:32} summing 240). Overall mean
   `+0.2747395833`, state sd **ddof=1 = 4.453468079959885** (population sd 4.444180336628435 - must not be used),
   median 0, 42/240 zero-delta, CI [-0.274, +0.841]. The V-gap was never computed on those states. The captured
   observations/menu features/deployed choices allow an exact deterministic replay of the same 240 capture games
   (same `seed0=4110000`, per-position capture seed `seed0+i+1`, attempt stream
   `new Random(seed*1_000_003L+attempt)`, hook RNG `new Random(seed*31+attempt)`, target turn
   `1+nextInt(20)`, `rate=1.0`, minTurn=1, maxTurn=20, type `STANDARD_ACTION`, `forceId=0`, `require=any`; no playouts
   needed). **Sampling-weight caveat:** round-22 captures **one** state per capture game at a random target turn,
   whereas round-23 labels capture **all** eligible menus per game (one seed43100 game yields ~50 eligible menus), so
   Stage 1's 240 states are not a fully representative sample of the round-23 label distribution; they are the exact
   paired-outcome test available at zero cost and are independent of the seed43100 training labels. **Code history
   truth:** pilot-era tree `fcb395c6 -> 3b760eeb` includes one generator-only `stopExploreStopIndex` change, inert under
   `zero_world` flags; `3b760eeb -> a181b59b` contains only the read-only `diagnosticMatchedStopScore` accessor,
   `VStopLabelCollector`, `--mode vstop` and tests, none called by live search. The validator's exact 240-row drift check
   is the real guard; any drift is VOID.
5. **What is genuinely new.** (i) **Stage 1:** the first outcome-validity test of the matched V-gap STOP teacher on
   paired K=16 terminal-margin states that are the exact STOP-vs-best-ACT comparison for those states; cheap read-only
   replay (~1-3 min of capture games), no new corpus/pack/cell; can reject in under an hour. (ii) **Stage 2 (only after
   Stage 1 GO):** new self-play **label data on the state distribution created by the round-23 STOP-emitting candidate
   itself** (`zero_world_vstop` self-play, zero lineage, allowed self-play only), recording all eligible
   `STANDARD_ACTION` count>=2 menus **including deployed STOP0 rows** (which round-23's collector excluded), plus a
   one-head retrain warm-started from `zero_world_vstop` and tested by probe/screen/liveness/cell. This directly targets
   the actual measured failure - STOP-rate/self-play state-feedback shift - rather than an inert distribution. Not new:
   no new raw corpus/pack/merge, no external/champion/NETWORK data/teacher/corpus, no new deployed flag/hand rule, no
   terminal-outcome ground-truth training set.
6. **Prior: low-moderate, with cheap rejection.** Positive: eligible STANDARD_ACTION decisions are frequent (25 283
   count>=2 menus/500 games in preflight); stop-id fix live and regression-tested; Stage 1 directly tests the teacher
   and can reject; Stage 2 uses new data from the changed behavior, and deployed STOP0 is genuinely live. Negative:
   round-22 pair delta mean is near zero and noisy; Stage 1 has low power at N=240 (see §3.2c); old stop-gate
   substitutions harmful (L95/L606); the round-23 candidate is weaker (48.70 % pilot) and one DAgger-style iteration
   may not fix a feedback loop; teacher outcome validity is measured on zero_world capture states, not directly on
   candidate-shifted states; same STOP head/teacher fixed point risk (METHOD 17). Stage 2 probe/screen/liveness/cell can
   reject at each rung. No closure is an endpoint (RULE ZERO §6).

## 2. Ranked alternatives

| # | candidate | new info / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Stage 1 outcome-validation replay of the 240 round-22 paired K=16 states -> only if GO: Stage 2 self-play-feedback DAgger STOP relabeling under `zero_world_vstop` (new labels incl. deployed STOP0 rows) + one-head retrain warm-started from `zero_world_vstop` -> gate/liveness/RANDOM/2k pilot/4k confirm/anchors (THIS PLAN)** | Stage 1 exact read-only replay + matched V-gap join + locked bars; Stage 2 new self-play labels on candidate's own shifted state distribution (seed 43200, 200 games, ~80 s collection) directly address STOP-rate/feedback shift; one target head only, other 13 heads/value/phase/mulligan byte-equal; no new corpus/pack; C: only. | Stage 1 ~30 min (instrument+tests+2-5 min run); if GO Stage 2 ~75 min (Java collector+tests+Python stack+80 s collect+train/screen), Stage 3-4 ~2-3 h; artifacts <200 MB; **prior low-moderate**. | **PRIMARY.** Cheap falsifier of teacher validity, then a mechanism aimed at the real live STOP-rate/feedback shift; honest staged rejection. |
| **2** | **Direct V-STOP search gate (`bestActScore - matchedStopScore < 0` in `OnePlySearch`)** | No training, one deployed behavior flag/threshold using matched gap; tests search mechanism itself. Requires explicit **owner sign** (new deployed hand-written gate/flag; constrained out of primary); historical stop-gate harm (L95/L606), afterstate scale caveat; inherits teacher unless Stage 1 validates it. | ~1-2 h implementation/tests + cell; **prior low-moderate**; owner sign required. | Named immediate alternative/follow-up with owner sign; run Stage 1 validation first. |
| **3** | **Blue STOP gate via matched V-gap teacher (`PERFORM_BLUE_ACTION`, STOP 65535)** | Parent never STOPs count>=2 blue menus (0/34 899 eligible preflight); round-23 blue diagnostic 4 831/13 851 ranked menus matched gap<0 (34.9 %), but only aggregate stored and no outcome validity for blue STOP. Needs blue row collection/schema/launcher/trainer plus own outcome validation. | ~1.5-2.5 h + cell; **prior low**. | Not primary; RULE ZERO follow-up only after its own outcome validation. |
| **4** | **Confidence/margin-thresholded or valence-calibrated STOP head on existing seed43100 labels; or larger-K/short-horizon paired outcome labels** | Threshold/margin selected on VAL is still same-data tweak (owner: same-data exhausted) and requires arbitrary calibration target; round-22 K=16 terminal margin mean +0.275, state sd 4.45, median SE 3.27, split-half r -0.056, sign agreement .371; K=64 costs ~2-3 h for 240 states and mean delta is near zero. | 1-4+ h; **prior low**. | Not primary; named RULE ZERO next if Stage 2 feedback retrain fails or Stage 1 FILTER_REJECT needs a larger sample; do not repeat K=16 unchanged. |
| **5** | **Other live levers: fresh self-play corpus/league/forced-world, true-mask single-brick, listwise policy distill, search-amplified teachers, observation/architecture/recurrence; KD head-fidelity regularized retrain** | All measured null/no-go: own-play refresh closed; L792/L793 corpus pilots failed offline value pre-screen; L787-L790 true-mask nulls; L791 listwise NO_GO; search teachers null (L768/773/778/784); history/sequence NO-GO (L771/L776); recurrence multi-day. **KD regularized retrain withdrawn:** non-STOP policy argmax changes are behaviourally inert under `rankThis` (0 deployed non-STOP changes from 498 changed argmaxes); KD targets an unused distribution and cannot repair the pilot; it is only a head-fidelity regularized same-data retrain with low prior and is not retained. | 1 h-multi-day; **prior low**. | Not primary; keep named low-prior attempts; no KD arm. |
| **6** | **Explicit owner-sign constraint change (data source / teacher / ruler / compute)** | Self-play-only stands (L769; owner declined champion/NETWORK as teacher); owner's own games not re-proposed. Options: owner-signed direct V-stop gate (alt 2), external/human data (owner rule change), larger compute budget, or lower-variance ruler/sequential stopping (calibrated L779, could lower cell cost but does not itself create strength). | Priced proposal; **no unilateral prior**. | Never an endpoint; name explicitly if in-constraint STOP/teacher line closes. |

## 3. Locked primary design

### 3.1 Stage 0 - read-only preflight (0:00-0:15; C: only)

- Run `py -3 ml/disk_audit.py`; record free GiB (expected ~187.2 GiB; live packs `cycle8`, `world_ps0`, `seed_zero`,
  `served_net1282` etc. unchanged; no deletion now; no D: writes). Write plan clock origin
  `C:/ares/tmp/coplan24/plan_start.txt`.
- Confirm absent immediately before every later writer (out, `.log`, `.log.meta.json`, dirs): `C:/ares/tmp/coplan24` and
  under it `vstop_outcome_replay.json/.log/.log.meta.json`, `vstop_outcome_validate.json`, `vstopflow_labels.json/.log/
  .log.meta.json`, `vstopflow_probe.json`, `vstopflow_screen.json`, `vstopflow_liveness.json/.log/.log.meta.json`,
  `vstopflow_liveness_check.json`, `vstopflow_random_candidate.json`, `vstopflow_random_base.json`,
  `brick_gate_vstop_flow.log`, `vstopflow_pilot_cell(.log)`, `vstopflow_confirm(.log)`, `vstopflow_confirm2(.log)`,
  `vstopflow_final_confirm(.log)`, `net_vstop_flow.json`, `champ_vstop_flow_fwd`, `champ_vstop_flow_rev`;
  `C:/ares/runs/zero_world_vstop_flow/policy` (and staging sibling under exact run root); bundle
  `C:/ares/bundles/zero_world_vstop_flow`. Update `ml/parent_stop_preflight.py` prefixes with `"c:/ares/tmp/coplan24/"`
  before liveness; tests use a dedicated temp/test path and must not write into frozen `C:/ares/tmp/coplan22/` or
  `coplan23/`.
- Confirm `C:/ares/bundles/zero_world/RUN.json` exact 16-key flag set (12 non-model + 4 model-path) with no
  generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/fullTypes/stopMargin/mustBuild/rank overrides
  (`search=oneply`, `symmetric=true`, `pairs=true`, `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`,
  `junkMargin=117`, `determinize=true`, `determinizeSamples=1`, `types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,
  PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,
  MULLIGAN`, `obs.layout=2026-12a`, `agent.sell=false`, plus `models`, `valueModel`, `valueModel.phase`, `valueModel.mulligan`);
  model tree hashes against `C:/ares/tmp/coplan20/preflight.json` (policy `0b0b921b7f7b06f5`, value_1
  `47408ad3d8dbe26a`, value_2 `7cc7ce88f97ffd06`, value_3 `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan
  `7ea08f1e7264ec3a`); `STANDARD_ACTION/model.json` obs 1282 / candFeatures 20 / hidden [256,128] / weightsCount
  369157 / schemaHash `0d05f00f83333ee9` / modelHash `cb4435f2c565373b`; `MODEL_INFO.prev =
  C:/ares/runs/zero_cycle8/policy` (9 laps). Also confirm `zero_world_vstop` frozen untouched: exact 16 same flags,
  policy `STANDARD_ACTION` weights hash `935e6445...` (as L796), 13 other heads and value/phase/mulligan byte-equal
  `zero_world`, `MODEL_INFO.prev` preserved 9 laps; its pilot cell 48.70 % / liveness 55.7 % logs intact.
- Confirm read-only inputs with exact facts: `C:/ares/tmp/coplan22/advlabel_pilot.json` **bare 240-row list** (K=16,
  keys 4110001..4110240, delta mean +0.2747395833333333, state sd `ddof=1` 4.453468079959885, median 0, 42 zero-delta
  rows); counters `noCaptureRetries=7` and `rejectedDeployedStopPositions=0` are in
  `advlabel_pilot.json.log`/`advlabel_pilot.json.log.meta.json` (`positions=240`, `worlds=16`, `minTurn=1`,
  `maxTurn=20`, `seed0=4110000`, `seed=41101`, `type=STANDARD_ACTION`, `forceId=0`) - not in the JSON;
  `advlabel_pilot_stats.json` `diagnostics.delta_mean` and `diagnostics.delta_std_state`/`delta_sd_state` fields checked;
  `C:/ares/tmp/coplan23/vstop_labels.json` sha256
  `904f0850bd419eb4809847ca6cb7eee1f1ebe282fac392a206b92d634e6ba64b`, 9 982 rows, counters as L796;
  `C:/ares/tmp/coplan22/parentstop_preflight.json` (`baseline_mode=preflight_zero_consistency`, tol 0.01);
  `C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}`, `D:/ares/tmp/names_2026-12a.json` read-only (no writes).
  Baselines 58.6 % / 43.24 % nominal shared stop-id fix.
- Record truthfully: repo HEAD `a181b59b`; `zero_world/RUN.json` stored commit `fb944acb` (not edited);
  `engine_base_commit = git rev-parse HEAD`; `zero_world_stored_commit = fb944acb`; exact source-diff sha256 over only
  files changed by this plan; compiled classes tree hash and exact classpath hash in replay meta, candidate RUN/gate/
  liveness/RANDOM/cell/confirm/anchor logs; same compiled classes everywhere. History disclosure: pilot-era
  `fcb395c6 -> 3b760eeb` includes one generator-only `stopExploreStopIndex` change (inert under `zero_world` flags),
  `3b760eeb -> a181b59b` only read-only accessor/collector/mode-vstop/tests; replay exact match is the guard. Pre-existing
  dirty items (`M ml/gen_corpus.py`, deleted `TerraformingWindowUnitsTest.java`) are not ours: do not touch/revert/commit.
- No JVM/cell/training running (`Get-Process java` empty). Build/tests: `mvn -s .mvn/settings.xml -q -DskipTests compile`
  (else `mvn -q -DskipTests compile`), targeted Java tests, all existing Python suites including
  `test_parent_stop_preflight.py`, `test_stop_gate_source_guard.py`, `test_vstop_*.py`, `test_train_vstop_policy.py`.
  Read-only inspection only of coplan22/coplan23 artefacts; no writes into frozen dirs.

### 3.2 Stage 1 - exact read-only replay of the 240 paired-world states + teacher-validity validator (0:15-0:45; no training/cell)

#### 3.2a Java diagnostic `RelabelVgapDiagnostic` + `SelfPlayMain --mode relabelvgap`

New read-only diagnostic class `src/main/java/com/terraforming/ares/selfplay/RelabelVgapDiagnostic.java`; **no change to
live search/rankThis/engine/models/layout/flags**; `OnePlySearch.diagnosticMatchedStopScore` already exists and stays
read-only. Mirror `RelabelGreedy.captureWithRetry`/`ExploreCapture` for `STANDARD_ACTION`, `forceId=0`, `rate=1.0`,
`minTurn=1`, `maxTurn=20`, `seed0=4110000`, `require=any`, **without playOut/Force forks**:
- `newGame()` parameters exactly as `RelabelGreedy.newGame()` (names A/B, computers AGENT/AGENT, mulligan=true,
  BASE/DISCOVERY/BUFFED_CORPORATION, dummyHand=true); per requested position `i=0..positions-1`, `seed=seed0+i+1`;
  10-attempt retry loop `attempt=0..9`: push `ScopedRandom(new Random(seed*1_000_003L+attempt))` around `newGame()` and
  `simulation.processSimulation(game)`; hook constructed with `seed*31+attempt`, `search::isBusy`, target turn
  `1+new Random(seed*31+attempt).nextInt(20)` for 1..20; hook installed via `DecisionProbe.set(hook)` before simulation
  and restored in finally; `rate=1.0` consumes one hook-local `nextDouble` (separate Random, no game RNG effect).
- Hook ignores `search::isBusy` decisions; `fired`/`afterSeen` guards ensure only the first eligible `STANDARD_ACTION`
  count>=2 menu at `turn>=targetTurn && (maxTurn<=0 || turn<=maxTurn)` with exactly one STOP id 0 and `require=any`
  is captured; later decisions are ignored (no capture, no afterChoice processing). At capture: validate observation
  length 1282 finite, `menuIds`/`menuFeatures` count x 20 finite, exactly one STOP0, seat A/B -> 0/1, record turn/menu;
  policy argmax via deterministic temperature-0 `neuralPolicy.choose(decision, strong)` with `strong =
  player.getDifficulty()!=null && player.getDifficulty().isStrongAgent()` (pure inference, no RNG); return `-1`
  (never forces; never mutates scores; never calls take; no ScopedRandom draws outside capture wrapper). Continue the
  full game exactly as `RelabelGreedy` does; in `afterChoice` validate decision/player identity once, index range,
  record `deployedIndex`/`deployedId`, read `float[] scores = SearchScores.peek(decision)` (non-consuming; missing/
  null/length mismatch loud invalid), validate every score finite or `-Infinity` (NaN/+Infinity loud invalid),
  `stopIndex` unique id 0, `rawStopScore = scores[stopIndex]` finite, `matchedStopScore =
  search.diagnosticMatchedStopScore(game, player, decision.observation())` finite, `bestActIndex` by strict-`>` loop
  from `-Infinity` over non-STOP candidates (`-Infinity` allowed per candidate; first max wins); if a finite non-STOP
  exists `bestActScore = scores[bestActIndex]` (double from float), `bestActId = menuIds[bestActIndex]`.
- **Expected deployed index formula (Review 55 §E2, blocking):**
  `expectedDeployedIndex = (policyId == STOP0 || bestActIndex < 0) ? policyIndex : bestActIndex` (mirror
  `VStopLabelCollector:288`); validate actual `deployedIndex`/`deployedId` in range and equal; any deviation increments
  `policyArgmaxMismatch` and throws loudly. **Classification precedence (exclusive):** after deployed validation,
  (1) if `deployedId == STOP0`: increment `deployedStop0Menus` and `rejectedDeployedStopPositions`, retry the position
  (same as `RelabelGreedy.checkDeployedChoice`; no row; `positions` counted once, `events` each rejection); (2) else if
  `bestActIndex < 0`: increment `unscoredActMenus`, no row, no VOID; (3) else write row. `gapRaw = bestActScore -
  rawStopScore`, `gap = bestActScore - matchedStopScore` in **double arithmetic** (cast float scores to double; no
  `float gap < 0f`); validate exact arithmetic within 1e-6; **`labelStop = (gap < 0.0)` strict, exact tie ACT**;
  validate `policyId != 0`, `deployedId != 0` for written rows. `missingAfterChoiceErrors`/`invalidChoiceErrors`/
  `invalidRows` loud throw/counters; on any invalid/error do not write a valid JSON (no partial output).
- **Java `--out` existing-file refusal:** `SelfPlayMain --mode relabelvgap` must check `Files.exists(out)` and refuse
  loudly before simulation/writing (not only the Python launcher); tests pin sentinel preservation/no write on failure.
- Output JSON: `{"type":"relabelvgap","positions":240,"threads":14,"seed0":4110000,"minTurn":1,"maxTurn":20,
  "typeName":"STANDARD_ACTION","require":"any","rate":1.0,"forceId":0,"counters":{"positionsRequested":...,
  "rowsWritten":...,"noCaptureRetries":...,"rejectedDeployedStopPositions":...,"rejectedDeployedStopEvents":...,
  "missingAfterChoiceErrors":...,"invalidChoiceErrors":...,"policyArgmaxMismatch":...,"invalidRows":...,
  "unscoredActMenus":...},"rows":[...]}`; each row has `type:"STANDARD_ACTION"`, `positionKey`, `turn`, `seat`,
  `count`, `menuIds`, `menuFeatures`, `observation`, `stopIndex`, `bestActIndex`, `bestActId`, `rawStopScore`,
  `matchedStopScore`, `bestActScore`, `gapRaw`, `gap`, `labelStop`, `policyIndex`, `policyId`, `deployedIndex`,
  `deployedId`. Exact log line: `[RELABEL-VGAP] type=STANDARD_ACTION positions=240 threads=14 rows=240
  noCaptureRetries=7 rejectedDeployedStopPositions=0 rejectedDeployedStopEvents=0 missingAfterChoiceErrors=0
  invalidChoiceErrors=0 policyArgmaxMismatch=0 invalidRows=0 unscoredActMenus=0`. `SelfPlayMain` adds
  `case "relabelvgap"` with allowed args exactly `{"mode","out","type","forceId","rate","positions","threads",
  "minTurn","maxTurn","seed0","require"}`; all required explicitly (no silent defaults); lock `type=STANDARD_ACTION`,
  `forceId=0`, `rate=1.0`, `require=any` (other values loud refuse); positions/threads positive; minTurn/maxTurn both
  0 or 0<minTurn<=maxTurn; `--out` non-empty and non-existing; unknown args including `--worlds` loud; no write on
  failure. Keep `--mode relabel`, `--mode vstop`, stop-gate code unchanged and tests green.
- Java tests (`RelabelVgapDiagnosticTest`, no mocking/Assumptions skip; keep `RelabelHarnessTest`,
  `RelabelStopPilotTest`, `StandardActionLabelHarnessTest`, `VStopLabelCollectorTest`, `StandardActionStopGateTest`,
  `ParentStopPrevalenceTest` green): capture seeding/retry equality with `RelabelGreedy.ExploreCapture` (target turn,
  attempt RNG, noCaptureRetries, full-game continuation, ignore-later/afterChoice-once); no forcing/no RNG use/no
  SearchScores mutation/`take`; one-scores-equal/sentinels; finite/`-Infinity` handling, NaN/+Inf loud; partial-failure
  menu picks finite best by strict `>` first-max tie-to-first; **all-non-STOP `-Infinity` menu (`bestActIndex<0`) with
  policy non-STOP: expected deployed=policyIndex, `unscoredActMenus++`, no row, no `policyArgmaxMismatch`**; expected
  formula both branches (`policyId==STOP0`, policy non-STOP, `bestActIndex<0`); **deployed STOP0 retry/counter** (no
  row, position retried) and `policyId==STOP0` expected=policyIndex; strict gap sign/tie ACT, double arithmetic;
  matched vs raw `symmetric=false` fallback; duplicate/missing STOP0/bad widths/bad obs/nonfinite loud; positionKey
  uniqueness/overflow; JSON/log all-field cross-check; existing `--out` refusal + sentinel preserved/no write; arg/
  type/forceId/rate/require refusals; mode dispatch.

#### 3.2b Launcher `ml/vstop_outcome_replay.py` + `ml/tests/test_vstop_outcome_replay.py`

CLI (only these two args; everything else locked):
```
py -3 ml/vstop_outcome_replay.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan24/vstop_outcome_replay.json
```
- Canonical C:-only output **under `C:/ares/tmp/coplan24/` only** (reject relative/D:/`..`/other prefix); refuse
  existing `<out>`, `<out>.log`, `<out>.log.meta.json` before writing anything; preserve sentinels; write meta only
  after refusal checks. Load exact 16 flags from bundle `RUN.json` (no generator/unexpected keys, exact values as Stage
  0); build Java command via `gen_corpus.classpath()`, `java -Xmx12g`, all 16 sorted `-D` flags, `SelfPlayMain --mode
  relabelvgap --out <out> --type STANDARD_ACTION --forceId 0 --rate 1.0 --positions 240 --threads 14 --minTurn 1
  --maxTurn 20 --seed0 4110000 --require any`. Capture stdout+stderr to `<out>.log`. Require Java exit0, valid JSON,
  schema/counters validation (rows 240, exact arithmetic/identities, `noCaptureRetries`, `unscoredActMenus`,
  `policyArgmaxMismatch`, etc.), exact `[CONFIG]` 16 lines allowing only `ares.haltOnOutOfMemory=true` extra,
  `[SEARCH] one-ply on`, `[POLICY] models=14 from <model_dir>`, exact `--mode relabelvgap` args line, exactly one
  `[RELABEL-VGAP]` line matching all JSON counters; nonzero/absent/malformed -> loud nonzero preserving artifacts.
  Meta records command, elapsed, returncode, file sha, classpath hash, compiled classes tree hash, engine base commit,
  source-diff sha; tests: exact command/flags/args; path/prefix/escape refusals; sentinel preservation; bad bundle/
  generator keys; log checks (allowed halt line only, missing/extra config, wrong policy path, missing summary/
  malformed/mismatched counters); JSON schema failures; Java nonzero/missing/malformed output; no Assumptions skip.

#### 3.2c Validator `ml/vstop_outcome_validate.py` + `ml/tests/test_vstop_outcome_validate.py`

CLI:
```
py -3 ml/vstop_outcome_validate.py --replay C:/ares/tmp/coplan24/vstop_outcome_replay.json --pilot C:/ares/tmp/coplan22/advlabel_pilot.json --pilot-stats C:/ares/tmp/coplan22/advlabel_pilot_stats.json --pilot-meta C:/ares/tmp/coplan22/advlabel_pilot.json.log.meta.json --out C:/ares/tmp/coplan24/vstop_outcome_validate.json
```
Analysis-only, numpy/math, no torch, refuse existing out, canonical output **under `C:/ares/tmp/coplan24/` only** (same
prefix guard helper); input paths read-only; validate exact pilot/replay/meta structure and join.
- **VOID exit1:** missing/malformed JSON/meta; replay top-level exact schema fields (`type="relabelvgap"`,
  `positions=240`, `threads=14`, `seed0=4110000`, `minTurn=1`, `maxTurn=20`, `typeName="STANDARD_ACTION"`,
  `forceId=0`, `rate=1.0`, `require="any"`, counters object) missing/mismatch; replay rows != 240; keys not exactly
  4110001..4110240 unique; pilot rows != 240 or keys mismatch; pilot-meta exact fields (`positions=240`, `worlds=16`,
  `minTurn=1`, `maxTurn=20`, `seed0=4110000`, `seed=41101`, `type="STANDARD_ACTION"`, `forceId=0`, `rows=240`,
  `rejected.noCaptureRetries=7`, `rejected.rejectedDeployedStopPositions=0`) mismatch; replay counters mismatch
  (`rowsWritten != 240`, `positionsRequested != 240`, `noCaptureRetries != 7`, `rejectedDeployedStopPositions != 0`,
  `rejectedDeployedStopEvents != 0`, `unscoredActMenus != 0`, any missing/invalid/mismatch != 0); any replay row missing/
  wrong `type`/schema fields; any replay drift vs pilot on `count`, `turn`, `seat`, `stopIndex`, `menuIds`,
  `deployedChosenIndex`, `deployedChosenId`, `menuFeatures` or `observation` (max abs diff > 1e-5; arrays exact
  lengths finite); deployedIndex != bestActIndex or deployedId == 0 or policyId == 0; gap/sign/arithmetic/nonfinite
  invalid; pilot `stopWorlds`/`actWorlds`/`worldSeeds` lengths != 16, nonfinite; pilot-stats fields exact:
  `diagnostics.delta_mean` within 1e-6 of recomputed mean (ddof=0 for mean), and `diagnostics.delta_std_state` and
  `diagnostics.delta_sd_state` within 1e-6 of recomputed **ddof=1** sample sd (4.453468079959885; population 4.44418
  must not be used), `rows=240`; any schema/type violation. **Seat/turn liveness floors (both seats >=20, turn<=8
  >=20, turn>=9 >=20) are VOID exit1** (data integrity/distribution flight); contrast `n_stop >= 20` and `n_act >= 20`
  fails **FILTER_REJECT exit3**.
- Per-state outcome target: `delta_i = mean_w(stopWorlds_i[w] - actWorlds_i[w])` (paired per-world difference over
  K=16; identical arrays give delta 0 and stay in primary). Compute `mu_stop = mean(delta | labelStop=1)`,
  `mu_act = mean(delta | labelStop=0)`, `diff = mu_stop - mu_act`.
- **Locked teacher-validity bars (GO exit0 iff all true; else FILTER_REJECT exit3):**
  1. `n_stop >= 20` and `n_act >= 20` (contrast floor);
  2. `mean_delta_stop = mu_stop >= +0.5` points (in V-gap STOP states, forced STOP beats deployed ACT by at least +0.5
     terminal-margin points on average);
  3. `diff = mu_stop - mu_act >= +1.0` points;
  4. stratified state bootstrap 95 % CI low of `diff` **> 0.0**: sample with replacement `n_stop` stop-labeled states
     and `n_act` act-labeled states separately, 4 000 resamples, numpy `default_rng(43120)` deterministic order,
     percentile 2.5/97.5 (linear); report CI low/high/mean.
  **Disclosure (Review 55):** bars were chosen now knowing the pilot's overall mean delta +0.2747; the bars
  (+0.5/+1.0) are stricter than the overall mean, not permissive, but this context is disclosed. Report without bar:
  overall mean delta (must cross-check pilot stats +0.2747395833), group medians/SEs, Welch t CI, matched vs raw gap
  distributions, raw-gap group means/diff, Spearman correlation of `-gap` vs `delta_i`, AUC of `-gap` for
  `delta_i > 0` (rank-based, no torch), sign agreement `labelStop == (delta_i>0)`, sensitivity excluding 42 zero-delta
  rows (diagnostic only, never selection), per-seat/turn/count summaries, file sha256s, exact check booleans.
- **Corrected power statement (honest):** with expected ~36 % stop labels (~86 stop, ~154 act) and state sd ~4.45,
  SE of group difference ~0.60; MDE at 80 % power/two-sided 5 % is ~1.67 points. Power at a true diff of +1.0 is only
  **~39-43 %** two-sided-5 % (`P(Z > 1.96 - 1.67)`), not ~50 %, and the extra `mean_delta_stop >= +0.5` condition lowers
  joint GO power further. A FILTER_REJECT is low power at N=240, not proof the V-gap has zero predictive value. Also
  disclose sampling-weight difference: one state per capture game at random target turn vs all eligible menus/game in
  seed43100 labels; Stage 1 tests outcome direction on the available 240 paired-state sample.
- **GO exit0** licenses only Stage 2 (probe/train/screen); Stage 2 screen + liveness still required before bundle/cell;
  cells are final outcome test. Tests: synthetic replay/pilot/meta fixtures with known deltas/labels for GO/every
  FILTER_REJECT bar (mean/diff/CI/contrast)/every VOID class (drift, key mismatch, counter/meta mismatch, top-level
  schema, nonfinite, bad arithmetic, missing files, malformed); ddof=1 stats check vs population-sd false-VOID;
  bootstrap determinism/seed/CI; zero-delta inclusion; raw/matched distinction; out refusal; **coplan24 prefix guard**;
  no torch import; no Assumptions skip.

### 3.3 Stage 2 - only after Stage 1 GO: self-play-feedback (DAgger) STOP relabeling + one-head retrain (0:45-2:00; no bundle/cell)

**Hypothesis (distinct, truthful):** Stage 1 validates the matched V-gap teacher's outcome direction; the round-23
failure is the live STOP-rate/self-play feedback shift: its head matches teacher prevalence on zero_world seed43100
TEST rows (.3885 vs .3781) but under its own play (liveness seed42100) emits STOP0 on **55.7 %** of count>=2 menus,
changing the states the game visits. The seed43100 labels came from zero_world self-play, where the policy never
stopped; states reached after the candidate's own STOP choices and the STOP0-chosen menus themselves were never in its
training data (round-23 collector explicitly excluded deployed-STOP0 rows). **Mechanism:** generate new self-play label
data under the round-23 candidate `zero_world_vstop` (own zero lineage; self-play only), recording **all** eligible
`STANDARD_ACTION` count>=2 menus including deployed STOP0 rows with the same matched V-gap teacher, then retrain only
the `STANDARD_ACTION` head warm-started from `zero_world_vstop` on this candidate-distribution data. This is new data
created by the new behavior, not a same-data tweak; no KD or non-STOP-preservation claim. Honest limits: the candidate
is weaker (48.70 % pilot), one DAgger iteration may not converge, and the teacher's outcome validity was validated on
zero_world capture states, not directly on candidate-shifted states; probe/screen/liveness/cell can reject at each rung.

#### 3.3a Java collector `VStopFlowLabelCollector` / `--mode vstopflow`

Extend the existing read-only diagnostic (no live decision change, no flag, no playouts, no DecisionLogs, never forces):
add `--mode vstopflow` in `SelfPlayMain` with same required args `--out --games --threads --seed` (positive; missing/
unknown/zero/negative loud non-zero), calling `VStopLabelCollector.run(out,games,threads,seed,mode=FLOW)` or new
`VStopFlowLabelCollector` sharing hook logic; keep `--mode vstop` round-23 contract/tests **unchanged**. Full zero_world
bundle flags (`--bundle C:/ares/bundles/zero_world_vstop` supplies its own policy path); games played self-play with both
seats AGENT, seeding `seed*1_000_003+gameIndex`, futures merged game-index order, deterministic decision order; hook
ignores `search::isBusy`. Per eligible `STANDARD_ACTION` count>=2 menu with exactly one STOP id0:
- Validate obs 1282 finite, menuFeatures count x20 finite, widths, turn>=0, seat A/B -> 0/1; policy argmax via
  `neuralPolicy.choose(decision,strong)` deterministic first-max (pure inference, no RNG); afterChoice pending identity/
  index once; `scores = SearchScores.peek(decision)` non-consuming, finite or `-Infinity` (NaN/+Inf invalid loud);
  `rawStopScore`, `matchedStopScore = search.diagnosticMatchedStopScore(game, player, decision.observation())` finite;
  `bestActIndex` strict-`>` first-max over non-STOP; `bestActScore` if finite exists.
- **Expected deployed formula exact:** `expected = (policyId == 0 || bestActIndex < 0) ? policyIndex : bestActIndex`;
  validate actual deployed index/id equal; any deviation `policyArgmaxMismatch++` throw.
- **Flow row contract/precedence:** validate deployed; first if `bestActIndex < 0`: `unscoredActMenus++`, no row (no
  finite ACT target); if also `deployedId == STOP0`: `deployedStop0UnscoredMenus++`. Else (`bestActIndex >= 0`) write
  the row for **all** deployed choices, including deployed STOP0: if `deployedId == STOP0` increment
  `deployedStop0Menus++` and write row with `policyId=0`, `deployedId=0` (do NOT exclude deployed STOP0 rows in flow
  mode). In flow mode `excludedDeployedStop0Menus` always 0; identities:
  `eligibleMenus == rowsWritten + unscoredActMenus`, `deployedStop0Menus == count(rows with deployedId==0)`,
  `deployedStop0UnscoredMenus == count(unscored menus with deployedId==0)`. In legacy `--mode vstop`, keep old exclusion
  contract (`eligibleMenus == rowsWritten + unscoredActMenus + excludedDeployedStop0Menus`,
  `deployedStop0Menus == excludedDeployedStop0Menus`) and all round-23 tests unchanged.
- Double gap arithmetic: `gapRaw = bestActScore - rawStopScore`, `gap = bestActScore - matchedStopScore` cast to
  double; validate within 1e-6; `labelStop = gap < 0.0` strict tie ACT; row fields same as round-23 (positionKey unique
  positive, gameKey `seed*1_000_003L+gameIndex`, type `STANDARD_ACTION`, turn, seat, count, menuIds, menuFeatures,
  observation, stopIndex, bestActIndex, bestActId, rawStopScore, matchedStopScore, bestActScore, gapRaw, gap, labelStop,
  policyIndex, policyId, deployedIndex, deployedId). Blue diagnostic same read-only aggregate fields (counters/
  `blueGap`), no blue rows; missing scores counted no throw.
- Output JSON `{"type":"vstopflow","mode":"vstopflow","games":200,"seed":43200,"threads":14,"counters":{...all
  counters...},"blueGap":{...},"rows":[...]}`; exact log line `[VSTOPFLOW-LABEL] mode=vstopflow games=... seed=...
  count1StopOnlyMenus=... eligibleMenus=... rowsWritten=... unscoredActMenus=... deployedStop0Menus=...
  deployedStop0UnscoredMenus=... excludedDeployedStop0Menus=... stopLabels=... actLabels=... missingScores=...
  invalidRows=... policyArgmaxMismatch=... blueMenus=... blueRankedMenus=... blueStopGapMenus=...
  blueScoresMissing=...`; invalid/missing/mismatch throw loudly
  and no valid JSON written. Java tests `VStopFlowLabelCollectorTest` (no mocking/Assumptions skip): flow mode includes
  deployed STOP0 rows and counts them, expected formula both branches, all-unscored/partial/tie, strict gap/tie ACT,
  double arithmetic, NaN/+Inf/duplicate STOP/bad widths/bad obs loud, positionKey/gameKey uniqueness/overflow, blue
  aggregate zero/nonzero, log/JSON all-field cross-check, args/mode refusals, one-scores-equal/no forcing/no RNG/no
  mutation/sentinels, full-game decision order; keep all `VStopLabelCollectorTest` legacy tests green.

#### 3.3b Python stack (all new files; paths and tests)

- **`ml/vstopflow_common.py` + `ml/tests/test_vstopflow_common.py`:** shared constants/validation; imports OBS_SIZE 1282,
  CAND_FEATURES 20, MODEL_HASH `cb4435f2c565373b`, SCHEMA_HASH `0d05f00f83333ee9`, EXPECTED_WEIGHTS_COUNT 369157,
  STOP_TYPES from `adv_label_common`/`vstop_common`; `validate_labels(doc, mode="vstopflow")` checks exact top-level
  fields, counters identities for flow (`eligibleMenus == rowsWritten+unscoredActMenus`,
  `deployedStop0Menus == sum(row.policyId==0)`, `deployedStop0Menus == sum(row.deployedId==0)`,
  `deployedStop0UnscoredMenus >= 0`, `excludedDeployedStop0Menus == 0`, `rowsWritten==len(rows)`, `stopLabels==sum(labelStop)`,
  `actLabels==rowsWritten-stopLabels`, missing/invalid/mismatch=0, `rows` non-empty), row schema including
  obs/menuFeatures finite/count widths, unique positive positionKey, unique non-overflow gameKey, `stopIndex` id0,
  `bestActIndex` non-STOP, `gap`/`gapRaw` arithmetic within 1e-6, `labelStop == (gap<0.0)`, deployed/policy indices in
  range, `deployedIndex`/`policyIndex` expected formula, no duplicate `(gameKey,turn,seat,menu signature)`;
  `label_from_gap`; game-disjoint split helper (explicit 64-bit mask product `%1000`, `<600 TRAIN`, `600..799 VAL`,
  `800..999 TEST`, manifest SHA256, game-disjointness); `label_metrics`; `check_coplan24_out(path)` strict canonical
  output prefix `c:/ares/tmp/coplan24/` (reject relative/D:/`..`/other dirs) plus `check_run_out(path)` exact run root
  `c:/ares/runs/zero_world_vstop_flow/policy`; `validate_preflight` (schema/tolerance, recording only); no torch;
  tests every VOID class, identities, split boundaries/manifest, guards, bootstrap? (no bootstrap here).
- **`ml/vstopflow_collect.py` + `ml/tests/test_vstopflow_collect.py`:** CLI:
```
py -3 ml/vstopflow_collect.py --bundle C:/ares/bundles/zero_world_vstop --out C:/ares/tmp/coplan24/vstopflow_labels.json --games 200 --threads 14 --seed 43200
```
  Validates bundle exact 16 flags/no generator keys (allow zero_world_vstop bundle's own policy path), output coplan24
  only, refuses existing out/log/meta preserving sentinels; Java `-Xmx12g` all flags `SelfPlayMain --mode vstopflow
  --out <out> --games <g> --threads <t> --seed <s>` via `gen_corpus.classpath()`; log checks exact 16 `[CONFIG]`
  (only `ares.haltOnOutOfMemory=true` extra), `[SEARCH] one-ply on`, `[POLICY] models=14 from <bundle>/models/policy`,
  exact `--mode vstopflow` args, one `[VSTOPFLOW-LABEL]` line cross-checked to JSON all counters; Java exit0; JSON
  validated via common; requires `deployedStop0Menus > 0`? No, probe handles contrast; launcher can require JSON validity
  only; records meta elapsed/file sha/classpath/classes hash; tests command/flags/log/counter mismatch/refusals/nonzero.
- **`ml/vstopflow_probe.py` + `ml/tests/test_vstopflow_probe.py`:** CLI:
```
py -3 ml/vstopflow_probe.py --labels C:/ares/tmp/coplan24/vstopflow_labels.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan24/vstopflow_probe.json
```
  Analysis-only no torch, coplan24 out only/refuse existing; shared split. **Liveness VOID exit1:** rows>=6000; both
  seats>=500; turn<=8>=500; turn>=9>=500; TRAIN/VAL/TEST rows>=500; `deployedStop0Rows = count(rows deployedId==0)`
  (`deployedStop0Menus` cross-check) >=100; counters identities/zero missing/invalid/mismatch; test games disjoint;
  split manifest valid. **Contrast FILTER_REJECT exit3:** total n_stop>=100, n_act>=100, stop_share [0.01,0.85]; each
  split n_stop>=20,n_act>=20; report deployedStop0 rows per split, matched/raw gap distributions, stop share, policy
  histograms, deployed STOP0 share, blue summary, file sha. GO exit0 iff all; tests every class/exit/out refusal.
- **`ml/train_vstopflow_policy.py` + `ml/tests/test_train_vstopflow_policy.py`:** CLI (locked; changed value loud refusal):
```
py -3 ml/train_vstopflow_policy.py --labels C:/ares/tmp/coplan24/vstopflow_labels.json --parent C:/ares/bundles/zero_world_vstop/models/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/runs/zero_world_vstop_flow/policy --seed 1 --epochs 10 --lr 1e-3 --weight-decay 1e-2 --batch 64
```
  Validate labels/split via common; preflight required/validated/recorded (schema/tolerance; **no parent-STOP <= tol
  check** because parent is the STOP-emitting `zero_world_vstop`; instead record parent VAL STOP rate/first-max
  consistency check as diagnostic; no assumption of zero); `--out` must equal exact canonical run root
  `C:/ares/runs/zero_world_vstop_flow/policy`, refuses existing; staging sibling under exact run root
  `C:/ares/runs/zero_world_vstop_flow/`; atomic move after all checks; cleanup staging and leave out absent on any
  failure/VOID including late export. Warm-start ONLY `STANDARD_ACTION` from `parent/STANDARD_ACTION` via
  `phase_model.load_exported`; assert meta decisionType STANDARD_ACTION, obs1282/cand20/hidden[256,128]/clip5.0/
  weightsCount369157/schemaHash `0d05f00f83333ee9`/modelHash `cb4435f2c565373b`; verify parent `MODEL_INFO.prev =
  C:/ares/runs/zero_cycle8/policy` (9 laps) and 13 non-target heads equal `zero_world`; freeze mean/std bytes. Locked
  loss identical to round 23 binary pair loss, no KD: `y=1 iff labelStop else 0`, `z = logit[stopIndex] -
  logit[bestActIndex]`, `loss = mean_rows(softplus(z) - y*z)` over real candidates only (padding mask zero
  contribution), TRAIN rows only, best epoch by lowest VAL loss (same formula), TEST never used; deterministic CPU seed1.
  Export full policy preserving schema/modelHash/obs/cand/hidden/clip/weightsCount/frozen buffers; only
  `STANDARD_ACTION/{model.json,weights.bin,reference.json}` change; copy 13 non-target head dirs byte-identically (assert
  tree hashes equal parent); require candidate `STANDARD_ACTION` weights sha256 != parent (`zero_world_vstop`) and !=
  `zero_world` STANDARD_ACTION weights sha256 (refuse no-op); truthful `MODEL_INFO.json` preserving prev 9 laps,
  trainer `train_vstopflow_policy`, objective `binary_vstop_vs_best_act_logistic`, labels path+sha, gap_kind
  `matched_symmetric_stop`, gap_threshold 0, hyperparams, split manifest, history/best_epoch, parent/candidate val loss,
  deployedStop0 row diagnostics, exact parent policy path `C:/ares/bundles/zero_world_vstop/models/policy`; omit stale
  `ce_metrics.json`; write `vstopflow_metrics.json` schema
  (type `vstopflow_policy_metrics`, schema, trainer/objective, labels path+sha256, gap kind/threshold, hyperparams,
  split_manifest, model metadata modelHash/schemaHash/obs/cand/hidden/clip/weightsCount, parent path+weightsSha256,
  candidate weightsSha256, parent/candidate heads tree sha256, non_target_heads_byte_equal true,
  frozen_mean_std_equal true, candidate_weights_distinct_from_parent true, candidate_weights_distinct_from_zero_world true,
  parent_val_loss, candidate_val_loss, history, best_epoch, teacher stop_share/gap diagnostics,
  forward_equivalence_max_abs_diff <=1e-4) + DONE. Tests: synthetic tiny parent+labels; pair loss sign/tie/padding
  mask/linearity; only STANDARD_ACTION trained/frozen buffers/13 heads byte-identical; prev 9; truthful MODEL_INFO/
  metrics schema; candidate weights distinct refusal both parents; deterministic seed; out exact root/staging cleanup on
  every failure including late export; forward equivalence; labels/schema invalid VOID; parent VAL diagnostic recorded
  no false tolerance test; no Assumptions skip.
- **`ml/vstopflow_screen.py` + `ml/tests/test_vstopflow_screen.py`:** CLI:
```
py -3 ml/vstopflow_screen.py --labels C:/ares/tmp/coplan24/vstopflow_labels.json --parent-policy C:/ares/bundles/zero_world_vstop/models/policy --candidate-policy C:/ares/runs/zero_world_vstop_flow/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan24/vstopflow_screen.json
```
  Coplan24 out only/refuse existing; load parent/candidate `STANDARD_ACTION` heads metadata; fully schema-validate
  `vstopflow_metrics.json` (all fields, label sha, recomputed split manifest/game sets, weights/tree/head hashes against
  loaded dirs, 13 non-target heads byte-identical to parent, frozen buffers, truthful MODEL_INFO prev9/trainer/objective/
  labels/gap/hyperparams/split/history/losses, no stale ce_metrics, forward eq<=1e-4, candidate weights sha != parent
  and != zero_world STANDARD_ACTION); independently recompute VAL loss for parent and candidate with numpy on VAL rows
  (recorded match within 1e-3; identical formula to trainer; else VOID); TEST rows>=500, TEST n_stop/n_act>=20,
  nonfinite/wrong-shape logits VOID; strict first-max `>` over real count candidates (matching `NeuralPolicy.pick`,
  never `z>0`). On TEST (new flow labels) report teacher stop share `p_v`, parent (`zero_world_vstop`) STOP count/rate,
  candidate STOP count/rate, precision `P(y=1|pred STOP)`, recall, F1, accuracy/agreement, flips vs parent,
  `deployed_stop0_rows`, per-seat/turn/count diagnostics, stop-rate difference candidate vs teacher. **Locked bars (GO
  exit0 iff all; NO_GO exit3 if integrity passes; VOID exit1 on integrity/schema/hash/val-loss/TEST floors):**
  1. `candidate_val_loss < parent_val_loss` (recomputed);
  2. `candidate_stop_rate in [0.02, 0.85]` and `n_pred_STOP >= 20`;
  3. `precision >= max(0.50, p_v + 0.10)` (locked before data; probe requires p_v<=0.85 so floor<=0.95);
  4. `recall >= 0.20`;
  5. `F1 >= 0.25`;
  6. actual first-max STOP flips vs parent `>= 20`;
  7. **`candidate_stop_rate <= min(0.85, p_v + 0.10)`** (anti-over-stopping calibration on held-out shifted
     distribution relative to the shifted teacher prevalence; prevents a head that over-stops in feedback states);
  8. preflight/preflight-recording valid and parent/candidate metadata/hash checks pass (no parent STOP<=tol clause
     because parent is the STOP-emitting round-23 candidate; record parent TEST STOP rate as diagnostic).
  Screen measures imitation of shifted labels + prevalence tracking only, **not play strength**; GO licenses only
  Stage 3 cells; NO_GO closes this DAgger one-iteration flow-label retrain recipe, not the teacher (validated Stage 1)
  or other consumers. Fresh caveat: the seed43200 flow label set is newly generated and held out from zero_world
  seed43100 training; TEST is a fresh-seed holdout for this Stage 2 model, unlike the withdrawn KD design. Tests:
  synthetic truth table GO/NO_GO/VOID for every bar including calibration bar, stop-rate extremes, sparse-stop,
  low-recall; stale/wrong metrics schema/hashes/weights distinct; independent val recompute; tolerance-free parent
  diagnostic; manifest mismatch; strict first-max tie-break; padding masked; coplan24 guard/out refusal; no torch/no
  Assumptions skip.

**Pre-use gate before Stage 1/2/3 (all pass, no Assumptions skip/mocking of new checks):** Java compile
`mvn -s .mvn/settings.xml -q -DskipTests compile` + targeted suite including new `RelabelVgapDiagnosticTest`,
`VStopFlowLabelCollectorTest`, and existing `StandardActionStopGateTest`, `test_stop_gate_source_guard.py`,
`VStopLabelCollectorTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`, `RelabelHarnessTest`,
`RelabelStopPilotTest`, `PhaseForkCaptureTest`, `RelabelQArmSelectionTest`, `SearchConfigLivenessTest`,
`RankingCompletenessTest`, `DecisionLogsTest`; Python new `test_vstop_outcome_replay.py`,
`test_vstop_outcome_validate.py`, `test_vstopflow_common.py`, `test_vstopflow_collect.py`, `test_vstopflow_probe.py`,
`test_train_vstopflow_policy.py`, `test_vstopflow_screen.py`; updated `test_parent_stop_preflight.py`; existing
`test_vstop_common.py`, `test_vstop_collect.py`, `test_vstop_probe.py`, `test_train_vstop_policy.py`,
`test_vstop_screen.py`, `test_vstop_liveness_check.py`, `test_adv_label_common.py`, `test_adv_label_collect.py`,
`test_adv_label_probe.py`, `test_train_adv_policy.py`, `test_adv_label_screen.py`, `test_stop_label_common.py`,
`test_stop_label_collect.py`, `test_stop_label_probe.py`, `test_train_stop_policy.py`, `test_stop_label_screen.py`,
`test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py`,
`test_league_pilot_screen.py`, `test_stop_pilot_screen.py`, `test_distill.py`. All existing stop-gate/VSTOP/Java/Python
tests stay green; frozen coplan22/coplan23 artefacts untouched.

### 3.4 Stage 3 - bundle, gate, liveness/RANDOM sanity, pilot screen cell (2:00-3:30 only after Stage 2 screen GO)

1. **Candidate bundle `C:/ares/bundles/zero_world_vstop_flow`** (assert absent; copy `zero_world`; keep
   `C:/ares/bundles/zero_world`, `zero_world_vstop`, coplan22/23 untouched; replace only `STANDARD_ACTION` head +
   `MODEL_INFO.json`/`vstopflow_metrics.json`/`DONE`; all four model-path flags self-contained; `built_from.policy` ->
   `C:/ares/runs/zero_world_vstop_flow/policy`; non-model flags equal zero_world; exact 16-key flags/no generator keys;
   13 other heads and value/phase/mulligan byte-equal zero_world; **truthful `RUN.json.commit` set to engine base/current
   build `a181b59b`** (not stale `fb944acb`), record `engine_base_commit=a181b59b`,
   `zero_world_stored_commit=fb944acb`, source-diff sha256, build tag, classpath hash and compiled-classes tree hash;
   same compiled classes across gate/liveness/RANDOM/pilot/confirm/anchors). Helper build script may live only under
   `C:/ares/tmp/coplan24/`.
2. **Gate (no `--gate-off`, no `--extra-mask`):**
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_vstop_flow --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models
```
   Save `C:/ares/tmp/coplan24/brick_gate_vstop_flow.log`; require exit0 COMPARABLE; shape rows three distinct value
   corpora (`world_c8`, `cycle8`, `cycle7`), volumes >=18k, own-rows R2>0, phase/mulligan unchanged, policy 14 heads/laps
   9, lineage cycle 9; record engine build/classpath/classes hash. Failure stops (no cell); never alter weights/metrics,
   never `--gate-off`.
3. **Launcher prefix update before liveness:** update `ml/parent_stop_preflight.py` `ALLOWED_OUTPUT_PREFIXES` to include
   `"c:/ares/tmp/coplan24/"` (keep coplan22/coplan23 accepted; update `ml/tests/test_parent_stop_preflight.py` for both
   new accepted prefix and refusals/other dirs; tests must use dedicated temp/test paths, never write into frozen
   coplan22/23; include in absence list/pre-use gate). No behavior change to `ParentStopPrevalence`.
4. **Behavioral liveness (no silent no-op, METHOD 4):**
```
py -3 ml/parent_stop_preflight.py --bundle C:/ares/bundles/zero_world_vstop_flow --out C:/ares/tmp/coplan24/vstopflow_liveness.json --games 50 --threads 14 --seed 42200
py -3 ml/vstop_liveness_check.py --json C:/ares/tmp/coplan24/vstopflow_liveness.json --out C:/ares/tmp/coplan24/vstopflow_liveness_check.json
```
   Require both exit0 and real count>=2 liveness: top-level `eligibleMenus > 0`, `parentStop0Menus > 0` (candidate
   bundle STOP0; naming preserved from launcher), `deployedStop0Menus > 0`, `byType.STANDARD_ACTION.countGe2Menus > 0`;
   candidate RUN exact 16 flags/no generator keys/`[POLICY] models=14` exact path verified by log. Zero top-level
   count>=2 STOP0 -> VOID/no cell (silent no-op bug).
5. **RANDOM sanity (METHOD 15, deployment flags; bug ceiling sanity only, not strength evidence):** 200 games each,
   seed 43202:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_vstop_flow --games 200 --concurrency 12 --seed 43202 --opponent RANDOM --out C:/ares/tmp/coplan24/vstopflow_random_candidate.json
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --games 200 --concurrency 12 --seed 43202 --opponent RANDOM --out C:/ares/tmp/coplan24/vstopflow_random_base.json
```
   Require both exit0; candidate win rate within 5.0 points of base; otherwise ALERT/stop inspect bug (VOID, not
   scientific NULL).
6. **Pilot screen cell (2 000 pooled = 1 000/direction, seed 43203; one cell at a time, no generation/training during
   cell; assert out/log absent):**
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop_flow:zero_world --swap --games 1000 --concurrency 12 --seed 43203 --members zero_world_vstop_flow=C:/ares/bundles/zero_world_vstop_flow/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan24/vstopflow_pilot_cell
```
   Save `vstopflow_pilot_cell.log`; require both owner gates comparable on `served_net1282`, `[LEAGUE] net counts [3,3]`,
   `failedGames=0` both directions, swap gap <=5, non-model flags equal, no `--gate-off`, same classpath/classes/build
   hash. **Locked pilot rule:** GO_TO_CONFIRM iff pooled point >= **50.5 %** AND 95 % CI low > **48.0 %** AND swap
   direction gap <=5 AND 0 failed; otherwise **PILOT_STOP** (archive, no confirm, no promotion; screen reject, not
   closure). State plainly: 2k GO_TO_CONFIRM is a weak screen (under true null it passes a substantial fraction) and is
   not evidence; the 4k confirm is the verdict. Missing/failed/crashed/zero-game/log error = VOID fix/rerun identical;
   never NULL.

### 3.5 Stage 4 - confirm/anchors on pilot GO (3:30-5:45; PASS only)

1. **Locked confirm cell (4 000 pooled = 2 000/direction, seed 43204; strict no `--gate-off`):**
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop_flow:zero_world --swap --games 2000 --concurrency 12 --seed 43204 --members zero_world_vstop_flow=C:/ares/bundles/zero_world_vstop_flow/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan24/vstopflow_confirm
```
   `--swap --games N` = N per direction = 2N pooled. Exact boundaries: **PASS** = pooled >= **52.0 %** AND 95 % CI low
   **> 50.0 %**; **NULL** = pooled < **51.5 %**; **band/repeat** = `51.5 <= pooled < 52.0` OR pooled >=52.0 with CI low
   <=50.0. In band/repeat run fresh seed **43205** identical command/out `vstopflow_confirm2` (4 000 pooled); adopt only
   if combined 8 000 pooled >=52.0 % and combined 95 % CI low >50.0 % (both seeds recorded, gap<=5, 0 failed), else
   NULL. On PASS fresh-seed confirm **43210** (`vstopflow_final_confirm`, same command, `--seed 43210`, 4 000 pooled)
   must also reach pooled >=52.0 % and CI low >50.0 %.
2. **Anchors on PASS** (no deploy/push/main/served edit; nominal baselines 58.6 %/43.24 % under zero-consistency shared
   stop-id fix; if preflight nonzero branch, historical baselines stale, re-run/report under fixed build without stale
   comparison):
   - NETWORK 4k seed **18201**, out `C:/ares/tmp/coplan24/net_vstop_flow.json`:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_vstop_flow --games 4000 --seed 18201 --out C:/ares/tmp/coplan24/net_vstop_flow.json
```
   - Champion-brick anchor 4 000 games/direction seed **0** (forward strict no `--gate-off`, reverse ruler-side
     `--gate-off` only as L765 declares):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop_flow:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --members zero_world_vstop_flow=C:/ares/bundles/zero_world_vstop_flow/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan24/champ_vstop_flow_fwd
py -3 ml/league_run.py --axis bundle --pairs champion_nosell_l5:zero_world_vstop_flow --games 4000 --concurrency 12 --seed 0 --gate-off --members champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models,zero_world_vstop_flow=C:/ares/bundles/zero_world_vstop_flow/models --out C:/ares/tmp/coplan24/champ_vstop_flow_rev
```
   Record 0 failed, forward/reverse/pooled/gap, engine build/classpath/classes hash.

## 4. Stage table, clock, disk/retention, no-silent-no-op, what NOT to do

**Clock:** declared box **6 h total for Stages 0-4 plus post-PASS confirm+anchors**, origin
`C:/ares/tmp/coplan24/plan_start.txt`. Nominal: Stage 0 0:00-0:15; Stage 1 0:15-0:45 (hard box 0:50; replay/validator
VOID fix/rerun identical inside box); Stage 2 0:45-2:00 only after Stage 1 GO (hard box 2:00); Stage 3 2:00-3:30
(bundle/gate/liveness/RANDOM/pilot cell; pilot cell time-box 45 min); Stage 4 3:30-5:45 only after pilot GO (start
confirm only if elapsed <=4:45; do not start fresh confirm/anchors without ~90 min left; hand remainder to next signed
step if box ends). One cell at a time; no generation/training during a cell. If Stage 1 FILTER_REJECT, Stage 2
probe FILTER_REJECT/screen NO_GO, Stage 3 gate/liveness/RANDOM fail, or pilot PILOT_STOP: stop, archive, no later
stages, hand §6.

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.2 GiB); targets absent; zero_world RUN exact 16 flags (symmetric=true) & model hashes vs coplan20; zero_world_vstop frozen hashes/prev9; STANDARD_ACTION meta; coplan22 pilot bare 240-row list + stats ddof=1 + meta counters; coplan23 labels sha/counters; stored commits recorded; packs/names read-only; no JVM; plan_start | existing Java/Python suites (incl. updated parent_stop_preflight tests) pass; `mvn compile` exit0; assertions fail loud |
| 1 replay + teacher validation | 0:15-0:45 | new `RelabelVgapDiagnostic` + `SelfPlayMain --mode relabelvgap`; `ml/vstop_outcome_replay.py --bundle zero_world --out C:/ares/tmp/coplan24/vstop_outcome_replay.json`; `ml/vstop_outcome_validate.py --replay ... --pilot .../coplan22/advlabel_pilot.json --pilot-stats ... --pilot-meta ... --out .../coplan24/vstop_outcome_validate.json` | Java compile + `RelabelVgapDiagnosticTest` + existing stop-gate/vstop tests; launcher/validator tests; replay exit0 rows=240/noCaptureRetries=7/noCaptureRetries exact/mismatch=0; validator exit0 GO or exit1 VOID/exit3 FILTER_REJECT; exact schema/drift/counters; locked bars mean_delta_stop>=0.5, diff>=1.0, bootstrap CI low>0 (seed43120 4000), n_stop/n_act>=20; sampling caveat/power disclosed; no post-hoc tuning |
| 2 flow labels + probe + retrain + screen | 0:45-2:00 (only Stage 1 GO) | `ml/vstopflow_collect.py --bundle C:/ares/bundles/zero_world_vstop --out C:/ares/tmp/coplan24/vstopflow_labels.json --games 200 --threads 14 --seed 43200`; `ml/vstopflow_probe.py --labels ... --preflight ... --out .../vstopflow_probe.json`; `ml/train_vstopflow_policy.py --labels ... --parent C:/ares/bundles/zero_world_vstop/models/policy --preflight ... --out C:/ares/runs/zero_world_vstop_flow/policy --seed 1 --epochs 10 --lr 1e-3 --weight-decay 1e-2 --batch 64`; `ml/vstopflow_screen.py --labels ... --parent-policy ... --candidate-policy ... --preflight ... --out C:/ares/tmp/coplan24/vstopflow_screen.json` | collector exit0 schema/counters/log; probe exit0 GO / exit1 VOID / exit3 FILTER_REJECT (rows>=6000, deployedStop0Rows>=100, splits/class floors); trainer exit0 exact hyperparams, atomic staging under exact run root, val loss, 13 heads byte-equal, frozen buffers, weights distinct from parent and zero_world, metrics schema+DONE, no ce_metrics, forward<=1e-4; screen full metrics/hash/manifest/head/buffer/val recompute; GO iff val loss<parent, stop_rate[.02,.85], n_pred>=20, precision>=max(.50,p_v+.10), recall>=.20, F1>=.25, flips>=20, stop_rate<=min(.85,p_v+.10); VOID1/NO_GO3/GO0 |
| 3 bundle/gate/liveness/RANDOM/pilot | 2:00-3:30 (only Stage 2 GO) | bundle `zero_world_vstop_flow` (commit set truthfully a181b59b; zero_world_stored_commit fb944acb); gate `brick_gate.py ... served_net1282 --lineage-cycle 9 --champion 2026-12-12_ach1282/models`; `parent_stop_preflight.py --bundle zero_world_vstop_flow --out C:/ares/tmp/coplan24/vstopflow_liveness.json --games 50 --threads 14 --seed 42200`; `vstop_liveness_check.py --json ... --out .../vstopflow_liveness_check.json`; RANDOM 200 seed43202 candidate+base; `league_run.py --axis bundle --pairs zero_world_vstop_flow:zero_world --swap --games 1000 --seed 43203 ... --out C:/ares/tmp/coplan24/vstopflow_pilot_cell` | gate exit0 COMPARABLE no extra-mask/gate-off; liveness top-level eligible>0/parentStop0>0/deployedStop0>0/countGe2>0; RANDOM within 5 pts; pilot gates comparable/net [3,3]/0 failed/gap<=5/same classpath/classes; GO_TO_CONFIRM iff pooled>=50.5 & CI low>48.0 (weak screen); else PILOT_STOP no closure |
| 4 confirm/anchors | 3:30-5:45 (only pilot GO) | confirm seed43204 4k pooled strict no gate-off; band seed43205 combined8k; fresh confirm seed43210 4k; NETWORK 4k seed18201; champion fwd/rev 4k/dir seed0 reverse ruler-side gate-off only | PASS>=52.0 & CI low>50.0; NULL<51.5; band/repeat exact combined criterion; fresh confirm same; 0 failed/gap<=5; anchors recorded with build/classpath/classes; no deploy/push |

**Disk/retention.** No raw corpus, pack, merge or mix; new artifacts under `C:/ares/tmp/coplan24/`: replay JSON ~6 MB,
validator/labels/probe/screen/liveness JSONs/logs (flow labels ~60 MB, replay ~6 MB) < 80 MB, candidate run
`C:/ares/runs/zero_world_vstop_flow/policy` (<50 MB), bundle copy `C:/ares/bundles/zero_world_vstop_flow` (<50 MB);
total <200 MB; C: free ~187.2 GiB essentially unchanged (keep >180 GiB). Keep existing coplan22/coplan23
labels/pilot/run/bundles as frozen evidence; never delete models/bundles/live packs; no D: writes (names D: read-only if
used); no `system.properties`/pom edits. If any space refusal: run `py -3 ml/disk_audit.py` first; never shrink the
experiment; never delete models/bundles/live packs.

**No-silent-no-op table.** `RelabelVgapDiagnostic`/`--mode relabelvgap` locked args, exact capture seeding mirror,
never forces/never mutates scores, Java existing-`--out` refusal/no write on failure, reads `SearchScores.peek`,
accepts finite/`-Infinity`, rejects NaN/+Inf, strict-`>` first-max, expected formula `(policyId==0 || bestActIndex<0) ?
policyIndex : bestActIndex`, precedence deployed-STOP retry -> unscoredActMenus no row -> row, double gap arithmetic,
JSON/log cross-check; `vstop_outcome_replay.py` exact flags/command/path/no-overwrite/log checks; `vstop_outcome_validate.py`
exact schema/meta/stats ddof=1/drift check, bars/VOID/FILTER/GO, bootstrap seed; `VStopFlowLabelCollector`/`--mode
vstopflow` includes deployed STOP0 rows with exact counters/log/schema, `--mode vstop` unchanged; `vstopflow_collect.py`
exact flags/command/path/log checks; `vstopflow_probe.py` exact liveness/contrast/deployedStop0 floor; `train_vstopflow_policy.py`
exact hyperparams/run-root staging, masked pair loss, VAL selection, frozen buffers/metadata/13 heads/truthful
MODEL_INFO/metrics/DONE, weights distinct; `vstopflow_screen.py` full schema/hash/manifest/val loss recompute, first-max
metrics, calibration bar, tolerance-free parent diagnostic; `parent_stop_preflight.py` coplan24 prefix; liveness checker
top-level count>=2 STOP0 liveness; bundle/gate/cell/confirm/anchors exact flags/commit/classpath/classes, liveness guards.

**What NOT to do.** No KD consumer-repair claim/no KD trainer/screen; no new deployed V-gate/threshold flag or
hand-written rule; no direct V-gate substitution without explicit owner sign; no claiming V-gap is ground truth or
outcome-validated before Stage 1 GO; no changing bars, threshold 0, bootstrap seed/resamples, replay seeds/positions,
split/loss/hyperparams, probe/screen bars, pilot bar or confirm rule after seeing data; no post-hoc strata; no
fitting/validating on same games (Stage 1 states independent of seed43100 labels; Stage 2 flow labels seed43200 fresh
and game-disjoint; TEST never used for training/selection); no raw random forced-STOP imitation; no K=16 terminal-margin
repeat; no champion/NETWORK games/models/data/teacher/corpus (fixed rulers only after PASS; `zero_world_vstop` is the own
zero-lineage self-play candidate, not champion/NETWORK); no external opponent corpus; no edits to `zero_world`/
`zero_world_vstop`/served/`main`; no deleting models/bundles/live packs; no D: writes; no multiple cells at once; no
generation/training during a cell; no `--gate-off`/`--extra-mask` on candidate cell (confirm strict no gate-off; reverse
champion anchor uses ruler-side `--gate-off` only as L765 declares); no `--overwrite`; no reverting pre-existing dirty
worktree items; no ledger edits by co-planner; no deploy/push; no closure endpoint.

## 5. What a PASS licenses, attribution, and what NO_GO/NULL closes (METHOD 12)

- **PASS** (Stage 1 teacher-validity GO + Stage 2 probe GO + screen GO + 50-game liveness + pilot GO_TO_CONFIRM + confirm
  PASS + fresh confirm PASS; anchors recorded under same compiled build): a one-head `STANDARD_ACTION` policy fine-tune
  trained on dense matched-symmetric V-STOP labels (strict matched gap<0) collected on the self-play state distribution
  of the round-23 STOP candidate (including its deployed STOP0 rows) corrects the observed STOP-rate/self-play feedback
  shift and gives a stronger one-brick `zero_world_vstop_flow` player under the already-shared stop-id parity fix.
  Candidate bundle frozen as evidence, not deployed/pushed/served; keep replay/validator/labels/probe/screen/run/bundle
  as provenance; never delete models/bundles. **Attribution caveat:** labels are deterministic current-V
  decision-state-vs-afterstate comparisons (matched symmetric; afterstate/decision-state shift bias remains), not
  terminal-outcome ground truth; Stage 1 tests outcome direction on 240 paired states with low power and discloses
  sampling weighting; PASS attributes play difference to retraining the `STANDARD_ACTION` head on the candidate-self-play
  flow label distribution (seed43200) relative to parent under same corrected compiled classes, not to hand rules, other
  heads, value/phase/corpus changes, global equilibrium, or calibrated probability; no non-STOP-ordering claim. Self-play
  only.
- **Stage 1 FILTER_REJECT (exit3)** closes this 240-state paired-outcome validation of the matched V-gap STOP teacher at
  its locked bars (n_stop/act floors, mean_delta_stop>=+0.5, diff>=+1.0, bootstrap CI low>0); no Stage 2/bundle/cell;
  archive, hand §6. It does not prove the V-gap has zero value (low power at N=240); next attempts include a larger
  fresh paired sample, alternate labels/consumers, and blue only with its own outcome validation.
- **Stage 1 VOID (exit1)** closes nothing scientifically: replay drift/missing rows/noCaptureRetries mismatch/schema/
  seat-turn floor failure is pipeline/data-integrity flight; fix/rerun identical inside box; if persistent, hand to critic
  as OPEN (implementation).
- **Stage 2 probe FILTER_REJECT (exit3) / screen NO_GO (exit3)** closes this one-iteration candidate-self-play flow-label
  retrain recipe (labels seed43200, binary pair loss seed1 epochs10 lr1e-3 wd1e-2 batch64, probe/screen bars); no
  bundle/gate/cell; keep run output as evidence; hand §6. It does not close the V-gap teacher (Stage 1 GO), a
  different consumer/teacher/horizon, or the direct gate (owner sign); fresh signed plan needed.
- **Stage 3 PILOT_STOP or Stage 4 NULL/band fail/fresh-confirm fail** closes `zero_world_vstop_flow` candidate (flow
  labels seed43200, one-head retrain seed1) on zero_world under shared fixed build; no post-NULL retuning; keep
  labels/run/bundle frozen; hand §6. Never present closure as endpoint.

## 6. RULE ZERO hand-over (ranked concrete next strength attempts; never "closed, therefore done")

1. **If Stage 1 FILTER_REJECT:** (a) **larger fresh paired-outcome validation** of the matched V-gap teacher, e.g.,
   480-800 `STANDARD_ACTION` states with K=16 shared worlds plus V-gap captured at fork decision (combine capture with
   `RelabelVgapDiagnostic`/Relabel harness), ~1-2 h, same bars with power updated from state sd; (b) **alternative STOP
   label estimator** with lower variance or different horizon: shorter-horizon (next-phase/one-round margin) or larger-K
   (K=64) paired labels sized from round-22/24 noise, fresh signed plan + reliability probe; (c) **value-scale/afterstate
   repair** before retraining any STOP consumer; (d) blue stop gate only after its own outcome validation; (e) fresh
   self-play corpus/teacher ideas with offline pre-screen; (f) owner-signed constraint change.
2. **If Stage 2 probe FILTER_REJECT/NO_GO or later cell fail:** the flow-distribution retrain did not resolve the
   STOP-rate/feedback shift -> name next attempts: (a) **iterated / mixed-state DAgger collection** (more than one
   iteration or mixing candidate-flow and zero_world labels, pre-registered mixture/liveness/contrast floors) if probe
   shows degenerate/insufficient flow contrast; (b) **margin-calibrated/STOP-rate-controlled target on VAL**
   (pre-registered threshold/confidence grid, fresh signed plan; prior low, same-data warning); (c) **direct V-STOP search
   gate** using matched `bestActScore - matchedStopScore` threshold 0 (or pre-registered margin) - owner sign required
   (constraint change: new deployed behavior flag/hand mechanism); (d) **blue STOP gate** (`PERFORM_BLUE_ACTION` STOP
   65535) with own paired-outcome validation first; (e) **outcome-validated labels / lower-variance target** on a live
   decision type and/or listwise/softmax consumer including STOP; (f) fresh self-play corpus/world/opponent behavior with
   offline pre-screen; observation/architecture/recurrence only with new pilot evidence; (g) explicit owner constraint
   change (data source/teacher/ruler/compute; self-play-only stands; owner declined champion/NETWORK teacher L769;
   owner's own games not re-proposed).
3. **If PASS:** freeze `zero_world_vstop_flow` as evidence (no deploy/push/main/served edit), run anchors recorded; next
   fresh co-planner builds the next strength plan on top of it / next lever; search continues (RULE ZERO).

## The one number

**0 deployed non-STOP action changes from 498 changed non-STOP policy argmaxes** - under `zero_world`'s exact
`rankThis` search both parent and round-23 candidate deploy `bestCard` for every non-STOP policy argmax, so the
42.3 % policy-argmax change is behaviourally inert; 326/1 176 candidate-non-STOP TEST rows are count==2 auto-preserved
and count>=3 preservation was 352/850 = 41.4 %, disclosed but not a repair claim. **240** paired K=16 round-22 states
(`mean +0.275`, state sd ddof=1 `4.453468079959885`, CI [-0.274, +0.841]) have never been compared to the matched V-gap
label: Stage 24 first validates that teacher (GO only if `mean_delta_stop >= +0.5`, `diff >= +1.0`, bootstrap CI
low > 0; low power disclosed: MDE80 ~1.67, ~39-43 % power at +1.0), then only if it passes collects new candidate-flow
self-play labels (seed43200, including deployed STOP0 rows) and retrains the single `STANDARD_ACTION` head warm-started
from `zero_world_vstop` to target the real STOP-rate/feedback shift, followed by exact gate/liveness/RANDOM/2k
pilot/4k confirm/anchors; self-play only, no champion/NETWORK data/teacher/corpus, no external corpus, no hand-written
deployed rules, no model/bundle deletion, no D: writes, no silent no-op, no closure as endpoint.
