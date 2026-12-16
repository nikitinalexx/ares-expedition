# Review 44 - 16/12, round 13: the co-planner's plan (`docs/COPLAN_round13.md`)

Adversarial critic (METHOD 27/28), round 13. Read in full: `docs/COPLAN_round13.md`; `docs/LEDGER.md` L762, L765, L769,
L777-L782; my review 43; `docs/PLAN_ZERO.md`, `docs/NOW.md`; and the code/instruments/artefacts the plan cites
(read-only): `OnePlySearch.java`, `BlueActionDecisions.java`, `BlueInputDecisions.java`,
`PerformBlueActionState.java`, `BlueActionProcessor.java`, `AiTurnService.java`, `AiThirdPhaseActionProcessor.java`,
`TerraformingService.java`, `MarsGame.java`, `Player.java`, `Deck.java`, `AiCardActionHelper.java`,
`NeuralPolicy.java`, `SearchConfigLivenessTest.java`, `TreeFlagLivenessTest.java`, `ChoiceAgreement.java`,
`PhaseGap.java`, `ml/gen_corpus.py`, `ml/treatment_cell.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`,
`ml/train_value.py`, `C:/ares/pack/cycle8` manifest/candidate/label files, `C:/ares/bundles/zero_world/RUN.json`,
`C:/ares/bundles/champion_nosell_l5/RUN.json`, `C:/ares/bundles/zero_world_treat`, and the round-10/11 logs.
No code, plan, ledger, cell, generation or training was started. C: has **187.7 GiB** free; `.mvn/settings.xml` exists;
`zero_world_treat` is byte-identical (`2f4deb816e136062...`); `C:/ares/tmp/coplan13` and
`C:/ares/bundles/zero_world_bluepairs` do not exist yet.

**VERDICT: SIGNED WITH CHANGES.** The direct blue second-action pair scorer is a genuinely new search variant, not the
cost-closed line tree (L780) or the null policy-continuation playout (L601), and the core engine path exists: synchronous
`applyOn` for `PERFORM_BLUE_ACTION`, public `BlueActionDecisions.available`, symmetric `valueAt` in the same milli-logit
units as `score()`, and the draw mark. **But the plan as written has engine-parity bugs (copy-player, milestone refresh,
terminal second action), a liveness counter that can count raw-score changes the policy STOP gate silently discards, a
draw fallback that is a directional selection bias against drawing blue cards, an impossible `otherMenus=0` requirement in
a two-seat self-play game, incomplete constructor/test/startup changes, preflight commands that omit
`--opponent-bundle` (so they are not the cell setup), a champion-anchor command that `league_run.py` refuses or whose
reverse leg drops the flag, and a 5 000-row arithmetic/record error in the blue candidate distribution.** Fix the
changes below before implementing.

---

## A. Engine feasibility and correctness

### A1. What is verified about `applyOn`, `available`, inputs and state

- `OnePlySearch.applyOn` lines 2755-2764: `PERFORM_BLUE_ACTION` resolves inputs with
  `actionHelper.getActionInputParamsForSmart(copy, me, candidate).getInputParams()`, falls back to
  `blueInputDecisions.fill(copy, me, candidate, this::innerChoice)`, then calls
  `aiTurnService.performBlueAction(copy, me, id, input)`. `innerChoice` calls only `neuralPolicy.choose` (lines 3807-3811),
  not `search()`/`choose()`; there is no recursive search or double counting. The fallback catches only
  `RuntimeException` around the helper, exactly as the deployed single-ply path does.
- `AiTurnService.performBlueAction` (lines 517-526) validates then `makeSyncTurn` -> `BlueActionProcessor.processTurn`
  (lines 48-75). It is synchronous on the copy. `BlueActionProcessor` does not change `stateType` or `currentPhase`; it
  updates `activatedBlueCards`, `activatedBlueCardsTwice` and `blueActionExtraActivationsLeft` after the card's processor
  runs (lines 60-65). Blue action card processors do **not** call state transitions or use randomness; they can terraform,
  and `TerraformingService` can call `game.setStateType(StateType.GAME_END, ...)` when oxygen/temperature/planet maxima
  are reached (lines 108, 166). So the plan's after-first check (`!gameEndCondition`, same `StateType.PERFORM_BLUE_ACTION`,
  same `currentPhase`) is right for the normal case and rejects a first action that ends the game. **After the second
  action there is no such parity check or terminal handling (see A2).**
