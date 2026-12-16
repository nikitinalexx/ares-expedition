# COPLAN round 18 (revised after Review 49) - the zero lineage: policy listwise search-ranking distillation pilot on the LIVE stop-gate head (16/12)

Co-planner proposal for the adversarial critic (revision of `docs/COPLAN_round18.md` after Review 49
`docs/reviews/critic_coplan_round18.md`; every change in Review 49 §E 1-7 is incorporated below). Read in full:
`docs/LEDGER.md` L761-790 (L762/L765 rulers, L769 owner decision, L771/L776 NO-GOs, L779-785 closed levers,
L786-790 rounds 15-17), `docs/COPLAN_round17.md`, `docs/reviews/critic_coplan_round17.md`, `docs/COPLAN_round16.md`,
`docs/reviews/critic_coplan_round16.md`, `docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`; code/instruments
`ml/distill.py`, `ml/train_policy_ce.py`, `ml/gen_corpus.py`, `ml/treatment_cell.py`, `ml/hand_mask_probe.py`,
`ml/train_value.py`, `ml/pack_merge.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/comparable.py`,
`ml/make_bundle.py`, `ml/sequential.py`, `ml/phase_model.py`, `ml/ares_data.py`, `OnePlySearch.java` (`search`,
`rankThis`, `score`, `logit`, `symmetricScore`, `valueAt`), `DecisionLogs.java` (`finish`, `record`, `seatOf`,
RANKING writer, `sampled`), `SearchScores.java`, `NeuralPolicy.java`, `AgentDecisionService.java` (`blueAction`,
`choose`), `GuaranteedActions.java`.

Read-only verification done by this co-planner (no code, ledger, cell, generation or training was written or started;
this file is the only write): `C:/ares/bundles/zero_world/{RUN.json,models/policy}` (14 heads, `BUILD_CARD` meta:
`obsSize 1282`, `candFeatures 269`, `hidden [256,128]`, `weightsCount 432901`, `schemaHash 6c7f954ec4d05e94`,
`modelHash 2773f40e76a04475`; policy `MODEL_INFO.json` `prev` chain 9 links; `DONE`, `ce_metrics.json` present);
`C:/ares/pack/{cycle8,world_ps0}/manifest.json`; `C:/ares/spl/junk_treat` (8 chunks/type, 8 RANKING sidecars,
4 000 games, 21 036 scored RANKING lines, **4 000 breakdown headers = 500/file**, per-type counts, 63 legacy
cross-type duplicate `(game,step)` keys, zero STOP-chosen RANKING lines, binary STOP-chosen counts);
`C:/ares/tmp/coplan17/{plan.log,handall_cell.log}`. **C: 201 246 449 664 B = 187.42 GiB free** at planning; 23 GiB
RAM; RTX 3070 Ti 8 GiB; no JVM/cell/training running; targets `C:/ares/tmp/coplan18`, `C:/ares/spl/distill_pilot`,
`C:/ares/runs/zero_world_polrank` are absent.

## 1. State read: the policy mechanics, the RANKING censoring defect, and what the four true-mask nulls leave

1. **Real best and fixed rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000
   (mean 100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap 6.76, L765);
   served champion 65.3-66.6. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Owner constraint
   (L769) unchanged: self-play only; develop as if no stronger teacher exists; champion/NETWORK only fixed external
   rulers/diagnostic partners; no champion games/models/data as teacher or corpus; no external-opponent corpora; no
   hand-written rules deployed (generator-only flags allowed); old-vs-new parked; no push to `main`; never delete
   models/bundles; keep a pack only while a brick of the current best trio/seed trained on it; no D: writes.
2. **Rounds 15-17 closed every cheap deployable single-brick true-mask variant.** Hand-mask defect verified (names
   1282 duplicate the 268 card-presence bits; 421..688 and 729..996; 20 summary 1236..1255), but four one-brick cells
   all below the bar: value_2 identity 536 **48.33 %** (L787), phase identity 536 **49.34 %** (L788), value_2 full
   hand parity 556 **48.62 %** (L789), value_3 identity 536 **51.01 %** (L790). Coherent all-member mask needs
   regenerated `cycle7` (deleted) and is not a 2-4 h spend.
3. **What the policy actually does under the deployed flags.** `zero_world` RUN.json: `search=oneply`, `symmetric=true`,
   `pairs=true`, `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`, `junkMargin=117`, `determinize=true`,
   `determinizeSamples=1`, 13 types, `sell=false`; it does NOT set `ares.agent.search.rank` (default **true**),
   `fullTypes`, `policyChoice`, `mustBuild`, `stopMargins` (empty/default). So `rankOnly=true`, `rankThis=true` on
   every searched type, and `best = policyChoiceTypes.contains(type) ? policy : bestCard` returns the **search's
   highest-V card** (with the pair extension on BUILD_CARD) when the policy does not stop. The policy is consulted
   inside `search()` only through `neuralPolicy.choose` and the `rankThis` STOP gate:
   - **STOP-bearing live heads: the policy is the act/stop gate.** `BUILD_CARD`, `PERFORM_BLUE_ACTION`, `MULLIGAN`
     append `CardFeatures.STOP_ID = 65535`; `STANDARD_ACTION` uses `STOP = 0`; `HandCardDecisions`
     (`SELL_CARDS_LAST_ROUND`, `SELL_CARDS`) appends 65535 **only when `mayStop` is true** (in `junk_treat`
     943/4000 binary rows contain 65535, all 943 chosen STOP; the other 3057 have no STOP candidate and are all
     scored); `SELL_CARDS` is disabled by `sell=false`. If the policy argmax is STOP (or no model), search returns
     the policy STOP index unless mustBuild/stopMargin/junkGate overrides (none for BUILD_CARD/STANDARD_ACTION;
     junkGate only MULLIGAN, margin 117). If the policy argmax is not STOP, search returns `bestCard` (V's top
     non-stop card), not the policy's card.
   - **Menus without STOP: the policy has no play effect.** `DRAFT_CARDS`, `DISCARD_CARDS`, `PICK_PHASE` are routed
     through `search()` but have no STOP candidate, so the `rankThis` block falls through to `bestCard`.
     `PICK_CORPORATION` is handled by `chooseCorporation` (never calls `neuralPolicy`); `choosePayment`,
     `rankBuildSlot`, `rankBlueSlot` and the input builders use value ranking; `UNMI_RT` is outside `search.types`
     and falls back to the policy directly (tiny, rare, and not ranked by `search()`, hence no RANKING teacher rows).
   - A BUILD_CARD-only policy brick can therefore change strength **only** through the BUILD_CARD STOP/ACT decision;
     changing card ordering alone is a play no-op under the deployed flags. The pilot measures STOP/ACT alignment,
     not card top-1 alone.
