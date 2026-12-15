# Review 40 - 15/12, round 9: the co-planner's plan (`docs/COPLAN_round9.md`)

Adversarial critic (METHOD 27/28), round 9. Read in full: `docs/COPLAN_round9.md`; `docs/LEDGER.md` L165, L175, L582-585,
L592, L602, L761-771 (owner's L769 and the round-8 closures); my review 39; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and the
code/artefacts the plan cites (read-only): `OnePlySearch.java`, `AgentDecisionService.java`, `HandCardDecisions.java`,
`DecisionType.java`, `CorporationDecisions.java`, plus the engine pieces (`MarsGame`, `StateTransitionService`,
`PickCorporationsState`, `PickCorporationProcessor`, `AiPickCorporationTurn`, `AiDiscardCardsTurn`, `AiTurnService`,
`DiscardCardsProcessor`, `DecisionLogs`), `ObservationBuilder.java`, `ml/treatment_cell.py`, `ml/treatment_check.py`,
`ml/cell_design.py`, `ml/league_run.py`, `ml/history_probe.py`, `ml/disk_audit.py`, `ml/gen_corpus.py`,
`ml/train_value.py`, `ml/pack_and_prune.py`, the `zero_world` RUN/models, and the `cycle8` manifest/candidate counts. No
code, plan, ledger, cell or generation was started. C: has 186.1 GiB free; `ml/sequence_probe.py` does not exist;
`ml/treatment_cell.py` exists but is champion-hardcoded.

**VERDICT: SIGNED WITH CHANGES.** The owner's constraint (L769: self-play only, no champion data/peeking, champion only a
fixed ruler) is respected, Stage 0 is right, the stage order (cheap player-side search leaves first, self-play corpus next,
new sequence pilot last) is defensible under RULE ZERO, and the gates/bars are mostly pre-registered. **But the primary
Stage 1a mechanism is factually wrong and its proposed playout starts from an invalid afterstate**, and Stage 1b's
"1-round playout" from a corporation pick plays **zero rounds** under the existing `roundScore` stop rule. Stage 2 is
feasible but has a volume confound; Stage 3 has a disk-cost error (`megabytes-per-game` is not a cap) and an
offline-window vs online-state mismatch with an understated GRU cost. Fix the changes below before implementing.

---

## A. Stage 1a: the flag exists, but the mechanism described is false and the round playout is not a valid continuation

**The plan's premise is wrong at the line it relies on.** The plan says (lines 34-37, 159-163) that `DRAFT_CARDS` is
"taking a revealed card into the hand" and that `applyOn` adds the chosen card. In the engine:

- `AgentDecisionService.discard()` (lines 1078-1087) builds `DecisionType.DRAFT_CARDS` only for a
  `DiscardCardsTurn` with `isOnlyFromSelectedCards() == true` (a phase-5 draft / draw-and-keep): it picks the cards the
  engine will **discard** from the revealed set. `DraftCardsTurnProcessor` already added all revealed cards to the hand
  and then queued `DiscardCardsTurn(player, draftedCards, cardsToSee - cardsToTake, true, true, ...)`; the draft
  decision's candidates are the cards to **remove**, not cards to take.
- `applyOn` (OnePlySearch lines 2492-2568) handles `DRAFT_CARDS` through `isGiveUpCard` (lines 2872-2875), which removes
  the card from the hand at lines 2538-2551 and returns. **The later `if (type == DRAFT_CARDS) me.getHand().addCard(id)`
  branch at lines 2561-2567 is unreachable for DRAFT_CARDS** (it is dead code left from L585). So the claimed effect is
  backwards; the afterstate is `hand - chosen card`, not `hand + chosen card`.

**Worse, that afterstate is not the engine's state after the choice, so `roundScore` from it is invalid.** A
`DiscardCardsTurn` still sits on the player with its original `size` and original `cards` pool, while `applyOn` silently
removed one card from the hand. `roundScore` (lines 2909-2949) calls `playRound` → `processSimulation`; the pending
`DISCARD_CARDS` turn is processed again by `AiDiscardCardsTurn` (lines 51-63) / `AgentDecisionService.discard`, which
chooses `turn.getSize()` cards from the original pool, and `AiTurnService.discardCards` (lines 407-435) enforces
`expectedTurn.getSize() == cards.size()` and `hand.containsAll(cards)`. The continuation either throws (candidate was
chosen again but has already been removed → `roundScore` returns NaN, candidate failed) or discards one card too many
relative to the true game transition; for a multi-discard draft (`size` > 1) it is wrong by one discard on every
candidate. A round playout from this afterstate is measuring a broken state, not a policy continuation. This blocks
Stage 1a as written.

