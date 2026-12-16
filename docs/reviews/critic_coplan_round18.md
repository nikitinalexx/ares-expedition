# Review 49 - round 18: the co-planner's plan (`docs/COPLAN_round18.md`)

Adversarial critic (METHOD 27/28), round 18. Read in full: `docs/COPLAN_round18.md`; `docs/LEDGER.md` L761-L790; my review 48
(`docs/reviews/critic_coplan_round17.md`); and read-only checks on `ml/distill.py`, `ml/train_policy_ce.py`, `ml/gen_corpus.py`,
`ml/phase_model.py`, `ml/brick_gate.py`, `ml/ares_data.py`, `OnePlySearch.java` (`rankThis`, `search`, `score`, `logit`,
`symmetricScore`, `valueAt`, `chooseCorporation`, `choosePayment`, `rankBuildSlot`, `rankBlueSlot`), `DecisionLogs.java`
(`finish`, RANKING writer, `sampled`, `seatOf`), `SearchScores.java`, `NeuralPolicy.java`, `AgentDecisionService.java`,
`BuildCardDecisions.java`, `HandCardDecisions.java`, `MulliganDecisions.java`, `StandardActionDecisions.java`,
`BlueActionDecisions.java`, `ObservationBuilder.java`, `SelfPlayRunner.java`, `SelfPlayMain.java`,
`C:/ares/bundles/zero_world/{RUN.json,models/policy}` (including the 14 heads and `MODEL_INFO.json`), `C:/ares/spl/junk_treat`
(`recipe.json`, all 8 `RANKING.*.jsonl`, binary `.ares` chunks), and the absent target paths. No code, plan, ledger, cell,
generation or training was written or started; this file is the only write.

**VERDICT: REFUSED as written.** The policy-mechanics narrowing and the self-play/owner constraints are largely right, and the
three pre-existing `ml/distill.py` defects are real. But the plan's **RANKING format facts are wrong in ways that break its own
smoke test**, and, more importantly, **RANKING is censored by `OnePlySearch`'s early returns**: it contains no policy-STOP
decisions at all (and no guaranteed-free blue actions), so the claimed CE "mixed target" baseline is false and the planned
STOP-agreement/flip-rate screen is not the comparison the plan describes. Exact changes required before implementation are
listed in §E; a corrected plan is signable.

---

## A. Verified policy mechanics and what the plan gets right (and wrong)

1. **`zero_world` flags and policy heads are as stated.** `RUN.json`: `search=oneply`, `symmetric=true`, `pairs=true`,
   `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`, `junkMargin=117`, `determinize=true`,
   `determinizeSamples=1`, 13 types (`BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,
   SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN`), `sell=false`; no
   `rank=false`, `fullTypes`, `policyChoice`, `mustBuild` or `stopMargins`. `models/policy` has 14 head directories
   (the 13 plus `UNMI_RT`); `BUILD_CARD/model.json`: `schemaHash=6c7f954ec4d05e94`, `obsSize=1282`, `candFeatures=269`,
   `hidden=[256,128]`, `weightsCount=432901`, `modelHash=2773f40e76a04475`; `MODEL_INFO.json` `prev` chain is 9 links
   (`zero_world` -> `zero_cycle8` -> ... -> `zero_cycle1`). Verified.
