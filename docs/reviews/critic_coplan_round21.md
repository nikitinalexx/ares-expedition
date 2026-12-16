# Review 52 - round 21: the co-planner's plan (`docs/COPLAN_round21.md`)

Adversarial critic (METHOD 27/28), round 21. Read in full: `docs/COPLAN_round21.md`; `docs/LEDGER.md` rows
L761-793; `docs/reviews/critic_coplan_round20.md`; `docs/METHOD.md`; `docs/PLAN_ZERO.md`; `docs/NOW.md`;
`docs/COPLAN_round19.md`; and read-only checks on `RelabelGreedy.java`, `RelabelQ.java`, `SelfPlayMain.java`,
`SimulationProcessorService.java`, `AiService.java`, `AiFirstPhaseActionProcessor.java`, `OnePlySearch.java`
(`search`/`rankThis`/`stopMargin`/`gatesMenu`/`bestOfStop`/`symmetricScore`/`innerChoice`), `AgentDecisionService.java`
(`choose`/`buildCard`/`playBuildCard`), `DecisionProbe.java`, `Determinizer.java`, `NeuralPolicy.java`,
`BuildCardDecisions.java`, `CardFeatures.java`, `MlpPhaseModel.java`, `MarsGame.java`; `ml/gen_corpus.py`,
`ml/train_policy_ce.py`, `ml/phase_model.py`, `ml/brick_gate.py`, `ml/comparable.py`, `ml/league_run.py`,
`ml/bundle_vs_network.py`, `ml/stop_pilot_screen.py`, `ml/league_pilot_screen.py`, `ml/tests/*`; live artefacts
`C:/ares/bundles/zero_world/RUN.json` (16 flags), `models/policy/BUILD_CARD/model.json`,
`models/policy/MODEL_INFO.json` (prev chain 9 laps through `C:/ares/runs/zero_cycle8/policy` ... `zero_cycle1/policy`),
`C:/ares/tmp/coplan20/preflight.json`, `C:/ares/pack` listing, target-path absence and C: free (~187.35 GiB).
No code, plan, ledger, cell, generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES.** The primary creates genuinely new **action-conditioned counterfactual outcome
labels at current deployed `zero_world` states** (STOP vs the deployed BUILD_CARD action in K shared determinized
worlds), not off-policy value rows, not raw forced-STOP imitation, not a same-data single-brick tweak. The labels
come from states of the current deployed player and the consumer is the policy head whose STOP argmax **actually
controls live play under the deployed `rankThis` flags** (verified in code: `BUILD_CARD` is not in
`policyChoiceTypes`, `fullTypes` empty, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN`; a policy STOP
argmax passes through `rankThis` and returns STOP; any non-STOP argmax returns `bestCard`). The screen is on
held-out decisions and the cell measures real play. **However**, the plan as drafted leaves the ACT arm
underspecified/unpinned, does not test that both arms force the intended action in the same world seeds, has
exactness defects (14 vs 16 flags, modelHash wording, VOID/FILTER mapping, missing shared split/manifest spec,
no noise/power accounting), and needs those changes before implementation. Exact changes are in §E.

---

## A. Scientific judgment: new information, mechanism, prior, owner steer

1. **Rounds 19/20 lesson is correctly addressed.** Rounds 19 (forced-STOP value corpus) and 20 (league value corpus)
   produced off-policy/other-distribution rows whose outcomes/margins belong to a different policy/opponent, and the
   value critic was evaluated on the unchanged current `cycle8` distribution against volume-matched on-distribution
   rows; both filters rejected on R2 for exactly that reason (L792/L793). This plan does **not** train a value critic,
   does not augment cycle8 with shifted rows, and does not use a teacher/opponent corpus. It measures the causal
   effect of the **live stop-gate action** at states the deployed self-play player actually visits, with the deployed
   player playing the continuation. The information is new (counterfactual terminal-margin pairs; none exist in the
   lineage corpus: 0 STOP-chosen `count>=2` rows in cycle8+world_ps0, L791/L792) and the consumer is the head that
   actually changes play. This is the right alignment, and it is not a same-data tweak.

2. **Mechanism verified in code (with a caveat on the drafted ACT arm).**
   - `BuildCardDecisions.build` always appends `STOP` with id `CardFeatures.STOP_ID = 0xFFFF = 65535`
     (`candidates = sorted cards + STOP`), `count>=2` means at least one card plus STOP; `Force` finds a candidate
     by **id**, not index; missing id throws `IllegalStateException`.
   - Under `zero_world` flags, for `BUILD_CARD`, `rankThis = rankOnly && !fullTypes.contains(BUILD_CARD)` is true;
     `OnePlySearch.search`: if `policy < 0 || options.get(policy).id()==STOP`, with `stopMargin=0`, `mustBuild=false`,
     `gatesMenu(BUILD_CARD,player)` false (`junkGate=MULLIGAN` only) → `marginSaysBuild` false, `freeRemoval` false
     → returns `policy` (STOP). If policy argmax is a card, returns `bestCard` (V-best card). `buildCard` converts a
     chosen STOP into `Optional.empty()`, after which the normal `processAgentTurn` path (UNMI or skip) runs exactly
     as for a real policy STOP. So the trained policy STOP gate genuinely affects play; card argmax order is a no-op
     under these flags (any non-STOP argmax yields the same V-best card).
   - Therefore the ACT arm must be **the deployed player's actual action** on that menu — in deployed `rankThis`,
     that is the search-chosen `bestCard` (or policy STOP, but the parent has zero positive STOP labels on
     `count>=2`; probe must reject/refuse deployed STOP) — and the STOP arm must be the forced STOP id 65535. The
     draft says ACT is "the deployed player's own choice" and proposes a read-only recording hook in the "greedy
     arm", but does not say whether the ACT arm is forced to the recorded id in all K worlds. Existing
     `RelabelGreedy.captureWithRetry` plays the greedy arm **unforced** (`playOut(..., null, worldSeed, true)`) with
     a separate `DecisionProbe.Hook` only if added. If the greedy arm remains unforced, the actual ACT card can in
     principle vary across the K determinized worlds/search seeds, while the row stores one
     `deployedChosenIndex/Id` recorded from one world; then `actWorlds` averages different actions and the training
     target index may not be the action whose outcome was measured. This is a blocking specification gap (§E.1).
   - Both arms currently run the deployed continuation (search on, both seats AGENT, zero_world flags) and share
     world seeds: `playOut` calls `Determinizer.shuffle(sim, uuid, worldSeed)` and pushes
     `new Random(worldSeed ^ PLAYOUT_SALT)` onto `ScopedRandom`; both arms are `new MarsGame(snapshot)` copies.
     `Determinizer` does not change observable state; `Decision` observation contains no hidden info. This is the
     METHOD 26 shared-world, common-random-numbers design. It still needs pinning and tests that the same seeds are
     actually passed to both arms and that the force actually fired in every world/arm (§E.1/E.2).
   - Continuation caveat is correctly stated: labels are one-step counterfactuals under the **current deployed
     continuation** (policy-conditional); a policy STOP head changes future continuations, so the cell measures the
     whole-player effect. This is honest and should stay prominent. A PASS does not claim global equilibrium.

3. **Prior and developer alignment.** Prior **low-moderate** is honest: old critic stop gate was -2.5/-3 points;
   old paired-world labels at BUILD_CARD were noisy (K=10 argmax agreement 39.6 %, world sd ~20-25, L583/L615);
   policy-head CE/listwise/laps were null/NO_GO (L763/L791); stopping may be harmful on most states. The plan is
   self-play only (both seats AGENT on the zero_world bundle), no champion/NETWORK data/corpus/teacher, no external
   opponent corpus, no deployed hand-written rules (Java changes are pilot-only `RelabelGreedy`/`SelfPlayMain`
   instrumentation), no old-vs-new, no main/served edits, no D: writes, no model/bundle deletion. The consumer is a
   fine-tuned existing policy head; the new Java CLI flags (`--seed0`, `--minTurn`, `--maxTurn`, `--forceId`) must
   not leak into RUN.json or the bundle.

4. **Pilot/filter power and noise (K=8) — needs explicit accounting.** The pilot filter (>=200 valid states, >=50
   states `turn<=8`, >=50 `turn>=9`, split-half sign agreement >=0.60, >=20 % states `delta_i>+2` and both halves
   >0, arrays differ >=10 %, deployed non-STOP) is sensible and has teeth against pure noise (sign agreement under
   a null is ~0.5; positive-share with both halves >0 and mean >+2 is not a trivial bar). But K=8 gives noisy
   per-state `delta_i` (SE = paired-diff world sd / sqrt(8)); the 2,400/800 state counts are states, not worlds. The
   plan records median within-state world sd but does not state a power/noise calculation, an SE distribution, or
   an MDE; the full-label threshold `delta_i > +1.0` is applied to noisy means, and the TEST precision/expected-gain
   bootstrap is currently a state-level bootstrap that treats each noisy `delta_i` as a fixed outcome. That is
   conservative for variance only if the noise variance is included, but it does not explicitly model the K-world
   label-estimation noise. Require (a) pilot reports paired-diff world sd, SE at K=8, split-half covariance /
   reliability, and MDE at 160 TEST states; (b) TEST screen uses a pre-registered **two-level bootstrap** (resample
   states and, within each resampled state, resample its K paired world differences; or an equivalent conservative
   CI that includes world-label-estimation noise) for precision and expected gain, with exact handling of
   resamples with zero predicted STOP; (c) bars stay pre-registered; report power so a NO_GO is a statement about
   this design at this K/state count. A candidate trained on TRAIN noisy labels and evaluated on independent TEST
   states cannot mechanically overfit TEST noise; the independent-state split + two-level CI + the play cell is
   what separates label-noise fitting from real gain. Also include the full-stage row floor and turn/seat liveness
   checks explicitly.

5. **Full/train/screen design: mostly sound; fix exactness.** Split 60/20/20 on 800 row-order indices happens to
   give exactly 480/160/160 (verified: multiplication by 2654435761 mod 1000 is a permutation on 0..799), but using
   the recorded **position/seed key** instead of row order is safer (rows may be missing; row-order indices shift)
   and makes pilot/full disjointness auditable. The screen's precision/expected-gain definitions are right for a
   one-step stop gate; parent STOP count 0 on TEST is a valid parent/export integrity check (else VOID). The train
   label-fraction band [0.10,0.60] should be justified strictly as a training-balance guard (not a quality verdict:
   >60 % STOP labels would not make the scientific result bad); define its NO_GO/VOID exit mapping, and resolve the
   duplicate/contradictory `candidate val CE < parent val CE`: choose one place (preferably screen gates it; trainer
   exports the best-val epoch and records parent val CE), or if trainer refuses before export define NO_GO vs VOID
   and never leave a partial run. Do not let screen and trainer implement split/label/manifest separately: share a
   single `ml/stop_label_common.py` helper (METHOD 29: imported, never copied) for validation, label rule, split,
   manifest SHA256 and bootstrap.

---

## B. Read-only verification of code/data/commands/feasibility

1. **Java changes feasible.** `RelabelGreedy` exists with `Row` record, `ExploreCapture`, `Force`, `playOut`,
   `captureWithRetry`; `SelfPlayMain --mode relabel` exists and accepts `--out --type --rate --worlds --threads
   --forcePhase --require`. `CardFeatures.STOP_ID = 0xFFFF = 65535`; `BuildCardDecisions` always appends STOP.
   Adding `turn/seat/count/menuIds/menuFeatures/deployedChosen*/stopIndex/stopWorlds/actWorlds` to `Row` is
   mechanically feasible; Jackson records serialise existing `float[]` and `double[]` fields (RelabelQ already
   writes `double[] worlds`, `float[] observation`). Caveats:
   - `ExploreCapture` currently computes targetTurn `1 + new Random(seed).nextInt(20)` from the attempt seed
     (`seed*31+attempt`); the new `minTurn/maxTurn` must be drawn from the same deterministic seeded attempt RNG
     and eligibility must require `minTurn<=turn<=maxTurn`; legacy default (0,0) must reproduce old behavior
     (pinned test).
   - `captureWithRetry` retries up to 10 attempts on no capture; rows can be fewer than positions; `position` is
     `(int) seed`; with seed0 ~3.9M safe, but validate range or use long.
   - `SelfPlayMain.relabel` currently returns exit 1 only if `report.positions()==0`; it does not assert the number
     of rows requested; collector must check non-empty/malformed and probe checks the floor. Add loud validation in
     `SelfPlayMain`: `minTurn>maxTurn` error; one of min/max zero with other nonzero error; `--forceId`/`--forcePhase`
     conflict if positive and different; `positions/worlds/threads<=0` error; `rate` finite in (0,1]; unknown
     forceId/missing STOP in an eligible captured BUILD_CARD menu -> error, not silent skip; both testable without
     mocking/Assumptions.
   - Both arms should install a `DecisionProbe.Hook` (one-shot `Force` with id 65535 vs deployed id) so neither arm
     falls into `DecisionLogs` recording; existing `playOut` with `hook=null` clears the probe and `choose` records
     every decision (and runs any non-off generator hooks), a subtle asymmetry versus the Force arm. Pin this in
     Java tests.

2. **`RelabelGreedy` shared-world mechanism verified, but pin ACT.** `playOut` computes
   `Determinizer.shuffle(sim, uuid, seed)` and `ScopedRandom.push(new Random(seed ^ PLAYOUT_SALT))`; both arms
   with the same `worldSeed` from `new MarsGame(snapshot)` give common random numbers. `Force` ignores search-busy
   and other seats; `RelabelHarnessTest` already pins force-by-id/one-shot/busy/other-seat/missing-id;
   `PhaseForkCaptureTest` pins capture eligibility and deterministic playOut. Add tests: (a) STOP and ACT arms
   receive the same `worldSeed` list and same snapshot; (b) ACT arm forces the recorded deployed id in all K worlds
   (not an unforced greedy arm), with `Force.used` asserted after every arm/world; (c) deployed-choice recorder
   ignores search-busy/other-seats and returns the final chosen index (including search's bestCard, not policy
   argmax); (d) synthetic differing fixture makes `stopWorlds != actWorlds` at the expected worlds and both arrays
   have length K finite; (e) row JSON round-trip carries `menuFeatures` shape count×269 finite, observation 1282,
   `stopIndex`, `deployedChosenIndex/Id`, `turn`, `seat`, unique position key; (f) `--seed0`/minTurn/maxTurn
   semantics and legacy default unchanged; (g) under zero_world-like flags (or a direct rankThis unit fixture)
   policy STOP returns STOP and non-STOP returns bestCard, confirming the live gate.

3. **Command/flag/path inventory.** `gen_corpus.classpath()` exists (`target/classes` + `target/cp.txt`);
   `SelfPlayMain` prints `[CONFIG] ares.*` lines, `[SEARCH] one-ply on`, `[POLICY] models=14` when loaded;
   `bundle_vs_network.py` has `--bundle --games --concurrency --seed --out` (no `--record` in plan; good);
   `league_run.py --axis bundle --pairs ... --swap --games 2000 --concurrency 12 --seed ... --members name=path
   --out ...` is the established cell CLI and `--members` takes `<bundle>/models`; forward gate strict on candidate,
   opponent lenient; `--gate-off` should appear only on the declared ruler-side reverse champion anchor.
   `brick_gate.py ... --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion
   C:/ares/bundles/2026-12-12_ach1282/models` exists; lineage mode requires policy chain laps==9 (verified parent
   chain is 9 laps: `zero_world` prev `zero_cycle8` ... `zero_cycle1`). `zero_world/RUN.json` has **16 flags**
   (12 non-model + 4 model-path), not 14; the plan's §3.2b "asserts 14 flags present" contradicts its own §3.1/16
   and the unit-test line "all 16 bundle flags" — fix to exact 16-key set (allow no extra keys; reject generator-only
   keys). `C:/ares/pack/{cycle8,world_ps0,seed_zero,served_net1282}` exist; `D:/ares/tmp/names_2026-12a.json`
   exists read-only; target paths absent; C: free ~187.35 GiB.

4. **Model export/gate/bundle exactness.** `phase_model.load_exported`/`numpy_forward`/`export_from_arrays` exist;
   `BUILD_CARD/model.json` currently has `schemaHash 6c7f954ec4d05e94`, `modelHash 2773f40e76a04475`, obsSize
   1282, candFeatures 269, hidden [256,128], clip 5.0, weightsCount 432901, weightsSha256 `0dbfeeac...`;
   `MODEL_INFO.json` prev `C:/ares/runs/zero_cycle8/policy`. The plan's phrase "writing new modelHash" is wrong:
   `modelHash` is a hash of the schema (decision type/obs/cand/layout) and must be **preserved** as
   `2773f40e76a04475`; `decisionType` must be passed as `BUILD_CARD` (default in `phase_model.export_from_arrays` is
   `PICK_PHASE`), and only `weightsSha256`/`weightsCount`/`reference.json` change. Write `MODEL_INFO.json` with
   preserved `prev` (9 laps), truthful `fine_tuned_from`/trainer/data/stopq fields, no stale `ce_metrics.json`,
   `stopq_metrics.json` + `DONE`; assert non-target 13 head dirs byte-identical, BUILD_CARD weight hash distinct,
   candidate export forward matches torch/reference; gate/bundle flags as above. Bundle copies zero_world, replaces
   only policy dir, updates all 4 model-path flags, preserves `built_from.value/phase/mulligan`, `flags_from`,
   `commit`, `lineage.cycle=9`; non-model flags equal zero_world excluding the four model-path keys; no
   generator/explore/stop/opponent/noSwap/phaseProfile/prefer/generation/plan keys.

5. **Cost/time/disk.** Java+Python pilot instrumentation/tests ~1-1.5 h is plausible. Playout cost: each position
   does one capture game (currently runs to completion) plus 2*K full continuations from roughly target turns
   1-20 out of ~34-round games under search oneply. Measured search-on throughput ~3.1 games/s at 14 threads
   (gen corpus round 18) → 240 positions × ~16 continuations ≈ 3,840 games ≈ 15-25 min; smoke 6×4≈24 games ~1-2 min;
   full 800 positions ≈ 12,800 continuations ≈ 50-75 min (within the 150 min box). Estimates are consistent with
   the plan (pilot 15-35 min, full 35-90 min) if Force hooks disable DecisionLogs; record actual elapsed. JSON is
   ~small (<0.3 GiB; actual size to be recorded); no raw/pack/merge/temp mix; C:-only writes; no D: writes; no
   deletion of models/bundles; labels/logs/run/bundle kept as evidence. 7 h box/clock and post-PASS confirm
   (4k pooled) + anchors (NETWORK 4k, champion 4k/direction) fit ~70 min after cell; keep the "no cell without
   ~60 min left" rule and hand anchors to next signed step if box ends.

6. **Probe/collector/screen/trainer test feasibility.** Existing test suites (`test_league_pilot_screen.py` 11,
   `test_stop_pilot_screen.py` 10, `test_distill.py` etc.) are sound templates; `cluster_bootstrap` exists but is
   game-clustered for value rows and is not the right estimator for state-level quantitative deltas; write a
   state-level (and two-level world) bootstrap clearly. New Python tests four files are feasible with temp files
   and synthetic fixture models; ensure no Assumptions skips; include `test_train_stop_policy.py` and
   `test_stop_label_screen.py` in the pre-use test command (plan's Stage 1 command lists only collector/probe and
   stale existing suites).

---

## C. Owner constraints / isolation

- Self-play only: labels from fresh games with both seats AGENT on `zero_world`; continuation both seats deployed
  `zero_world`; no champion/NETWORK data/models/teacher/corpus; fixed rulers only as post-PASS anchors; no external
  opponent corpus. Good.
- No hand-written rules deployed: Java changes are pilot-only `RelabelGreedy`/`SelfPlayMain --mode relabel`
  instrumentation; no change to `OnePlySearch`/`AgentDecisionService`/models/layout; candidate bundle flags equal
  zero_world excluding 4 model paths and no new Java flags leak into RUN.json; labels are a training-data teacher
  outside the player, consumer is a fine-tuned existing policy head. Good.
- No old-vs-new, no main push/served edit, no model/bundle deletion, no D: writes (enforce C:-only output guards in
  new scripts; names JSON read-only from D:), `disk_audit` before any space response. Good.
- Do not present NO_GO/NULL as endpoint: §6 names concrete next attempts; keep RULE ZERO hand-over; attribute PASS
  honestly (one-step policy-conditional STOP/ACT labels, one policy head, cell decides; no corpus/value claim).

---

## D. What the plan gets right

- Correct diagnosis of rounds 19/20 mismatch and a genuinely different information type: paired counterfactual
  STOP-vs-ACT terminal-margin labels at current deployed states in shared determinized worlds, consumed by the live
  BUILD_CARD policy stop gate; not value augmentation, not raw random forced-STOP imitation, not search-score
  distillation.
- Exact live-gate mechanism is real and verified (STOP id 65535, rankThis returns policy STOP, non-STOP returns
  bestCard; policy head can affect play).
- Cheap pilot first (240 states × K=8) with pre-registered liveness/reliability/opportunity bars before full 800,
  and a held-out TEST precision/expected-gain screen before any bundle/gate/cell; honest low-moderate prior and
  clear policy-conditional activation caveat.
- Good isolation, no champion/NETWORK data, no corpus/pack spend, disk/time/retention, target-path absence, `--out`
  refusal, gate/cell/anchor commands, RULE ZERO alternatives.

---

## E. Exact changes required before implementation

1. **Pin the ACT arm to the actual deployed action and require Force firing (blocking; §1.4/§3.2a/§3.2c/§4).**
   Define the exact protocol: at capture, record the deployed player's actual chosen index/id on the captured
   `BUILD_CARD` menu (e.g., from the capture hook's own `afterChoice`, or a single recorded probe world on the same
   snapshot; it must be the final search/rankThis action, and must be non-STOP; if the deployed action is STOP,
   treat that position as ineligible/retry or record explicitly, do not silently use it as ACT). Then for each of
   the K shared worlds create `new MarsGame(snapshot)`, use the same `worldSeed` for both arms, and force by id:
   STOP arm `Force(BUILD_CARD, 65535, capturedUuid, search::isBusy)`, ACT arm `Force(BUILD_CARD, deployedChosenId,
   capturedUuid, search::isBusy)` — not an unforced greedy arm for ACT. Assert in Java that `Force.used` is true
   exactly once in every world of both arms, that the menu contains both ids, and that the two arms' world seeds and
   snapshot are identical; throw/record VOID if not. Both arms must install equivalent `DecisionProbe.Hook`s (no
   DecisionLogs recording asymmetry). Record `deployedChosenIndex`, `deployedChosenId`, `stopIndex`, per-world
   `stopWorlds`/`actWorlds` (paired by world), and ideally per-world world seed/forced id (or make them derivable
   from position+world). Add Java tests for ACT id forcing in all K worlds, Force.used failure detection, same-seed
   pairing, and a synthetic differing fixture.

2. **State/assert the live-gate mechanism in the plan and tests (blocking confirmation; §1.3/§1.4/§3.5).**
   Record explicitly that under the preserved `zero_world` flags (`BUILD_CARD` not in `policyChoiceTypes`,
   `fullTypes=""`, `stopMargin=0`, `mustBuild=false`, `junkGate=MULLIGAN`) a trained policy STOP argmax returns STOP
   from `OnePlySearch.search` while any non-STOP card argmax returns the V-best `bestCard`; card ordering is a no-op
   for play and the STOP gate is the live behavior. Add a pinning test (or an existing-test/preflight assertion) and
   require bundle/gate/cell checks that the candidate's 12 non-model flags equal zero_world and no flag enables
   `policyChoice`/`fullTypes`/`stopMargin`/`mustBuild`/`junkGate` on BUILD_CARD. Also note that the ACT training
   target (`deployedChosenIndex`) is the search/V-best card, not the parent policy's card argmax; a PASS attributes
   the play difference to the stop gate, not card ordering.

3. **Fix flag count and collector exactness (blocking; §3.2b/§3.1/§4).** Change "asserts 14 flags present" to the
   exact 16-key set of `zero_world/RUN.json` (12 non-model + 4 model-path), reject missing or extra keys, reject
   all generator-only keys, and assert the exact 4 model paths/obs layout/13 search types; unit test command
   contains all 16 `-D` flags and no others. Collector must refuse existing `<out>` **and** `<out>.log` (preserving
   sentinels), canonicalise and require C: paths for out/log (no D: writes), require Java exit 0 + existing
   non-empty JSON list, and record rows/elapsed/config log lines. Add checks for all 16 `[CONFIG]` lines, `[SEARCH]
   one-ply on`, `[POLICY] models=14`, and exact model paths in smoke.

4. **Make probe VOID/FILTER_REJECT mapping exact and testable (blocking; §3.2c/§3.3).** Classify as **VOID exit 1**
   (fix/rerun identical config, no scientific reject): malformed/non-finite/short/long rows, observation length !=
   1282, count<2, missing/duplicate 65535, stopIndex mismatch, menuFeatures shape/finite failure, arrays length/K
   mismatch or K not constant expected (smoke 2; pilot/full 8), non-finite values, duplicate position/state keys,
   deployed chosen invalid/STOP, seats missing/outside {0,1}, names mismatch, collector exit failure/missing JSON,
   rows below floor (pilot >=200; full >=640), turn coverage failure, arrays identical on >90 % states (no-op).
   **FILTER_REJECT exit 3** only for the pre-registered quality bars (split-half sign agreement <0.60; positive-stop
   share <0.20 at delta>+2 with both halves >0). `--stats-only` (full) must evaluate structure/liveness only:
   PASS_STATS exit 0 or VOID exit 1; no quality REJECT path and no training/import torch. Define full liveness
   floors explicitly (rows>=640, unique positions, both seats present, early `turn<=8` and late `turn>=9` floors,
   arrays differ >=10 %, finite label arrays) and write a truth-table test.

5. **Power/noise accounting for K=8 and the TEST screen (blocking; §3.2c/§3.3/§3.4).** Pilot stats must report
   per-state paired-difference world sd, its median/IQR, SE of `delta_i` at K=8, split-half true-variance/reliability
   estimate, and MDE/power for the planned 160 TEST states; keep the pre-registered pilot bars unchanged (do not
   tune after data). Full/TEST screen must define `delta_i` and per-world `d_iw` explicitly, use a deterministic
   **two-level bootstrap** (resample states; within each state resample its K paired world differences, B=4000,
   seed 39102) for predicted-STOP precision and expected gain CIs, or an equivalent explicitly pre-registered
   conservative CI that includes world-label noise; specify exact handling of resamples with zero predicted STOP
   (ratio undefined) and report the number of valid resamples, exact numerators/denominators, and percentile
   convention; add tests for zero-stop resamples, CI determinism, and known synthetic values. Keep the GO bars
   (TEST>=120, parent STOP==0 else VOID, stop_rate [0.02,0.50], n_stop>=10, precision>=+3.0 CI low>0, expected gain
   >=+0.5 CI low>0, candidate val CE < parent val CE); report MDE so NO_GO is a measured statement about this design.

6. **Single-source label/split/manifest helper and exact split key (blocking; §3.4.2-§3.4.4).** Create
   `ml/stop_label_common.py` (or equivalent imported helper) used by probe/trainer/screen for: row validation,
   `delta_i`, label rule `qualityStop = delta_i > +1.0`, split key **recorded position/seed key** (recommended:
   `uint64(positionKey)*2654435761 % 1000`, not raw row-order index) into TRAIN/VAL/TEST (<600/600-799/>=800),
   exact manifest serialisation + SHA256 (sorted keys per split), and bootstrap. Record exact sorted state-id sets
   + SHA256 in `stopq_metrics.json`; screen recomputes with the same helper and refuses on mismatch/VOID. Define the
   train STOP-fraction band [0.10,0.60] as a training-balance guard with explicit exit code (NO_GO exit 3 vs
   malformed VOID exit 1) and note >60 % is not a scientific failure; state whether trainer or screen enforces
   `candidate val CE < parent val CE` (do not duplicate/contradict); trainer selects best epoch by lowest VAL CE
   (record all epochs + parent val CE), never uses TEST; add both trainer/screen tests to pre-use commands.

7. **Exact trainer/export contract (blocking; §3.4.3).** Specify CLI `--drop-threshold` meaning (label delta
   threshold, default 1.0) and all flags/refusal checks; warm-start `phase_model.load_exported` from
   `parent/BUILD_CARD`, exact Head architecture/CLIP 5.0/mean-std buffers frozen (assert unchanged), train only
   BUILD_CARD CE over `count` real candidates with target `stopIndex` if qualityStop else `deployedChosenIndex`;
   Adam lr 1e-4 wd 1e-2 batch min(64,n_train) <=6 epochs, deterministic CPU/seed; handle ties/best epoch. Export:
   pass `decision_type="BUILD_CARD"` and **preserve** `modelHash=2773f40e76a04475` and
   `schemaHash=6c7f954ec4d05e94`, obsSize 1282, candFeatures 269, hidden [256,128], clip 5.0; update only
   weightsSha256/weightsCount/reference; write truthful `MODEL_INFO.json` preserving `prev=C:/ares/runs/zero_cycle8/
   policy` (9 laps) with `fine_tuned_from`, omit stale `ce_metrics.json`, write `stopq_metrics.json` + `DONE`;
   assert 13 non-target head dirs byte-identical, BUILD_CARD weight hash distinct, export forward equivalence.
   Tests: tiny synthetic parent model dir + labels (split/hash/band, label rule, CE only BUILD_CARD, byte-identity,
   prev/9 laps, MODEL_INFO truth, hashes/schema preserved, forward match, deterministic seed, `--out` refusal
   sentinel, malformed/nonfinite/empty train loud error, `--stop-fraction-min/max` refusal).

8. **Stage 0/2/3 smoke and full liveness/config exactness (required; §3.1/§3.3/§3.4).** Smoke must verify exit 0,
   rows (6/>=5), each row's full schema (observation 1282 finite, menuFeatures count×269 finite, menuIds/stopIndex,
   deployed chosen non-STOP/index correspondence, turn range, seats), `[CONFIG]` all 16 flags and no generator
   keys, `[SEARCH] one-ply on`, `[POLICY] models=14`, exact models path, and stop/act arrays differ in at least
   one world/position; add checks that row JSON has the paired-array lengths and world seeds. Full collection must
   assert pilot/full position/seed key sets disjoint (different seed0 namespace), records actual rows/elapsed/K,
   and keeps all labels/logs under `C:/ares/tmp/coplan21/`; no raw/pack/merge; no D: writes; C free audit.

9. **Small record/command fixes (required).** Fix "14 flags" everywhere; clarify cycle8/world_ps0 generators are
   `zero_cycle7`/`zero_cycle8` (the 54k corpora are not `zero_world` games; the probe's fresh labels are
   zero_world self-play); add exact confirm command for seed 39110 (`--games 2000 --swap --concurrency 12 --seed
   39110 --members ... --out C:/ares/tmp/coplan21/stopq_confirm`), exact anchor commands already present, and
   include `test_train_stop_policy.py`/`test_stop_label_screen.py` in the test gate before Stage 3/4; ensure
   `--out` refusal in every writer and C:-only output guards. Keep `--gate-off` only on the declared ruler-side
   reverse champion anchor; no gate-off on candidate; one cell at a time; no generation/training during cell.

---

## The one number

**0** — positive STOP-chosen training labels on `BUILD_CARD` `count>=2` menus in the lineage's 54 000 own-play
games (`cycle8` + `world_ps0`: 50 212 + 38 364 raw STOP-chosen rows, all `count==1`; 0 kept `count>=2`), while the
deployed policy's argmax is the live binary STOP/ACT gate under `rankThis` and the fresh paired STOP-vs-ACT labels
would be the first positive quality labels. The plan's direction is sound and aligned with the owner's off-policy
mismatch critique, but it is signable only with the §E changes: pin the ACT arm to the forced deployed action in
shared worlds with assertions, fix the exact flag/exit/modelHash/split/bootstrap/power specifications, and keep the
pre-registered pilot/screen/cell bars.
