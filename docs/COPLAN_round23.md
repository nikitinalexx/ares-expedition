# COPLAN round 23 (revised after Review 54) - the zero lineage: a matched-symmetric V-STOP teacher for the live `STANDARD_ACTION` policy head (zero-playout dense STOP/ACT labels, one-head fine-tune, screen cell first, 16/12)

Co-planner proposal for the adversarial critic, revision of `docs/COPLAN_round23.md` after Review 54
(`docs/reviews/critic_coplan_round23.md`; every blocking change in Review 54 §E1-8 is incorporated below). This plan
is written jointly for round 23 under the owner's self-play-only, new-information-first rules. No code, ledger, cell,
generation or training was edited or started by the co-planner; this file is the only write. Read for this plan:
`docs/WHAT_IS_TRUE.md`, `docs/METHOD.md`, `docs/NOW.md`, `docs/DESIGN.md`, `docs/COPLAN_round22.md`,
`docs/reviews/critic_coplan_round22.md`, `docs/reviews/critic_coplan_round23.md`, recent ledger rows L762-L795
(especially L605/L791 mixed-scale caveat, L762/L765 rulers, L769 constraints, L787-L790 true-mask nulls, L792/L793
corpus filters, L794/L795 paired STOP/ACT filters), and read-only code: `OnePlySearch.java` (`search`, `rankThis`,
`score`, `scoreBatch`, `valueAt`, `symmetricScore`, `logit`, `applyOn`, `stopIdOf`, `bestOfStop`, `bestCardScore`,
`gatesMenu`, `otherPlayer`), `AgentDecisionService.java`, `StandardActionDecisions.java`, `BlueActionDecisions.java`,
`NeuralPolicy.java`, `SearchScores.java`, `ParentStopPrevalence.java`, `RelabelGreedy.java`, `SelfPlayMain.java`,
`ml/parent_stop_preflight.py`, `ml/adv_label_common.py`, `ml/adv_label_*.py`, `ml/train_adv_policy.py`,
`ml/phase_model.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`, `ml/check_player.py`,
`ml/disk_audit.py`; read-only artefacts: `C:/ares/bundles/zero_world/{RUN.json,models/policy}`,
`C:/ares/tmp/coplan22/parentstop_preflight.json`, `C:/ares/tmp/coplan22/advlabel_pilot_stats.json`,
`C:/ares/tmp/coplan20/preflight.json`, `C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}`,
`D:/ares/tmp/names_2026-12a.json` (read-only).

## 1. State read, live target, new information, mechanism, prior

1. **Best and rulers unchanged.** `zero_world` (zero lineage cycle 9, exact 16 flags) is **58.6 % [57.1, 60.1]** vs
   NETWORK at 4 000 (L762) and **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765);
   served champion 66.3 %. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Cheap single-brick
   true-mask value/phase variants are NULL (48.33, 49.34, 48.62, 51.01; L787-L790). Round 18 listwise search-ranking
   distillation is NO_GO (L791). Rounds 19/20 new-distribution value-corpus pilots failed offline value pre-screen
   (R2 -0.003574/-0.002318; L792/L793). Round 21 (BUILD_CARD K=8) and round 22 (STANDARD_ACTION K=16) paired
   terminal-margin STOP/ACT quality-label pilots passed liveness and failed their locked quality bars (L794/L795).
   Round 22's STANDARD_ACTION pilot: mean delta +0.275 [CI -0.274, +0.841], state sd 4.45, median SE 3.27,
   split-half sign agreement 0.371 < 0.60, positive-stop share 0.175 < 0.20, saturation 15.4 %, MDE 0.986; no full,
   trainer, bundle/gate/cell.
2. **Live state after round 22.** The generic `stopIdOf(type)` parity fix is in the compiled code (pinned by
   `StandardActionStopGateTest`, `test_stop_gate_source_guard.py`, `ParentStopPrevalenceTest`,
   `StandardActionLabelHarnessTest`): `OnePlySearch.search` compares a policy STOP against the type's stop id
   (`STANDARD_ACTION` STOP 0, shared menus 65535). The 500-game read-only `ParentStopPrevalence` preflight (seed 42000,
   `C:/ares/tmp/coplan22/parentstop_preflight.json`) measured:
   - `STANDARD_ACTION`: 83 526 menus, 58 243 count==1 STOP-only, **25 283 count>=2 eligible**, parent STOP0 argmax
     **0**, deployed STOP0 **0**, exact one-sided 95 % upper bound **1.1848e-4**, `baseline_mode =
     "preflight_zero_consistency"`, `tol = 0.01`. The parent policy never predicts STOP0 on this sample; the historical
     parity fix is a no-op on this sample. This is a bound, not proof of zero: all downstream checks use rate
     tolerances and counted exclusions, never exact-zero brittle VOIDs.
   - `PERFORM_BLUE_ACTION`: 34 899 count>=2 eligible, parent STOP argmax only 14 234 count==1 STOP-only menus,
     deployed STOP0 count>=2. `SELL_CARDS_LAST_ROUND`: 70 219 count>=2, parent/deployed STOP 14 963. `MULLIGAN`:
     1 000 menus, always STOP. `BUILD_CARD`: 25 096 count>=2, parent/deployed STOP 0 (all STOP count==1).
   - Why policy never stops: the `STANDARD_ACTION` head was trained on self-play choices where count>=2 STOP0 was
     mechanically unselectable under the old hard-coded 65535 comparison; its training data has **0 STOP0 choices on
     count>=2**. Retraining STOP is the owner's live expectation; a teacher must be cheap, scale-correct and able to
     reject.
3. **Corrected teacher quantity - matched symmetric STOP score (Review 54 §E1, blocking).** Under `zero_world`,
   `ares.agent.search.symmetric=true`: every non-STOP candidate is scored by `score`/`valueAt` as
   `symmetricScore((V(me)-w*V(oppPublic))/2)` (`OnePlySearch:3253-3283, 3959-3965, 1547-1557`), while the existing
   `bestOfStop`/`scores[stopIndex]` is **raw** `Math.round(logit(stopObs)*1000f)` (`OnePlySearch:2671`) - a known
   mixed-scale quantity (L605/L791). `bestCardScore - bestOfStop` is therefore **not** V(ACT)-V(STOP) and is never
   called "V prefers STOP". Preferred fix, locked here:
   - Add a behavior-neutral public read-only diagnostic method in `OnePlySearch`, e.g.
     `float diagnosticMatchedStopScore(MarsGame game, Player me, float[] stopObs)` returning
     `Math.round(matched * 1000f)`, where `matched = !symmetric ? logit(stopObs) : other == null ? logit(stopObs) :
     symmetricScore(stopObs, observationBuilder.buildPublic(game, other))`, with `other = otherPlayer(game, me)`.
     This uses the same value nets, aggregation and opponent-public observation as `valueAt` at the unchanged STOP
     state. It is **not called by `search` or any live decision path**; tests pin live search/scores and
     `StandardActionStopGateTest`/`test_stop_gate_source_guard.py` unchanged, and pin matched==raw when
     `symmetric=false` and matched==the symmetric value calculation on a synthetic symmetric fixture.
   - Collector records both scores at every eligible `STANDARD_ACTION` count>=2 menu:
     `rawStopScore = scores[stopIndex]` (existing `bestOfStop`) and
     `matchedStopScore = search.diagnosticMatchedStopScore(game, player, decision.observation())`.
     Define `gapRaw = bestActScore - rawStopScore` (diagnostic only) and **`gap = bestActScore - matchedStopScore`**
     (label quantity); `labelStop = (gap < 0f)` strict, exact tie `gap == 0` is ACT (STOP requires strictly higher
     matched score than the best non-STOP candidate). No threshold/tau tuning. With `symmetric=false` fallback
     matched = raw.
   - Disclose the remaining bias: even matched, this is the current V ensemble's comparison of a decision-state STOP
     observation against a one-action afterstate observation (the `rankThis` comment at `OnePlySearch:2860-2862`
     warns these can be off one scale), not new terminal outcome data and not ground-truth advantage. Probe reports
     both raw and matched gap distributions; blue diagnostic uses the same raw+matched caveat. The staged ladder is
     the pre-registered teacher-validity/outcome falsifier: (1) probe contrast floors, (2) held-out fidelity screen,
     (3) 50-game candidate liveness through the real engine, (4) 2k pilot cell, (5) 4k confirm cell + fresh confirm +
     anchors. Stage 4 is the first outcome-validity test; no confirm/anchors without fidelity-passing screen and
     liveness.
   - The collector uses the existing `SearchScores.put`/`peek` (non-consuming, published before `rankThis` early
     returns) and never forces a choice (`beforeChoice` returns -1), never calls `take`, never mutates scores, calls
     deterministic temperature-0 `neuralPolicy.choose` once (no `ScopedRandom`), ignores `search::isBusy` inner
     decisions, and fails on pending decisions. Tests must pin one-scores-equal/no-forcing/no-RNG use and preserved
     sentinels.
   - **Failed/unscoreable candidates (Review 54 §E2, blocking):** `applyOn` handles `STANDARD_ACTION` only kinds
     1,2,3,6,7,8 and yields `-Infinity` for kinds 4,5,9,10. Mirror `OnePlySearch` exactly: accept candidate scores that
     are finite or `-Infinity`; reject `NaN` and `+Infinity` as `invalidRows` loud/VOID; find `bestActIndex` with the
     same strict-`>` loop (`bestCardScore` starts at `-Infinity`, first strict maximum wins; tie->first). If no
     non-STOP candidate has a finite score (`bestActIndex == -1`), count `unscoredActMenus`, exclude the menu from
     rows, and do **not** VOID. Partial failure with at least one finite non-STOP is a normal row. Tests pin partial
     and all-failed menus and first-max tie behavior.
   - **Read-only blue diagnostic:** same collector counts `PERFORM_BLUE_ACTION` count>=2 menus with STOP id 65535,
     records raw and matched gaps aggregate (no rows/consumer); missing `SearchScores.peek` on unranked free-blue
     paths counts `blueScoresMissing`, no throw; zero ranked blue menus yields explicit `blueGap.available=false`
     with null stats. Label it a diagnostic of the search quantity under the same caveat, not blue STOP value.
