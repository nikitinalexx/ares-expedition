# COPLAN round 22 (revised after Review 53) - the zero lineage: paired counterfactual quality labels for the live STANDARD_ACTION stop gate (measured parent-STOP0 prevalence preflight + stop-id parity fix + continuous advantage target, pilot-first, 16/12)

Co-planner proposal for the adversarial critic, revision of `docs/COPLAN_round22.md` after Review 53
(`docs/reviews/critic_coplan_round22.md`; every blocking change in Review 53 §E1-8 is incorporated below, plus
the cheap optional notes where stated). This plan is written jointly for round 22 under the owner's
self-play-only, new-information-first rules. No code, ledger, cell, generation or training was edited or started by
the co-planner; this file is the only write.

Read for this plan: `docs/WHAT_IS_TRUE.md`, `docs/METHOD.md`, `docs/DESIGN.md`, `docs/NOW.md`,
`docs/COPLAN_round19.md`, `docs/COPLAN_round20.md`, `docs/COPLAN_round21.md`,
`docs/reviews/critic_coplan_round21.md`, `docs/reviews/critic_coplan_round22.md`, recent ledger rows L762-L794
(especially L762/L765 rulers, L769 owner constraints, L786-L790 true-mask nulls, L791 round-18 listwise NO_GO,
L792/L793 value-corpus FILTER_REJECTs, L794 round-21 paired STOP/ACT pilot FILTER_REJECT), and read-only
code/instruments: `OnePlySearch.java` (`search` / `rankThis` / `stopId` at 2634 / line 2861 / `gatesMenu` /
`blueReturnedIndex` at 4243-4253 / line 2122 / `treeChoice` 1771-1772), `AgentDecisionService.java` (`choose`,
`standardAction`, `playAction`), `StandardActionDecisions.java`, `HandCardDecisions.java`,
`BlueActionDecisions.java`, `BuildCardDecisions.java`, `SearchScores.java`, `NeuralPolicy.java`
(`temperature=0` first-max strict `>` argmax), `MlpPhaseModel.java`, `RelabelGreedy.java`, `SelfPlayMain.java`,
`ml/stop_label_common.py`, `ml/stop_label_collect.py`, `ml/stop_label_probe.py`, `ml/train_stop_policy.py`,
`ml/stop_label_screen.py`, `ml/phase_model.py`, `ml/gen_corpus.py`, `ml/brick_gate.py`, `ml/league_run.py`,
`ml/bundle_vs_network.py`, `ml/disk_audit.py`, `ml/tests/*`; live
`C:/ares/bundles/zero_world/{RUN.json,models/policy}` and pack manifests read-only:
`C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}`, `D:/ares/tmp/names_2026-12a.json` (read-only),
`C:/ares/tmp/coplan21/stoplabel_pilot_stats.json`.

## 1. State read, the live target, parent-prevalence preflight, new information, mechanism, prior

1. **Best and rulers unchanged.** `zero_world` (zero lineage cycle 9, exact 16 flags) is **58.6 % [57.1, 60.1]**
   vs NETWORK at 4 000 (L762) and **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765);
   served champion 66.3 %. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762).
   All cheap single-brick true-mask variants are NULL (48.33, 49.34, 48.62, 51.01; L787-L790). Round 18 listwise
   search-ranking distillation is NO_GO (L791). Rounds 19/20 new-distribution value-corpus pilots both failed the
   locked offline value pre-screen (`M_pilot-M0_vol` R2 -0.003574 and -0.002318; L792/L793). Round 21 paired
   STOP-vs-ACT quality labels on live BUILD_CARD states passed every liveness check but failed both pre-registered
   quality bars at K=8 (`split-half sign agreement 0.571 < 0.60`, `positive-stop share 0.129 < 0.20`): mean
   STOP-ACT = -3.17 [CI -4.35,-1.96], state sd 9.49, median world-diff sd 18.64, median SE 6.59, split-half r 0.184
   (Spearman-Brown 0.311), MDE at 160 TEST states 2.10 (L794). Per the locked rule there was no 800-state full set,
   no trainer, no bundle and no cell.