4. **RANKING format and the verified censoring/join defects (Review 49 §B; now blocking and to be fixed).**
   - `DecisionLogs.finish` writes one **breakdown header per finished game**: `{"game":...,"breakdown":[[7],[7]]}`
     (no `step`/`ids`/`scores`) — **`junk_treat` has 4 000 headers (500 in each of 8 files), not 8**. Then one scored
     line per kept decision: `{"game","step","round","type","chosen","ids":[...],"scores":[...]}`; scores are
     milli-logits divided by 1000 (real logits; range -6..5.4; within-menu median std ~0.02-0.12; failed-candidate
     sentinel is finite ≈ -2.147e6). `SearchScores.put` exists only in `search()`, so RANKING exists only for the 8
     types that call `search()`: BUILD_CARD, PERFORM_BLUE_ACTION, STANDARD_ACTION, MULLIGAN,
     SELL_CARDS_LAST_ROUND, DRAFT_CARDS, DISCARD_CARDS, PICK_PHASE.
   - **Censoring:** `SearchScores.put` is at the end of `search()`, AFTER the `rankThis` policy-STOP early return and
     the `bestCard < 0` early return. So every policy-STOP `rankThis` decision has no RANKING line. Verified on
     `junk_treat`: BUILD_CARD **3 464 RANKING / 4 000 binary rows, 536 chosen STOP missing**; MULLIGAN **104 / 4 000
     (3 896 STOP-chosen missing)**; STANDARD_ACTION **1 305 / 4 000 (2 695 STOP-chosen missing)**;
     SELL_CARDS_LAST_ROUND **3 057 / 4 000** (the 3 057 no-STOP rows; all 943 STOP-chosen with a STOP candidate
     missing); PERFORM_BLUE_ACTION **2 181 / 4 000** (1 100 STOP-chosen incl. 1 100 one-candidate STOP-only menus,
     plus 719 non-STOP rows missing via the `guaranteedActions.freeBlueAction` direct-record shortcut in
     `AgentDecisionService.blueAction`, which records without calling `search()`). Across all stop-bearing types in
     `junk_treat`, **every RANKING line has `chosen` != STOP (0 STOP-chosen RANKING lines)**; the teacher argmax over
     valid scores is STOP on 582/3 464 BUILD_CARD, 694/2 181 PERFORM_BLUE_ACTION, 493/1 305 STANDARD_ACTION rows.
     Therefore: (a) the RANKING-joined CE control currently has zero STOP labels — the old "CE trains STOP rows on
     the policy's own past stop" claim is FALSE for the joined dataset; (b) parent stop decisions on every RANKING
     TEST row are mechanically non-STOP; (c) the planned CE-vs-listwise STOP comparison is structurally impossible
     until RANKING publishes STOP-chosen rows. **This plan adopts the JAVA INSTRUMENTATION FIX (Review 49 §C1
     preferred path)**: move the publication before the `rankThis` early returns, add seat provenance, test/rebuild.
     The censored-corpus alternative is explicitly rejected because the declared STOP/ACT test could not be tested.
   - **Join key:** `step` is per-player/per-seat and both seats are recorded in `AGENT:AGENT:1` self-play; the
     legacy RANKING line has no seat. `junk_treat` has **63 duplicate `(game,step)` keys, all cross-type/cross-seat**
     (e.g. same `(game,step)` PICK_PHASE seat 3 and BUILD_CARD seat 0). No `(game,step,type)` duplicates in the
     legacy fixture. New lines will carry `"seat"`; reader uses `(game,step,type,seat)` for new lines and
     `(game,step,type)` for legacy missing-seat lines (record missing-seat lines), never overwrites silently,
     rejects any duplicate effective canonical key loudly with file/line.
   - **RANKING completeness scope after the fix:** every decision that routes through and is scored by
     `OnePlySearch.search()` (`scored > 0`, both `rankThis` and non-`rankThis`, including policy-STOP returns and
     `bestCard < 0` returns) publishes scores and gets a RANKING line. Direct-record paths that do NOT call
     `search()` remain unranked by design: the guaranteed-free-blue shortcut (`freeBlueAction`, and the
     `PRESS_BLUE_ACTIONS` direct branch), `UNMI_RT` policy fallback, and the separate `chooseCorporation`/
     `choosePayment`/input builders. The pilot screen is BUILD_CARD-only (no free-blue shortcut applies to
     BUILD_CARD); after the fix every kept binary BUILD_CARD row including STOP-chosen has a RANKING line, asserted
     on the fresh corpus.
5. **Prior state.** Policy CE lap swap null 49.81 % (L763); champion policy donor null 50.65 % (L767); old-line policy
   changes under search neutral (L157/L163); old-line critic stop-gate (`fullTypes`+`stopMargins`) was WORSE than the
   policy stop (-2.5/-3 pts, L95); old-line search-chosen CE lap paid +1.45 vs NETWORK (L564) and search distillation
   paid on in-distribution types (L140-L150). `ml/distill.py` implements dense listwise soft targets over the full
   search score vector but was never run in this lineage and has verified defects (`read_rankings` header crash,
   malformed JSON silently skipped, silent `rmtree` of out, copied parent `MODEL_INFO`/`DONE`/`ce_metrics.json`,
   missing `modelHash` on target export, no chosen/sentinel/type validation, no test split). Prior: **low-moderate**
   (mechanism narrow but real; pilot cheap and falsifiable; offline GO necessary not sufficient, L524/L668).

## 2. Recommendation and ranked alternatives

**Primary (Stages 0-3, ~2.3-2.5 h): instrumentation-only Java fix + Python instrument fixes/tests, then a fresh
4 000-game search-on self-play raw corpus from `zero_world` vs `zero_world` (seed 27001), then the policy listwise
search-ranking distillation PILOT on the live stop head `BUILD_CARD` with a matched CE control and a pre-registered
held-out STOP/ACT screen. No bundle, gate or cell in this plan; a GO licenses only a separately signed one-brick
policy-swap bundle/gate/4k cell (~1 h in the next plan).**

