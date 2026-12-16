# Review 56 - round 25: the co-planner's plan (`docs/COPLAN_round25.md`)

Adversarial critic (METHOD 27/28), round 25. Read in full: `docs/COPLAN_round25.md`; `docs/COPLAN_round23.md`;
`docs/COPLAN_round24.md`; `docs/reviews/critic_coplan_round24.md`; `docs/METHOD.md`; `docs/DESIGN.md`;
`docs/WHAT_IS_TRUE.md`; ledger rows L762-L797; read-only code and artefacts:
`OnePlySearch.java` (`choose`, `search`, `rankThis`, `symmetricScore`, `logit`, `aggregate`, `choosePayment`,
`rankBuildSlot`, `rankBlueSlot`, `chooseCorporation`, `stopIdOf`), `SearchScores.java`, `AgentDecisionService.java`
(`choose`, `playBuildCard`, `blueAction`, `pickCorporation`, `mulligan`, `standardAction`, `buildCard`),
`NeuralPolicy.java` (`pick`, `choose`), `MlpValueModel.java`, `ObservationBuilder.java` (`names`, `scales`,
`KEEP`, achievement block), `DecisionProbe.java`, `SelfPlayMain.java`, `ParentStopPrevalence.java`,
`HandCardDecisions.java`, `BuildCardDecisions.java`, `BlueActionDecisions.java`, `MulliganDecisions.java`,
`CollectIncomeDecisions.java`, `UnmiRtDecisions.java`, `AiConstants.java`, `PlayerIncomesFeature.java`,
`MilestonesAwardsFeature.java`, `CompleteTableEncoder.java`, `CardFeatures.java`; `ml/train_value.py`,
`ml/critic_probe.py`, `ml/ares_data.py`, `ml/parent_stop_preflight.py`, `ml/gen_corpus.py`, tests;
`C:/ares/bundles/zero_world/{RUN.json,models/*/model.json,weights.bin}`;
`C:/ares/pack/{cycle8,world_ps0}/{manifest.json,*.lab.npz,*.obs.f16}`; `D:/ares/tmp/names_2026-12a.json` (read-only);
`C:/ares/tmp/coplan22/{preflight.json,parentstop_preflight.json}`, `C:/ares/tmp/coplan23/preflight.json`,
`C:/ares/tmp/coplan24/preflight.json`. No code, plan, ledger, generation, training or cell was written or run by the
critic; this file is the only write.

**VERDICT: SIGNED WITH CHANGES (Stage 0 can proceed; Stage 1/2 are NOT signed as written because of the
live-profile blind spot on direct search paths, the wrongly scaled cue perturbations, and the standalone-trio vs
deployed-search mismatch in Module B).** The round-25 direction is the right cheap next step: it creates new live
decision-level information, uses only zero-lineage self-play packs and the deployed pure-Java models, writes C: only,
does no training/generation/cell, and leaves every outcome with a named next attempt. But as written, the profile's
Gate C would almost certainly fire a **false `AUDIT_COVERAGE_DEFECT`** on types whose live ranking bypasses
`OnePlySearch.search()` (where `SearchScores.put` is never called), the cue audit uses observation-column increments
that mean totally different real units per cue (and `mc_income` is actually `mcIncome + TR`), and the value audit
measures the standalone trio on decision states rather than the deployed symmetric/phase/mulligan search score.
Those are fixable before the instruments are built; the rest is mostly exactness and wording.

---

## A. Scientific judgment and owner constraints

1. **Direction and prior.** This is an acceptable read-only new-information primary under the owner's steer
   (same-data tweaks exhausted; cheapest new information before big spend). It proposes no candidate, no training, no
   corpus, no bundle, no cell and no new deployed flag; the 200-game live profile and the offline cue/calibration map
   have not been measured on `zero_world`, and the plan honestly says it cannot promise a strength gain and does not
   present `AUDIT_NO_TARGET` as an endpoint. `cycle8` and `world_ps0` are zero-lineage self-play packs
   (`zero_cycle7 -> zero_cycle6`, `zero_cycle8`; both `sell=false`), not champion/NETWORK data. The plan's explicit
   refusal of `served_net1282` in this round is correct under the hard self-play constraint. **Required:** make the
   no-endless-analysis boundary explicit: one profile run + one audit run inside the 4 h box, no post-hoc threshold /
   cue / seed tuning, and if `AUDIT_NO_TARGET` fires the next action is one of the named concrete attempts (or a
   priced constraint-change proposal), not another audit-only round.