2. **The live mechanism and the corrected evidence read.** Under `zero_world` flags (`rankOnly=true`,
   `fullTypes=""`, `policyChoice=""`, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN` only, `search.types`
   contains `STANDARD_ACTION`), `OnePlySearch.search` computes
   `stopId = type == STANDARD_ACTION ? StandardActionDecisions.STOP (0) : BuildCardDecisions.STOP (65535)` for
   scoring, but the `rankThis` STOP-gate branch at line 2861 compares
   `options.get(policy).id() == BuildCardDecisions.STOP` (65535) instead of `stopId`. For `STANDARD_ACTION` a
   policy STOP candidate has id 0, so the policy's STOP is never recognised: the branch falls through and returns
   `bestCard` (the highest-V non-STOP standard action) whenever a non-STOP candidate exists. On a `count>=2`
   standard-action menu the deployed player therefore always takes a standard action and never takes STOP,
   regardless of policy or value; only count==1 STOP-only menus return the policy's STOP 0.
   **The read-only cycle8 count — 85 055 count>=2 `STANDARD_ACTION` rows with 0 chosen STOP0 (263 673 kept rows,
   178 618 count==1 STOP-only rows) — is mechanically forced by the line-2861 bug and is NOT evidence that the
   parent policy never predicts STOP0.** It proves the bug exists, not the parent prediction distribution. The
   parent `STANDARD_ACTION` head (trained on `world_c8` CE; `MODEL_INFO.prev =
   C:/ares/runs/zero_cycle8/policy`, 9 laps) has unmeasured STOP0 prediction prevalence on count>=2 menus, and the
   round-21 `[SEARCH]` counter that mixes stop-bearing types (6.6 % declined broadly) does not measure
   `STANDARD_ACTION` STOP0. Similarly L724's 99.4 % conditional clock take-rate is measured under the buggy
   always-act behavior and is **not** evidence that STOP is beneficial; positive-STOP states may be rare, and the
   locked pilot bars below may reject.
   Other live stop-bearing policy gates were checked read-only: `BUILD_CARD` already has the stop gate but
   round-21's K=8 pilot rejected this target/design and its mean delta is negative; `PERFORM_BLUE_ACTION` has
   STOP 65535 but zero STOP-chosen count>=2 rows in cycle8 (parent always activates); `SELL_CARDS_LAST_ROUND` has a
   working STOP 65535 gate and stops 58 970/58 970 on all mayStop rows (no headroom sign; extra sales beyond the
   hand limit measured -3.4 points, L606/L607); `MULLIGAN` always stops on count>=2 rows (36k/36k); `DRAFT`/
   `DISCARD`/`PICK_PHASE` have no STOP and the policy card ordering is a play no-op under `rankThis`.
   The standard-action menu is the first action attempted in phase 3 (`AiThirdPhaseActionProcessor.processAgentTurn`:
   UNMI -> standard action -> blue action -> leftover builds -> endgame -> skip); whether to spend on a standard
   project/conversion or preserve resources is a live, frequent binary decision under policy control once the
   stop-id parity is corrected. The correction is a generic correctness fix (`stopId` instead of a hard-coded
   BUILD_CARD constant), not a hand-written rule, and applies equally to both bundles/players sharing the same
   compiled classes. For every non-`STANDARD_ACTION` type `stopId == 65535`, so behavior is logically unchanged
   there; `blueReturnedIndex` at line 4253 also hard-codes 65535 but is only the `bluePairs` diagnostic
   (`bluePairs=false` on `zero_world`, PERFORM_BLUE_ACTION only, stopId=65535), so it is not a live path and is
   fixed to `stopId` only as a diagnostic consistency change (or tested/annotated if left; plan fixes it to
   `stopId` with a test that behavior is unchanged).
3. **Measured parent-STOP0 prevalence preflight BEFORE any smoke/pilot (blocking Review 53 §E1).**
   - New tiny loud Java mode `ParentStopPrevalence.java` + `SelfPlayMain --mode parentstop` (no deployed player
     flag, no playouts, no DecisionLogs) plays full `zero_world` self-play games (`newGame()` both seats AGENT,
     same config as relabel) and installs a `DecisionProbe.Hook` that ignores search-busy simulations. On every
     real decision of the five stop-bearing types (`STANDARD_ACTION`, `BUILD_CARD`, `PERFORM_BLUE_ACTION`,
     `SELL_CARDS_LAST_ROUND`, `MULLIGAN`) it computes the parent policy's deterministic argmax index/id via
     `neuralPolicy.choose(decision, player.getDifficulty()!=null && player.getDifficulty().isStrongAgent())`
     (temperature 0, first-max strict `>`), records per type: menus, count==1 menus, count>=2 menus, parent
     STOP-argmax count (per-type stopId: 0 for STANDARD_ACTION, 65535 for the other four), deployed chosen
     STOP count from `afterChoice`, plus `STANDARD_ACTION` parent/deployed action-kind histograms and
     `parentStop0Menus`/`deployedStop0Menus` on count>=2. Missing/invalid `afterChoice` or invalid policy index is
     loud/counted (error -> nonzero); no mixed all-type counter is used for the decision rule.
   - New thin loud Python launcher `ml/parent_stop_preflight.py`:
```
py -3 ml/parent_stop_preflight.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan22/parentstop_preflight.json --games 500 --threads 14 --seed 42000
```
     Runs after Stage-1 compile/tests, **before** Stage-2 smoke/mini/pilot, time-box 5 min (expected ~3-5 min at
     ~3 games/s; if fewer than 200 eligible `STANDARD_ACTION` count>=2 menus after 500 games it extends to 1 000
     games inside the 5-min box; if still <200 records exact N and uses the bound; timeout/tool failure = ops/VOID,
     no pilot). Launcher refuses existing `<out>`, `<out>.log`, `<out>.log.meta.json`; canonical C: path under
     `C:/ares/tmp/coplan22/`; validates exact 16 bundle flags (allowing legitimate
     `[CONFIG] ares.haltOnOutOfMemory=true`), no generator/unexpected keys, `[SEARCH] one-ply on`,
     `[POLICY] models=14` exact bundle model path, `--mode parentstop`, and parses `[PARENT-STOP]` fields against
     JSON; exit 0 with counts (a nonzero parent STOP count is scientific data, not a launcher failure), nonzero only
     on config/log/JSON/integrity failure. Output JSON records `games`, `seed`, `eligibleMenus` (count>=2
     STANDARD_ACTION), `count1StopOnlyMenus`, `parentStop0Menus`, `deployedStop0Menus`, `parentStopRate`, exact
     one-sided 95 % Clopper-Pearson upper bound `1 - 0.05**(1/N)` when zero, `byType` counters for all five
     types, and action-kind histograms.
   - **Pre-registered decision tree (applied before smoke/pilot; no late arbitrary VOID):**
     * Let `p_hat = parentStop0Menus / eligibleMenus`; record `baseline_mode` in every collector/probe/trainer/
       screen/cell artifact.
     * **Zero branch (`parentStop0Menus == 0`):** record `baseline_mode = "preflight_zero_consistency"`, report N
       and the exact zero-count 95 % upper bound `u = 1 - 0.05**(1/N)`. The generic parity fix is consistent with a
       no-op on the observed live sample (not proven globally); historical 58.6 %/43.24 % remain nominal
       reference with the shared-fix disclosure. In smoke/pilot/full, `rejectedDeployedStop` is a consistency
       check expected at zero; pre-registered stray tolerance is **1 %** of eligible captures (below).
     * **Nonzero branch (`parentStop0Menus > 0`):** record `baseline_mode =
       "shared_parity_baseline_change"`. The generic parity fix is declared a **shared baseline change**: both
       cell arms and all anchors run the same fixed compiled classes; historical 58.6 %/43.24 % are **pre-fix
       stale** (not used as current no-op evidence); the cell compares candidate vs `zero_world` under the fixed
       build; PASS requires confirm and anchors re-run under the fixed build (no comparison to stale numbers). The
       screen/trainer `parent predicted STOP count == 0 on TEST` (trainer: parent non-STOP on every TEST state) is
       only a Java/Python consistency check on rows already filtered to deployed non-STOP; it is not independent
       proof the fix was a no-op.
     * **Counted-retry tolerance in both branches (instead of late brittle VOID):** Java/collector log separates
       `rejectedDeployedStopEvents` (captured eligible attempts whose deployed choice is STOP0), 
       `rejectedDeployedStopPositions` (requested positions that hit >=1 such rejection), `noCaptureRetries`
       (turn/eligibility/no-snapshot retries, allowed), `missingAfterChoiceErrors`, `invalidChoiceErrors`,
       `forceUseFailures` (the last three must be 0; any nonzero is loud/VOID implementation). Rejected deployed
       STOP positions are retried/counted and never written as ACT. Pre-registered tolerance:
       `tol = 0.01 if p_hat == 0 else min(0.10, max(0.02, 2*p_hat))`; define observed rejected fraction
       `r_rej = rejectedDeployedStopPositions / max(1, rows + rejectedDeployedStopPositions)`; proceed iff
       `r_rej <= tol`. If `r_rej > tol`, stop with explicit VOID/OPEN implementation/integrity (no train/bundle/
       cell), record counts and hand to §6; this rule is fixed before data and cannot surprise after 46 min or
       2.5-3 h.
     * `parent_pred_STOP_count == 0` on TEST and parent-non-STOP on every TEST state are retained as integrity
       checks (VOID on mismatch), with `baseline_mode` recorded; they do not substitute for the measured preflight.
4. **Exact new information created by the primary.** Paired shared-world counterfactual terminal-margin labels on
   live `zero_world` self-play `STANDARD_ACTION` count>=2 menus:
   - Capture at an eligible `STANDARD_ACTION` menu with count>=2 and exactly one STOP candidate (id 0): snapshot
     `new MarsGame(game)`, record observation (1282 finite), menu ids/features (width 20 finite), turn, seat
     (0/1, A/B), positionKey = seed, and let the capture game continue with the deployed player (with the
     stop-id parity correction in place). `afterChoice` records the actual returned chosen index/id
     (`deployedChosenIndex`, `deployedChosenId`). The deployed chosen id must be non-STOP (`!= 0`); if a captured
     menu has deployed STOP id 0 on count>=2, that position is **ineligible/retry** (never silently used as ACT),
     counted as `rejectedDeployedStopEvents`/`rejectedDeployedStopPositions`, and checked against `tol` above.
   - For each of K=16 shared worlds `w=0..15` from fresh `new MarsGame(snapshot)` copies with the SAME worldSeed
     per arm/world: STOP arm installs one-shot `Force(STANDARD_ACTION, 0, capturedUuid, search::isBusy)` and plays
     the deployed continuation; ACT arm installs one-shot `Force(STANDARD_ACTION, deployedChosenId, capturedUuid,
     search::isBusy)` and plays the same continuation with the same worldSeed. Both arms are forced, both install
     equivalent `DecisionProbe.Hook`s (no DecisionLogs asymmetry), both require `Force.uses == 1` in every arm
     and every world (otherwise throw/reject row with loud counter), and both use the same snapshot and
     worldSeeds. Record paired `stopWorlds[w]`, `actWorlds[w]`, `worldSeeds[w]`; `delta_i =
     mean(stopWorlds_i) - mean(actWorlds_i)` (positive = STOP is better), per-world paired difference
     `d_iw = stopWorlds_iw - actWorlds_iw`.
   - **Continuous advantage target (locked a priori):** `tau = 2.0` margin points, `t_i = clip(delta_i / tau,
     -3.0, 3.0)`, `p_i = sigmoid(t_i)`. Soft target saturates at `p(sigmoid(±3)) = 0.952574../0.047426..` whenever
     `|delta_i| > 6` margin points; this is a locked loss, not tuned after pilot labels, and is **not** claimed to
     be calibrated magnitude learning outside (-6,+6). Probe/metrics report the saturation share
     `|delta_i| > 6`, and mean/median/sd of `t_i` and `p_i`. For candidate logits over the real `count`
     candidates only (padded rows masked/ignored; indices validated in range), define
     `z_i = logit_i(stopIndex) - logit_i(deployedChosenIndex)` (log-odds of STOP against the deployed non-STOP
     action; softmax differences are shift-invariant). Loss `loss_i = softplus(z_i) - p_i * z_i`, whose optimum is
     `z_i = logit(p_i) = clip(delta_i/tau,-3,3)`; strictly convex in z. **Caveat:** this optimum is a binary
     STOP-vs-deployed-ACT log-odds target, NOT a guarantee that STOP is the argmax over all non-STOP candidates.
     At play the policy emits STOP only if STOP's logit is strictly greater than every real candidate's logit
     (first-max strict `>` matching `NeuralPolicy.pick`); the held-out screen's actual first-max STOP rate,
     precision and expected gain are the true test. (A future separate plan could target STOP margin over the
     maximum non-STOP logit or a listwise STOP-vs-pool soft target; not this locked design.)
   These are **quality** labels (counterfactual outcomes in shared worlds, METHOD 26), not raw forced-STOP
   imitation, not V/search scores (fixed point, METHOD 17), and not champion/NETWORK data (L769). Consumer:
   fine-tune **one** policy head (`models/policy/STANDARD_ACTION`) from `zero_world` on these labels; the other 13
   policy heads and all value/phase/mulligan bricks are byte-identical; one-brick policy swap cell under shared
   compiled classes. No new corpus, no raw pack spend, no value retrain. The objective remains one-step
   policy-conditional under the deployed continuation after the forced decision; a PASS licenses the whole-player
   effect of the fine-tuned head under the shared parity fix, not global equilibrium.
5. **Prior: low-moderate, with explicit rejection risk.** Positive: the live gate defect is structural and
   verified in code; the decision is frequent (~2.36 standard-action menus with options/game in kept cycle8 rows;
   27.7 % of rows offer a clock step); the consumer is a single existing policy head; the stop-id fix is generic
   correctness shared by both cell arms; the preflight/mini-probe/pilot ladder is cheap and can reject honestly.
   Negative: L724's 99.4 % clock take-rate under the buggy always-act behavior is NOT evidence STOP is beneficial;
   the deployed player may be right to take a standard action in most states (free heat/plant conversions are
   usually good), the mean STOP-ACT could be strongly negative and positive-STOP states a minority tail; parent
   STOP0 prevalence is unmeasured before the pre-registered 500-game preflight and may trigger the shared-baseline
   branch; K=16 paired terminal-margin labels remain noisy (expected SE ~4.66 at round-21 world sd 18.64);
   old critic/stop-gate substitutions were harmful (L95/L606). The locked pilot bars (`split-half sign agreement
   >=0.60`, `positive-stop share >=0.20`) may reject and will not be tuned. A NO_GO/MINI_STOP/NULL closes only
   this variant and hands to §6 (RULE ZERO).

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Paired STOP-vs-deployed-ACT quality labels for the live STANDARD_ACTION stop gate + measured parent-STOP0 prevalence preflight + generic stop-id parity fix + continuous advantage target (THIS PLAN)** | New live decision target and new paired counterfactual label type: `STANDARD_ACTION` STOP id0 vs deployed V-best non-stop action in K=16 shared worlds on current `zero_world` self-play states; continuous delta/tau soft target; consumer one `STANDARD_ACTION` policy head, other 13 heads/critics byte-identical. Generic correction `rankThis` compares the type's `stopId` (enables live policy STOP0; current 0 chosen STOP0 on count>=2 is tautological bug evidence, so a 500-game `parentstop` preflight measures parent STOP0-argmax prevalence first with pre-registered zero/nonzero baseline + tolerance branches). Self-play only, no external/champion data, no hand rules, no corpus spend. | Stage 1 instruments/tests + parentstop preflight ~1:45; Stage 2 smoke + 48xK4 mini + 240xK16 pilot ~46 min expected (hard time-boxes 10/8/75 min); if pilot GO and elapsed<=3:15 full 800xK16 ~2.5-3 h (180 min box); train/screen ~30 min; gate+cell ~45 min. Disk ~10-15 MB labels (record actual bytes). **Prior low-moderate.** | **PRIMARY.** Parentstop prevalence + mini early-stop control precede locked pilot; held-out TEST screen double-checked val recompute before bundle/gate/cell. |
| 2 | **Larger-K / variance-reduced continuous paired STOP-vs-ACT labels on BUILD_CARD (direct salvage of round 21)** | Same mechanism as L794 on BUILD_CARD, but K larger and continuous delta/tau target. Honest power from measured K=8 values: state delta sd 9.49, median world-diff sd 18.64, median SE(delta_i)=6.59, estimated true state variance ~47; K=16 gives expected SE~4.66 and full-mean reliability ~0.47 (split-half sign agreement ~0.60); K=32 gives SE~3.30 and reliability ~**0.64** by the same split-half algebra (`m*r/(1+(m-1)*r)` with r=0.311 for m=4: 1.244/1.933=0.643, not 0.69); MDE at 160 TEST states moves only ~2.10 -> ~1.8/1.7. Recompute from future observed K=16 data, not copied. Pilot 240xK16 ~46 min; 800xK32 ~5.1 h. Same BUILD_CARD target already rejected at K=8 with mean delta -3.17; policy always acts; lower prior than the new live target. | Full 800xK16 ~2.6 h; 800xK32 ~5.1 h; train/screen ~30 min; cell ~45 min. **Prior low.** | Named next if primary rejects on data-quality/live-target grounds; not primary. |
| 3 | **Search-amplified LABEL teacher / search-consistency data (determinizeSamples=4, pairs/playout, teacher decisions)** | New teacher labels/trajectories, but all amplifiers tested as deployed players are null/equal (determinizeSamples=4 58.64 vs 58.6; pairsTop=3 50.51; bluePairs 49.79; corpPlayout 48.45; playoutExtra 58.43; L768/L773/L778/L784), round-18 listwise distillation NO_GO L791, and previous search-as-teacher is closed in the champion lineage. Needs a cheap paired teacher-quality pre-screen (teacher action vs deployed action in shared worlds) before any 18k; teacher must be measurably better, not only different. | 1k pilot + teacher-quality paired screen ~1-2 h; if GO 18k ~1.5 h + pack ~7 GiB + CE/value member + cell ~3.5 h. **Prior low.** | Named RULE ZERO attempt; not primary (no teacher-quality evidence). |
| 4 | **Paired counterfactual value/action distillation on another live decision (PERFORM_BLUE_ACTION, PICK_PHASE, DISCARD_CARDS, DRAFT_CARDS) or from stronger search** | New labels possible for blue-action stop gate (parent currently never stops on count>=2; legal blue activation is usually beneficial so positive-stop tail may be small) or phase/draft/discard card choices (policy ordering is dead under `rankThis`; consumer would need value/search changes, and old phase paired audits are noisy L712-L717/L583-L615). Stronger-search value teacher has no measured stronger teacher and is policy-conditional. | Blue paired pilot ~46 min at K=16 + head train/screen; phase/value teacher days/uncertain. **Prior low.** | Deferred; `PERFORM_BLUE_ACTION` paired quality pilot is a named fallback if primary rejects; no value-corpus claim here. |
| 5 | **Fresh own-play corpus `zero_world` vs `zero_world` (current-distribution refresh)** | New trajectories but same distribution/recipe; own-play ladder stopped at +1.4 (L747), two new-distribution pilots failed the locked offline value pre-screen (L792/L793), `cycle8` remains the strongest value data by that screen. Could only test staleness, not new information; owner steer rejects same-data primary. | 1k pilot ~5.5 min + locked `league_pilot_screen.py`; on PASS 18k ~1.5 h + ~27 GiB raw deleted at pack + ~7 GiB pack + merge/train/gate/cell ~1.5 h. **Prior low.** | Not primary; do not force. |
| 6 | **Mask / recurrence / architecture / encoder probes on current data** | Four single-brick true-mask value/phase cells null (48.33/49.34/48.62/51.01; L787-L790); history/sequence probes NO-GO (L771/L776); recurrence multi-day Java; engine-size bump refused by algebra (L701); policy/ruler/action-token probes did not pay. Same-data capacity/architecture probes lack a measured deficit and owner steer says same-data tweaks are exhausted. | 1-3 h per probe or multi-day Java; no new data. **Prior low.** | Not primary; only as a separately signed hygiene/architecture plan if a new measurement demands it. |
| 7 | **Explicitly change a constraint (new data source/teacher/ruler/compute budget) with owner sign and cost** | Self-play-only constraint stands (L769). A new external teacher/data source or lower-variance ruler would be a different basin, but requires explicit owner sign and cannot be smuggled into a self-play plan. Compute-only changes (more worlds/positions) buy label precision at linearly higher cost and are priced in alternative 2. | Proposal with cost; owner decision. **No unilateral prior.** | Named only as a future owner-decision proposal if every in-constraint lever closes; never an endpoint. |

## 3. Locked primary design

### 3.1 Stage 0 - read-only preflight (0:00-0:15; paths on C: only)

- `py -3 ml/disk_audit.py`: record free GiB (expected ~187.3 GiB; live packs `cycle8`, `world_ps0`, `seed_zero` +
  rulers; no deletion now; no D: writes). Confirm absent immediately before every later writer:
  `C:/ares/tmp/coplan22`, and under it `parentstop_preflight.json`, `.log`, `.log.meta.json`;
  `advlabel_smoke.json/.log/.log.meta.json`, `advlabel_mini.json/.log/.log.meta.json`,
  `advlabel_pilot.json/.log/.log.meta.json`, `advlabel_full.json/.log/.log.meta.json`,
  `advlabel_*_stats.json`, `advs_screen.json`, `advs_cell`, `advs_cell2`, `advs_confirm`,
  `net_advstop.json`, `champ_advstop_fwd`, `champ_advstop_rev`;
  `C:/ares/runs/zero_world_advstop/policy` (and any staging sibling `.tmp`);
  `C:/ares/bundles/zero_world_advstop`. Create `C:/ares/tmp/coplan22` only after absence; record plan clock origin
  in `C:/ares/tmp/coplan22/plan_start.txt`.
- Confirm `C:/ares/bundles/zero_world/RUN.json` exact 16-key flag set (12 non-model + 4 model-path) and no
  generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/fullTypes/stopMargin/mustBuild keys:
  `ares.agent.search=oneply`, `search.symmetric=true`, `search.pairs=true`, `search.phasePlayout=true`,
  `search.playout=MULLIGAN`, `search.junkGate=MULLIGAN`, `search.junkMargin=117`, `search.determinize=true`,
  `search.determinizeSamples=1`, `search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN`,
  `ares.obs.layout=2026-12a`, `ares.agent.sell=false`, plus `ares.agent.models`, `ares.agent.valueModel`,
  `ares.agent.valueModel.phase`, `ares.agent.valueModel.mulligan`.
- Confirm model tree hashes against `C:/ares/tmp/coplan20/preflight.json` (policy `0b0b921b7f7b06f5`, value_1
  `47408ad3d8dbe26a`, value_2 `7cc7ce88f97ffd06`, value_3 `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan
  `7ea08f1e7264ec3a`); policy has 14 head dirs; `BUILD_CARD/model.json` obs1282/cand269/hidden[256,128]/
  weightsCount432901/schemaHash `6c7f954ec4d05e94`/modelHash `2773f40e76a04475`; **STANDARD_ACTION/model.json**
  obs1282/candFeatures **20**/hidden[256,128]/weightsCount **369157**/schemaHash `0d05f00f83333ee9`/modelHash
  `cb4435f2c565373b`; `MODEL_INFO.json` prev `C:/ares/runs/zero_cycle8/policy` (9 laps through `zero_cycle1`);
  temperature default 0 absent from flags.