| # | spend | mechanism / evidence / prior | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Policy listwise search-ranking distillation pilot, BUILD_CARD head + Java instrumentation fix (THIS PLAN)** | Dense listwise softmax over the recorded search score vector (all valid candidates + STOP score) warm-started from `zero_world`'s policy; `rankThis` makes BUILD_CARD's policy role the STOP/ACT gate; the Java fix makes RANKING complete on policy-STOP rows (the current joined CE control has zero STOP labels and cannot test STOP at all). Distinct from nulled CE lap/donor (L763/L767). Prior low-moderate; offline GO necessary not sufficient (L95 warns V's stop gate can be worse than policy stop). | ~2.3-2.5 h: Java instrumentation + compile/tests + Python fixes/tests/smoke ~45 min, 4 000-game gen 30-40 min (~5-9 GiB raw), train 2 arms + screen ~15-25 min. No bundle/cell/pack. | **PRIMARY.** Locked GO/NO-GO bars on held-out TEST games (Stage 3): candidate must beat BOTH parent and matched CE control on STOP/ACT agreement with search argmax and on mean teacher regret (game-clustered 95 % CI excludes 0), flip >= 2.0 % of denominator menus, top-1 not worse; invalid_pick==0 and split/no-leakage checks mandatory. GO -> stop, archive, next signed one-brick policy-swap bundle/gate/4k cell (~1 h); NO-GO closes BUILD_CARD listwise distillation on this corpus/recipe only. |
| **2** | **Search parity/consistency Java design (choosePayment/chooseCorporation/rankBuildSlot/rankBlueSlot use plain `logit(me)`; `bestOfStop` raw logit vs `symmetricScore` candidates; value-ranked inner completions)** | Read-only code confirms inner rankers ignore `symmetric=true`; no measured play deficit (old `projectBuilds`/playout parity lines null; stop score enters mostly gates/diagnostics). Needs its own signed Java design/tests/preflight/cell. | Java+tests+preflight+cell ~2-3 h, 0 generation. | **Named fallback after #1 if NO-GO or later;** not primary (speculative, no measured deficit, Java risk). |
| **3** | **Coherent all-member true-mask ensemble** | Requires regenerating deleted `cycle7` 36k games seed 7201 (~3-4 h, ~40-50 GB raw+pack) to retrain exact true-mask `value_1`; existing `v_c8_hm`, `v_world_hm`, `phase_w8_hm`; one bundle/gate/cell. Prior low after four single-brick nulls; partial 2-of-3 confounded and leaves value_1 visible; inference zeroing rejected. | >5-6 h + big disk + fresh signed corpus decision. | **Deferred; not this 2-4 h.** Only with explicit fresh signed corpus/disk plan. |
| **4** | **Stage 4b stateful online recurrence (history/sequence encoder with forked hidden state)** | Direct negatives L771 (R2 +0.0024, AUC -0.0015) and L776 (K=16 snapshot GRU R2 -0.00125, AUC +0.00145); needs ~4 000 uncapped games (~50 GB raw deleted at pack, seed 26001), 3-6 h pilot + multi-day Java if GO. | ~40 min gen + pack + 3-6 h pilot + multi-day Java if GO; large disk. | **Deferred; prior low.** Only with fresh signed corpus/pilot; bars from COPLAN14 §8. |
| **5** | **Owner constraint change (teacher/data source/new label/ruler); or non-teacher axes** | L769 stands (no champion/NETWORK teacher/corpus); ruler built (`sequential.py`, L779) and not a strength lever; old-vs-new parked. Only with explicit owner sign and cost. | Proposal with cost. | **Never "closed, therefore done";** name next attempt; do not proceed without owner sign. |

Other checks: no closed/null lever is recycled (own-play, world PS-0, contested economy, target-clip, junkMargin,
mulligan, card rotation, determinize/playout/pairsTop/bluePairs/corpPlayout, history delta, K16 sequence, row
weighting, action-token/set-encoder/per-type, policy CE lap/donor, single-brick hand masks, sequential ruler).
`junk_treat` is smoke-only and never training data. The plan now includes an **instrumentation-only Java logging
change** (score publication order + seat field); no player/engine/decision semantics, no model-format, no served/main
edit.

## 3. Pilot design - Java/Python instrument, corpus, locked training, pre-registered offline screen

### 3.1 Stage 1: LOCKED instrument changes (Java + Python) and tests

All changes fail loudly (METHOD 4), no silent no-ops, no output overwrite/rmtree. **Java changes are
instrumentation-only (logging/provenance), compiled and tested; the player's chosen actions, scores, search order
and flags are unchanged.**

#### 3.1a Java instrumentation (implementer edits, compile, test; no served/main edit)

1. **`OnePlySearch.search` publication order:** after candidate scoring, failed-candidate handling, pair/bluePair
   score updates, `bestCard`/`best` loops and the `scored == 0` check, publish
   `if (!models.isEmpty()) SearchScores.put(decision, scores.clone());` immediately BEFORE the `if (rankThis)` block
   (hence before the policy-STOP early return and the `bestCard < 0` early return); remove the old later `put` so
   exactly one publication happens per scored decision, both rankThis and non-rankThis. No change to return values,
   scores, policy calls, candidate order or search ordering. Direct-record paths (`AgentDecisionService.blueAction`
   guaranteed-free shortcut and `PRESS_BLUE_ACTIONS` branch, `UNMI_RT` fallback, separate
   `chooseCorporation`/`choosePayment`/input builders) are intentionally NOT given synthetic scores: they remain
   unranked and outside RANKING completeness scope; BUILD_CARD has no such shortcut.
2. **`DecisionLogs.finish` seat provenance:** compute `int seat = seatOf(p, players, me);` once (used for the binary
   row and the RANKING line); add `"seat":<seat>` to each scored RANKING JSON line. Format becomes
   `{"game","step","round","type","seat","chosen","ids":[...],"scores":[...]}`; breakdown header unchanged. No
   change to binary chunk format or row labels.
