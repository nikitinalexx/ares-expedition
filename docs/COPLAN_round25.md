# COPLAN round 25 (revised after Review 56) - the zero lineage: a read-only LIVE DECISION-VALUE AUDIT (per-type search confidence/override profile + standalone critic cue-monotonicity and calibration audit) with a pre-registered target-selection rule, 16/12

Co-planner proposal for the adversarial critic, revision of `docs/COPLAN_round25.md` after Review 56
(`docs/reviews/critic_coplan_round25.md`; every blocking/required change §G1-10 and the detailed A-F fixes are
incorporated below). This plan is built jointly for round 25 under the owner's self-play-only,
new-information-first, pilot/filter-before-spend rules and the owner's steer that same-data tweaks are exhausted.
No code, ledger, cell, generation or training was edited or started by the co-planner; this file is the only write.
Per Review 56, Stage 0 may proceed; Stages 1-2 as revised below require the critic's sign-off on this revision.

Read for this plan: `docs/WHAT_IS_TRUE.md`, `docs/METHOD.md`, `docs/DESIGN.md`, `docs/NOW.md`,
`docs/COPLAN_round22.md`, `docs/COPLAN_round23.md`, `docs/COPLAN_round24.md`,
`docs/reviews/critic_coplan_round24.md`, `docs/reviews/critic_coplan_round25.md`, ledger rows L762-L797 (especially
L787-L797), and read-only code/artefacts: `OnePlySearch.java` (`search`, `rankThis`, `stopIdOf`, `symmetricScore`,
`logit`, `aggregate`, `chooseCorporation`, `choosePayment`, `rankBuildSlot`, `rankBlueSlot`), `SearchScores.java`,
`AgentDecisionService.java`, `NeuralPolicy.java`, `MlpValueModel.java`, `ObservationBuilder.java` (`names`, `scales`),
`ParentStopPrevalence.java`, `RelabelGreedy.java`, `SelfPlayMain.java`, `BlueActionDecisions.java`,
`ml/{parent_stop_preflight.py,vstop_common.py,gen_corpus.py,critic_probe.py,train_value.py,channel_exchange.py,
brick_gate.py,comparable.py}`; `C:/ares/bundles/zero_world/{RUN.json,models/*/model.json,weights.bin}`;
`C:/ares/pack/{cycle8,world_ps0}/manifest.json`; `D:/ares/tmp/names_2026-12a.json` (read-only); frozen coplan22/23/24
artefacts (read-only). Disk read-only check `py -3 ml/disk_audit.py`: free C: 187.2 GiB.

**Withdrawn / refused before writing:** a V-gap STOP teacher retrain, KD repair, or any new deployed hand-written
gate/rule (round 24 refuted the V-gap STOP teacher on the existing paired outcomes: L797 FILTER_REJECT). No training,
generation, pack, bundle, or cell is in this plan. **No champion/NETWORK/served inputs in this round** (the analyzer
refuses every pack except `C:/ares/pack/cycle8,C:/ares/pack/world_ps0`; the later gate/ruler use in §6.1 is only in a
separate signed plan and is never teacher/corpus). **No-endless-analysis boundary:** exactly one profile run and one
audit run inside the 4 h box; no post-hoc threshold/cue/seed tuning; if `AUDIT_NO_TARGET` fires, the next action is
one of the named concrete attempts in §6 (or a priced constraint-change proposal), **not another audit-only round**.

## 1. State read, new information, mechanism, prior

1. **Best and rulers unchanged.** `zero_world` (zero lineage cycle 9, exact 16 flags with `symmetric=true`,
   `pairs=true`, `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`, `junkMargin=117`, `determinize=true`,
   `determinizeSamples=1`, `sell=false`, 13 search types) is **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (L762) and
   **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765); served champion 66.3 %. Search carries:
   as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). The zero lineage's own-play ladder is saturated at cycle 8/9
   (L747), the world hand-over paid twice then saturated (L749/L754/L758), the contested-economy and league corpora
   failed their pre-registered value pilots (L764/L766/L792/L793), the policy brick is not the lever (L763/L791), and
   the single-brick true-mask variants are NULL (L787-L790). Recent nulls: policy listwise distillation NO_GO L791;
   forced-STOP corpus FILTER_REJECT L792; league corpus FILTER_REJECT L793; paired STOP/ACT outcome labels
   FILTER_REJECT L794/L795; round-23 matched V-gap STOP teacher: high-fidelity head (precision .736, recall .757,
   F1 .746), real deployed STOP0 3 016/5 416 = 55.7 % on liveness, **2 000-game pilot PILOT_STOP 48.70 %** vs
   `zero_world` (L796); round-24 exact replay of the 240 paired K=16 states + validator **FILTER_REJECT** L797:
   `mu_stop -0.295` vs `mu_act +0.617`, diff `-0.912` [bootstrap CI -2.104, +0.259], matched-gap/outcome Spearman
   -0.036, AUC 0.488, sign agreement 0.525. So the V-gap STOP teacher is not outcome-validated and is abandoned here.