What would make a `DRAFT_CARDS` playout valid: the afterstate must carry the **remaining discard turn** (reduce its
size, remove the chosen card from `turn.cards`, and account for the already-chosen cards of the multi-step loop), or
avoid per-step playout for `DRAFT_CARDS` and play out only after the full discard set is resolved; `applyOn` alone
cannot express that because it receives one card id and no `chosen`/remaining-turn context. An alternative is to drop
Stage 1a (or replace it with a valid menu such as `SELL_CARDS_LAST_ROUND`/`DISCARD_CARDS`, which are also give-up-card
menus with the same hand-blind question, or test `DRAFT_CARDS` via a completed-draft afterstate) rather than run the
broken one. If the co-planner keeps DRAFT playout, add a test that the afterstate after one draft discard, when
simulated through the engine, removes exactly the remaining cards and never throws; the 20-game preflight must report
zero failed/NaN draft candidates and the policy actually playing the remainder of the draft.

**Smaller Stage 1a points:**

- `playoutExtra` itself is real and live: `playoutExtraTypes` read at line 724, printed in `[SEARCH] playout ... (extra
  ...)` (lines 898-901), applied in `score()` only when `playoutExtraTypes.contains(type) && treatedSeat(me)` (line 2666);
  `zero_world`'s `search.types` includes `DRAFT_CARDS`. The additive seat gate is right; `treatPolicy` targets the seat
  whose policy path is the `_treat` copy. The new `[PLAYOUT-EXTRA]`/`playoutProbe` counters are sensible in principle,
  but the probe must score the plain afterstate and the playout on **separate fresh copies** (the playout mutates its
  copy on k == 0) and must compare the same score scale; a preflight that counts changed choices on a broken afterstate
  would prove only that broken scores differ.
- The proposed refusal list for `playoutExtra` should enumerate every type with no `applyOn` branch: `PICK_CORPORATION`,
  `BUILD_PAYMENT`, `BUILD_INPUT`, `BLUE_INPUT` (and `AFTERSTATE` is not a menu). It must also refuse a `playoutExtra` type
  that is **not in `search.types`** (today it would never reach `score()`), and `playoutProbe=true` with no `playoutExtra`
  or with `search=off` (the constructor's early return at lines 648-711 would silently ignore both new properties — put
  the new dead-flag checks before that return, or parse them on the off path).
- Cost: `roundScore` plays until the next phase pick with the policy driving both seats; on a `DRAFT_CARDS` menu with
  mean 4.0 candidates (measured on `cycle8`: 288 000 rows, counts 2-16, mean 4.04), the 2× preflight guard is the right
  instrument, but the "~1 h cell" assumes the guard passes; if it exceeds 2×, Stage 1a is VOID/time-boxed rather than a
  truncated cell.

**`treatment_cell.py` is champion-hardcoded, as the plan says, and needs exact generalization.** Current
`treatment_cell.py` imports `current_champion`, computes global `CHAMPION`/`TREAT` at import time, has no `--bundle`,
calls `ensure_copy()` with no arguments, registers only `"treat"`/`"champion"` in `league_run.BUNDLE_MEMBERS`, and reads
`treat-vs-champion.json` / `champion-vs-treat.json`. Generalizing to `--bundle C:/ares/bundles/zero_world` requires:
parameterize `CHAMPION`/`TREAT` and `ensure_copy(bundle, treat)`; check `--bundle/RUN.json` exists; verify every source
file under `models/` is byte-identical in `_treat/models` (existing `_same_tree` does this; also fail on an existing
`_treat` whose files differ); copy `RUN.json` to `<TREAT>/RUN.json` and `<TREAT>/models/RUN.json` as today; register the
opponent basename and `treat` in `BUNDLE_MEMBERS`; have `run_cell` write `treat-vs-<name>.json` and `<name>-vs-treat.json`
and read those filenames for `bundle_accept.swapped`; and include `treatment=True` in the design. `cell_design.validate`
accepts `kind="flag"` with `candidate != opponent`, `treatment=True`, `opponent_behaviour="none"` and the one-seat
`treatPolicy` flag (it only enforces the symmetric-self-pair rule when candidate == opponent). Note that
`league_run.run_cell` **skips both gates** when `design["treatment"]` is true (`league_run.py` lines 300-311), so the
`_same_tree` byte check is the gate proof, not a passing brick gate; state that in the plan rather than "the gate will
pass". `make_bundle`/`league_run.bundle_value` fall back to the copied `value_1..3` under `<TREAT>/models` even though
`RUN.json`'s model flags still name zero_world paths (the declared paths are filtered to paths under `TREAT/models`), so
the copy wiring is workable.