3. **Java tests + build:** add `RankingCompletenessTest` (or extend `DecisionLogsTest`) with: (a) writer unit — a
   `BUILD_CARD` decision with STOP candidate, scores published via `SearchScores.put`, chosen = STOP index recorded
   through `DecisionLogs` -> `RANKING.*.jsonl` line exists with `"seat"`, `"chosen"` = STOP index, ids/scores; (b)
   liveness — a `buildWithSTOP` case where the policy argmax is STOP under `rankOnly=true, pairs=true` (using the
   existing `BuildCardDecisionsTest`/fixture environment, with a spy/stub `NeuralPolicy` returning STOP) asserts
   `SearchScores` was published / a RANKING line is written for that STOP-chosen decision. These tests must fail on
   the pre-fix code (the liveness test would see no publication on the STOP early return). Compile and run Java tests:
   `mvn -s .mvn/settings.xml -q -DskipTests compile` then `mvn -s .mvn/settings.xml -q -Dtest=DecisionLogsTest,RankingCompletenessTest,SearchConfigLivenessTest test` (plain `mvn` if `.mvn/settings.xml` is absent; record exit 0; rebuild before any corpus generation so `target/classes` carries the fix). No `system.properties`/pom change.

#### 3.1b Python `ml/distill.py` fixes (locked)

1. **`read_rankings(directory)`:** skip ONLY breakdown headers (`"breakdown" in row and "step" not in row`; count
   `headers_skipped`); scored lines require `game`,`step`,`type`,`ids`,`scores`; require `len(ids)==len(scores)>0`,
   integer ids, finite float scores; canonical key = `(game,step,type,seat)` when `"seat"` present, else legacy
   `(game,step,type)` with `legacy_missing_seat` counter; reject duplicate canonical key loudly (`SystemExit` with
   file/line), reject malformed JSON/missing keys/non-finite scores with `SystemExit` naming file/line (never silent
   `continue`); store `(ids,scores,type,seat_or_None)` and validate `type` against chunk decision in `read_rows`.
2. **`read_rows(...)`:** read `rows["seat"]`; join new-format lines on `(game,step,type,seat)`; for legacy missing-seat
   lines use `(game,step,type)` only if unique (record legacy count; skip rows without ranking and count); verify
   candidate id order/count (`len(ids)==count`, ids match `row["ids"][:count]`); return `obs,cands,ids,target,mask,
   chosen,games,seat,valid_counts,legacy_used` (padded ids -1; target -1e9 on invalid/padding). **Mask semantics:**
   `legal = arange(width) < count`; `valid = legal & isfinite(score) & (score > -1e4)` (excludes padding and failed
   sentinel); `mask = legal & valid` used for teacher softmax, model log-softmax, argmax and CE loss; `valid_count =
   mask.sum(1)`; record per-row valid counts and totals; rows with `valid_count < 2` are skipped and counted
   (`skipped_invalid_menus`), never silently used; fail loud (`SystemExit`) if zero usable rows. For `--objective ce`:
   validate `0 <= chosen < count` and `mask[chosen]` true (i.e. chosen is legal and valid; its compact rank in valid
   candidates `< valid_count`); rows failing chosen validation are skipped and counted (`chosen_invalid_rows`,
   reported); never train on invalid labels.
3. **3-way game-disjoint split + leakage proof:** `game_split(games, val_fraction, test_fraction)`:
   `bucket = (uint64(game) * uint64(2654435761)) % 1000`; test `bucket < floor(1000*test_fraction)`; val
   `test_fraction <= bucket < floor(1000*(test_fraction+val_fraction))`; else train (for 0.1/0.2: test 0..199, val
   200..299, train 300..999). Validate `0<val_fraction`, `0<test_fraction`, sum `<1`; each split >=50 rows else
   `SystemExit` (no fallback using TEST in training). Training uses TRAIN only; best epoch selected on VAL only;
   TEST evaluated once on the selected model. Record in `distill_<TYPE>.json` and screen JSON an **exact split
   manifest**: for each split rows, games, SHA256 of sorted unique uint64 game bytes (`np.sort(unique_games).astype(
   "<u8").tobytes()`), and the split formula parameters; screen must compare exact digests/counts and verify TEST
   game set is disjoint from train/val (set difference empty), not just row counts; any mismatch -> loud VOID.
4. **`--objective {listwise,ce}`:** listwise loss `-(softmax(target/T) * log_softmax(logits/T))` over `mask`;
   CE control cross-entropy on validated `chosen` over `mask`; identical rows/split/mask/head/warm-start/epochs/lr/
   batch/seed. **Temperature auto (one exact rule):** compute on TRAIN split only, over usable train menus: for each
   menu take the population std of ALL valid legal scores **including the STOP candidate when present** (because the
   listwise target includes STOP), take the median over train menus BEFORE clamping; if median is non-finite or
   `<= 0` -> `SystemExit` (refuse flat; never silently default); else clamp `T = min(1.0, max(0.01, median))`.
   Record computed `T`, stop-included flag and train menu count. `--temperature` default None: listwise requires
   `auto` or float `>0`; `ce` refuses ANY `--temperature` value (no dead flag).
5. **Output refusal + truthful export:** refuse existing `--out` at start and before export (`SystemExit`, never
   `rmtree`); create only after training. Copy ONLY the 13 non-target parent head dirs byte-identically; for the
   target type call `export_from_arrays(...)` with parent `schemaHash`, `modelHash` passed as `model_hash_value`
   (assert parent meta `obsSize`/`candFeatures`/`hidden`/`schemaHash` match chunk schema; target `model.json` carries
   the same `modelHash`; `weightsCount` matches parent architecture, 432 901 for BUILD_CARD); verify reference logits
   against `phase_model.numpy_forward` (<1e-4); assert target `weightsSha256` differs from parent (no-op -> VOID).
   Write our own `MODEL_INFO.json`, own `DONE`, and `distill_<TYPE>.json`; explicitly **omit parent's
   `MODEL_INFO.json`, `DONE` and `ce_metrics.json`** (assert `ce_metrics.json` absent in output; output policy dir
   contains exactly 14 head dirs + `MODEL_INFO.json` + `DONE` + `distill_<TYPE>.json`). `MODEL_INFO.json`:
   `{"trainer":"distill_search_ranking","target":"listwise search-score softmax"|"candidate cross-entropy","objective":...,"type":...,"data":<raw dir>,"base":<parent>,"fine_tuned_from":<parent/type>,"prev":<parent MODEL_INFO prev verbatim>,"chain_note":"within-lap head refinement; prev preserved so laps()/lineage cycle stays 9","temperature":...,"temperature_includes_stop":true,"epochs","lr","batch","seed","val_fraction","test_fraction","rows_train","rows_val","rows_test","split_manifest":{...},"val_loss","best_epoch"}`; test `brick_gate.laps(out)==9`.