- `BlueActionDecisions.available(MarsGame, Player)` exists (public, lines 57-81), is an instance method, and its
  dependencies (`ObservationBuilder`, `CardService`, `BlueInputDecisions`) have no dependency on `OnePlySearch`; injecting
  it into `OnePlySearch` creates no Spring cycle. Its checks (played active cards, activated once/twice, extra activation,
  power-infrastructure heat, `BlueInputDecisions.canActivate`) match the activation rules in `BlueActionProcessor` and the
  menu builder. The diagonal `b == a` rule is therefore correct: the card reappears after the first activation only when
  `blueActionExtraActivationsLeft > 0`, the card is not in `activatedBlueCardsTwice`, and it is not power infrastructure
  without heat. `available` returns `List<Card>`, so the implementation must compare `Card.getId() == secondId` (not object
  identity) and should compute the after-first available set once outside the `b` loop.
- `topPairSlots` (lines 3716-3738) already excludes `stopId` and non-finite scores, is insertion-sorted, and fills unused
  slots with `-1`. The blue block must not copy the BUILD_CARD block's `options.size() > 2` precondition (line 2460),
  because the plan explicitly wants the one-non-STOP-card diagonal extra-activation case; the plan says this correctly.
- Score units and perspective **do match** (the concern is checked, not assumed):
  - `score()` (line 2931) calls `valueAt(copy, me, observation)` and returns `Math.round(mine * 1000f)` (line 2936).
  - `valueAt` (lines 3608-3614) returns `symmetricScore(observation, observationBuilder.buildPublic(copy, other))` when
    `symmetric=true`; `symmetricScore` (lines 1286-1295) is `(V(me) - opponentWeight * V(opponent)) / 2` aggregated over
    the ensemble. `scoreBatch` uses the same symmetric formula and scales by `Math.round(value * 1000f)` (lines 2727-2731).
  - The deployed `zero_world` flags set `symmetric=true`; `phasePlayout=true` makes `batchable(PERFORM_BLUE_ACTION)` false
    (`!phasePlayout` in lines 2663-2667), so the deployed single-ply path is the non-batch path and the plan's
    `Math.round(v * 1000f)` pair score is the same unit and perspective. `scorePair` uses the same formula (line 3792).
  - **One unit trap remains:** `Math.round(Float.NaN * 1000f)` is `0`, not an error/NaN. The plan must check
    `Float.isFinite(v)` *before* rounding; otherwise a non-finite pair value can raise a negative single score to 0. The
    plan says non-finite discards, but the exact ordering must be in the implementation and test.

### A2. Blocking parity bugs in the pair application

1. **Use the copy's `Player`, not the live game's `me`.** The plan writes `applyOn(copy, me, firstId, ...)` and
   `BlueActionDecisions.available(copy, me)`, where `me` is the outer player unless reassigned. `MarsGame`'s copy
   constructor deep-copies players and decks (`MarsGame` lines 115-133; `Player` lines 97-164), and `applyOn` passes the
   supplied `Player` to `validateBlueAction`, `makeSyncTurn` and `performBlueAction`. Passing the live player to a copy can
   validate/check the wrong state or mutate the live player's next-turn/state. Use
   `Player me1 = copy.getPlayerByUuid(player.getUuid())` for the after-first copy and
   `Player me2 = secondCopy.getPlayerByUuid(player.getUuid())` for every fresh second copy; use `me1` for
   `available(afterFirst, me1)` and for the after-first valuation/milestone refresh. Never mutate `game` or its players.
2. **Milestone refresh is missing from the pair path.** Single-ply `score()` calls
   `copy.refreshMilestonesForValuation(marsContext(copy, me))` after `applyOn` and before the terminal check/observation
   (line 2851). `scorePair`/the proposed blue pair path call `valueAt` directly, so a blue action or second action that
   completes a milestone is mispriced relative to the single-ply scores it is compared against. Call
   `refreshMilestonesForValuation(marsContext(copy, me1))` after the first action (so the second action sees the same
   milestone effects as a single-ply afterstate) and again on `secondCopy` before scoring/terminal check.
3. **Terminal second action is scored with `valueAt` instead of the exact terminal margin.** `score()` checks
   `copy.gameEndCondition()` after refreshing milestones and returns the exact `winPointsService` margin (lines
   2852-2863; equivalently `terminalValue`, lines 1800-1807). The plan only checks `!copy.gameEndCondition()` after the
   **first** action, then calls `valueAt(secondCopy, ...)` unconditionally. A second blue action that reaches a planet
   maximum (or calls `TerraformingService.setStateType(GAME_END)`) will get a V(observation) score while single-ply scores
   for the same ending action use the terminal margin, and `stateType`/`currentPhase` may have changed. Either:
   - score `secondCopy.gameEndCondition()` with `Math.round(terminalValue(secondCopy, me2) * 1000f)` (after the milestone
     refresh), mirroring `score()` exactly; or
   - explicitly reject terminal second actions as `(a,b)` illegal (leave single score), as an announced narrower variant.
   Also check `applyOn`'s boolean return, require `secondCopy.getStateType() == StateType.PERFORM_BLUE_ACTION` unless
   terminal, and catch `RuntimeException` around both copy applications (fail fallback).