---

## B. Stage 1b: `chooseCorporation` facts, the "one round" error, counts, seeds, and dead flags

**What exists.** `chooseCorporation` (OnePlySearch lines 1993-2040) scores each `CorporationChoice` by a raw
`logit(observationBuilder.build(copy, me))` after `pickCorporationProcessor.processTurn(CorporationChoiceTurn)` and
`settleQueuedDiscards(copy, me)` (lines 2013-2019); no `valueAt`, no symmetric opponent view, no determinization, no
playout. The plan's description of the current leaf is accurate. `roundScore(copy, me, seed, rounds)` already exists
(lines 2909-2949) and `playRound` exists (3226-3241), as do `settleQueuedDiscards` (1799-1825) and
`CorporationChoiceTurn`; the flag is implementable with existing helpers.

**Two factual/design errors block the stated mechanism:**

1. **`corpPlayoutRounds=1` from a corporation pick plays zero rounds.** The game starts in `StateType.PICK_CORPORATIONS`
   with `turns == 0`; `MarsGame.setStateType` increments `turns` only when entering `PICK_PHASE` (MarsGame lines
   283-285). `playRound` stops when `game.getStateType() == PICK_PHASE && game.getTurns() > startTurns`
   (OnePlySearch lines 3226-3234). From the corporation-pick copy (still `PICK_CORPORATIONS`, turns = 0), the first
   `playRound` call runs the setup/transition to the **first** `PICK_PHASE` (turns becomes 1) and returns `leafValue`
   there — no phase has been played. Only `rounds == 2` plays one actual round (first call reaches PICK_PHASE round 1;
   second call plays round 1 to PICK_PHASE round 2). The plan's default `corpPlayoutRounds=1` and its prose "one round of
   policy continuation ending at the next phase pick" are therefore wrong; either default to 2 for a true one-round
   playout (roughly double the cost) or explicitly define the leaf as "after setup/opponent corporation choice at the
   first phase pick" and rename the metric. Its preflight must print the round reached / that a round was played, not
   merely that choices changed.
2. **The candidate count is not 2-4.** `cycle8` `PICK_CORPORATION` has 72 000 decisions but 443 138 candidate rows:
   mean **6.15** candidates, max **40** (counts: 2: 36 582; 3: 17 310; 4: 1 459; 11: 8 532; 12: 1 910; 20: 226; 31: 4 484;
   32: 996; 40: 501). `CorporationDecisions.options()` expands corporation × legal on-built input
   (`CorporationDecisions` lines 80-94, 123-163), so an offered Austellar/Modpro/NebuLabs/etc. can be 10-40 candidates.
   A round playout per candidate is therefore potentially much more expensive than "2-4 V calls" and the "3-5 % of game
   time" estimate is speculative. Measure whole-game wall time / throughput in the preflight (not only average
   ms/decision, which can hide a 40-candidate opening), and set the gate off the measured total; also the baseline
   "always compute the old logit for the count" doubles the candidate applications on every corporation menu — compute
   it on a separate copy or before the playout and cache it, not after `roundScore` has mutated the copy (`roundScore`
   reuses and mutates the passed copy on k == 0, line 2929).

**Seed and dead-flag corrections.** The plan says a seed derived from `(game, player, candidate)` "same pattern as
`nextSeed`". `nextSeed`/`decisionSeed` (lines 995-1011) derive **one seed per decision** from the whole `Decision`
(type, observation, all candidate ids), deliberately shared by all candidates so every candidate is judged in the same
determinized world (the common-random-numbers rule; comments lines 2891-2894). Deriving different playout/determinization
seeds per corporation candidate would add candidate-dependent noise; use one decision seed for the menu (pass the
`corporationDecisions.decision(...)` or equivalent) plus the common playout scope. The dead-flag list is incomplete:
besides `PICK_CORPORATION` not in `search.types`, `tree=PICK_CORPORATION` and `playoutExtra`/`playout` overlap:
- put the new parsing/validation **before** the `mode != "oneply"` early return (lines 648-711), or refuse
  `corpPlayout`/`corpPlayoutRounds` when `ares.agent.search` is off; today the constructor returns before reading them;
- refuse `corpPlayoutRounds` set while `corpPlayout=false` (dead option), invalid/non-integer/out-of-range values (accept
  only 1/2 as planned), `tree=PICK_CORPORATION` even without `corpPlayout` (`chooseCorporation` never calls `search()`,
  so tree is already a silent no-op on this menu today), and both `playout` and `playoutExtra` containing
  `PICK_CORPORATION` (the plan's "unless corpPlayout is the named path" is contradictory with its own refusal of the
  overlap — refuse always; `corpPlayout` is the named path, not `playoutExtra`);