- Confirm `C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}` exist read-only (not modified);
  `D:/ares/tmp/names_2026-12a.json` exists read-only (1282 names; indices 87 `mc`, 1236 `hand:cards/10`,
  1255 `hand:affordable_cards/10`, 997 `extra:round/40`). Verify baselines 58.6 % vs NETWORK 4k (L762), 43.24 % vs
  `champion_nosell_l5` 4k/dir (L765), cell SE ~0.79 at 4k. Record the read-only cycle8 facts only as bug evidence:
  263 673 kept STANDARD_ACTION rows, 85 055 count>=2 rows, 0 chosen STOP0 on count>=2, all kept rows have STOP
  candidate id0, 178 618 count==1 STOP-only rows; **this is mechanically forced by the bug and is NOT evidence of
  parent STOP0 prediction prevalence**. Confirm no JVM/cell/training running (`Get-Process java` empty). Verify Java
  compile/tests and existing Python suites pass before edits:
  `mvn -s .mvn/settings.xml -q -DskipTests compile` (if `.mvn/settings.xml` exists; else `mvn -q -DskipTests compile`),
  plus existing `py -3 ml/tests/test_stop_label_common.py`, `test_stop_label_collect.py`, `test_stop_label_probe.py`,
  `test_train_stop_policy.py`, `test_stop_label_screen.py`, `test_hand_mask.py`, `test_pack_merge.py`,
  `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`,
  `test_distill.py`. No owner question: L769 governs; both seats `zero_world` self-play.

### 3.2 Stage 1 - stop-id parity fix + parent-STOP0 prevalence mode + STANDARD_ACTION label instruments + tests (0:15-2:00; no training/cell)

#### 3.2a Java changes (generic correctness fix; parentstop + generalized relabel pilot tools)

1. **Generic live stop-gate parity in `OnePlySearch.search` (correctness fix, applies to both cell arms).**
   In the `rankThis` block, replace the hard-coded comparison
   `options.get(policy).id() == BuildCardDecisions.STOP` at line 2861 with
   `options.get(policy).id() == stopId`, where `stopId` is already computed at line ~2634 as
   `StandardActionDecisions.STOP` (0) for `STANDARD_ACTION` and `BuildCardDecisions.STOP` (65535) for other types.
   Consequences under the preserved `zero_world` flags:
   - `STANDARD_ACTION` with count>=2: if the policy's argmax is STOP id0, `stopId=0`, `mustBuild=false`,
     `stopMargin=0`, `junkGate` only `MULLIGAN` (so `gatesMenu(STANDARD_ACTION,player)` false), the branch returns
     the policy STOP index; if the policy's argmax is a non-STOP action, the function returns `bestCard` (the V-best
     non-STOP action), as before. `count==1` STOP-only menus are unchanged (return policy STOP either way). For every
     non-`STANDARD_ACTION` type `stopId == 65535`, so the comparison and policy-STOP behavior are logically
     identical to the old code (candidate id 0 is NOT treated as stop for those types); `BUILD_CARD` behavior is
     identical. No engine/model/layout/score/loss/flag change; do not change `bestOfStop`, `stopMargins`,
     `junkMargins`, `fullTypes`, `policyChoice`, or any bundle flags.
   - Also change `blueReturnedIndex` line 4253 from `BuildCardDecisions.STOP` to `stopId` **for diagnostic
     consistency only** (the function receives `stopId`; it is called only when `bluePairs=true` and
     `PERFORM_BLUE_ACTION` whose stopId is 65535, so behavior is identical; `bluePairs=false` on `zero_world`).
     Add a test pinning identical behavior. Audit/document remaining hard-coded `BuildCardDecisions.STOP` uses:
     `stopExploreStopIndex` line 2122 is generator-only `explore.stop` on BUILD_CARD (`stopExplore=false` in
     `zero_world`) and unchanged; `treeChoice` line 1771-1772 already computes `stopId`; no other live path compares
     to 65535 for `STANDARD_ACTION`.