4. **What is genuinely new, and what is not.** New: dense live-state STOP/ACT labels on the exact
   `STANDARD_ACTION` count>=2 menus (the policy head had zero STOP0 positives), at zero rollout/corpus cost, from a
   scale-matched comparison, consumed by one existing policy head. Not new: no terminal outcome/corpus; it is
   teacher distillation of the current critic, not ground truth; the binary pair loss is not an argmax guarantee
   over all policy logits (screen measures actual first-max STOP/flip behavior); no new deployed flag/hand rule.
5. **Prior: moderate-low, with explicit rejection risk.** Positive: frequent decision (25 283 eligible menus/500
   games), free capture, one-head consumer, missing STOP supervision, no corpus/pack spend. Negative: afterstate vs
   decision-state scale/distribution shift; METHOD 17 fixed-point concern; round-18 listwise policy distillation
   NO_GO (L791); old stop-gate substitutions harmful (L95/L606); round-22 terminal-margin labels near zero/unreliable;
   STOP may be a small/harmful tail. Probe contrast, fidelity screen, liveness, pilot and confirm can reject; a
   rejection closes only the tested recipe/teacher variant, not learning STOP.

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Matched-symmetric V-STOP teacher on live `STANDARD_ACTION` menus -> one-head policy fine-tune -> screen cell (THIS PLAN)** | New dense STOP/ACT labels from `bestActScore - matchedStopScore` (`matchedStopScore` = symmetricScore(stopObs, public opponent) via new read-only diagnostic; strict `<0` STOP, tie ACT); raw gap reported only as diagnostic. 200 self-play games ~10k rows, zero playout cost; one-head STANDARD_ACTION binary logistic pair loss vs `bestActIndex`; other 13 heads/critics byte-identical; no deployed flag/rule. Probe filter + held-out fidelity screen + liveness + 2k/4k cells. | Stage 1 ~1:45 + Stage 2 ~15 min + Stage 3 ~30 min + gate/pilot ~45 min + confirm/anchors ~60 min; ~100-150 MB labels; C: only. **Prior moderate-low.** | **PRIMARY.** Cheapest sound teacher for the zero-STOP-label gap; scale-matched and honest staged falsifier. |
| 2 | **Direct V-STOP gate as a search mechanism (no policy training)** | Use `bestActScore - matchedStopScore < threshold` in `OnePlySearch` to return STOP when policy wants ACT; zero training, one 20-game liveness + 4k cell. But it is a **new deployed behavior flag / hand-written gate**, behavior-only (METHOD 1), afterstate scale caveat, historical stop-gate harm (L95/L606); requires **explicit owner sign** for a new deployed search flag. | ~1-2 h implementation/tests + cell; **prior low-moderate**, constrained out of primary. | Not primary under no-hand-written-rules-deployed; named immediate RULE ZERO follow-up only with owner sign. |
| 3 | **Matched V-STOP teacher / paired labels for `PERFORM_BLUE_ACTION` stop gate** | Same mechanism on blue count>=2 menus (STOP 65535); parent never predicts STOP on 34 899 eligible (preflight), so blue head lacks STOP supervision too. Blue activations may be mostly beneficial; positive-stop tail may be tiny; primary collector records blue raw+matched gap aggregate read-only. | Free diagnostic in primary; head fine-tune + pilot cell ~2 h; **prior low.** | Named fallback if primary labels are degenerate/screen NO_GO or cell NULL; no extra collection cost to measure blue gap now. |
| 4 | **Larger-K / variance-reduced / shorter-horizon paired outcome labels (STANDARD_ACTION or BUILD_CARD)** | Round-21 BUILD_CARD K=8 mean -3.17, state sd 9.49, reliability 0.31; round-22 STANDARD_ACTION K=16 mean +0.275, state sd 4.45, split-half r -0.056, MDE 0.986 (L794/L795). Larger K or shorter-horizon (next phase/one-round margin) may reduce variance but costs hours or changes the target; needs its own teacher-validity pre-screen. | 46 min pilot + several hours full; **prior low.** | Named RULE ZERO next if V-STOP fails on label/fidelity/outcome; do not repeat K=16 terminal-margin labels unchanged. |
| 5 | **Other live stop gates (`SELL_CARDS_LAST_ROUND`, `MULLIGAN`, joint phase-3 STOP)** | Sell already stops 14 963/70 219 count>=2 and extra sales measured -3.4 (L606/L607); mulligan always stops/specialist decoder; joint standard+blue STOP needs two heads/confounded cell. | Cheap diagnostics, low headroom; **prior low.** | Deferred; blue is the better second stop gate. |
| 6 | **Search-amplified teacher / fresh own-play corpus / architecture-recurrence / masks** | Search-amplified teachers null as deployed players (L768/L773/L778/L784), round-18 listwise distillation NO_GO (L791); own-play refresh +1.4 closed and L792/L793 corpus pilots failed; single-brick true-mask nulls (L787-L790); history/sequence NO-GO (L771/L776); recurrence multi-day. | 1-3 h per pilot or multi-day; **prior low.** | Not primary; keep as named low-prior attempts after current stop/teacher test closes. |
| 7 | **Explicitly change a constraint (data source / teacher / ruler / compute)** | Self-play-only constraint stands (L769); champion/NETWORK as teacher or external data is a different basin requiring owner sign and cost; lower-variance ruler or much larger K compute budget is also owner budget decision. | Proposal with cost; **no unilateral prior.** | Named only as owner-decision proposal if in-constraint levers close; never an endpoint. |

## 3. Locked primary design

### 3.1 Stage 0 - read-only preflight (0:00-0:15; C: only)

- Run `py -3 ml/disk_audit.py`; record free GiB (expected ~187.4 GiB; live packs `cycle8`, `world_ps0`, `seed_zero` +
  rulers; no deletion now; no D: writes). Record plan clock origin in `C:/ares/tmp/coplan23/plan_start.txt`.
- Confirm absent immediately before every later writer (out, `.log`, `.log.meta.json` sidecars, all dirs):
  `C:/ares/tmp/coplan23` and under it `vstop_labels.json/.log/.log.meta.json`, `vstop_probe.json/.log`,
  `vstop_screen.json/.log`, `vstop_liveness.json/.log/.log.meta.json`, `vstop_liveness_check.json`,
  `vstop_random_candidate.json`, `vstop_random_base.json`, `brick_gate_vstop.log`, `vstop_pilot_cell`,
  `vstop_confirm`, `vstop_confirm2`, `vstop_final_confirm`, `net_vstop.json`, `champ_vstop_fwd`,
  `champ_vstop_rev`; `C:/ares/runs/zero_world_vstop/policy` (and staging sibling `.tmp`);
  `C:/ares/bundles/zero_world_vstop`.
- Confirm `C:/ares/bundles/zero_world/RUN.json` exact 16-key flag set (12 non-model + 4 model-path) with no
  generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/fullTypes/stopMargin/mustBuild/rank overrides:
  `ares.agent.search=oneply`, `search.symmetric=true`, `search.pairs=true`, `search.phasePlayout=true`,
  `search.playout=MULLIGAN`, `search.junkGate=MULLIGAN`, `search.junkMargin=117`, `search.determinize=true`,
  `search.determinizeSamples=1`, `search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN`,
  `ares.obs.layout=2026-12a`, `ares.agent.sell=false`, plus `ares.agent.models`, `ares.agent.valueModel`,
  `ares.agent.valueModel.phase`, `ares.agent.valueModel.mulligan`. Record that `search.symmetric=true` makes the
  matched-symmetric STOP diagnostic mandatory.