- `treatedSeat(player)` works for `chooseCorporation` because `policyOf(player)` selects `models`/`models2` by
  difficulty (lines 462-469, 3297-3303), so the one-seat gate and tests are feasible; add a startup check or preflight
  that a non-empty `treatPolicy` actually matches one loaded policy path (otherwise the flag is a silent no-op for both
  seats), and remember `PREFER_CORPORATION >= 0` returns before the flag (not in zero_world's flags).
The proposed tests (off identical, on changes fixture, one-seat, dead combos, deterministic) are the right kind; add a
test for a `PICK_CORPORATION` state at turns 0 proving which round the leaf is read at, and for a 31-40 candidate menu
not timing out/falling back silently. Add `[SEARCH] corp playout rounds=N` and include it in the `[SEARCH] ...` line as
planned.

---

## C. Stage 2: search-off self-play is feasible; the big interpretation problem is the volume confound

**Feasibility confirmed.** `gen_corpus.build_command` appends `--set` properties **after** the bundle's inherited flags
(lines 44-70; opponent-bundle model flags are appended later at 146-158 but do not set `ares.agent.search`), so
`--set ares.agent.search=off` overrides zero_world's `ares.agent.search=oneply` (last `-D` wins; the plan's preflight
correctly requires `[SEARCH] OFF`). In `OnePlySearch` the off path clears all critics and returns (lines 648-712), while
`NeuralPolicy` independently loads the 14 policy heads from `ares.agent.models`/`models2` (NeuralPolicy lines 31-63,
65-78); `zero_world/models/policy` really has 14 heads (`SELL_CARDS` included; `expected_heads` for sell=false is 13 and
14 passes). `AgentDecisionService.choose` falls through `onePlySearch.choose` (returns -1 without critic) to
`neuralPolicy.choose` (lines 1590-1599); both seats are pure policy. `DecisionLogs` still writes observations (1282,
`bb5a...`), labels/margins and game/seat/step; both seats share the same policy, so no mixed-seat teacher problem.
`gen_corpus`'s recipe records `set` (`"set": sorted(args.set)`, lines 424-436) and `foreign_output` uses it, so the
search-off override is provenance-recorded. The preflight's `[SEARCH] OFF`, `[POLICY] models=14`, rows>0 and no
`[SEARCH] one-ply` checks are right; also check the preflight's `[CONFIG]` `ares.agent.search=off`/models paths and that
both seats play policy (no `one-ply` line).

**One-brick bundle/gate.** `zero_policy1` with `value_1 = v_policy1` (`data policy18`), `value_2`/`value_3` from
zero_world (`cycle8`, `world_c8` strings in their `train_metrics`) has three distinct corpus strings; `v_policy1` with
18 000 games passes the per-slot volume bar (0.9 × champion 20 000 = 18 000); the policy chain is 9 and lineage cycle 9
is the right declaration; all three value dirs have `train_metrics.json`. Two corrections:
- The plan says the gate requires "own-rows R2 >= 0.6057"; with `--common-pack` passed and lineage mode, the absolute R2
  failure is suppressed (`comparable.py:367-371`) and the distribution rows are demoted (`comparable.py:550-564`); what
  remains is the own-rows sanity `val_r2 > 0` (lines 568-577), the mask/volume/corpus/chain shape rows. Record R2/AUC,
  but do not promise a 0.6057 gate bar that the code does not enforce for a lineage bundle on a common pack.
  (A `comparable.py` standalone call with `--lineage-cycle 9 --common-pack C:/ares/pack/served_net1282` is fine; the
  league cell with `--members` as written is the authoritative gate.)

**The volume confound is the substantive critique.** The member being replaced (`zero_world` value_1 = `v_c7`) was
trained on **36 000 games** (`cycle7`); `v_policy1` is trained on **18 000 games** (`policy18`). The gate's per-slot bar
is 18 000 because it uses the champion's 20 000-game baseline when no port is declared, so the bundle passes, but the
one-brick cell simultaneously changes **corpus kind and halves the slot's game volume** relative to the member it
replaces. A NULL at 18 000 therefore cannot cleanly separate "search-off distribution is worse" from "half the games
of the replaced member"; a PASS is still strong (it wins with less volume). Either generate 36 000 policy-only games
(same volume as `v_c7`, ~6-7 h instead of 3-3.5 h) or pre-register the null as **weak/confounded by volume**, not "one
clean null closes the search-off variant for this lineage". The plan currently says the opposite.