2. **New tiny loud parent-STOP0 prevalence mode `ParentStopPrevalence.java` + `SelfPlayMain --mode parentstop`
   (pilot-only; no deployed flag, no playouts).**
   - `SelfPlayMain --mode parentstop` accepts `--out`, `--games` (default 500, must be >0), `--threads` (>0),
     `--seed` (long; default 42000) and builds full `zero_world` self-play games with the same `newGame()` shape as
     relabel (`AGENT` both seats, layout/flags from JVM properties). It installs a `DecisionProbe.Hook` that only
     counts real decisions (`!search::isBusy`); for every real decision of the five stop-bearing types
     (`STANDARD_ACTION`, `BUILD_CARD`, `PERFORM_BLUE_ACTION`, `SELL_CARDS_LAST_ROUND`, `MULLIGAN`) it computes the
     parent policy's deterministic argmax index/id via `neuralPolicy.choose(decision,
     player.getDifficulty()!=null && player.getDifficulty().isStrongAgent())` (temperature 0, first-max strict `>`;
     no engine turn consumed), records per-type counters: `menus`, `count1Menus`, `countGe2Menus`,
     `parentStopArgmaxMenus` (id == that type's stopId: 0 for STANDARD_ACTION, 65535 for the other four),
     `deployedStopChosenMenus` (from `afterChoice`, same stopId mapping), plus for `STANDARD_ACTION`:
     `parentArgmaxKindHistogram`, `deployedChosenKindHistogram`, `turn` bands and seat counts. `afterChoice` must be
     seen exactly once per counted decision, else loud throw/invalid counter. Games are seeded deterministically per
     game/seed (same `ScopedRandom` seed discipline as relabel; workers partition game seeds so the same `--seed` is
     reproducible across runs); no DecisionLogs, no generator hooks, no playouts. Writes aggregate JSON to `--out`
     (fields: `type="parentstop"`, `games`, `seed`, `threads`, `eligibleMenus` = STANDARD_ACTION countGe2Menus,
     `count1StopOnlyMenus`, `parentStop0Menus`, `deployedStop0Menus`, `parentStopRate`, `parentStop0Upper95`,
     `byType` object for all five types, histograms) and prints exact line:
     `[PARENT-STOP] games=<g> seed=<s> eligibleMenus=<n> parentStop0Menus=<k> deployedStop0Menus=<k> byType=<compact per-type menus/countGe2/parentStop/deployedStop>`
     (and for label mode `[ADV-LABEL]` below). Loud errors on bad args/policy index/missing afterChoice; no silent
     no-op (games>0, threads>0, out path nonempty).
3. **Generalize the paired-label pilot harness `RelabelGreedy.java` / `SelfPlayMain.java --mode relabel` to
   support `STANDARD_ACTION` in addition to existing `BUILD_CARD` behavior, removing all `forceId > 0` sentinels
   (pilot-only; no deployed player flag).**
   - Define explicit supported label targets: `BUILD_CARD` (stopId 65535, candidate width 269) and
     `STANDARD_ACTION` (stopId 0, candidate width 20). For a supported label type require
     `forceId == targetStopId` loudly (`IllegalArgumentException`/nonzero); unknown/unsupported label type or
     mismatched `forceId` throws. Remove every `forceId > 0` sentinel from the label path:
     * `RelabelGreedy.eligibility`: use explicit `labelType`/`targetStopId`; contains-check is unconditional
       `decision.candidates().stream().anyMatch(c -> c.id() == targetStopId)` for supported label types (missing ->
       ineligible/throw on capture); never test `forceId > 0`.
     * `ExploreCapture`: validate `decision.type() == type`, `count>=2`, **exactly one** candidate id equal to
       `targetStopId` (missing/duplicate -> loud throw), all candidate features length equal to target width (269 or
       20) and finite, observation length `ObservationBuilder.size()`=1282 finite, turn range `minTurn..maxTurn`,
       seat deterministic 0/1 from player name A/B (else throw for supported types). Set legacy `chosenId =
       targetStopId` explicitly for supported label types (never `forceId > 0 ? forceId : random`); for legacy
       non-label tests keep previous random/force behavior only outside supported label types.
     * `captureWithRetry`: deployed-STOP detection compares `hook.deployedChosenId == targetStopId` explicitly (not
       `<=0`); validate index range, chosen id != targetStopId, chosen id present; if deployed STOP reject/retry that
       position, increment `rejectedDeployedStopEvents` and `rejectedDeployedStopPositions`, log/print exact
       `[ADV-LABEL]`; missing `afterSeen`/invalid chosen id/Force.uses != 1 are **loud exceptions/counted**
       (`missingAfterChoiceErrors`, `invalidChoiceErrors`, `forceUseFailures`) never silent retries (no row written).
       No-capture attempts (turn/eligibility/no-snapshot) increment `noCaptureRetries` separately.
     * Generalize the paired forced-arm branch by `labelType` (SUPPORTED label type), never by making `buildCard`
       true; for `STANDARD_ACTION` never fall into the legacy unforced-greedy branch. Both arms force by id
       (`STOP` arm id targetStopId 0; `ACT` arm id deployedChosenId), both install equivalent
       `DecisionProbe.Hook`s (no DecisionLogs), share same snapshot/worldSeed/`PLAYOUT_SALT`, require
       `Force.uses == 1` for every arm/world (`requireForceUse` failure loud). Preserve legacy non-label branch for
       existing tests.
     * Define legacy `Row` fields for STANDARD_ACTION explicitly and validate JSON round-trip: `positionKey=seed`,
       `position=(int)seed`, `chosen=targetStopId` (0, not random), `forcedBuild=-1`, `forcedBuiltGreen=false`,
       plus all new fields (`type="STANDARD_ACTION"`, count, menuIds/menuFeatures width20, deployedChosenIndex/Id,
       stopIndex, stopWorlds/actWorlds/worldSeeds length K, observation length1282, originalMargin/greedyMargin
       means).
   - **`SelfPlayMain.relabel` explicit force handling:** inspect argument presence explicitly
     (`a.containsKey("forceId")`), not `forceId > 0`; for supported label types require explicit `--forceId` and
     require it equals the target stopId (0 for STANDARD_ACTION; 65535 for BUILD_CARD), reject any non-matching id
     and reject any legacy `--forcePhase >0` (conflict or unsupported for label types) loudly; for legacy non-label
     tests preserve prior effective-force behavior only outside supported label types. Validate minTurn/maxTurn,
     positions/worlds/threads/rate loudly as before.
   - **Exact log/report line (Stage 1 Java contract):**
     `[ADV-LABEL] type=<TYPE> rows=<n> requested=<N> rejectedDeployedStop=<p> rejectedDeployedStopEvents=<e> rejectedDeployedStopPositions=<p> noCaptureRetries=<r> missingAfterChoiceErrors=<m> invalidChoiceErrors=<i> forceUseFailures=<f>`
     where `rows` is the number of written valid rows, `requested` is the `--positions` argument, and
     rejected/no-capture/missing/invalid/force counters are exact integer counts. `rejectedDeployedStop` is the
     rejected-deployed-STOP positions count (same value as `rejectedDeployedStopPositions`, retained as the
     required compact field); `rejectedDeployedStopEvents` is attempt-level rejected deployed-STOP captures;
     `rejectedDeployedStopPositions` is the number of distinct requested positions that hit >=1 such rejection;
     `noCaptureRetries` counts turn/eligibility/no-snapshot retries;
     `missingAfterChoiceErrors`/`invalidChoiceErrors`/`forceUseFailures` must be 0 on any valid run else loud
     failure/VOID. No changes to models/layout/pom/system.properties.
4. **Java tests (`src/test/java/com/terraforming/ares/...`; no mocking/Assumptions skip):**
   - Add `StandardActionStopGateTest`: under zero_world-like flags, synthetic `STANDARD_ACTION` menu with STOP id0
     + non-stop actions: policy argmax STOP0 -> `search` returns STOP index; policy non-STOP -> returns V-best
     non-stop `bestCard`; count==1 STOP-only -> unchanged; `junkGate=MULLIGAN` does NOT gate STANDARD_ACTION (no
     freeRemoval override). Pin `stopId` mapping for **every** DecisionType: `STANDARD_ACTION`=0, every other type
     has old stopId 65535 mapping and identical policy-STOP behavior; test a non-STANDARD_ACTION menu containing a
     candidate id0 (synthetic) is NOT matched as stop by the gate; `BUILD_CARD` policy STOP65535 -> STOP and
     non-STOP -> bestCard unchanged; `blueReturnedIndex` behavior unchanged with its `stopId`. Also pin no other live
     path compares 65535 for STANDARD_ACTION and comment/test `stopExploreStopIndex`/`treeChoice`.
   - Add `ParentStopPrevalenceTest`: hook/policy argmax counting on synthetic decisions for all five stop-bearing
     types with per-type stopId mapping (STANDARD_ACTION id0 vs others id65535), zero and nonzero parentStop0 counts,
     missing/duplicate afterChoice loud, search-busy/other-seat ignored, JSON aggregate + `[PARENT-STOP]` line
     fields, deterministic game seeding; no-op args rejected.
   - Add/extend `StandardActionLabelHarnessTest` (plus `RelabelHarnessTest`): capture metadata for STANDARD_ACTION
     (count>=2, menuIds exactly one id0, stopIndex points at id0, menuFeatures width20 finite, observation 1282
     finite, turn/seat/positionKey); ACT arm forced by deployed chosen non-stop id in all K worlds; STOP arm forced
     by id0; both arms share same worldSeeds/snapshot and each `Force.uses==1`; an unforced ACT/double-use fails;
     deployed STOP0 rejected/counted and never written as ACT; missing STOP id0/duplicate id0 throws; non-STANDARD
     type with id0 in menu not misused; unsupported type/mismatched forceId (including `--forceId 0` for BUILD_CARD
     and nonzero for STANDARD_ACTION), missing explicit `--forceId`, legacy `--forcePhase` conflict, bad
     positions/worlds/threads/rate/turns all loud; Row JSON round-trip carries legacy fields (`chosen=0`,
     `forcedBuild=-1`, `forcedBuiltGreen=false`, `position`) and new fields/widths; `--seed0`/minTurn/maxTurn
     semantics and legacy default preserved; `[ADV-LABEL]` line exact counters for zero/nonzero rejected and
     missing-no-capture; legacy non-label behavior preserved. Keep existing `RelabelHarnessTest`,
     `PhaseForkCaptureTest`, `RelabelQArmSelectionTest`, `SearchConfigLivenessTest`, `RankingCompletenessTest`,
     `DecisionLogsTest` green.
   - Commands: `mvn -s .mvn/settings.xml -q -DskipTests compile`; then
     `mvn -s .mvn/settings.xml -q -Dtest=RelabelHarnessTest,PhaseForkCaptureTest,RelabelQArmSelectionTest,SearchConfigLivenessTest,RankingCompletenessTest,DecisionLogsTest,StandardActionStopGateTest,ParentStopPrevalenceTest,StandardActionLabelHarnessTest test`
     (use `mvn` without `-s` only if `.mvn/settings.xml` is absent) exit 0; no pom/system.properties change.

#### 3.2b New Python shared helper `ml/adv_label_common.py` + `ml/tests/test_adv_label_common.py`

Single imported source (METHOD 29; probe/trainer/screen never copy split/label/bootstrap code; new stack imports
`adv_label_common`, does not copy old BUILD_CARD/K8 constants; optional future parameterization of
`stop_label_common.py` is noted in §6):
- Constants: `TYPE="STANDARD_ACTION"`, `STOP_ID=0`, `OBS_SIZE=1282`, `CAND_FEATURES=20`, locked pilot/full
  `WORLDS=16`, `TAU=2.0`, `CLIP_T=3.0`, `SATURATION_ABS_DELTA=6.0`; `FEATURE_NAMES={87:"mc",1236:"hand:cards/10",
  1255:"hand:affordable_cards/10",997:"extra:round/40"}`.
- `validate_rows(rows, expected_worlds=16, expected_type="STANDARD_ACTION")`: exact fields/types; observation length
  1282 finite; count>=2; menuIds length count and contains `STOP_ID=0` exactly once; `stopIndex` in range and
  menuIds[stopIndex]==0; menuFeatures count×20 finite; `deployedChosenIndex` in range; `deployedChosenId ==
  menuIds[deployedChosenIndex] != 0` (deployed STOP invalid); positionKey positive unique integer; turn>=0; seat
  in {0,1}; stopWorlds/actWorlds/worldSeeds length K=expected_worlds finite/ints; any violation raises
  `ValidationError` (VOID exit 1).
- Quantities: `delta_i = mean(stopWorlds)-mean(actWorlds)`; per-world `d_iw = stopWorlds-actWorlds`;
  `world_sd_diff_i`; `t_i = clip(delta_i/TAU, -CLIP_T, CLIP_T)`, `p_i = sigmoid(t_i)`; `positive_stop_i =
  delta_i > +2.0`; saturation `abs(delta_i) > 6.0`; split by recorded positionKey:
  `key = uint64(positionKey)*2654435761 % 1000`, `<600` TRAIN, `600..799` VAL, `800..999` TEST; exact sorted
  positionKey lists + canonical JSON SHA256 manifest; deterministic state-level and two-level bootstrap (resample
  TEST states, then within each resampled state resample its K paired world differences; B=4000, RNG seed argument,
  percentile [2.5,97.5] method linear; precision excludes/counts zero-predicted-STOP resamples, expected gain uses
  all B; exact numerators/denominators/valid counts); noise diagnostics including mean/median/sd delta, median/IQR
  world-diff sd, median/IQR SE(delta)=world_sd/sqrt(K), split-half means/sign agreement/covariance/Pearson
  r/Spearman-Brown, positive-stop share delta>+2 both halves>0, fractions >2/<-2, arrays-differ fraction, MDE at
  160 TEST states, saturation share `|delta|>6`, mean/median/sd of t and p; action-kind/deployed-STOP distribution
  helper; parentstop JSON schema validation helper (fields/counts/upper bound/baseline_mode/tolerance formula).
- Tests: validation truth table every VOID class; target exact sigmoid/clipping at tau2/clip3 including ±3
  saturation values `0.952574..`/`0.047426..`; split by recorded positionKey known keys/manifest SHA256
  determinism/order/disjoint; two-level bootstrap known synthetic values, determinism, zero-stop resamples/valid
  counts, percentile convention; noise/MDE/reliability/saturation formulas; parentstop validation/tolerance formula
  zero and nonzero branches; no Assumptions skip.

#### 3.2c Parent prevalence launcher + collector `ml/parent_stop_preflight.py`, `ml/adv_label_collect.py` + tests

1. **`ml/parent_stop_preflight.py` + `ml/tests/test_parent_stop_preflight.py`:**
   CLI exact:
```
py -3 ml/parent_stop_preflight.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan22/parentstop_preflight.json --games 500 --threads 14 --seed 42000
```
   Thin loud launcher around `SelfPlayMain --mode parentstop` with bundle's exact 16 flags; refuses existing
   `<out>`, `<out>.log`, `<out>.log.meta.json` (preserving sentinels; writes `<out>.log.meta.json` only after all
   refusal checks and before launching Java, with command/elapsed/args/counters), canonical C: path under
   `C:/ares/tmp/coplan22/`; requires exact
   16 bundle flags (allow legitimate `[CONFIG] ares.haltOnOutOfMemory=true`; reject generator-only/unexpected ares
   keys/missing/mismatch), `[SEARCH] one-ply on`, `[POLICY] models=14` exact `--bundle` model path,
   `--mode parentstop`, `[PARENT-STOP]` line fields parsing against JSON, JSON aggregate schema, exit 0 even when
   `parentStop0Menus>0` (scientific count), nonzero only on config/log/JSON/integrity failure; captures
   stdout+stderr to `<out>.log`; time-box 5 min; prints summary including `baseline_mode` and tolerance. Unit tests:
   command all 16 flags/no others/mode parentstop/games/threads/seed, refusal existing out/log/meta sentinels,
   relative/D:/escape path refusal, bad bundle flags/generator flags/bad args loud, log validation catches
   missing/wrong config (accepts haltOnOutOfMemory=true, rejects unexpected), missing/wrong PARENT-STOP fields,
   JSON scalar mismatch/missing fields, mocked nonzero/missing output, zero and nonzero parentStop0 both exit 0 with
   recorded counts/branch, timeout/error nonzero; no Assumptions skip.
2. **`ml/adv_label_collect.py` + `ml/tests/test_adv_label_collect.py`:**
   CLI (same for smoke/mini/pilot/full varying positions/worlds/threads/seed0/seed/out):
```
py -3 ml/adv_label_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_pilot.json --positions 240 --worlds 16 --threads 14 --min-turn 1 --max-turn 20 --seed0 4110000 --seed 41101
```
   Requires/validates `--preflight` JSON (baseline_mode, eligibleMenus, parentStop0Menus, tolerance recomputed by
   `adv_label_common`); refuses existing `<out>`, `<out>.log`, **`<out>.log.meta.json`** (write meta only after
   refusal checks; meta includes exact command, elapsed, args, seeds, positions/worlds, preflight counts,
   baseline_mode, tolerance, rejected/capture counters); canonical C: path under `C:/ares/tmp/coplan22/`; reads
   bundle `RUN.json`, exact 16-key flag set (12 non-model + 4 model paths, no missing/extra/generator keys), requires
   `STANDARD_ACTION` in comma-separated `ares.agent.search.types` and `search=oneply`; builds Java command with
   `gen_corpus.classpath()`, `java -Xmx12g`, all 16 `-D` flags, `SelfPlayMain --mode relabel --out <out> --type
   STANDARD_ACTION --forceId 0 --rate 1.0 --positions <N> --worlds <K> --threads <T> --minTurn <a> --maxTurn <b>
   --seed0 <s0> --require any`; captures stdout+stderr to `<out>.log`; requires Java exit0, JSON nonempty list,
   `validate_rows` valid, exact 16 `[CONFIG]` lines, **allows only legitimate extra `[CONFIG]
   ares.haltOnOutOfMemory=true`** (rejects any other extra ares/generator key), `[SEARCH] one-ply on`, `[POLICY]
   models=14` from exact `--bundle` model path, `--mode relabel`, and parses exact `[ADV-LABEL]` line:
   `type=STANDARD_ACTION rows=<n> requested=<N> rejectedDeployedStop=<p> rejectedDeployedStopEvents=<e>
   rejectedDeployedStopPositions=<p> noCaptureRetries=<r> missingAfterChoiceErrors=<m> invalidChoiceErrors=<i>
   forceUseFailures=<f>` (requires `rejectedDeployedStop == rejectedDeployedStopPositions == p`).
   Requires `rows == len(rows)`, `requested == args.positions`, `missingAfterChoiceErrors==0`,
   `invalidChoiceErrors==0`, `forceUseFailures==0`; computes `r_rej = p / (rows + p)` and requires `r_rej <= tol`
   from pre-registered rule (zero branch tol=0.01, nonzero branch tol=min(0.10,max(0.02,2*p_hat))); if exceeded ->
   loud nonzero VOID/OPEN (no training/cell), preserve JSON/log/meta evidence for diagnosis and archive. Distinguishes
   rejected events/positions from noCaptureRetries cleanup. Unit tests: command all 16 flags/no generator flags/type
   STANDARD_ACTION/forceId 0
   exact/args; refusal existing out/log/meta preserving all sentinels, relative/D:/escape refusal, bad bundle
   RUN/key set/generator flags/missing STANDARD_ACTION in search.types/bad positions/worlds/threads/turns/rate;
   log validation accepts haltOnOutOfMemory=true while rejecting unexpected/generator/missing/mismatch configs,
   missing search/policy lines/wrong model path/missing relabel mode; exact `[ADV-LABEL]` parse including zero and
   nonzero/handled rejected counts, tolerance pass/fail, missing/invalid fields, mismatch rows/requested,
   missingAfterChoice/invalid/force failures; mocked Java failure/missing/malformed JSON/log; preflight validation
   branches; no Assumptions skip.

#### 3.2d New Python probe `ml/adv_label_probe.py` + `ml/tests/test_adv_label_probe.py`

Analysis-only (no model/training; writes JSON; refuses existing out; canonical C: output path; `--stats-only`
imports no torch and evaluates structure/liveness only). CLI supports locked pilot/full plus the cheap mini-probe
stage; the pilot/full path keeps K=16 constant/check (key `selected_worlds_K16`, never old K8):
- Pilot:
```
py -3 ml/adv_label_probe.py --stage pilot --rows C:/ares/tmp/coplan22/advlabel_pilot.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_pilot_stats.json --bootstrap 4000 --seed 41101
```
- Full stats-only:
```
py -3 ml/adv_label_probe.py --stage full --rows C:/ares/tmp/coplan22/advlabel_full.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_full_stats.json --bootstrap 4000 --seed 41102 --stats-only
```
- Mini (separate, no locked-bar tuning/quality reject):
```
py -3 ml/adv_label_probe.py --stage mini --rows C:/ares/tmp/coplan22/advlabel_mini.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_mini_stats.json --bootstrap 4000 --seed 41301
```
- Validate names exact 1282 length and four feature indices; validate rows via common with expected K (16 for
  pilot/full, 4 for mini) and type STANDARD_ACTION; malformed/names mismatch/preflight schema mismatch -> VOID
  exit1. Full row validation includes obs1282 finite, menuFeatures count×20 finite, menuIds exactly one STOP0,
  stopIndex match, deployedChosenId=menuIds[deployedChosenIndex]!=0, unique positive positionKey, seat in {0,1},
  turn range, K constant, finite arrays length K. Report delta mean/median/sd/bootstrap CI, fractions >+2/<-2,
  saturation diagnostics (`abs(delta)>6` share, mean/median/sd of t and p), per-seat diagnostics, turn bands
  (`<=8`,`9-14`,`>=15`), feature strata diagnostics (mc, hand, affordable, round), deployed action-kind/STOP
  distribution from rows (selected `deployedChosenId` histogram; STOP is never deployed), and `policy_stop_counters`
  read from preflight JSON (`parentStop0Menus`, per-type counts, baseline_mode, tolerance) plus `[PARENT-STOP]`
  summary (not only the mixed `[SEARCH]` aggregate). Liveness checks (VOID exit 1 on failure): rows>=200 pilot
  (`--stats-only` full >=640; mini rows>=24), both seats present (each >=1), `turn<=8 >=50` and `turn>=9 >=50`
  (pilot/full; mini explicit floors `turn<=8 >=8` and `turn>=9 >=8`), arrays differ>=10% (pilot/full; mini explicit
  floor >=0.05), K constant ==16 (pilot/full) / ==4 (mini), all row schema valid. Collector
  failure/missing/malformed JSON/refusal => VOID.
- **Pilot quality bars (FILTER_REJECT exit 3 ONLY when liveness passes and either fails):** split-half sign
  agreement >= **0.60**; positive-stop share (`delta_i > +2.0` AND both halves >0) >= **0.20**. Locked bars; no
  post-hoc changes. Report paired world-diff sd/IQR, SE(delta) at K=16 median/IQR, split-half covariance/r/
  Spearman-Brown, MDE at 160 TEST states, and estimates honestly; a pilot pass licenses only Stage 3, not a truth
  claim. `--stats-only` ignores quality bars: PASS_STATS exit 0 iff liveness passes else VOID exit1. Mini NEVER
  runs quality FILTER_REJECT: PASS_MINI exit0 if mini liveness passes else VOID exit1 (its pre-registered
  early-stop/continue rule is evaluated by the operator from its JSON and recorded per §3.3, no tuning of locked
  bars). Exit mapping exact: **VOID exit1** = implementation/format/liveness/integrity/refusal; **FILTER_REJECT
  exit3** = only a pilot quality bar failed; **GO exit0** = all pilot liveness + both quality bars pass; mini
  PASS_MINI exit0 / VOID exit1; stats-only PASS_STATS exit0 / VOID exit1.
- Tests: synthetic valid rows known deltas/split-half/positive-share/saturation/t-p; every VOID class exit1;
  only pilot quality bars exit3; liveness boundary truth table rows floors/turn coverage/arrays-differ/seats/
  duplicates/K16 mismatch and K4 mini; stats-only PASS_STATS/VOID only and no quality reject/no torch; mini has no
  quality reject and K4 key; names index validation; preflight counters included; bootstrap/MDE/reliability/
  saturation finite deterministic; `--out` existing preserves sentinel; C: path guard; no Assumptions skip.

#### 3.2e New Python trainer `ml/train_adv_policy.py` + `ml/tests/test_train_adv_policy.py`

- CLI:
```
py -3 ml/train_adv_policy.py --labels C:/ares/tmp/coplan22/advlabel_full.json --parent C:/ares/bundles/zero_world/models/policy --out C:/ares/runs/zero_world_advstop/policy --seed 1 --epochs 6 --lr 1e-4 --weight-decay 1e-2 --batch 64 --tau 2.0 --clip-t 3.0
```
(`--tau` must equal locked 2.0 and `--clip-t` must equal 3.0, else loud refusal; `--out` refuses existing,
C:-only canonical; **no partial output on any failure**: build/export/check in a C: staging sibling directory and
atomically move into `--out` only after all checks pass, removing failed staging; `--out` absent on any failure/
VOID/NO_GO including late export failure).
- Warm-start **only** `STANDARD_ACTION` head via `phase_model.load_exported` from `parent/STANDARD_ACTION`; assert
  meta decisionType `STANDARD_ACTION`, obsSize 1282, candFeatures 20, hidden [256,128], clip 5.0, weightsCount
  369157, schemaHash `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`; parent mean/std buffers copied and frozen
  (`requires_grad=False`, assert byte-unchanged after training). Generalize `StopHead` to candFeatures 20; CPU
  deterministic seed (`torch.manual_seed(seed)`, deterministic algorithms). Document/test
  `phase_model.export_from_arrays`/`load_exported` contract for `decision_type="STANDARD_ACTION"` and
  `model_hash_value="cb4435f2c565373b"` including weightsCount = 369157 (mean/std 2564 + 366593 parameters) and
  modelHash/schemaHash preserved.
- Validate labels via `adv_label_common.validate_rows` K=16/type STANDARD_ACTION (malformed/nonfinite/empty split
  -> VOID exit1); recompute split/manifest via common; reject any target index outside real `count`; **mask padded
  candidates / compute logits only over real `count` candidates** (loss gathers only actual stopIndex and
  deployedChosenIndex rows; padded positions carry no loss contribution and are tested not to change loss);
  select best epoch by **lowest VAL loss only**; TEST rows never used in training/selection. Verify parent policy
  predicts non-STOP (argmax id != STOP 0) on every TEST state before training else VOID (consistency check on
  filtered rows, not parity-no-op proof). Compute `delta_i`, `t_i=clip(delta_i/tau,-clip_t,clip_t)`, `p_i=sigmoid(t_i)`;
  loss over TRAIN states only: `z_i = logit_i(stopIndex) - logit_i(deployedChosenIndex)` over real candidates,
  `loss = mean(softplus(z_i) - p_i*z_i)`; Adam lr 1e-4, weight_decay 1e-2, batch min(64,n_train), up to 6 epochs;
  record history train/val losses, `t/p` saturation diagnostics, and parent val loss on the SAME VAL labels/pairs
  computed with the same loss. Export full policy directory preserving schema/modelHash: warm-start head export via
  `phase_model.export_from_arrays(..., decision_type="STANDARD_ACTION", model_hash_value="cb4435f2c565373b")` with
  parent architecture and frozen mean/std; only `STANDARD_ACTION/{model.json,weights.bin,reference.json}` change;
  copy all other 13 head directories byte-identically (assert tree hashes equal); assert modelHash
  `cb4435f2c565373b`, schemaHash `0d05f00f83333ee9`, obsSize 1282, candFeatures 20, hidden [256,128], clip 5.0,
  weightsCount 369157 preserved; target weights hash distinct from parent; export forward equivalence vs
  torch/reference on reference rows (`max abs diff <=1e-4`); write truthful `MODEL_INFO.json` preserving
  `prev=C:/ares/runs/zero_cycle8/policy` (9 laps) with `fine_tuned_from`, trainer `train_adv_policy`, objective
  continuous binary STOP-vs-deployed-ACT logistic, type `STANDARD_ACTION`, data labels path, tau/clip_t, split
  manifest, epoch/history, parent/candidate val loss; omit stale `ce_metrics.json`; write `adv_metrics.json` +
  `DONE`; include policy target `weightsSha256`/tree hashes and split manifest for screen verification.
- Tests with synthetic tiny parent model dir + labels: shared split/hash/manifest; continuous loss target
  sigmoid/clipping at tau2/clip3 and formula exact; padded candidates masked/no effect on loss; reject target index
  outside count; only STANDARD_ACTION head trained; frozen mean/std; 13 non-target heads byte-identical; prev chain
  9 preserved; truthful MODEL_INFO/adv_metrics; modelHash/schemaHash/obs/cand/hidden/clip/weightsCount preserved;
  only target weight files/reference changed; `export_from_arrays` decision_type/model_hash_value contract; forward
  equivalence; deterministic seed; `--out` refusal sentinel; malformed/nonfinite/empty train/labels loud; `--tau
  !=2.0`/`--clip-t !=3.0` refusal; parent STOP on TEST -> VOID no output; late export failure leaves `--out` absent
  (staging cleaned); no partial output on any failure.

#### 3.2f Held-out screen `ml/adv_label_screen.py` + `ml/tests/test_adv_label_screen.py`

- CLI:
```
py -3 ml/adv_label_screen.py --labels C:/ares/tmp/coplan22/advlabel_full.json --parent-policy C:/ares/bundles/zero_world/models/policy --candidate-policy C:/ares/runs/zero_world_advstop/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advs_screen.json --bootstrap 4000 --seed 41102
```
C:-only canonical out, refuse existing preserving sentinel; load `STANDARD_ACTION` heads via
`phase_model.load_exported`/`numpy_forward` and assert meta decisionType/obsSize1282/candFeatures20/hidden[256,128]/
clip5.0/weightsCount369157/modelHash `cb4435f2c565373b`/schemaHash `0d05f00f83333ee9`; read `adv_metrics.json` and
verify split manifest SHA256/sets and **verify/recompute val losses** with `numpy_forward` on the VAL split/labels
using the same continuous loss (real `count` candidates only, masked padding), checking metrics hashes/tree hashes
against loaded policy dirs; use recomputed parent/candidate val losses for the gate (and reject/ VOID on stale/
mismatched metrics); recompute split/manifest via common and compare else VOID.
- Predict STOP iff first-max argmax over the real `count` candidates (strict `>`, matching
  `NeuralPolicy.pick`/Java tie-break) is `stopIndex`; report actual first-max STOP rate, precision, expected gain;
  TEST states >=120 else VOID; parent predicted STOP count must be **0** on TEST (else VOID; recorded as
  Java/Python consistency check on filtered rows, not independent no-op proof of the parity fix); candidate
  stop_rate = n_pred_STOP/n_test; precision = mean delta_i over predicted-STOP TEST states; expected gain per TEST
  state = mean over TEST states of `1{pred STOP}*delta_i`; candidate/parent val losses recomputed.
- Two-level bootstrap B=4000 seed 41102 (resample TEST states; within each state resample its K=16 paired world
  differences; percentile [2.5,97.5] linear); zero-predicted-STOP resamples excluded/counted for precision,
  expected gain uses all B; record exact numerators/denominators/valid resamples, test noise/saturation/MDE/power.
- **Pre-registered GO iff ALL else NO_GO exit 3 / VOID exit1:** TEST states >=120; parent STOP count ==0;
  candidate stop_rate in [0.02,0.50]; n_pred_STOP >=10; valid_precision_resamples >=3800 of 4000; predicted-STOP
  precision >= +3.0 points with two-level bootstrap 95 % CI low >0; expected gain per TEST state >= +0.5 points
  with two-level bootstrap 95 % CI low >0; candidate val loss < parent val loss (recomputed same continuous
  loss/VAL labels). NO_GO only for quality bars; malformed/manifest/metrics mismatch/parent-STOP/test-floor ->
  VOID exit1. No bundle/gate/cell before screen GO. On NO_GO archive labels/logs/metrics; keep
  `C:/ares/runs/zero_world_advstop/policy` as model run output (never deleted); hand to §6.
- Tests: known synthetic logits/deltas truth table GO/NO_GO/VOID; parent STOP nonzero -> VOID; manifest mismatch ->
  VOID; stale/wrong metrics hash or mismatched val loss -> VOID; recomputed val loss gate works independently of
  metrics; stop_rate/n_stop/precision/expected-gain formulas; two-level bootstrap determinism/percentile/zero-stop
  resample handling/valid counts; malformed/nonfinite errors; first-max tie-break strict >; masking padding; `--out`
  refusal; C:-only guard; no Assumptions skip.

**Pre-use Python test gate before Stage 3/4 (all pass, no Assumptions skip):**
`py -3 ml/tests/test_adv_label_common.py`, `test_parent_stop_preflight.py`, `test_adv_label_collect.py`,
`test_adv_label_probe.py`, `test_train_adv_policy.py`, `test_adv_label_screen.py`, plus existing
`test_stop_label_common.py`, `test_stop_label_collect.py`, `test_stop_label_probe.py`, `test_train_stop_policy.py`,
`test_stop_label_screen.py`, `test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`,
`test_policy_prev_guard.py`, `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`, `test_distill.py`; Java
compile/tests above exit 0.

### 3.3 Stage 2 - parent prevalence already measured, smoke + mini early-stop + locked 240-state pilot/filter (2:00-3:15 expected; full only if elapsed<=3:15)

Run sequentially on C:, no cell/training/generation concurrently; archive logs/JSON under
`C:/ares/tmp/coplan22/`; assert `<out>.json`, `<out>.log`, `<out>.log.meta.json` absent immediately before every
writer. **Before Stage 2 smoke**, run the Stage-1 `parent_stop_preflight.py` measurement (expected 3-5 min,
time-box 5 min) and apply §1.3 decision tree (`baseline_mode`, tolerance); if it fails/timeouts -> no pilot.

1. **6-position smoke** (seed0 4100000, worlds=2, threads=4; out/log/meta absent; <=10 min):
```
py -3 ml/adv_label_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_smoke.json --positions 6 --worlds 2 --threads 4 --min-turn 1 --max-turn 20 --seed0 4100000 --seed 41100
```
Save `advlabel_smoke.log`; require exit0, rows>=5 (record exact), log checks pass all 16 `[CONFIG]` lines exact
(allow only `ares.haltOnOutOfMemory=true` extra), no generator/unexpected keys, `[SEARCH] one-ply on`,
`[POLICY] models=14`, exact models path, `--mode relabel`, `[ADV-LABEL] type=STANDARD_ACTION` with
`rows==len`, `requested=6`, `missingAfterChoiceErrors=0`, `invalidChoiceErrors=0`, `forceUseFailures=0`,
`rejectedDeployedStopEvents/Positions` consistent and tolerance check pass (`r_rej <= tol`; record zero/nonzero);
common validator checks every row schema (obs1282 finite, menuFeatures count×20 finite, menuIds contains exactly
one id0, stopIndex==id0 index, deployedChosen non-STOP0, turn1..20, seat in{0,1}, unique keys, arrays/worldSeeds
length2 finite), STOP/ACT arrays differ at least once across rows. Any failure => VOID implementation fix/rerun
identical config, not a scientific null; archive smoke.
2. **Cheap mini-probe (prevalence/early-stop control before the 46-min pilot; separate seed namespace, no locked
bar tuning; time-box 8 min).** 48 positions, K=4, 14 threads, seed0 4130000, seed 41301 (disjoint from smoke
4100000, pilot 4110000, full 4120000), out/log/meta absent:
```
py -3 ml/adv_label_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_mini.json --positions 48 --worlds 4 --threads 14 --min-turn 1 --max-turn 20 --seed0 4130000 --seed 41301
```
then:
```
py -3 ml/adv_label_probe.py --stage mini --rows C:/ares/tmp/coplan22/advlabel_mini.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_mini_stats.json --bootstrap 4000 --seed 41301
```
Require exit0 PASS_MINI (rows>=24, K=4, valid schema/liveness), log/config/tolerance checks, and record mean/CI
delta, positive-stop share (`delta>+2`), saturation share, t/p diagnostics, deployed action-kind/STOP distribution,
preflight per-type parent-stop counters. **Pre-registered continue/stop rule (does not change locked bars):** stop
early and hand to §6 (record `MINI_STOP`, not a locked-pilot FILTER_REJECT) if mini liveness fails? (liveness fail
is VOID/ops, not scientific stop) or if `delta_mean_ci_high < -5.0` OR `positive_stop_share_delta_gt_2 < 0.05`
(fraction of mini states with delta>+2); otherwise continue to the locked pilot. If mini is killed at the time-box
or output missing, record ops finding, no partial analysis, hand to next signed step; no pilot on incomplete mini.
3. **Locked pilot** (only after smoke + mini pass and parentstop preflight done; **240 positions, K=16, 14
threads, seed0 4110000, seed 41101**; expected ~46 min, hard time-box 75 min; out/log/meta absent):
```
py -3 ml/adv_label_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_pilot.json --positions 240 --worlds 16 --threads 14 --min-turn 1 --max-turn 20 --seed0 4110000 --seed 41101
```
Require exit0, JSON rows>=200 valid (else VOID/ops; if killed at time-box output absent -> record ops finding, no
scientific reject, no partial analysis); log config/halt/no-generator checks + `[ADV-LABEL]` fields + tolerance
pass; record actual rows/elapsed/rejected counters. Locked bars/K=16/seeds/turn range/tau2/clip3/splits unchanged.
4. **Pilot filter**:
```
py -3 ml/adv_label_probe.py --stage pilot --rows C:/ares/tmp/coplan22/advlabel_pilot.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_pilot_stats.json --bootstrap 4000 --seed 41101
```
Save probe log; inspect JSON: all structure/liveness true, rows>=200, both seats present, early/late turn bands
>=50 each, arrays differ>=10%, K=16 constant (`selected_worlds_K16`), split-half sign agreement>=0.60,
positive-stop share>=0.20, exit0. Record paired-diff world sd, SE(delta) median/IQR, split-half
r/Spearman-Brown, MDE at 160 TEST states, saturation share (`|delta|>6`), mean/sd t/p, deployed action-kind/STOP
distribution, preflight policy-stop counters; keep bars unchanged. **VOID (exit1)** = format/liveness/integrity/
refusal/tolerance/config (fix/rerun identical config; no full/train); **FILTER_REJECT/NO_GO (exit3)** = either
quality bar failed (record exact criterion, archive JSON/log, no full labels/training/bundle/cell, hand to §6). On
GO proceed Stage 3 only if elapsed<=3:15 from plan_start (else record pilot GO and hand full collection to next
signed step). Do not change bars, type, worlds, tau, turn range, seed0 or opponent after pilot data; no post-hoc
strata.

### 3.4 Stage 3 - full labels, STANDARD_ACTION head fine-tune, held-out screen (3:15-6:45; only after pilot GO and elapsed<=3:15)

1. **Full label collection** (`C:/ares/tmp/coplan22/advlabel_full.json`, seed0 4120000, seed 41102; same
bundle/type/force0/worlds16/turns/preflight; positions **800**; time-box 180 min; expected ~2.5-3 h; out/log/meta
absent):
```
py -3 ml/adv_label_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_full.json --positions 800 --worlds 16 --threads 14 --min-turn 1 --max-turn 20 --seed0 4120000 --seed 41102
```
Require exit0, JSON rows>=640 valid, collector log 16 config/halt/no-generator checks + exact `[ADV-LABEL]` fields
+ tolerance pass, record rows/elapsed/rejected counters (else VOID/ops; fix/rerun identical config if time allows;
no partial training). Assert recorded positionKey sets of mini, pilot and full are pairwise disjoint (read-only
compare; overlap -> VOID no train). Run stats-only:
```
py -3 ml/adv_label_probe.py --stage full --rows C:/ares/tmp/coplan22/advlabel_full.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advlabel_full_stats.json --bootstrap 4000 --seed 41102 --stats-only
```
require exit0 PASS_STATS: rows>=640, unique positionKeys, both seats present, early/late>=50, arrays differ>=10%,
K16 finite/valid; record label distributions, saturation diagnostics, action-kind/STOP distribution and preflight
counters (no quality gate here; TEST screen below is quality gate).
2. **Train STANDARD_ACTION head** (only after full+stats PASS; TEST never used in training/selection; staging
ensures no partial out):
```
py -3 ml/train_adv_policy.py --labels C:/ares/tmp/coplan22/advlabel_full.json --parent C:/ares/bundles/zero_world/models/policy --out C:/ares/runs/zero_world_advstop/policy --seed 1 --epochs 6 --lr 1e-4 --weight-decay 1e-2 --batch 64 --tau 2.0 --clip-t 3.0
```
Require exit0, best val loss finite/history recorded, parent val loss computed same loss/val pairs, split manifest
recorded, target weights distinct, other 13 heads byte-identical, prev chain9 preserved, modelHash/schemaHash/
obs/cand/hidden/clip/weightsCount preserved, MODEL_INFO truthful, no stale ce_metrics.json, export forward
equivalence <=1e-4, `adv_metrics.json`+`DONE`, staging moved into `--out` only on success (`--out` absent before
run and on any failure/VOID); malformed labels/parent STOP on TEST/export failure => VOID exit1 fix/rerun, never
partial bundle. Trainer does not refuse on a quality criterion other than integrity; the held-out screen gates
quality.
3. **Held-out TEST screen** (recomputes val losses/hashes; no trust in stale metrics):
```
py -3 ml/adv_label_screen.py --labels C:/ares/tmp/coplan22/advlabel_full.json --parent-policy C:/ares/bundles/zero_world/models/policy --candidate-policy C:/ares/runs/zero_world_advstop/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan22/advs_screen.json --bootstrap 4000 --seed 41102
```
Save log; require exit0 GO with all pre-registered checks true; report exact checks, TEST states, parent/candidate
stop counts/rates, actual first-max argmax STOP rate, precision/expected-gain point + two-level CI, valid
resamples, recomputed/recorded val losses, MDE/power, saturation diagnostics, manifest SHA256, baseline_mode. **GO**
-> Stage 4. **NO_GO exit3** -> archive labels/logs/metrics; no candidate bundle/gate/cell; keep run output
`C:/ares/runs/zero_world_advstop/policy` as experiment evidence (models never deleted); hand to §6. **VOID exit1**
-> fix/rerun identical config, not a scientific null.

### 3.5 Stage 4 - candidate bundle, gate, locked one-brick STANDARD_ACTION policy cell, confirm/anchors (6:45-8:15; only after TEST screen GO)

1. **Engine/build truthfulness and bundle `C:/ares/bundles/zero_world_advstop`** (assert absent; copy
   `zero_world`; **keep `C:/ares/bundles/zero_world/RUN.json` untouched**; replace ONLY `models/policy` with
   exported policy dir from `C:/ares/runs/zero_world_advstop/policy`; update all four model-path flags to own new
   bundle paths (`ares.agent.models`, `ares.agent.valueModel`, `ares.agent.valueModel.phase`,
   `ares.agent.valueModel.mulligan`); `built_from.policy` -> `C:/ares/runs/zero_world_advstop/policy`; preserve
   `built_from.value`/phase/mulligan, `flags_from`; do not falsify `commit`). **Engine record:** after the Java
   fix, commit it on a working branch if feasible (never push `main`), otherwise record truthfully in the
   candidate `RUN.json` and gate/cell logs: `engine_base_commit` (`git rev-parse HEAD` before the fix),
   `engine_diff_sha256` (SHA256 over the fixed source diff and/or built class files/classpath), and
   `engine_build_tag`/timestamp; record the exact classpath hash used by gate/cell. Do not claim the old
   `zero_world` commit hash includes the uncommitted fix. Gate, cell and both cell arms must run the **same
   compiled classes** (same classpath/build hash); record that hash in gate/cell logs. Assert: new RUN has
   **exact 16-key flags** and no generator-only keys; non-model flags equal `zero_world` excluding exactly the four
   model-path keys; value/phase/mulligan tree hashes equal `zero_world`; policy dir differs only in
   `STANDARD_ACTION` head (`model.json`/`weights.bin`/`reference.json`) plus `MODEL_INFO.json`/
   `adv_metrics.json`/`DONE`, other 13 head dirs byte-identical; policy `MODEL_INFO.json` prev chain preserved
   (9 laps); `STANDARD_ACTION` weights hash distinct, modelHash `cb4435f2c565373b`/schemaHash
   `0d05f00f83333ee9` preserved, obsSize 1282/candFeatures 20/hidden [256,128]/clip5.0/weightsCount369157; policies
   stop count on TEST matches screen; record `baseline_mode` from preflight (if nonzero branch, historical
   baselines are pre-fix stale and anchors are re-run under fixed build); refuse existing bundle; C:-only. Verify
   the generic `OnePlySearch.search` fix and `blueReturnedIndex` diagnostic change are in the compiled classes and
   that parent-on-TEST consistency check was 0; no extra bundle flags.
2. **Gate (no `--gate-off`, no `--extra-mask`)**:
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_advstop --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models
```
Save `brick_gate_advstop.log`; require exit0 COMPARABLE; shape rows three distinct value corpora (`world_c8`,
`cycle8`, `cycle7`), volumes >=18k, own-rows R2>0, phase/mulligan unchanged, policy 14 heads/laps 9, lineage
cycle 9; record diagnostics and engine build/classpath hash. Non-mask/gate refusal stops (no cell); never alter
weights/metrics, never `--gate-off`; verify flags preserve `rankThis`/no `policyChoice`/`fullTypes`/`stopMargin`/
`mustBuild` on STANDARD_ACTION and exact 16 keys; 13 non-target head dirs byte-identical.
3. **Locked 4 000-game pooled one-brick policy swap cell** (assert out absent; one cell at a time; no
generation/training; ~30 min; `--members` are `<bundle>/models`; same compiled classes):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_advstop:zero_world --swap --games 2000 --concurrency 12 --seed 41103 --members zero_world_advstop=C:/ares/bundles/zero_world_advstop/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan22/advs_cell
```
Save `advs_cell.log`; require both owner gates `comparable on served_net1282`, `[LEAGUE] net counts [3,3]`,
`failedGames=0` both directions, swap guard pooled printed with direction gap<=5, both bundles non-model flags
equal, no `--gate-off`, same engine build/classpath hash recorded. Missing/failed/crashed/zero-game/log error =
VOID fix/rerun identical; never NULL.
   - **Exact pre-registered verdict boundaries (no unspecified corner):** PASS = pooled **>=52.0 %** AND 95 % CI
     low **>50.0 %**. NULL = pooled **<51.5 %**. **Band/repeat** = either `51.5 <= pooled < 52.0`, OR pooled
     `>=52.0` with 95 % CI low `<=50.0` (point clears bar but interval does not). In band/repeat, run fresh seed
     **41104** identical command/out `advs_cell2` (4 000 pooled); adopt only if **combined 8 000 pooled >=52.0 %
     and combined 8 000 95 % CI low >50.0 %** (league's pooled CI, both seeds recorded; direction gap<=5; 0 failed),
     else NULL. Band/repeat failing combined criterion closes this candidate policy-head variant.
   - **On PASS:** fresh-seed confirm **41110** (`advs_confirm`, same command, `--seed 41110`, 2 000/dir = 4 000
     pooled) must also reach pooled >=52.0 % and 95 % CI low >50.0 %:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_advstop:zero_world --swap --games 2000 --concurrency 12 --seed 41110 --members zero_world_advstop=C:/ares/bundles/zero_world_advstop/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan22/advs_confirm
```
     then fixed-ruler anchors (no deploy/push/main/served edit; if `baseline_mode=shared_parity_baseline_change`,
     historical baselines are pre-fix stale, so report fixed-build anchors and do not compare to stale 58.6/43.24):
     * NETWORK 4k seed **18101** (nominal fixed-ruler baseline 58.6 [57.1,60.1] L762 only under zero-branch
       consistency; re-run under fixed build if nonzero branch):
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_advstop --games 4000 --seed 18101 --out C:/ares/tmp/coplan22/net_advstop.json
```
       (capture stdout to `net_advstop.log`).
     * Champion-brick anchor 4 000 games per direction, seed **0** (nominal 43.24 [42.16,44.33] L765 only under
       zero-branch consistency; re-run under fixed build if nonzero branch), forward candidate strict no
       `--gate-off`, reverse ruler-side `--gate-off` declared only as L765 requires:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_advstop:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --members zero_world_advstop=C:/ares/bundles/zero_world_advstop/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan22/champ_advstop_fwd
py -3 ml/league_run.py --axis bundle --pairs champion_nosell_l5:zero_world_advstop --games 4000 --concurrency 12 --seed 0 --gate-off --members champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models,zero_world_advstop=C:/ares/bundles/zero_world_advstop/models --out C:/ares/tmp/coplan22/champ_advstop_rev
```
       Record 0 failed, forward/reverse/pooled/gap, engine build/classpath hash.