- Confirm model tree hashes against `C:/ares/tmp/coplan20/preflight.json` (policy `0b0b921b7f7b06f5`, value_1
  `47408ad3d8dbe26a`, value_2 `7cc7ce88f97ffd06`, value_3 `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan
  `7ea08f1e7264ec3a`); policy 14 head dirs; `STANDARD_ACTION/model.json` obs1282/candFeatures 20/hidden
  [256,128]/weightsCount 369157/schemaHash `0d05f00f83333ee9`/modelHash `cb4435f2c565373b`; `MODEL_INFO.prev =
  C:/ares/runs/zero_cycle8/policy` (9 laps); preflight readable with `baseline_mode=preflight_zero_consistency`,
  `parentStop0Menus=0`, `eligibleMenus=25283`, `parentStop0Upper95=1.184809872796233E-4`, `deployedStop0Menus=0`.
- Confirm packs `C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}` read-only; names
  `D:/ares/tmp/names_2026-12a.json` read-only (1282 names); baselines 58.6 %/43.24 % nominal under shared stop-id fix.
- **Commit record truthfulness:** `zero_world/RUN.json` stores `"commit": "fb944acb"`, while repo HEAD is currently
  `3b760eeb` (contains round-22 stop-id fix). Keep `zero_world/RUN.json` untouched; record `engine_base_commit =
  git rev-parse HEAD` (currently `3b760eeb`), `zero_world_stored_commit = fb944acb` (not claiming it includes the
  fix), `engine_diff_sha256` over only files changed by this plan, `engine_build_tag`, and exact classpath hash in
  candidate RUN/gate/cell logs. Two pre-existing dirty items (`M ml/gen_corpus.py`, deleted
  `TerraformingWindowUnitsTest.java`) are not ours: do not touch/revert/commit them.
- Confirm no JVM/cell/training running (`Get-Process java` empty). Verify before edits:
  `mvn -s .mvn/settings.xml -q -DskipTests compile` (else `mvn -q -DskipTests compile`), targeted Java tests, all
  existing Python suites including updated `test_parent_stop_preflight.py` and `test_stop_gate_source_guard.py`.
- Read-only artifact inspection: do not modify `C:/ares/tmp/coplan22/*`.

### 3.2 Stage 1 - read-only matched V-STOP collector + Python stack + tests (0:15-2:00; no training/cell)

#### 3.2a Java changes (read-only diagnostics; no live decision change)

1. **OnePlySearch behavior-neutral accessor.** Add public read-only
   `float diagnosticMatchedStopScore(MarsGame game, Player me, float[] stopObs)` implementing the matched symmetric
   calculation above (raw logit fallback when `!symmetric` or `other==null`; same nets/aggregation/`buildPublic` as
   `valueAt` at unchanged STOP state). No call from `search`, `rankThis`, `score`, `agent` paths; no flag/engine/
   model/layout change. Tests in `com.terraforming.ares.services.agent` pin: symmetric fixture value equals the
   symmetricScore formula, `symmetric=false` equals raw logit, and existing `OnePlySearch`/stop-gate tests unchanged
   (`StandardActionStopGateTest`, source guard).
2. **New tiny loud diagnostic `com.terraforming.ares.selfplay.VStopLabelCollector` + `SelfPlayMain --mode vstop`.**
   Pilot/diagnostic-only: not a deployed flag, no playouts, no `DecisionLogs`, never forces.
   - Args: `--out` (required nonempty), `--games` (>0; locked 200), `--threads` (>0), `--seed` (long; locked 43100).
     Missing/unknown/zero/negative args fail loud/non-zero (no silent defaults).
   - Play full `zero_world` self-play (`newGame()` both seats `AGENT`, seeding `seed*1_000_003+gameIndex`, futures
     merged in game-index order, per-game decision order deterministic). Hook ignores `search::isBusy` decisions.
   - Counters (exact contract): `count1StopOnlyMenus` (STANDARD_ACTION count==1 STOP-only, no row);
     `eligibleMenus` (STANDARD_ACTION count>=2 with exactly one STOP id0); `rowsWritten`; `unscoredActMenus`;
     `deployedStop0Menus` (eligible deployed STOP0 observed); `excludedDeployedStop0Menus` (the same eligible rows
     excluded from rows by the chosen contract); `stopLabels`; `actLabels`; `missingScores`; `invalidRows`;
     `policyArgmaxMismatch`; `blueMenus`, `blueRankedMenus`, `blueStopGapMenus`, `blueScoresMissing`.
     **Chosen row contract: exclude deployed-STOP0 rows from rows** (never write a row whose deployed choice is
     STOP0; count them in `deployedStop0Menus`/`excludedDeployedStop0Menus`; tolerance below decides validity).
     Successful-run identity:
     `eligibleMenus == rowsWritten + unscoredActMenus + excludedDeployedStop0Menus`
     and `deployedStop0Menus == excludedDeployedStop0Menus`; `invalidRows==0`, `missingScores==0`,
     `policyArgmaxMismatch==0`. (Invalid/missing/mismatch throw loudly; no valid JSON on failure.)
   - `beforeChoice` (STANDARD_ACTION count>=2, exactly one STOP0): compute parent policy argmax via
     `neuralPolicy.choose(decision, strong)` (temperature 0 first-max strict `>`; validate index), record
     `policyIndex`/`policyId`, return -1.
   - `afterChoice`: ignore if `inSearch`; validate pending identity; get
     `float[] scores = SearchScores.peek(decision)`; missing/null/length mismatch -> `missingScores++` throw; validate
     every candidate score finite or `-Infinity` (any `NaN`/`+Infinity` -> `invalidRows++` throw); validate observation
     1282 finite, menu features count x 20 finite, exactly one STOP0, turn>=0, seat in {0,1}, widths valid (else
     loud throw/invalid); `stopIndex` = unique id0; `rawStopScore = scores[stopIndex]` (must be finite else invalid);
     `matchedStopScore = search.diagnosticMatchedStopScore(game, player, decision.observation())` (finite else
     invalid); find `bestActIndex` by exact strict-`>` loop starting at `-Infinity` over non-STOP scores (first max;
     `-Infinity` allowed); if `bestActIndex < 0` then all non-STOP are `-Infinity` (no finite ACT), else
     `bestActScore = scores[bestActIndex]` (finite), `bestActId = menuIds[bestActIndex]`.
     **Expected deployed index definition (Review 54 §E3):** under zero_world `rankThis`, fixed stopId, empty
     `policyChoice`/`fullTypes`, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN` (does not gate
     STANDARD_ACTION):
     `expectedDeployedIndex = (policyId == stopId || bestActIndex < 0) ? policyIndex : bestActIndex`.
     Validate actual `deployedIndex` in range and equal to expected; any deviation increments
     `policyArgmaxMismatch` and throws loudly (implementation error/unexpected path). **Classification precedence
     (single exclusive bucket, locking the row identity):** after the deployed-index check, if actual deployed id ==
     STOP0 (expected when `policyId == stopId`): increment `deployedStop0Menus` and `excludedDeployedStop0Menus`,
     exclude row (do not write row); else if `bestActIndex < 0`: increment `unscoredActMenus`, exclude row, no VOID;
     else (policy non-STOP, finite best ACT, deployed non-STOP) build row:
     `type="STANDARD_ACTION"`, unique positive `positionKey` (`seed*1_000_000_000L + gameIndex*1_000_000L +
     rowOrdinal`, overflow/positive/uniqueness checked), `gameKey` (`seed*1_000_003L + gameIndex`), `turn`, `seat`,
     `count`, `menuIds`, `menuFeatures`, `observation`, `stopIndex`, `bestActIndex`, `bestActId`, `rawStopScore`,
     `matchedStopScore`, `gapRaw = bestActScore - rawStopScore`, `gap = bestActScore - matchedStopScore`,
     `labelStop = gap < 0f`, `bestActScore`, `policyIndex`, `policyId`, `deployedIndex`, `deployedId`.
     Validate exact arithmetic `gap`/`gapRaw` within 1e-6; tie `gap==0` => ACT.
   - Blue diagnostic: on real `PERFORM_BLUE_ACTION` count>=2 menus with unique STOP id 65535:
     `blueMenus++`; if `SearchScores.peek` missing/null or any blue score is `NaN`/`+Infinity` ->
     `blueScoresMissing++` no throw (diagnostic only, no VOID); if ranked/valid, compute best nonstop strict `>`
     (`-Infinity` allowed); if none finite, skip aggregate (still `blueRankedMenus` counts only valid ranked menus
     with finite best non-stop; define `blueRankedMenus` as valid scored blue menus with finite stop and finite best
     ACT); else compute rawStopScore and matchedStopScore via same accessor, `gapRaw`/`gap`; aggregate
     `blueRankedMenus`, `blueStopGapMenus` (matched `gap<0`), sum/min/max for raw and matched gaps. `blueGap` JSON
     object has
     `{"available": bool, "rankedMenus": n, "rawStopGapMenus": n, "matchedStopGapMenus": n,
     "raw": {"mean":..., "min":..., "max":...} | null, "matched": {...}|null}`; when `blueRankedMenus==0` or no
     finite scored blue, `available=false`, stats `null` (never NaN/infinity); validate in `vstop_common`.
   - Output JSON:
     `{"type":"vstop","games":...,"seed":...,"threads":...,"counters":{...all above...},
     "blueGap":{...},"rows":[...]}`.
     Exact log line emits **every validated counter**:
     `[VSTOP-LABEL] mode=vstop games=<g> seed=<s> count1StopOnlyMenus=<n> eligibleMenus=<n> rowsWritten=<n>
     unscoredActMenus=<n> deployedStop0Menus=<n> excludedDeployedStop0Menus=<n> stopLabels=<n> actLabels=<n>
     missingScores=<n> invalidRows=<n> policyArgmaxMismatch=<n> blueMenus=<n> blueRankedMenus=<n>
     blueStopGapMenus=<n> blueScoresMissing=<n>`.
   - Java tests `VStopLabelCollectorTest` (no mocking/Assumptions skip): matched vs raw symmetric score on symmetric
     fixture and `symmetric=false` fallback; partial-failed menu (`-Infinity` some candidates, finite best chosen by
     strict `>` first-max), all-nonSTOP-failed menu (`bestActIndex=-1`, `unscoredActMenus++`, no row, no VOID, row
     identity holds); NaN/+Infinity invalid loud; tie-to-first; duplicate/missing STOP0/wrong widths/bad obs loud;
     deployed STOP0 rows excluded/counted (zero and tolerated nonzero); exact expected-deployed formula both
     `policyId==stopId` and policy non-STOP and `bestCard<0`, zero mismatch and nonzero mismatch loud; duplicate
     `positionKey`/gameKey overflow checks; blue aggregate zero-ranked `available:false` and nonzero ranked raw/matched
     sums; log/JSON all-field cross-check; args/out loud; `--mode vstop` in `SelfPlayMain`; one-scores-equal/no
     forcing/no RNG use; sentinels preserved. Keep existing stop-gate tests green.
3. **Launcher path fix for Stage-4 liveness (Review 54 §E6, blocking).** Update
   `ml/parent_stop_preflight.py`: replace single `ALLOWED_OUTPUT_PREFIX` with accepted canonical prefixes
   `("c:/ares/tmp/coplan22/", "c:/ares/tmp/coplan23/")` (preserve existing coplan22 tests/usage; check exact
   canonical prefix, reject relative/D:/`..`/other dirs); keep `--mode parentstop` log checks, exact 16 flags,
   `[POLICY] models=14` exact bundle path, C: only, no-overwrite out/log/meta. Update
   `ml/tests/test_parent_stop_preflight.py` for both accepted prefixes and refusals, exact command/log checks,
   no Assumptions skip. Include this change in Stage 0 absence list and pre-use gate. No behavior change to
   ParentStopPrevalence.

#### 3.2b Shared helper `ml/vstop_common.py` + `ml/tests/test_vstop_common.py`

Single source for new stack (imports `OBS_SIZE=1282`, `CAND_FEATURES=20`, `MODEL_HASH`, `SCHEMA_HASH`,
`EXPECTED_WEIGHTS_COUNT=369157` and `STOP_TYPES` from `adv_label_common`; no old K=8/16 paired-world constants):
- `validate_labels(doc)` validates `type=="vstop"`, positive games/threads/seed, all counters, blueGap schema
  (`available` bool, nulls iff unavailable, finite stats iff available), rows non-empty; row fields exact: obs1282
  finite, menuIds count>=2 exactly one 0, stopIndex points id0, menuFeatures count x20 finite,
  `bestActIndex` in range and non-STOP, `bestActId` match, `rawStopScore`/`matchedStopScore`/`bestActScore` finite,
  exact `gapRaw`/`gap` arithmetic within 1e-6, `labelStop == (gap < 0)`, policy/deployed indices in range,
  `policyId != STOP_ID` and deployed id non-STOP for written rows, unique positive positionKey, unique
  non-overflow gameKey, turn>=0, seat in {0,1}, no duplicate
  `(gameKey, turn, seat, menu signature)`; counters consistency:
  `rowsWritten==len(rows)`, `stopLabels==sum(labelStop)`, `actLabels==rowsWritten-stopLabels`,
  `eligibleMenus==rowsWritten+unscoredActMenus+excludedDeployedStop0Menus`,
  `deployedStop0Menus==excludedDeployedStop0Menus`; `missingScores==invalidRows==policyArgmaxMismatch==0`.
  Violation raises `ValidationError` -> VOID exit1.
- `label_from_gap(best_act_score, matched_stop_score)` exact `1 if (best_act_score - matched_stop_score) < 0 else 0`;
  `label_from_raw` diagnostic only; no tau/clip.
- **Split-key arithmetic explicit (Review 54 §E7):** in one helper `split_key(game_key)`:
  `u = int(game_key) & 0xFFFFFFFFFFFFFFFF`; `product = (u * 2654435761) & 0xFFFFFFFFFFFFFFFF`;
  `key = product % 1000`; assert `game_key > 0`; `<600` TRAIN, `600..799` VAL, `800..999` TEST. `split_indices(rows)`
  asserts every row of one game shares one gameKey and hence one split; returns exact sorted gameKey lists, row counts,
  canonical JSON SHA256 manifest (same helper used by probe/trainer/screen). Tests pin product-wrap masking, exact
  boundaries 599/600/799/800/999/0, manifest determinism, game-disjointness.
- `label_metrics(rows, indices)` reports matched and raw gap distributions (mean/median/sd/quantiles), stop share,
  counts by seat/turn band (`<=8`, `9-14`, `>=15`), action-kind histogram, parent argmax histogram, blueGap passthrough,
  file_sha256; `check_c_out` canonical absolute C:-only path guard; no torch import. `validate_preflight(doc)` parses
  baseline_mode/eligible/parentStop0/upper95 and computes tolerance
  `tol = 0.01 if p_hat == 0 else min(0.10, max(0.02, 2*p_hat))` (consistent with `adv_label_common`).
- Tests: every VOID class; matched tie/sign; raw vs matched distinct fixture; split arithmetic/manifest; counters
  identities; blueGap zero/nonzero schema; tolerance branches; `check_c_out`; no Assumptions skip.

#### 3.2c Launcher `ml/vstop_collect.py` + `ml/tests/test_vstop_collect.py`

CLI:
```
py -3 ml/vstop_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_labels.json --games 200 --threads 14 --seed 43100
```
- Refuses existing `<out>`, `<out>.log`, `<out>.log.meta.json` before writing anything (write meta only after
  refusal checks; preserve sentinels); canonical C: output under `C:/ares/tmp/coplan23/` only (reject relative/`..`/
  D:/escape); exact 16 bundle flags, no generator/unexpected/`policyChoice`/`fullTypes`/`stopMargin`/`mustBuild`
  keys; allow **only** the legitimate extra `[CONFIG] ares.haltOnOutOfMemory=true` line; require all 16 `[CONFIG]`
  lines exact, `[SEARCH] one-ply on`, `[POLICY] models=14` from exact `--bundle` model path, exact `--mode vstop`
  args; build Java command via `gen_corpus.classpath()`, `java -Xmx12g`, all 16 `-D` flags, `SelfPlayMain --mode
  vstop --out <out> --games <g> --threads <t> --seed <s>`; capture stdout+stderr to `<out>.log`.
- Requires Java exit0, valid JSON, `validate_labels`, exact `[VSTOP-LABEL]` line parsed and cross-checked against
  every JSON counter (including `count1StopOnlyMenus`, `eligibleMenus`, `rowsWritten`, `unscoredActMenus`,
  `deployedStop0Menus`, `excludedDeployedStop0Menus`, stop/act labels, missing/invalid/mismatch, blue fields),
  `count1StopOnlyMenus` counted separately, row/counter identities exact; computes
  `deployed_stop_rate = excludedDeployedStop0Menus / max(1, eligibleMenus)`, requires `<= tol` from preflight
  (tolerated nonzero allowed and recorded with `baseline_mode`, `tol`, exclusion counts) else loud nonzero VOID
  preserving JSON/log/meta; requires missing/invalid/policyMismatch ==0. Records `file_sha256`, elapsed, args.
- Unit tests: exact command/flags/mode/args; refusal out/log/meta preserving all sentinels; relative/D:/escape refusal;
  bad bundle/generator keys/missing flags; log config checks allowing only halt line and rejecting unexpected;
  exact `[VSTOP-LABEL]` parse all fields; zero and tolerated nonzero deployed-STOP0/excluded counters; over-tolerance
  loud failure; JSON/counter mismatch; malformed/missing output; mocked nonzero; no Assumptions skip.

#### 3.2d Probe `ml/vstop_probe.py` + `ml/tests/test_vstop_probe.py`

CLI:
```
py -3 ml/vstop_probe.py --labels C:/ares/tmp/coplan23/vstop_labels.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_probe.json
```
- Analysis-only, no torch, refuses existing out, canonical C: out. Validate names length 1282 and indices 87 `mc`,
  1236 `hand:cards/10`, 1255 `hand:affordable_cards/10`, 997 `extra:round/40`; validate labels/preflight via
  `vstop_common`; split via shared helper.
- **Liveness (VOID exit1 on failure):** rows>=6000; both seats >=500 each; turn<=8 >=500 and turn>=9 >=500;
  TRAIN/VAL/TEST rows each >=500; all rows valid; counters identity exact;
  `deployed_stop_rate = excludedDeployedStop0Menus/eligibleMenus <= tol`; missing/invalid/mismatch=0; test games
  disjoint from train/val; split manifest valid.
- **Teacher contrast filter (FILTER_REJECT exit3 when liveness passes but any fails):** total `n_stop>=100` and
  `n_act>=100`; `stop_share in [0.01, 0.85]`; **each of TRAIN, VAL, TEST has `n_stop>=20` and `n_act>=20`**
  (per-split class-presence floors; prevents one-class training/selection/Test screen). Locked before data.
- **GO exit0** iff liveness + contrast pass. Report raw and matched gap distributions overall/by turn/seat/action
  kind, stop share, deployedStop0/excluded/unscored/count1 counters, parent argmax histogram, blue raw/matched
  ranked/stopGap/available summary, manifest SHA256, `baseline_mode`, `tol`, exact check booleans. No post-hoc design
  change; degenerate -> archive, no trainer/cell, hand to §6.
- Tests: synthetic valid labels with known matched/raw gaps/splits; every VOID class exit1; contrast/per-split floors
  exit3; stats-only no torch/quality reject; names validation; out refusal; C: guard; no Assumptions skip.

#### 3.2e Trainer `ml/train_vstop_policy.py` + `ml/tests/test_train_vstop_policy.py`

CLI (locked hyperparameters; changed values loud refusal):
```
py -3 ml/train_vstop_policy.py --labels C:/ares/tmp/coplan23/vstop_labels.json --parent C:/ares/bundles/zero_world/models/policy --out C:/ares/runs/zero_world_vstop/policy --seed 1 --epochs 10 --lr 1e-3 --weight-decay 1e-2 --batch 64
```
- Validate labels/split via `vstop_common`; exact `seed=1, epochs=10, lr=1e-3, weight_decay=1e-2, batch=64` else
  refusal; `--out` refuses existing, canonical C:-only; build/export in C: staging sibling, atomically move to `--out`
  only after all checks; remove staging and leave `--out` absent on any failure/VOID including late export.
- Warm-start only `STANDARD_ACTION` via `phase_model.load_exported` from `parent/STANDARD_ACTION`; assert meta
  decisionType `STANDARD_ACTION`, obsSize 1282, candFeatures 20, hidden [256,128], clip5.0, weightsCount369157,
  schemaHash `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`; copy/freeze parent mean/std buffers (assert byte
  unchanged). CPU deterministic seed.
- Loss (locked): label `y=1 iff matched gap <0 else 0`; logits only over real `count` candidates (padding masked, no
  contribution); `z = logit(stopIndex) - logit(bestActIndex)`; `loss = mean(logaddexp(0,z) - y*z)`; TRAIN only; best
  epoch by lowest VAL loss only; TEST never used. Parent val loss same loss/VAL rows. **VAL parent-STOP consistency
  check rate-tolerant:** recompute parent policy first-max STOP on VAL rows; require `parent_pred_STOP_rate <= tol`
  from preflight; if >tol VOID; record count/rate and label as Java/Python consistency check, not parity-no-op proof.
- Record/export: full policy preserving schema/modelHash, obs/cand/hidden/clip/weightsCount, frozen mean/std; only
  `STANDARD_ACTION/{model.json,weights.bin,reference.json}` change; copy 13 non-target head dirs byte-identically
  (assert tree hash equal); truthful `MODEL_INFO.json` preserving `prev=C:/ares/runs/zero_cycle8/policy` (9 laps),
  trainer `train_vstop_policy`, objective `binary_vstop_vs_best_act_logistic`, gap_kind
  `matched_symmetric_stop`, gap_threshold 0, labels path+sha, hyperparams, split manifest, history/best_epoch,
  parent/candidate val losses; omit stale `ce_metrics.json`; write `vstop_metrics.json` + `DONE`; reference forward
  equivalence <=1e-4. `vstop_metrics.json` schema fields (locked): type/schema, trainer, objective, labels_path,
  label_sha256, gap_kind, gap_threshold, hyperparams, split_manifest (splits/counts/sha), model metadata
  (modelHash/schemaHash/obs/cand/hidden/clip/weightsCount), parent_weightsSha256, candidate_weightsSha256,
  parent_heads_tree_sha256, candidate_heads_tree_sha256, non_target_heads_byte_equal true, frozen_mean_std_equal true,
  parent_val_loss, candidate_val_loss, history, best_epoch, teacher stop_share/gap diagnostics,
  forward_equivalence_max_abs_diff.
- Tests: synthetic tiny parent+labels; loss sign/tie/linearity; padding masked; target bounds/malformed/nonfinite;
  only STANDARD_ACTION trained/frozen buffers; 13 heads byte-identical; prev9; truthful MODEL_INFO/vstop_metrics
  schema; metadata preserved; target weights distinct; deterministic seed; out refusal; staging absent on every
  failure including late export; parent VAL STOP over-tolerance VOID vs tolerated nonzero recorded; no Assumptions
  skip.

#### 3.2f Held-out screen `ml/vstop_screen.py` + `ml/tests/test_vstop_screen.py`

CLI:
```
py -3 ml/vstop_screen.py --labels C:/ares/tmp/coplan23/vstop_labels.json --parent-policy C:/ares/bundles/zero_world/models/policy --candidate-policy C:/ares/runs/zero_world_vstop/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_screen.json
```
- C:-only canonical out, refuse existing sentinel; load both heads via `phase_model`; verify meta modelHash/
  schemaHash/obs/cand/hidden/clip/weightsCount; **schema-validate `vstop_metrics.json` fully** (all trainer fields
  above; label file SHA256 vs labels; shared split manifest/game sets vs recomputed helper; weights/tree/head hashes
  against loaded dirs; 13 non-target heads byte-identical; parent frozen mean/std bytes equal; truthful MODEL_INFO
  prev9/trainer/objective/labels/gap/hyperparams/split/history/losses; no stale `ce_metrics.json`; forward
  equivalence <=1e-4 recorded; no partial output/refusal); reject stale/malformed/mismatch as VOID exit1; recompute
  parent/candidate VAL BCE loss with `numpy_forward` on VAL rows and same loss/labels; recorded losses must match
  within 1e-3.
- **Tolerance-consistent parent-STOP check (Review 54 §E4/§E5):** on TEST rows, compute parent policy first-max
  strict-argmax STOP count/rate; require `parent_pred_STOP_rate <= tol` from preflight; if >tol VOID; if <=tol record
  count/rate as consistency residual (rows are collected without Java-deployed STOP, so expected ~0; this is a
  Java/Python consistency check, not proof the parity fix was no-op). No exact-zero brittle VOID.
- On TEST (first-max strict `>` over real `count` candidates, matching `NeuralPolicy.pick`; never `z>0`): compute
  teacher stop share `p_v`, parent stop count/rate, candidate predicted-STOP count/rate, precision
  `P(y=1|pred STOP)`, recall `P(pred STOP|y=1)`, F1, accuracy/agreement, actual first-max flip count vs parent,
  and by-seat/turn/action-kind diagnostics. Report all; binary pair loss is not an argmax guarantee.
- **Output scope:** screen measures **fidelity to the matched V-gap labels only**, not play strength. A GO licenses
  only the Stage-4 cell; liveness + 2k pilot + 4k confirm is the first outcome-validity falsifier. Screen NO_GO
  closes only this binary-pair recipe, not the V-gap teacher and not the direct V-STOP search gate (untested pending
  owner sign).
- **VOID exit1:** malformed labels/manifest/metrics schema, hash/tree/head/frozen-buffer/MODEL_INFO/forward check
  mismatch, stale recorded val loss, nonfinite logits, TEST rows<500, TEST n_stop<20 or n_act<20, parent STOP rate
  >tol, missing files/refusal.
- **NO_GO exit3** when integrity passes but any pre-registered fidelity bar fails:
  1. recomputed `candidate_val_loss < parent_val_loss`;
  2. `candidate_stop_rate in [0.02, 0.50]` and `n_pred_STOP >= 20`;
  3. **precision >= `max(0.50, p_v + 0.10)`** (beats trivial all-STOP precision `p_v` by 10 points and is >=0.50;
     `p_v<=0.85` from probe makes floor <=0.95);
  4. **recall >= 0.20** (catches at least 20 % of teacher STOP labels; prevents near-zero-recall conservative head);
  5. **F1 >= 0.25** (non-trivial joint fidelity);
  6. **actual first-max flip count vs parent >= 20** (real behavior change, not a no-op).
  Rationale/power: with TEST rows>=500 and probe floors n_stop/n_act>=20, `p_v` in [0.01,0.85], a candidate must
  emit >=20 STOP predictions with precision>=0.50 & recall>=0.20, sufficient to reject no-op/constant/random heads;
  bars locked before collection, no post-hoc tuning. Report exact numerators/denominators and all diagnostics.
- **GO exit0** iff all checks true. Archive NO_GO; no bundle/gate/cell; keep run output as evidence.
- Tests: synthetic known logits/labels truth table GO/NO_GO/VOID including sparse-stop, over-conservative low-recall,
  precision at/below floor, F1 below floor, flip count below 20, stop rate extremes; stale/wrong metrics schema and
  hashes rejected; recomputed val loss independent of metrics; parent STOP tolerated nonzero vs over-tol; manifest
  mismatch; strict first-max tie-break; padding masked; out refusal; C: guard; no Assumptions skip.

**Pre-use gate before Stage 3/4 (all pass, no Assumptions skip):** Java compile + targeted suite including
`VStopLabelCollectorTest`, `StandardActionStopGateTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`,
`RelabelHarnessTest`, `PhaseForkCaptureTest`, `RelabelQArmSelectionTest`, `SearchConfigLivenessTest`,
`RankingCompletenessTest`, `DecisionLogsTest`; Python new `test_vstop_common.py`, `test_vstop_collect.py`,
`test_vstop_probe.py`, `test_train_vstop_policy.py`, `test_vstop_screen.py`, `test_vstop_liveness_check.py`,
and updated `test_parent_stop_preflight.py`; existing `test_stop_gate_source_guard.py`, `test_adv_label_common.py`,
`test_adv_label_collect.py`, `test_adv_label_probe.py`, `test_train_adv_policy.py`,
`test_adv_label_screen.py`, `test_stop_label_common.py`, `test_stop_label_collect.py`, `test_stop_label_probe.py`,
`test_train_stop_policy.py`, `test_stop_label_screen.py`, `test_hand_mask.py`, `test_pack_merge.py`,
`test_brick_gate.py`, `test_policy_prev_guard.py`, `test_league_pilot_screen.py`, `test_stop_pilot_screen.py`,
`test_distill.py`; plus new `ml/vstop_liveness_check.py` tests. `ml/vstop_liveness_check.py` validates parentstop JSON
schema and requires top-level `eligibleMenus>0`, `parentStop0Menus>0`, `deployedStop0Menus>0`, and
`byType.STANDARD_ACTION.countGe2Menus>0`; CLI
`py -3 ml/vstop_liveness_check.py --json C:/ares/tmp/coplan23/vstop_liveness.json --out C:/ares/tmp/coplan23/vstop_liveness_check.json`,
refuse existing out, C:-only, exit0 pass/1 fail, tests zero/nonzero/fields.

### 3.3 Stage 2 - collect live matched V-STOP labels + probe/filter (2:00-2:30; no training/cell)

Run sequentially, C: only, no cell/training concurrently; assert out/log/meta absent immediately before writer.
1. Collect (locked 200 games, seed 43100, 14 threads; expected ~1-2 min, time-box 10 min):
```
py -3 ml/vstop_collect.py --bundle C:/ares/bundles/zero_world --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_labels.json --games 200 --threads 14 --seed 43100
```
Require exit0; rows>=6000; exact flags/log/all-counter cross-check; missing/invalid/policyMismatch=0;
`excludedDeployedStop0Menus/eligibleMenus <= tol` (record tolerated nonzero if any); count identities exact; record
actual bytes (expected ~100-150 MB; if space refusal run `ml/disk_audit.py` first, never shrink).
2. Probe/filter:
```
py -3 ml/vstop_probe.py --labels C:/ares/tmp/coplan23/vstop_labels.json --names D:/ares/tmp/names_2026-12a.json --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_probe.json
```
Require exit0 GO (exit1 VOID fix/rerun identical config; exit3 FILTER_REJECT -> archive, no trainer/cell, hand §6).
Record raw+matched gap distributions, stop share, per-split class floors, blue diagnostic (or `available:false`),
manifest, `baseline_mode`, `tol`. No post-hoc changes to gap threshold0, split, games/seed or filters.

### 3.4 Stage 3 - one-head matched V-STOP fine-tune + held-out fidelity screen (2:30-3:15; only after probe GO)

1. Train:
```
py -3 ml/train_vstop_policy.py --labels C:/ares/tmp/coplan23/vstop_labels.json --parent C:/ares/bundles/zero_world/models/policy --out C:/ares/runs/zero_world_vstop/policy --seed 1 --epochs 10 --lr 1e-3 --weight-decay 1e-2 --batch 64
```
Require exit0; best_val_loss finite; parent/candidate val loss recorded; parent VAL STOP rate <=tol; target weights
distinct; 13 non-target heads byte-identical; prev9 preserved; metadata preserved; truthful MODEL_INFO &
`vstop_metrics.json` schema + DONE; no stale `ce_metrics.json`; forward equivalence <=1e-4; `--out` absent before run
and on any failure. Failure/malformed -> VOID1 fix/rerun identical; no partial bundle.
2. Screen:
```
py -3 ml/vstop_screen.py --labels C:/ares/tmp/coplan23/vstop_labels.json --parent-policy C:/ares/bundles/zero_world/models/policy --candidate-policy C:/ares/runs/zero_world_vstop/policy --preflight C:/ares/tmp/coplan22/parentstop_preflight.json --out C:/ares/tmp/coplan23/vstop_screen.json
```
Require exit0 GO with all fidelity checks true (recomputed val loss<parent; stop_rate[0.02,0.50], n_pred_STOP>=20;
precision>=max(0.50, teacher_stop_share+0.10); recall>=0.20; F1>=0.25; first-max flip>=20; parent TEST STOP rate<=tol);
report exact numerators/denominators and diagnostics. NO_GO exit3 -> archive, no bundle/gate/cell, keep run output
evidence; hand §6. VOID1 -> fix/rerun identical, not scientific null.

### 3.5 Stage 4 - bundle, gate, liveness/RANDOM sanity, pilot screen cell, confirm/anchors (3:15-4:30 pilot; confirm/anchors 4:30-5:45 only after pilot pass)

1. **Candidate bundle `C:/ares/bundles/zero_world_vstop`** (assert absent; copy `zero_world`; keep
   `C:/ares/bundles/zero_world/RUN.json` untouched; replace only `STANDARD_ACTION` head +
   `MODEL_INFO.json`/`vstop_metrics.json`/`DONE`; all four model-path flags self-contained; `built_from.policy` ->
   run path; non-model flags equal zero_world; exact 16-key flags/no generator keys; 13 other heads and
   value/phase/mulligan byte-equal; record `engine_base_commit=3b760eeb` or current HEAD, `zero_world_stored_commit=
   fb944acb`, source diff sha256, build tag, classpath hash; gate/cell/both arms/anchors use same compiled classes;
   `zero_world` untouched).
2. **Gate (no `--gate-off`, no `--extra-mask`):**
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_vstop --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models
```
Save `C:/ares/tmp/coplan23/brick_gate_vstop.log`; require exit0 COMPARABLE; shape rows three distinct value corpora
(`world_c8`, `cycle8`, `cycle7`), volumes >=18k, own-rows R2>0, phase/mulligan unchanged, policy 14 heads/laps 9,
lineage cycle 9; record engine build/classpath hash. Failure stops (no cell); never alter weights/metrics, never
`--gate-off`.
3. **Behavioral liveness (no silent no-op, METHOD 4; launcher prefix updated per §3.2a3):**
```
py -3 ml/parent_stop_preflight.py --bundle C:/ares/bundles/zero_world_vstop --out C:/ares/tmp/coplan23/vstop_liveness.json --games 50 --threads 14 --seed 42100
py -3 ml/vstop_liveness_check.py --json C:/ares/tmp/coplan23/vstop_liveness.json --out C:/ares/tmp/coplan23/vstop_liveness_check.json
```
Require both exit0 and real count>=2 liveness: top-level `eligibleMenus > 0`, **`parentStop0Menus > 0`**,
**`deployedStop0Menus > 0`**, and `byType.STANDARD_ACTION.countGe2Menus > 0` (not `parentStopArgmaxMenus`, which is
trivially positive from count==1 STOP-only menus). Candidate RUN exact 16 flags/no generator keys/`[POLICY] models=14`
exact path verified by launcher log. Zero top-level STOP0 -> VOID/no cell (silent no-op bug).
4. **RANDOM sanity (METHOD 15, deployment flags; bug ceiling sanity only, not strength evidence):** 200 games each:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_vstop --games 200 --concurrency 12 --seed 43102 --opponent RANDOM --out C:/ares/tmp/coplan23/vstop_random_candidate.json
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --games 200 --concurrency 12 --seed 43102 --opponent RANDOM --out C:/ares/tmp/coplan23/vstop_random_base.json
```
Require both exit0; candidate win rate within 5.0 points of zero_world base; otherwise ALERT/stop inspect bug (VOID,
not scientific NULL). Both near ceiling; this is only a ceiling bug sanity.
5. **Pilot screen cell (2 000 pooled = 1 000/direction, seed 43103; one cell at a time, no generation/training during
cell; assert out absent):**
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop:zero_world --swap --games 1000 --concurrency 12 --seed 43103 --members zero_world_vstop=C:/ares/bundles/zero_world_vstop/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan23/vstop_pilot_cell
```
Save `vstop_pilot_cell.log`; require both owner gates comparable on `served_net1282`, `[LEAGUE] net counts [3,3]`,
`failedGames=0` both directions, swap gap <=5, non-model flags equal, no `--gate-off`, same classpath/build hash.
**Pre-registered pilot rule:** GO_TO_CONFIRM iff pooled point >= **50.5 %** AND 95 % CI low > **48.0 %** AND swap
direction gap <=5 AND 0 failed; otherwise PILOT_STOP (archive, no confirm, no promotion; screen reject, not closure).
State plainly: 2k `GO_TO_CONFIRM` is a **weak screen** (under a true null at 2k pooled SD ~1.1 pp it passes a
substantial/roughly coin-flip fraction) and is **not evidence**; the 4k confirm is the verdict. Missing/failed/
crashed/zero-game/log error = VOID fix/rerun identical; never NULL.
6. **Locked confirm cell (4 000 pooled = 2 000/direction, seed 43104):**
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop:zero_world --swap --games 2000 --concurrency 12 --seed 43104 --members zero_world_vstop=C:/ares/bundles/zero_world_vstop/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan23/vstop_confirm
```
Semantics: `--swap --games N` = N per direction = 2N pooled. Exact boundaries: **PASS** = pooled >= **52.0 %** AND
95 % CI low **>50.0 %**; **NULL** = pooled < **51.5 %**; **band/repeat** = `51.5 <= pooled < 52.0` OR pooled >=52.0
with CI low <=50.0. In band/repeat run fresh seed **43105** identical command/out `vstop_confirm2` (4 000 pooled);
adopt only if combined 8 000 pooled >=52.0 % and combined 95 % CI low >50.0 % (both seeds recorded, gap<=5, 0 failed),
else NULL. On PASS fresh-seed confirm **43110** (`vstop_final_confirm`, same command, `--seed 43110`, 4 000 pooled)
must also reach pooled >=52.0 % and CI low >50.0 %.
7. **Anchors on PASS** (no deploy/push/main/served edit; nominal baselines 58.6 %/43.24 % under zero-consistency
shared stop-id fix; if preflight `baseline_mode` nonzero branch, historical baselines stale, re-run/report under fixed
build without stale comparison):
   - NETWORK 4k seed **18101**, out `C:/ares/tmp/coplan23/net_vstop.json`:
```
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_vstop --games 4000 --seed 18101 --out C:/ares/tmp/coplan23/net_vstop.json
```
   - Champion-brick anchor 4 000 games/direction seed **0** (forward strict no `--gate-off`, reverse ruler-side
     `--gate-off` only as L765 declares):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_vstop:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --members zero_world_vstop=C:/ares/bundles/zero_world_vstop/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan23/champ_vstop_fwd
py -3 ml/league_run.py --axis bundle --pairs champion_nosell_l5:zero_world_vstop --games 4000 --concurrency 12 --seed 0 --gate-off --members champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models,zero_world_vstop=C:/ares/bundles/zero_world_vstop/models --out C:/ares/tmp/coplan23/champ_vstop_rev
```
Record 0 failed, forward/reverse/pooled/gap, engine build/classpath hash.

## 4. Stage table, clock, disk/retention, no-silent-no-op, what NOT to do

**Clock:** declared box **6 h total for Stages 0-4 plus post-PASS confirm+anchors**, origin
`C:/ares/tmp/coplan23/plan_start.txt`. Nominal: Stage 0 0:00-0:15; Stage 1 0:15-2:00 (hard box 2:00); Stage 2
2:00-2:30 (collection time-box 10 min, probe ~2 min); Stage 3 2:30-3:15; Stage 4 bundle/gate/liveness/RANDOM/pilot
cell 3:15-4:30 (pilot cell time-box 45 min); confirm/anchors 4:30-5:45 (start confirm only if pilot GO and elapsed
<=5:15; do not start confirm/anchors without ~75 min left; hand remainder to next signed step if box ends). One cell
at a time; no generation/training during a cell. If Stage 2 filter rejects, Stage 3 screen NO_GO, Stage 4
liveness/RANDOM/gate fails, or pilot PILOT_STOP: stop, archive, no confirm, hand §6.

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.4 GiB); targets absent; zero_world RUN exact 16 flags (symmetric=true) & model hashes vs coplan20; policy 14 heads; STANDARD_ACTION meta; coplan22 preflight zero branch; zero_world stored commit fb944acb vs HEAD 3b760eeb recorded; packs/names read-only; no JVM; plan_start | existing Java/Python suites (incl. updated `test_parent_stop_preflight.py`) pass; `mvn compile` exit0; assertions fail loud |
| 1 Java+Python matched V-STOP instruments/tests | 0:15-2:00 | `OnePlySearch.diagnosticMatchedStopScore` read-only (no live call); new `VStopLabelCollector` + `SelfPlayMain --mode vstop` using SearchScores.peek, matched label gap<0, exclusion/accounting contract, failed-candidate mirroring; update `ml/parent_stop_preflight.py` prefixes coplan22+coplan23 + tests; new `ml/vstop_common.py`, `vstop_collect.py`, `vstop_probe.py`, `train_vstop_policy.py`, `vstop_screen.py`, `vstop_liveness_check.py` + tests; existing stop-gate tests/source guard kept | Java compile + targeted suite exit0; new + existing Python suites pass; no model/layout/pom/system.properties edit; no live behavior change |
| 2 label collect + probe/filter | 2:00-2:30 | `vstop_collect.py ... --out C:/ares/tmp/coplan23/vstop_labels.json --games 200 --threads 14 --seed 43100`; `vstop_probe.py ... --out .../vstop_probe.json`; archive logs/JSON actual bytes | collector exit0 rows>=6000, exact flags/log/all counters, missing/invalid/mismatch=0, excluded deployed STOP rate<=tol, identities exact; probe exit0 GO or exit1 VOID/exit3 FILTER_REJECT; contrast total n_stop>=100,n_act>=100,share[0.01,0.85], per-split TRAIN/VAL/TEST n_stop>=20,n_act>=20, rows>=500 each; no post-hoc tuning |
| 3 train + held-out fidelity screen | 2:30-3:15 | `train_vstop_policy.py ... --out C:/ares/runs/zero_world_vstop/policy --seed 1 --epochs 10 --lr 1e-3 --weight-decay 1e-2 --batch 64`; `vstop_screen.py ... --out .../vstop_screen.json` | trainer exit0, staging atomic, parent VAL STOP rate<=tol, metadata preserved, 13 heads byte-identical, prev9, frozen buffers, vstop_metrics schema + DONE, no ce_metrics, forward<=1e-4; screen full metrics schema/hash/manifest/head/buffer/MODEL_INFO/val-loss recompute; GO iff val loss<parent, stop_rate[.02,.50], n_pred>=20, precision>=max(.50,p_v+.10), recall>=.20, F1>=.25, flips>=20, parent TEST STOP rate<=tol; VOID1/NO_GO3/GO0 |
| 4 bundle/gate/liveness/RANDOM/pilot cell | 3:15-4:30 | bundle `zero_world_vstop` (only STANDARD_ACTION head changed; exact 16 flags; zero_world untouched; base commit/diff/build/classpath recorded); `brick_gate.py ... served_net1282 --lineage-cycle 9 --champion 2026-12-12_ach1282/models`; `parent_stop_preflight.py` candidate 50 games seed42100 -> `vstop_liveness.json` + `vstop_liveness_check.py`; `bundle_vs_network.py --opponent RANDOM` 200 games seed43102 candidate+base; `league_run.py --axis bundle --pairs zero_world_vstop:zero_world --swap --games 1000 --seed 43103 ... --out .../vstop_pilot_cell` | gate exit0 COMPARABLE no extra-mask/gate-off; liveness checker exit0 top-level eligibleMenus>0, parentStop0Menus>0, deployedStop0Menus>0, countGe2Menus>0; RANDOM within 5 pts (ceiling bug sanity only); pilot gates comparable/net [3,3]/0 failed/gap<=5/same classpath; GO_TO_CONFIRM iff pooled>=50.5 & CI low>48.0 (weak screen); else PILOT_STOP no closure |
| 5 confirm/anchors (PASS only) | 4:30-5:45 | confirm seed43104 4k pooled strict no gate-off; band seed43105 combined8k; fresh confirm seed43110 4k; NETWORK 4k seed18101; champion fwd/rev 4k/dir seed0 reverse ruler-side gate-off only | PASS>=52.0 & CI low>50.0; NULL<51.5; band/repeat exact combined criterion; fresh confirm same; 0 failed/gap<=5; anchors recorded with build/classpath; no deploy/push |

**Disk/retention.** No raw corpus, pack, merge or temp mix; only new data `vstop_labels.json` (expected ~100-150 MB;
record actual bytes) plus logs/JSON/meta under `C:/ares/tmp/coplan23/`, one run
`C:/ares/runs/zero_world_vstop/policy` (<50 MB, staging cleaned on failure), bundle copy (<50 MB). C: free
~187.4 GiB virtually unchanged (keep >180 GiB); no deletion of models/bundles/live packs; keep labels/logs/JSONs/meta
as evidence; no D: writes (names file D: read-only); no `system.properties`/pom edits. If any space refusal: run
`py -3 ml/disk_audit.py` first; never shrink the experiment; never delete models/bundles/live packs.

**No-silent-no-op table.** `OnePlySearch.diagnosticMatchedStopScore` read-only matched symmetric STOP score (no
live call; tests pin search unchanged); `VStopLabelCollector`/`--mode vstop` validates args/out, reads
`SearchScores.peek` (missing/NaN/+Inf/duplicate STOP/wrong width loud), accepts finite or `-Infinity`, mirrors
strict-`>` first-max, counts/excludes unscored and deployed-STOP0 rows with exact identity, counts/validates expected
deployed index, emits all counters and deterministic rows; `parent_stop_preflight.py` accepts canonical coplan22/
coplan23 outputs and tests both/refusals; `vstop_collect.py` validates exact 16 flags (only haltOnOutOfMemory extra),
no generator/unexpected keys, one-ply/models14 exact path/vstop mode/log-all-counter cross-check/JSON schema/
tolerance, C:-only no-overwrite incl. meta; `vstop_probe.py` imports `vstop_common`, validates names, splits,
per-split floors, exact VOID/FILTER/GO, no torch; `train_vstop_policy.py` exact hyperparams, masked loss, matched
labels, VAL-only selection, VAL parent STOP tolerance, frozen buffers, metadata, 13 heads, truthful MODEL_INFO/
vstop_metrics schema/DONE, atomic staging; `vstop_screen.py` full metrics schema/hash/manifest/head/buffer/val-loss
recompute, actual first-max predictions, fidelity bars, tolerance-consistent parent STOP, VOID/NO_GO/GO;
`vstop_liveness_check.py` requires top-level count>=2 STOP0 liveness; bundle/gate/cell/confirm/anchors exact flags,
same compiled build/classpath, liveness/no-op guard.

**What NOT to do.** No new deployed V-gate/threshold flag or hand-written rule; no direct V-gate substitution without
explicit owner sign; no claiming raw gap is V preference or teacher validity; no changing gap threshold0, split
arithmetic, games=200/seed=43100, probe floors, loss/lr/epochs/batch/seed, fidelity bars, pilot bar or confirm rule
after seeing data; no post-hoc strata; no fitting/validating on same games; no TEST for epoch/split selection; no raw
random forced-STOP imitation; no K=16 terminal-margin repeat; no champion/NETWORK games/models/data/teacher/corpus
(fixed rulers only after PASS); no external opponent corpus; no edits to `zero_world`/served/`main`; no deleting
models/bundles/live packs; no D: writes; no multiple cells at once; no generation/training during a cell; no
`--gate-off`/`--extra-mask` on candidate cell (confirm strict no gate-off; reverse champion anchor uses ruler-side
`--gate-off` only as L765 declares); no `--overwrite`; no reverting pre-existing dirty worktree items; no ledger
edits by co-planner; no deploy/push; no closure endpoint.

## 5. What a PASS licenses, attribution, and what NO_GO/NULL closes (METHOD 12)

- **PASS** (probe GO + fidelity screen GO + 50-game liveness + pilot GO_TO_CONFIRM + confirm PASS + fresh confirm
  PASS; anchors recorded under same compiled build): a one-head `STANDARD_ACTION` policy fine-tune trained on dense
  live matched-symmetric V-STOP labels (V(stop) vs V(best non-STOP) on one symmetric scale, strict gap<0) learns to
  take STOP on live `STANDARD_ACTION` count>=2 menus and gives a stronger one-brick `zero_world_vstop` player under
  the already-shared stop-id parity fix. Candidate bundle frozen as evidence, not deployed/pushed/served; keep labels/
  probe/screen JSON/logs/run/bundle as provenance; never delete models/bundles. **Attribution caveat:** labels are
  deterministic current-V decision-state-vs-afterstate comparisons (matched symmetric; afterstate/decision-state
  shift bias remains), not terminal counterfactual margins and not ground truth; PASS attributes play difference to
  the fine-tuned STANDARD_ACTION head relative to parent under same corrected compiled classes, not to hand rules,
  other heads, value/phase/corpus changes, global equilibrium, or calibrated probability; blue diagnostic and raw
  gap reported separately. Self-play only.
- **FILTER_REJECT at Stage 2 (exit3)** closes this live matched-V-gap label distribution on 200 self-play games seed
  43100 (degenerate/one-class/insufficient contrast); no trainer/bundle/cell; archive, hand §6. Not closure of
  learning STOP or other teachers/thresholds (different threshold is fresh signed plan).
- **NO_GO at Stage 3 fidelity screen (exit3)** closes this **binary logistic pair-loss one-head STANDARD_ACTION
  fine-tune recipe** (matched gap<0 labels, epochs10 lr1e-3 wd1e-2 batch64 seed1, fidelity bars); no bundle/gate/cell;
  keep run output; hand §6. It does not test the direct V-STOP search gate (owner sign required) and does not close
  the matched-gap teacher for different loss/consumer; fresh signed plan needed.
- **PILOT_STOP at Stage 4** closes this candidate policy-head variant at weak 2k screen; no confirm/anchors; archive,
  hand §6. **NULL, band/repeat fail combined8k, confirm fail, or fresh-confirm fail** closes `zero_world_vstop`
  candidate (labels seed43100, fine-tune seed1) on zero_world under shared fixed build; no post-NULL retuning, keep
  labels/run/bundle frozen, hand §6. Never present closure as endpoint.

## 6. RULE ZERO hand-over (ranked concrete next strength attempts; never "closed, therefore done")

1. **Blue stop gate via matched V-gap teacher (`PERFORM_BLUE_ACTION`, STOP 65535):** use blue raw+matched gap
   diagnostic already captured; if ranked/non-degenerate, fresh signed plan fine-tunes blue head with same
   label/probe/fidelity/cell ladder (parent never STOPs count>=2: 0/34 899 preflight), under same scale caveat.
2. **Direct V-STOP search gate (owner sign required - constraint change: new deployed behavior flag/hand-written
   mechanism):** if policy-teacher screen/cell fails but diagnostic shows clean matched gap, separately signed plan
   adds one generic `OnePlySearch` stop threshold using `bestActScore - matchedStopScore` (pre-register threshold 0 or
   measured margin, loud no-op tests, 50-game liveness, 2k/4k cell); prior low-moderate (L95/L606, METHOD 1).
3. **Better STOP label estimator with lower variance / outcome validity:** shorter-horizon paired outcome
   (next-phase/one-round margin) or larger-K variance-reduced paired labels sized from round-22 noise (state sd4.45,
   r-0.056; recompute power honestly), or listwise/soft-margin STOP-vs-max-nonSTOP loss; each fresh signed plan with
   reliability/gap probe and no post-hoc threshold shopping.
4. **Search-amplified LABEL teacher (one amplifier as teacher, not deployed):** 1 000-game divergence/liveness +
   paired teacher-quality pre-screen requiring held-out precision/expected-gain bars before any 18k corpus/pack/merge;
   prior low (amplifiers null as players, round-18 listwise NO_GO L791).
5. **Fresh own-play corpus / architecture / recurrence / coherent all-member masks:** own-play refresh +1.4 closed,
   L792/L793 rejects; single-brick true-mask nulls (L787-L790); history/sequence NO-GO (L771/L776); recurrence
   multi-day; prior low, fresh signed plan + disk/retention decision.
6. **Explicit owner-constraint change:** self-play-only stands (L769); new teacher/data source (champion/NETWORK
   laboratory only, not deployed corpus), external data, lower-variance ruler, or owner-approved larger compute
   budget is a proposal with cost, not unilateral; never an endpoint.

## The one number

**0** - the number of `STANDARD_ACTION` count>=2 STOP0 choices in the parent policy's training data under the old
stop-id bug; and **0/25 283** parent STOP0 argmax in the 500-game live preflight (upper95 1.1848e-4; a bound, not
proof of zero). Raw `bestOfStop` vs symmetric candidate scores is a known mixed scale, so the primary uses a new
read-only matched symmetric STOP score (`symmetricScore(stopObs, buildPublic(game, other))`), labels `labelStop` iff
`bestActScore - matchedStopScore < 0` (strict, tie ACT), excludes and counts unscored/deployed-STOP0 rows with
tolerance-consistent identities, trains only the existing `STANDARD_ACTION` head, gates on non-trivial held-out
precision/recall/F1/flip fidelity (not just fitting), verifies real count>=2 liveness, then tests in a weak 2k screen
and a locked 4k confirm/anchors; every rejection names the next attempt and the direct V-STOP search gate needs
owner sign. Self-play only; no champion/NETWORK data/teacher/corpus; no external corpus; no hand-written deployed
rules; no model/bundle deletion; no D: writes; no closure as endpoint.