4. **`changed` must measure the actual returned action through the policy STOP gate, not raw `bestCard`.** In `rankThis`
   mode, if the policy chooses STOP (`options.get(policy).id() == STOP`), `search()` returns `policy` immediately unless
   `mustBuild`, `stopMargin`, or the free-removal gate fires (lines 2503-2562). In the deployed `zero_world` flags,
   `mustBuild=false`, `stopMargin` is 0, and `junkGate=MULLIGAN` does not cover `PERFORM_BLUE_ACTION` (`gatesMenu`, lines
   3554-3556), so **a blue menu on which the policy says STOP always returns STOP regardless of pair scores**. The
   existing BUILD_CARD `pairsChanged` compares `bestNonStopIndex` before/after (lines 2464-2471), not the final return
   value; copying that definition could report `changed>0` while play is unchanged. Define and implement `changed` as
   "the candidate ID actually returned by `search()` differs from what the same menu would return from the single-ply
   scores through the same `rankThis` policy gate" (capture the pre-pair final choice, or compare after the final gate).
   STOP is never changed; a pair update on a policy-STOP menu must not increment `changed`. Add a test for this.
   `[BLUE-PAIRS-PROBE]` must use the same real-return definition; as proposed it appears to duplicate `[BLUE-PAIRS]`
   ("comparing the pair winner with the single-ply winner") — either give it a distinct pre-registered observable or drop
   the redundant flag, and make sure the required probe line still prints (with zeros) when `bluePairsProbe=true`.
5. **`applyOn` and the pair block must not see the live deck.** See section B; independently of the draw handling, reset
   `MarsGame.resetDealMark()` immediately before every pair attempt and read `MarsGame.dealMark()` after the first and
   second applications; never rely on a mark reset earlier in the menu.

### A3. Startup checks and constructor mechanics

Verified: early dead checks currently live before the `search=off` early return (lines 625-749; the early return is lines
797-866), and `pairs`/`pairsTop` are the model to follow. The proposed checks are the right set for the deployed config:
`bluePairs` refuses `search!=oneply`, missing seat gate, `PERFORM_BLUE_ACTION` absent from `types`, `rank=false`,
`fullTypes` containing blue, `tree`/`playout`/`playoutExtra` containing blue, applicable `horizon`, `shuffle=true`,
`policyChoice` containing blue, and auxiliary flags without `bluePairs`; `bluePairsTop` 2..4 and integer. Missing /
needed:

- **Invalid seat gate is a silent no-op.** A non-empty `ares.agent.search.seat=NOT_A_DIFFICULTY` satisfies the proposed
  "non-empty" check but `treatedSeat` compares `player.getDifficulty().name()` (lines 3542-3551), so the block never
  fires. Require `search.seat` to parse as a `PlayerDifficulty` (and document which difficulty the one-seat cell uses),
  or re-use the exact existing seat validation; add a refusal test.
- **Parse everything the checks read before the early return.** `playoutTypes`, `horizonTypes`, `treeTypes`, and several
  flags are assigned only after the early return (lines 867-899); `fullTypes`/`policyChoiceTypes`/`shuffle` are parsed
  before it. Hoist early copies of `playout`, `horizonTypes`, `tree`, `fullTypes`, `policyChoice`, `shuffle`, `rank`, and
  parse `bluePairs*` early; check the `mode != oneply` branch explicitly. Initialize the new final fields in the OFF
  branch too so default-OFF is truly bit-identical and compiles.
- **Draw/determinization configuration must be checked.** `drawSensitive` single-ply handling exists only when
  `ares.agent.search.determinize=true` (lines 2388-2429; static `DETERMINIZE_AFTERSTATE`, lines 523-524). With
  `determinize=false`, single-ply scores use the real deck while the proposed draw fallback discards drawing pairs, which
  is not a like-for-like configuration. Require `determinize=true` for `bluePairs` (the deployed config has it) or make
  the pair path match the non-determinized single-ply path. Also document/guard the `batch=true` path: `scoreBatch` is
  disabled in `zero_world` only because `phasePlayout=true` (lines 2663-2667); if `batch=true, phasePlayout=false` is
  allowed, verify its milli-unit/rounding and determinization behavior or refuse `batch=true` with `bluePairs`.