## 4. Stage table, clock, disk/retention, no-silent-no-op table, what NOT to do

**Clock:** declared box **8 h total for Stages 0-4 plus post-PASS confirm+anchors**; clock origin
`C:/ares/tmp/coplan22/plan_start.txt`. Nominal: Stage 0 0:00-0:15; Stage 1 0:15-2:00 (stop-id fix + parentstop
mode + pilot harness + Python tools/tests; expected ~1:45, hard box 2:00); Stage 2 2:00-3:15 (parentstop run
3-5 min, smoke <=10 min, mini 48xK4 <=8 min, locked 240xK16 pilot expected ~46 min / time-box 75 min; expected
finish ~2:55; **start full only if pilot GO and elapsed<=3:15**, if pilot GO lands after 3:15 record GO and hand
full collection to next signed step); Stage 3 3:15-6:45 (full time-box 180 min, train/screen ~30 min); Stage 4
bundle/gate/cell 6:45-7:30; confirm+anchors if PASS 7:30-8:15 (do not start a cell without ~60 min left; if box
ends, record cell/confirm result and hand anchors to next signed step). One cell at a time, no generation/training
during a cell. If parentstop fails, mini stops early, pilot NO_GO or TEST screen NO_GO: stop, archive, no
full/bundle/gate/cell, hand to §6.

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.3 GiB); targets absent before each later writer incl. `.log.meta.json` sidecars; zero_world RUN exact 16-key flags/model hashes vs coplan20 preflight; policy 14 heads; BUILD_CARD meta 1282/269/[256,128]/432901/schema 6c7f954ec4d05e94/modelHash 2773f40e76a04475; STANDARD_ACTION meta 1282/20/[256,128]/369157/schema 0d05f00f83333ee9/modelHash cb4435f2c565373b; cycle8 rows recorded only as bug evidence (0 STOP0 count>=2 is tautological); packs/names read-only; baselines 58.6/43.24; no JVM; plan_start | existing Python suites pass; `mvn -s .mvn/settings.xml -q -DskipTests compile` exit0; assertions fail loud |
| 1 Java+Python instruments + parentstop mode | 0:15-2:00 | `OnePlySearch.search` generic `stopId` comparison + `blueReturnedIndex` stopId diagnostic; new `ParentStopPrevalence`/`--mode parentstop` (five stop-bearing types per-type parent/deployed STOP counts, histograms); `RelabelGreedy`/`SelfPlayMain` STANDARD_ACTION support with explicit targetStopId (no `forceId>0` sentinels), forceId0, width20, deployed STOP reject/counters/log `[ADV-LABEL]`; `ml/adv_label_common.py`, `parent_stop_preflight.py`, `adv_label_collect.py`, `adv_label_probe.py` (pilot/full/mini), `train_adv_policy.py`, `adv_label_screen.py`; tests parentstop/common/collect/probe/train/screen + Java additions; no overwrite/C:-only guards incl. meta sidecar | `mvn compile` + targeted suite including `StandardActionStopGateTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`, existing tests exit0; Python new + existing suites pass; no model/layout/pom/system.properties change; no player/search semantics change beyond generic stopId correction + diagnostic |
| 1b parent STOP0 prevalence preflight | within Stage1 end (<=5 min) | `py -3 ml/parent_stop_preflight.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan22/parentstop_preflight.json --games 500 --threads 14 --seed 42000`; refuses out/log/meta; exact 16 flags allow haltOnOutOfMemory=true; JSON+`[PARENT-STOP]` per-type counts | exit0 with counts; eligibleMenus>=200 (extend to 1000 games if needed within 5min); compute p_hat, zero-branch upper bound, baseline_mode, tolerance `tol=0.01 if p_hat==0 else min(0.10,max(0.02,2*p_hat))`; nonzero branch declares shared baseline change/stale historical numbers; failure/timeout => ops/VOID no pilot |
| 2 smoke+mini+pilot filter | 2:00-3:15 expected | smoke 6 positions seed0 4100000 K2 4 threads out/log/meta absent time-box 10 min; mini 48 positions K4 seed0 4130000 seed41301 14 threads out/log/meta absent time-box 8 min; pilot 240 positions seed0 4110000 seed41101 K16 14 threads out/log/meta absent time-box 75 min; probe stages mini/pilot; preflight JSON passed to collector/probe; archive logs/JSON | collector checks exact 16 config allow haltOnOutOfMemory=true/no generator keys/one-ply/models14 exact path/relabel mode/`[ADV-LABEL]` exact fields rows==len/requested/missing=invalid=force=0/tolerance pass/JSON schema; smoke rows>=5 arrays differ; mini PASS_MINI rows>=24 K4 and pre-registered continue/stop (`delta_mean_ci_high<-5.0` or positive-share<0.05 -> MINI_STOP handoff, no locked pilot); pilot rows>=200 K16, liveness unique keys/both seats/early<=8>=50/late>=9>=50/arrays differ>=10%, probe K16 key `selected_worlds_K16`, quality split-half sign agreement>=0.60, positive-stop share>=0.20; reports saturation/`t`/`p`/action-kind/STOP/preflight per-type counters; VOID exit1 integrity/liveness/format/tolerance, FILTER_REJECT exit3 only pilot quality bars; stats-only PASS_STATS 0/VOID 1; mini PASS_MINI0/VOID1 no quality reject |
| 3 full labels/train/screen | 3:15-6:45 (only after pilot GO & elapsed<=3:15) | 800-position full seed0 4120000 seed41102 K16 14 threads out/log/meta absent, time-box 180 min; stats-only full; mini/pilot/full key sets pairwise disjoint; train STANDARD_ACTION head (`train_adv_policy.py`, parent zero_world policy, seed1 lr1e-4 wd1e-2 batch64 epochs<=6, tau2.0 clip3.0, masked real-count candidates, best val loss only, parent val same loss, frozen mean/std, CPU deterministic, staging out absent on any failure); `adv_label_screen.py` recomputes val losses/hashes + TEST two-level bootstrap | full exit0 rows>=640, config/halt/no-generator checks, exact `[ADV-LABEL]` fields + tolerance pass; stats-only PASS_STATS (rows>=640, unique keys, both seats, early/late>=50, arrays differ>=10%, K16 finite, saturation/t-p/action-kind reported); malformed/export failure VOID exit1; target hash distinct, 13 non-target heads byte-identical, prev chain9 preserved, modelHash/schemaHash/obs/cand/hidden/clip/weightsCount preserved, MODEL_INFO truthful, no stale ce_metrics, adv_metrics tactical hashes+manifest, DONE; screen GO: TEST>=120, parent STOP==0 else VOID (consistency only), stop_rate [0.02,0.50], n_stop>=10, valid_precision_resamples>=3800, precision>=+3.0 CI low>0, expected gain>=+0.5 CI low>0 (two-level B4000 seed41102), recomputed candidate val loss<parent val loss; no bundle/gate/cell before GO |
| 4 bundle/gate/cell/confirm/anchors | 6:45-8:15 if PASS | bundle `zero_world_advstop` copy zero_world (zero_world RUN untouched) + policy run export, four model-path flags, built_from.policy, engine_base_commit/engine_diff_sha256/engine_build_tag truthful, exact 16-key flags no generator keys; gate `brick_gate ... served_net1282 --lineage-cycle 9 --champion 2026-12-12_ach1282/models`; cell `league_run --axis bundle --pairs zero_world_advstop:zero_world --swap --games 2000 --concurrency 12 --seed 41103 --members ... --out coplan22/advs_cell` with same compiled classes/classpath hash; PASS -> confirm seed41110 exact out `advs_confirm`; anchors NETWORK 4k seed18101 + champion seed0 4k/dir (reverse gate-off ruler-side only; rerun fixed-build and no stale compare if shared-baseline branch) | bundle flags equal zero_world excluding four model-path keys/no generator keys, other model hashes equal, 13 policy heads byte-identical, prev chain9, STANDARD_ACTION hash distinct, modelHash/schemaHash preserved; same classpath/build hash in gate/cell logs; gate exit0 COMPARABLE shape rows; cell 0 failed, net [3,3], both gates comparable, swap gap<=5, no gate-off candidate; PASS>=52.0 & CI low>50.0; NULL<51.5; band = (51.5<=pooled<52.0) or (pooled>=52.0 & CI low<=50.0) -> seed41104 combined 8k>=52.0 & combined CI low>50.0 else NULL; confirm 41110 4k pooled PASS same rule; anchors exact commands/seeds/build hash; no deploy/push |