**L165/METHOD 17 is quoted fairly but is an old-line result.** L165 measured the old-line 29.65 % (search-generated
corpus) vs 45.8 % (search-free policy-play corpus at equal seed count), with determinization/afterstate/coverage/
calibration ruled out, and closed that corpus type on the old line; the zero lineage's corpora (cycles 2-9/worlds) were
all search-on, so testing it on this lineage is a new application, not a re-open of the old null. It is also honest to
state that the policy-only player is the raw policy measured at **15.8 % vs NETWORK** (L762), a much weaker state
distribution than zero_world's search-on 58.6 %; the plan says this caveat. The experiment is self-play only (zero_world
on both seats, no champion data or external opponent) and meets the owner's L769 frame. The plan's retention rule
(keep `policy18` if a brick is built on it; delete as EXPERIMENT on NULL after archiving) is right.

---

## D. Stage 3: `max_rows=0` is supported; `megabytes-per-game` is not a cap; the GRU cost/state claim is wrong

**Generation feasibility.** `max-rows-per-game-type 0` really is uncapped: `DecisionLogs.setMaxRowsPerGameType` clamps
at 0 and `sampled(list, max)` returns the full list when `max <= 0` (`DecisionLogs.java:92-113, 482-485`); the
`gen_corpus` recipe records `max_rows_per_game_type: 0`. The preflight requirement that rows/game exceed cycle8's 78.5
is the right lift check (verified `cycle8`: 2 825 738 / 36 000 = 78.49 rows/game). Cycle8's kept rows have no duplicate
`(game, seat, step)` (2 619 207 kept, 2 619 207 unique), so the sequence-probe uniqueness assertion is plausible on
uncapped rows too (validate at run time).

**Disk/`megabytes-per-game` error.** `megabytes-per-game` is **not enforced anywhere in the generator**. A repository
search finds it only in `gen_corpus.py`'s `check_space` estimate (`lines 206-221, 311`) and the recipe; the Java runner
receives `--min-free-gb` and `--max-rows-per-game-type`, not a per-game MB cap. The plan's line "Raw is capped only by
`--megabytes-per-game` and disk" (line 339) is false: `--megabytes-per-game 5.0` only makes `check_space` demand
`games * 5 MiB + 25 GiB floor*2 + 2 GiB` (4 000 games ≈ 71.5 GiB free needed; 18 000 games ≈ 142 GiB needed), not a
20/90 GiB ceiling. The estimates are internally inconsistent with the 5.0 value (4 000 × 5 MiB = 19.5 GiB, not 10-15; 
18 000 × 5 MiB = 87.9 GiB, not 40-50). With C: at 186 GiB the check passes today, but actual uncapped rows/game must be
measured in the 20-game preflight (print rows/game and **bytes/game**, and project both raw and pack sizes; stop if the
projection exceeds free minus the 25 GiB floor). Full build may stop on the runner's min-free floor if actual bytes/game
is higher than assumed; do not promise 40-50 GiB raw without the measurement. The plan's pack `--space-ratio 0.4` and
`pack_and_prune` command are valid (`pack_and_prune.py` exists, deletes raw only after verified manifest).

**`sequence_probe.py` design is broadly sound; tighten these points.**
- The trajectories must use only **previous** kept snapshots (steps strictly < current), per `(game, seat)`, with the
  current snapshot separately in the snapshot branch; state explicitly that the current row is excluded from the K
  window, and add a test that no window uses a later/equal step or another game. Since the split is by game, keeping a
  whole game's rows on one side is correct and avoids leakage; the final-margin label is from the same game, which is
  legal past information at row t. `history_probe.py`'s split/bootstrap/AUC/R2 helpers can be reused.
- Masking/zero-padding: define whether a missing predecessor is zero vector or a learned pad plus a length/mask input;
  a zero observation is not an impossible state (initial observations are sparse), so length/mask is cleaner; do not
  confuse padding with historical zeros. Mperm shuffling whole windows across games preserves history marginal/capacity;
  shuffle **within each split** (or across all rows without target involvement) and state it. `M0_cap` must match total
  parameter count and print exact counts; the GO bars (R2/AUC vs M0 and M0_cap, CI low > 0 both, both halves, Mperm ≤
  +0.002 both) are acceptable and consistent with L771's history pilot.