2. **Verified state facts (read-only).** `git rev-parse --short HEAD` is `9d3ec495`; `zero_world/RUN.json` has the
   exact 16 flags claimed and `commit=fb944acb`; policy has 14 head dirs; `value_1/2/3`, `phase`, `mulligan` are
   `value_mlp`, obs 1282, hidden `[512,256]`, clip 40.0, weightsCount 791045; `STANDARD_ACTION/model.json` has
   schemaHash `0d05f00f83333ee9`, modelHash `cb4435f2c565373b`, weightsCount 369157; names length 1282 with exact
   required indices (727/728 score points, 87/265 mc, 88/266 plants, 89/267 heat, 81/259 mc_income/op_mc_income,
   79/257 win_points/op_win_points, 11 achievement pairs at 1260-1281, 6 award pairs, 997 round/40); both pack
   manifests obsSize 1282, hash `bb5a02d3f816b7bb`, 12 exercised search types with `SELL_CARDS` absent; pack
   `<TYPE>.lab.npz` keys are `outcome,margin,seat,context,round,game,step,breakdown,keep`; the sampled files exist
   with sizes consistent with the manifests. The listed pre-existing dirty worktree items match.

3. **Verified model-hash ambiguity (blocking detail).** Stage 0 lists **16-char tree hashes** from
   `C:/ares/tmp/coplan22/preflight.json` (`value_1 47408ad3d8dbe26a`, etc.), while Step 3 says
   `weightsSha256 matching Stage 0 hashes`. Those are not the same field: actual `weights.bin` SHA-256 values in
   `model.json` are 64-char (`value_1 0fe15677...`, `value_2 18b3bf4b...`, `value_3 7fe7c243...`, `phase 06e9bd82...`,
   `mulligan 6c830503...`). Pin both: the canonical tree-hash algorithm and expected tree hashes, AND recompute
   `sha256(weights.bin)` against `model.json.weightsSha256` for each loaded model (including `mulligan` if Module B
   ever uses it). Tests must distinguish these two hashes.

4. **Owner-steer / constraint check on §6.1.** The future cue-repair template in §6.1 names
   `--common-pack C:/ares/pack/served_net1282 --champion C:/ares/bundles/2026-12-12_ach1282/models`. That is a
   foreign/champion ruler pack and champion model; using them as a **gate/ruler** (as `brick_gate.py` already does)
   is not teacher/corpus, but it sits close to the hard "no champion/NETWORK data/models" rule and contradicts the
   body's "not even `served_net1282`" wording for this round. State explicitly in §6.1 that any future use is
   gate/ruler only (never teacher/corpus), is only in a later signed plan, and that this round's analyzer still
   refuses every pack except `cycle8,world_ps0`. No champion/NETWORK data may enter Module A or Module B here.

---

## B. Module A - `DecisionProfileDiagnostic` / live profile feasibility

1. **Hook mechanics that are sound.** `DecisionProbe.beforeChoice`/`afterChoice` in
   `AgentDecisionService.choose` are the right read-only seam: returning -1 never forces, `probe != null` replaces
   `DecisionLogs.record`, and `inSearch` (`search::isBusy`) decisions are ignored (oracle/planner inner choices are
   already inside search). `SearchScores.peek` is non-consuming, thread-local and identity-keyed; `put` is called
   only in `OnePlySearch.search` after scoring and before the `rankThis` early returns (lines 2857-2859), and not
   before the `scored == 0` early return (line 2782). `neuralPolicy.choose(decision, strong)` at temperature 0 is
   `MlpPhaseModel.logits` + strict first-max `pick` with no `ScopedRandom`/RNG call and no game mutation; the extra
   forward pass is deterministic and only touches `AgentPerfStats`. Seeding `new Random(seed*1_000_003+gameIndex)` in
   `ScopedRandom.push`, futures submitted in game-index order, merged in order, `DecisionProbe.set` restored in
   `finally` mirror `ParentStopPrevalence`. `SELL_CARDS` is expected absent because `AgentDecisionService.sell()`
   returns `List.of()` when `sell=false` (no other path builds `SELL_CARDS`); all 12 other types occur in 200 games
   at plausible volume (`STANDARD_ACTION` alone had 83 526 menus / 25 283 count>=2 in 500 preflight games, so
   `totalMenus>=20_000`, `countGe2Menus>=10_000`, and `>=100` per type are feasible; `MULLIGAN` 1 000/500 games gives
   ~400 in 200). `SELL_CARDS` menus==0 under `sell=false` is a correct expectation, not a defect.