**Disk/retention.** No raw corpus, no pack, no merge/temp mix; label JSONs are larger than 5 MB (round-21
240-row BUILD_CARD pilot was 2.62 MB at width 269; 1 040 new rows with width-20 features and 1282 obs are expected
roughly **~10-15 MB total** — record actual bytes) plus logs and tiny parentstop JSON/meta sidecars; one run
output `C:/ares/runs/zero_world_advstop/policy` (<50 MB; staging sibling cleaned on failure), bundle copy
(<50 MB). C: free ~187.3 GiB virtually unchanged (keep >180 GiB); no deletion of models/bundles/packs; labels/
logs/JSONs/meta kept under `C:/ares/tmp/coplan22/` as evidence (small, not packs); no D: writes (names file
read-only from D:); no `system.properties`/pom edits. If a space refusal occurs: run `ml/disk_audit.py` first; never
shrink the experiment; never delete models/bundles/live packs.

**No-silent-no-op table.** `OnePlySearch.search` uses type-specific `stopId` in the `rankThis` STOP branch;
`blueReturnedIndex` uses `stopId`; tests pin STANDARD_ACTION STOP0 vs non-STOP bestCard/count1/junkGate and every
other DecisionType unchanged (stopId65535, id0 not stop). `ParentStopPrevalence`/`--mode parentstop` validates args,
counts only real non-search-busy decisions, computes parent argmax via temperature0 strict-argmax, per-type stopId
mapping, afterChoice exactly once, per-type JSON + `[PARENT-STOP]` log; launcher exact 16 flags
(haltOnOutOfMemory=true only extra allowed), no generator keys, C:-only/refuse out/log/meta. Pilot Java CLI flags
validated loudly; no `forceId>0` sentinel anywhere: explicit targetStopId per supported label type, require
`forceId==targetStopId`, explicit `--forceId` presence in SelfPlayMain, reject legacy `--forcePhase>0` conflicts,
unconditional contains/unique check (missing/duplicate STOP throws), non-STOP deployed explicit, missing/
invalid afterChoice/Force.uses!=1 loud/counted, labeled paired branch by labelType never legacy unforced-greedy,
legacy Row fields defined/validated, exact `[ADV-LABEL]` counters. Collector/probe/trainer/screen/launcher require
canonical C: paths, refuse existing outputs/log/meta sentinels, write meta/output only after checks (trainer stages
and removes partial on any failure), allow only legitimate haltOnOutOfMemory extra config, require STANDARD_ACTION
in search.types, exact log lines/fields, tolerance check per preflight baseline_mode. Shared helper validates every
row/target/saturation/split/manifest/bootstrap; probe uses K16 constant/key for pilot/full (K4 mini separate, no
old K8 constants), VOID/FILTER/GO/PASS_STATS mapping exact, stats-only no torch/quality reject. STOP arm forced id0,
ACT arm forced deployed non-STOP, both `Force.uses==1`, same snapshot/worldSeed/equivalent hook, rejected deployed
STOP counted/tolerated never ACT. Parent STOP0 preflight branches explicit; screen/trainer parent-TEST-0 are
recorded consistency checks, not parity-no-op proofs. Trainer masks padding/real candidates, best val loss only,
parent val same loss, records metrics/tree hashes; screen recomputes val losses/hashes and uses actual first-max
argmax rates; export preserves modelHash/schemaHash/obs/cand/hidden/clip/weightsCount/frozen mean/std/prev chain9,
13 non-target heads byte-identical, target weights distinct, MODEL_INFO truthful, no stale ce_metrics, forward
equivalence <=1e-4; bundle/gate/cell/confirm/anchor checks, engine build/classpath hash, exact 16 flags.