2. **The `rankThis` gate on `BUILD_CARD` is a binary STOP/ACT gate.** In `OnePlySearch.search` (lines 2641-2700), with
   `rankOnly=true`, `fullTypes` empty, `policyChoiceTypes` empty, `mustBuild=false`, `stopMargin=0`, and `junkGate=MULLIGAN`
   only: if the policy argmax is STOP (or no model), the method returns the policy's STOP index (no gate override for
   `BUILD_CARD`); if the policy argmax is non-STOP, `best = bestCard` (the V-best non-STOP card, including the pair extension
   for `BUILD_CARD`) is returned. The policy's card ordering is therefore a play no-op on `BUILD_CARD`; only STOP vs ACT is
   live. `mustBuild` / positive `stopMargins` / `junkGate` would change that, and none applies to `BUILD_CARD`.
   - The stop IDs are correct for the live stop-bearing heads: `BUILD_CARD`, `PERFORM_BLUE_ACTION` and `MULLIGAN` append
     `CardFeatures.STOP_ID=65535`; `STANDARD_ACTION` uses `STOP=0`; `HandCardDecisions` (`SELL_CARDS_LAST_ROUND` and
     `SELL_CARDS`) appends 65535 **only when `mayStop` is true**. Correction: `SELL_CARDS_LAST_ROUND` is not unconditionally
     stop-bearing — in `junk_treat` only 943/4000 binary rows contain 65535; the other 3057 have no STOP candidate (all
     scored). `SELL_CARDS` is disabled by `sell=false`.
   - `DRAFT_CARDS`, `DISCARD_CARDS` and `PICK_PHASE` are (contrary to the plan's wording) routed through `search()` too:
     they have no STOP candidate, so the `rankThis` block falls through to `bestCard`; the policy has no play effect there.
     `PICK_CORPORATION` is handled by `chooseCorporation`, which ranks by raw/symmetric value or corp playout and never calls
     `neuralPolicy`; `choosePayment`, `rankBuildSlot`, `rankBlueSlot` use value ranking; `UNMI_RT` is outside `search.types`
     and indeed falls back to policy directly. The conclusion for a `BUILD_CARD`-only policy brick is still right: it can only
     change play via the `BUILD_CARD` STOP/ACT decision.
3. **STOP-score scale asymmetry is real (and the plan itself records it in §2 #2).** `bestOfStop` is
   `Math.round(logit(stopObs) * 1000f)` with `stopObs = decision.observation()` (the full own observation), while a
   `BUILD_CARD` candidate's `score()` calls `valueAt(copy, me, observation)` and with `symmetric=true` uses
   `symmetricScore(observation, buildPublic(copy, other)) = (logit(mine) - logit(opponent_public))/2`. The plan's fallback #2
   names this; it remains a caveat of the "search argmax" teacher the screen measures against, not a hidden fact. MULLIGAN's
   STOP baseline is a playout score instead (`playoutTypes`), not a logit.

---

## B. RANKING format: the plan's facts are refuted by the live writer and `junk_treat`

1. **Header lines are per GAME, not per chunk.** `DecisionLogs.finish` adds `{"game":...,"breakdown":[[...],[...]]}` once
   per finished game that has pending rows (lines 417-422), then scored lines. `junk_treat` has **4000 breakdown headers**
   (500 in each of the 8 `RANKING.00000i.jsonl` files), not 8. The plan says "one header line per chunk", "8 header lines",
   and requires smoke `read_rankings` to skip 8 headers; those assertions are wrong and would fail a correct reader.
2. **`SearchScores.put` is skipped on every policy-STOP early return, so RANKING is censored.** The put is at lines 2724-2726
   of `search()`, AFTER:
   - `if (policy < 0 || options.get(policy).id() == BuildCardDecisions.STOP) { ... return policy; }` (line 2690), and
   - `if (bestCard < 0) return policy;` (line 2694).
   Thus for every `rankThis` menu where the policy chooses STOP, no scores are published and `DecisionLogs.record` writes the
   binary row with `scores == null` -> no RANKING line. This is verified exactly on `junk_treat`:
   - `BUILD_CARD`: 4000 binary rows (cap 1/game), **536 chosen STOP**, 3464 RANKING lines (exactly the 3464 non-STOP rows);
   - `MULLIGAN`: 4000 binary rows, **3896 chosen STOP**, only 104 RANKING lines;
   - `STANDARD_ACTION`: 4000 binary rows, **2695 chosen STOP (id 0)**, 1305 RANKING lines;
   - `SELL_CARDS_LAST_ROUND`: 4000 binary rows, 943 with a STOP candidate and all 943 chosen STOP, 3057 RANKING lines
     (the 3057 rows without a STOP candidate);
   - `PERFORM_BLUE_ACTION`: 4000 binary rows, **1100 chosen STOP** (including 1100 one-candidate STOP-only menus), 2900
     non-STOP rows, but only **2181** RANKING lines: 719 non-STOP rows are also missing; the `blueAction`
     `guaranteedActions.freeBlueAction` shortcut records directly without calling `search()` and is the likely direct-record
     path (verify/diagnose the exact count while fixing).
   - Across all stop-bearing types in `junk_treat`, **every RANKING line has `chosen` != STOP** (count of chosen STOP in
     RANKING lines = 0). Meanwhile the teacher argmax over valid scores IS STOP on 582/3464 `BUILD_CARD` RANKING rows (694/2181
     `PERFORM_BLUE_ACTION`; 493/1305 `STANDARD_ACTION`), even though the parent policy never stopped on any of those rows.
   This refutes §1.5's statement that current CE trains STOP rows on "the policy's own past stop": in the RANKING-joined
   dataset used by `ml/distill.py --data ...`, there are **zero STOP-chosen rows**. The planned CE control would see only
   non-STOP `chosen` labels, while the listwise arm sees the STOP candidate score; comparing them on STOP agreement/regret is
   structurally tilted and is not the declared test. Also, the parent stop decision on every RANKING TEST row is mechanically
   non-STOP, so `stop_agreement(parent) = 1 - teacher_stop_rate` and `flip_rate` can only measure non-STOP -> STOP flips.
3. **The join key `(game, step)` is wrong, and the plan's duplicate rejection would fail on the real fixture.** `step` is a
   per-player counter (`DecisionLogs.record`: `buffer.steps.merge(player.getUuid(), 1, ...) - 1`), both seats are recorded in
   `AGENT:AGENT:1` self-play, and the RANKING line does **not** contain `seat` or `type`-disambiguated key data beyond `type`.
   In `junk_treat` there are **63 duplicate `(game, step)` keys**, all cross-type/cross-seat: e.g. game
   `8989732859698741262`, step 67 is `PICK_PHASE` seat 3 and `BUILD_CARD` seat 0; game `8989732859698741294`, step 15 is
   `STANDARD_ACTION` seat 3 and `PERFORM_BLUE_ACTION` seat 0. `read_rankings` keyed by `(game, step)` silently overwrites
   earlier lines, and the plan's proposed "require no duplicate `(game, step)`; reject" makes the `junk_treat` smoke fail
   immediately. With the planned `--max-rows-per-game-type 8`, same-type, same-step collisions between the two seats are also
   possible, so keying only by `(game, step, type)` is not enough without either a seat field or a tested strict collision rule.
4. **Existing `ml/distill.py` defects are verified:** `read_rankings` raises `KeyError` on the breakdown header (it does not
   skip it), silently `continue`s malformed JSON, indexes rows without validation; `main` does `shutil.rmtree(args.out)` if
   the output exists; export copies the parent's `MODEL_INFO.json`/`DONE` unchanged and calls `export_from_arrays` without
   `model_hash_value` (so the exported target loses `modelHash`); `read_rows` has no chosen/sentinel/type validation and no
   test split. The plan's fixes are directionally right but must be corrected for the above and for the details in §C.

---

## C. Instrument, training and screen defects that still need fixing

1. **RANKING completeness and key (blocking):** choose one and write it into the plan:
   - Preferred: move `SearchScores.put(decision, scores.clone())` in `OnePlySearch.search` to before the `rankThis` early
     returns (after failed-candidate handling/scored check), so every scored menu including policy-STOP decisions publishes
     scores and `DecisionLogs` writes a RANKING line (and CE gets STOP labels). This is an instrumentation-only Java change;
     add a test/liveness assertion that a STOP-chosen menu produces a RANKING row, rebuild (`mvn`), and update the plan's
     "no Java change" claim. Also decide whether `guaranteedActions.freeBlueAction` rows should publish scores (the plan's
     screen is BUILD_CARD-only, but the RANKING format/description must say what is complete).
   - Also add the seat provenance to the join: either write `"seat"` in the RANKING JSON line in `DecisionLogs.finish` and
     key by `(game, step, type, seat)` (recommended; instrumentation-only), or key by `(game, step, type)` and pre-register a
     loud handling of same-type cross-seat collisions; never key by `(game, step)` and never silently overwrite. Update the
     `junk_treat` smoke expectations to **4000 headers** and accept/record the 63 legacy cross-type key collisions (the fixture
     has no seat field; reader must handle legacy lines or use a new fixture). If the plan refuses any Java change, it must
     explicitly switch to a censored-corpus design: document zero STOP-chosen RANKING rows, rewrite the CE-control claim, the
     screen's parent/flip definitions and the GO interpretation, and re-register them before seeing data. As written, neither
     path is coherent.
2. **Temperature auto is self-contradictory:** §3.1 says auto = median over TRAIN menus of population std of valid legal
   scores, clamped to `[0.01,1.0]`, failing only `<50 train menus / non-finite`; the tests line says
   "temperature auto deterministic/clamped/**refuses flat**"; the no-silent table says "auto temp refuses <50 train menus or
   **flat/non-finite**". Pick one exact rule (e.g., compute median std before clamping; if `<=0` or non-finite -> SystemExit;
   else clamp to `[0.01,1.0]`), update tests/table/metrics, and record whether the median includes STOP scores (state it
   explicitly; it affects the scale).
3. **Masking/loss semantics:** mask must exclude both padding and invalid-sentinel legal candidates (`score <= -1e4`) from
   the teacher distribution, the model log-softmax and argmax, not merely pad by `count`; otherwise sentinel `-2147483.8`
   is larger than the `-1e9` padding and invalid candidates can enter masks/argmax/loss. Record `valid` count per menu; rows
   with fewer than 2 valid legal scores are skipped and counted; fail loud if zero usable rows. Use masked target `-1e9` and
   explicit boolean mask `legal & valid` in loss/eval/screen. `--objective ce` must use only `chosen` validated
   `0 <= chosen < valid_count`; listwise/CE both use the same rows/split/mask/head/warm-start/epochs/lr/batch/seed.
4. **Split/leakage proof:** `game_split` formula (`uint64(game)*2654435761 % 1000`; test 0..199, val 200..299, train 300..999
   for 0.1/0.2) and >=50-row minimum are sensible, but the screen cannot verify "no TEST game in rows_train/rows_val" from
   row counts alone. Record the exact split game-hash sets or a sorted/digested split manifest in `distill_<TYPE>.json` (and
   in the screen JSON), and make `distill_screen.py` compare against that, not just recompute the same formula. State that
   best epoch is chosen on VAL and TEST is evaluated once; fail loud on any count/hash mismatch. Stage 2's TEST>=1500 power
   floor must be on `count>=2` **and** valid-teacher>=2 rows after joining, not raw rows.
5. **Screen definitions need exactness:** state the denominator for `stop_agreement` (TEST BUILD_CARD menus with >=2 valid
   legal scores and the STOP candidate present; build menus always contain 65535); state that parent stop decisions are the
   loaded parent model's argmax over candidates (or assert equality with `chosen==STOP` only after the RANKING completeness
   fix); define `flip_rate` as fraction of those TEST menus where candidate STOP-vs-non-STOP differs from parent, with exact
   numerator/denominator and the `>=2.0%` pre-registered threshold; define `invalid_pick` exactly and make GO require zero (or
   a pre-registered count, never "anomaly"); exclude invalid picks from regret denominator but report the denominator and
   count; use Java first-max tie-break for teacher argmax and model argmax; resample TEST games with replacement B=4000 seed
   27018 and compute paired differences within each resample, percentile 95% CI. Report the STOP-score scale caveat
   (`bestOfStop` raw logit vs `symmetricScore` candidates; MULLIGAN playout) in the JSON so the "search argmax" teacher is
   not presented as an exact stop margin.