2. **BLOCKING: `SearchScores.put` is published by `OnePlySearch.search()` only; four of the 13 types have live
   dedicated paths that bypass it.** Verified call graph:
   - `PICK_CORPORATION`: `AgentDecisionService.pickCorporation` calls `onePlySearch.chooseCorporation(...)` and passes
     its result as `searched` into `choose(...)`; when `searched >= 0`, `choose` skips `onePlySearch.choose` and
     `search()` never runs. `chooseCorporation` returns a best index for `choices.size() >= 2` (default
     `corpPlayout=false` still scores every afterstate by `logit`), so count>=2 `PICK_CORPORATION` menus are
     ranked live but have **no** `SearchScores`. `rankedMenus` will be ~0 while `countGe2Menus >= 100` -> Gate C's
     "silent no-op in live search scoring" fires falsely.
   - `BUILD_PAYMENT`: `playBuildCard` calls `onePlySearch.choosePayment(...)` before `choose(..., searched)`; for
     `plans.size() >= 2` this bypasses `search()` entirely (and the method is even called twice in the existing code).
     Count>=2 payment menus are ranked live but publish no `SearchScores` -> same false Gate C.
   - `BUILD_INPUT` / `BLUE_INPUT`: `rankBuildSlot` / `rankBlueSlot` return a best index for `choices.size() >= 2`
     and pass it as `searched`; `choose` skips `search()`. The profile would see only the fallback subset where the
     dedicated ranker returned -1, not the normal live ranking -> both biased `rankedMenus`/gap metrics and a likely
     false Gate C.
   - Additionally `STANDARD_ACTION`, `BUILD_CARD`, `PERFORM_BLUE_ACTION`, `DRAFT_CARDS`, `DISCARD_CARDS`,
     `SELL_CARDS_LAST_ROUND`, `MULLIGAN`, `PICK_PHASE`, `SELL_CARDS` do go through `choose -> onePlySearch.choose ->
     search()` (modulo `scored==0`, `PERFORM_BLUE_ACTION` freeBlueAction returns before `choose`, and
     `heuristicPhase` only under `APPLY_TO_AGENT`/AGENT_V2, false for zero_world AGENT/AGENT). The plan's claim in
     §1.2 that "the deployed player's live non-STOP choices are entirely V-trio ranked" and its Gate C rule
     (`countGe2Menus>=100 and rankedMenus==0` = silent no-op) are therefore false for the four direct-path types.
   **Required:** either (a) instrument the dedicated paths read-only (e.g., a diagnostic hook/counter in
   `chooseCorporation`/`choosePayment`/`rankBuildSlot`/`rankBlueSlot` that records per-type coverage/gap without
   changing choices/scores/RNG), or (b) explicitly classify `DIRECT_PATH_TYPES = {PICK_CORPORATION, BUILD_PAYMENT,
   BUILD_INPUT, BLUE_INPUT}` in the profile (`directPathMenus` / `searchPublishedMenus`), exclude them from the
   `rankedMenus==0` Gate C rule and from Gate B headroom (their fallback-only gap is not the live gap), and state
   in §1/§5 that Gate C checks coverage only where `SearchScores` is the selection path. If the 200-game profile
   reports these four with `rankedMenus==0` and the analyzer calls it a coverage defect, the round is wrong.