**What NOT to do.** No raw random forced-STOP imitation or binary-threshold-only rescue; no unforced greedy ACT
arm; no 18k corpus / pack / merge / value member in this plan; no changing bars, type, worlds count, tau/clip,
turn range, seed0, mini rule or opponent after seeing mini/pilot/full/screen data; mini data never tunes locked
bars; no post-hoc stratum selection (seat/turn/feature/action-kind strata diagnostics only); no opponent/data
shopping after MINI_STOP/NO_GO/NULL; no using TEST states for epoch/split selection; no fitting/validating on same
states; no copying split/label/manifest/bootstrap code between scripts (import `adv_label_common.py`); no
`--gate-off` on candidate cell, no `--extra-mask`, no `--overwrite`; no champion/NETWORK games/models/data/teacher/
corpus (fixed rulers only after PASS); no external opponent corpus; no hand-written rules deployed (consumer is a
fine-tuned existing policy head; labels from paired self-play counterfactuals; generic stop-id comparison is
correctness, not a hand rule); no edits to `zero_world`/served/`main`; no deleting models/bundles/live packs; no
D: writes; no multiple cells at once; no generation during a cell; no ledger edits by co-planner; no deploy or
push; no closure as endpoint.

## 5. What a PASS licenses, attribution, and what NO_GO/NULL closes (METHOD 12)