- Memory/runtime: 300 000 rows × K=16 × 1014 f16 is ~9.7 GiB (float32 ~19.5 GiB) if materialised; the plan's
  "≈400k offsets" does not specify storage. Specify batched window gathering from packed observations/host RAM or a
  capped sample so the 3070 Ti pilot does not swap; 20-40 min is plausible with batched sequences, but the
  implementation/run cost is ~1.5-2 h as the plan prices.

**The offline architecture and Java cost claim do not match.**
- The pilot `M_seq` is a **K=16-window GRU** over previous snapshots plus a snapshot branch; the deployment paragraph
  (lines 374-385) says "one matrix-vector step per V call ... ~0.4M MACs vs ~0.8M for the MLP, +30-50 % per V call" and
  "carry a hidden state per (game, seat) ... updated at each decision; afterstate candidate evaluation runs one GRU
  step from the current hidden state". Those are different models: a stateful online GRU carries the whole game's
  history (unbounded length), while the pilot trains a fixed previous-K window; a deployed windowed GRU must run K (16)
  GRU steps per V call. Count the MACs: one 1014→128 GRU step is ~3×(1014×128 + 128×128) ≈ 0.44M weights/MACs per step;
  16 steps ≈ 7.0M MACs, plus a snapshot branch (a 512×256 MLP is ~0.65M MACs; even a smaller branch is extra), i.e.
  ~7-10× the MLP (~0.65M MACs at 1014 inputs; the "0.8M" figure is the 1282-input weight count, not the 1014-input MAC
  count), not +30-50 %. Only the stateful one-step design is near the claimed cost; the plan must choose one and make
  the pilot train/evaluate exactly that:
  - if fixed-window deployment: train/evaluate fixed-window as written, cost K steps per V call, and the 1.5× guard
    will likely reject it; do not claim 0.4M MACs;
  - if stateful deployment: train the stateful recurrence from game start with the same update/timing (including
    whether the current decision observation is folded into the hidden before candidate scoring and how the afterstate
    observation is fed), because a K-window-trained GRU transferred to unbounded stateful updates is a model/layout
    mismatch. Also specify hidden-state copying/updating in `MarsGame`/`Player` copies, rollouts/determinization, and
    the fact that afterstate candidate V is an afterstate observation, not the next decision snapshot the pilot trains
    on (the old afterstate-distribution issue, L226; test/logit match on fixed trajectories as planned).
- The full-build "18k uncapped corpus ~40-50 GiB raw peak / 15-20 GiB pack" must be recomputed from the measured
  bytes/game (see above); C: 186 GiB may or may not fit with the 25 GiB floor. The hard guard `ms/decision <= 1.5×`
  should be measured as total wall time/game in the 20-game preflight plus a microbenchmark, not only average
  ms/decision (a recurrent path that is rare early is still paid every V call in search). Layout staying 2026-12a is
  right; no layout bump.

---

## E. Stage 4, owner constraints, costs, ordering, and the no-silent-no-op table

- **Owner constraints and ruler.** All Stage 1-3 data/opponents are `zero_world`/self-play; no champion data, no
  champion-as-opponent corpus, no external opponents; champion/NETWORK appear only as fixed rulers for post-PASS readings,
  which matches L769. The plan does not add hand-written phase/choice rules to the deployed player; `playoutExtra` and
  `corpPlayout` are search-leaf flags on the existing carrier, not a hand-written policy. Deferring the ruler is
  defensible with the stated rationale (it cannot raise 58.6; the cheap player-side tests come first), and Stage 4 names
  Stage 4a (ruler: sequential stopping, alpha-spending, calibration) and Stage 4b (self-play distribution variant,
  zero_world vs past selves) as next attempts; RULE ZERO is satisfied. Make Stage 4a vs 4b's trigger/priority explicit
  (only one next plan; e.g., 4a if the next campaign is multi-arm, 4b only after its own pilot/falsifier), and note
  `zero_world2`/`zero_cycle4` are zero-lineage past selves (self-play allowed; `zero_cycle4`'s training pack was
  deleted in L756, but its frozen bundle exists if used as an opponent).
- **Cost/one-cell rule.** Stage 1a cell (~1 h) is optimistic and mechanism-blocked; Stage 1b ~2-2.5 h is plausible only
  after the `rounds=2`/candidate-count/cost corrections and measured preflight; Stage 2 ~3-3.5 h (plus the 36k volume
  option if chosen) and Stage 3 ~2.5-3 h are sequential, one cell at a time, and fit after Stage 1; the plan's "today
  Stage 1 ~3-4 h" holds only if 1a is valid; `53 MiB` `_treat` copy is ~54 MiB (zero_world bundle 54.4 MiB). The
  preflight 20-game generations are generation, not cells; do not overlap them with cells. No new disk for Stage 1,
  C: 186 GiB free.