6. **Export/provenance and tests:** the plan's `--out` refusal (never `rmtree`), byte-identical non-target 13 heads,
   preserved schema/modelHash, truthful `MODEL_INFO.json`/`DONE`, `prev` = parent's `prev` (so `brick_gate.laps()==9`), target
   weight change assertion, and reference forward check are right. Record that `export_from_arrays` needs `model_hash_value`
   and that parent `MODEL_INFO.json`/`DONE`/`ce_metrics.json` are not copied as stale provenance (copy only non-target head
   dirs and write our own metadata; decide explicitly whether `ce_metrics.json` is omitted or replaced). Add `MODEL_INFO`
   fields for objective/temperature/data/base/fine_tuned_from/prev/chain_note/split counts. Test CE/listwise loss difference,
   header skip, malformed/duplicate keys with the corrected key, exhaustiveness of RANKING, and laps9/byte-equality; keep the
   existing suites.
7. **Stage 2 command/checks:** `gen_corpus.py --out C:/ares/spl/distill_pilot --games 4000 --games-per-chunk 500
   --matchups AGENT:AGENT:1 --threads 14 --bundle C:/ares/bundles/zero_world --max-rows-per-game-type 8
   --megabytes-per-game 2.2 --seed 27001` is a valid self-play command (no `opponent_bundle`/`opponent_code`, so the
   `AGENT:AGENT:1` rewrite does not fire; both seats use `zero_world`'s flags). Corrections to the preflight checks:
   - `recipe.json` records `generator` as the absolute path `C:\ares\bundles\zero_world` (not literal `zero_world`) and has
     **no `flags` field**; verify `ares.agent.search=oneply`/`ares.agent.sell=false` in `zero_world/RUN.json` separately.
   - The JVM prints no `sell=false` line; remove that log assertion and check `RUN.json` flags instead. `[SEARCH] one-ply on`,
     `[POLICY] models=14` and `obs 1282` are real log fragments.
   - `junk_treat` shows 4000 games at 2.55 games/s (~26 min) with cap 1; 30-40 min for cap 8 is reasonable; raw size is an
     estimate until measured. `gen_corpus.check_space` needs `4000*2.2 MiB + 25 GiB floor + 2 GiB = ~35.6 GiB` (25 GiB
     floor, not the plan's "~68.6 GiB needed incl 50 GiB floor"); record the actual free space and post-run bytes.
   - 8 RANKING files/chunks is right, but each has ~500 breakdown headers, not 1; Stage 2's `read_rankings` header count must
     be 4000 (or per-chunk recorded), and BUILD_CARD count>=2/valid>=2 joined rows>=8000 must be measured after the corrected
     join. `chunks/type` wording means 8 chunk-numbered files per type plus 8 RANKING sidecars; verify both and `summary.json`
     4000/0 failed.

---

## D. Offline screen validity, GO/NO-GO, and owner/disk constraints

- **If §C1's Java instrumentation fix is adopted**, the held-out screen is a reasonable, cheap, falsifiable pilot: listwise
  soft-target vs CE on the same game-disjoint 70/10/20 split, TEST only for the single reported check, paired game-clustered
  bootstrap, pre-registered four GO conjuncts (stop agreement > parent and > CE with CI low>0; mean regret < parent and < CE
  with CI high<0; flip>=2%; top-1 point estimate >= both), no bundle/gate/cell in this plan, and a separately signed
  one-brick policy-swap cell only after GO. The GO cell handover (`zero_world_polrank` replacing only `models/policy`,
  `lineage-cycle 9`, gate with `--extra-mask` not needed for policy, seed 34101, 4k pooled swap bars PASS>=52.0 & CI
  low>50.0 / NULL<51.5 / band repeat 34102 / confirm 34110 / anchors) is properly deferred. Keep the scale caveat in §C5.
- **If §C1's Java fix is NOT adopted, this plan cannot be signed:** the RANKING-joined CE control has zero STOP labels, the
  parent never stops on any RANKING TEST row, and the screen's stop-agreement/flip-rate bars are not the pre-registered
  comparison described in §3.4. Do not run the corpus/training under that interpretation.
- **Owner constraints verified:** `AGENT:AGENT:1` against `--bundle zero_world` is self-play with the same `zero_world`
  policy/value/flags on both seats (no champion/NETWORK model/data/teacher, no external corpus, no hand-written deployed
  rules); `junk_treat` is smoke-only and not training data; no bundle/gate/cell here; no main/served deploy; no model/bundle
  deletion; C:-only writes and raw retention on GO / deletion only on NO-GO after archive; no D: writes; no JVM overlap with
  a cell (no cell). These parts are signed in principle.
- **Record corrections needed:** 4000 headers (500/chunk), not 8; RANKING censoring and zero STOP-chosen lines + free-blue
  shortcut omission; duplicate `(game,step)`/missing seat and `type` join; `SELL_CARDS_LAST_ROUND` stop only when
  `mayStop`; temperature auto clamp vs flat-refusal contradiction; mask/loss sentinel details; split manifest/leakage proof;
  recipe generator/flags and nonexistent `sell=false` log assertion; `~35.6 GiB` preflight (25 GiB floor), not `~68.6 GiB`
  incl 50 GiB floor. Correct these in the plan text, §3.1-§3.4, the stage table and the no-silent table before implementation.

---

## E. Exact changes required before implementation (resubmit; REFUSED as written)

1. **Fix the RANKING data path and plan claim:** move `SearchScores.put(decision, scores.clone())` in `OnePlySearch.search`
   before the `rankThis` early returns (so every scored menu, including policy-STOP choices, has a RANKING line) and add a
   test/liveness check for that; update the plan's "no Java/engine change" statement and commands to compile/test. If a Java
   change is absolutely refused, explicitly re-scope the plan to a censored corpus: document zero STOP-chosen rows, remove
   the false CE mixed-target claim, rewrite the screen baseline/flip/GO definitions and pre-register the changed comparison
   before any data is generated (not recommended; the declared test would not be tested).
2. **Fix the key/seat provenance:** include at least `type` and seat identity in the join (recommended: add `"seat"` to the
   RANKING line in `DecisionLogs.finish` and key `(game,step,type,seat)`; at minimum never use `(game,step)` and pre-register
   a loud collision handling rule). Never overwrite duplicates silently. Update `read_rows`/`read_rankings` to validate the
   full key, type, ids order/count, chosen, and to reject malformed lines with file/line names.
3. **Correct the smoke fixture expectations:** `junk_treat` has **4000 breakdown headers** (500 per file) and 63 legacy
   cross-type duplicate `(game,step)` keys; `read_rankings` must skip the headers and handle/record those collisions (legacy
   fixture lacks `seat`); smoke expects 21036 scored lines and BUILD_CARD 3464, not 8 headers. Add tests for the new
   seat/type key, legacy fixture, and STOP-chosen RANKING lines after the Java fix.
4. **Fix instrument semantics:** exact temperature-auto rule (resolve clamp vs refuse-flat contradiction and state whether
   STOP is included in the median); mask = legal AND finite score > -1e4 for target, logits and argmax, sentinel excluded;
   record split game-hash manifest/digest and require screen to verify no TEST leakage against it; make CE use validated
   `chosen` and no temperature flag/default; record truthful `MODEL_INFO`/own `DONE`, preserve `prev`/laps 9 and
   `modelHash`, copy only non-target head dirs, refuse existing output without `rmtree`.
5. **Make `distill_screen.py` definitions exact:** parent stop decisions from the loaded parent model (or asserted equivalent
   after the RANKING fix), exact denominators for `stop_agreement`/`flip_rate`/regret, `invalid_pick` rule and exact GO
   requirement, first-max tie-break, paired game-clustered bootstrap B=4000 seed27018, Test-only once, and include the
   STOP-score scale caveat in the report. Keep the four frozen GO bars and the separately signed cell handover; no bundle/
   gate/cell in this plan.
6. **Correct plan record/check text:** 4000 headers; RANKING censoring; SELL_CARDS_LAST_ROUND conditional stop; 35.6 GiB
   preflight (25 GiB floor); recipe absolute generator/no flags; remove nonexistent `sell=false` log assertion; verify flags
   from `zero_world/RUN.json`; require TEST>=1500 on valid count>=2 after the corrected join.
7. **RULE ZERO handover:** the plan's ranked next attempts (dense-vs-CE closure, Java parity design, coherent all-member mask
   only with fresh corpus, Stage 4b recurrence, explicit owner constraint) correctly avoid presenting a NO-GO as an endpoint.
   Retain that handover, updated for the corrected screen and for the named Java-vs-censored choice above; a corrected plan
   with these changes can be signed and then implemented without touching `main`, served models, live packs or D:.

---

## The one number

**3,464 / 4000** — the `junk_treat` `BUILD_CARD` RANKING lines / binary rows, with **536 STOP-chosen rows missing from
RANKING** (plus 4000 breakdown headers, not 8, and 63 cross-type `(game,step)` collisions); the planned pilot cannot test its
own CE-vs-listwise stop comparison until RANKING publishes STOP decisions and uses a seat/type key, so implementation is
REFUSED until §E is incorporated.

---

# Review 49b - revised plan verdict (`docs/COPLAN_round18.md`, revision after Review 49)

Read the revised `docs/COPLAN_round18.md` in full (423 lines) and re-checked the relevant read-only facts:
`C:/ares/bundles/zero_world` policy heads/meta/`MODEL_INFO.json` chain, `OnePlySearch.search` publication order and early
returns, `DecisionLogs.finish`/`record`/`seatOf`, `SearchScores`, `AgentDecisionService` direct hooks under
`zero_world` flags, `ml/distill.py`, `C:/ares/spl/junk_treat` (8 RANKING files, 4 000 headers = 500/file, 21 036 scored
lines, legacy missing-seat lines, 63 cross-type `(game,step)` collisions, per-type counts, zero STOP-chosen RANKING lines,
binary stop counts), and the existing Java tests (`DecisionLogsTest`, `BuildCardDecisionsTest`, `SearchConfigLivenessTest`,
`.mvn/settings.xml` exists). No code, plan, ledger, cell, generation or training was written or started; this append is the
only write.

**VERDICT: SIGNED WITH CHANGES.** The revision incorporates every substantive change in Review 49 §E 1-7:
the Java instrumentation-only fix moves `SearchScores.put` before the `rankThis` early returns and adds `"seat"` to RANKING
lines; the Python reader uses `(game,step,type,seat)` for new lines and `(game,step,type)` for legacy missing-seat lines and
rejects duplicate canonical keys loudly; the 4 000-header/63-collision/zero-STOP-chosen facts and 35.6 GiB space figure
are corrected; `legal & valid` masks sentinel and padding; temperature auto has one exact incl-STOP rule with flat/nonfinite
refusal and clamp; split manifests/digests and no-TEST-leakage checks are specified; the screen has D, first-max tie-break,
stop agreement, regret denominator, invalid_pick, parent_chosen_mismatch, paired game-clustered bootstrap and scale caveat;
export preserves `modelHash`/schema, writes truthful own metadata and omits `ce_metrics.json`; owner/self-play constraints,
no bundle/gate/cell in this plan, and the RULE ZERO handover are retained. No blocking defect remains. Three small exact
changes are required before implementation so the written protocol is internally consistent:

1. **Make the CE/listwise usable-row predicate identical (shared chosen validation).** §3.1b says `read_rows` validates
   `chosen` and skips `chosen_invalid_rows` *for `--objective ce` only*, while §3.3/§3.4 require both arms to have identical
   `rows_train/rows_val/rows_test` and split game-set SHA256 digests. Fix: validate `chosen` as part of the shared usable-row
   definition for **both** objectives (skip and count `chosen_invalid_rows` for both, or fail loudly/VOID before training if
   any `chosen_invalid_rows > 0` in the selected corpus), and add a test that both `--objective listwise` and
   `--objective ce` load identical row/game sets, split counts and digests and record the same `chosen_invalid_rows`.
   (`junk_treat` has 0 chosen-invalid RANKING lines and fresh corpus expects 0, but the protocol must not diverge.)
2. **Disambiguate `choice_M` and `invalid_pick_M`.** §3.4 says both that the `legal & valid` mask applies to model argmax and
   that `choice_M = argmax over legal&valid logits`, then defines `invalid_pick_M` as count where `choice` is not in the mask;
   if argmax is restricted to the mask, "not in mask" is vacuous and no finite pick of a sentinel candidate can be reported.
   Pick one exact rule and align the metrics/tests/JSON: either compute model argmax over all legal candidates and count
   `invalid_pick` when the pick is outside `legal&valid` (masking only the loss/teacher distribution), or keep masking the
   argmax and define `invalid_pick` solely as "no finite logit in mask" (and report the all-legal pick separately). State
   whether `stop_agreement`, `flip_rate`, `agree_top1` and `parent_chosen_mismatch` use the same chosen rule; do this before
   freezing the screen.
3. **Make the Java test/liveness stub and smoke guarantee concrete.** The Java tests must not rely on a nonexistent mocking
   dependency: specify the exact stub/fixture for the liveness test (e.g. a subclass of `NeuralPolicy` overriding
   `choose(Decision, boolean)` to return the STOP index with cleared model properties, or a direct `SearchScores.put` +
   `OnePlySearch.search` fixture), the value-model path it uses, and assert exit 0 with no silent `Assumptions` skip for the
   new `RankingCompletenessTest`; keep the `mvn -s .mvn/settings.xml` compile and targeted-test commands. Also make the
   20-game smoke's ">=1 STOP-chosen BUILD_CARD RANKING line" assertion deterministic-safe (record the count; if the seeded
   smoke has zero, assert the writer/liveness fixture separately rather than failing a correct implementation), and align
   the Stage 2 power-floor check text with the exact screen denominator D (`count>=2`, `valid>=2`, STOP present/valid in
   TEST; `>=1 500`).