2. **The live structure of this player (corrected per Review 56 §B.2/B.3).** Under `zero_world`'s exact flags
   (`rank=true`, empty `policyChoice`, empty `fullTypes`, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN`,
   `symmetric=true`):
   - `SearchScores.put` is called **only inside `OnePlySearch.search()`** (line 2858), after scoring and before the
     `rankThis` early returns.
   - `PICK_CORPORATION`, `BUILD_PAYMENT`, `BUILD_INPUT`, `BLUE_INPUT` are ranked live by **dedicated paths** that
     bypass `search()`/`SearchScores`: `AgentDecisionService.pickCorporation` calls `onePlySearch.chooseCorporation`
     (count>=2 menus ranked across afterstates even with `corpPlayout=false`); `playBuildCard` calls
     `onePlySearch.choosePayment`; `rankBuildSlot`/`rankBlueSlot` return a best index for `choices.size()>=2`, passed
     into `choose(..., searched)` which skips `choose -> search()`. Their profile `SearchScores` are **fallback-only**
     (only where the dedicated ranker returned -1 and the search path ran). Locked set:
     `DIRECT_PATH_TYPES = {PICK_CORPORATION, BUILD_PAYMENT, BUILD_INPUT, BLUE_INPUT}`.
   - The remaining nine types (`SEARCH_PATH_TYPES = PROFILE_TYPES - DIRECT_PATH_TYPES`:
     `BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,
     SELL_CARDS_LAST_ROUND,MULLIGAN`) go through `choose -> onePlySearch.choose -> search()` (modulo `scored==0`,
     `PERFORM_BLUE_ACTION` `guaranteedActions.freeBlueAction` returning before `choose`, and `heuristicPhase` only
     under `APPLY_TO_AGENT`/AGENT_V2, false for `zero_world` AGENT/AGENT). `SELL_CARDS` is expected absent because
     `AgentDecisionService.sell()` returns `List.of()` when `sell=false`.
   - Under `rankThis`, for non-STOP policy argmaxes `search()` returns the V-best non-STOP `bestCard`; the policy
     heads for non-STOP ordering are **behaviourally inert** on search-path types. The policy matters only as a STOP
     gate on the stop-bearing types, and the engine's `guaranteedActions.freeBlueAction` can still act before `choose`
     on blue menus.
   - **Exact STOP-id table (locked, shared by Java/Python/tests):**
     `STOP_ID_BY_TYPE = {STANDARD_ACTION:0, BUILD_CARD:65535, PERFORM_BLUE_ACTION:65535, SELL_CARDS:65535,
     SELL_CARDS_LAST_ROUND:65535, MULLIGAN:65535}`; the other seven types have **no STOP id in this counter**.
     (Note `OnePlySearch.stopIdOf(type)` as a scoring helper returns 0 for `STANDARD_ACTION` and 65535 for every other
     type; that helper is not a claim that every type has a STOP candidate. `BUILD_INPUT`/`BLUE_INPUT` carry separate
     internal slot stop ids `0xFFF7`/`0xFFF8` (65527/65528) which are explicitly **not** counted as STOP in this
     audit.) STOP counters are counted on **count>=2 menus only**; count==1 STOP-only menus are in `count1Menus`.
3. **What is genuinely new, what the audit is, and its honest limits.** Round 25 is a **read-only/offline live
   decision-value audit** with two pre-registered modules and a locked target-selection rule:
   - **Module A (new live read-only data): `DecisionProfileDiagnostic` + `SelfPlayMain --mode decprofile`** on 200
     `zero_world` self-play games (seed 45100). It records, per decision type and turn band, live menu mass
     (count>=2 menus/game), the `SearchScores` top1-top2 gap where `search()` published scores (gap <= 50
     milli-score units = 1.0 margin point is a "low-confidence" menu), policy-vs-deployed override rates, STOP
     availability/deployed STOP rates for the six STOP-bearing types, and `selectionPath`/ranked coverage. Direct-path
     types are classified and reported separately (`directPathMenus`, fallback-only `rankedMenus`/`unrankedMenus`);
     they are excluded from Gate C's `rankedMenus==0` rule and from Gate B headroom. No live decision is changed; the
     diagnostic adds no playouts (the existing `zero_world` search's configured phase/mulligan playouts stay
     unchanged); never forces; no DecisionLogs.
   - **Module B (offline critic audit on existing zero-lineage self-play packs only): `decision_value_audit.py`** on
     `C:/ares/pack/cycle8` and `C:/ares/pack/world_ps0` (both zero-lineage self-play, read-only; **no**
     champion/NETWORK/served data or pack, not even the foreign `served_net1282` ruler pack).
     **Module B is a standalone critic function audit on decision-state observations, not the live search score.**
     The packs contain only the decision-maker's observation (no opponent-public observation and no candidate
     afterstate), so `forward(row)` is a standalone decision-state forward pass, not the live search's candidate score.
     Under `zero_world` (`symmetric=true`, `opponentWeight=1`), live non-STOP search scores candidates as
     `symmetricScore(mine, oppPublic) = mean_over_nets((logit(mine) - logit(oppPublic)) * 0.5)`; `PICK_PHASE` uses the
     dedicated `phase` net and `MULLIGAN` uses the dedicated `mulligan` net (`OnePlySearch.choose`), not the value
     trio. Accordingly: (i) cue-monotonicity Gate A is a **standalone value-trio function-sensitivity screen** on
     decision-state rows from the 10 sampled types where the trio is the assigned critic (all present types except
     `PICK_PHASE` and `MULLIGAN`; `SELL_CARDS` is absent under sell=false) — it does not by itself claim live
     symmetric-search mispricing; (ii) the calibration/ranking map is computed with the **assigned critic per type**
     (equal-weight mean of `value_1..3` for the 10 types, `phase` for `PICK_PHASE`, `mulligan` for `MULLIGAN`; all
     four nets hash-verified), labelled `critic_model`, and is descriptive only; (iii) a Gate A firing licenses only a
     held-out-pre-screened cue-repair pilot whose own offline/live gates decide.
     **In-sample disclosure (required, at §1.3, Gate A and §5):** `cycle8` is training data for at least one member
     (`value_2` on `c_v8`/cycle8) and `world_ps0` is part of `world_c8` (`world_ps0` 18k + own-play c8 36k) used to
     train `value_3`/`phase` (verify exact member corpus lineage in Stage 0 and record it); both packs are
     zero-lineage training packs for at least one member. The calibration/R2 map and cue sensitivities are therefore
     **in-sample descriptive function audit**, never generalization evidence; in-sample R2/AUC is not used for or
     against target selection.
   - **Locked target-selection rule** (pre-registered in §3.2c): outcome is one of `AUDIT_COVERAGE_DEFECT` (dead
     exercised type or missing `SearchScores` coverage on a search-path type; fix first), `AUDIT_TARGET_CUE` (standalone
     trio cue defect; next plan = held-out-pre-screened counterfactual-twin/data repair), `AUDIT_TARGET_TYPE` (live
     thin-margin/high-frequency search-path decision type; next plan = type-focused label/teacher/value pilot), or
     `AUDIT_NO_TARGET` (no gate fires; archive + RULE ZERO handover; no second audit-only round). The audit itself is
     the cheap falsifier/generator of new information; it does not train, generate, or run a cell.
4. **Why this is the best next step against the record.** The last four rounds were new distribution/label pilots
   that all failed their own cheap screens (L792-L797), and the policy/STOP/gate axes on `zero_world` are either
   closed by measurement or not outcome-valid. The remaining gap to the served bricks (6.76 points, L765; 7-8 points
   vs NETWORK) is distributed across whole-bundle history, not a single transplantable brick (L767/L768: champion trio
   47.89, phase donor 51.51/51.84 below bar, policy donor 50.65), so another blind retrain would circle a known-null
   cell. A read-only audit is the cheapest way to create **new decision-level information** (where live `SearchScores`
   ranking is uncertain, whether coverage is missing on search-path types, which cues are suspicious in the standalone
   critic function), stays inside self-play-only and pure-Java-inference constraints, has no generation/training/cell
   spend, and produces a pre-registered named next experiment for either outcome. **Honest risk:** if
   `AUDIT_NO_TARGET` fires, this round produces no candidate; that is stated plainly and handed to the ranked RULE ZERO
   attempts in §6, not presented as an endpoint and not followed by another audit-only round.
5. **Prior: moderate for information value, low for a guaranteed strength gain this round.** Positive: the live
   policy/STOP/free-action structure implies the V/phase ranking now carries essentially all non-STOP decisions on the
   search path and the deployed policy is inert there; the new live profile has never been measured on `zero_world`;
   the zero-lineage nets' rule-monotone cues have never been audited. Negative: the zero-lineage nets may be well
   calibrated; static offline metrics do not order players (L703); a diagnostic can return `AUDIT_NO_TARGET`; both
   packs are in-sample for at least one member. The plan is designed so the expensive step (training/cell) is only
   ever proposed in a next signed plan, never hidden here.

## 2. Ranked alternatives

| # | candidate | new information / mechanism / evidence | cost / prior | verdict |
|---|---|---|---|---|
| **1** | **Read-only Live Decision-Value Audit: `DecisionProfileDiagnostic --mode decprofile` (200 self-play games seed 45100) + `decision_value_audit.py` (standalone critic cue monotonicity + assigned-critic calibration on `cycle8`/`world_ps0`) + locked target rule (THIS PLAN)** | New live per-type search-confidence/override/ranked-coverage data on `zero_world` with direct-path classification; new standalone value-trio cue-sensitivity map on self-play packs; pre-registered gate names either a cue-repair, a type-focused, a coverage-fix, or a no-target RULE ZERO next step. No training/generation/cell; C: only; pure read-only. | Stage 0 15 min; instruments+tests ~2 h; runs ~5-10 min; artifacts <20 MB; **prior moderate for information, low for this-round strength** | **PRIMARY.** Cheapest new-information experiment; exits cleanly from the exhausted same-data/STOP cells; every outcome names the next attempt. |
| **2** | **Blue STOP gate outcome validation (`PERFORM_BLUE_ACTION` STOP 65535)** | New live decision target: parent policy never STOPs count>=2 blue menus (preflight 34,899 eligible, STOP 0). But `blueAction` runs `guaranteedActions.freeBlueAction` BEFORE `choose`, so policy STOP cannot stop guaranteed free actions and a `Force`-hook replay can fail to fire on those states; harness needs `PERFORM_BLUE_ACTION` support (stop 65535, width `CardFeatures.LENGTH`) and eligibility excluding free-action paths. Paired terminal outcome labels carry the same noise as round 22 (`sd ~4.5`, sign agreement .371) and the V-gap teacher is refuted (L797). | ~1.5-2 h harness+tests + 240xK16 pilot ~40 min + conditional retrain/gate/cell 2-3 h; **prior low-moderate** | Not primary: another STOP cell with a known noisy label and an engine free-action interaction; named RULE ZERO attempt after this audit or owner priority. |
| **3** | **Search-amplified LABEL teacher with pre-registered teacher-quality paired screen first** (e.g., K>1 determinization/deeper teacher) | Tests whether an amplifier beats the deployed action on shared worlds before any student. But: no live consumer for non-STOP policy heads (`rankThis` makes them inert), listwise/policy distillation NO_GO (L791), search-as-teacher fixed point (METHOD 17), deployed search flags null (determinizeSamples=4 L768, playoutExtra L768, corpPlayout L773, pairsTop=3 L778, bluePairs L784, horizon L715, tree closed by cost L597/L610), and paired ordering needs huge K (L615/L716/L717). | 2-4 h instrument + screen; **prior low** | Named RULE ZERO attempt only if a valid live consumer is named (STOP/blue or a down-stream value check), not primary. |
| **4** | **Direct cue/twin repair for a guessed cue** (e.g., pre-emptively twin a milestone/score cue) | The Austellar twins worked once (L631/L632) because the cue was measured wrong-signed; without an audit there is no evidence which zero-world cue is suspicious. A blind twin retrain is a same-data tweak with no mechanism. `train_value --token-twins` is Austellar-specific; any generic cue-twins trainer is new code and an offline/live pilot. | 2-3 h; **prior low without audit evidence** | Demoted to the conditional next step if Gate A (`AUDIT_TARGET_CUE`) fires; not primary. |
| **5** | **Value/critic afterstate scale repair / separate stop-state value; target/architecture/true-mask recurrence variants** | Afterstates-as-training-rows already tested and null/negative (`after4` V6 L226); `projectBuilds` null (L600); target aim (clip/myscore/TD) closed; true-mask single-brick nulls L787-L790; history/sequence NO-GO L771/L776; set/attention encoder NO-GO L782; action token no gain L781. | 2 h-multi-day; **prior low** | Not primary; keep named in RULE ZERO only with new pilot evidence. |
| **6** | **Fresh self-play corpus/world/league or policy listwise distill** | Own-play ladder saturated L747; world lever exhausted L758; `zero_econ_s0` L766, forced-STOP/league corpus pilots failed pre-screens L792/L793; policy distill NO_GO L791; exploration null L653. Owner steer: no chronic fresh-corpus treadmill. | multi-hour; **prior low** | Not primary; named only as low-prior attempt with a new mechanism and offline pre-screen. |
| **7** | **Explicit owner constraint change (data source / teacher / ruler / compute)** | Self-play-only stands; owner declined champion/NETWORK teacher/corpus (L769); owner's own games not re-proposed; ruler below ~1 point does not exist (L703, sequential ruler exists L779). A priced proposal (e.g., a large-K counterfactual teacher budget, ~4 days; or a new data source) requires owner sign. | Proposal with cost/sign; **no unilateral prior** | Never an endpoint; named in RULE ZERO when the in-constraint audit returns no target. |

## 3. Locked primary design

### 3.1 Stage 0 - read-only preflight (0:00-0:15; C: only; may proceed per Review 56)

- Run `py -3 ml/disk_audit.py`; record free GiB (expected ~187.2 GiB; live packs `cycle8`, `world_ps0`, `seed_zero`,
  `served_net1282` unchanged; no deletion; no D: writes). Write plan clock origin
  `C:/ares/tmp/coplan25/plan_start.txt`.
- Confirm absent immediately before every later writer (out, `.log`, `.log.meta.json`, run log, dirs):
  `C:/ares/tmp/coplan25` and under it `decision_profile.json/.log/.log.meta.json`, `decision_profile_run.log`,
  `audit_report.json/.log/.log.meta.json`, `audit_run.log`; also `audit_preflight.json/.log`. Do not write into frozen
  `C:/ares/tmp/coplan21/`, `coplan22/`, `coplan23/`, `coplan24/`.
- Confirm `C:/ares/bundles/zero_world/RUN.json` exact 16-key flag set (12 non-model + 4 model-path) with no
  generator/explore/opponent/noSwap/phaseProfile/prefer/policyChoice/fullTypes/stopMargin/mustBuild/rank overrides:
  `ares.agent.search=oneply`, `search.symmetric=true`, `search.pairs=true`, `search.phasePlayout=true`,
  `search.playout=MULLIGAN`, `search.junkGate=MULLIGAN`, `search.junkMargin=117`, `search.determinize=true`,
  `search.determinizeSamples=1`, `search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,
  DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN`,
  `ares.obs.layout=2026-12a`, `ares.agent.sell=false`, plus `ares.agent.models`, `ares.agent.valueModel`,
  `ares.agent.valueModel.phase`, `ares.agent.valueModel.mulligan`.
- **Model identity - separate the two hash kinds (Review 56 §A.3):**
  1. **Canonical tree hash** (the 16-char values used in prior preflight): `sha256` over the concatenation, in sorted
     walk order (sorted `dirs` and `files`), of each file's relative path from the model directory with forward
     slashes (`utf-8`) followed by its bytes; record the first 16 hex chars (and the full 64-char digest). Expected tree
     hashes: policy `0b0b921b7f7b06f5`, value_1 `47408ad3d8dbe26a`, value_2 `7cc7ce88f97ffd06`, value_3
     `a84efd15882153b1`, phase `facae1db0518a6bf`, mulligan `7ea08f1e7264ec3a`.
  2. **Recomputed weights file SHA-256:** for every loaded model recompute `sha256(weights.bin)` and require equality
     with `model.json.weightsSha256` (64 hex chars): value_1
     `0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831`, value_2
     `18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249`, value_3
     `7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378`, phase
     `06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7`, mulligan
     `6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478`. Record both hashes in preflight/meta/tests.
  3. `value_1/2/3/phase/mulligan` `model.json`: kind `value_mlp`, obsSize 1282, hidden `[512,256]`, clip 40.0,
     weightsCount 791045, observationHash `bb5a02d3f816b7bb`; policy has 14 head dirs; `STANDARD_ACTION/model.json`
     schemaHash `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`, weightsCount 369157. Also confirm `zero_world_vstop`
     and its run frozen untouched (read-only hash check; not used by this plan).
- **Pack lineage and in-sample status verified in Stage 0 (required):** confirm `C:/ares/pack/cycle8/manifest.json` and
  `world_ps0/manifest.json`: obsSize 1282, observation hash/layout `bb5a02d3f816b7bb`/2026-12a, types present: 12 of
  the 13 search types (`SELL_CARDS` absent under sell=false, expected; `PICK_CORPORATION`/`MULLIGAN` present); cycle8
  recipe generator `C:\ares\bundles\zero_cycle7`, matchups `AGENT:AGENT_V2:1`, `sell=false`, `noSwap=true`, 36 000
  games; world_ps0 recipe generator `C:\ares\bundles\zero_cycle8`, matchups `AGENT:AGENT:1`, phase profile PS-0
  `1:0.33,2:0.38,5:0.25,4:0.03,3:0.01` rate 0.7, `sell=false`, 18 000 games -> both zero-lineage self-play packs, not
  champion/NETWORK. Record exact member training provenance where readable: `zero_world` `built_from.value` =
  `C:/ares/runs/zero_cycle7/v_c7`, `C:/ares/runs/zero_cycle8/v_c8`, `C:/ares/runs/zero_world/v_world`; `v_c8` trained
  on cycle8; `v_world`/phase trained on `world_c8` = `world_ps0` (18k) + own-play cycle8 (36k); therefore **both packs
  are in-sample training data for at least one member** (state this in every audit output/disclosure).
- Confirm names `D:/ares/tmp/names_2026-12a.json` read-only length 1282 with exact indices 727 `score:my_winning_points`,
  728 `score:opponent_winning_points`, 87 `mc`, 265 `op_mc`, 88 `plants`, 266 `op_plants`, 89 `heat`, 267 `op_heat`,
  81 `mc_income`, 259 `op_mc_income`, 79 `win_points`, 257 `op_win_points`, milestone achievement pairs at 1260-1281
  in exact order DIVERSIFIER, ENERGIZER, FARMER, LEGEND, MAGNATE, PLANNER, SPACE_BARON, TERRAFORMER, TYCOON, GARDENER,
  BUILDER (`_achievedByMe` even, `_achievedByOpponent` odd), 6 award progress pairs, and `extra:round/40` index 997.
  Confirm the `ObservationBuilder.scales()` values for the locked cue columns: `mc` 393, `op_mc` 393, `mc_income` 121,
  `op_mc_income` 121, `plants` 83, `op_plants` 83, `heat` 200, `op_heat` 200, `win_points`/`op_win_points` 100,
  score columns 727/728 raw scale 1, achievement columns 1260-1281 raw 0/1. Confirm V2 `mc_income` column is
  `player.getMcIncome() + player.getTerraformingRating()` (and `op_mc_income` likewise) - a combined income+TR cue.
- Baselines recorded nominal: 58.6 % vs NETWORK (L762), 43.24 % vs champion bricks (L765). Record truthfully: repo HEAD
  `9d3ec495`; `zero_world/RUN.json` stored commit `fb944acb` (not edited); pre-existing dirty items
  (`M ml/gen_corpus.py`, deleted `TerraformingWindowUnitsTest.java`, untracked older docs) are not ours: do not
  touch/revert/commit. No JVM/cell/training running (`Get-Process java` empty).
- Build/tests preflight: `mvn -s .mvn/settings.xml -q -DskipTests compile` (else `mvn -q -DskipTests compile`); targeted
  existing Java stop-gate/vstop/Vgap/relabel tests green; existing Python suites that do not write into frozen
  `coplan21/22/23/24` dirs green (the pre-existing `test_parent_stop_preflight.py` uses `C:/ares/tmp/coplan22` and
  `test_stop_label_collect.py` uses coplan21; do not modify them and do not run them into frozen dirs - record this
  exclusion honestly; all new suites use the non-frozen seam below). Read-only inspection only of frozen coplan
  artefacts.

### 3.2 Stage 1 - read-only instruments + tests (0:15-2:30; no training/cell/generation)

#### 3.2a Java read-only live profile `DecisionProfileDiagnostic` + `SelfPlayMain --mode decprofile`

New class `src/main/java/com/terraforming/ares/selfplay/DecisionProfileDiagnostic.java`; **no change to live
search/rankThis/engine/models/layout/flags or DecisionLogs**; mirror `ParentStopPrevalence.java` (`@Component`,
injected `GameService`, `SimulationProcessorService`, `OnePlySearch`, `NeuralPolicy`; same `newGame()` parameters:
names A/B, computers AGENT/AGENT, mulligan=true, BASE+DISCOVERY+BUFFED_CORPORATION, dummyHand=true; per-game
`new Random(gameSeed)` in `ScopedRandom.push`, `DecisionProbe.set(hook)` and restore in finally; futures submitted in
game-index order and merged in that order; `finished` check in finally).

- **Mode/CLI contract:** `SelfPlayMain` adds `case "decprofile"`; allowed args exactly
  `{"mode","out","games","threads","seed"}`; all required explicitly (no silent defaults); `games>0`, `threads>0`,
  `seed` any long; `--out` non-empty and **must not exist**. All argument validation and the `Files.exists(out)`
  refusal happen in `SelfPlayMain` **before Spring context creation / before output parent creation / before
  simulation**; loud non-zero on missing/unknown/zero/negative/non-integer/refused-out; no valid JSON on any failure;
  sentinel preserved. Diagnostic adds no playouts, no DecisionLogs, never forces, never calls `take`, never mutates
  `SearchScores`/game/models, no new deployed flag.
- **Exact constant sets (shared with Python):**
  `PROFILE_TYPES` in fixed order = `BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,
  DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN` (13).
  `DIRECT_PATH_TYPES = {PICK_CORPORATION, BUILD_PAYMENT, BUILD_INPUT, BLUE_INPUT}` (4).
  `SEARCH_PATH_TYPES` = the other 9. `STOP_TYPES`/`STOP_ID_BY_TYPE` = exact six: `STANDARD_ACTION:0`, `BUILD_CARD:65535`,
  `PERFORM_BLUE_ACTION:65535`, `SELL_CARDS:65535`, `SELL_CARDS_LAST_ROUND:65535`, `MULLIGAN:65535`; the other seven
  have no STOP id counted here (`BUILD_INPUT`/`BLUE_INPUT` internal ids `0xFFF7`/`0xFFF8` are not STOP counters).
- **Hook contract (exact decisions):**
  - Both `beforeChoice` and `afterChoice` begin with `if (inSearch.getAsBoolean()) return -1;` / return early (never
    touch pending/lastCompleted/counters for inner search-simulation decisions).
  - `beforeChoice`: if type is not in `PROFILE_TYPES`, increment `otherMenus` and return -1 (do not touch pending).
    For a profile type: if `pending != null` increment `missingAfterChoiceErrors` and throw loud ("missing afterChoice
    before next decision"). Validate `count>=1`. Compute `policyIndex = neuralPolicy.choose(decision, strong)` where
    `strong = player.getDifficulty()!=null && player.getDifficulty().isStrongAgent()` (temperature 0, strict first-max
    `pick`, no RNG, no game mutation); validate range else `invalidChoiceErrors++` and throw. Record pending decision,
    player uuid, type, turn, seat (RelabelGreedy.seatOf: A=0,B=1), count, policy index/id; return -1.
  - `afterChoice`: if type is not in `PROFILE_TYPES`, return early without touching pending/lastCompleted. For a
    profile type: if `pending == null`: if `decision == lastCompleted` throw loud duplicate afterChoice; otherwise
    throw loud non-pending afterChoice (never silently return); if decision/uuid differs from pending throw loud
    missing/invalid; validate index range else `invalidChoiceErrors++`/throw. Record deployed index/id; read
    `float[] scores = SearchScores.peek(decision)` (non-consuming, leaves scores available for a subsequent peek;
    `peek` may be null on unranked/fallback paths: count `unrankedMenus` for count>=2, no throw). If non-null: require
    `scores.length == count`, every score finite or `-Infinity` (any NaN/+Inf `nonFiniteErrors++` and throw). Compute
    `top1Index` by strict `>` first-max over candidates with finite score; `noFiniteMenus++` if none finite (no gap,
    no top1); `singleFiniteMenus++` if exactly one finite (top1 recorded, no gap); if >=2 finite compute
    `gap = (double) scores[top1] - (double) scores[top2]`, require gap >= 0 and finite, increment exact gap bucket,
    update gapSum/min/max. Count identities/denominators exactly:
    - over all menus of a type: `menus`, `count1Menus`, `countGe2Menus`; `policyArgmaxEqualsDeployedMenus` +
      `policyArgmaxDiffersDeployedMenus == menus`;
    - `rankedMenus` = count>=2 menus with published `SearchScores`; `unrankedMenus = countGe2Menus - rankedMenus`;
      `noFiniteMenus`, `singleFiniteMenus` are subsets of `rankedMenus`; gapMenus = `rankedMenus - noFiniteMenus -
      singleFiniteMenus` = sum of `gapBucketCounts`;
    - STOP counters are over **count>=2 menus only**, for the six STOP types only: `stopIdMenus` (count>=2 menu has
      that type's STOP id), `policyStopMenus`, `deployedStopMenus`, `top1StopMenus` (ranked count>=2 with finite top1
      whose top1 id is STOP); non-STOP types have all four = 0 and validator enforces 0;
    - `top1EqualsDeployedMenus`: ranked count>=2 with finite top1 and deployedIndex==top1Index;
    - `seats` `{"0":..,"1":..}` and `turnBands` `{"turn_le_8":..,"turn_9_14":..,"turn_ge_15":..}` over menus;
    - `STANDARD_ACTION` only: `policyArgmaxIdHistogram`, `deployedIdHistogram` (id -> count over count>=2 menus).
    - exact gap buckets (double, inclusive 0_50): `lt0` (should be 0), `0_50` `0 <= gap <= 50`, `50_100`
      `50 < gap <= 100`, `100_250`, `250_500`, `500_1000`, `gt1000`; `gapSum/gapMin/gapMax` JSON number when gapMenus>0,
      else JSON **null** (never NaN/Inf). `lowConfMenus` is exactly `gapBucketCounts["0_50"]`.
  - Clear pending, set `lastCompleted`, merge per-game stats in game-index order. `finish()` throws loud if pending
    non-null (`missingAfterChoiceErrors`).
- **Selection path fields and counters:** each `byType[type]` includes `"selectionPath":"search"|"direct"`;
  `DIRECT_PATH_TYPES` have `"direct"` and their `rankedMenus`/`unrankedMenus` are explicitly **fallback-only**
  `SearchScores` publication (the dedicated ranker's live gap is not in `SearchScores` and is not measured here; no
  dedicated-path hook is added in this round). Top-level counters include `totalMenus`, `otherMenus`,
  `countGe2Menus`, `searchPublishedMenus` (count>=2 menus with published scores on search-path types),
  `directPathMenus` (count>=2 menus on direct-path types), `rankedMenus`, `unrankedMenus`, `noFiniteMenus`,
  `singleFiniteMenus`, `policyArgmaxMissing`, `invalidChoiceErrors`, `missingAfterChoiceErrors`, `nonFiniteErrors`.
  Identities: `totalMenus == sum(byType[t].menus)` over the 13 types; `otherMenus` separate; errors all 0 in valid
  output.
- **Output JSON exact schema:** `{"type":"decprofile","schema":"decprofile_v1","games":200,"seed":45100,
  "threads":14,"counters":{...},"byType":{"BUILD_CARD":{...},... all 13 keys in fixed order ...}}`. Exact log line:
  `[DECPROFILE] schema=decprofile_v1 games=<g> seed=<s> totalMenus=<n> otherMenus=<n> countGe2Menus=<n>
  directPathMenus=<n> searchPublishedMenus=<n> rankedMenus=<n> unrankedMenus=<n> noFiniteMenus=<n>
  singleFiniteMenus=<n> byType=BUILD_CARD{menus=..,count1=..,countGe2=..,path=search,ranked=..,unranked=..},...`.
  **Atomic output:** write JSON to a sibling temp file only after all games complete and validation passes; move
  atomically to `--out` (fallback replace) then print log; on any exception remove temp and leave `--out` absent /
  sentinel untouched; no partial JSON.
- **Liveness (VOID exit1 if failed):** `games==200`, `seed==45100`, `threads==14`; all error counters 0; identities
  exact; `totalMenus >= 20_000`, `countGe2Menus >= 10_000`; all 12 exercised types (`PROFILE_TYPES` minus
  `SELL_CARDS`) have `menus >= 100`; `SELL_CARDS` has `menus == 0` expected under `sell=false` (if `SELL_CARDS` menus
  > 0 -> VOID: flag/worktree surprise); `SELL_CARDS` row must exist with zeros; both seats `seats["0"]>0` and
  `seats["1"]>0` for every exercised type; `directPathMenus > 0`; `searchPublishedMenus > 0`; all per-type identities
  and gap-bucket boundaries validated.
- **Behavior-equivalence / non-interference tests (required):** `DecisionProfileDiagnosticTest` (no
  mocking/Assumptions skip): `inSearch` decisions ignored in both hooks; other-type decisions do not touch pending and
  increment `otherMenus` only; non-pending/duplicate afterChoice for a profile type throws loudly; one-scores-equal
  (two `peek`s return same array), no forcing/no `take`/no RNG/sentinels preserved; **behavior-equivalence on a fixed
  small seed**: game outcomes/margins/action IDs/SearchScores identical with the diagnostic hook installed vs without
  it (and no DecisionLogs emitted when the probe is installed); hook does not disable/alter the configured live
  phase/mulligan playouts; `SearchScores.peek` absent -> unranked no throw; length mismatch/NaN/+Inf loud nonzero;
  all-`-Infinity` noFinite; single finite; strict first-max tie-to-first; gap bucket boundaries 0/50/100/250/500/1000
  exact with inclusive `0 <= gap <= 50`; STOP-id table exact six vs four non-stop zeros and `SELL_CARDS`/internal
  BUILD_INPUT/BLUE_INPUT ids not counted as STOP; policy argmax validation; JSON null gapMin/gapMax and no NaN/Inf;
  JSON/log all-field cross-check; `--out` existing refusal before Spring/output parent creation and sentinel test;
  late failure removes temp/no partial JSON; arg/mode refusals; seeding/full-game continuation/merge determinism.
  Keep `StandardActionStopGateTest`, `VStopLabelCollectorTest`, `RelabelVgapDiagnosticTest`, `ParentStopPrevalenceTest`,
  `StandardActionLabelHarnessTest`, `RelabelHarnessTest`, `RelabelStopPilotTest`, `SearchConfigLivenessTest`,
  `RankingCompletenessTest`, `DecisionLogsTest` green.

#### 3.2b Python shared validation + launcher `ml/decision_profile_collect.py`

Create `ml/decision_audit_common.py` and `ml/decision_profile_collect.py` + tests. Launcher CLI (locked):
```
py -3 ml/decision_profile_collect.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan25/decision_profile.json --games 200 --threads 14 --seed 45100
```
- Canonical output **under `C:/ares/tmp/coplan25/` only**; reject relative/D:/`..`/other prefixes; refuse existing
  `<out>`, `<out>.log`, `<out>.log.meta.json` before writing anything; preserve sentinels; write meta only after
  refusal checks. Locked values: games=200, threads=14, seed=45100 (any different value loud refusal; no silent
  override); bundle validated exact 16 flags/no generator keys (canonical `C:/ares/bundles/zero_world`).
- Build Java command via `gen_corpus.classpath()`, `java -Xmx12g`, all 16 sorted `-D` flags,
  `com.terraforming.ares.selfplay.SelfPlayMain --mode decprofile --out <out> --games 200 --threads 14 --seed 45100`;
  capture stdout+stderr to `<out>.log`. Require Java exit0, valid JSON, `validate_profile` schema/identities/liveness,
  exact 16 `[CONFIG]` lines allowing only `ares.haltOnOutOfMemory=true` extra, `[SEARCH] one-ply on`,
  `[POLICY] models=14 from <bundle>/models/policy`, exact `--mode decprofile` args line, exactly one `[DECPROFILE]`
  line whose fields cross-check to JSON; nonzero/absent/malformed -> loud nonzero preserving artifacts. Meta records
  command, elapsed, returncode, file sha256, classpath hash, compiled classes tree hash (canonical tree-hash
  algorithm), engine base commit (HEAD), zero_world stored commit `fb944acb`, source-diff sha256 over only
  plan-touched files.
- `ml/decision_audit_common.py`: exact constants `PROFILE_TYPES` order, `DIRECT_PATH_TYPES`, `SEARCH_PATH_TYPES`,
  `STOP_TYPES`, `STOP_ID_BY_TYPE` (exact six only; `None` for the rest; internal `0xFFF7`/`0xFFF8` documented as not
  STOP counters), `LOW_CONF_GAP = 50.0`, `GAP_BUCKETS` boundaries; `validate_profile(doc)` exact top-level schema,
  exact 13 `byType` keys in order with `selectionPath` consistent with the sets, all per-type counter types/
  nonnegativity/identities, STOP counters zero for non-STOP types, gap buckets sum/gapMin<=gapMax/finite (JSON null
  when no gap), error zeros, liveness floors; `check_coplan25_out(path)` strict prefix guard; no torch.
- Tests `test_decision_audit_common.py`, `test_decision_profile_collect.py` (use a dedicated cleaned temp dir under
  `C:/Users/user/AppData/Local/Temp/opencode` or pure functions; **never write into `coplan21/22/23/24`**): every VOID
  class, identities, boundaries 0/50/100/250/500/1000, direct-path/STOP table rules, guard/escape refusals, sentinel
  preservation, bad bundle/flags/missing config/log/JSON mismatch, nonzero Java preserving artifacts, no Assumptions
  skip.

#### 3.2c Offline audit analyzer `ml/decision_value_audit.py`

CLI (locked):
```
py -3 ml/decision_value_audit.py --profile C:/ares/tmp/coplan25/decision_profile.json --names D:/ares/tmp/names_2026-12a.json --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --models C:/ares/bundles/zero_world/models --rows-per-type 400 --seed 45110 --out C:/ares/tmp/coplan25/audit_report.json
```
- Analysis-only, numpy/math, **no torch**; refuse existing out/log/meta; canonical output under
  `C:/ares/tmp/coplan25/` only; names/packs/models read-only; exact `--packs` canonical pair
  `C:/ares/pack/cycle8,C:/ares/pack/world_ps0` (any other pack loud refusal: **no champion/NETWORK/served pack**);
  `--rows-per-type` positive locked 400; `--seed` locked 45110; `--models` must be
  `C:/ares/bundles/zero_world/models` with the four nets present and verified; names length 1282 with exact required
  columns/indices and scales.
- **Torch-free model loader (blocking Review 56 §C.4):** implement the weight layout and ReLU forward directly in
  `ml/decision_audit_common.py`/`decision_value_audit.py` (layout order `mean, std, w1, b1, w2, b2, w3, b3`; shapes
  for obsSize 1282, hidden `[512,256]`; `weightsCount=791045`; `z=np.clip((obs-mean)/std,-clip,clip)`;
  `h1=relu(z@w1.T+b1)`; `h2=relu(h1@w2.T+b2)`; `out=h2@w3+b3[0]`). **Do not import `critic_probe` or `train_value`**
  (both pull torch). Load/verify `value_1`, `value_2`, `value_3`, `phase`, `mulligan`: model.json kind `value_mlp`,
  obsSize 1282, hidden `[512,256]`, clip 40.0, weightsCount 791045, observationHash `bb5a02d3f816b7bb`; recompute
  `sha256(weights.bin)` and require equality with `model.json.weightsSha256` and exact expected 64-char hashes from
  Stage 0; record tree hashes too. Predicted margin points = `forward * 20.0` (margin/20 target).
- **Step 1 - validate live profile and compute Module A table.** `validate_profile(profile)` first; per `PROFILE_TYPES`
  type report: `selectionPath`, `menus`, `count1Menus`, `countGe2Menus`, `freq = countGe2Menus / games`,
  `rankedMenus`, `unrankedMenus`, `lowConfMenus = gapBucketCounts["0_50"]`,
  `lowConfRate = lowConfMenus / rankedMenus` (0 if `rankedMenus==0`), `overrideRate = policyArgmaxDiffersDeployedMenus /
  menus` (0 if menus==0; labelled "policy-vs-deployed, not a ranking override" for direct-path types),
  `policyStopRate = policyStopMenus / countGe2Menus` (0 if countGe2==0; STOP types only),
  `deployedStopRate = deployedStopMenus / countGe2Menus` (STOP types only),
  `top1EqualsDeployedRate = top1EqualsDeployedMenus / rankedMenus` (0 if rankedMenus==0),
  `headroom = freq * lowConfRate`. Direct-path rows are reported with their fallback-only `rankedMenus`/`unrankedMenus`
  honestly and marked `directPath: true`.
- **Step 2 - sample rows from the two self-play packs.** Locked pack order `cycle8` then `world_ps0`; fixed
  `PROFILE_TYPES` order; for each pack/type read manifest (`obsSize==1282`, observation hash `bb5a02d3f816b7bb`,
  layout 2026-12a; types as manifest), load `<TYPE>.obs.f16` memmap and `<TYPE>.lab.npz` (`keep`, `margin`, `outcome`,
  `game`, `round`, `seat`); use only `keep==true` rows; one deterministic `np.random.default_rng(45110)` (packs/types
  in locked order), sample up to `rows_per_type=400` kept indices per type (take all if <=400; else `rng.choice`
  without replacement, then sort); load only selected rows from memmap into float32 (never full 738 MB array). Missing
  type expected `SELL_CARDS` in both recorded; sampling liveness requires each pack sampled total >= 4000 rows and
  12 present types each >=100 sampled rows (VOID exit1 otherwise). Per pack/type sampled rows carry `game` ids.
- **Step 3 - assigned critic per type (standalone forwards, not live symmetric search score).** Define
  `critic_for_type`: equal-weight mean of `value_1..3` outputs (`aggregate=mean`, the default; median not set in
  `RUN.json`) for all types except `PICK_PHASE` -> `phase` net, `MULLIGAN` -> `mulligan` net (dedicated nets used by
  `OnePlySearch.choose`). Report all four nets' metadata/hashes. State in output: these are standalone decision-state
  forward passes; the packs lack opponent-public and candidate-afterstate observations, so Module B cannot observe the
  live `symmetricScore` candidate values or afterstate scores; in-sample for at least one member.
- **Step 4 - standalone value-trio cue-monotonicity audit (Gate A).** Use sampled rows from the **10 cue types**
  (`BUILD_CARD,DRAFT_CARDS,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,
  PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT`; exclude `PICK_PHASE` and `MULLIGAN`; `SELL_CARDS` absent). Resolve columns
  from names with exact required indices (mismatch -> VOID). **Real-unit steps and exact observation deltas** using
  `ObservationBuilder.scales()` divisors (`delta_obs = step_real / scale`):
  - `mc` (87, scale 393): `step_real = +1 MC`, `delta_obs = 1/393`; `op_mc` (265, scale 393): `+1 MC`, `1/393`.
  - `plants` (88, scale 83): `+1 plant`, `1/83`; `op_plants` (266, scale 83): `+1 plant`, `1/83`.
  - `heat` (89, scale 200): `+1 heat`, `1/200`; `op_heat` (267, scale 200): `+1 heat`, `1/200`.
  - `mc_income` (81, scale 121) / `op_mc_income` (259, scale 121): cue name
    `mc_income_plus_tr_own`/`_op`; column is `mcIncome + TR` (V2 `PlayerIncomesFeature`: `player.getMcIncome() +
    player.getTerraformingRating()`); `step_real = +1` point of combined (MC income + TR), `delta_obs = 1/121`;
    disclose combined meaning.
  - `score:my_winning_points` (727, raw scale 1): `+1` winning point, `delta_obs = +1.0`; expected derivative
    +1 margin point per point (A1 floor below). `score:opponent_winning_points` (728, raw scale 1): `+1` point,
    `delta_obs = +1.0`; expected -1 margin point per point (A1 ceiling below).
  - milestone achievement columns 1260-1281 (raw 0/1, scale 1), 11 pairs in `MILESTONE_TYPES` order
    DIVERSIFIER, ENERGIZER, FARMER, LEGEND, MAGNATE, PLANNER, SPACE_BARON, TERRAFORMER, TYCOON, GARDENER, BUILDER:
    `milestone_<M>_achievedByMe` (`0 -> 1`, `delta_obs=+1.0` only on rows where base < 0.5) expected positive (achieving
    a milestone is good for me); `milestone_<M>_achievedByOpponent` (`0 -> 1`) expected negative (bad for me).
  - descriptive only, **not perturbed/no gate**: `win_points`/`op_win_points` (scale 100), milestone
    `myProgress`/`opponentProgress`, award progress logs; report observed ranges only if useful.
  For each cue/pack compute per-model and ensemble `delta_pts = (forward(perturbed) - forward(base)) * 20.0`; report
  n_rows/n_games and per-model point means/CI. **Game-clustered bootstrap (exact):** for each (cue, pack) clusters are
  the distinct sampled games with >=1 eligible row for that cue (for 0->1 achievement cues only rows with base<0.5 are
  eligible); per cluster store `(sum_delta_pts, count_rows)`; draw `G` clusters with replacement (`G`=number of
  clusters; all eligible rows of a drawn cluster included; duplicate drawn clusters accumulate); ratio estimator
  `sum(sum_c)/sum(count_c)`; 4 000 resamples; one deterministic stream `np.random.default_rng(45120)` created once
  and consumed in locked order (pack order `cycle8`, `world_ps0`; fixed cue order), 4 000 draws of G cluster indices
  per (cue,pack); percentile 2.5/97.5 linear; ensemble mean/CI primary, per-model diagnostics using same resample
  weights. Insufficient cue: <100 eligible rows or <20 distinct games in either pack -> report `insufficient_rows`,
  cannot fire Gate A. **Multiplicity disclosure:** 32 cues tested (2 A1 + 8 A2 resource/income + 22 achievement
  columns) without multiplicity correction; Gate A is a pre-registered target-selection screen, not a confirmatory
  p-value; report all means/CIs. **In-sample disclosure at Gate A:** both packs are zero-lineage training packs for
  at least one member; a firing is a standalone in-sample cue-sensitivity finding and licenses only a held-out-
  pre-screened pilot, not a live-search mispricing claim.
- **Gate A exact formulas:**
  - `A1 score_my_points`: violates pack p iff `mean_p < +0.25` AND `ci_high_p < +0.50` (margin points per point;
    positive-but-below-floor intended).
  - `A1 score_op_points`: violates pack p iff `mean_p > -0.25` AND `ci_low_p > -0.50`.
  - A1 cue fires iff it violates in **both** `cycle8` and `world_ps0`; Gate A1 fires if either A1 cue fires; priority
    fixed order `[score_my_points, score_op_points]`.
  - `A2` (8 resource/income cues + 22 milestone cues) with expected sign `e ∈ {+1,-1}`: violates pack p iff
    `e * mean_p <= -0.25` AND 95% CI excludes 0 in the violating direction (`e=+1` require `ci_high_p < 0`; `e=-1`
    require `ci_low_p > 0`); cue fires iff it violates **both** packs with same sign and not insufficient. Gate A2 fires
    if any A2 cue fires; all firing cues reported; target cue priority: A1 first (fixed order), else A2 largest
    `|mean_cycle8|`, tie-break fixed cue order (A1 list, resource/income list, milestone list in column order).
  - Gate A verdict `AUDIT_TARGET_CUE` if A1 or A2 fires; report all firing cues and exact cue id(s).
- **Step 5 - assigned-critic calibration/ranking map (descriptive, no gate).** On sampled rows per pack, per present
  type and round band (`round<=8`, `9-14`, `>=15`), using `critic_for_type` (trio mean / phase / mulligan; labelled):
  n, R2 = 1 - SSE/SST of predicted margin pts vs label `margin`, rank AUC for `outcome > 0.5` when both classes
  present, OLS calibration slope actual-on-predicted, mean predicted/actual, RMSE, per-member ensemble diagnostics.
  State: standalone decision-state forwards (not live symmetric search score/afterstates), in-sample for at least one
  member, descriptive only, never used for/against target selection, no static metric orders players (L703).
- **Step 6 - locked gates and verdict:**
  - **Gate C `AUDIT_COVERAGE_DEFECT` (redefined):** (a) any exercised type (`PROFILE_TYPES` minus `SELL_CARDS` under
    sell=false) has `menus < 100` -> defect (dead/unexercised type). `SELL_CARDS` menus==0 expected no defect; if
    `SELL_CARDS` menus>0 -> VOID already at profile liveness. (b) for **search-path types**
    (`SEARCH_PATH_TYPES` minus `SELL_CARDS` = 8 exercised types: BUILD_CARD, DRAFT_CARDS, PICK_PHASE,
    STANDARD_ACTION, PERFORM_BLUE_ACTION, DISCARD_CARDS, SELL_CARDS_LAST_ROUND, MULLIGAN): `menus>=100 and
    rankedMenus==0`, OR `countGe2Menus>=100 and rankedMenus==0` -> coverage defect. (c) `DIRECT_PATH_TYPES`
    (`PICK_CORPORATION`, `BUILD_PAYMENT`, `BUILD_INPUT`, `BLUE_INPUT`): do **not** fire on `rankedMenus==0`/fallback
    absence; report `directPathMenus` and fallback-only `rankedMenus`/`unrankedMenus` separately; they cannot fire
    Gate C except rule (a) dead type or a VOID error; their live dedicated gaps are not measured in this round.
  - **Gate B `AUDIT_TARGET_TYPE`:** exclude `DIRECT_PATH_TYPES` (unless live dedicated gaps are measured; not here)
    and `SELL_CARDS` (absent). Among qualifying search-path exercised types with `menus>=100`, `countGe2Menus>=100`,
    `freq=countGe2Menus/games>=0.50`, `rankedMenus>=100`, `lowConfRate=lowConfMenus/rankedMenus>=0.50` (rankedMenus==0
    -> lowConfRate 0, never qualifies; `noFiniteMenus`/`singleFiniteMenus` are reported but are not low-confidence
    bucket members and do not enter headroom), rank by `headroom=freq*lowConfRate`; fire iff max headroom >= 0.50;
    tie-break fixed `PROFILE_TYPES` order; report top 5. Thresholds `freq>=0.50`, `headroom>=0.50`, gap<=50 are
    arbitrary pre-registered census choices (not proof of misplay); locked before data, never tuned after.
  - **Verdict precedence:** `AUDIT_COVERAGE_DEFECT > AUDIT_TARGET_CUE > AUDIT_TARGET_TYPE > AUDIT_NO_TARGET`.
- **Output JSON exact top-level schema:** `{"type":"decision_value_audit","schema":"decision_audit_v1",
  "verdict":"AUDIT_TARGET_CUE|AUDIT_TARGET_TYPE|AUDIT_COVERAGE_DEFECT|AUDIT_NO_TARGET","code":0|3,
  "in_sample_disclosure":"...", "profile_checks":{booleans},"live_profile":{by type metrics},
  "gate_b":{booleans,candidates,top5},"gate_c":{booleans,defect_types,direct_path_note},
  "cue_audit":{"step_table":{...},"cues":{id:{pack:{n_rows,n_games,
  ensemble:{mean,ci_low,ci_high},per_model:{...},violates_pack:bool}}},
  "gate_a1":{booleans,cue,direction},"gate_a2":{booleans,cue,direction,firing_cues:[]}},
  "calibration":{by_pack:{overall,by_type,by_round_band}},"critic_models":{hashes,metadata},
  "bootstrap":{"seed":45120,"n_resamples":4000,"cluster":"game","estimator":"ratio_sum_count",
  "percentiles":[2.5,97.5],"stream_order":"locked pack then cue order"},
  "power_disclosure":{...},"hashes":{profile_sha256,packs_manifest_sha256,models_metadata_sha256,names_sha256},
  "target":{"kind":"cue|type|coverage|none","name":...|null,...}}`.
  Exit mapping: **0** iff verdict is `AUDIT_TARGET_CUE`/`AUDIT_TARGET_TYPE`/`AUDIT_COVERAGE_DEFECT` (actionable next
  step); **3** iff `AUDIT_NO_TARGET` (pre-registered no-target filter; archive and hand §6, never "closed", no second
  audit-only round); **1** on VOID (schema/log/hash/model/names/pack/liveness/bootstrap failure): loud, no valid report
  written (sentinel preserved, temp removed), fix/rerun identical config. Record file sha256s and exact booleans.
- **Power/liveness disclosure:** Module A is a census over 200 games (not a hypothesis test); thresholds gap<=50,
  freq>=0.50, headroom>=0.50 are arbitrary pre-registered choices. Module B samples <=400 rows/type/pack (seed 45110;
  12 present types = 4 800 max rows per pack; cue rows from 10 types = 4 000 max per pack; require cue rows >=3500 and
  >=10 cue types with >=100 rows -> VOID otherwise); rare achievement 0->1 cues may have <100 rows/<20 games and are
  skipped; game-clustered bootstrap on ~4 000 rows with many games having few rows is close to a row bootstrap; report
  cluster count G and note it does not create precision absent from the sample; 32 cues tested without multiplicity
  correction; in-sample function audit, not play-strength test; no post-hoc tuning of cues, steps, thresholds, seeds,
  sampling, bootstrap, or precedence.
- Python tests `test_decision_value_audit.py` (no torch/no Assumptions skip): **no-torch import test** (block `torch`
  import / assert `torch` absent and analyzer modules never import `critic_probe`/`train_value`); loader layout shape/
  count/forward equality against independent formula and weightsSha256/tree-hash distinction; synthetic tiny model/
  pack fixtures via pure functions (`load_value_model`, `forward`, `sample_rows`, `cue_audit`, `gates`); every VOID
  class (bad profile schema/counters/liveness, missing pack/type/names column/index/scale drift, model metadata/hash
  mismatch, NaN/Inf, bad `--out`/prefix, out refusal preserving sentinels, wrong packs/rows-per-type/seed, SELL_CARDS
  appearing); **exact cue delta tests** (`1/393` MC, `1/83` plant, `1/200` heat, `1/121` income+TR, `+1` point score,
  `+1` achievement 0->1 only base<0.5, combined `mc_income+TR` label); Gate A1/A2 truth tables and boundaries
  (0.25/0.50/floors, both packs required, same cue both packs, insufficient skip, tie-break); Gate B truth table
  (freq/lowConf/headroom boundaries, direct-path exclusion, rankedMenus==0, ties/top5); Gate C truth table (dead type,
  search-path ranked==0 defect, direct-path no false defect, SELL_CARDS expected absent vs appears); verdict
  precedence; gap bucket inclusive 50 boundary; game-cluster ratio bootstrap determinism/seed/B=4000/cluster set for
  filtered cues; calibration R2/AUC/slope/assigned critic exact on tiny arrays; exit codes 0/3/1; profile identities;
  no model/names/pack writes; all new fixtures under cleaned temp dir outside frozen coplan dirs.

### 3.3 Stage 2 - run the audit (2:30-2:45; no training/cell/generation; one process at a time)

Run sequentially, C: only, assert out/log/meta absent immediately before each writer:
1. Live profile (locked 200 games, seed 45100, 14 threads; expected ~1-3 min; time-box 15 min):
```
py -3 ml/decision_profile_collect.py --bundle C:/ares/bundles/zero_world --out C:/ares/tmp/coplan25/decision_profile.json --games 200 --threads 14 --seed 45100
```
Require exit0; exact 16 flags/log checks/counters; liveness floors; record actual counts and artifact sizes.
2. Audit analyzer (locked rows 400, seed 45110; expected ~2-5 min; time-box 20 min):
```
py -3 ml/decision_value_audit.py --profile C:/ares/tmp/coplan25/decision_profile.json --names D:/ares/tmp/names_2026-12a.json --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --models C:/ares/bundles/zero_world/models --rows-per-type 400 --seed 45110 --out C:/ares/tmp/coplan25/audit_report.json
```
Require exit0 (target/coverage) or exit3 (`AUDIT_NO_TARGET`, valid report); exit1 = VOID fix/rerun identical inside
box. Record verdict, target, gates, top5, cue table, calibration summary, hashes. No post-hoc changes to cues, steps,
thresholds, seed, sampling, bootstrap, packs, or gate precedence after seeing data.

### 3.4 Pre-use gate (before Stage 2; all pass, no Assumptions skip/mocking of new checks)

Java compile `mvn -s .mvn/settings.xml -q -DskipTests compile`; targeted Java suite including new
`DecisionProfileDiagnosticTest` and existing `StandardActionStopGateTest`, `VStopLabelCollectorTest`,
`RelabelVgapDiagnosticTest`, `ParentStopPrevalenceTest`, `StandardActionLabelHarnessTest`, `RelabelHarnessTest`,
`RelabelStopPilotTest`, `SearchConfigLivenessTest`, `RankingCompletenessTest`, `DecisionLogsTest`; Python new suites
`test_decision_audit_common.py`, `test_decision_profile_collect.py`, `test_decision_value_audit.py` (on the non-frozen
temp seam); existing `test_stop_gate_source_guard.py`, `test_vstop_common.py`, `test_vstop_collect.py`,
`test_vstop_probe.py`, `test_train_vstop_policy.py`, `test_vstop_screen.py`, `test_vstop_liveness_check.py`,
`test_vstop_outcome_replay.py`, `test_vstop_outcome_validate.py`, `test_adv_label_common.py`, `test_adv_label_collect.py`,
`test_adv_label_probe.py`, `test_train_adv_policy.py`, `test_adv_label_screen.py`, `test_stop_label_common.py`,
`test_stop_label_probe.py`, `test_train_stop_policy.py`, `test_stop_label_screen.py`, `test_hand_mask.py`,
`test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_league_pilot_screen.py`,
`test_stop_pilot_screen.py`, `test_distill.py`. Do not modify/run the pre-existing `test_parent_stop_preflight.py`
(coplan22 fixture) or `test_stop_label_collect.py` (coplan21 fixture) into frozen dirs; record that exclusion in
preflight. All existing stop-gate/VSTOP/replay/Vgap tests and frozen coplan21/22/23/24 artefacts stay untouched.
**Test seam requirement:** every new test uses pure functions for synthetic fixtures or a dedicated temp dir under
`C:/Users/user/AppData/Local/Temp/opencode` (or a cleaned test subdir outside frozen dirs) and cleans up; CLI path
guards stay strict (tests for refusal paths only).

## 4. Stage table, clock, disk/retention, no-silent-no-op, what NOT to do

**Clock:** declared box **4 h total for Stages 0-2 plus handoff**, origin
`C:/ares/tmp/coplan25/plan_start.txt`. Nominal: Stage 0 0:00-0:15 (may proceed per Review 56); Stage 1a Java
0:15-1:15; Stage 1b Python launcher/analyzer 1:15-2:30; Stage 2 runs 2:30-2:45 (hard box 3:00); Stage 3 verdict/handoff
2:45-3:00. No training, no corpus, no cell. One profile run + one audit run only; if the box ends or Stage 1's three
Python modules + Java + tests are tight, hand off rather than compress tests or skip suites. **No second audit-only
round after `AUDIT_NO_TARGET` without a new mechanism/pilot.**

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.2 GiB); targets absent under `C:/ares/tmp/coplan25/`; zero_world exact 16 flags; separate canonical tree hashes AND recomputed `sha256(weights.bin)==model.json.weightsSha256` for value_1/2/3/phase/mulligan; standard_action policy meta; packs cycle8/world_ps0 recipes + in-sample lineage; names length 1282/indices/scales; stored commits; no JVM/cell/training; plan_start | existing Java/Python suites not touching frozen dirs pass; `mvn compile` exit0; assertions fail loud |
| 1 instruments | 0:15-2:30 | new `DecisionProfileDiagnostic` + `SelfPlayMain --mode decprofile` + Java test; `ml/decision_audit_common.py`, `ml/decision_profile_collect.py`, `ml/decision_value_audit.py` + 3 Python test suites | exact args/out refusal before Spring/atomic no-partial/no-force/no-RNG/one-scores/sentinels; hook equivalence; direct-path/STOP table identities; torch-free loader/cue deltas/gates/bootstrap/exit codes; non-frozen test seam; keep stop-gate/VSTOP/Vgap tests green; no Assumptions skip |
| 2 run | 2:30-2:45 | `decision_profile_collect.py --bundle zero_world --out C:/ares/tmp/coplan25/decision_profile.json --games 200 --threads 14 --seed 45100`; `decision_value_audit.py --profile ... --names D:/ares/tmp/names_2026-12a.json --packs C:/ares/pack/cycle8,C:/ares/pack/world_ps0 --models C:/ares/bundles/zero_world/models --rows-per-type 400 --seed 45110 --out C:/ares/tmp/coplan25/audit_report.json` | launcher exit0/schema/liveness/log cross-check; analyzer exit0 (target/coverage) or exit3 (AUDIT_NO_TARGET) or exit1 VOID; no post-hoc tuning; report verdict/target/gates/top5/cue/calibration/hashes/in-sample disclosure |
| 3 verdict | 2:45-3:00 | `audit_report.json` read-only; record verdict in ledger by main agent later; hand next-plan template from §6; do not create bundle/run/cell | one of `AUDIT_TARGET_CUE`/`AUDIT_TARGET_TYPE`/`AUDIT_COVERAGE_DEFECT`/`AUDIT_NO_TARGET`; every verdict names next attempt; never an endpoint |

**Disk/retention.** No raw corpus, pack, merge, mix, bundle or run is created. New artifacts under
`C:/ares/tmp/coplan25/`: `decision_profile.json` (~1-5 MB), its log/meta (~0.3 MB), `audit_report.json` (<2 MB), its
log/meta (<0.3 MB), preflight/plan_start (<0.1 MB); total < 20 MB; C: free ~187.2 GiB essentially unchanged (keep
>180 GiB). Existing packs, models, bundles and coplan21/22/23/24 artefacts are read-only/frozen; never delete
models/bundles/packs; no D: writes (names file read-only); no `system.properties`/pom edits. If any space refusal:
run `py -3 ml/disk_audit.py` first; never shrink or delete without the audit.

**No-silent-no-op table.** Java `DecisionProfileDiagnostic` exact args/all required before Spring, `--out` existing
refusal/no parent/no partial/atomic temp-move, both hooks ignore `inSearch`, ignored-type afterChoice no-op on pending,
profile-type non-pending/duplicate afterChoice loud, never forces/mutates/takes/skips RNG, one-scores-equal,
policy index/scores/menu width validation, unranked/noFinite/singleFinite accounting, exact gap buckets/identities,
JSON null gapMin/Max, exact log/JSON cross-check, behavior-equivalence test; launcher exact 16 flags/config/log/path
prefix/refusal/meta hashes; shared common exact STOP table/direct-path set/identities; analyzer exact packs/models/
names/scales/seed/rows-per-type/out prefix/refusal, torch-free layout/forward, weightsSha256+tree hash verification,
deterministic sampling, exact real-unit cue deltas, game-clustered ratio bootstrap stream/B, exact Gate A/B/C
definitions/precedence/exit codes, no silent fallback for missing files/schema/NaN; every flag that could do nothing
fails loud (METHOD 4).

**What NOT to do.** No V-gap STOP teacher retrain, no KD repair, no training, no generation, no corpus/pack/merge/mix,
no bundle/run, no cell; no new deployed flag or hand-written rule; no champion/NETWORK/served games/models/data/corpus
(not even the foreign `served_net1282` pack in this round); no external opponent corpus; no edits to
`zero_world`/`zero_world_vstop`/frozen coplan21/22/23/24 artefacts; no deleting models/bundles/live packs; no D:
writes; no `--overwrite`; no ledger edits by co-planner; no deploy/push; no post-hoc tuning of cues, steps,
thresholds, sampling seed/rows, bootstrap seed/B, or gate precedence; no new tests writing into frozen coplan dirs;
no second audit-only round after `AUDIT_NO_TARGET`; no reverting pre-existing dirty worktree items; no closure as
endpoint.

## 5. What each verdict licenses, what it closes (METHOD 12)

- **`AUDIT_COVERAGE_DEFECT` (exit0):** a dead exercised type or a search-path type with no `SearchScores` publication
  (`rankedMenus==0` where `SearchScores` is the selection path) is an implementation/no-op target, not a strength
  claim. Direct-path types (`PICK_CORPORATION`, `BUILD_PAYMENT`, `BUILD_INPUT`, `BLUE_INPUT`) are not called defects
  for lacking `SearchScores`; their live dedicated ranking bypasses `search()` by construction and is reported
  separately. Next signed plan: read-only root-cause fix + regression test + rerun of this audit on the fixed build; if
  the fix changes deployed behavior, both cell arms and anchors run on the shared fixed build (no stale baseline).
  No training/cell before the fix.
- **`AUDIT_TARGET_CUE` (exit0):** a rule-monotone cue of the **standalone value-trio function** is wrong-signed or
  grossly mis-scaled on decision-state rows in both zero-lineage self-play packs. This is an **in-sample
  function-sensitivity finding** (both packs are training data for at least one member; Module B does not measure live
  symmetric search scores or afterstates) and licenses only a **cue-repair pilot plan** (§6.1) whose own held-out
  offline pre-screen, gate and cell decide. It does not itself claim live-search mispricing or play gain.
- **`AUDIT_TARGET_TYPE` (exit0):** a high-frequency search-path live decision type has >=50 % thin-margin (<=1 margin
  point by the recorded score-unit definition) ranked count>=2 menus and headroom >=0.50 menus/game. This licenses
  only a **type-focused decision pilot plan** (§6.2) with its own cheap teacher-quality/outcome pre-screen and
  gate/cell; thresholds are pre-registered census choices, not proof of misplay.
- **`AUDIT_NO_TARGET` (exit3):** no coverage defect, no cue violation, no search-path type above the headroom bar. This
  is a measured finding about the audited function/sample and thresholds, not proof that no strength lever exists;
  archive the report and execute one of the §6 ranked concrete attempts (or a priced constraint-change proposal) —
  **no second audit-only round**. It does not close the zero lineage, STOP, blue gates, search-amplified teachers, or
  constraint changes.
- **`VOID` (exit1):** schema/counters/hash/model/names/pack/scales/liveness/bootstrap failure or analyzer error:
  integrity flight, fix/rerun identical inside box; if persistent, hand to critic as OPEN (implementation).

## 6. RULE ZERO handover (ranked concrete next strength attempts; never "closed, therefore done")

1. **If `AUDIT_TARGET_CUE` (next plan template - cue-repair pilot, ~2-3 h):** for the named cue column(s), build a
   generic **counterfactual-twin** data intervention on existing packs (repeat rows carrying the cue with the cue
   toggled in the expected direction and the same label; extend `train_value.py` twin support beyond the
   Austellar-specific `--token-twins` or construct the augmented row set in a dedicated offline builder under
   `C:/ares/tmp/coplan26/` with a loud manifest, no raw generation), train ONE value member on `cycle8` +
   `world_ps0` (read-only inputs; frozen game-disjoint split; seed 1; recipe inherited from the zero-lineage members:
   hidden 512/256, margin target, drop-hand-identity consistent with deployed mask) replacing the fixed weakest slot;
   offline pre-screen must include a **held-out pack neither member trained on** (or explicitly declared in-sample
   status) and require the cue derivative moves to expected sign and per-slot R2/AUC non-degradation vs the replaced
   member (`ml/comparable.py` rules); `ml/brick_gate.py` with `--common-pack C:/ares/pack/served_net1282
   --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models` (no `--extra-mask`/`--gate-off`; **in that
   later signed plan only**, `served_net1282` and the champion models are gate/ruler only, never teacher/corpus;
   this round's analyzer still refuses every pack except `cycle8,world_ps0`); then liveness/RANDOM sanity and one
   4k-game pooled A/B swap cell vs `zero_world` (fresh seed, e.g. 45103), confirm seed 45104 + anchors only on PASS.
2. **If `AUDIT_TARGET_TYPE` (next plan template - type-focused decision pilot):** for the named search-path type,
   first a cheap teacher-quality/outcome pre-screen (paired shared-world or low-noise counterfactual screen on a
   small state sample with a pre-registered MDE; no per-state labels until reliable); only if the stronger selector
   beats the deployed choice on held-out shared worlds does a plan build new labels/teacher/feature/critic for that
   type with a pilot filter, gate, liveness and 4k cell. Candidate mechanisms to weigh by the fresh co-planner: a
   decision-type-specific value critic trained on the current lineage's own packs (old per-type specialist pilot was
   NO-GO on cycle8 L785, must beat the generalist offline and in play), a lower-variance outcome label/horizon
   specific to that menu, or a missing-feature probe with offline pre-screen; no `--gate-off`/`--extra-mask`, no
   hand-written deployed rule.
3. **If `AUDIT_COVERAGE_DEFECT`:** correctness fix + executable regression test first (e.g., extend `SearchScores`
   publication/type coverage or the rankThis path), rerun this audit on the fixed build, then re-measure baseline if
   behavior changed; no parallel training/cell.
4. **If `AUDIT_NO_TARGET` (or after a target line closes; no second audit-only round):** ranked concrete attempts, each
   with a cheap falsifier:
   (a) **Blue STOP gate outcome validation** (`PERFORM_BLUE_ACTION` STOP 65535) with its own paired K=16 pilot and
   pre-registered quality bars; must extend `RelabelGreedy` for blue/width `CardFeatures.LENGTH`, capture only states
   whose deployed path goes through `choose` (the engine runs `guaranteedActions.freeBlueAction` before `choose`, so
   eligibility must exclude free-action states and the plan must document that policy STOP cannot suppress guaranteed
   free actions); no retrain unless outcome validation passes; prior low-moderate.
   (b) **Search-amplified label teacher quality screen** ONLY if a live consumer is named first: compare the
   amplifier's action (e.g., K>1 determinization/deeper teacher on a small state sample) against the deployed action
   in paired shared worlds with pre-registered teacher-quality bars; if it does not beat deployed, close that
   amplifier; if it does, a separate signed plan must name the consumer (blue/STOP head or an out-of-sample value
   check; policy non-STOP heads remain inert under `rankThis`).
   (c) **Lower-variance / outcome-validated label on a live decision target** (e.g., short-horizon next-phase/round
   paired labels or larger-K labels with a reliability probe sized from measured state sd; no repeat of K=16 terminal
   margins unchanged; must pass a split-sample reliability/quality filter before training).
   (d) **Per-type critic/label/architecture probe on the audit's highest-volume/weakest-calibration region** only with
   new offline pilot evidence and a fresh signed plan; no true-mask single-brick repeat, no set/attention/sequence
   encoder repeat without new evidence.
   (e) **Explicit owner constraint-change proposal** with cost and sign: self-play-only stands (owner declined
   champion/NETWORK teacher/corpus L769; owner's own games not re-proposed); options include a much larger
   counterfactual-teacher compute budget (e.g., K~200 per state, days at the measured arithmetic L615/L584) or a new
   data source/ruler/experiment type requiring explicit owner approval; if every in-constraint lever is closed, name
   and change a constraint as a proposal, never as impossibility.
5. **If a later plan PASSes a cell:** freeze the candidate as evidence, run anchors, keep provenance, no deploy/push/
   main/served edit; next fresh co-planner builds on the new best; search continues (RULE ZERO).

## The one number

**0 training/cell/generation runs, <20 MB of read-only audit artifacts, and three pre-registered gates** -
`SearchScores.put` is published only by `OnePlySearch.search()`, while `PICK_CORPORATION`, `BUILD_PAYMENT`,
`BUILD_INPUT` and `BLUE_INPUT` rank live via dedicated paths (`chooseCorporation`/`choosePayment`/`rankBuildSlot`/
`rankBlueSlot`): Module A classifies those four as `DIRECT_PATH_TYPES`, excludes them from Gate B/Gate C
`rankedMenus==0`, and pins the exact STOP table (`STANDARD_ACTION:0`; `BUILD_CARD, PERFORM_BLUE_ACTION, SELL_CARDS,
SELL_CARDS_LAST_ROUND, MULLIGAN:65535`; internal `0xFFF7`/`0xFFF8` separate); Module B is a torch-free standalone
critic function audit on decision-state rows (not live `symmetricScore`; phase/mulligan nets assigned per type),
with cue steps in real units through `ObservationBuilder.scales()` (`mc 393`, `mc_income/op 121` = mcIncome+TR,
`plants 83`, `heat 200`, score raw 1), both packs disclosed in-sample, game-clustered ratio bootstrap (B=4000 seed
45120), and a locked verdict precedence naming `AUDIT_COVERAGE_DEFECT`, `AUDIT_TARGET_CUE`, `AUDIT_TARGET_TYPE`, or
`AUDIT_NO_TARGET` with a named next attempt and no second audit-only round — self-play only, no champion/NETWORK/
served data, no hand-written deployed rules, no silent no-op, no closure as endpoint.