6. **Tests `ml/tests/test_distill.py` (must pass):** header skip (breakdown header fixture; real fixture 4000
   headers); malformed JSON/missing keys/len mismatch/non-finite refusal with file/line; key/seat tests: new
   `(game,step,type,seat)` distinct for same game/step different seat/type, duplicate canonical key rejected loudly,
   legacy missing-seat fixture accepted/recorded (63 cross-type `(game,step)` collisions in `junk_treat` do not
   collide on `(game,step,type)`); STOP-chosen RANKING lines accepted after fix; read_rows candidate order/count,
   sentinel mask excludes padding+sentinel from target/logits/argmax/loss, valid_count, skipped rows; chosen
   validation; 3-way split deterministic/game-disjoint/boundaries/refusals; split manifest digest match/mismatch
   refusal and no-TEST-leakage check; temperature auto exact rule (deterministic, includes STOP, clamps, refuses
   flat/non-finite, <50 train menus); out-exists refusal preserving sentinel file; export copies only 13 non-target
   heads byte-identical, target weights differ, `modelHash`/schema preserved, `ce_metrics.json` absent, truthful
   `MODEL_INFO`/`DONE`, laps 9, reference forward matches; CE-vs-listwise loss difference; CE refuses temperature;
   screen metrics on synthetic known arrays (denominators, regret, STOP agreement, flip, invalid_pick, first-max
   tie-break), deterministic bootstrap, verdict truth table (GO/NO-GO/NO_GO_POWER). Also run existing
   `test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py` (must pass).
7. **Smoke only on `C:/ares/spl/junk_treat`** (legacy fixture, NOT pilot evidence; no Java fix in it so censored):
   fixed `read_rankings` must report **4 000 headers skipped, 21 036 scored lines, 21 036 legacy missing-seat lines,
   63 legacy cross-type `(game,step)` collisions accepted via `(game,step,type)` (0 duplicate effective keys)**;
   per-type counts 21 036 total / BUILD_CARD 3 464 / PERFORM_BLUE_ACTION 2 181 / STANDARD_ACTION 1 305 /
   SELL_CARDS_LAST_ROUND 3 057 / MULLIGAN 104 / DRAFT 4 000 / DISCARD 2 925 / PICK_PHASE 4 000; zero STOP-chosen
   RANKING lines recorded as the censoring proof; BUILD_CARD joined rows ~3 464. Run
   `distill.py --data C:/ares/spl/junk_treat --parent C:/ares/bundles/zero_world/models/policy --type BUILD_CARD
   --objective listwise --temperature auto --epochs 1 --lr 1e-4 --batch 256 --rows-per-game 0 --val-fraction 0.1
   --test-fraction 0.2 --seed 1 --out C:/ares/tmp/coplan18/junk_smoke`; assert loads, MODEL_INFO truthful, laps 9,
   13 heads byte-equal, target hash differs, `ce_metrics.json` absent; archive log; delete only `junk_smoke` after
   checks. Smoke log explicitly notes legacy CE/listwise STOP metrics are not evidence.

### 3.2 Stage 2: fresh search-on self-play raw corpus (30-40 min, ~5-9 GiB raw)

Preflight: confirm `C:/ares/tmp/coplan18` absent then create it; `C:/ares/spl/distill_pilot` absent;
`ml/disk_audit.py` record free (~187.4 GiB); no JVM running; Java build/test from Stage 1 done. 20-game smoke first
(`C:/ares/tmp/coplan18/smoke_gen`, same flags seed 27000, ~20-30 s) must show `[SEARCH] one-ply on`,
`[POLICY] models=14`, `obs 1282` (real log fragments), RANKING file with breakdown header and scored BUILD_CARD
lines including at least one STOP-chosen row matching chunk chosen index/seat; archive log; delete exact smoke dir.
Then locked command (one writer, threads 14, no cell/training concurrently):
```
py -3 ml/gen_corpus.py --out C:/ares/spl/distill_pilot --games 4000 --games-per-chunk 500 `
  --matchups AGENT:AGENT:1 --threads 14 --bundle C:/ares/bundles/zero_world `
  --max-rows-per-game-type 8 --megabytes-per-game 2.2 --seed 27001
```
Save log `C:/ares/tmp/coplan18/gen_distill_pilot.log`. Require exit 0, `summary.json` 4 000 games / 0 failed,
8 chunk-numbered files per type + 8 `RANKING.*.jsonl` sidecars, `recipe.json` `generator` = absolute
`C:\ares\bundles\zero_world` (Windows abspath; no `flags` field — verify `ares.agent.search=oneply` and
`ares.agent.sell=false` separately from `C:/ares/bundles/zero_world/RUN.json`), seed 27001, max_rows 8, matchups
`AGENT:AGENT:1`; `read_rankings`: **4 000 breakdown headers skipped** (500/chunk; or per-chunk recorded), scored
lines; after corrected join (seat/type key): BUILD_CARD kept binary rows == RANKING BUILD_CARD lines (all scored
BUILD_CARD rows have a RANKING line; **STOP-chosen RANKING lines > 0 and equal binary STOP-chosen count**; mismatch
= VOID/stop), BUILD_CARD joined rows with count>=2 **and valid>=2 >= 8 000**, TEST joined rows with valid>=2 and
valid STOP >= **1 500** (power floor; below -> NO_GO_POWER, not a strength null). Record raw bytes/files. Note
`gen_corpus.check_space` needs `4000*2.2 MiB + 25 GiB floor + 2 GiB ≈ 35.6 GiB` (not 68.6); actual raw size measured
after run. Do not pack.

### 3.3 Stage 3a: locked training of two arms on BUILD_CARD (~5-10 min)

Pre-check both output dirs absent (`C:/ares/runs/zero_world_polrank` absent). Locked config, identical except objective:
```
py -3 ml/distill.py --data C:/ares/spl/distill_pilot --parent C:/ares/bundles/zero_world/models/policy `
  --type BUILD_CARD --objective listwise --temperature auto --epochs 3 --lr 3e-4 --batch 256 `
  --rows-per-game 0 --val-fraction 0.1 --test-fraction 0.2 --seed 1 `
  --out C:/ares/runs/zero_world_polrank/policy_listwise