3. **STOP-id contract mismatch (blocking correctness).** Actual `OnePlySearch.stopIdOf(type)` returns `0` for
   `STANDARD_ACTION` and `65535` (`BuildCardDecisions.STOP` = `CardFeatures.STOP_ID` = `0xFFFF`) for **every** other
   type; the five STOP-bearing types are `STANDARD_ACTION(0)`, `BUILD_CARD(65535)`, `PERFORM_BLUE_ACTION(65535)`,
   `SELL_CARDS(65535)`, `SELL_CARDS_LAST_ROUND(65535)`, `MULLIGAN(65535)`; `BUILD_INPUT` and `BLUE_INPUT` carry
   distinct internal stop ids (`0xFFF7`, `0xFFF8`), and `UNMI_RT` uses 0 but is not in the 13 search types. Plan's
   Java text says "0 for the others" (false for `stopIdOf` and untrue for the menus' candidates), while Python's
   `STOP_ID_BY_TYPE` omits `SELL_CARDS` and says `None` otherwise. Pin one exact table shared by Java and Python:
   `{STANDARD_ACTION:0, BUILD_CARD:65535, PERFORM_BLUE_ACTION:65535, SELL_CARDS:65535, SELL_CARDS_LAST_ROUND:65535,
   MULLIGAN:65535}` and no STOP id for the rest (report `stopIdMenus/policyStop/deployedStop/top1Stop` only for those
   types, or explicitly define how internal ids are treated). Do not write tests that pin "0 for others".

4. **Profile metric definitions to pin (required).** Specify exact denominators and identities:
   - `totalMenus == sum(byType.menus)` and every real decision of the 13 types counted once; `otherMenus` counts
     non-`PROFILE_TYPES` decisions (e.g. `UNMI_RT`, `COLLECT_INCOME`) ignored by the hook; `afterChoice` for ignored
     types must return early without touching pending/lastCompleted; `afterChoice` for a profile type with no pending
     and not `lastCompleted` must throw loudly (not silently return); duplicate afterChoice throws; both
     `beforeChoice` and `afterChoice` must ignore `inSearch` decisions.
   - `stopIdMenus`, `policyStopMenus`, `deployedStopMenus`, `top1StopMenus`: state whether each is over all menus or
     `count>=2` only (plan mixes them); `policyArgmaxEquals/Differs` over all menus; `top1EqualsDeployed` over ranked
     count>=2 with a finite top1; `rankedMenus` only count>=2 with published `SearchScores`; `unrankedMenus` =
     count>=2 without; `noFiniteMenus`/`singleFiniteMenus` subset of ranked; `gapBucketCounts` sum over ranked
     count>=2 with >=2 finite scores. `gapMin/gapMax` nullable JSON null, never NaN/Inf.
   - `overrideRate`, `policyStopRate`, `deployedStopRate`, `top1EqualsDeployedRate` exact numerators/denominators;
     for direct-path types the policy-vs-deployed "override" is not a ranking override and must be labelled so.
   - Mode contract is otherwise right: exact allowed args `{"mode","out","games","threads","seed"}`, all required,
     positive games/threads, `--out` non-empty and non-existing checked before simulation, loud failures with no
     valid JSON; add an explicit atomic temp-write-then-move (or no-write-until-success) so a late failure cannot
     leave partial JSON. Keep `--out` refusal in Java as well as the launcher; sentinel tests.

5. **Liveness and hook non-interference.** The plan includes the right no-forcing/no-take/no-RNG checks, but add:
   `inSearch` early return in both hooks; verify the deployed action stream and `SearchScores` are unchanged by
   installing the hook (behavior equivalence test on a fixed small seed); verify `peek` leaves scores available for
   a subsequent `peek` and that `DecisionLogs` is not invoked. Note in the text that the existing `zero_world`
   search itself runs its configured phase/mulligan playouts; "no playouts" means the diagnostic adds none and must
   not disable or alter the live ones.

---

## C. Module B - pack cue/calibration audit

1. **Pack schema and sampling are feasible and the file names/keys are right.** `<TYPE>.lab.npz` has
   `keep,margin,outcome,game,round,seat` (plus extra fields); `<TYPE>.obs.f16` is a memory-mappable float16 matrix
   with rows matching the manifest; `keep` counts per type are all >=100 in both packs (verified: e.g. cycle8
   STANDARD_ACTION 263 673 kept, PICK_CORPORATION 36 000, MULLIGAN 36 000; world_ps0 132 776, 18 000, 18 000).
   `rows-per-type=400` with `rng.default_rng(45110)` over `PROPERTY_TYPES` / pack order, loading only selected rows
   from the memmap, is bounded (<12*400 rows per pack; ~1 MB float32 per pack) and has thousands of game clusters;
   it must not load the full 738 MB array into RAM. Add explicit lock of pack selection to
   `C:/ares/pack/cycle8,C:/ares/pack/world_ps0` and read-only hashes of manifests/names/models; all verified.
   The 400-row sample is small for rare achievement 0->1 cues (some will be <100 rows/<20 games and skipped); the
   plan discloses this and says skipped cues cannot fire Gate A - keep that and report per-cue n_rows/n_games.

2. **BLOCKING: cue step units are wrong/ambiguous in observation-column units.** `ObservationBuilder.scales()`
   documents `value = real / scale`; for the locked indices the scales are:
   `mc` (87) = **393.0**, `op_mc` (265) = 393.0; `mc_income` (81) = **121.0**, `op_mc_income` (259) = 121.0;
   `plants` (88) = **83.0**, `op_plants` (266) = 83.0; `heat` (89) = **200.0**, `op_heat` (267) = 200.0;
   `win_points` (79) = 100.0; `score:my_winning_points` (727) and `score:opponent_winning_points` (728) are appended
   raw (scale 1.0); the achievement columns 1260-1281 are raw 0/1. The plan's "+0.02 raw" for mc/plants/heat/income
   applied to the observation column is **not** +1 of anything: it is +7.86 MC, +1.66 plants, +4.0 heat, +2.42
   mc_income/TR, while `score_*` +1.0 is +1 point. Gate A2's `|mean| >= 0.25 margin pts` is therefore a different
   real-unit bar for every cue (and if "raw" meant +0.02 real MC, the observation delta should be 0.02/393, not
   0.02). **Required:** define every step in real units using the exact `ObservationBuilder.scales()` divisor:
   `delta_obs = step_real / scale` (e.g. +1 MC, +1 plant, +1 heat, +1 MC-income-or-TR point, +1 VP for both score
   columns; or explicitly keep an observation-unit step and report the resulting real-unit step and justify the
   threshold separately for each unit). Lock the exact values in code/tests. Also disclose that the V2 `mc_income`
   column is `player.getMcIncome() + player.getTerraformingRating()` (and `op_mc_income` likewise) - it is a combined
   income+TR cue, not pure income - and that this is still rule-monotone positive but not the pure MC income named
   in the table. `win_points`/`op_win_points` descriptive only is fine (scale 100).

3. **BLOCKING: Module B audits the standalone trio on decision states, not the deployed live search score; and
   phase/mulligan critics are ignored.** Under `zero_world`, `symmetric=true` and `opponentWeight=1`:
   `symmetricScore(mine, oppPublic) = mean_over_nets((logit(mine) - logit(oppPublic)) * 0.5f)` (lines 1547-1557),
   used by `valueAt`/`score`/`scoreBatch`; `PICK_PHASE` uses the dedicated `phase` net and `MULLIGAN` uses the
   dedicated `mulligan` net (`OnePlySearch.choose` lines 2189-2204), not the value trio. The pack rows contain only
   the decision maker's observation (no opponent-public observation or candidate afterstate), so `forward(row)*20`
   is a **standalone trio critic output on a decision state**, not the live search score of any candidate. Plan
   §1.3/§3.2c Step 3/Step 5 currently call it "the deployed value trio's ... as the search reads the trio" and the
   calibration map by type includes `PICK_PHASE`/`MULLIGAN` under the trio. **Required:** (i) rename/redefine Module B
   explicitly as a standalone value-trio function audit and report it cannot observe live symmetric candidate
   values, or evaluate the deployed critic per type (trio for most, `phase` for `PICK_PHASE`, `mulligan` for
   `MULLIGAN`) and label the map accordingly; (ii) either use `phase`/`mulligan` for those types' calibration/cue
   rows (and verify `mulligan` metadata/hashes too) or exclude those types from "deployed critic" claims and report
   all four nets; (iii) do not claim Gate A on standalone trio outputs directly implies live search mispricing -
   it licenses only a pilot whose offline/live gates decide. The equal-weight mean is correct for `aggregate` (mean
   is the default; `aggregate=median` is not set in RUN.json), and `forward*20` is correct for the margin target
   (`margin/20` clipped ±3.0; `train_value.py` line 534), but the symmetric/0.5 and dedicated-net facts must be
   stated.

4. **BLOCKING: no-torch contract vs `critic_probe.py` import.** `ml/critic_probe.py` imports
   `value_weight_layout` from `ml/train_value.py`, and `train_value.py` imports `torch` at module top (line 31).
   Importing `critic_probe` or `train_value` in `decision_value_audit.py` to reuse the layout/forward will violate
   the plan's "analysis-only, numpy/math, no torch" requirement (and may fail in a torch-free environment). Implement
   the weight layout (`mean,std,w1,b1,w2,b2,w3,b3`) and the ReLU forward directly in
   `decision_audit_common.py`/`decision_value_audit.py` (or a torch-free helper), and add a test that imports the
   analyzer with `torch` blocked/absent and checks exact forward equality against `critic_probe`'s formula and
   `model.json` metadata/hash. Also note `critic_probe.py`'s docstring says output is margin/20 clipped at ±3; the
   plan's "weightsSha256 matching Stage 0 hashes" ambiguity in A.3 applies here.

5. **In-sample disclosure must be at the gate, not only Step 5.** `cycle8` is training data for at least one
   member (`value_2` on `c_v8`/cycle8; `value_3` on `world_c8` = `world_ps0` + own-play; verify exact member corpus
   lineage in Stage 0) and `world_ps0` is training data for `value_3`. The plan says "in-sample function audit, not
   a generalization claim" in Step 5, which is honest, but Gate A and the verdict language still call the cue
   result a defect "of the deployed value trio" without making clear that a wrong-sign in-sample derivative is a
   function-sensitivity finding (and a calibration/R2 map is optimistic in-sample, never generalization). State the
   in-sample limitation in §1.3, §3.2c Step 4, Gate A and §5; do not use in-sample R2/AUC as evidence for/against
   target selection (they are descriptive only, as planned), and require the next pilot's held-out
   `ml/comparable.py`/gate check on a pack neither member trained on (or explicitly declare in-sample status for
   any pre-screen).

6. **Cue definitions / gate A details still need exactness (required).** (a) State exact formula for Gate A1:
   `score_my_points` violates pack p iff `mean_p < +0.25` AND `ci_high_p < +0.50` (both packs required), and
   `score_op_points` iff `mean_p > -0.25` AND `ci_low_p > -0.50`; note this allows a positive-but-below-floor
   derivative (intended), and require the same cue to violate in **both** packs; for A2, per pack require
   `expected_sign * mean_p <= -0.25` AND the 95% CI excludes 0 in the violating direction, and the same cue in both
   packs; specify tie-break for equal `|mean|` (fixed cue order) and that all firing cues are reported, with A1
   priority then largest `|mean|` A2. (b) Define the bootstrap precisely for the filtered 0->1 achievement cues:
   game clusters are the distinct sampled games with >=1 eligible row for that cue; per cluster use sum/count; draw
   `G` clusters with replacement, all their eligible rows included; seed `np.random.default_rng(45120)` **per
   (cue, pack)** or one shared stream in locked order (pin one); percentile linear; report n_rows/n_games and
   per-model diagnostics. (c) Multiple comparisons: ~12 resource/income cues + 22 achievement columns tested
   without multiplicity correction; treat Gate A as a pre-registered target-selection screen, report all means/CIs
   and the number of tests, and do not present a single firing as a confirmatory p-value. (d) `achievedBy*` columns:
   verify signs/semantics (achieving a milestone is good for me / bad for opponent; state that only rows with
   base<0.5 are perturbed, and that the column is 0/1); confirm `MILESTONE_TYPES` ordering matches 1260-1281.

---

## D. Thresholds, gates, verdict precedence, and statistical power

1. **Gate B definitions.** `freq = countGe2Menus/games`, `lowConfMenus = gapBucketCounts["0_50"]`,
   `lowConfRate = lowConfMenus/rankedMenus`, `headroom = freq*lowConfRate`; a type qualifies iff
   `countGe2Menus>=100`, `freq>=0.50`, `rankedMenus>=100`, `lowConfRate>=0.50`, and Gate B fires iff max headroom
   >=0.50, tie broken by fixed `PROFILE_TYPES` order; report top 5. With 200 games, `freq>=0.50` means >=100
   count>=2 menus; `lowConfRate>=0.50` means >=50% of ranked menus have gap<=50 units (<=1 margin point by the
   plan's score-unit definition). This is a deterministic census screen, not a hypothesis test; state thresholds
   are locked before data and not tuned after. **Required:** exclude `DIRECT_PATH_TYPES` from Gate B unless their
   live dedicated gaps are measured (see B.2); otherwise a type with partial/fallback-only ranked menus could be
   selected on a biased denominator. Also specify that `rankedMenus==0` gives `lowConfRate=0` and never qualifies,
   and that `noFiniteMenus/singleFiniteMenus` are reported but are not "low confidence" for the bucket (or define
   explicitly whether they belong in headroom).

2. **Gate C false positives (blocking, ties B.2).** As written, `any exercised type with menus>=100 and
   rankedMenus==0` or `countGe2>=100 and rankedMenus==0` fires `AUDIT_COVERAGE_DEFECT` on `PICK_CORPORATION`,
   `BUILD_PAYMENT`, and likely `BUILD_INPUT`/`BLUE_INPUT` even though their live path ranks via dedicated methods.
   Redefine Gate C: (a) `menus<100` for any exercised type (true dead/unexercised type) -> coverage defect;
   (b) for types whose selection path is `search()`/`SearchScores` (the nine non-direct types, minus expected
   `SELL_CARDS` under `sell=false`), `menus>=100 and rankedMenus==0` or `countGe2>=100 and rankedMenus==0` ->
   coverage defect; (c) for direct-path types, require explicit dedicated-path counters from B.2 and only fire on
   counters showing no live ranking/coverage; report them separately otherwise. Keep precedence
   `AUDIT_COVERAGE_DEFECT > AUDIT_TARGET_CUE > AUDIT_TARGET_TYPE > AUDIT_NO_TARGET`; exit 0 for any AUDIT_* target,
   exit 3 for no-target, exit 1 for VOID; write no valid report on VOID and preserve sentinels. `gap<=50` boundary
   must be exact inclusive (`0_50` includes 50; `50_100` means >50 <=100, etc.); tests for 0/50/100/250/500/1000.

3. **Statistical/power disclosure.** The plan's power section is mostly honest (census, <=400 rows/type/pack,
   in-sample, cue screen not strength test). Add: the 400-row sample per type/pack is small for detecting a 0.25
   margin-point/step wrong-sign cue in rare cues (report effective n/n_games and skip thresholds); the
   game-clustered bootstrap on ~400 rows/type with many games having few rows is close to a row bootstrap, so state
   the cluster count and that it does not create precision not present in the sample; no post-hoc change to cues,
   steps, thresholds, seeds, sampling, or gate precedence. Thresholds `freq>=0.50`, `headroom>=0.50`, `gap<=50` are
   arbitrary pre-registered choices; record them as such and do not call a Gate B firing proof of misplay.

---

## E. Commands, paths, tests, operations

1. **Commands/paths.** The locked commands use `C:/ares/tmp/coplan25/` targets, exact 16 flags via
   `gen_corpus.classpath()`, `java -Xmx12g`, `--mode decprofile` with exact `--out/--games/--threads/--seed`,
   launcher refusal of existing `<out>`, `<out>.log`, `<out>.log.meta.json`, meta writing after refusal checks,
   log checks of 16 `[CONFIG]` lines (only `ares.haltOnOutOfMemory=true` extra), `[SEARCH] one-ply on`,
   `[POLICY] models=14 from <bundle>/models/policy`, `[CONFIG] args=..., --mode decprofile`, one `[DECPROFILE]`
   line cross-checked to JSON, and analyzer output only under `C:/ares/tmp/coplan25/` are all sound. Keep `--names`
   read-only from D: (no D: writes), do not touch packs/models/bundles/coplan22/23/24. The plan's Stage 0
   `mvn -s .mvn/settings.xml -q -DskipTests compile` fallback is fine; record `HEAD`, stored `zero_world` commit,
   source-diff hash, classpath/classes hashes in meta as planned.

2. **Tests need a non-frozen test seam (required).** Existing `ml/tests/test_parent_stop_preflight.py` creates
   `tempfile.mkdtemp(dir="C:/ares/tmp/coplan22")` (and `test_stop_label_collect.py` uses coplan21), which
   transiently writes into a frozen output directory. New tests for `decision_audit_common.py`,
   `decision_profile_collect.py`, and `decision_value_audit.py` must use a dedicated temp/test directory outside
   `coplan22/23/24` (e.g. under the approved thermal temp or a cleaned `coplan25` test subdir) and clean up; do not
   modify or overwrite frozen coplan artefacts. To test the analyzer with synthetic tiny model/pack fixtures
   without weakening CLI guards, expose pure functions (`load_value_model`, `forward`, `sample_rows`,
   `cue_audit`, `gates`) and test them directly with fixture directories, while CLI tests use fake/injected validators
   or refusal cases; keep `no torch` tests blocking imports of torch in analyzer modules (do not import
   `critic_probe`/`train_value` in tests either, or mock-block torch before import). Include every new test suite in
   the pre-use gate and keep the listed Java stop-gate/VSTOP/Vgap/ParentStop/SearchConfig/DecisionLogs tests green.

3. **Minor wording/truthfulness fixes.** (a) Stage 0 "model tree hashes ... weightsSha256 matching Stage 0 hashes"
   is contradictory; split tree hash vs recomputed weights SHA (A.3). (b) Stage 0 says `MULLIGAN` menus etc; verify
   parent preflight numbers: `MULLIGAN` 1 000 menus / 500 games in L796/coplan22; 200 games gives ~400, so liveness
   `menus>=100` is okay. (c) `SELL_CARDS` absent under `sell=false` is expected; keep its row in byType with zeros
   and no Gate C defect (unless it appears, which would mean a flag/worktree surprise -> VOID). (d) `decision_profile`
   JSON `gapMin/gapMax` null handling and no NaN/Inf in JSON; `counters` error fields must be 0 in liveness and
   validate lengths/types. (e) Java `SelfPlayMain --mode decprofile` should not start Spring / create output parent
   if args or `--out` existence check fails; preserve sentinels on all failures. (f) Keep the 4 h box; Stage 1's
   three Python modules + Java + tests is tight, so hand off rather than compress tests or skip suites.

---

## F. What the plan gets right

- Correctly abandons the refuted V-gap STOP teacher/KD repair (L797) and chooses a read-only, self-play-only
  new-information audit with no training/generation/cell, C: only, no champion/NETWORK/served inputs in this round.
- Correctly mirrors `ParentStopPrevalence` for seeding/threading/hook restoration and uses `SearchScores.peek`
  non-consumingly; correctly notes `rankThis` behaviour and that `blueAction` free-blue arithmetic runs before
  `choose` (useful for the blue-STOP handover).
- Correctly identifies the pack files/schema/features/names indices and the value-model forward convention
  (`value_mlp`, obs 1282, hidden 512/256, clip 40, margin/20, mean ensemble), with read-only memory-bounded
  sampling and game-clustered bootstrap; correctly pre-registers gate precedence, exit codes, VOID classes and
  RULE ZERO handover; useful exhaustive test list and liveness checks.
- Honest about risk: no guaranteed strength this round, in-sample limits (mostly), and no closure as endpoint.

---

## G. Required changes before implementation (blocking unless marked)

1. **Fix the live-profile coverage blind spot (blocking; B.2/D.2).** Classify `DIRECT_PATH_TYPES =
   {PICK_CORPORATION, BUILD_PAYMENT, BUILD_INPUT, BLUE_INPUT}` as bypassing `OnePlySearch.search()`/`SearchScores`;
   either add read-only dedicated-path counters/gaps or exclude them from Gate C's `rankedMenus==0` rule and Gate B
   headroom; report their fallback-only `unrankedMenus` honestly. Gate C must not call a live dedicated-ranked type a
   silent no-op.
2. **Pin the STOP-id table (blocking; B.3).** Replace "0 for the others" with exact `STOP_ID_BY_TYPE` for the
   stop-bearing types (`STANDARD_ACTION:0`; `BUILD_CARD, PERFORM_BLUE_ACTION, SELL_CARDS, SELL_CARDS_LAST_ROUND,
   MULLIGAN:65535`) and None/absent for the rest; align Java/Python/tests; report internal `BUILD_INPUT`/`BLUE_INPUT`
   stop ids explicitly as not this counter.
3. **Fix cue step units and cue semantics (blocking; C.2).** Use `ObservationBuilder.scales()` exact divisors
   (`mc 393`, `mc_income/op 121`, `plants 83`, `heat 200`, score columns raw 1; achievement 1) to define the
   observation delta for a stated real-unit step (e.g. +1 MC/plant/heat/income-or-TR point), disclose the V2
   `mc_income = mcIncome + TR` meaning, and lock exact deltas/tests; do not call an unscaled +0.02 column step a
   raw unit for all cues.
4. **Fix Module B target/loader claims (blocking; C.3-C.4).** State clearly that Module B is a standalone
   value-trio function audit on decision states (not the live symmetric search score; packs lack opponent-public and
   afterstate observations), and handle `PICK_PHASE`/`MULLIGAN` via their dedicated `phase`/`mulligan` nets or
   exclude them from "deployed critic" claims and calibration labels. Implement the weight layout/forward without
   importing `critic_probe.py`/`train_value.py` (both pull torch); add a no-torch import test.
5. **Resolve model-hash ambiguity (blocking detail; A.3/E.3).** Separate canonical tree hashes from recomputed
   `sha256(weights.bin)` vs `model.json.weightsSha256` for value_1/2/3/phase (and mulligan if used); record both;
   tests pin both; fix Stage 0/Step 3 wording.
6. **Make in-sample status explicit at Gate A/verdict (required; C.5).** State in §1.3, Gate A and §5 that both
   packs are zero-lineage training packs for at least one member, calibration/R2 is in-sample descriptive only,
   and a Gate A firing licenses only a held-out-pre-screened cue-repair pilot (not a live mispricing claim); require
   the pilot's comparator/gate check on a pack neither member trained on (and clarify §6.1 `served_net1282` is
   gate/ruler use only, in a later signed plan, not teacher/corpus).