- **No-silent-no-op table additions:** (i) `playoutExtra`/`playoutProbe` checks must run before the `search=off` early
  return and include `playoutExtra` not in `search.types`, all no-`applyOn` types (`PICK_CORPORATION`, `BUILD_PAYMENT`,
  `BUILD_INPUT`, `BLUE_INPUT`), and probe failure on any NaN/fallback candidate; (ii) `corpPlayout` checks before the
  early return, `corpPlayoutRounds` without `corpPlayout`, `tree=PICK_CORPORATION` (with or without flag), `playout`/
  `playoutExtra` containing `PICK_CORPORATION`, non-matching `treatPolicy`, and preflight reporting which round the
  leaf is read at; (iii) `stage 2`: preflight must check recipe `set` contains `ares.agent.search=off` and config/log
  models paths, not only `[SEARCH] OFF`; (iv) Stage 3: `max_rows=0` row check **and** bytes/game/disk projection,
  explicit current-row exclusion/history test, window memory chunking; (v) Stage 1a: a test that the simulated draft
  continuation obeys `DiscardCardsTurn` size/hand invariants and removes the true remaining cards.
- **Commands/property names:** `ares.agent.search.playoutExtra`, `ares.agent.search.playoutProbe` (new), and
  `ares.agent.search.corpPlayout`, `.corpPlayoutRounds` (new) are correctly named relative to existing
  `ares.agent.search.*` properties; `ares.agent.search.treatPolicy` and `.seat` exist; `--max-rows-per-game-type 0` is
  supported; `gen_corpus --set` is recorded. `treatment_cell.py` has no `--bundle` today (must be added as planned);
  `sequence_probe.py` does not exist; `player`/`policyOf`/`treatedSeat` work for `chooseCorporation`; the
  `corpPlayout` examples' `--flag`/`--games`/`--seed`/`--out` flags exist once generalized.

---

## The one number

**0 rounds** — from `PICK_CORPORATIONS` (`turns=0`), `roundScore(..., rounds=1)` stops at the first `PICK_PHASE`
(`turns=1`) after setup/opponent corporation choice, having played no phase; the plan's default `corpPlayoutRounds=1`
is not a one-round playout. The other blocking number is that `DRAFT_CARDS` is the **discard** menu from the revealed
draft (`applyOn` removes the card; the add-card branch is unreachable), so Stage 1a's round playout starts from an
inconsistent pending `DiscardCardsTurn` state.

---

## What I sign, and what I refuse

**SIGNED:**

- the owner-constraint read (L769: self-play only, no champion data/peeking, champion fixed ruler), the Stage 0
  read-only preflight, and the stage order (cheap search-leaf tests, then search-off self-play corpus, then the sequence
  pilot; ruler deferred with a named hand-over);
- Stage 1a's *question* (a one-seat leaf treatment on the hand-blind draft menu) and the general one-seat treatment
  pattern, **subject to fixing the broken DRAFT_CARDS afterstate/playout**;
- Stage 1b's *question* and the existing-helper feasibility (raw logit → round playout on PICK_CORPORATION), subject to
  the `rounds=2`/seed/cost/dead-flag corrections;
- Stage 2's search-off self-play corpus design (preflight, pack/train/one-brick gate/cell, retention) with the volume
  caveat corrected; L165 is quoted fairly but is old-line evidence, not a measured zero-lineage deficit;
- Stage 3's sequence pilot concept (uncapped trajectories, K-window vs snapshot and parameter-matched controls, game
  split, clustered bars) and the hard Java cost guard, subject to aligning the pilot architecture with the deployment
  model and measuring disk/bytes/game honestly;
- Stage 4's stop rules, named next attempts, and no-gate-off/no-single-seed-accept discipline.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (10):**

1. **Stage 1a cannot run as written.** Correct or replace the DRAFT_CARDS mechanism: `applyOn` removes a card via
   `isGiveUpCard` (the add-card branch is unreachable), and a round playout starts with the pending `DiscardCardsTurn`
   still expecting the original size/pool, so `AgentDecisionService.discard`/`AiTurnService.discardCards` either throws
   (NaN) or discards an extra card. Either implement the true remaining-draft-turn afterstate (decrement size, remove
   the chosen card from the turn pool, account for the multi-step `chosen` queue) with an engine-invariant test, or drop
   Stage 1a/replace the menu. Make `playoutProbe` use fresh copies for plain vs playout and count failed/NaN candidates;
   fix the `playoutExtra` refusal list (`PICK_CORPORATION`, `BUILD_PAYMENT`, `BUILD_INPUT`, `BLUE_INPUT`; type not in
   `search.types`; `playoutProbe` with `search=off`) before the constructor's early return.