```
```
py -3 ml/distill.py --data C:/ares/spl/distill_pilot --parent C:/ares/bundles/zero_world/models/policy `
  --type BUILD_CARD --objective ce --epochs 3 --lr 3e-4 --batch 256 `
  --rows-per-game 0 --val-fraction 0.1 --test-fraction 0.2 --seed 1 `
  --out C:/ares/runs/zero_world_polrank/policy_ce
```
Logs `train_policy_listwise.log`, `train_policy_ce.log`. Require exit 0 both; identical split counts AND identical
split game-set SHA256 digests in both `distill_BUILD_CARD.json` files; finite best_epoch/val_loss; auto T recorded
in `[0.01,1.0]` with `temperature_includes_stop=true`; target head hash differs from parent; export checks pass
(modelHash/schema preserved, reference forward, 13 non-target heads byte-identical, `ce_metrics.json` absent,
truthful MODEL_INFO/DONE, laps 9). Failure/crash/wrong split/wrong counts -> **VOID (implementation)** fix and rerun
identical config (new declared out suffix); never overwrite. (Smoke on `junk_treat` is not a model candidate.)

### 3.4 Stage 3b: locked held-out screen and pre-registered GO/NO-GO (~2-5 min)

```
py -3 ml/distill_screen.py --data C:/ares/spl/distill_pilot --type BUILD_CARD `
  --parent C:/ares/bundles/zero_world/models/policy `
  --candidate C:/ares/runs/zero_world_polrank/policy_listwise `
  --ce C:/ares/runs/zero_world_polrank/policy_ce `
  --val-fraction 0.1 --test-fraction 0.2 --bootstrap 4000 --seed 27018 `
  --out C:/ares/tmp/coplan18/distill_screen.json