- **PASS** (prevalence preflight done + screen GO + cell PASS + fresh confirm 41110 4k pooled PASS; anchors
  recorded under fixed build): a STANDARD_ACTION policy-head fine-tune (other 13 heads byte-identical) trained on
  continuous paired STOP/ACT quality labels identifies standard-action states where taking STOP beats the deployed
  V-best non-stop action, and under the generic stop-id parity correction gives a stronger one-brick
  `zero_world_advstop` player. Candidate bundle frozen as evidence, not deployed/pushed/served. Keep labels
  JSON/metrics/policy run/preflight artifacts as provenance; no model/bundle deletion. **Attribution caveat:**
  labels are one-step counterfactual margins under the current `zero_world` continuation in K=16 determinized
  shared worlds with ACT forced to the deployed/V-best non-stop standard action; the generic `rankThis` stopId
  comparison and diagnostic `blueReturnedIndex` change are shared by both cell arms under the same compiled
  classes, and the parent-on-TEST/preflight checks record whether the parity fix is baseline-neutral
  (`preflight_zero_consistency`) or a declared shared baseline change (`shared_parity_baseline_change`; historical
  baselines stale, anchors re-run). A PASS attributes the play difference to the STANDARD_ACTION policy head's
  quality gate relative to the parent under the corrected shared build, not to a hand rule, card ordering,
  value/corpus, global equilibrium, calibrated magnitude outside (-6,+6), or every standard-action choice.
  Self-play only (no external/teacher data).
- **MINI_STOP (early pre-registered mini rule):** 48-position K=4 mini probe (separate seed namespace, no tuning
  of locked bars) showed extreme negative direction or sparse positive-stop signal (`delta_mean_ci_high < -5.0`
  or positive-stop share `< 0.05`); record it as a measured design/cost stop about this target/pilot design on the
  mini sample, archive mini labels/JSON/log, run no locked 240 pilot/full/train/cell; hand to §6 with named next
  attempts (larger-K BUILD_CARD rescue, blue-action paired pilot, search parity, etc.). Not a closure of the
  standard-action question or of quality labels generally; a fresh plan is required to revisit with new mechanism,
  never post-hoc tuning.
- **NO_GO at Stage 2 pilot (exit 3)** closes **this STANDARD_ACTION paired STOP/ACT continuous-target label design
  at the locked pilot** (K=16 worlds, 240 positions seed0 4110000, turn1-20, bars/splits as pre-registered) — not
  the standard-action stop question across other state distributions/continuations, not larger K, other live
  decision types, or quality labels in general. VOID exit1 (integrity/liveness/format/tolerance/rejected STOP
  above tol) is fix/rerun identical config, not a scientific reject. Archive JSON/log; no full labels/training/
  bundle/cell; hand to §6. Do not relabel a later sub-stratum as the same attempt without a fresh signed plan.
- **NO_GO at Stage 3 train/test screen (exit 3)** closes **this continuous loss/tau2/clip3/60-20-20 split-based
  STANDARD_ACTION policy-head fine-tune recipe** (seed1 lr1e-4 wd1e-2 epochs<=6, bars as pre-registered). No
  bundle/gate/cell; keep runs/labels as experiment evidence. A different loss/threshold/trainer/K (e.g., STOP
  margin over max non-STOP or listwise STOP-vs-pool) or a value consumer is a fresh signed plan, not post-hoc
  tuning.
- **NULL (<51.5), band/repeat fail after combined 8k, or confirm fail** closes **this candidate policy-head variant**
  (`zero_world_advstop`, labels seed0 4120000, fine-tune seed1) on `zero_world` under the shared corrected build;
  no post-NULL retuning, no new corpus/bundle/cell; archive logs/JSONs; keep labels/run/bundle frozen; hand to §6
  with a named next attempt. Never present closure as an endpoint.

## 6. RULE ZERO hand-over (ranked concrete next strength attempts; never "closed, therefore done")

1. **BUILD_CARD larger-K/continuous paired STOP/ACT rescue (fresh signed plan):** keep the round-21 live target
   but double/quadruple worlds (K=16/32) and replace the binary `delta>1.0` CE with the same continuous
   `/tau` soft-target loss; use round-21's measured noise to size the spend honestly (K=8 state sd 9.49, world-diff
   sd 18.64, SE 6.59; K=16 expected SE~4.66/reliability~0.47, K=32 SE~3.30/reliability~0.64 by the same algebra;
   recompute from observed K16 data; pilot 240xK16 ~46 min, full 800xK16 ~2.6 h or 800xK32 ~5.1 h). Only if a
   fresh pre-registered pilot meets reliability + positive-stop bars and the TEST screen clears precision/
   expected-gain bars; otherwise size a different target/mechanism.
2. **Paired quality labels for another live stop gate (`PERFORM_BLUE_ACTION`):** same forced STOP-vs-deployed-ACT
   shared-world protocol on blue menus where parent never STOPs count>=2; pilot first (reliability +
   positive-stop share) since legal blue activations may be mostly beneficial; if the stop tail is real, a
   one-head `PERFORM_BLUE_ACTION` policy swap cell; prior low.
3. **Search-parity/consistency Java cleanup (fresh signed Java plan; hygiene + possible strength):** fix the five
   inner rankers (`choosePayment` ~2049, `scoreBuildWith` ~2236, `rankBlueSlot` ~2270, `chooseCorporation` ~2362,
   `applyOfferedCorporation` ~3211) from plain `logit(me)` to `symmetricScore`/`valueAt`, remove duplicate
   `choosePayment` call (~1296-1303), decide/document `bestOfStop`/RANKING scale caveat; loud tests, 20-game
   preflight <=2.5x, one-seat 4k cell vs zero_world via `treatment_cell.py` (no gate-off). Behaviour-only
   (METHOD 1), no new data; prior low, but useful before any teacher/distillation using inner completions.
4. **Search-amplified LABEL teacher corpus (fresh signed plan; one amplifier as teacher, not deployed player):**
   choose one amplifier (`determinizeSamples=4` or pairs/playout combination), first a 1 000-game divergence/
   audit/liveness pilot plus a paired teacher-quality pre-screen (same shared-world fork on sampled states: teacher
   action vs deployed action, requiring held-out precision/expected-gain bars before any 18k); only on
   teacher-quality GO generate 18k, pack/audit, train policy CE and/or value member, gate/cell; prior low (all
   amplifiers null as deployed players; round-18 listwise NO_GO).
5. **Paired counterfactual value/action distillation on other live targets (PERFORM_BLUE_ACTION/PICK_PHASE/
   DISCARD/DRAFT or value critic) or STOP-margin/listwise future loss:** only after a cheap stability/gap-vs-noise
   pre-screen passes; old worlds noisy (L583/L615, K=10 agreement 39.6 %, world sd ~20-25 pts), phase-Q/horizon/
   leaf lines closed; high compute; scale labels only if a pilot shows reliable precision/gain like this plan's
   screen; prior low. A future STOP-gate loss could directly target STOP logit margin over max non-STOP logit or
   a listwise STOP-vs-pool soft target (addresses the binary-pair caveat above); separate signed plan, not
   post-hoc.
6. **Fresh own-play corpus `zero_world` vs `zero_world` (fresh signed plan only):** 1 000-game pilot ~5.5 min +
   locked `league_pilot_screen.py`; if PASS 18k ~1.5 h, raw ~27 GiB deleted by `pack_and_prune`, pack ~7 GiB,
   merge with cycle8, one value_1 member, 4k cell. Same distribution/recipe; own-play ladder closed +1.4,
   L792/L793 pre-screen rejects, cycle8 strongest value data; prior low; do not force.
7. **Coherent all-member true-mask regen / Stage 4b recurrence / architecture probe / explicit owner-constraint
   change:** four single-brick true-mask nulls (48.33/49.34/48.62/51.01, L787-790); history/sequence NO-GO
   (L771/L776); recurrence multi-day Java; coherent regen ~36k 3-4 h/40-50 GiB; champion/NETWORK teacher or new
   data/ruler constraint needs explicit owner sign and cost (L769 stands; ruler built L779 not a strength lever).
   Prior low; never present closure as endpoint. Optional hygiene for a future plan: parameterize/share
   `ml/stop_label_common.py` and `adv_label_common.py` primitives rather than maintaining near-duplicates (this
   plan keeps new single-source imports and tests both).

## The one number

**Unmeasured** — the parent `STANDARD_ACTION` STOP0-argmax prevalence on live `count>=2` menus. The old
"0 STOP0 chosen in 85 055 count>=2 rows" is mechanically forced by the line-2861 bug (branch compares to 65535, so
id 0 is never recognized) and is not evidence about the parent policy. This plan measures that prevalence directly
before any smoke/mini/pilot with a 500-game `ParentStopPrevalence` run (`ml/parent_stop_preflight.py`), reports
per-type parent/deployed STOP counters and histograms, applies a pre-registered zero/nonzero baseline and counted-
retry tolerance decision tree, then creates paired shared-world STOP-vs-deployed-ACT quality labels for the live
STANDARD_ACTION gate (continuous delta/tau2/clip3 target, K=16 worlds, `zero_world` self-play), filters their
split-half reliability and positive-stop opportunity at a cheap locked 240-position pilot after a 48xK4 mini early-
stop probe, gates the one-head policy fine-tune on a held-out TEST precision/expected-gain val-recomputed screen
before a single 4 000-game cell, and hands every NO_GO/NULL/MINI_STOP to ranked next attempts. Self-play only; no
champion/NETWORK data/teacher/corpus; no external corpus; no hand-written deployed rules; no model/bundle deletion;
no D: writes; no closure as endpoint.
