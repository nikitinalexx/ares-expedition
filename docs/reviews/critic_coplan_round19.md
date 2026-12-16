# Review 50 - round 19: the co-planner's plan (`docs/COPLAN_round19.md`)

Adversarial critic (METHOD 27/28), round 19. Read in full: `docs/COPLAN_round19.md`; `docs/LEDGER.md` rows 761-791; my
reviews 48/49/49b (`docs/reviews/critic_coplan_round18.md`); `docs/METHOD.md`; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and
read-only checks on `ml/gen_corpus.py`, `ml/pack_and_prune.py`, `ml/pack_dataset.py`, `ml/corpus_audit.py`,
`ml/pack_merge.py`, `ml/train_value.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`,
`ml/comparable.py`, `ml/ares_data.py`, `ml/tests/*`; `OnePlySearch.java` (constructor, `busy`, `report`, startup),
`AgentDecisionService.java` (`choose`, `buildCard`, `saveProbeIndex`, `explore`, property reads), `BuildCardDecisions.java`,
`DecisionLogs.java` (`record`/`finish`/`sampled`/RANKING), `Decision.java`, `ScopedRandom.java`,
`SearchConfigLivenessTest.java`; `C:/ares/bundles/zero_world/{RUN.json,models/value_1}`, `zero_world_treat`,
`champion_nosell_l5/RUN.json`, `C:/ares/pack/{cycle8,world_ps0,served_net1282}` manifests + read-only numpy audit of
`BUILD_CARD` packs, `D:/ares/tmp/names_2026-12a.json`, target paths absent, C: free. No code, plan, ledger, cell,
generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES.** This is genuinely new self-play data (a new generator-only flag and a new corpus, not
another same-data single-brick tweak), it respects the owner's self-play/no-teacher/no-D:-write constraints, and the
structural gap it targets is real and verified (0 STOP-chosen BUILD_CARD rows on count>=2 menus in 54 000 lineage games).
But the plan overstates what the new data does for its chosen consumer (`value_1` cannot see the STOP-chosen labels), its
Stage 2 pilot/filter checks only liveness/row counts and has no mechanism-validity criterion (owner requires "a real
mechanism and pilot/filter before large spend"), the Java flag's confound/refusal list misses real live properties and
hooks, and the clock rule is internally inconsistent. Exact required changes are in §E; with those changes the plan is
implementable.

---

## A. Scientific judgment: new information, mechanism, prior, consumer, pilot validity

1. **New information is real, but the plan conflates two different kinds.**
   - The corpus creates (a) **new trajectories/states/outcomes** from 18 000 self-play games in which 15% of card-offering
     BUILD_CARD menus are forced to STOP, and (b) **binary STOP-chosen labels on count>=2 menus** (currently 0 in
     cycle8/world_ps0). Both are genuinely new information; this is not a same-data variant on existing packs, and it
     satisfies the owner's "must create NEW INFORMATION" gate in form.
   - **But the primary consumer is a value member (`value_1` -> `v_stop`), and `train_value.py` uses only `obs` and the
     final `margin` label per row; it never reads the chosen action/STOP index.** Thus the headline new information
     ("stop-on-card boundary STOP labels") is **not consumed at all** by the primary experiment. What the value member
     consumes is only (a): more/different state distribution and the outcome labels of a perturbed 15%-forced-stop policy,
     merged 2:1 with existing cycle8. The plan's own table says "value/policy data contain no stop-on-card boundary
     transitions", but then tests a value member whose training stream does not use the boundary action label. This must
     be stated explicitly and the mechanism reframed: the value mechanism is **state-distribution enrichment** (declined
     builds -> held cards / higher MC / different future build opportunities, with their real game outcomes), not "the
     value net learns the stop boundary." If the STOP labels are the target information, their direct consumers are a
     stop-gate/policy head or a counterfactual Q label—not the value member.
   - **Is the value member the right consumer, or policy CE?** As designed, value is the *more defensible* consumer of
     forced exploration than raw policy CE: random forced STOP is not a quality demonstration, so CE/listwise on forced
     STOP labels would teach "stop arbitrarily 15% of the time", i.e. imitate noise (METHOD 22; the same class as
     mulligan-learned-from-random-discards, METHOD 2/L21). The plan's §6 #1 ("train a policy head by CE/listwise on a
     stop-boundary-explored corpus") is therefore **not a valid automatic next step** as written: a policy stop head must
     be trained on *quality* stop labels (counterfactual/paired outcome labels, or search-consistent/advantage-filtered
     labels, or a stop-gate treatment with its own mechanism), not on raw random forced STOP. Keep value as primary only
     if reframed as state/outcome enrichment and paired with a validity filter; revise §6 #1 accordingly.

2. **Random 15% forced STOP is targeted but still an arbitrary per-decision perturbation, not a quality/style teacher.**
   - On the positive side it is not uniform over all candidates: it targets exactly the absent boundary action (STOP on a
     card-offering menu) and leaves 85% of decisions to the deployed search. It therefore differs from `ares.agent.explore`
     (uniform over all candidates, so STOP is only ~1/(n+1) of fires and cards are randomized too) and from policy-only
     corpora (which replaced the whole player with a 15.8% raw policy and made value worse: 47.94% / 49.29% at 18k/36k,
     L774/L775).
   - On the negative side, METHOD 22's measured lesson stands: per-decision random exploration injects noise inside a
     ~24-point game outcome noise, and "heavy action-level exploration" / random single decisions destroy coherence (L22,
     corrected reading). Forced STOP is a systematic bias only in the weak sense that it always removes a build; it is not
     a coherent style or plan. Its value-training mechanism is indirect and policy-mismatched: the final margin of a
     perturbed game is the outcome under a generator that randomly declines 15% of builds, while the deployed player
     continues with the unperturbed policy. The value net is policy-conditional (METHOD 5/17/A17); rows before a later
     forced stop in the same game carry labels partly determined by that forced stop. The prior is honestly
     **low-moderate**: wider state distributions have paid before (plan/world profiles +3.65/+4.1, then decayed to
     +1.2 and null; L749/L758), but random/weaker-trajectory corpora (policy-only, junkMargin, mulligan exploration,
     row weighting, exploration worlds) have been null or negative (L760, L774-775, L780, L791). The plan's comparison
     table omits the policy-only value-corpus nulls L774/L775 and the METHOD 22 corrected exploration finding; add them
     and state why 15% STOP on top of search is expected not to repeat them (the search still plays 85% of menus; only
     the declined-build/high-MC state slice is new), while recording that a NULL is a plausible outcome.

3. **The Stage 2 pilot/filter is a liveness filter, not a mechanism filter (blocking quality gap).**
   The pre-registered filter is: 1 000/1 000 games 0 failed; startup/liveness lines + `fired/offered in [0.10, 0.20]`;
   boundary STOP rows (count>=2, chosen STOP) >0 both seats and total >=100; `corpus_audit.py --base cycle8` exit 0; no
   format errors; recipe/seed/generator/wall time recorded. This catches a broken flag or lopsided corpus, but it cannot
   reject a corpus that is alive yet uninformative or biased for value training:
   - The count floor is trivial: at cycle8's menu rate (~6.6 card-offering BUILD_CARD rows/game across both seats) and
     p=0.15, 1 000 games should produce ~1 000 boundary STOP rows (not "hundreds"; ~500/seat under the cap-8 sampling).
     A floor of ``>0 per seat, total >=100`` is an order of magnitude below expectation. Full-corpus expectation is
     ~17 800 boundary STOP rows (not 1 800); the plan's 1 500 floor is ~12x below expectation and is called "18x = 1 800"
     (arithmetic slip: 100 * 18 = 1 800, but the pilot floor is 100, not the expected ~1 000). Make the floors consistent
     with measured pilot rate (e.g., per-seat floors and a share band, not a token count).
   - `corpus_audit.py --base cycle8` checks only close-game share >= 0.5x base and per-type outcome mean delta <= 0.075;
     it does not test state novelty, outcome informativeness on boundary rows, or whether the new data helps value at
     deployed states.
   - **Required validity gate before the 18k spend (cheap, on the pilot pack):** pre-register and report
     (i) boundary STOP rows per seat and **share** of kept card-offering BUILD_CARD rows (must match the fired/offered
     logic and p floor), fraction of games with >=1 forced STOP, and fraction of boundary rows at high hand/MC/buildable
     quantiles vs cycle8 (state novelty/coverage); (ii) boundary-row outcome/margin mean/close-share vs the corpus and vs
     cycle8 BUILD_CARD rows (degenerate-label check); (iii) a cheap **offline value pre-screen** on the pilot pack (e.g.
     a fast limited-epoch/limited-row value model trained on pilot+cycle8 vs a cycle8-only/volume-matched control,
     evaluated game-disjoint on held-out cycle8 rows / or a held-out deployed-like split) with a pre-registered GO rule
     (e.g., adding boundary rows does not degrade held-out R2/AUC and shows the pre-registered positive direction; or at
     minimum the new state slice's residuals are not pathologies). Without a validity gate, the 27 GiB spend is justified
     only by "the flag fired," not by the owner's "real mechanism" requirement. Also add one explicit sentence to the
     plan stating what new information it creates (owner protocol): 18 000 new perturbed self-play trajectories + ~18k
     raw forced-STOP binary labels; value uses trajectories/outcomes only; STOP labels are raw forced labels for future
     counterfactual/stop-gate work, not quality demonstrations.

4. **Attribution caveat of the PASS verdict.** `v_stop` is trained on `stop_boundary18 + cycle8` (54 000 games) and
   replaces `value_1` (`v_c7`, trained on `cycle7`, 36 000 games). A PASS would show the one-brick bundle is stronger,
   but would not isolate "forced-STOP exploration data" from "more/current self-play (cycle8) data + volume": cycle8 is
   2/3 of the merge and `v_c7` is an old corpus. The plan must state this attribution limit in §5 (and if PASS, name a
   cycle8-only/volume-matched attribution control as the next verification before claiming the exploration mechanism
   specifically). This does not block the cell (a PASS of the candidate is still a valid one-brick result), but the
   wording must not overclaim.

---

## B. Read-only verification of code/data/feasibility claims

1. **The data gap is verified exactly.**
   - `cycle8`: BUILD_CARD 288 000 rows, kept 283 311; chosen STOP 50 212 (kept 49 334), **all count==1**; chosen STOP
     count>=2 = **0**; ACT count>=2 = 237 788 (kept 233 977); menu count min/mean/max 1/3.862/17; keep>=2 share 82.6%.
   - `world_ps0`: BUILD_CARD 144 000 rows, kept 141 886; chosen STOP 38 364 (kept 37 798), **all count==1**; chosen STOP
     count>=2 = **0**; ACT count>=2 = 105 636 (kept 104 088); count max 20.
   - Menu stats verified on cycle8 kept rows: BUILD_PAYMENT keep>=2 15.64%, BUILD_INPUT 86.14%, BLUE_INPUT 69.78%,
     PICK_CORPORATION 100%. Observation size 1282, hash `bb5a02d3f816b7bb`, 14 types, manifests/recipes match the plan
     (cycle8 generator `C:\ares\bundles\zero_cycle7`, matchups `AGENT:AGENT_V2:1`, opponent_bundle `zero_cycle6`, seed
     8201; world_ps0 generator `zero_cycle8`, matchups `AGENT:AGENT:1`, seed 9201).
   - **Record correction:** "zero_world's 54 000 self-play games (`cycle8` + `world_ps0`)" is false as a generator
     statement: cycle8 was written by `zero_cycle7` vs `zero_cycle6`, world_ps0 by `zero_cycle8`. They are lineage
     own-play corpora, not generated by `zero_world`. Fix in §1/#2 and "The one number".
   - Note for seat checks: cycle8 records seats 0 and 3 (`AGENT` vs `AGENT_V2`), world_ps0 seats 0/1; do not assume seats
     {0,1} when auditing cycle8 in Stage 0. The new `AGENT:AGENT:1` corpus will record seats 0/1.

2. **`gen_corpus.py` feasibility is verified.**
   - `--set KEY=VALUE` appends `-DKEY=VALUE` to the JVM; the recipe records `set: sorted(...)`; `corpus_identity`
     includes `set`, so resume/foreign-output checks catch a different world. `--bundle zero_world` reads `RUN.json`
     flags (search=oneply, symmetric=true, pairs=true, phasePlayout=true, playout=MULLIGAN, junkGate=MULLIGAN,
     junkMargin=117, determinize=true, determinizeSamples=1, 13 types, sell=false, layout 2026-12a, no generator-only
     flags); `--matchups AGENT:AGENT:1` with no opponent_bundle/opponent_code does not rewrite matchups; both seats are
     AGENT using the same bundle.
   - `recipe.generator` is the absolute path `C:\ares\bundles\zero_world`; no `flags` field; recipe has `set`, `seed`,
     `matchups`, `max_rows_per_game_type`. Smoke/pilot/full commands are valid.
   - `check_space` for 18 000 games at `--megabytes-per-game 2.2`: needs 18 000*2.2 MiB (39.6 GiB) + 25 GiB floor +
     2 GiB = 66.6 GiB; C: free is ~187.4 GiB (201 182 482 432 B), so it passes. Plan's preflight `>=65 GiB` is below
     the tool's 66.6 GiB threshold; use >=67 GiB or simply record free ~187 GiB and let `gen_corpus` check (not a
     blocker because free is 187).
   - Per-game-type cap 8 is applied by `DecisionLogs.sampled`: 8 random rows per type per game across both seats. That
     is consistent with the row counts and makes expected boundary rows ~0.99/game (p=0.15 * 6.6 card-offering rows/game),
     so a 1 000-game pilot expects ~1 000 boundary rows and an 18k corpus expects ~17 800 (subject to any game-flow
     change from stopped builds; the pilot measures the real rate). Use these to set floors.

3. **Java flag feasibility and code path: hook location is real, but refusal/hook details have gaps.**
   - `AgentDecisionService.choose` (lines 1474-1611): tree early return; `recordAfterstates`; `DecisionProbe` hook; then
     `saveProbeIndex` (`ares.agent.generation.saveAbove`, line 1506) **before** `explore(decision)` at line 1511; then
     colour/tag/set/draft/corporation nudges; then `buildChoice` paths (points/random/legacy); then search; then policy;
     finally `record(game, player, decision, index)` at lines 1605-1609. A hook returning the STOP index in `choose`
     (and bypassing search, so recorded as binary chosen STOP with no RANKING scores, like explore) works and will
     record the STOP label. `buildCard` (lines 1209-1270) calls `choose` only after early-return paths for
     `ares.agent.buildAlways`, `CardPreference` (`ares.agent.planRandom` + `preferCardBit` + `ares.agent.preferCards`),
     `PREFER_INCOME` / `ares.agent.planRandom`+`planNudges` / `ares.agent.preferActiveCards2` — so refusing those is
     necessary and right in principle. `busy` (`isBusy()`) exists; `ScopedRandom.nextDouble()` exists; `Decision` is a
     record with `type()`, `candidates()`; STOP is `BuildCardDecisions.STOP = 65535`; `BuildCardDecisions.build` always
     appends STOP last.
   - **Conflict/refusal list errors:** (a) `ares.agent.preferCard` does not exist as a property; the real keys are
     `ares.agent.preferCards` (CardPreference), `ares.agent.preferCardBit`, plus `ares.agent.planRandom`; fix the name.
     (b) Missing `ares.agent.generation.saveAbove`: it runs in `choose` **before** the planned hook location; if the hook
     is after `saveProbeIndex`, a configured `saveAbove` would preempt the forced STOP (and confound the corpus). Either
     place the hook before `saveProbeIndex` or refuse `saveAbove` loudly too. (c) Missing
     `ares.agent.preferActiveCards2` (early buildCard path for AGENT_V2 seats; locked corpus is AGENT:AGENT so it would
     not fire, but the "refuses every build bypass" claim needs it or a scope note). (d) Missing
     `ares.agent.explore.guided` containing BUILD_CARD (should refuse too; guided alone without `ares.agent.explore` is
     already inert, but a conflict should be loud). (e) Missing `BUILD_CARD in ares.agent.search.types` check: the hook
     is in `AgentDecisionService.choose`, outside `OnePlySearch.search`, so it would still fire even if BUILD_CARD is not
     a searched type; refuse that (the locked generator uses the 13 types) or state it. (f) Other generator perturbations
     (`ares.agent.preferPhase*`, `ares.agent.phaseProfile*`, `ares.agent.pressBlueActions`,
     `ares.agent.preferCorporation`, `ares.agent.preferTagSeat`) are not refused; at minimum assert the locked recipe's
     `set` equals exactly `["ares.agent.explore.stop=BUILD_CARD:0.15"]` and `zero_world/RUN.json` contains no generator
     flags, so two perturbations cannot be mixed silently.
   - **Hook guard:** `explore(decision)` is only called when `probe == null` (line 1511); the new hook should likewise
     skip when `probe != null` (DecisionProbe/judge audit) and when `busy.get()` (rollouts), and should run before
     `record` (it will, if it sets `index` in `choose`). The plan's helper signature is under-specified ("`boolean
     actualChoice, ...`" or "`Player player`"); fix it as e.g. `int stopExploreChoice(Decision decision)` in
     `OnePlySearch` (called as `index = probe == null ? onePlySearch.stopExploreChoice(decision) : -1;` before the
     `explore` block), returning -1 off/non-BUILD_CARD/busy/non-card menu/no STOP, incrementing `offered` only on
     card-offering menus (STOP + >=1 non-STOP), drawing `ScopedRandom.nextDouble() < p` to increment `fired` and return
     the STOP index. Ensure it is not called twice and does not double-draw when not fired.
   - **Report/startup:** `report()` has an early return (`!hasCritic() || (decisions==0 && corpDecisions==0 &&
     !bluePairs)`); put the `[STOP-EXPLORE]` print before it as planned. Startup line `[SEARCH] explore stop BUILD_CARD
     p=0.150` is fine (pose `Locale.ROOT`/exact format in test). No RANKING claim for forced STOP is correct
     (`SearchScores.take` returns null when search was bypassed; binary row records chosen STOP).
   - **Tests:** `SearchConfigLivenessTest` has `TOUCHED` + `withProps` clearing/restoring properties and `make()`
     constructing `OnePlySearch`; valid/invalid/conflict/default-off/startup assertions are feasible with no mocking.
     Add **all** properties read by the new parser/conflict checks to `TOUCHED` (`ares.agent.explore.stop`,
     `ares.agent.explore`, `ares.agent.explore.guided`, `ares.agent.buildAlways`, `ares.agent.preferIncome`,
     `ares.agent.planRandom`, `ares.agent.planNudges`, `ares.agent.preferCards`, `ares.agent.preferCardBit`,
     `ares.agent.preferColor`, `ares.agent.preferTag`, `ares.agent.preferSet`, `ares.agent.buildChoice`,
     `ares.agent.generation.saveAbove`, `ares.agent.preferActiveCards2`, `ares.agent.search.types`, etc.), not only the
     new flag, or test isolation leaks static/System state. Add a pure-helper test exactly as planned (synthetic
     `Decision(BUILD_CARD)` with card+STOP -> STOP index at p=1; -1 for non-BUILD_CARD, count=1 STOP-only, busy, no STOP)
     and a test that `offered/fired` increment only on card-offering menus and `fired=0/1` for p not fired / p=1.
   - **Deployed leakage check:** the flag is read from `System.getProperty` and is off when absent; bundle
     `zero_world_stopboundary/RUN.json` must be asserted to contain **no** `ares.agent.explore.stop` (and no
     `ares.agent.explore*`/generation flags), and its non-model flags must equal `zero_world`'s (compare flags excluding
     the four model-path keys: `ares.agent.models`, `ares.agent.valueModel`, `ares.agent.valueModel.phase`,
     `ares.agent.valueModel.mulligan`), with all four pointing at the new bundle. That prevents the flag leaking into
     deployed play.

4. **Packer/audit/merge/train/gate/cell commands are real and feasible, with small record fixes.**
   - `pack_and_prune.py`: CLI matches; deletes raw only after packer exit 0 + manifest readable + rows >0, `rmtree`
     without `ignore_errors`, failure keeps raw and exits nonzero. **Note:** `pack_dataset.py` itself does
     `os.makedirs(out, exist_ok=True)` and does not refuse an existing output; the Stage 0 absence check is the only
     guard. Assert absence immediately before each pack/merge/train/bundle/cell (not only in Stage 0).
   - `corpus_audit.py`: `--pack`, `--base`, `--json-out` exist; exit 0 PASS / 1 REJECT; thresholds as described. It is a
     sanity audit, not a mechanism-validity filter (see §A3).
   - `pack_merge.py --packs stop_boundary18,cycle8 --out stop18_c8`: comma-separated accepted; refuses existing out
     unless `--overwrite`; checks obsSize/observationHash/observationLayout equality and free space `needed*1.1`;
     manifest `merged=true`, `source` both absolute paths, rows sum, 14 types, recipes kept; inputs untouched. Expected
     size ~20.5 GiB (7 + 13.47), free ~180 GiB, fits.
   - `train_value.py`: all flags in the locked command exist. `--drop-prefix cards:in_my_hand_` + names file drops
     exactly **268** columns (729..996) — verified on `D:/ares/tmp/names_2026-12a.json` (1282 names, exists, read-only
     on D:, no D: write). **Mask note:** the V2 hand-identity block (`hand:*_hand`, 268 cols 421..688) stays alive, as in
     deployed `v_c7/v_c8/v_world` (L786/Review 46 defect). This is consistent with the deployed recipe and gate's
     268 mask and avoids a second treatment (`--extra-mask` is correctly NOT used), but the plan must state explicitly
     that this is **not** a true-mask fix and leaves V2 hand identity alive by design for comparability. Do not call it
     the hand mask.
   - Expected metrics checks (games 54000, rows sum, dropped 268, masked_gain<=1e-6, finite val_r2>0/auc, 1282/[512,256]/
     791045 weights, distinct weights hash) are right; game count 54 000 assumes disjoint game IDs across cycle8 and
     stop_boundary18 (different seeds/runs; verify exact count, fail/VOID on mismatch as planned). Training on 4.5M rows
     is comparable to L790's 3.5M-row/182.7 s run; feasible in memory/disk. `--out` must be absent (assert).
   - **Bundle:** `zero_world/models/value_1` has exactly six files (`history.json`, `model.json`, `model.pt`,
     `reference.json`, `train_metrics.json`, `weights.bin`) — plan matches; copy zero_world, replace only those six from
     `v_stop`, update `built_from.value[0]`; preserve `built_from.policy/value[1]/value[2]/phase/mulligan/flags_from/
     commit`; lineage cycle 9 note; assert hashes of other bricks equal zero_world, new value_1 hash distinct, non-model
     flags equal, no explore.stop in RUN.json. Note the plan says "update ALL four model-path flags" — verified there are
     exactly four (`models`, `valueModel` [3 comma-separated], `valueModel.phase`, `valueModel.mulligan`).
   - **Gate:** `brick_gate.py ... --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion
     C:/ares/bundles/2026-12-12_ach1282/models` is valid; `champion_nosell_l5` gate baseline reference for anchors is a
     different bundle (exists with cycle 5 RUN.json), as L765. In lineage + common-pack mode the shape rows keep teeth:
     distinct corpora (`stop18_c8`, `cycle8`, `world_c8`), per-slot volume bar = 0.9 * 20 000 = 18 000 (v_stop 54 000
     passes), mask 268, phase/mulligan unchanged, policy 14 heads, lineage 9/laps 9, own-rows R2>0 sanity. No
     `--gate-off`, no `--extra-mask` for the 268 candidate; correct.
   - **Cell:** `league_run.py --axis bundle --pairs zero_world_stopboundary:zero_world --swap --games 2000 --concurrency
     12 --seed 37103 --members ... --out C:/ares/tmp/coplan19/stopboundary_cell` matches the tool CLI (`--axis bundle`,
     `--swap`, `--members name=path`, `--gate-off`, `--extra-mask`, `--seed`, `--out`); swap guard gap <=5; net counts
     [3,3] with `--members` models paths; both gates comparable; fresh out absent. PASS/NULL/band rules are consistent
     with prior rounds (PASS >=52.0 & CI low >50.0; NULL <51.5; band 51.5-52.0 repeat seed 37104 combined 8k; confirm
     37110; anchors after PASS). `bundle_vs_network.py` supports `--bundle --games --seed --out`. Champion anchor
     forward/reverse commands in §3.5 are abbreviated ("`--members ...`", "seed 0"); write exact `--members` including
     `champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models`, exact per-direction seeds/out paths, and the
     declared ruler-side `--gate-off` only on the reverse ruler side as L765 (never on the candidate cell).

5. **Disk/time/retention/clock.**
   - C: free verified ~187.4 GiB; target paths absent (`coplan19`, smoke/pilot/stop18, packs, run, bundle, cell);
     `zero_world_treat` present; `D:/ares/tmp/names_2026-12a.json` present (read-only). No D: writes in the plan.
   - Disk estimates are plausible: raw ~27 GiB, pack ~7 GiB, temp mix ~20.5 GiB; after raw deletion plan's "~180 GiB
     after pack" is roughly right (187 - 7 ≈ 180); merge peak ~157 GiB free; retention rules match rule 7 (pilot pack
     deleted after archive; stop_boundary18 kept on PASS as provenance, deleted after archive on NULL/REJECT; temp mix
     deleted after member exports; run output/bundle never deleted). **Missing retention detail:** if the full raw audit
     before pack fails or the run is abandoned/fails VOID after writing raw, delete the exact raw
     `C:/ares/spl/coplan19_stop18` (after archiving) rather than leaving ~27 GiB orphaned; likewise pilot raw if the
     pilot is rejected before packing. Also fix the Stage 2 wording "Raw audit before pack: `py -3 ml/pack_and_prune.py
     ...`" — that command is the pack, not an audit; since `pack_and_prune` deletes raw on success, the raw audit must
     run before pack (or be done on the packed rows after; state which).
   - **Clock inconsistency:** Stage 2 says stop before full corpus if elapsed >2:15 at filter PASS, and separately "never
     start a 1.6 h generation with <90 min box left." With a ~4 h box, 2:15 elapsed leaves only ~105 min, while full
     generation (~96 min) + pack/audit (~15 min) + Stage 4 (~50 min) needs ~2:40; starting at 1:25 (nominal) already
     reaches ~4:10-4:20. Pick one consistent rule (e.g., declared box 4 h: start 18k only if elapsed <=1:30-1:40 at
     filter PASS, or extend the box explicitly; otherwise stop after pilot GO and hand full corpus to a fresh signed
     step). Do not leave two contradictory thresholds.

---

## C. Prior levers, deployed-player isolation, owner constraints

- The primary is distinguished from closed levers in kind: it is new data/corpus generation, not a same-data single-brick
  variant (L779-791) and not a search flag on the current player (pairsTop/bluePairs/corpPlayout/determinize/playoutExtra,
  L768/L773/L778/L784). It must still explicitly compare against the closest negative precedents: policy-only value
  corpora 47.94/49.29% (L774/L775), junkMargin 50.0% (L760), mulligan noise (L738/739), row weighting NO-GO (L780),
  plan/world decay (L749/L758, L766), and METHOD 22's corrected exploration reading (L22). The plan's table mentions
  "exploration corpora historically weak" and "old-line league/corpus behind/negative" but omits L774/L775 and the
  METHOD 22 corrected lesson; add them.
- Forcing STOP at 15% during generation does **not** change deployed play: the hook is a `System.getProperty` flag in
  the JVM, off when absent, passed only via `--set` to `gen_corpus`; the candidate bundle copies `zero_world/RUN.json`
  flags unchanged except model paths, and the plan forbids the flag in `zero_world_stopboundary`. Make this executable
  with an explicit assertion that the new bundle's `RUN.json` contains no `explore.stop`/`explore*`/generation keys and
  that the recipe's `set` is only the exploration flag.
- Owner constraints: self-play only (`zero_world` both seats in `AGENT:AGENT:1`, no opponent bundle/code, no
  champion/NETWORK data/teacher/corpus; fixed rulers only in anchors after PASS); no external corpus; no hand-written
  deployed rules (generator-only flag); old-vs-new parked; no main push/served edit; no model/bundle deletion; no D:
  writes (names file read only from D:); `ml/disk_audit.py` before any space response. The plan respects all of these.

---

## D. What the plan gets right

- Honest prior ("low-moderate") and honest limitation ("deployed policy never stops on cards, so this value member can
  only improve card ranking/continuation valuation through new outcome states; policy stop gate is not changed").
- Exact verified structural gap (0 STOP count>=2 in cycle8+world_ps0; STOP rows only count==1) and correct decision to
  use a new targeted flag rather than existing uniform `--explore` (which would randomize cards and rarely pick STOP).
- Generator-only flag default off, parsed before search=off early return, no RANKING claim on forced rows, startup and
  `[STOP-EXPLORE]` liveness lines, conflict refusals, pure-helper test plan, no mocking dependency; smoke + 1 000-game
  pilot before the 18k spend; merge with cycle8 matching the world handover recipe; one-brick value_1 swap; gate without
  `--gate-off`/`--extra-mask`; correct PASS/NULL/band/confirm/anchor rules; no closure as endpoint; RULE ZERO handover
  ranked with concrete costs.
- No champion/NETWORK teacher/data/corpus, no external opponent, no main/served edit, no model/bundle deletion, no D:
  writes.

---

## E. Exact changes required before implementation

1. **Reframe the mechanism and state the new information (owner protocol).** Add a short section stating exactly:
   new information = 18 000 new perturbed self-play games' trajectories/states/outcomes (15% forced STOP on card-offering
   BUILD_CARD menus) + ~18k forced-STOP binary labels; the `value_1` member consumes only the state/outcome data, **not**
   the STOP-chosen labels; the value mechanism is state-distribution enrichment (declined-build/high-MC/held-card states
   and their margins), with the policy-conditional/off-policy caveat; boundary STOP labels are raw forced-random labels
   (not quality demonstrations) for future counterfactual/stop-gate work. Explicitly compare against L774/L775 policy-only
   nulls, L760 junkMargin, L780 row weighting, L749/L758 world decay, and METHOD 22's corrected exploration finding, and
   state why targeted 15% STOP on top of search is expected not to repeat policy-only/random exploration (search still
   plays 85% of menus; only the declined-build state slice is new).
2. **Replace the liveness-only pilot filter with a pre-registered mechanism-validity filter (blocking).** Keep the
   liveness/ratio/audit checks, but before the 18k spend require all of: (a) boundary STOP rows (count>=2, chosen STOP)
   per seat and total with a meaningful floor/share consistent with the measured pilot rate (e.g., total >=500 and >0
   each seat; full corpus per-seat floor and share band, not the token 100/1 500), fraction of games with >=1 forced
   STOP, and state-novelty/coverage statistics (hand size, MC, buildable cards, fraction of boundary rows outside
   cycle8's support); (b) boundary-row outcome/margin/close-share vs cycle8 BUILD_CARD/ACT rows (degenerate-label check);
   (c) a cheap offline value pre-screen on the pilot pack (limited-epoch/limited-row value model on pilot+cycle8 vs a
   cycle8-only or matched control, game-disjoint held-out evaluation) with a pre-registered GO/REJECT rule (e.g.,
   adding pilot boundary rows does not degrade held-out R2/AUC and shows the pre-registered directional improvement or
   non-pathological boundary residuals). State that the full corpus is not generated unless liveness AND validity pass;
   record exact statistics in the pilot JSON.
3. **Fix the Java flag hook/conflict specification and tests:**
   - Use the exact real property keys; remove nonexistent `ares.agent.preferCard`; include `ares.agent.preferCards`,
     `ares.agent.preferCardBit`, `ares.agent.generation.saveAbove`, `ares.agent.preferActiveCards2`,
     `ares.agent.explore.guided` (BUILD_CARD conflict), and require `BUILD_CARD` in `ares.agent.search.types` (or state
     why not), plus refuse/assert-no other generator perturbations (`preferPhase*`, `phaseProfile*`, `pressBlueActions`,
     `preferCorporation`, `preferTagSeat`) in the locked recipe (`recipe.set == ["ares.agent.explore.stop=BUILD_CARD:0.15"]`).
   - Place the hook in `choose` with `probe == null` guard **before** `saveProbeIndex` (or refuse `saveAbove`), before
     `explore`/nudges/buildChoice/search, and before `record`; define exact signature
     `int stopExploreChoice(Decision decision)`/the call site, count `offered` only on card-offering menus (STOP + >=1
     non-STOP), return STOP index only when fired, return -1 on non-BUILD_CARD/busy/probe/count==1 STOP-only/no STOP without
     counting; ensure `buildCard` returns `Optional.empty()` and the binary row records chosen STOP (no RANKING claim).
   - Add all properties read by the parser/conflict checks to `SearchConfigLivenessTest.TOUCHED` (not only
     `ares.agent.explore.stop`) so `withProps` isolates tests; add the default-off/pure-helper/counter/conflict tests as
     planned; assert the new bundle `RUN.json` has no `explore.stop`/`explore*`/generation keys and non-model flags equal
     `zero_world` (excluding the four model-path keys only).
4. **Fix record/feasibility statements:** correct "zero_world's 54 000 self-play games" to cycle8 (generator
   `zero_cycle7` vs opponent_bundle `zero_cycle6`) + world_ps0 (generator `zero_cycle8`); fix the Stage 2 "raw audit
   before pack" mislabel and state the exact order (audit raw before pack, or audit packed rows after pack; raw is
   deleted by `pack_and_prune` on success); use consistent boundary-row floors (expected ~1 000 pilot / ~17 800 full,
   not 100/1 500) and define whether counts use all or kept packed rows; record seat values correctly (cycle8 seats 0/3
   vs new corpus 0/1); replace the `>=65 GiB` preflight with `>=67 GiB` or record free 187.4 GiB; assert absence of each
   target immediately before each writing tool (pack_dataset itself does not refuse existing out).
5. **State the mask and attribution caveats explicitly:** `--drop-prefix cards:in_my_hand_` (268) is the deployed recipe
   and matches gate 268, but leaves the 268 V2 hand-identity columns (`hand:*_hand`, 421..688) alive — this is the known
   Review 46 defect, intentionally not fixed here to keep one treatment and gate parity; do not call it a true hand mask.
   State in §5 that a PASS shows the one-brick bundle is stronger but does not isolate forced-STOP exploration from
   the 36k-game cycle8 merge/volume (v_c7 was cycle7); name a cycle8-only/volume-matched control as follow-up attribution
   if one wants to claim the exploration mechanism specifically.
6. **Fix the clock rule to one consistent box:** with the ~4 h box, 18k generation + pack/audit + Stage 4 needs ~2:40, so
   "stop if elapsed >2:15 at filter PASS" contradicts "never start a 1.6 h generation with <90 min box left." Set one
   exact cutoff (e.g., start 18k only if elapsed <=1:30-1:40 at filter PASS) or declare the longer box; if the cutoff is
   missed, record pilot GO and hand the full corpus to the next signed step. Also specify deletion of exact
   `C:/ares/spl/coplan19_stop18` raw on pre-pack rejection/abandonment (after archive), consistent with rule 7.
7. **Fix the RULE ZERO next-step wording and exact anchor commands:** revise §6 #1 so it does not propose raw
   CE/listwise imitation of random forced STOP labels as the next teacher; state that a policy stop-head requires
   quality labels (counterfactual/paired outcome or search-consistent/advantage-filtered labels, or a stop-gate
   mechanism) with its own pilot/filter. Write exact champion-anchor commands (`--members` including
   `champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models`, exact seeds/out paths, declared `--gate-off` only on
   the ruler side as L765; no `--gate-off` on candidate cell). Keep the ranked alternatives and the non-endpoint framing.

---

## The one number

**0** — STOP-chosen BUILD_CARD rows on count>=2 card-offering menus in cycle8 + world_ps0 (verified: 50 212 + 38 364
STOP rows, all count==1; 0 count>=2). The gap is real; **but** the value member cannot read the STOP labels, the pilot
filter as written tests only liveness, and the new bundle must not carry the flag. With the §E changes (validity-gated
pilot, reframed value mechanism, fixed Java conflicts/clock/record) the plan is signable and executable; without them it
risks a 27 GiB spend justified only by a flag that fired.