```
Save log `C:/ares/tmp/coplan18/distill_screen.log`. Screen script rules (exact):
- Recompute split and verify exact manifest: its TEST rows/games and SHA256 game-set digest equal distill's
  recorded `split_manifest` for candidate AND CE; TEST game set disjoint from train/val (set check), else loud VOID.
- Load each model via `phase_model.load_exported` and forward `numpy_forward`; **denominator D** = TEST BUILD_CARD
  rows with `count>=2`, at least 2 valid legal teacher scores (finite > -1e4) AND STOP candidate id 65535 present
  and valid (assert every BUILD_CARD menu has 65535; missing/stop-invalid -> VOID, count reported); D >= 1 500 else
  NO_GO_POWER. `legal & valid` mask applies to teacher distribution, model log-softmax and argmax. Java first-max
  tie-break (strict `>`, lowest index on ties) for teacher argmax (over valid legal scores including STOP) and model
  argmax.
- Metrics per model M in {parent, candidate, ce}: `choice_M = argmax over legal&valid logits`; `invalid_pick_M` =
  count of D rows where choice is not finite or not in mask or no finite logit (GO requires 0 for all; any nonzero is
  a VOID/implementation error); `stop_agreement_M` = over D, fraction where `(choice_M is STOP) == (teacher_argmax is
  STOP)` (report integer numerator/denominator); `stop_rate_M`, `teacher_stop_rate`; `agree_top1_M` = fraction
  `choice_M == teacher_argmax`; `agree_top3_M` = teacher_argmax in top-3 by logit (descending tie-break index);
  `mean_regret_M` = mean over D minus that model's invalid_pick rows of `max_valid_score - teacher_score[choice_M]`
  (report denominator; invalid rows excluded from regret numerator/denominator and counted). Parent stop decisions
  are computed from the loaded parent model argmax; independently report `parent_chosen_mismatch` = fraction of D
  where `(parent_choice is STOP) != (binary chosen is STOP)` (after the Java fix this should be 0; pre-register
  mismatch > 0.5 % of D -> VOID as model/inference/format defect; below reported as tie/rounding). `flip_rate` =
  fraction of D where `candidate_stop_bool != parent_stop_bool` (report numerator/denominator).
- Paired game-clustered bootstrap: resample TEST games with replacement `B=4000`, seed `27018`; within each resample
  compute mean metric over rows of sampled games for candidate and comparator (same draws), take the paired
  difference, percentile 95 % CI. Report all CIs.
- Report the **STOP-score scale caveat** in the JSON: `bestOfStop` is raw `logit(stopObs)` (full own observation)
  while BUILD_CARD candidates use `symmetricScore = (logit(mine) - logit(opponent_public))/2` when symmetric=true;
  MULLIGAN uses a playout score; hence the "search argmax" teacher for BUILD_CARD is a mixed-scale ranking, not an
  exact stop margin. The pilot measures alignment with the recorded search ranking, not optimal play.
- Script verdict exit codes: `0` GO, `3` NO_GO or NO_GO_POWER, `1` error/VOID; writes full JSON report including all
  numbers, integer numerators/denominators, manifest, rules constants, caveat and reasons.

**Pre-registered rules (frozen before seeing any screen output; TEST games only, game-clustered paired bootstrap):**
- **GO** requires ALL of:
  1. `stop_agreement(candidate)` > `stop_agreement(parent)` AND > `stop_agreement(ce)` over D, each paired
     difference 95 % CI low > 0;
  2. `mean_regret(candidate)` < `mean_regret(parent)` AND < `mean_regret(ce)`, each paired difference 95 % CI high
     < 0 (improvement excludes 0);
  3. `flip_rate(candidate vs parent)` >= **2.0 %** of D (else the policy change is a no-op on the deployed path ->
     NO-GO);
  4. `agree_top1(candidate)` >= both parent and CE control point estimates (no top-1 regression);
  plus mandatory sanity: D >= 1 500, `invalid_pick == 0` all arms, `parent_chosen_mismatch <= 0.5 %`, split manifest
  exact/no TEST leakage, STOP present/valid in all D, all metrics finite.
  If GO: exit 0, stop execution, archive report/recipe/metrics/manifests; **the pilot does NOT build a bundle, gate
  or run a cell**. Next plan (fresh signed one-brick policy swap): copy `zero_world` to `zero_world_polrank`, replace
  ONLY `models/policy` with `policy_listwise` (truthful MODEL_INFO preserves prev -> chain depth 9, lineage cycle 9,
  no `ce_metrics.json`), gate `brick_gate.py C:/ares/bundles/zero_world_polrank --common-pack
  C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models` (no
  `--extra-mask` needed for policy; no `--gate-off`), then one fresh-seed 4 000 pooled (2 000/direction) A/B swap
  cell vs `zero_world` (`league_run.py --axis bundle --pairs zero_world_polrank:zero_world --swap --games 2000
  --concurrency 12 --seed 34101 --members ...`): PASS >=52.0 % and 95 % CI low >50.0; NULL <51.5 closes this
  BUILD_CARD-head listwise variant; band 51.5-52.0 repeat seed 34102 combined 8k >=52.0 and CI low >50.0; PASS ->
  confirm seed 34110 then fixed rulers (NETWORK 4k seed 18101 baseline 58.6; champion_l5 4k/dir L765 baseline 43.24).
- **NO-GO / NO_GO_POWER** (script exit 3): record the exact failed criteria (never edit bars or test games post hoc)
  as a fact about this objective/head/corpus/recipe (4 000 games, max_rows 8, 3 epochs, lr 3e-4, batch 256, T auto,
  seed 1, BUILD_CARD stop gate on `zero_world`); do NOT run a cell and do NOT tune on TEST. METHOD 12 scope: does not
  close search distillation in general, other live stop heads, other corpora/architectures or longer training.
  **Named next attempts (RULE ZERO, ranked):** (1) if the candidate improved over the parent but not over the CE
  control -> the dense objective adds nothing over CE; close it and go to #2; if the candidate did not learn
  (val/test metrics ≈ parent/train loss flat) -> either one bounded larger-corpus arm (fresh signed 12-16k games,
  max_rows 8, only with a new plan; no blind repeat) or #2; (2) search parity/consistency Java design (§2 #2, own
  signed plan); (3) coherent all-member true mask only with fresh signed corpus/disk decision (cycle7 regen 3-4 h,
  40-50 GB; low prior); (4) Stage 4b recurrence with fresh signed uncapped corpus (~50 GB, multi-day Java; low
  prior); (5) explicit owner-constraint proposal with cost (L769 stands; ruler is not a strength lever). The
  instrumentation fix is reusable for other live stop heads; never "closed, therefore done".

## 4. Stage table, disk/retention, no-silent-no-op table, what NOT to do

Clock origin: Stage 0 start recorded in `C:/ares/tmp/coplan18/plan_start.txt` (create after absence check). Box: first
2-4 h go/no-go; expected finish ~2.3-2.5 h, leaving buffer; no cell in this plan.

| stage | time | path / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.4 GiB; live packs cycle8/world_ps0/seed_zero + rulers); targets absent (`coplan18`, `distill_pilot`, `zero_world_polrank`, `junk_smoke`); `zero_world` RUN.json flags (13 types, search oneply, symmetric/pairs/phasePlayout, sell=false, NO rank=false/fullTypes/policyChoice/mustBuild/stopMargins); policy heads 14, BUILD_CARD meta/hash/schema/modelHash, prev chain 9; `junk_treat` format stats (4 000 headers = 500/file, 21 036 scored lines, 63 legacy cross-type duplicate `(game,step)`, zero STOP-chosen RANKING, binary stop counts); no JVM/cell/training; baselines 58.6/43.24 recorded | `test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py` pass; assertions fail loud if state differs |
| 1a Java instrumentation | 0:15-0:35 | edit `OnePlySearch.java` (publish `SearchScores.put` before `rankThis` early returns; one publication per scored decision) and `DecisionLogs.java` (`"seat"` in RANKING line); new `RankingCompletenessTest`/DecisionLogs tests; compile + targeted Java tests; no player/engine semantics change, no served/main edit | `mvn -s .mvn/settings.xml -q -DskipTests compile`; `mvn ... -Dtest=DecisionLogsTest,RankingCompletenessTest,SearchConfigLivenessTest test` exit 0; STOP-chosen RANKING writer/liveness test fails pre-fix and passes post-fix; record jar/class rebuild |
| 1b Python instruments | 0:35-1:00 | edit `ml/distill.py` (header skip, seat/type key + legacy rule + duplicate refusal, sentinel `legal&valid` mask, 3-way split + digest manifest, objectives, exact temp auto, out refusal, export modelHash/schema/ce_metrics omit/truthful metadata/prev-laps9); new `ml/distill_screen.py`; new `ml/tests/test_distill.py`; junk smoke in `C:/ares/tmp/coplan18/junk_smoke` then delete exact smoke dir | `test_distill.py` + existing suites pass; junk smoke: 4 000 headers skipped, 21 036 scored/legacy missing-seat lines, 63 legacy cross-type collisions handled via type key, 0 duplicate effective keys, BUILD_CARD 3 464, 0 STOP-chosen in legacy RANKING recorded; smoke model loads/laps9/13 heads byte-equal/target differs/ce_metrics absent; log archived |
| 2 corpus | 1:00-1:40 | 20-game smoke `smoke_gen` (search oneply, POLICY models=14, obs 1282, RANKING header + scored BUILD_CARD lines including >=1 STOP-chosen row matching chunk chosen/seat; delete smoke dir); `gen_corpus.py --out C:/ares/spl/distill_pilot --games 4000 --games-per-chunk 500 --matchups AGENT:AGENT:1 --threads 14 --bundle C:/ares/bundles/zero_world --max-rows-per-game-type 8 --megabytes-per-game 2.2 --seed 27001`; log `gen_distill_pilot.log`; verify summary 4000/0 failed, 8 chunk-numbered files/type + 8 RANKING sidecars, recipe generator absolute `C:\ares\bundles\zero_world`, seed/max_rows/matchups, RUN.json flags separately; `read_rankings` 4 000 headers skipped; binary kept BUILD_CARD rows == RANKING BUILD_CARD lines, STOP-chosen RANKING >0 equal binary STOP-chosen; joined count>=2 & valid>=2 >=8 000; TEST valid>=2 & valid STOP >=1 500 else NO_GO_POWER; record raw bytes/files | no cell/training concurrently; preflight space check `4000*2.2MiB + 25GiB + 2GiB ≈ 35.6 GiB` <187.4; generator writes only `C:/ares/spl/distill_pilot`; JVM log has `[SEARCH] one-ply on`, `[POLICY] models=14`, `obs 1282` (no `sell=false` log assertion) |
| 3a train | 1:40-1:55 | `--out` absent; listwise `--temperature auto --objective listwise`, CE `--objective ce` (no temperature); same split/epochs/lr/batch/seed; logs `train_policy_listwise.log`, `train_policy_ce.log` | exit 0 both; identical `rows_train/val/test` AND split game-set SHA256 digests; finite best_epoch/val_loss; auto T in [0.01,1.0] with `temperature_includes_stop=true`; target hash differs parent; 13 heads byte-equal; `modelHash`/schema preserved; `ce_metrics.json` absent; `brick_gate.laps`==9; wrong counts/mask/hash/out -> VOID fix rerun, no overwrite |
| 3b screen | 1:55-2:25 | `distill_screen.py` locked command; report `C:/ares/tmp/coplan18/distill_screen.json`, log `distill_screen.log` | split manifest/digest/no-leakage verified; STOP present/valid all D; D>=1500; `invalid_pick==0` all arms; `parent_chosen_mismatch<=0.5%`; metrics finite; exit 0 GO / 3 NO_GO or NO_GO_POWER / 1 error; GO iff all 4 frozen criteria hold; report includes scale caveat; no bundle/gate/cell in this plan; record verdict and next named attempt |
| owner/record | end | self-play `zero_world` only; no champion/NETWORK data/teacher/corpus; no external corpus; no hand-written rules; no player/engine/layout/model-format semantics change (instrumentation-only Java logging change compiled/tested); co-planner writes only this file; implementer appends ledger row after verdict | disk/retention below; no push/main/served edit; no model/bundle deletion; no D: writes |

**Disk/retention.** Raw `C:/ares/spl/distill_pilot` ~5-9 GiB on C: only (estimate: 4 000 × ~2.2 MB ceiling ~8.6 GiB;
measured after gen); C stays >~175 GiB free. No pack, no new bundle; run outputs `C:/ares/runs/zero_world_polrank/*`
and logs/JSONs under `C:/ares/tmp/coplan18/` are <100 MB. On **NO-GO/NO_GO_POWER**: archive `recipe.json`,
`summary.json`, RANKING/size manifest, screen report; delete ONLY exact `C:/ares/spl/distill_pilot` after verifying
path (raw experiment closed; free restored) - never models/bundles/live packs/junk_treat. On **GO**: keep
`C:/ares/spl/distill_pilot` as provenance of the candidate policy head through the next signed cell (or delete only
after that plan packs/uses it); archive manifests. If any run refuses for space: run `ml/disk_audit.py` first and
delete only per classes; never delete models/bundles; no D: writes.

**No-silent-no-op table (new flags/checks).** Java: publication order moved before `rankThis` early returns —
tested by STOP-chosen RANKING writer/liveness test and fresh-corpus completeness check (binary BUILD_CARD rows ==
RANKING lines, STOP-chosen >0); `"seat"` field present on every new RANKING line; direct-record free-blue/UNMI_RT
omission documented and outside BUILD_CARD pilot; no semantics change. Python: `--objective` invalid choice ->
argparse error; `--temperature` required for listwise / refused for ce; auto temp exact rule (TRAIN valid legal
scores incl STOP, median population std before clamp; non-finite or <=0 -> `SystemExit`; else clamp `[0.01,1.0]`;
`<50` train menus -> `SystemExit`); mask `legal & valid` excludes padding and sentinel `<= -1e4` from teacher
softmax, model log-softmax/argmax and CE loss; rows valid<2 skipped/counted; zero usable -> `SystemExit`; CE chosen
validated legal+valid in valid_count; `--test-fraction`/`--val-fraction` bad sum/small split -> `SystemExit`; split
manifest/digest and no-TEST-leakage compared in screen, mismatch -> VOID; `--out` exists -> refusal at start and
export (no `rmtree`); target weights identical -> VOID; export schema/hidden/`modelHash`/reference mismatch ->
refusal; only 13 non-target head dirs copied, no parent `MODEL_INFO`/`DONE`/`ce_metrics.json`, own metadata/`DONE`,
`prev` preserved, laps 9 asserted; screen split mismatch/leakage/missing STOP/`invalid_pick>0`/`parent_chosen_mismatch
>0.5%`/D<1500 -> loud exit (1 or 3), never a silent fallback; `junk_treat` smoke explicitly legacy/censored, not
evidence; `GEN` recipe/flag assertions and RANKING header/ids/seat/chosen assertions in smoke preflight; `zero_world`
RUN assertion that `rank=false`/`fullTypes`/`policyChoice`/`mustBuild`/`stopMargins` are absent (else the stop-gate
mechanism claim is void and the plan stops for redesign).

**What NOT to do.** No bundle, gate or cell in this plan (even if GO); no second training on TEST; no post-hoc bar,
seed or split change; no tuning temperature on TEST; no using `C:/ares/spl/junk_treat` as pilot data; no censored-
corpus fallback without a freshly re-registered design (rejected here: the declared STOP/ACT comparison could not be
run); no new generation beyond the 4 000 games (and 20-game smoke); no packing; no training other heads for the
verdict; no player/engine/layout/model-format/flag semantics change (only the declared instrumentation logging
change); no changing the free-blue shortcut; no champion/NETWORK games/models/data as teacher/corpus; no external
opponent corpus; no hand-written cards/rules; no recycling closed/null levers; no `--force`/`--overwrite`; no editing
`zero_world`/served player/`main`; no delete of models/bundles/live packs; no D: writes; no ledger edit by co-planner
(implementer appends after verdict); no single-seed accept or cell verdict without the separately signed cell plan;
no deploy/push; no old-vs-new champion comparison; never present closure as endpoint.

## The one number

**4 000** - the breakdown headers in a 4 000-game RANKING directory (500 per chunk, one per game; NOT one per
chunk), paired with the censoring proof **536 / 4 000** STOP-chosen `junk_treat` BUILD_CARD rows missing from
RANKING (3 464 RANKING lines / 4 000 binary rows; zero STOP-chosen RANKING lines across the fixture; 63 legacy
cross-type `(game,step)` collisions) - which is why this plan first makes the instrumentation-only Java fix that
publishes `SearchScores` before the `rankThis` early returns and adds `"seat"` to the RANKING line, keyed by
`(game,step,type,seat)` (legacy missing-seat `(game,step,type)`), and then runs the pre-registered BUILD_CARD
STOP-gate pilot with GO bars: candidate STOP/ACT agreement > parent and CE control (95 % CI low > 0), candidate mean
regret < both (CI high < 0), flip >= **2.0 %** of denominator TEST menus, top-1 not worse, `invalid_pick==0`,
D >= 1 500, split manifest/no TEST leakage. One fresh 4 000-game search-on self-play corpus (`zero_world` vs
`zero_world`, seed 27001), 70/10/20 game-disjoint split, no bundle/cell until a separately signed plan; after a NO-GO
the search continues with the ranked hand-over in §3.4 - never an endpoint.