7. **Pin Gate A/B/C exact formulas and statistics (required; C.6/D.1-D.3).** State exact A1/A2 inequalities and
   "same cue violates both packs", per-pack game-cluster bootstrap for filtered cues (cluster set/seed stream/ratio
   estimator), multiple-cue disclosure/tie-break, exact denominators for stop/override/top1/headroom, direct-path
   exclusion from Gate B, Gate C redefinition, inclusive 0_50 boundary, and no post-hoc tuning; include truth-table
   and boundary tests for each.
8. **Pin profile CLI/hook/JSON exactness (required; B.4-B.5/E.3).** Define `afterChoice` behavior for ignored/
   non-pending/duplicate decisions, `inSearch` early return in both hooks, identities (`totalMenus == sum(byType)`,
   `count1+countGe2==menus`, `ranked+unranked==countGe2`, gap-bucket sums), JSON null for gapMin/Max, atomic/no-partial
   output, Java `--out` refusal before Spring/out creation, and hook behavior-equivalence tests.
9. **Fix test path/guard seams (required; E.2).** New tests must not write into frozen `coplan22/23/24`; expose
   pure functions for synthetic fixtures or use a dedicated cleaned temp dir outside frozen dirs; keep CLI path
   guards strict; no torch imports in analyzer/tests; include all new suites in the pre-use gate.
10. **Clarify owner-value handover (required; A.1).** Keep the one-audit/one-box boundary: no second audit-only
    round after `AUDIT_NO_TARGET` without a new mechanism/pilot; every verdict names its next plan; no closure as
    endpoint; no champion/NETWORK/served inputs in this round; verify `cycle8`/`world_ps0` lineage in Stage 0 and
    record it.

## The one number

**`SearchScores.put` is called only inside `OnePlySearch.search()` (line 2858), while `PICK_CORPORATION`,
`BUILD_PAYMENT`, `BUILD_INPUT` and `BLUE_INPUT` are ranked live by `chooseCorporation`/`choosePayment`/
`rankBuildSlot`/`rankBlueSlot` and bypass it** - so the round-25 profile/Gate C must account for those direct paths
before running, and the cue audit must use `ObservationBuilder.scales()` (mc 393, mc_income 121, plants 83, heat 200)
and the standalone-trio vs symmetric/phase/mulligan distinction before any cue threshold can be interpreted.