With those three small corrections, proceed; no bundle/gate/cell in this plan, and the RULE ZERO next attempts and owner
constraints remain as written. The revised plan is not an endpoint and does not license generation/training until the
changes above are in place.
# Review 49b - revised plan verdict (COPLAN_round18.md after Review 49)

The revised plan incorporates every substantive change of Review 49 E1-7 (Java instrumentation-only fix: SearchScores.put moved before the rankIt early returns + seat field in RANKING lines + liveness/writer tests; (game,step,type,seat) keys with legacy (game,step,type) and loud duplicate rejection; 4 000 per-game headers; 63 legacy cross-type collisions; legal&valid mask; exact temperature-auto incl-STOP rule; split digest manifests; exact screen denominator/choice/regret/invalid_pick/tie-break/bootstrap definitions; truthful MODEL_INFO/DONE with preserved modelHash/schema/prev and omitted ce_metrics.json; owner/self-play constraints and RULE ZERO handover).

**VERDICT: SIGNED WITH CHANGES.** Three small exact corrections before implementation:
1. Shared chosen validation for BOTH objectives (read_rows skips/counts chosen_invalid_rows identically for listwise and ce; test identical rows/game sets/splits/digests and chosen_invalid_rows).
2. Disambiguate choice_M and invalid_pick_M: choice_M = argmax over ALL legal candidates (first-max); invalid_pick_M counts picks outside legal&valid; stop_agreement/flip_rate/agree_top1/parent_chosen_mismatch use that same rule.
3. Concrete Java liveness test without mocking dependency (StopPolicy subclass overriding choose), no Assumptions skip; deterministic-safe 20-game smoke STOP assertion (record count; rely on writer/liveness fixture if seeded smoke has zero).
No bundle/gate/cell in this plan; not an endpoint.