- **All constructor callers must change, not only `SearchConfigLivenessTest`.** `new OnePlySearch(...)` occurs in four
  places besides the class itself: `SearchConfigLivenessTest.make` (line 73), `TreeFlagLivenessTest.make` (line 88),
  `ChoiceAgreement.make` (line 170), and `PhaseGap.make` (line 242). All four need the new `BlueActionDecisions` parameter
  and an `@Autowired`/field where absent (none of the latter three currently inject `BlueActionDecisions` as an
  `OnePlySearch` dependency; Spring's own constructor injection is fine). Compilation is blocked otherwise.
- **Tests and TOUCHED.** Add `bluePairs`, `bluePairsTop`, `bluePairsProbe` *and every property the new refusal tests set*
  to `TOUCHED`; the existing list does not include `shuffle`, `fullTypes`, `horizon`, `horizonTypes`, `determinize`, or
  `batch`. `withProps` only restores listed properties, so unlisted test properties leak between tests. Also note
  `TREAT_POLICY`/`TREAT_SEAT` are `static final` read at class load (lines 438-445), so a test that sets `treatPolicy` or
  `search.seat` via `withProps` after class load does not change runtime `treatedSeat` behavior; startup-refusal tests are
  fine, but functional treated-seat tests must use a pure helper or a separate JVM, not assume the static gate changed.
  The BFU (`bluePairs=false` default) test should check no print/behavior change.
- **The planned tests are too thin for pair semantics.** Add unit/functional tests for: `topPairSlots` excluding STOP and
  non-finite, fewer than K candidates, diagonal allowed only when the first card remains in `available` (extra activation),
  ordered pairs both directions, max-only score update, STOP score untouched, `Math.round(NaN)` guard, `changed` actual
  returned choice vs policy-STOP, copy-player isolation (original game/deck/player unchanged), milestone/terminal parity
  with single-ply `score()`, and draw/determinization path. The 20-game preflight is a liveness proof, not a substitute
  for these correctness tests.

---

## B. Draw safety and the fallback bias

`MarsGame.resetDealMark()`/`dealMark()` do exist (lines 235-243); `dealMark` is a thread-local incremented in
`MarsGame.dealCards` (lines 245-248), which is reached by `CardService.dealCards` (lines 448-455) for every blue drawing
processor in `processors/action` (17 processors, including AiCentral/MaglevTrains via the `CardService`-typed
`deckService`), and by TerraformingService draws. Blue action processors contain no random calls of their own. Thus the
mark is a valid detector for deck draws, and resetting per pair is the right safety primitive.

However, the proposed rule ("if either application draws, discard that pair and fall back to the single score") is **not**
just draw-safety; it is a directional selection bias:

- Single-ply blue candidates on a draw are re-scored by `score(..., determinize=true)` across determinized decks
  (lines 2388-2427; `zero_world` has `determinize=true`, `determinizeSamples=1`). A non-drawing pair is scored on the
  after-two-actions state with `valueAt`; a pair with any draw is thrown away entirely, so a first action that draws can
  never receive a pair upgrade. Since pair scores only raise the first candidate, drawing first actions are systematically
  left at the single-ply score while non-drawing competitors can be raised. That can change play against drawing blue
  engines for reasons unrelated to the pair mechanism.
- **Preferred fix:** on `dealMark() > 0`, re-run the whole `(a,b)` evaluation from a fresh `new MarsGame(game)` copy
  with `Determinizer.shuffle(copy, me1.getUuid(), seed)` before applying first, then derive `available` and apply second on
  that determinized after-first copy (so hidden cards never reach the score, and legality after a drawing first action is
  also consistent). This costs only draw-sensitive pairs; non-draw pairs keep the fast path. This matches the single-ply
  determinized draw path and preserves the `determinize=true` requirement.
- **If the plan intentionally keeps the no-determinizer discard** (it says "single un-determinized two-apply V
  afterstate" in the NULL definition), it must (a) state explicitly in §5/§7 that every pair involving a drawing blue
  action is excluded and that the treatment has this declared bias, (b) require `determinize=true` at startup, and
  (c) report `drawFallbacks` in both counters so the frequency is visible. Do not claim it "avoids a mismatch with the
  single-ply draw-sensitive determinization path" without that qualification; it does avoid peeking, but it changes
  which first actions can be upgraded.

Also: reset the mark immediately before every `(a,b)` attempt (including when the after-first copy is reused), check after
first and second, and ensure `dealMark` cannot be polluted by earlier single-ply probes. Note `available`/`canActivate` do
not draw, so the reset can surround only the two `applyOn` calls; if a first action draws and throws, the catch must still
leave the pair discarded/fallback cleanly.

---

## C. Top slots, diagonal, extra activation, STOP and counters

- `topPairSlots` + the plan's fixed top array, both directions, max-only update, STOP untouched and diagonal only when
  `available(afterFirst, me1)` still contains `firstId` are semantically sound. Ensure the first action is applied once per
  first slot and the fresh `new MarsGame(afterFirst)` is made per second slot (no mutation of `afterFirst` by the second
  application); make `me1`/`me2` the copy players (A2).
- **Counter contradiction — `otherMenus=0` is impossible as defined.** Plan line 160 says "`otherMenus` counts menus seen on
  the non-treated seat and must be 0 in the one-seat cell." In the 20-game preflight and the 2-seat treatment cell, both
  AGENT and AGENT_V2 seats play blue menus (cycle8 has both seats; the game is self-play). If `otherMenus` counts blue
  menus on the non-treated seat it will be >0 in every cell, making the required `otherMenus=0` fail forever; if it counts
  pair-block entries on the non-treated seat it is almost tautologically 0 because the guard already requires
  `treatedSeat`. Define separate, unambiguous counters: `treatedMenus` (blue menus on treated seat, >0), ideally
  `otherBlueMenus` (blue menus seen on the non-treated seat, >0 in self-play, proving both seats active), and
  `otherPairMenus`/`otherCalls` (pair work/entries on the non-treated seat, **must be 0**). Update §5.1, §6, §7, §9 and
  the preflight/cell checks accordingly. Do not require other-seat blue menus to be zero.
- `changed`: see A2(4) — actual returned choice through the policy STOP gate, not raw `bestCard`; stop menus cannot change
  play and must not inflate `changed`. Preflight `changed>0` and cell `changed>0` are then real liveness.
- `pairMenus` should mean treated menus where at least one legal pair was scored; `calls` should count pair evaluations
  attempted (define before/after legality); `legalPairs` count those passing state/phase/available/terminal checks; keep
  `drawFallbacks` and `failFallbacks` separate and printed. `[BLUE-PAIRS]` must print when `bluePairs=true` even if zero
  values occur after the first decision; `[BLUE-PAIRS-PROBE]` must print unconditionally when `bluePairsProbe=true`
  (missing line = VOID per plan). The probe currently duplicates `[BLUE-PAIRS]`; define a distinct observable or remove
  the redundant flag before coding.
- The plan's `bluePairsTop=2` default leaves the deployed `pairs=true`/`pairsTop=2` BUILD_CARD behavior untouched; the new
  startup checks should not accidentally reject deployed zero_world flags (verified: `playout=MULLIGAN`, `phasePlayout=true`,
  `junkGate=MULLIGAN`, no tree/playoutExtra/fullTypes/policyChoice/horizon/shuffle/rank false). `PERFORM_BLUE_ACTION` is in
  the 13 types; `determinize=true`; `batch` default false; good.

---

## D. Cost, preflight commands, treatment cell and anchors

### D1. Preflight commands (Stage 2)

- The plan's baseline and treated `ml/gen_corpus.py` commands use `--matchups AGENT:AGENT_V2:1 --bundle zero_world` but
  omit `--opponent-bundle C:/ares/bundles/zero_world`. This does not crash (`gen_corpus` only synthesizes `models2` /
  `valueModel2` when opponent-bundle/opponent-code is given), but it does **not** reproduce the round-11 logs or the
  treatment-cell setup: without `--opponent-bundle`, `NeuralPolicy` has `strongModels=0` and the AGENT_V2 seat falls back
  to `models`; in the treated run `ares.agent.models` is the `_treat` path, so both seats' policy falls back to `_treat`
  (`[POLICY] ... strong=0`), and there is no `[CONFIG] ares.agent.models2` / `valueModel2` line. The round-11
  `blue_base.log`/`blue_treat.log` that the plan cites show `models2=.../zero_world/models/policy`, `valueModel2=...`,
  `phase2`/`mulligan2` and `[POLICY] ... strong=14` because `--opponent-bundle` was supplied. Add
  `--opponent-bundle C:/ares/bundles/zero_world` to **both** preflight commands (so seat B is the explicit AGENT_V2
  zero_world set and seat A is the treated path only in the treated run), and add the corresponding expected `[CONFIG]`
  `models2`/`valueModel2` and `[POLICY] strong=...` checks. Then `treatPolicy` matches `models` (seat A) and not
  `models2` (seat B), exactly as in the cell.
- Keep same seed 31000, 4 threads, cap 8, and the 2.5x / 180s rule. The 20-game preflight is tiny (two ~<50 MB raw dirs,
  deleted after); baseline/treated timing is measured fresh, so quote the fresh baseline as well as the L777 prior.
- Clarify the retry/no-op rule: §6 says retry seed 31001 **only** when pair-opportunity menus are 0, but then says
  "changed=0 across both seeds" records NO-OP. State one unambiguous rule: run seed 31000; if `pairMenus==0`/no
  opportunity, VOID and retry once with 31001; if `pairMenus>0`, `calls>0` but **actual** `changed==0`, either (preferred)
  also retry once with 31001 and then record NO-OP if still zero, or record NO-OP immediately; do not refer to "both
  seeds" without running both. Also require the probe line's semantics as above.

### D2. Treatment cell (Stage 3)

- The `ml/treatment_cell.py --bundle zero_world --name bluepairs --games 2000 --seed 31101 ... --flag bluePairs=true
  --flag bluePairsTop=2` command is structurally supported: `ensure_copy` checks byte-identical models (verified hash
  `2f4deb81...`), RUN recipes stay identical so `league_run`'s config comparison passes, `extra` carries
  `treatPolicy` + both flags to both directions, and the swap guard prints both directions. `--games 2000` per direction
  = 4 000 pooled, ~26 min at concurrency 12 (pairs_top3 log 753 s/direction). Keep no `--gate-off` on this cell.
- Update its required log check `otherMenus=0` to the corrected counters (`otherPairMenus/otherCalls=0`; if
  `otherBlueMenus` exists expect >0), and require the actual-return `changed>0`, not the raw bestCard change. Ensure the
  fresh `C:/ares/tmp/coplan13/bluepairs_cell` output is not a stale directory. The PASS/NULL/band thresholds (52.0 /
  CI low >50.0; NULL <51.5; band repeat seed 31102, combined 8k) are consistent with rounds 9-11; fine.

### D3. Anchors (Stage 4, only after PASS)

- **NETWORK anchor command is supported but incomplete in recording.** `ml/bundle_vs_network.py` accepts `--set`,
  `--seed 18101`, `--games 4000`; the flags from `zero_world/RUN.json` set `ares.agent.models=.../zero_world/models/policy`,
  so `--set ares.agent.search.treatPolicy=C:/ares/bundles/zero_world/models/policy` matches and gates the single AGENT
  seat. Confirm the as-is arm of L762 used seed 18101 (L762 lists seeds 18101/18102/18103 across its three arms). However,
  `bundle_vs_network.py` captures JVM stdout and prints only RESULT/CRASH and net counts (lines 79-97); it does not save
  `[CONFIG]`/`[BLUE-PAIRS]` lines to a log. If the anchor is to verify liveness, capture stdout or print/save the
  `[BLUE-PAIRS]` lines in the anchor record; otherwise state the anchor is strength-only and the cell supplies liveness.
- **Champion anchor command fails as written.** Two concrete defects in
  `ml/league_run.py --axis bundle --pairs zero_world_bluepairs:champion_nosell_l5 --swap ...`:
  1. `run_cell` loads inherited non-model flags from member A's `RUN.json` and **refuses** when A and B disagree on any
     non-model key (lines 318-338). `zero_world_bluepairs`'s RUN flags adding `bluePairs`, `bluePairsTop`, `treatPolicy`
     do not exist in `champion_nosell_l5/RUN.json` (which has the zero_world search flags minus those keys), so the forward
     cell exits with `the two bundles disagree about the SEARCH CONFIG` before a game runs.
  2. In the reverse direction (`a=champion_nosell_l5, b=zero_world_bluepairs`), `run_cell` reads deployment flags from
     member A = champion's RUN, which has no `bluePairs`/`bluePairsTop`/`treatPolicy`; the reverse leg therefore **drops
     the treatment** even if the forward leg were made to run. `league_run.main` has no `--extra`/`--flag` CLI option
     (lines 469-498), and the plan's `--members ...` is elided. The copy `zero_world_bluepairs` alone cannot fix the
     reverse leg.
  Fix before this anchor is ever launched: either (a) create an anchor-only byte-identical copy of `champion_nosell_l5`
  whose RUN.json carries the **identical** non-model treatment keys as `zero_world_bluepairs`
  (`bluePairs=true`, `bluePairsTop=2`, `treatPolicy=C:/ares/bundles/zero_world_bluepairs/models/policy`; model paths stay
  per-seat via `league_run`), pass explicit `--members
  zero_world_bluepairs=C:/ares/bundles/zero_world_bluepairs/models,champion_nosell_l5_anchor=.../models`, and keep the
  declared global `--gate-off` as L765 required (both directions' treatment is then present and the path gate treats only
  the candidate seat; do not edit the original champion bundle); or (b) add a declared `--flag KEY=VALUE`/extra option to
  `league_run` (a separate small instrument change requiring its own tests) so both swap directions receive the flags via
  `run_cell(..., extra=...)`. In either case state in the record that `--gate-off` is global for the diagnostic anchor as
  in L765 and is never used on the treatment cell.
- **Anchor size/time inconsistency:** §2/§9 table says "4k/direction champion anchor (~26 min)" while §7 says "2 000
  games/direction swap" (pooled 4 000) vs the L765 baseline of 4 000/direction (8 000 pooled; 43.24 % [42.16, 44.33]).
  Pick one design and make all sections agree: 2 000/direction is ~25 min per direction (~50 min total? note
  pairs_top3: 2 000 games per cell direction took 753 s, so 2 000/direction for a swap = two 2 000-game cells ~25 min
  total; 4 000/direction = two 4 000-game cells ~50 min), and compare to the 4k/direction baseline with the SE/noise
  caveat, or run 4 000/direction to match L765 exactly and budget ~50 min (plus NETWORK ~40 min and confirm ~26 min,
  >4:00 soft-overrun budget; state the overrun explicitly). Do not leave both numbers in the plan.
- **Stage 4a pre-screen**: the RULE ZERO hand-over is named and the per-type critic idea is concrete enough as a next
  direction, but if it is reached, pre-register the exact arms before launch (train rows per arm, generalist vs
  specialist vs wider capacity control's training set/parameters, game-disjoint split seed/fraction, same held-out menu
  rows, max99 train-only, epochs/seed, 200-resample game-clustered CI, two halves, M_perm/permuted-label control
  construction). Stage 4b recurrence pilot is named with prior/GO bars and separate corpus decision; good. Neither needs
  owner sign-off now.

---

## E. Plan-level, record accuracy and owner constraints

- **Owner constraints are respected**: only `zero_world` self-play and fixed NETWORK/`champion_nosell_l5` rulers; no
  champion/NETWORK games or models as teacher/corpus; no hand-written card rules (legality from engine
  `applyOn`/`BlueActionDecisions.available`, value from existing learned V); no external corpora; no `main`/served-player
  edit; no model/bundle deletion; no D: writes; C: 187.7 GiB free and expected logs <10 MB. Zero generation/training/pack
  in the primary; preflight raw dirs deleted; only anchor copy ~54 MB on C: if PASS. Good.
- **Data verification correction (record error):** verified against
  `C:/ares/pack/cycle8/PERFORM_BLUE_ACTION.cand.npz` and labels: 288 000 rows, 852 151 candidate rows, mean 2.9589
  candidates/menu (max 15), kept 271 793 (94.37 %); non-stop count distribution is 0: 81 278 (28.22 %), 1: 65 321
  (22.68 %), 2: 48 756 (16.93 %), 3: 35 043 (12.17 %), 4: 24 051 (8.35 %), **5+: 33 551 (11.65 %)** — the plan's
  `28 551 (9.91 %)` is wrong and its listed buckets sum to only 283 000; the correct buckets sum to 288 000. The claims
  >=2 49.10 % (141 401 rows), >=3 32.17 % (92 645 rows), chosen STOP 28.22 %, extra activation nonzero 30.43 % (col 715)
  are correct; kept rows with >=2 non-stop are 134 338 (49.43 %) if quoted for the kept pool. The 8-rows/game cap
  statement is correctly a lower bound on actual blue menus. Quote the corrected 5+ count in the plan/ledger.
- **No-silent-no-op table additions:** add the copy-player rule, milestone refresh, terminal second action / finite guard /
  applyOn boolean, actual-return `changed` through policy STOP, corrected `otherMenus`/`otherPairMenus`/`otherBlueMenus`,
  per-pair dealMark reset/draw path, `determinize=true` (and batch handling), invalid-seat validation, all four constructor
  call sites, all new test properties in `TOUCHED`, static `TREAT_POLICY` test caveat, `--opponent-bundle` preflight
  commands, champion-anchor config/extra fix, and corrected 5+ data count. The plan's "default OFF bit-identical" and
  "no --gate-off on treatment cell" rules are right; ensure the new fields have defaults in the OFF branch and the
  champion anchor's gate-off is declared ruler-side/global exactly as L765.

---

## The one number

**33 551** — the actual number of recorded `PERFORM_BLUE_ACTION` rows with **5+ non-stop candidates** (11.65 %), not the
plan's 28 551 / 9.91 %; the plan's six buckets otherwise sum to 283 000 instead of 288 000. (The liveness proof needs
**actual returned choice** changes, not raw `bestCard` changes; a raw-score `changed>0` on a policy-STOP menu is 0 play
effect.)

---

## What I sign, and what I refuse

**SIGNED:**

- the direct blue second-action pair scorer as a new, bounded search-mechanism treatment on existing `zero_world`/V, not
  the cost-closed line tree and not the null policy-continuation playout;
- the verified engine path: synchronous `applyOn`/`performBlueAction`, public `BlueActionDecisions.available` with no
  injection cycle, input resolution matching single-ply, and symmetric `valueAt` in the same milli-logit units as
  `score()`/`scoreBatch` (`valueAt` -> `symmetricScore`, multiplied by 1000); the plan's `Math.round(v*1000f)` unit choice
  is correct **provided** non-finite values are checked before rounding;
- the blue-menu opportunity data (except the 5+ arithmetic typo corrected above), top-K non-STOP finite selection, diagonal
  extra-activation rule, ordered directions, max-only update and STOP-untouched rule;
- `MarsGame.resetDealMark()/dealMark()` as the draw detector and per-pair reset mechanics (with the fairness change in B);
- the 20-game same-seed preflight cost gate (<=2.5x baseline, 180s hard timeout, one-seat counters, 0 failed), the
  generalized `treatment_cell.py --bundle zero_world` 4k pooled swap cell with pre-registered PASS/NULL/band, the fresh-seed
  confirm and fixed-ruler anchors, and the Stage 4a/4b RULE ZERO hand-over with owner constraints intact.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (9):**

1. **Engine parity in the pair path:** explicitly use `me1 = copy.getPlayerByUuid(player.getUuid())` and
   `me2 = secondCopy.getPlayerByUuid(player.getUuid())` (and `available(afterFirst, me1)`), never the live `me`; call
   `refreshMilestonesForValuation(marsContext(...))` after first and after second mirroring `score()`; handle
   `secondCopy.gameEndCondition()` with the exact terminal margin (or explicitly discard terminal second actions), check
   `applyOn` boolean/state/phase/try-catch, and check `Float.isFinite(v)` **before** `Math.round(v*1000f)` (NaN rounds
   to 0).
2. **`changed` must be the actual returned action:** compare the final returned candidate through the `rankThis` policy
   STOP gate against the single-ply return; policy-STOP menus cannot be counted as changed (deployed zero_world has no
   mustBuild/stopMargin/blue junk gate). Apply the same definition to `[BLUE-PAIRS-PROBE]`; give the probe a distinct
   observable or drop the duplicate flag, and print probe lines unconditionally when enabled. Add the policy-STOP test.
3. **Draw-path fairness:** either re-run drawing pairs on a fresh copy shuffled with `Determinizer.shuffle(copy, uuid,
   seed)` before the first action (including second legality) matching single-ply determinization, or explicitly declare
   the directional bias (card-drawing actions never upgraded), require `determinize=true` at startup, and report
   `drawFallbacks`; reset `resetDealMark()` immediately before every pair attempt and check after first/second. Document
   the `batch=true` behavior or refuse it with `bluePairs`.
4. **Counter semantics:** fix the impossible `otherMenus=0` requirement by distinguishing treated blue menus (>0),
   other-seat blue menus (expected >0 in self-play), and other-seat pair work/`otherPairMenus`/`otherCalls` (must be 0);
   update §5.1/§6/§7/§9 and the required log checks. Define `pairMenus`, `calls`, `legalPairs`, `drawFallbacks`,
   `failFallbacks` unambiguously.
5. **Startup/test/constructor completeness:** update all four `new OnePlySearch` call sites (`SearchConfigLivenessTest`,
   `TreeFlagLivenessTest`, `ChoiceAgreement`, `PhaseGap`) and inject `BlueActionDecisions` where needed; parse/read every
   checked property before the `search=off` early return and initialize new final fields in the OFF branch; validate
   non-empty `search.seat` as a real `PlayerDifficulty`; add `determinize`/batch decision checks; add all test-touched
   properties (`shuffle`, `fullTypes`, `horizon`, `horizonTypes`, `determinize`, `batch`, etc.) to `TOUCHED`; add pure/
   functional tests for copy-player isolation, top/diagonal/STOP/finite, actual `changed`, milestone/terminal parity,
   draw path, and the static `TREAT_POLICY` caveat.
6. **Preflight setup and retry rule:** add `--opponent-bundle C:/ares/bundles/zero_world` to both baseline and treated
   `gen_corpus.py` commands and update expected `[CONFIG]`/`[POLICY]` checks (`models2`, `valueModel2`, `strong=14`), so
   the preflight matches the treatment cell; make the seed-31001 retry/NO-OP rule for `changed=0` unambiguous and require
   actual-return `changed>0` plus the corrected other-seat counter checks; keep the 2.5x/180s cost closure and delete the
   preflight raw dirs.
7. **Champion anchor command and anchor accounting:** make the champion anchor executable under `league_run.py`'s
   config-equality and inherited-flags-from-A rules (align both anchor copies' non-model RUN flags with the treatment keys
   and pass explicit `--members`, or add a declared extra/flag option to `league_run` and pass it in both swap directions;
   never edit the original champion or zero_world bundles); reconcile the §2/§9 "4k/direction (~26 min)" with §7's
   "2 000 games/direction" and the 4k/direction L765 baseline/time budget (state the SE/noise caveat if 2k/direction);
   capture/save anchor logs for liveness checks; keep declared global `--gate-off` only for this ruler-side anchor.
8. **Record correction:** change the blue candidate 5+ bucket to **33 551 (11.65 %)** (counts sum to 288 000); keep the
   verified >=2 (49.10 %), >=3 (32.17 %), chosen STOP (28.22 %), kept 271 793 (94.37 %), candidate mean/max and extra
   activation 30.43 % statements. Update the no-silent-no-op table with all items above.
9. **Stage 4a if reached:** pre-register the exact per-type critic arms (specialist vs generalist vs wider capacity
   control training rows/params, same game-disjoint split seed/fraction, same held-out menu rows, max99 train-only,
   epochs/seed, clustered CI/halves, M_perm/permuted-label control) before launching it; the named Stage 4a/4b hand-over
   otherwise satisfies RULE ZERO.