2. **Generalize `treatment_cell.py` explicitly for `--bundle`:** remove the import-time champion globals, parameterize
   `ensure_copy`/`TREAT`/`BUNDLE_MEMBERS`/output filenames, verify byte-identical `_same_tree` copy, write both
   `RUN.json` copies, and state that `treatment=True` bypasses the league gate (the byte check is the proof).
3. **Stage 1b:** make the round count truthful — default `corpPlayoutRounds=2` for one played round (or rename rounds=1
   as a setup leaf); compute the baseline logit on a fresh copy before `roundScore` mutates its copy; use one shared
   decision seed for all corporation candidates (common random numbers), not a per-candidate seed; acknowledge mean 6.15
   / max 40 candidates (not 2-4) and gate on measured total game time; add all dead-flag checks before the `search=off`
   early return (`corpPlayoutRounds` without `corpPlayout`, `tree=PICK_CORPORATION`, `playout`/`playoutExtra`
   PICK_CORPORATION overlap, `PICK_CORPORATION` not in types, non-matching `treatPolicy`), and preflight prints the
   actual round reached.
4. **Stage 2 volume confound:** replacing `v_c7` (36 000 games) with `v_policy1` (18 000) halves the slot's volume while
   changing corpus kind; either generate 36 000 search-off games or pre-register a NULL as weak/confounded by volume
   rather than "one clean null closes the variant". Correct the gate claim: with a common pack in lineage mode the
   absolute own-rows R2 ≥ 0.6057 is not enforced (own-rows sanity > 0, mask/volume/corpus/chain are); record R2/AUC.
   Keep the search-off preflight checks (`[SEARCH] OFF`, `[POLICY] models=14`, recipe `set`, both seats policy).
5. **Stage 3 disk:** `megabytes-per-game` is not a cap (only `check_space`/recipe); the plan's "raw capped by
   megabytes-per-game" is false and the 10-15 / 40-50 GiB estimates contradict 5 MiB/game (19.5 / 87.9 GiB upper
   bounds plus 50 GiB floor). Measure rows/game and bytes/game in the 20-game preflight and project raw+pack against
   C: minus the 25 GiB floor; fix the full 18k estimate before committing.
6. **Sequence-probe specification:** train/evaluate exactly the deployed sequence architecture; define history as
   strictly previous kept snapshots (exclude current), add mask/length rather than ambiguous zero padding, shuffle
   Mperm within splits, specify window memory/chunking, and test no future/other-game leakage and duplicate `(game,seat,
   step)` handling. The GO bars and controls are otherwise sound.
7. **GRU alignment/cost:** a K=16-window GRU per V call is ~16×0.44M ≈ 7M MACs plus the snapshot branch (≈10× the
   0.65M MLP), not 0.4M vs 0.8M/+30-50 %; only a stateful online GRU is one step, but then the pilot's K-window
   training and deployment's unbounded hidden state/afterstate update are mismatched. Choose one design, train the same
   update rule including current-decision/afterstate timing, specify copy/determinization state plumbing, and measure
   total wall time/game against the 1.5× guard (not only average ms/decision).
8. **Dead-flag/no-op table:** add the Stage 1a/1b checks above (constructors before `search=off` return; `tree=
   PICK_CORPORATION`; `playout`/`playoutExtra` overlap; `corpPlayoutRounds` alone; invalid rounds; `playoutExtra` types
   not in `search.types`; `playoutProbe` failure counts; Stage 2 recipe/config check; Stage 3 max_rows/bytes/game and
   history-exclusion tests).
9. **Minor/cost corrections:** `_treat` is ~54.4 MiB (zero_world bundle size), not 53 MiB; note existing
   `treatment_cell.py` lacks `--bundle` and `sequence_probe.py` is new; make Stage 4a/4b priority/trigger explicit;
   state `zero_cycle4`/`zero_world2` are self-play past selves (allowed; `zero_cycle4` pack was deleted, bundle exists if
   used); keep no champion data/opponent and no hand-written rules.
10. **No closure without a clean test:** Stage 1a NULL is only informative if the draft continuation is valid and the
    probe shows changed choices; Stage 1b NULL only with changed>0/fallbacks=0 and a real round played; Stage 2 NULL
    only with the volume confound stated; Stage 3 NO-GO falsifies the sequence-of-snapshots encoder on this data, not
    every recurrence/action-token architecture (the plan's hand-over wording is otherwise right).
