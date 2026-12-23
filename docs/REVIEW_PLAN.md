# GRAND REVIEW PLAN (owner mandate, 2026-12-23)

Owner diagnosis: the agent spent hundreds of rows re-testing the same decision abstraction with flags, bricks and
statistical screens instead of challenging the abstraction itself. The phase/sequence example (a card in an
opponent-triggered phase can change affordability/legality of a later phase in the same round; the best plan can
abandon the phase the agent chose) shows a hole no amount of win-rate screening would find: the agent was optimizing
inside the wrong model of the game's decisions.

This plan is binding until replaced. Prompts (automation auto-continuation, watchdog, daily self-audit) must point
here and must force family rotation and model audits instead of launching another micro-lever.

## 0. Non-negotiable anti-loop rules

1. **Audit the decision model before tuning it.** Every lever must name the decision/model gap it changes; if the
   game has an action/timing/information/joint-decision feature the agent model does not represent, the review
   backlog takes priority over any flag/brick experiment.
2. **Family rotation.** Tag every experiment with a `FAMILY:` (`rules-model`, `phase-sequence`, `card-effects`,
   `information`, `opponent-model`, `observation`, `value-objective`, `policy-learning`, `search-architecture`,
   `evaluation`, `engineering`, `brick-refresh`, ...). Never run two consecutive experiments in the same family
   unless the first produced a live positive intermediate and the second tests a distinct mechanism hypothesis.
   After two nulls in one family, close the family until a named new causal mechanism exists (not a seed/scale/flag).
3. **No reopening by parameter.** A closed line can only reopen with a written `reopen_mechanism`: a specific new
   causal mechanism with file:line mechanics and a decision-level intermediate that differs from the closed design.
   "More games", "another seed", "new weights", "different threshold" are not reopen mechanisms.
4. **Cheap screens must test a mechanism, not just a score.** For every candidate: state what decision/intermediate
   changes live (dose), what theory predicts, and what observation kills it. Pack R2/AUC/calibration is diagnostic,
   never play evidence; a win-rate pilot without a mechanism intermediate is only a screen.
5. **At least one multi-day structural bet per week.** Do not spend a full week only on sub-1pp pilots and brick
   tweaks. Portfolio must contain one rules/model/architecture/learning-objective bet worked in parallel with cheap
   checks. Engineering is a first-class bet only when it unlocks a named mechanism (e.g. round-sequence planner or
   deeper search after noise audit).
6. **No optional stopping / goalpost lowering.** Predeclare discovery and confirm bars; if a discovery bar misses,
   either close or run exactly one fresh independent confirm at the SAME bar with explicit disclosure (L1443/L1524
   precedent). Never tweak thresholds after seeing data.
7. **Fixed owner constraints stay fixed:** own-lineage self-play only for data/worlds/opponents; no imitating or
   using SMART/NETWORK/champion/external players as data, targets or styles (champion = ruler/diagnostic only);
   C:-only / no D: writes; no main/served edits; no model/bundle deletion; no subagents unless the owner explicitly
   asks. Everything else (methods, portfolio, docs, gates, tooling, budget allocation) is ours to redesign.
8. **Mechanism ≠ implementation (owner correction 23/12).** A null/negative result closes only the exact reduced
   treatment tested, never the mechanism abstraction. Before closing any structural mechanism, write a completeness
   audit against its core spec; if a core feature was missing/reduced/approximated, label the row
   `REDUCED-PROTOTYPE`, keep the mechanism OPEN, and implement/debug the missing features. A structural mechanism may
   be stopped only with a rigorous causal impossibility proof A/B/C (mechanism X cannot pay because of file:line rule
   + decision-level evidence) for the TRUE mechanism, not a reduced flag.
9. **Structural bet lock.** `docs/REVIEW_PLAN.md` §0a names the current locked structural bet; every turn must
   advance it until it works or an A/B/C impossibility proof exists. Audits/card fixes/test-green work are side
   tasks and cannot replace it for more than one intervening turn.

## 0a. LOCKED CURRENT STRUCTURAL BET (owner priority 23/12, reopen after L1544 misuse)

**Full sequential one-round phase playout planner** (phase-sequence mechanism, potentially ~+10 pts per owner).
Status: OPEN. L1544 `roundPlan` null tested only a REDUCED prototype (phase1 green -> one phase2 blue lookahead, no
opponent/dummy actions, no 3-5 phases, no optional-skip/action expansion through the real round); it is NOT closure
of this mechanism. Core spec checklist for completeness before any null may count as mechanism evidence:
1. Actual triggered phase set = own pick + opponent pick + dummy current phase (previous-phase illegality), executed
   ascending 1..5; every seat gets its baseline action and caller bonuses/upgrades per `StateTransitionService`.
2. Sequential actions within each triggered phase through the real engine: legal builds/cards/standard/blue actions
   expand after each action (discounts, tags, draws, income, resources), optional skip/pass/phase abandonment legal,
   multiple slots per phase, phase-2 bonus conversions (card/+6 MC) modeled.
3. Both seats act in every triggered phase; opponent continuation is a real player/policy/agent model (not frozen),
   dummy phases affect the round.
4. Full round through phase 4 income / phase 5 draft / hand limit to next `PICK_PHASE` or `GAME_END` (endgame
   cleanup path), with phase/milestone effects applied by the engine.
5. Evaluate end-of-round state with symmetric value/phase critic (and terminal margin at `GAME_END`); use paired
   worlds/common random numbers and a decision-level intermediate: action/plan changes, choreography cases (skip early
   phase for later; cross-phase affordability chain; card drawn mid-phase becomes action), paired leaf/round-outcome
   delta vs current myopic one-ply on real positions, liveness/dose counters.
6. Only after this spec is implemented and the intermediate is live/positive: default-off treatment, 200-game pilot,
   then gated 4k swapped cell, then fresh confirm. Iterate implementation until the mechanism works or an A/B/C
   impossibility proof for the TRUE mechanism is written.

## 1. Workstream A — Rules <-> decision-model audit (PRIORITY 0)

Goal: a complete, mechanically verified map of what the game actually asks the player to decide, when, with what
information and what future consequences, compared against what the learned agent represents. Deliverable: a
`gap matrix` in `docs/WHAT_IS_TRUE.md` (or a linked audit table) with columns:
ID | rule/decision feature | engine citation | agent current behavior | gap/severity | frequency | cheap diagnostic | status.

A1. **Round phase-sequence model.**
- Read the engine processors end-to-end: phase choice submission (`PickPhaseProcessor`), phase resolution order and
  triggering (`StateTransitionService`), phase bonuses/caller rules, multiple chosen phases in one round, dummy
  choices, previous-phase illegality, phase upgrades/extra activations, what happens when both players pick phases
  and when a phase is triggered for the other seat.
- Determine exactly: which phases execute, in what order, which player may act/skip in each, who gets phase bonus,
  what information is visible when. Check whether the agent's `PICK_PHASE` decision (one candidate phase, scored by
  one round playout) and in-round actions (`BUILD_CARD`, `STANDARD_ACTION`, `PERFORM_BLUE_ACTION`, ...) model this
  sequence, optional actions, and cross-phase planning.
- Owner's concrete cases to encode as test fixtures:
  1. I pick phase 2 for a great card; opponent picks 1; phase 1 executes; can/should I act in phase 1, or skip to
     preserve money for phase 2? If my phase-1 card is better, playing it and abandoning phase 2 is correct.
  2. I pick phase 1; opponent picks 2; phase 2 executes; I may skip my chosen phase 1 and play a strong phase-2
     card. The optimal choice depends on the actual cards, not the declared plan.
  3. Sequence synergy: on paper I cannot afford card A (phase 1) + card B (phase 2), but playing A first gives a
     discount/tag/production/draw that makes B affordable. The order of actions inside the round changes legality
     and value. Also test reverse (wrong order blocks the combo).
  4. Unexplored/unplanned card becomes available after an earlier-phase action (draw/discount/tag), so the round
     plan cannot be a static subset; it is a sequential decision process over phases.
- Compare with current code: `OnePlySearch.roundScore`, `playRound`, `phaseMatrixChoice`, `phasePairRoundScore`,
  `opponentPick`/`playoutOpponent`; identify which of the above cases are represented, approximated, or absent.
  Old L937/L938 phase-matrix rejection was only phase-choice max-min with single-step/old playout, not this full
  sequential optional-action model; document that distinction.

A2. **Decision-type completeness inventory.**
For every `DecisionType` (PICK_PHASE, PICK_CORPORATION, MULLIGAN, DRAFT_CARDS, DISCARD_CARDS, SELL_CARDS,
SELL_CARDS_LAST_ROUND, STANDARD_ACTION, BUILD_CARD, BUILD_PAYMENT, BUILD_INPUT, PERFORM_BLUE_ACTION, BLUE_INPUT,
UNMI_RT, COLLECT_INCOME, and engine decisions not in the enum if any):
- candidate generation vs legal moves; can the player pass/skip/postpone? multiple actions per phase? extra
  activation rules? forced vs optional; input/payment ordering; legality changes after earlier actions.
- is it searched, policed, heuristic/bypassed, or unlearned (GuaranteedActions/AgentDecisionService shortcuts)?
- mark every decision that is made by greedy heuristic without lookahead or omitted from the policy/critic heads.

A3. **Card-effect interaction audit.**
- Enumerate card effects that change other phases/decisions in the same round or future rounds: discounts,
  resource production/income timing, tags, card draw, build slots, phase upgrades, extra activations, copy effects,
  engines that pay on global changes, etc.
- For each class, check whether the observation + value/phase critics can see the relevant state (especially hand
  card identity, which is masked in value/phase critics) and whether the agent can plan A-now-enables-B-later.
- Find concrete combos where static hand summary insufficiently prices a card; produce test fixtures.

A4. **Information-set audit.**
- For each decision, list actual legal information (own hand, known deck contents, revealed/discarded cards,
  opponent public table, hidden hands/deck, dummy pool, corporation options, phase choices, milestones/awards).
- Compare with observation layouts and determinizer; find both leakage (model sees hidden info via observation)
  and blindness (model lacks information needed for the decision). Hand-identity mask is the known trade-off;
  document where it blocks sequence planning and test explicit card-identity/affordability features only with a
  named mechanism, not as a blanket unmask.

A5. **Joint/opponent decision audit.**
- Phase pick is a simultaneous/shared decision: model opponent response strategies, dummy hidden phase, and who
  benefits from calling a phase. Current opponentPick/playoutOpponent approximations need a spec.
- Check whether opponent model influences decisions beyond phase (e.g., denial, awards/milestones races, ocean
  flips, blue-action attacks).

A6. **Edge/endgame audit.**
- Game ending mid-round/phase sequence, last round, partial executed phases, scoring timing, awards/milestones,
  corporation/mulligan interactions, dummy-hand pairings, illegal-previous-phase constraints; verify engine and
  agent handle every edge case.

## 2. Workstream B — Engine/simulator correctness and rule tests

- Re-audit engine effects/ordering/costs/discounts/income/draws/end conditions against card texts and rule states;
  expand property/invariant tests; look for silent no-ops, state mutations on shared copies, order dependence.
- Keep a list of correctness fixes as default-off until powered positive evidence; no strength claim from a fix.
- Differential tests for every new planner/observation change: batch vs single, determinized vs real, copy vs
  in-place, golden observations; fail-loud dead-flag checks.

## 3. Workstream C — Observation/representation audit

- Inventory every feature block, who uses it (value trio/phase/policy/mulligan), mask/drop rules, scales,
  duplicates, leakage, and whether it supports the decision. Detect block aliasing/duplication and stale features.
- Focus question from owner's case: can value/phase evaluations represent "card A now enables/discounts card B in
  next phase" without full hand identity? Design targeted features or a sequence-aware model rather than blind
  unmasking (old unmask tests failed).

## 4. Workstream D — Search/planning architecture audit

- Re-derive from decisions what horizon is actually needed: one-ply afterstate, round-sequence planning, multi-round
  economy. Do not deepen globally; identify high-signal decisions (phase sequence, corporation/opening, endgame)
  where a small explicit search can pay.
- Prototype a **one-round phase-sequence planner**: enumerate actual triggered phase sequences (own pick x opponent
  x dummy), simulate ordered actions with card effects on copies, include optional actions and card synergies, score
  end-of-round state/value. First test on fixture cases + 20-50 real positions: does it change choices on a
  meaningful share, and does its chosen sequence beat current phasePlayout in paired evaluation?
- Keep simulation/inference throughput engineering as an enabler with a concrete target; JFR already showed
  neural ~40-42% and copies ~10%, so full 10x needs a native/vectorized rewrite (weeks), not a quick flag.

## 5. Workstream E — Learning/objective/data audit

- Revisit targets and learning signals: margin vs win-probability/outcome vs paired/listwise ranking; verify which
  decisions have learnable signal (RelabelQ K=8 showed BUILD_CARD single-step arms are noise; phase/corporation may
  differ). If no signal, change continuation/objective/architecture instead of retraining same recipe.
- Self-play data: own lineage fixed point for mirror iteration (documented); use behavior diversity only when a
  measured live distribution change exists and the new brick passes held-out per-pack static + decision-level and
  play pilots. No champion/external corpus.
- Policy learning: investigate whether full-game outcome/policy-gradient/self-play RL with variance reduction can
  move decisions that afterstate regression cannot; respect earlier PG bugs/post-mortems. Keep cheap gate first.
- Brick refresh: anchored low-LR refresh worked for phase critic (L1522-L1525); test remaining old bricks (policy,
  mulligan) with the same discipline, but do not repeat brick refresh as the only family.

## 6. Workstream F — Evaluation/statistical audit

- Standard ruler: fresh independent swapped cells; report win+drawn/2, CI, both directions, failures/seeds/flags.
- Decide each experiment's metric BEFORE running; avoid using 4k cells as discovery for <1.5pp effects; require
  decision-level intermediate (changed choices, paired arm value, rule-case fixtures, mechanism liveness).
- Track multiple comparisons/optional stopping; one fresh confirm at same bar after disclosed near-miss only;
  never "pack metric" as play evidence.
- Ledger compactness: each row must state mechanism, actual link broken, evidence, next attempt; no stats dumps
  without the causal sentence.

## 7. Workstream G — Engineering/tooling audit

- Maintain automated audits: dead/unused flags and models (fail-loud), pack integrity, disk audit, bundle equality,
  observation golden/hash checks, deterministic seeds; JFR profiling only when targeting a named bottleneck.
- Build tools needed for the review: rules->decision trace logger, round-sequence fixture harness, per-decision
  counterfactual/regret diagnostics with uncertainty, coverage reports.

## 8. Immediate ordered queue (after resolving the active 8k confirm job)

1. Finish current phase-refresh confirm, record verdict/adopt only if predeclared bar passes.
2. Freeze new flag/brick micro-experiments. Publish the Workstream A gap matrix skeleton and complete A1
   (round phase sequence) + A2 (decision-type inventory) first; encode owner's 4 cases as executable fixtures.
3. Run the one-round phase-sequence planner prototype on fixtures and 20-50 real positions; measure decision-change
   frequency, rule-case correctness, and paired round-outcome value. Decide cheap pilot vs redesign.
4. Investigate card-effect+affordability representation for the planner's critical cases (A3/A4) with explicit
   features/plan state; test whether sequence-aware evaluation changes outcomes.
5. Re-test joint phase pick properly with sequence-aware payoff and refreshed phase critic (not old max-min).
6. Launch one structural learning/objective bet from Workstream E (outcome/policy-gradient or alternative target)
   with a real decision-level intermediate, plus any anchored refresh of remaining bricks as a separate family.
7. Only if a mechanism demands it, scope P3 native/vectorized throughput with a milestone benchmark.

## 9. Prompt design (persistent operating prompt)

The auto-continuation prompt must NOT say only "pick the next action passing the launch gate". It must say:
- check heavy job; if active check log and end turn;
- if no heavy job: read AGENTS.md, docs/REVIEW_PLAN.md, docs/WHAT_IS_TRUE.md, docs/LEDGER.md and the current
  review queue; process finished jobs and record verdict;
- select the next work item from the review backlog or a new mechanism family; state its `FAMILY:` and the
  decision/model gap it tests; do NOT run a flag/brick/threshold tweak in a closed family or repeat the last
  1-2 families without a new causal mechanism; if the only available idea is a micro-tweak, advance the highest
  priority audit/backlog item instead;
- respect launch gate (7 fields, file:line mechanics, provenance, style boundary, cheap test, adversarial review)
  and fixed owner constraints; no corpus/cell without predeclared decision-level intermediate; no reopening closed
  lines via seeds/scale;
- end turn with an advanced backlog/diagnostic/ledger/code change or a gate refusal naming the missing link; never
  idle or substitute an unrelated micro-pilot;
- keep replies compact and verify/recharge reminders.


## 10. Workstream A live gap matrix (audit started L1528)

| ID | rule/decision feature (engine citation) | current agent model | gap/severity | next check |
|---|---|---|---|---|
| A1-1 | Chosen phases of both players (+dummy current hand if dummy mode, crysis dummy phases) form a SET; phases execute in ascending order 1->5; phase1 triggers if set contains1, else phase2, etc.; phase4/5 trigger for both; game-end check at transfer (`StateTransitionService.java:200-280`). | PICK_PHASE candidate = one chosen phase; `phasePlayout`/`roundScore` rolls a round with policy continuation; `phaseMatrix` only tested max-min single-step/round with old critic. | HIGH: no explicit round-sequence optimization of optional actions/skips/card synergies; owner's sequences (2 chosen + opp 1; 1 chosen + opp 2; discount card in phase1 enables phase2) are legal engine paths, not represented as planner states. | Encode A1 fixtures and trace actual round sequences/actions on current player. |
| A1-2 | Every player gets build slots in triggered phase 1/2; non-callers get normal slot (phase1 `BuildDto GREEN 0`; phase2 one BLUE_RED), callers get bonus/upgrade-specific slots/card (`StateTransitionService.java:282-330`). | One-ply action decisions compare immediate candidates vs stop; no round-level plan coupling action now to later triggered phase; V/phase critics mask hand card identity. | HIGH: in opponent-triggered phase we can/should sometimes play a better card and abandon our chosen phase, or skip to save for a later phase; card-specific affordability/synergy invisible. | Fixture engine test + planner prototype over ordered phase actions. |
| A1-3 | Phase1/2 callers get bonuses only if chosenPhase==phase and `canGetFirstPhaseBonus`/upgrade; extra phase2 card deals only to caller; phase3 extra activations set only when chosenPhase==3 (`PickPhaseProcessor.java:24-52`, `StateTransitionService.java:282-330`); actions optional (`AiFirstPhaseActionProcessor.processAgentTurn` skip path; `AiSecondPhaseActionProcessor.processAgentTurn`). | `AiFirst/SecondPhaseActionProcessor.processAgentTurn` can skip; one-ply stop baseline exists, but no explicit budget/sequence value of skip-to-later-phase. | HIGH: skip/act timing and caller-vs-noncaller bonus asymmetry not explicitly valued by a round planner. | Verify phase3/4/5 non-caller action rights in code; add fixtures. |
| A1-4 | PICK_PHASE choices hidden while state PICK_PHASE (`ObservationBuilder.PICKS_ARE_KNOWN` excludes PICK_PHASE; observation exports chosenPhase only when known); both players submit choices; `PickPhaseProcessor` clears round results and sets bonuses. | Opponent phase pick simulated via `opponentPick` (default uniform) / policy; phaseMatrix used max-min over opponent legal phases; no strategic simultaneous response model with sequence payoff. | HIGH for phase choice quality: must evaluate matrix payoff over full sequential round, not single-step. | Build proper joint phase pick matrix using sequence-aware planner + refreshed phase critic. |
| A1-5 | Dummy hand contributes `game.getCurrentDummyHand()` to pickedPhases; dummy updates at start of round (`StateTransitionService.java:200-235`). | Observation includes dummy previous/pool summary; rollout opponent/dummy pick approximated. | MEDIUM-HIGH: dummy-triggered phases create extra sequence branches; needs coverage in planner. | Add dummy branch fixtures. |
| A2-partial | `AiFirst/SecondPhaseActionProcessor` skips when agent declines; search types cover 13 menus; `UNMI_RT`/`COLLECT_INCOME` are policy/heuristic bypasses (old L927); `AiPickPhaseTurn` supports 2/3/4/5 candidates. | `AgentDecisionService` bypasses/GuaranteedActions; policy/phase/value heads; search one-ply on 13 types. | MEDIUM: inventory all decision types/optional actions/candidate completeness still to finish. | Complete A2 table for every DecisionType; fixture tests for legal/illegal/skip cases. |

Immediate next actions from this audit: (1) executable engine fixture/trace for the four owner cases and current round sequence logging; (2) one-round phase-sequence planner prototype on those fixtures + 20-50 real positions; (3) finish A2 decision inventory; (4) verify phase3/4/5 non-caller action rules.


### A1-6 Caller vs non-caller rights when a phase is triggered (audit L1529, verified in code)

- **Phase 1 (`StateTransitionService.transferToPhaseOne:282-300`)**: every player gets build slots; non-caller gets one `GREEN 0` slot; caller gets bonus/upgrade slots (`+6` discount, or extra `GREEN 3` + `GREEN 0 limit 12`), subject to `canGetFirstPhaseBonus`.
- **Phase 2 (`transferToPhaseTwo:302-330`)**: every player gets one `BLUE_RED` slot; caller gets upgrade extra slot (`BLUE_RED_OR_MC` / `BLUE_RED_OR_CARD` or second `BLUE_RED` plus a dealt card with upgrade).
- **Phase 3 (`StateTransitionService:216-247`, `PickPhaseProcessor:24-52`, `BlueActionDecisions.java:55-80`, `BlueActionProcessor.java:46-70`)**: every player can activate each unactivated active blue card once; caller gets `blueActionExtraActivationsLeft=1` (2 with DOUBLE_REPEAT upgrade) allowing repeat activations; reveal-3-cards upgrade fires only for caller; `projectInspection>0` gives +1 extra activation to each player.
- **Phase 4 (`CollectIncomeTurnProcessor.java:33-80`, `CollectIncomeDecisions.java:35-45`)**: every player collects base income; caller gets `extraMcForPhasePick=4` (or 7 extra-MC upgrade, or +1 MC with double-produce upgrade); double-produce card choice only for caller with DOUBLE_PRODUCE upgrade.
- **Phase 5 (`DraftCardsService.java:26-56`, `DraftCardsTurnProcessor.java:28-46`)**: every player drafts; non-caller sees 2 / keeps 1; caller sees 5 / keeps 2 (upgrades: SЕЕ_EXTRA 8/2, KEEP_EXTRA 4/3), plus special-effect/Luna additions.
- **Implication:** non-chosen phases are not binary "wasted for non-caller" — they carry real baseline actions for both players; the optimal round plan must optimize optional actions across all triggered phases with caller/non-caller asymmetry and cross-phase card effects. Fixture/trace harness + planner prototype is the next deliverable.


### A1-7 Executable fixtures (L1530)

`src/test/java/com/terraforming/ares/PhaseSequenceFixtureTest.java` added and green (`mvn -Dtest=PhaseSequenceFixtureTest test` exit0):
- `pickedPhasesExecuteInOrderAndEverySeatGetsTheBaselineActionWhileCallerGetsBonus`: seats pick 2 and 1 -> state transfer lands in BUILD_GREEN_PROJECTS first; non-caller gets `GREEN 0`, caller gets `GREEN extraDiscount 3`; advancing the phase state machine with the NEXT boundary (2) enters BUILD_BLUE_RED_PROJECTS in the SAME round; phase-2 caller gets 2 slots (`BLUE_RED` + `BLUE_RED_OR_CARD`), non-caller gets 1 `BLUE_RED`.
- `phase3CallerGetsExtraActivationsWhileNonCallerKeepsZeroExtra`: picked {3,1} -> PERFORM_BLUE_ACTION; caller extra=1, non-caller extra=0.
- `phase4CallerGetsBonusMcWhileNonCallerCollectsOnlyBaseIncome`: picked {4,1} -> COLLECT_INCOME; caller +4 MC, non-caller only base (zeroed here).
- `phase3TriggerWithoutPhase4Or5ReturnsToNextRoundPickPhase`.
- Engine boundary fact found by the fixture: `StateTransitionService.performStateTransferFromPhase(game, fromState)` takes the NEXT phase boundary (`BuildGreenProjectsState` calls 2, `BuildBlueRedProjectsState` 3, `PerformBlueActionState` 4, `CollectIncomeState` 5, `DraftCardsState`/`SellExtraCardsState` 6), not the completed phase id; tests must pass those boundaries.


### A1-8 Cross-phase card-synergy fixture green (L1531)

`PhaseSequenceFixtureTest.phaseOneGreenDiscountCardOpensAnOtherwiseUnaffordablePhaseTwoCardInTheSameRound` passes:
- I choose phase 2, opponent chooses phase 1 -> phase 1 executes; I have baseline GREEN0 slot; hand has
  `BuildingIndustries` (green, price 6, requires 4 heat, on build `+2 steel income`) and `ResearchOutpost`
  (blue/red BUILDING, price 6). I start with 8 MC and 10 heat.
- Build `BuildingIndustries` in the opponent-triggered phase 1: MC 8->2, heat 10->6, steelIncome 0->2.
- `DiscountService` gives **4 MC discount** on a BUILDING-tag card because `steelIncome=2` (`DiscountService.java:23-25`),
  so `ResearchOutpost` price 6 becomes 2 -> `AiBuildProjectService.getAvailableCardsToBuild` offers it in phase 2 with
  only 2 MC left; `buildBlueRedProjectSync` builds it in the same round. Without the phase-1 green card the player
  could not afford both cards (6+6=12 > 8); the sequence is a real engine-supported synergy that a static
  "what phase did I pick" model misses.


### A1-9 Optional skip / chosen-phase abandonment fixture green (L1532)

`PhaseSequenceFixtureTest.skippingChosenPhaseLeavesLaterTriggeredPhaseActionIntactAndSecondPhaseSkipConvertsBonus`:
- I choose phase 1, opponent chooses phase 2 -> phase 1 runs. I skip my chosen phase 1 (`SkipTurnProcessor` clears
  builds); advancing with boundary 2 still enters BUILD_BLUE_RED_PROJECTS in the SAME round; I still get the baseline
  blue/red slot in the phase I did not choose (and the phase-2 caller has two slots including `BLUE_RED_OR_CARD`).
- Skipping the phase-2 caller's `BLUE_RED_OR_CARD` bonus does NOT lose it: `SkipTurnProcessor.java:27-51` converts it
  into one dealt card (and `BLUE_RED_OR_MC` into +6 MC), so skip is a real strategic choice with value, not "pass".

### A2 Decision-type completeness inventory (L1532; code-verified)

| DecisionType | menu / optional actions | search / model status | gap notes |
|---|---|---|---|
| PICK_PHASE | legal phases 1..5 except previous; must pick one, no stop | searched (phasePlayout + refreshed phase critic) | no round-sequence planner / joint sequence payoff (A1) |
| PICK_CORPORATION | offered corporations (+ required on-built input combos) | searched | opening/corporation multi-round sequence not planned |
| MULLIGAN | discard one remaining opening card or STOP (can stop 0) | searched; mulligan critic + MulliganRanker | refit/cap lines closed/null |
| DRAFT_CARDS | discard exact count from revealed cards, no stop | searched | choice affects later rounds, not same-round continuation |
| DISCARD_CARDS | discard exact count from hand, no stop | searched | static card weights midgame harm (L1401) |
| SELL_CARDS | sell one card or STOP (bundle `sell=false` disables in play) | searched if enabled | historical harm; closed |
| SELL_CARDS_LAST_ROUND | mandatory sell down to hand limit, stop once reached | searched; live already top1 | no lever (L813/L818) |
| STANDARD_ACTION | standard projects, plant/heat/infra conversions, Helion one-unit, STOP | searched; stop falls back to blues/builds/skip | no explicit future-phase budget reservation |
| BUILD_CARD | available build-slot-matching cards + STOP | searched one-ply + pairs top2 | V hand-masked; no cross-phase card synergy planning (A1/A3) |
| BUILD_PAYMENT | payment split choices (max 200) | searched | inputs/payment after card chosen; no future affordability plan |
| BUILD_INPUT | atomic on-build answers (phase upgrades, tags, targets, stops) | searched | previous blue input/params gaps fixed default-off; inventory complete |
| PERFORM_BLUE_ACTION | all activatable unactivated active cards + STOP; repeats if extraActivationsLeft | searched; GuaranteedActions free-blue shortcut can bypass search for guaranteed free unactivated cards | blue STOP line closed/harm; no same-round later-phase budget coupling |
| BLUE_INPUT | atomic blue-action inputs (+ stop when allowed; discard min enforced) | searched | prior input fallback bug fixed L1500 default-off (harm .4900) |
| UNMI_RT | ACT (+1 TR for 6 MC) or STOP; only when engine lists UNMI_RT and mc>=6 | NOT in search.types; policy head exists in L1527 bundle (else heuristic fallback) | small dose (2.4% games), old L927 named; possible policy CR |
| COLLECT_INCOME | eligible green canPayAgain card or STOP; only chosenPhase4 + DOUBLE_PRODUCE upgrade | NOT in search.types; policy head exists, but default path uses GuaranteedActions.doubleIncome greedy bypass unless `collectIncome=value` (default false) | L927/L928 greedy vs value dose ~0.37 decisions/game; old value flag null/not escalated |
| AFTERSTATE | not a decision; one-candidate training state after an action | value training only | n/a |


### A1-10 Planner-capability probe on real L1527 positions (L1533)

Added `RoundPlanProbe` (`src/main/java/com/terraforming/ares/selfplay/RoundPlanProbe.java`, mode `--mode roundplan`)
which captures real own-lineage PICK_PHASE states from the adopted L1527 bundle and, for every legal (own, opponent)
pair whose picked set is {1,2}, checks whether a **two-build round sequence** exists for us: a green card buildable
in phase 1 that still leaves a blue/red card buildable in phase 2 of the SAME round (after real payments, validation
and DiscountService effects; `AiBuildProjectService.getAvailableCardsToBuild` on copies). Run:
`--states 64 --games 12 --perGame 8` (64 states across turns 1-4, 8 games, ~28 s, exit0):
- 84 legal {1,2} phase pairs across 64 states;
- **70/84 pairs (83.3%)** have at least one two-build sequence (green in phase1 -> blue/red in phase2) that works
  after paying for the green card; **43/64 states (67.2%)** have at least one such pair; 597 (green,blue) sequence
  pairs counted.
Caveat: this is plan-*existence*, not proof that a different plan beats current play, and it includes any affordable
two-card sequence, not only discount-enabled ones; initial probe versions had a duplicate-set bug and a wrong
"new blue unavailable after skip" metric (both fixed before this run). Next: actual planner prototype that ranks
green/phase1 and blue/phase2 action pairs by a state/value objective on these 64 states + the fixture cases, and
compares its choices with current `phasePlayout`/myopic action selection.


### A1-11 One-round sequence-planner prototype on real L1527 states (L1534)

Extended `RoundPlanProbe` with a first **phase1/2 build planner** on the canonical {own2, opp1} pair (fallback
{own1,opp2} if 2/1 not legal): enumerates phase-1 green actions (skip or each buildable green card) x phase-2 actions
(skip or each buildable blue/red card) on real engine copies and scores each end-of-phase-2 leaf with
`OnePlySearch.stateValue` (L1527 value ensemble, own observation only; opponent actions/determinization/rest of round
ignored in this prototype). Myopic baseline chooses greedily at phase1 by immediate afterstate value then at phase2
by leaf value. Run `--states 64 --games 12 --perGame 8` (8 games, turns1-4, exit0 29.2 s):
- 64 states, 94 {1,2} pairs, 79/94 pairs with a two-build sequence (73.4% states with synergy; 616 green-blue pairs);
- canonical planner cases 58; **planner differs from myopic on 19/58 (32.8%)**; planner chooses two builds in
  **24 vs myopic 14**; mean planner leaf delta **+0.0338 logit (~+0.68 margin pts)** (own-observation leaf only).
Liveness: planner changes real phase1/phase2 build choices on ~1/3 positions; prototype caveats above mean this is a
decision-level mechanism intermediate, not play evidence. Next: re-score planner with symmetric/opponent-aware leaf
and full round continuation, validate on the fixture case, then decide whether an engine treatment + cheap pilot is
licensed.


### A1-12 Planner leaf upgraded to opponent-aware symmetric value (L1535)

Added public diagnostic method `OnePlySearch.stateSymmetricValue(MarsGame, Player)` (own observation vs opponent
public observation through the same symmetricScore aggregation the search uses; no behavior change to live search) and
switched `RoundPlanProbe` planner leaf from own-only `stateValue` to `stateSymmetricValue`. Re-run on a fresh random
sample (`--states 64 --games 12 --perGame 8`, 8 games, turns1-4, exit0 32.2s):
- 64 states, 86 {1,2} pairs, 70/86 with two-build sequence (67.2% states, 650 green-blue pairs);
- canonical planner cases 56; **planner differs from myopic on 21/56 (37.5%)**; planner two-builds **22 vs myopic 15**;
  mean planner leaf delta **+0.0265 logit (~+0.53 margin pts)** on symmetric opponent-aware leaf.
Confirms the phase1/2 planner mechanism is not an artifact of own-only leaf; caveats remain (opponent actions,
determinization, rest of round after phase2 not simulated; build menus only). Next: plan fixture validation and
full-round continuation leaf, then decide if an engine treatment + cheap pilot is licensed.


### A3 Card-effect interaction audit (first pass, L1536)

Scanned all green card classes under `src/main/java/com/terraforming/ares/cards` (153 green card classes):
- **Discount-input productions**: steelIncome green cards (e.g. BuildingIndustries, BlastFurnaces, DustyQuarry,
  ElectricArcFurnaces, GreatEscarpmentConsortium, HematiteMining, IndustrialCenter, IndustrialMicrobes, MicroMills,
  Mine, ProcessingPlant, StripMine, SurfaceMines, UndergroundCity) feed `DiscountService.java:23-29`:
  BUILDING-tag cards get `steelIncome*2` (or *3 with AdvancedAlloys); titaniumIncome green cards (AsteroidMining,
  AsteroidMiningConsortium, FuelFactory, GanymedeShipyard, IlmeniteDeposits, MassConverter, Metallurgy, ProcessedMetals,
  SpaceStation, StripMine, SurfaceMines, TitaniumMine, IoMiningIndustries, ...) feed SPACE-tag discount
  `titaniumIncome*3` (+ alloys/Phobolog). This is the phase1->phase2 discount channel tested in L1531/L1534.
- **Draw during build**: many green cards draw/keep cards on build (AcquiredCompany, AeratedMagma, Blueprints,
  CallistoPenalMines, Dandelions, EnergyStorage, FusionPower, HematiteMining, Laboratories, Microprocessors,
  ProcessedMetals, ProcessingPlant, QuantLinkConferencing, Smelting, SolarTrapping, SpaceHeater, UnderseaVents, ...)
  -> drawing a blue/red card in phase1 can create a phase-2 option not in the pre-round hand; our L1534 probe
  implicitly counts it if the drawn card is buildable after the green build, but the agent has no plan/observation
  channel for this.
- **Income timing**: green mcIncome cards (BalancedPortfolios, CommercialDistrict, CommunityServices, EconomicGrowth,
  FoodFactory, GeneRepair, HydroponicGardens, ImmigrationShuttles, KelpFarming, LightningHarvest, ...) pay only when
  phase4 collects (`CollectIncomeTurnProcessor.java:33-80`) — later in the same round if phase4 is triggered by
  anyone/dummy, or next round otherwise; phase1 card choice can therefore change same-round phase4 income.
- **Build-slot/extra-action effects**: automated/tall station & similar green cards grant build slots (`BuildDto`),
  and blue discount cards (EarthCatapult, ResearchOutpost, OrbitalOutpost, etc.) built in phase2 affect later cards in
  the same phase if multiple slots exist (caller bonus / upgrades); planner prototype L1534-L1535 currently models
  at most one green action + one blue action per round and ignores phase2 multi-slot sequencing, phase3 blue actions,
  phase4 income timing and phase5 draft.
- **Implication**: A3 HIGH gap confirmed; the planner must expand beyond single build per phase and include
  draw/income/slot effects + multi-slot same-phase sequencing + dummy-triggered phases; critical for any engine
  treatment. Next: extend planner state/actions (multi-slot phase2, phase3/4/5/dummy branches), fixture test for
  planner on L1531 case, then decide treatment/pilot.


### A1-13 Planner extended to multi-build phase 2 (L1537)

`RoundPlanProbe` phase-2 planner now enumerates ordered sequences of up to 2 blue/red builds (including stopping
early) instead of a single build; myopic baseline takes greedy improving builds up to 2. Fresh run
(`--states 64 --games 12 --perGame 8`, 8 games, turns1-4, exit0 29.6s):
- 64 states, 82 {1,2} pairs, 63/82 with two-build sequence (59.4% states, 461 green-blue pairs);
- canonical planner cases 54; **planner differs from myopic on 16/54 (29.6%)**; plans with >=2 total builds
  **planner 14 vs myopic 10**; mean planner leaf delta **+0.0135 logit (~+0.27 margin pts)**.
Interaction: giving the myopic baseline up to 2 greedy builds absorbs part of the prior 1-green+1-blue delta
(0.0265 -> 0.0135), but the joint planner still disagrees on ~30% and finds more multi-build plans. Phase-1
multi-slot (caller extra build) is still enumerated as max 1 green build, and phase3/4/5/dummy-triggered actions,
draw/income timing and full-round continuation remain outside the prototype.


### A1-14 Phase-1 multi-slot planner + phase-2 multi-slot fixture (L1538)

- Planner `RoundPlanProbe` phase 1 now enumerates ordered sequences of up to 2 green builds (skip included), mirroring
  phase-2 max 2 builds. Fresh 64-state/8-game run (`--states 64 --games 12 --perGame 8`, exit0 29.5s):
  88 {1,2} pairs, 71/88 with two-build sequence (65.6% states, 534 green-blue pairs); **plannerCases 56,
  plannerDiffers 22 (39.3%), >=2-build plans 30 vs myopic 24, meanPlannerDelta +0.0192 logit (~+0.38 pts)**.
- Fixture `PhaseSequenceFixtureTest.phaseTwoCallerBuildsTwoBlueCardsAndFirstDiscountAppliesToSecond` (tests now 7,
  `mvn -Dtest=PhaseSequenceFixtureTest test` exit0): phase-2 caller with 2 slots builds ResearchOutpost (6 MC) then
  EarthCatapult (24-1=23 MC via ResearchOutpost's 1 MC discount), slots 2->1->0, MC 100->94->71; verifies the engine
  supports multi-build same-phase sequences and within-phase discounts that the planner enumerates.
- Remaining prototype caveats unchanged: phase3/4/5/dummy-triggered phases, draw/income timing, opponent actions,
  determinization and full-round continuation not modeled; planner leaf is symmetric heuristic value, not play evidence.


### A4 Information-set audit (L1539) — IMPORTANT CORRECTION to earlier notes

- `ObservationBuilder` layout 2026-12a has **1282 columns**: 268 canonical hand-card presence bits named
  `hand:<Card>_hand`, 268 duplicate appended bits named `cards:in_my_hand_<Card>`, 20 hand-summary/plan columns
  (`hand:cards/10`, colours, tags, price sums, affordability, private plan bits), plus table/opponent public blocks.
- The deployed value trio and phase critic were trained with `--drop-prefix cards:in_my_hand_` (and mulligan similarly
  per recipe). `ml/train_value.py:1379` explicitly notes this mask **dropped only the appended duplicate, leaving the
  canonical `hand:*_hand` V2 copy alive in every deployed critic**; L1038 confirmed canonical block carries signal
  (AUC drops ~0.8-1.3 pp when canonical block zeroed). Therefore **value/phase critics are NOT hand-identity blind**:
  own hand card identities are present in observation and in the L1527 phase/value models. Earlier notes in L1528/
  L1534/A1-2/A2/A3 that said "hand-masked critics cannot see specific cards" were inaccurate; corrected here.
- What IS hidden correctly: `ObservationBuilder.buildPublic(game, other)` (includeHand=false) zeroes `hand:*`
  canonical block, duplicate hand bits, plan and hand-summary for the opponent public view; hidden deck/hands are
  determinized (`Determinizer.shuffle`); at `PICK_PHASE`, `PICKS_ARE_KNOWN` excludes PICK_PHASE so current chosen
  phases are not read (`ObservationBuilder.java:227-230,450-735`).
- Implication for the owner's phase-sequence issue: the missing piece is **not information blindness**; the models
  can see the cards, but the decision procedure has no round-sequence/optional-action planner and `phasePlayout`
  rolls forward with policy continuation rather than optimizing cross-phase sequences. Planner prototype L1533-L1538
  remains the right direction; future planner work should leverage existing canonical hand bits (no new unmask needed).


### A5 Opponent / joint phase-pick audit (L1540)

- **Engine timing/hidden information**: `PickPhaseState.getPossibleTurns` offers each player one `PICK_PHASE` while
  `nextTurn == null`; `AiService.makeAiTurns` shuffles computer seats (`Collections.shuffle(filteredPlayers,
  ScopedRandom.current())`) and processes one pick each; after both choose, `PickPhaseState.updateState` calls
  `performStateTransferFromPhase(game,0)`. `PickPhaseDecisions.build` reads `ObservationBuilder`, where
  `PICKS_ARE_KNOWN` excludes PICK_PHASE so `chosenPhase` is exported as null (`known=false`); second seat therefore
  cannot see first seat's pick, and dummy pool is a set (order hidden). So the decision is genuinely simultaneous with
  hidden picks and hidden dummy draw.
- **Current opponent model in search**: `OnePlySearch.chooseOpponentPhase` (`OnePlySearch.java:5539-5577`) defaults to
  UNIFORM over the opponent's legal phases inside `phasePlayout`/rollout; optional `ares.agent.search.opponentPick=POLICY`
  samples the opponent's own policy head distribution (not a strategic best response or mixed equilibrium). Myopia:
  `phasePlayout` scores each own phase candidate against a random/policy-sampled opponent pick, not a joint matrix;
  old `phaseMatrix=true` (max-min over legal opponent phases with setup/old payoff) was HARM/negative L937/L938 and
  not adopted; L937/L938 did not use refreshed phase critic or sequence-aware planner.
- **Actual opponent**: in own-lineage self-play the opponent is another copy of the agent choosing with the same
  phasePlayout/phase critic (or a frozen past self); thus uniform opponent modeling misprices scenarios where opponent
  calls a phase your hand wants too (e.g. both call 3 / opponent calls 2 giving you a blue build) and where opponent's
  choice changes your phase bonus. A joint planner should evaluate each own pick against opponent policy mixture or
  historical response distribution over legal phases using sequence-aware payoff, not uniform.
- **Dummy**: `dummyHand` contributes `game.getCurrentDummyHand()` to pickedPhases; current planner prototype ignores
  dummy-triggered phases; A5 gap MEDIUM-HIGH. Next: decide whether to fold opponent mixture/dummy branches into
  RoundPlanProbe sequence payoff before any engine treatment.


### A1-15 Own-phase planner over uniform opponent mixture (L1541)

Extended `RoundPlanProbe` with generalized `evaluateSetup` for any own x opponent phase pair (plans phase1/2 builds
up to 2 per phase; other phase states use symmetric value leaf) and computed for every legal own phase the mean
planner/myopic leaf over all legal opponent phases (uniform mixture). Fresh run `--states 24 --games 8 --perGame 4`
(6 games, exit0 24.5s):
- 24 states, 36 {1,2} pairs, 33/36 with two-build sequence (79.2% states, 208 pairs); canonical plannerCases 22,
  plannerDiffers 6 (27.3%), >=2-build plans 11 vs myopic 11, meanPlannerDelta +0.0167 logit (~+0.33 pts);
- **own-phase mixture: ownPairCases 24, ownPickDiffers 0/24 (planner and myopic agree on the best own phase under
  uniform opponent mixture), meanOwnDelta +0.0115 logit (~+0.23 pts)**.
Interpretation: sequence-aware build planning changes action plans (~27% of canonical cases, small positive leaf
delta) but does not change the best own phase under a uniform opponent mixture in this sample. The phase choice
itself is insensitive to build-sequence planning here; the stronger near-term mechanism is **action planning within
the actually triggered phases**, not phase re-selection. Opponent model remains uniform (A5); policy-mixture/dummy
branches still open. Next: decide whether to prototype a default-off build-action planner treatment (cheap pilot) or
first improve opponent mixture/full-round continuation.


### A1-16 Default-off roundPlan build treatment + gated 4k cell (L1542/L1543)

Implemented default-off treated-seat flag `ares.agent.search.roundPlan=true` in `OnePlySearch` (live behavior
unchanged when false): during phase-1 `BUILD_CARD` when phase 2 will execute in the same round, each green candidate
afterstate (copy, boundary2 transition) and the STOP baseline are scored by `bestBlueBuildOne` (best one-step
phase-2 blue/red build via live `applyBuild` and symmetric state value; phase2 skip included). Liveness/pilot (L1542):
20-game smoke exit0 17.0s `.7` (14W/6L), logs `[SEARCH] roundPlan=true`, `[ROUND-PLAN] hits` >2500; 200-game compare
pilot seed55411 treated AGENT(A) vs AGENT_V2(B) exit0 90.9s 0 failed: **109W/88L/3D = .5525 CI [.483,.620], avg points
94.535 vs 89.745 (+4.79)**. Gate `roundplan_4k_l1543.json` PASS; background 4k swapped cell launched (dir1
search.seat=AGENT 2000 games seed55412, dir2 search.seat=AGENT_V2 2000 games seed55413, concurrency20, L1527 flags/models2
copies + roundPlan=true). Predeclared: pooled candidate CI95 low > .50 -> candidate bundle/flag + separate fresh 8k
confirm; CI <= .50 -> close line, keep L1527. Default/bundle unchanged.


### A1-17 roundPlan 4k result: NULL, line closed (L1544)

L1543 4k swapped cell completed exit0 (1887.5s, concurrency20, 0 failed): dir1 seed55412 treated A
1000W/979L/21D = .50525, avg points 91.876 vs 91.438 (+0.438); dir2 seed55413 treated B
995W/987L/18D = candidate .4980 (aScore .498, control A 987), avg points 92.1605 vs 91.871 (+0.2895 for treated);
**pooled candidate 1995W/1966L/39D = .503625 CI95 [.48813,.51912], mean margin +0.364** -> predeclared
CI-low>.50 discovery bar FAILED -> NOT adopted, default remains `roundPlan=false`, line CLOSED. The 200-game pilot
+.5525/+4.79 was noise (SE ~3.5pp); decision-level planner leaf gain (~+0.2-0.4 pts) and build-plan differences (~30%)
did not convert into wins; prototype scope was narrow (phase1->phase2 when both execute, one green + one blue
lookahead) and leaf ignores opponent actions/dummy/rest of round. Next: switch family away from rules-model micro-tweaks;
Workstream E structural learning-objective plan (win-aligned outcome/policy-gradient) or Workstream C observation
audit, with a decision-level intermediate that is paired-world validated before any cell.


### C1 Observation feature-usage audit (L1545, FAMILY:observation-audit)

Read-only ablation of the L1527 phase critic (`models/phase`) on replay7 validation PICK_PHASE rows (14,392 rows):
- 1282 columns: canonical hand bits 268 (`hand:<Card>_hand`), duplicate hand bits 268 (`cards:in_my_hand_`),
  hand summary 20, plan 4, opponent public 178, table/cards 196.
- Baseline R2 .6466 / AUC .9138 / bias -0.479 / MAE 18.763.
- **Zero canonical hand 268**: R2 **.5978** (-.0488), AUC **.9038** (-.0100), bias -5.028 -> phase critic DOES use own
  hand identities materially.
- **Zero duplicate hand 268**: unchanged (.6466/.9138) -> confirms duplicate block is already weight-dead in deployed
  model, as expected from drop-prefix training.
- **Zero hand summary 20**: R2 .5880 (-.0586), AUC .9099 (-.0039), bias -7.384 -> hand summary also carries signal.
- **Zero plan 4**: unchanged (plan bits zero in current self-play; expected).
- **Zero opponent public 178**: R2 -1.6027, AUC .8042, bias +51.3 -> opponent public table is the largest block.
- **Zero cards/table 196**: R2 .6064 (-.0402), AUC .9044 (-.0094).
Conclusion: no hand-blindness bug; phase critic uses canonical hand and table features, duplicate block is redundant
dead weight (268 columns) and plan block is inactive in self-play; potential observation cleanup only, not a strength
lever by itself. Next: Workstream E structural learning-objective plan or further C block audits.


### C2 Value critic feature-usage ablation (L1546)

L1527 `value_1` ablation on replay7 validation rows (14,392 each for PICK_PHASE/BUILD_CARD):
- PICK_PHASE baseline R2 .6642/AUC .9153/bias 1.95; zero canonical hand 268 -> R2 .5776 (-.0866), AUC .9033
  (-.0120), bias -8.31; zero duplicate 268 -> unchanged; zero hand summary 20 -> .6485/.9134; zero plan 4 ->
  unchanged; zero opponent public 178 -> R2 -2.40/AUC .7906.
- BUILD_CARD baseline R2 .6826/AUC .9220/bias 1.74; zero canonical hand -> .6026/.9119 (-.0800/-.0101); zero duplicate ->
  unchanged; zero hand summary -> .6669/.9201; zero plan -> unchanged; zero opponent public -> R2 -2.33/AUC .8021.
Confirms value trio uses canonical own-hand identities materially and opponent public table heavily; duplicate
`cards:in_my_hand_` block is dead weight (268 cols); plan block inactive. No hand-blindness or duplicate-leak bug; C
observation cleanup candidate only, not strength lever. Next: Workstream E structural learning-objective plan.


### E1 Learning-objective audit and Workstream E plan (L1547)

Policy authority (L1546): in `rankThis` mode (L1527 `rank=true`), the policy controls STOP/continue and unsearched
types while search re-ranks non-stop candidates (200g log: 88,760 decisions, 7.2 cands, 58.7% differ from policy,
policy declined 20.5% of build offers). Existing E evidence in archive:
- Outcome-target value trio (L916/L917): cheap pilots **42.5% / 43.25%** negative, line closed; value target outcome
  vs margin not the missing link by itself (old L711/L903 notes).
- PG-uniform/outcome policy training (L919-L926): two real PG bugs fixed (loss formula L924; negative advantage clip
  L926); signed training live but negative/closed (L925/L926 pooled 48.0% negative, offline objective did not show
  play gain); no new PG mechanism opened since.
- TD/ranking/refit targets: TD bootstrap rejected L846; paired listwise card labels noisy L1518/I, value refits closed.
- **Stop-vs-best-act paired counterfactual signal from existing L1517 K=8 RelabelQ data** (200 states, stop arm always
  present + best act arm): mean best-act minus stop +3.46 pts, sd 10.78, positive share .66, **world-half Pearson
  -0.042** -> stop/continue paired outcome labels have no world-reliable signal under the current continuation.
  Therefore E-A (stop/continue policy from paired counterfactual outcome labels) is refused by cheap-test criterion:
  no reliable arm signal, would just relabel noise. E-B (PPO/REINFORCE with fixed signs) requires a new causal
  mechanism beyond re-running closed L926; not opened without a distinct proposal (e.g., new data/world or independent
  outcome baseline). Current Workstream E: no candidate passes cheap-test bar -> no heavy training. Next: advance
  Workstream F evaluation audit / G tooling or a new own-lineage data/world mechanism that changes the training
  distribution and has a valid decision-level intermediate.


### F/G Evaluation & tooling audit first pass (L1548, FAMILY:evaluation-tooling)

- `py -3 ml/disk_audit.py` run at start: C: free 241.4 GiB, D: 0 GiB; PROVENANCE 9 packs 36.3 GiB (rich_zero_seed 10.7,
  replay5 7.7, replay7 7.7, local6 x3 1.7 each, replay8 x3 1.7 each), EXPERIMENT 2 packs 1.8 GiB (multiflag_world,
  afterstate_diag), RAW 0 dirs, TMP 0.7 GiB. No pack/model/bundle deletion; disk not the constraint.
- `py -3 ml/pilot_power.py` exists and matches the gate's statistical hygiene (unpaired SE/MDE and same-seat paired
  rho formula); our 200-game pilots SE ~3.5pp cannot pre-screen sub-2pt mechanisms (L1542 pilot noise vs L1544 null).
- Full Java suite `mvn -s .mvn/settings.xml -q test` on this Windows/Java25 host: **465 tests, 59 failures, 23 errors,
  30 skipped**. Dominant cause is stale host-specific fixtures: tests hardcode old host paths `D:/ares/...` (e.g.
  AnimalPlacementChoiceTest, CandidateEvaluationTest, PlayoutDeterminismTest, CriticHandBlindnessTest,
  ChampionBundleFlagsTest, PolicyHeadCoverageTest, TreeFlagLivenessTest, NNServiceModelTest), plus
  DecisionProfileDiagnosticTest writes to `C:\Users\user...` AccessDenied, TerraformingWindowUnitsTest Mockito on
  Java25. This is a tooling portability defect, not a regression from L1522-L1544: targeted
  `mvn -Dtest=PhaseSequenceFixtureTest test` exits 0 (7/7), and compile exits 0. Recommend next G item: make old
  D:-path tests fail-loud/assumption-skip when fixture absent or point to C: equivalents so a full green suite is
  meaningful again; do not treat current full-suite red as evidence about code changes.


### A6 Endgame / edge audit (L1552, FAMILY:rules-model, code-verified + executable fixtures)

Scope: game ending mid-round/phase sequence, last-round hand limit, scoring/awards/milestones timing, corporation/mulligan
interaction, dummy-hand pairings, illegal previous phase, partial executed phases. New fixtures in
`src/test/java/com/terraforming/ares/EndgameEdgeFixtureTest.java` (6 tests) + existing `EndgameRulesTest` (Helion) +
`PhaseSequenceFixtureTest` (7) all green: `mvn -q -Dtest=EndgameEdgeFixtureTest,EndgameRulesTest,PhaseSequenceFixtureTest test`
exit 0 (6+1+7 run, 0 failures).

| ID | rule/decision feature (engine citation) | current agent/search behavior | gap/severity | status |
|---|---|---|---|---|
| A6-1 | **Endgame trigger is phase-boundary asymmetric.** `gameEndCondition()` = all 3 globals max (+`INFRASTRUCTURE` if expansion), non-crysis (`MarsGame.java:427-429`). Checked at the TOP of `StateTransitionService.performStateTransferFromPhase` (`:190-194`): if final parameter is raised during phase 1/2 (cards), the current phase finishes, then the boundary jumps straight to GAME_END; later picked phases of the round are skipped and there is **no** final hand sale / SP purchase / confirmation (fixture test 1). If raised during phase 3, state stays `PERFORM_BLUE_ACTION`, `SKIP_TURN` is replaced by `GAME_END_CONFIRM` (`PerformBlueActionState.java:85-102`), and each seat gets final cleanup: Helion heat->MC, sell whole hand (3 MC/card + effects via `SellCardsGenericTurnProcessor`), buy SPs (FOREST 12 MC = 1 forest VP even at oxygen max), then confirm (`AgentDecisionService.endgame:1573-1607`; `TurnService.confirmGameEnd:124-133` requires empty hand + no affordable SP; fixture test 2). | Search treats any post-action `gameEndCondition()` as immediate terminal current points (`OnePlySearch.java:2897-2899,2931-2961,4366-4375`). This is exact for phase-1/2 boundary endings only up to skipping remaining current-phase actions, and **under-counts phase-3 endgame sales/forest purchases**. Mitigation `terminalContinuation=true` simulates true engine path to GAME_END, measured NULL in two 200-game pilots (L957), default false; closed line. | LOW-MEDIUM (approximation, measured null mitigation; actual phase-3 cleanup handled by agent) | Verified closed; do not reopen without new mechanism |
| A6-2 | **Last-round hand limit.** At boundary `fromState=6` after all triggered phases (`StateTransitionService.java:252-254`), any hand > `MAX_HAND_SIZE_LAST_ROUND=10` enters `SELL_EXTRA_CARDS`; `TurnService.sellCardsLastRoundTurn:532-548` requires hand-after-sale <=10; agent `sellLastRound` stops only at/after minimum (`AgentDecisionService.java:1168-1171`) and search handles `SELL_CARDS_LAST_ROUND` (prior L813/L818 top1, no lever). Game-end check runs BEFORE this branch, so a finished game never enters SELL_EXTRA_CARDS (fixture test 3). | Handled by search; no new decision gap. | NONE | Verified |
| A6-3 | **Scoring timing / awards / milestones.** `setStateType` calls `assignMilestones` on EVERY state transition and `assignAwards` only at GAME_END (`MarsGame.java:268-276,367-390`). Milestones are per-player achieved flags, assigned only if milestone not yet achieved and any player achievable at that transition (first transition claims; both seats can claim together if both qualify then; later seat cannot). Awards assigned at GAME_END only; 2p `AbstractAward`/assignWinners gives 5/2 or 4/4 tie and overwrites both seats each call (`BaseAward.java:59-80`), so `refreshAwardsForValuation` then GAME_END cannot leave stale points in 2p (theoretical only 3p+). Search refreshes awards at terminal valuation (L956 fix) and milestones on mid-phase afterstates (`refreshMilestonesForValuation` MarsGame:339-346; owner point 09/12); valuation copies preserve both maps (`MarsGame.java:132-207`). Resource-card scoring: L1419 audit found all 21 WinPointsInfo ratios match descriptions and custom `getWinningPoints` cards do not duplicate resource award. | Search terminalValue refreshes awards/milestones on copies; milestone claim is modeled on the candidate afterstate (open question only if opponent later satisfies the same unachieved milestone within the same phase before boundary: real engine then gives both seats +3, search projection may treat it as claimed earlier; playout/round simulation runs the real rule). No play evidence of material effect; not a new lever without a named mechanism/intermediate. | LOW | Verified; valuation approximation documented |
| A6-4 | **Dummy hand pairing.** Self-play runs `dummyHand(true)` (`SelfPlayRunner.java:184-190`). At round pick (`performStateTransferFromPhase(game,0)` -> `updateDummyHand`, `StateTransitionService.java:198-204`, `MarsGame.java:408-424`) one dummy phase draws WITHOUT replacement from a shuffled 1..5 permutation, refilling at empty; dummy phase joins both seats' picked set and executes in ascending order (fixture test 4). Observation exposes dummy pool membership/size (set, order hidden); `PickPhaseDecisions.dummyPhasePool` matches refill semantics (`:112-126`); search pins dummy shuffle per decision seed (L954 fix/test `pickPhaseApplyOnPinsDummyHandShuffleForSameDecisionSeed`). | No leakage of next dummy phase; no gap found beyond A1/A5 uniform-opponent/dummy payoff roughness already recorded. | NONE | Verified |
| A6-5 | **Illegal previous phase.** Menu excludes previous chosen phase (`PickPhaseDecisions.legalPhases:102-111`); engine validates the same and rejects (`TurnService.choosePhaseTurn:70-88`); `PickPhaseProcessor:28` records previous=chosen each round. Crysis forbidden-phase/Oxygen-crisis phase-1 ban are crysis-only, absent from self-play expansions; base self-play edge is clean (fixture test 5). | Menu and engine agree. | NONE | Verified |
| A6-6 | **Corporation / mulligan interaction.** `MulliganTurnProcessor:22-35` clears `player.mulligan` (one-shot), removes discarded cards from hand (they leave the game; not returned to deck) and deals equal replacements from projects deck; `PickCorporationsState:36-74` offers MULLIGAN only while corporation unchosen and flag true; AgentDecisionService.mulligan builds one-card-at-a-time decision rows but sends the whole set in one engine turn. After corp choice `PickCorporationProcessor` applies buildProject + onBuilt; PickCorporationsState can offer immediate builds only if corporations granted builds. Fixture test 6; L1550 mulligan critic refresh closed (pilot pooled .48625). | No new gap; mulligan critic near-chance static improvement closed in play. | LOW | Verified |

**A6 verdict:** all endgame/edge engine rules are code-verified and pinned by executable fixtures; the only model
approximations are (a) search terminal value not simulating phase-3 final sell/SP cleanup and remaining current-phase
actions (mitigation `terminalContinuation` already measured NULL L957) and (b) one-ply milestone projection timing
(low, playout uses real engine). No pending rule bug or new strength lever; next backlog remains Workstream B engine
card-effect/order audit (no silent no-ops/state-mutation audit beyond L1419 VP audit) or Workstream G synthetic 1256
fixture for old model-dependent tests (L1551 lesson), plus one structural mechanism bet when a new causal mechanism is named.


### G2 Test-suite portability restored (L1553, FAMILY:evaluation-tooling, test-only)

Full Java suite now green: `mvn -s .mvn/settings.xml -q test` -> **471 tests, 0 failures, 0 errors, 9 skipped**, exit 0.
Root causes fixed: missing old-host 1256 value fixture replaced by deterministic synthetic fixture
`C:/ares/runs/value/v_cycle3_synth_1256` (generator `C:/ares/tmp/zero_ownplay_r1/gen_synthetic_1256_value_l1553.py`,
hash 99e231bd30b9cf8e = 1256 layout, hidden 64x32; same fixture at `w1_mulligan`) referenced by 13 test files;
`TerraformingWindowUnitsTest` no longer uses Mockito mocks (JDK25 inline-mock failure) and runs on a real engine
game/TableContext; `ComplexCardsTest` aquifer expectation includes the revealed ocean tile reward; and
`DecisionSimulationSemanticsTest` build check allows zero-MC discounts/on-built card draws while still requiring the
built card to leave hand and sit on the table and money never increase. No production/default/bundle changes.


### B1 Copy-fidelity / crysis copy audit (L1554, FAMILY:rules-model/engine-correctness)

- Self-play copy equality is already guarded by `CopyFidelityTest` (RANDOM/SMART full games): known differences are
  `corporationsDeck` (unused outside MarsGame), `played.cardToTurn` (statistics/CardYieldWriter only, never rules/AI),
  and known read-only shared objects (`corporations`, `builds` elements, `nextTurns`, immutable payment elements,
  immutable planet levels). No self-play copy gap found.
- **High-severity crysis-mode defect found and fixed:** `MarsGame(MarsGame copy)` did not copy `crysisData`, so a copy
  of a crysis game had `isCrysis()==false`; it skipped all crysis card effects and, because the crysis planet starts
  maxed (`PlanetFactory.java:34,59,121`), `gameEndCondition()` returned true immediately on every candidate copy
  (`MarsGame.java:428`). Fix: deep-copy `CrysisData` (`CrysisData.java:33-47`) and copy `crysisData`, `updateCounter`,
  `stateReason` in `MarsGame` copy constructor (`:110-141`); regression `CrysisCopyFidelityTest` added. Self-play modes
  have `crysisData == null` so no default/bundle/self-play behavior change; correctness only, no strength claim.
- Minor audit-only gap noted: `TerraformingService.buildForest` does not call `EndGameAudit.record` (the audit is
  off by default and only logs endings while behind); no production change made.


### B2 Card-effect ordering and base-card text audit (L1555, FAMILY:card-effects)

- On-build pipeline verified in `GenericBuildProjectProcessor.java:33-92`: payment -> card.buildProject -> existing
  `played` cards' `onBuiltEffectApplicableToOther` -> all-player effects -> hand/played move -> own
  `onBuiltEffectApplicableToItself` post effect -> build slot removal. Cards with both self+other flags do not double
  fire on their own build (self is not in `played` during the other-loop). Only `CommunicationCenter` is all-player.
  20 cards set the self flag without overriding `postProjectBuiltEffect` (no-op call, harmless dead flag).
- **Fixed base card rule bug:** `NitrogenRichAsteroid` ("If you have 3 or more Plant, gain 4 additional plants") used
  `== 3` (`NitrogenRichAsteroid.java:56`), so 4+ Plant tags paid no bonus; fixed to `>= 3`, fixture
  `ComplexCardsTest.nitrogenRichAsteroidPaysExtraPlantsWithThreeOrMorePlantTags` green. No strength claim; pre-fix
  corpus rows for this card remain pre-fix labeled.
- Crysis-only `Insects.revertCardIncome` setter typo noted but left untouched: crysis is a separate mode, not part of
  the base/self-play audit.


### 0a-progress L1557: full sequential one-round planner probe v1 (mechanism OPEN)

`FullRoundPlanProbe` (mode `fullround`) now walks the real round state machine on every legal PICK_PHASE pair from
captured L1527 states: real setup via PickPhaseProcessor+StateTransitionService (both seats+dummy), ascending triggered
phases, opponent policy action in each triggered phase, our recursive branch over real BUILD_CARD / STANDARD_ACTION /
PERFORM_BLUE_ACTION menus applied by OnePlySearch.applyOn on copies, explicit leave/skip/abandon branch with bonus
conversions, phase4 income for both seats, phase5 policy draft, end-of-round hand-limit sale, leaf at next PICK_PHASE
or terminal margin. Myopic baseline uses the same round machine but only immediate best action per menu.

First run (24 states, 6 games, 318 pairs, 27.5s): ownPickDiffers 0/24, meanOwnDelta +0.0278; canonical {1,2} cases 22,
planner differs 6, planner two-builds 14 vs myopic 11, canonicalDelta +0.0208; planner beats myopic 78/318,
meanPairDelta +0.0223. Live but small; v1 is not complete yet: need intra-phase real decision states as the
decision-level intermediate, fixture correctness on owner cases 1-4 vs real engine, interleaved opponent/dummy
continuation, UNMI_RT/double-income/phase3-endgame expansion, strata by triggered phase set, and paired round/game
outcome validation before any null or live treatment. Mechanism remains OPEN per rule 6/9.


### 0a-progress L1558: owner-case fixtures + intra-phase decision intermediate

- `FullRoundPlanProbeFixtureTest` (3 green tests): planner uses phase-1 BuildingIndustries to open same-round
  phase-2 ResearchOutpost two-build plan through the real engine; planner skips a weak triggered phase-1 card to keep
  money for a better phase-2 card while immediate-greedy myopic takes the weak card; leaving phase 2 converts the caller
  BLUE_RED_OR_CARD bonus slot into a dealt card (+1 hand).
- New mode `fullroundact` captures real intra-phase decisions (BUILD_CARD / STANDARD_ACTION / PERFORM_BLUE_ACTION with
  >=2 candidates) when a later triggered phase (> current) still executes; runs full-round planner vs same-round myopic
  on the exact state with paired seed. 24 games / 24 decisions (81.9s): plannerChangesActual 5/24, plannerChangesMyopic
  11/24, plannerBeatsMyopic 12/24, meanDelta +0.0716, valueCalls 1607. Concrete lookahead examples: phase-1 Lunar Beam
  picked for phase-2 Anaerobic Microorganisms combo (+0.2999), phase-2 Artificial Jungle vs actual blue (+0.1584).
- Still v1: own PICK_PHASE under uniform mixture 0/24, opponent acts before us at phase entry, hidden phase pick still
  uniform, no UNMI/double-income expansion, leaf = current critic not paired game outcome, sample small. Mechanism OPEN.


### 0a-progress L1559: planner v2 interleaved opponent + UNMI/double-income + phase-stratified sample

- Opponent policy now interleaves: one turn at phase entry, one after each own action, then policy turns until
  stop/skip before phase leave (mirrors `AiService.makeAiTurns` alternating seats). `UNMI_RT` added as action candidate;
  phase-4 double-produce resolved by `CollectIncomeDecisions` policy for both seats.
- `fullroundact` per-phase capture cap; 36 decisions / 18 games / 63.4s: plannerChangesActual 11/36,
  plannerChangesMyopic 15/36, plannerBeatsMyopic 19/36, meanDelta +0.0700. Phase1 BUILD_CARD n=14 (diffActual 4,
  beats 9, +0.0747), phase2 BUILD_CARD n=19 (diffActual 6, beats 10, +0.0775), phase3 n=3 only.
- Remaining completeness gaps: small phase3/4/5 decision coverage, critic leaf vs paired round/game outcome, hidden
  opponent phase pick still uniform mixture, and live-treatment wiring not yet built. Mechanism OPEN.


### 0a-progress L1560: paired live-continuation outcome check

`fullroundout` captures real intra-phase snapshots and replays them in paired determinized worlds with the first decision
forced to the actual live action vs the planner's first action; the rest of the round continues with the current live
agent to next PICK_PHASE / GAME_END. 96 snapshots / 60 games / 4 worlds (74.3s): 31 different action choices compared,
plannerBetter 14/31 (58/124 worlds), meanDelta -0.0096 (mixed/not yet positive). Negative cases include BUILD->ADV and
BUILD card swaps where only the first action is forced and the planner's multi-action continuation is not executed;
positive cases reach +0.03..+0.04 (3-4/4 worlds). Mechanism OPEN: next implement full planned-sequence forced replay
and target phase1->2 synergy / phase2->3/4 snapshots; do not close on this intermediate.


## 0a-mentor. GPT-6 Luna mentor checklist (owner-requested mentor session, persisted 23/12 L1561)

Status: DONE / PARTIAL / TODO. Every research turn must advance at least one item and update status here (no item lost).
Diagnosis: (D1) too many local-critic tweaks instead of changing the decision model/planning ability; (D2) margin/R²/
vs-NETWORK metrics != win probability, critic improvement doesn't equal a stronger player; (D3) self-play creates a
stable narrow niche; (D4) noisy 200-game pilots misled escalation; (D5) process rewarded finished artifacts over
completing the structural mechanism; (D6) docs had stale hand-mask wording (fixed L1557).

| id | mentor item | status | evidence / next |
|---|---|---|---|
| P0 | Full sequential round planner (real triggered phases, all actions/skip, both seats, full round leaf) | PARTIAL | L1557-L1560: FullRoundPlanProbe/`fullround`/`fullroundact`/`fullroundout`, 3 owner fixtures green; v2 interleaving+UNMI+double income; outcome check mixed (-0.0096 first-action, -0.0429 full-plan before determinization fix) |
| P1 | Paired common-randomness worlds + case strata (skip/early phase, discount chain, draw, phase4 income, mid-round end) | PARTIAL | paired determinized replay exists; strata by phase/type only; need explicit mechanistic case strata and larger phase3/4/5 sample |
| P2 | Opponent phase-pick model from own-lineage policy mixture instead of uniform | PARTIAL | L1576-L1577: live phase planner samples opponent phase from its PICK_PHASE policy on determinized public-info world (K=1, CRN); phase replacement harmed .4333/-7.09 pts/150 games vs deployed phasePlayout; full uniform marginalization timed out; next needs calibrated sequence-aware payoff/continuation before retry |
| P3 | Policy improvement on trajectories actually generated by planner (not repeat old PG/outcome recipes) | TODO | wait until planner works; requires independent fresh play test |
| P4 | Sequence-level ranking learning (plan alternatives vs completed round/game outcome) | PARTIAL (three live leaf/ranking treatments closed) | L1586 4k gap-gate null .501375; L1588 terminal-policy rerank live .3875/-10.38; L1593 live-round rerank (fixed reentrancy) live .4233/-5.09; paired one-round probes misleading; margin-target critics in L1527; next use outcome-target win utility and true aScore validation |
| P5 | Critic ensemble disagreement -> regret/budget mechanism | DONE (negative screen) | L1581: `stateSymmetricStats` spread measured on planner leaves (n57); corr spread vs first/mean/predMinusActual .051/.170/.054; high-spread not worse (full -.005 vs low -.027) -> disagreement does not predict regret; no penalty/budget lever justified |
| P6 | Own past-selves as stress-test worlds for planner, not data mixing | TODO | only with liveness + improvement on those responses, after planner works |
| P7 | Rare decisions (UNMI_RT, COLLECT_INCOME) audit/reporting | PARTIAL | UNMI candidate + phase4 double-produce policy wired in planner; need actual frequency/impact report |
| S1 | Executable round model spec (triggered set own+opp+dummy, ascending 1..5, caller/non-caller rights) | DONE | REVIEW_PLAN 0a spec + PhaseSequenceFixtureTest + FullRoundPlanProbe setupState |
| S2 | Apply actions only via real processors/copies and re-expand legality/menus after every action | DONE | `OnePlySearch.applyOn` on copies; fixtures synergy/skip/bonus-conversion |
| S3 | Cover all actions in each triggered phase (all slots, payments/inputs, draw, discounts, tags; phase3 standard/blue/repeats; phase4 income/double; phase5 draft/hand limit) | PARTIAL | planner covers build/standard/blue/UNMI, phase2 free BONUS-before-regular-build (L1580), phase4 policy double, phase5 policy draft, hand limit; voluntary SELL off in deployed bundle (`ares.agent.sell=false`); still missing full repeat-activation loops/endgame cleanup edges; completeness audit open |
| S4 | Both seats modeled with real continuation, no hidden-info peeking; simultaneous phase pick marginalized | PARTIAL | opponent interleaves policy turns; outcome replay determinizes (L1563); live-state snapshots no phantom opponent entry (L1570); live phase planner marginalizes over legal opponent phases with CRN and determinizes before setup (L1575); remaining: opponent policy model one deterministic path, outcome replay still normalizes pending turn timing |
| S5 | Terminate only at true round/game boundary (PICK_PHASE/GAME_END) with consistent leaf and endgame paths | DONE | planner/replay stops at next PICK_PHASE or GAME_END; terminal margin/20; endgame mid-phase asymmetry documented A6 |
| S6 | Recursion/branch guards + measured counters (expansions, skips, bonus conversions, draws, prunings) | PARTIAL | maxActions=2 depth guard exists; no expansion/pruning/dose counters yet; need budget and logging |
| S7 | Correctness suite must run planner on owner cases (synergy, skip/abandon, draw-open, phase2 slots, phase3 repeat, dummy, endgame, hand limit) and match real engine | DONE (L1610) | 14/14 fixtures green, all mentor checklist areas covered (synergy, skip, draw-open, phase2 slots/bonus, phase3 double activation, dummy-triggered, income+draft path, endgame cleanup, hand limit, discount/payment affordability shift, hidden-nextTurn sentinel, live-vs-plan execution equality, reentrancy timeout guard) |
| S8 | Decision-level quality before any cell: action change rate/type, execution validity, paired round/game outcome, strata, time/nodes | PARTIAL (4k null + terminal-rerank harm) | L1558-L1588: pending leak fixed L1575b; phase replacement harm L1577; 4k gap-gate swapped cell null .501375; terminal-policy rerank paired n110 positive yet live .3875/-10.38 (one-round paired probe invalid for deep leaf); need full-game/terminal validation and stronger continuation before live escalation |
| C1 | Close only tested treatment, never mechanism; mechanism stays OPEN without A/B/C impossibility proof | DONE | AGENTS rules 6-7, REVIEW_PLAN 0 rules 8-9/0a, prompts rewritten L1556 |
| C2 | Every research turn advances locked bet; audits/tests/card fixes are side tasks | DONE | prompts + L1557-L1560 turns all bet work |
| C3 | Four-step evidence staircase: correctness -> liveness -> decision-level quality -> win rate; no proxy leap | DONE (policy) | ledger rows label diagnostic vs strength; still keep enforcing |


### 0a-progress L1563: determinization fair + first-action vs full-plan outcome

- Per-world determinization fixed: plan and both replay arms start from the same determinized world copy (removes
  hidden opponent hand/deck peek).
- 64 decisions / 40 games / 2 worlds: 57 compared/105 valid worlds. First-action-only meanDelta -0.0042 (16/57 rows,
  28/105 worlds better); full-plan meanDelta -0.0264 (18/57 rows, 24/105 worlds better). Phase strata: p1 BUILD
  full -0.0337/first -0.0250; p2 BUILD full -0.0085/first +0.0156; p3 BLUE full -0.0131/first -0.0120; p3 STD n=3
  full -0.1668/first +0.0261.
- Later planned actions hurt when executed statically even if first action matches actual -> per-decision recommitment
  (plan once, take first action, replan) is the safer design; first-action net effect still ~neutral/negative.
- Next: calibrate planner-predicted leaf vs replay leaves; check live input/payment completion mismatch (L946);
  compare simple vs input/payment cards; larger worlds; targeted synergy snapshots. Mechanism OPEN.


### 0a-progress L1564: depth-cap policy continuation + outcome calibration

- Fixed depth-cap skip distortion: `solvePlanner`/`myopicRound` now finish the round with policy continuation for
  both seats (`finishRoundWithPolicy`) instead of skipping our remaining phases; generic `policyOneAction` reused for
  opponent interleaving. Outcome rows log predicted plan leaf vs replay leaves (`predictedMinusActual` /
  `predictedMinusReplayFull` / overopt count); stale capture plannerKey fixed to last-world key.
- 64 decisions/40 games/2 worlds: full-plan meanDelta -0.0018 (CI [-.043,.040]), first-only -0.0015 (CI [-.025,.022]);
  changed full rows -0.0030; first-changed +0.0203 (n31, CI [-.032,.072]); first-key-different n13 full -0.0999.
  Planner over-predicts plan by +0.02 critic units (pred-act +0.0178); overopt 3/62.
- Mechanism OPEN: neutral not positive yet; need powered fair sample, targeted synergy snapshots, and diagnosis of
  the +0.02 optimism (opponent continuation vs live search, applyOn legacy input/payment vs live completion, leaf
  noise).


### 0a-progress L1565: seeded fair probe, policy-consistency arms, first positive decision-level intermediate

- Instrumentation fixes: per-game pinned ScopedRandom (deterministic reproducible games), planner/myopic/policy-rollout
  RNG pinned and isolated from outer live simulation; policy-start bias and policy-model first-action arms added.
- 128 decisions / 80 games / 2 worlds (117 compared): full-plan +0.0273 CI [.0094,.0453]; first-only +0.0253 CI
  [.0098,.0409]; policy-model first +0.0140 CI [.0014,.0267]; first-key-different n28 full +0.0940 CI [.046,.142],
  first +0.1016 CI [.053,.150], policy +0.0575 CI [.008,.107]. pred-act +.0484; policyStart-act -0.0299.
- Positive decision-level intermediate on paired live-continuation critic leaf; still proxy/2 worlds/n28 first-change
  rows; need critic-independent end-of-round point margin + fresh seed replication, then default-off live treatment
  (per-decision recommitment) and 200-game pilot before any 4k. Mechanism OPEN.


### 0a-progress L1566: RNG-pinned outcome + point-margin diagnostics + split-deck idea

- Replay arms now pin ScopedRandom (`seed ^ 0x5A17C0DEL`) after the unpinned toGame run was invalidated by ±100 point
  swings even for same first action. 128 decisions/80 games/2 worlds: leaf full +0.0133 CI [-.0009,.0274], first
  +0.0179 CI [.0041,.0318], policy +0.0140 CI [.0012,.0267]; first-key-different n27: full +0.0647 CI [.0208,.1086],
  first +0.0807 CI [.0277,.1336], policy +0.0590 CI [.0080,.1100]. End-of-round point margin is ~noise/negative on
  early economic actions (full -0.125 CI [-.2805,.0305]; first-diff n27 -0.278 CI [-.645,.090]) because early MC/income
  investments do not show in immediate points; full-game toGame-after-pin is the needed outcome check.
- Owner proposal I1 (TODO): split-deck training-only coupling, default-off flag on a separate branch (two random
  halves, own-half draw, fallback from other half end, split again at exhaustion); marginals 1/N identical to shared
  deck, only pathwise coupling improves for paired worlds/training; never used as ruler or served rule.


### 0a-progress L1568: live treatment wired + liveness dose + first 200-game pilot

- Default-off live treatment `ares.agent.search.roundPlanner=true` + explicit seat gate: BUILD_CARD with later
  triggered phase uses planner first action via `AgentDecisionService.choose` (@Lazy probe). Audit smoke seed55701
  (20 games): hits 300+, diff vs normal search 89/300 (~29.7%) -> live dose real. First 200-game pilot seed55610:
  treated .49 CI [.4216,.5588], avg points 89.415 vs 91.27, margin -1.855 (SE 3.0), 0 failed, hits ~3500/game set
  (17.5/game). Negative/flat at pilot power; second seed55611 running (pilot200b).
- `fullroundout` repeated-planner arm (live per-decision planner in paired snapshot worlds): 64 sample repeated
  meanDelta +0.0143 CI [-.0049,.0336], changed rows n23 +.0367 CI [-.0119,.0853] -> positive direction underpowered.
- Diagnosis open: live pilot does not yet convert paired leaf into wins; candidate causes: only BUILD_CARD/phase1-2
  overridden (no PICK_PHASE/STANDARD/PERFORM_BLUE live treatment), maxActions=2, planner opponent policy weaker than
  live search, applyOn legacy input/payment completion vs live search completion. Mechanism OPEN.


### 0a-progress L1569: second pilot pooled flat; broaden live action scope

Second 200-game pilot seed55611: .4975 CI [.4289,.5662] (margin +1.35). Pooled 400 games treated .49375 (194W/199L/7D,
CI ~[.445,.543]) vs liveness-proven live dose -> current narrow BUILD_CARD-only treatment is flat at 400-game power.
Not closure: broaden live treatment to STANDARD_ACTION/PERFORM_BLUE_ACTION menus with plan-key mapping (STD id,
BLUE id after STOP on standard menu, ADV->STOP), then rerun paired outcome/repeated-planner intermediate and a fresh
cheap pilot; diagnose opponent-continuation/applyOn completion mismatch and maxActions depth.


### 0a-progress L1570: live-state phantom-opponent bug fixed; corrected diagnostics weaker

- Root bug: planRound unconditionally ran preparePhase (extra opponent policy action) before our first action. Fine for
  phase-entry fixtures, wrong for live decision snapshots (our turn). Added prepareOpponentEntry flag: live paths false,
  fixture diagnostics true. Post-fix: fixtures 3/3; audit20c dose 356/900 (~40%) choices differ; ullroundout 64/40/2/2:
  repeated all +0.0046 CI[-.0153,.0244], changed n33 +.0080 CI[-.0271,.0431], first-diff n15 +.0654 CI[.0066,.1241],
  full leaf +.0108 CI[-.0063,.0280], first +.0110 CI[-.0092,.0313]; ullroundact 36 decisions/18 games: changes actual
  9/36, beats myopic 16/36 meanDelta +.0362. Earlier L1565-L1569 numbers computed with phantom entry action are inflated.
- Next: fresh-seed 128 outcome + fresh 200-game live pilot (fixed state + broadened live scope), then diagnose planner
  fidelity/leaf conversion gaps. Mechanism OPEN.


### 0a-progress L1571: pending opponent turn gap + pending handling; full-game sample noisy

- Corrected-state broad-scope pilot seed55612 flat: .500 CI [.4314,.5686], margin -2.085, 0 failed (681s); audit
  seed55704 diff 179/400.
- 23/64 (36%) snapshots had opponent already-queued async nextTurn (BUILD 19, SKIP 2, DISCARD 2); probe cleared
  nextTurns and lost the committed action. Live planner now extracts/applies opponent pending turns via real
  TurnProcessors on planning copies, logs `[ROUND-PLANNER-PENDING]`, fail-safes exceptions to normal search.
- pending64 seed424243 (64/40/2/1): full +.0176, first +.0243, repeated -0.0022 (16/57), predMinusActual +.0624.
- togame16 seed424244 (16/12/2/1, 575s): 14 compared; full -0.496 CI[-1.499,.506], repeated -.229 CI[-1.283,.826],
  pointMargin -9.93 CI[-29.99,10.13]; first changed only 2/14 rows (both negative). Row full-game swings +66..-84
  points -> sample far too small; live 200-game is the actual full-game measure. Repeated later overrides on same-first
  rows were -0.0167 CI[-.0293,-.004] in L1570 sample -> run filter diagnostics (BUILD/phase3/ADV-only) next.
- Next: pilot200d with pending handling; then diagnose/repair planner fidelity and leaf conversion. Mechanism OPEN.


### 0a-progress L1572: pending-aware pilot .55 CI crosses 0; filter diagnostics null; depth probe running

- Pending-aware live treatment seed55613 200 games (714.6s, 0 failed): 109W/89L/2D .55 CI [.4808,.6174], avg points
  90.05 vs 92.09 (-2.04). Pending log >5200 hits, planner >10300 hits (~51.5/game), 0 errors. Pooled with pilot200c
  .525 CI ~[.476,.574] -> still no confirmed strength; not closure.
- Repeated-arm filters (seed424246, 48/32/2/1, 44 compared): base repeat -0.0113; build +0.0005; phase3 -0.0073;
  ADV-only -0.0125; skipFirst -0.0058; all CI cross 0 -> no scope rescue; later overrides still flat/negative.
- Note: first filter run had PowerShell argv split at dot -> invalid (properties not passed); reran quoted valid.
- Depth probe depth2 vs depth3 small sample (18 decisions): similar (+.0305 vs +.0336), 36-decision depth2/3/4 running.
- Depth probe 36/18/1 done (L1573): d2 beats 16/36 mean +.0362 52.8s; d3 18/36 +.0362 98.4s; d4 18/36 +.0304
  356s valueCalls19613 -> depth not the missing link; keep default 2. Next test planner action-application live-completion
  parity and PICK_PHASE planner dose/impact.


### 0a-progress L1574: once-per-round flat; live phase pick differs from planner in 60% of states

- liveCompletion planner parity neutral -> reverted. oncePerRound live pilot200e seed55614: 100/100 .500 CI [.4314,.5686],
  margin +0.815, 0 failed, 349.7s (half runtime). Pooled with pilot200d 209/189/2 .525 over 400, unconfirmed.
- fullround with actual phase captured (48 states/24 games): planner own phase differs from live actual choice 29/48
  (60.4%), planner vs myopic 3/48, actual vs myopic 27/48. PICK_PHASE was never overridden by live treatment so far;
  phase planner is the largest untested locked-bet lever. ProbeState hidden-draw ordering bug noted: determinize before
  setupState. Next implement live phase planner + audit dose/time. Mechanism OPEN.


### 0a-progress L1575: live PICK_PHASE full-round planner wired; 57% dose in audit

- New default-off `roundPlannerPhase` flag (separate from action planner): evaluate each legal own phase by mean
  full-round plan value over legal opponent phases (CRN, determinize-before-setup), pick best; fail-safe. Fixed
  probeState determinize-before-setup hidden-draw ordering.
- Audit smoke 5 games seed55706 (audit on): >100 phase hits, 57/100 differ from normal search, 0 errors, 104.4s.
  100-game phase-only cheap pilot seed55615 now running.


### 0a-progress L1575b: pending nextTurn leak found -> LEAK/CONFOUNDED, neutralized

- Opponent pending nextTurn is internal async-engine state never in public observation; L1571-L1574 action-planner
  use peeked committed opponent action. Reclassify pilot200d (.55) and pilot200e (.50) as LEAK/CONFOUNDED; pilot200c
  (.500 pre-pending) is the only fair corrected-state action pilot so far. plannerPick now clears nextTurns and does
  not inspect opponent pending; dormant pending code unused. `roundPlannerPhase` path never reads it (fair).


### 0a-progress L1576: phase planner runtime fix -> policy-sampled opponent scenario

- Uniform opponent marginalization over all legal phases was >15min for 100 games (timeout exit143, no output); not
  evidence. Optimized `choosePhaseIndex` to K=1 opponent phase sampled from opponent's PICK_PHASE policy on a
  determinized public-info world (CRN across own candidates; P2 direction; `roundPlannerPhaseSamples` default 1).
  Fair phase-only smoke 20 games seed55616: 78.9s, 0 failed, >300 hits, 11W/9L .55 / +1.8 margin (tiny).
  Audit 5 games seed55707: 31.4s, planned=2 vs normal=4 differences observed, 4W/1L (+21.4 tiny), 0 errors.
- 150-game fair phase-only pilot seed55617 running in background. Mechanism OPEN; no strength claim yet.


### 0a-progress L1577: live phase-only planner harms -7.1 pts (.4333, 150 games); phase replacement reduced-prototype failed

- Fair phase-only treatment (K=1 policy-sampled opponent scenario, pending neutralized, action planner OFF) seed55617:
  65W/85L .4333 CI [.3567,.5133], avg points 84.93 vs 92.03, margin -7.093, 0 failed, 435s (150 games).
- Post-mortem: planner phase pick differs from live 57-60% and systematically replaces deployed phasePlayout with a
  weaker reduced evaluator (maxActions2, policy opponent, K=1 sample, critic leaf): live picks phase5 12/48 vs planner
  2/48, phase4 live1 vs planner8. Leaf/continuation undervalues draft/hand vs immediate income/build. Closes only live
  phase-replacement treatment, not mechanism. Next: completeness audit §0a + improve continuation/leaf/model, or use
  planner only where one-ply lacks cross-phase lookahead. Mechanism OPEN.


### 0a-progress L1578: clean fair paired probe + build-only fair pilot

- Fair64 (seed424248, 64/40/2/1 worlds1, pending neutralized): first +.0104 CI[-.0087,.0294], repeated +.0097
  CI[-.0258,.0451], full +.0185 CI[-.0108,.0478], pointMargin +.0517; strata: BUILD n39 first+.0059/repeat+.0103/
  full+.0212; BLUE n15 first-.0071/repeat-.0196/full-.0149; STD n3 ~0; ADV n1 positive.
- Added fail-loud `roundPlannerTypes` live scope; fair BUILD_CARD-only 200-game pilot seed55618 running (expected
  cross-phase build synergy scope, dropping harmful phase3 overrides). Mechanism OPEN.


### 0a-progress L1579: fair build-only pilot flat; 4th fixture green; next change ranking/leaf not scope

- Fair BUILD_CARD-only live treatment seed55618 200 games (305s, 0 failed): 99W/100L/1D .4975 CI [.4289,.5662],
  avg points 89.63 vs 91.385, margin -1.755. Fair broad pilot200c .500; fair paired leaf BUILD weak positive but live
  null. Phase K=1 harm -7.09. Fixture 4 reverse order green (4/4).
- Conclusion: scope/depth flags don't convert critic-leaf gains into live wins. Next structural lever: P4/P5 sequence
  ranking/critic disagreement or outcome-aligned planner objective/continuation; keep mechanism OPEN.


### 0a-progress L1580: phase-2 bonus action modeled before regular build; fixture 5 green

- Planner actionCandidates now includes optional phase2 BONUS (`PickExtraBonusSecondPhase`) when caller has OR_MC/OR_CARD
  slot; solver applies via real processor and can then build regular slot; live STOP maps to bonus turn. Fixture 5
  green (5/5). Fair64b seed424248: n57 first +.0156 CI[-.006,.0372], repeat +.0137 CI[-.0222,.0497], full +.0144
  CI[-.0139,.0426]; one BONUS plan; no live claim. Mechanism OPEN.


### 0a-progress L1581: P5 spread null; P4 gap-gate >0 positive paired intermediate

- Added ensemble leaf stats (`stateSymmetricStats`) and planner capture fields score/spread/gap/myopic.
- P5 seed424249 n57: spread doesn't predict regret (corr first .051, mean .170, predMinusActual .054;
  high-spread not worse) -> no disagreement-penalty lever.
- P4: gap=planner-myopic corr first .296, mean .263; lowGap full -.0376, highGap first +.0213/full+.0084 but
  repeated -.0285. Gate gap>0 in probe/live: gate64 55 compared -> first +.0217 CI[.0036,.0399], full +.0256
  CI[.0069,.0442], repeated +.0024 CI[-.0186,.0234], pointMargin +.20/.145; BUILD n41 first+.0282/full+.0245;
  first-changed n18 +.0664/+.0728. Decision-level intermediate only; live fair gate pilot next. Mechanism OPEN.


### 0a-progress L1582: gated live pilot .47 CI crosses 0; fresh-seed replication running

- BUILD+oncePerRound+gateGap live seed55620 200 games (261s, 0 failed): 94W/106L .47 CI [.402,.539], avg points
  91.175 vs 92.21 (-1.035); hits ~7.5/game, 0 errors. Paired gate64 first/full positive did not confirm live; live
  behavior resembles repeated-gated (+.0024) not single-shot first/full. Fresh seed55621 replication launched.
  Mechanism OPEN.


### 0a-progress L1583: second gated seed positive .585; pooled .5275 CI crosses; third seed running

- seed55621 gated BUILD+oncePerRound+gate: 116W/82L/2D .585 CI [.5157,.6511], avg points 94.21 vs 88.12
  (+6.09), both seat directions positive, 0 failed 267s, hits ~8/game. Pooled with seed55620 (.47/-1.04):
  210W/188L/2D .5275, avg points +2.53; CI crosses .5, seed heterogeneity high (.115).
- Third seed55622 running. Gate64 paired intermediate positive agrees in direction. Mechanism OPEN.


### 0a-progress L1584: three seeds .515 pooled; fresh paired gate64b replicates; 4k gate prep

- Seed55622 98W/102L .49 CI [.4216,.5589], avg points 90.95 vs 93.005 (-2.055). 3-seed pool 308W/290L/2D
  .515 CI [.475,.555], avg +1.0pt, near-neutral/unpowered.
- Fresh paired gate64b seed424250 n54 first +.0156 CI[-.0128,.0439], full +.0218 CI[-.010,.0536], repeat +.0245;
  combined n109 gate64+gate64b first +.0187 CI[.002,.0354], full +.0237 CI[.0054,.042], BUILD n81 +.024/+ .025,
  first-changed n41 +.0496/+ .0533 (31/41 better); point margins cross 0.
- Next: pre-registered gated 4k swapped cell (2000/2000 seat order) to resolve 1-2pp effect; no adoption without
  fresh confirmation. Mechanism OPEN.


### 0a-progress L1585: 4k swapped confirmation cell pre-registered and launched

- Gate C:/ares/tmp/gates/roundplanner_gate_4k_l1585.json PASS (validated by ml/plan_gate.py; self-red-team PASS with
  pooled-.515/mixed-seed objection recorded). Runner enforces ARES_PLAN_GATE for >200 games.
- Running: 4000-game swapped-seat comparison (2000 each seat order), seed55630, treated AGENT BUILD_CARD-only +
  oncePerRound + gateGap>0, opponent AGENT_V2 same L1527 bundle, concurrency20, ~90min expected. Confirmation only;
  if CI includes .5 or below, close only this gated live treatment, mechanism remains OPEN. No adoption claim yet.


### 0a-progress L1586: 4k swapped cell null (.501375); gated live treatment closed, mechanism OPEN

- Gate PASS, 4000 games seed55630, 5315s, 0 failed, >32800 hits/~8.2 per game, 0 errors: 1985W/1974L/41D
  .501375 CI[.4859,.5169], avg 91.5045 vs 91.34825 (+.156), seats 998/2000 and 987/2000. Pooled 4600g ~.5032.
- Post-mortem: paired critic-leaf positive did not convert; paired point-margin CI already crossed zero; leaf is
  same-bundle margin critic proxy (maxActions2/policy opponent/one world), local plan gains noisy. Closes exact tested
  gated live treatment at powered 4k; mechanism OPEN per rule 6. Next must change ranking/outcome-aligned
  leaf/continuation (use paired point/terminal outcome or independent intermediate), not scope/threshold/depth retune.


### 0a-progress L1587: outcome-aligned terminal policy rollout rerank of top-3 root plans

- `rerankSecondRound` negative (seed424251 n56 first -.0424/full -.0095) -> off.
- `rerankTerminal` (top-3 root plan branches reranked by policy-play-to-GAME_END terminal margin/20):
  term64 seed424252 first +.0252/full +.0311, repeat +.0365, first-changed n14 +.1024; term64b seed424253
  first +.0179/full +.0421, BUILD full +.0567; pooled n110 first +.0217 CI[.0031,.0402], full +.0364
  CI[.0112,.0616], BUILD n79 first +.0268/repeat +.0355/full +.0450 all CI>0, first-changed n29 +.0822/+ .1026
  (17/29 better); point margins +.0818 CI crosses 0; pma +.0341.
- Live BUILD_CARD per-decision + rerankTerminal smoke 10g 36.2s 8/2, 0 failed; 200g fair pilot seed55641 running.
  Mechanism OPEN.


### 0a-progress L1588: terminal policy rollout rerank harms -10.38 pts live; one-round paired probe misleading

- Fair live BUILD_CARD per-decision + rerankTerminal seed55641 200g 382s 0 failed: 76W/121L/3D .3875
  CI[.3227,.4565], avg 85.645 vs 96.025 (-10.38), hits ~18/game, 0 errors; both seat directions harmed.
- One-round paired term64+term64b n110 was positive (first +.0217, full +.0364, BUILD +.045) but point
  margins crossed zero; terminal policy rollout uses weak policy both seats / one world, misprices long game and
  repeated application shifts strategy badly. Exact live treatment closed; mechanism OPEN. Next validate leaf
  changes on full-game/live continuation and improve planner opponent/continuation (strong opponent root search).


### 0a-progress L1589: stronger opponent root response (one-ply search) mixed paired

- `opponentRootSearch` uses OnePlySearch.choose for opponent response after root action only. rootopp64 seed424254 n61
  full +.0442 CI[.0041,.0843], pointFull +.2787, BUILD full +.0681; rootopp64b seed424255 n55 near zero/negative
  point; pooled n116 first +.0064 CI[-.0083,.0212], repeat +.0029 CI[-.020,.026], full +.0273 CI[.0031,.0516],
  pointFull +.112 CI[-.043,.267], BUILD n83 full +.0356 CI[.0029,.0683]. First/repeat (live behavior) flat; no live
  escalation. Mechanism OPEN. Next focus first-action conversion/completeness.


### 0a-progress L1590: hand-limit fixture 6 green

- Added phase4 -> hand limit fixture, planner finalState hand<=10; FullRoundPlanProbeFixtureTest 6/6 green. Correctness
  only; no strength claim. Remaining S7 edges: dummy-triggered, phase3 repeat, endgame cleanup, end-to-end execution.


### 0a-progress L1591: rerankLiveRound recursion hang fixed with planner reentrancy guard

- Live-round leaf playout called live agents -> AgentDecisionService -> planner re-entry -> exponential recursion
  (10-game smoke >2h/>22800 hits). Killed runaways; added ThreadLocal PLANNER_ACTIVE guard in chooseIndex.
- 6/6 fixtures green; fixed 3g smoke 37.4s 0 failed, no errors; 150g fair pilot seed55651 launched background.
  No strength claim; mechanism OPEN.


### 0a-progress L1592: reentrancy guard regression test

- Added @Timeout(30s) fixture executing chooseIndex with AGENT seats + rerankLiveRound, asserting nested planner
  calls are blocked by PLANNER_ACTIVE and live-round simulation path completes; fixtures 7/7 green. Closes the
  missing-test hole that allowed the recursive runaway smoke. No strength claim; mechanism OPEN.


### 0a-progress L1593: fixed rerankLiveRound live harm -5.09 pts; close leaf line, pivot to outcome objective

- Fair live BUILD_CARD + rerankLiveRound (per-decision, pending neutralized) seed55651 150g 444s 0 failed:
  62W/85L/3D .4233 CI[.3471,.5033], avg 89.427 vs 94.513 (-5.087), both seat directions harmed, hits ~18.7/game,
  0 errors. Regression test for reentrancy exists (7/7 fixtures).
- Closed exact live-round rerank treatment. Across L1577/L1586/L1588/L1593 all live planner treatments (margin-critic
  leaf / rerank / phase) failed; common issue is margin proxy objective + repeated receding-horizon reranking.
  Next: outcome/win-aligned planner objective using own-lineage outcome-target critic/utility; validate with true
  aScore; do not escalate margin-leaf variants. Mechanism OPEN.


### 0a-progress L1594: outcome critic trained; paired outcome-planner intermediate positive; live pilot running

- Gate outcome_value_l1594 PASS diagnostic_only; trained outcome_l1527ws_l1594 warm-start value_1 target outcome:
  AUC .9151 (>=.90), Brier .1165, calibration .5377/.5315, export check 4.4e-7. Own-lineage packs only.
- Planner terminal eval now outcome-utility-aware via OnePlySearch.plannerTerminalValue; fixtures 7/7.
- Paired outcome64+64b n110: first +.0057 CI[.0011,.0103], repeat +.0027 CI[-.0007,.0061], full +.0078
  CI[.0025,.0130], BUILD n77 first+.0080/repeat+.0053/full+.0106 all CI>0, first-changed n28 +.0226/+ .0257 (21/28);
  point margins cross 0 (win-aligned objective not margin).
- Fair 200g live pilot seed55671 (same outcome model both seats, BUILD_CARD per-decision) running background.
  No adoption/bundle change; mechanism OPEN.


### 0a-progress L1595: outcome-planner live pilot .465 CI crosses; fresh seed running

- Outcome model both seats + BUILD_CARD planner per-decision seed55671 200g 267s 0 failed: 93W/107L .465
  CI[.397,.534], avg 85.68 vs 89.265 (-3.585), hits ~17.5/game, 0 errors. Paired outcome n110 positive (first+.0057,
  full+.0078, BUILD+.008/+.0106, firstChanged 21/28) but live unconfirmed; fresh seed55672 running.
  No adoption/bundle change; mechanism OPEN.


### 0a-progress L1596: outcome-planner 2 seeds pooled .4875; isolate planner-only outcome leaf next

- seed55672 101W/97L/2D .51 CI[.441,.578], avg 88.17 vs 86.19 (+1.98); pooled with seed55671 194W/204L/2D .4875
  CI~[.4385,.5365], avg -0.80pt. Paired outcome n110 positive but live unconfirmed at 400g.
- Confound noted: single outcome model replaced L1527 margin trio on both seats, changing baseline search critic;
  exact treatment closed. Next load outcome critic as planner-only leaf (normal search stays L1527 margin trio).


### 0a-progress L1597: planner-only outcome leaf (baseline margin trio preserved); paired + point positive; live pilot running

- New plannerOutcomeModel/outcomeLeaf flags load outcome critic only for planner leaf/terminal utility; normal search
  stays L1527 margin trio both seats. Fixtures 7/7; smoke 10g 23.6s 0 failed, targets confirmed.
- Paired seed424262 n56: first +.0036 CI[-.0007,.0079], repeat -.0040 CI[-.012,.004], full +.0066 CI[-.000,.0132],
  pointFull +.1786 CI[.0278,.3293] positive, firstChanged n13 +.0153/+ .0157 (10/13 better).
- Fair 200g live pilot seed55681 running background. Mechanism OPEN; no adoption/bundle change.


### 0a-mentor-review L1598: GPT-6 Luna verdict and next priorities

- Verdict: full-round mechanism OPEN; closed only tested live treatments: L1577 phase K=1 (-7.09), L1586 gap-gated
  margin 4k null .501375, L1588 terminal-policy rerank harm -10.38, L1593 live-round rerank harm -5.09,
  L1595-L1596 single-outcome-model-both-seats confounded pooled .4875. Correction: L1588 actually ran margin/20
  (outcomeLeaf flag off/plannerOutcomeModels empty), so it was policy-continuation rerank, not pure outcome terminal.
- Paired leaf gains are mostly predictor deltas, not observed aScore; point-margin at stretched horizon not win
  evidence; winner's curse, receding-horizon mismatch, continuation/opponent mismatch remain candidate breaks.
- Planner-only outcome leaf is right isolation (baseline L1527 margin trio preserved) but single critic not judge;
  finish L1597, report aScore/CI/seat strata/hits/errors; no post-hoc threshold/scale variant; no outcome trio yet;
  no P3/P4/P6 until planner quality independently demonstrated.
- Next: (1) finish/classify L1597; (2) cheap independent full-game forced-first-action conversion diagnostic on fixed
  own-lineage states (same determinized world baseline vs planner first action, both seats same continuation to
  GAME_END, observed win/draw/loss/aScore, preselect strata, cluster uncertainty at game/seed, no 4k from leaf alone);
  (3) S7 fixtures/completeness: draw-open, dummy-triggered, phase3 repeat, endgame cleanup, live-vs-plan execution,
  payment/input affordability, hidden-nextTurn sentinel.
- Checklist: P0 PARTIAL/OPEN; P1 PARTIAL; P2 PARTIAL; P3 TODO; P4 PARTIAL (L1597 outcome leaf open diagnostic);
  P5 DONE negative; P6 TODO; P7 PARTIAL; S1/S2/S5 DONE (with caveats); S3/S4/S6/S7/S8 PARTIAL; C1-C3 DONE with
  strict separation of predictor leaf vs actual margin vs observed aScore.


### 0a-progress L1599: planner-only outcome leaf live pilot .5725 positive (one seed); replicate

- seed55681 fair 200g 404s 0 failed: 113W/84L/3D .5725 CI[.5032,.6391], avg 93.875 vs 88.48 (+5.395), seats
  60/100 first, 53/100 second, hits ~17.5/game, 0 errors. L1527 margin trio normal search both seats preserved;
  only planner leaf/terminal uses outcome critic.
- Paired outcomeleaf64 n56 direction positive (pointFull +.1786 CI[.0278,.3293], 10/13 firstChanged better).
- Mentor L1598: not enough for adoption/4k; single seed/critic. Fresh seed55682 replication running; next full-game
  forced-first-action conversion diagnostic + S7 completeness fixtures. Mechanism OPEN.


### 0a-progress L1600: outcome-leaf replication .49; pooled 400 .53125 unconfirmed; pivot to observed full-game conversion diagnostic

- seed55682 200g 458s 0 failed: 97W/101L/2D .49 CI[.4216,.5588], avg 88.965 vs 91.33 (-2.365). Pooled with L1599:
  210W/185L/5D .53125 CI~[.482,.580], avg +1.52pt; heterogeneous seeds, underpowered; no 4k/adoption.
- Following mentor L1598: implement independent full-game forced-first-action conversion diagnostic (observed
  win/draw/loss/aScore, same continuation both arms, game-level clustering) and S7 fixtures; predictor leaf alone
  never licenses scaling. Mechanism OPEN.


### 0a-progress L1601: observed full-game forced-first-action diagnostic implemented; small calibration + 24-changed run

- Added firstOnly/changedOnly to fullroundout toGame: actual vs planner first action to GAME_END with same live-search
  continuation, observed margins/win utility, dense changed-decision capture. Fixtures 7/7 green.
- gameconv12 12 decisions/10 compared (184s, toGame): only 3 changed (row1 BUILD win+11 -> ADV loss-37; rows6/10
  same win sign, margins +39->+15, +17->+18); actual 7/10 wins vs planner 6/10; firstMeanDelta -.10,
  firstMarginDelta -7.1. Too small; pipeline verified. 24 changed-decision run running background.
- No strength claim; mechanism OPEN.


### 0a-progress L1602: independent full-game forced-first-action diagnostic (n23): positive direction, 3 flips, underpowered

- gameconv_changed24 seed424271 toGame firstOnly+changedOnly outcomeLeaf/plannerOutcomeModel, 30 games, 359s:
  actual 13W/10L aScore .5652 margin +7.609; planner 14W/1D/8L aScore .6304 margin +15.348; paired aScore
  +.0652 SE .0652 CI[-.0626,.1930], margin +7.739 SE4.849 CI[-1.77,17.24]; flips row12 L->W, row18 L->W, row17
  W->D; other20 same outcome. Too small/CI crosses 0, but observed direction matches L1597 seed55681 .5725 and
  paired predictor; no 4k/adoption. Next S7 completeness fixtures + larger predeclared validation. Mechanism OPEN.


### 0a-progress L1603: draw-open fixture 8/8 green

- Added phase1 SolarTrapping draw -> phase2 ResearchOutpost build fixture through real engine; suite 8/8 green.
  Closes S7 draw-open gap; remaining dummy/repeat/endgame/live-vs-plan/payment-input/hidden-nextTurn sentinel.
  Correctness only; mechanism OPEN.


### 0a-progress L1604: phase-3 double-activation fixture 9/9 green

- Added CityCouncil + PHASE_3_UPGRADE_DOUBLE_REPEAT fixture: planner activates active card twice with extra activation,
  draws 2 cards; suite 9/9 green. Closes S7 phase3 repeat gap; remaining dummy/endgame/live-vs-plan/payment-input/
  hidden-nextTurn sentinel. Correctness only; mechanism OPEN.


### 0a-progress L1605: hidden-nextTurn sentinel fixture 10/10 green

- Added planner world observer hook + fixture with opponent queued SkipTurn: normalized world has no nextTurns, live
  game pending untouched; guards hidden-pending leak. Suite 10/10 green. Remaining S7 dummy/endgame/live-vs-plan/
  payment-input. Correctness only; mechanism OPEN.


### 0a-progress L1606: dummy-triggered phase fixture 11/11 green

- Added dummy hand [2], players choose phase3 -> triggered {2,3}: planner builds ResearchOutpost in dummy phase2.
  Suite 11/11 green. Closes S7 dummy gap; remaining endgame/live-vs-plan/payment-input. Correctness only; mechanism OPEN.


### 0a-progress L1607: phase-5 draft planner bug fixed; dummy fixture covers dummy2+phase2+income+draft; 11/11 green

- Found real planner bug during harder dummy fixture: runDraft mutated revealed pool while passing cumulative chosen
  picks to HandCardDecisions.build -> IllegalArgumentException on second discard -> advancePhase null -> planner
  returned null for any round reaching phase 5 draft. Fixed to engine contract (fixed pool, subtract chosen once);
  upgraded dummy fixture to picks me=4/opp=5 (dummy2 build + phase4 income + phase5 draft) asserting kept draft card.
  Added opt-in debugExceptions trace. Suite 11/11 green. Earlier live pilots may have had silent no-op planner on draft
  rounds; log planner-null/draft rates in future diagnostics. Remaining S7 endgame/live-vs-plan/payment-input.
  Correctness only; mechanism OPEN.


### 0a-progress L1608: discount/payment affordability-shift fixture 12/12 green

- Added BuildingIndustries (6 MC, +2 steel income -> 4 MC building discount) phase1 -> DevelopmentCenter (7-4=3)
  phase2 fixture; planner builds both leaving MC 0. Suite 12/12 green. Closes S7 payment/input affordability gap;
  remaining endgame cleanup, live-vs-plan execution equality. Correctness only; mechanism OPEN.


### 0a-progress L1609: endgame cleanup fixture 13/13 green

- Added phase3 near-endgame fixture (oceans+oxygen max, temp 1 step left, MC20, mcIncome10, 13-card hand): planner
  takes SP_TEMPERATURE STD:8, boundary reaches GAME_END with MC6 and hand13 (no phase4 income or SELL_EXTRA_CARDS).
  Suite 13/13 green. Closes S7 endgame cleanup gap; remaining S7 live-vs-plan execution equality. Correctness only;
  mechanism OPEN.


### 0a-progress L1610: live-vs-plan execution equality fixture 14/14 green; S7 checklist complete

- Added live-vs-plan fixture: roundPlanner chooseIndex matches plan first action; planner applyOn afterstate equals
  live async buildProject -> BuildGreenProjectTurn processor afterstate (MC3 heat6 steelIncome2 played/ hand).
  Suite 14/14 green. Mentor S7 checklist complete (synergy/skip/draw-open/phase2 slots/phase3 repeat/dummy/endgame/
  hand limit/affordability/hidden-nextTurn/live-vs-plan). Next: independent observed full-game validation with fixed
  draft code, predeclared sample/strata; no adoption/4k from predictor leaf. Mechanism OPEN.


### 0a-progress L1612: observed conversion replication seed424272 positive direction, underpowered; pooled 55 rows +4.55pp CI crosses 0

- gameconv_changed36 seed424272, 45 games, 263s, fixed draft: 32 compared (25 changed-delta); actual .4375/margin -6.25;
  planner .4688/margin -3.25; paired aScore +.0312 SE .0708 CI[-.1075,.1700], margin +3.0 SE5.77 CI[-8.31,14.31];
  5 flips (3 L->W,2 W->L); phase strata mixed (p1 +.167, p2 -.167, p3 +.125). 7 rows changed-key but zero delta due
  to per-world planner action matching actual. Pooled with L1602 (n55): aScore +.0455 SE.049 CI[-.0506,.1415]; changed
  subset n40 +.0625 CI[-.0697,.1947]. Direction replicates but unpowered; no 4k/adoption. Next: fresh-seed conversion
  accumulation with fixed draft, keep evaluation separated. Mechanism OPEN.


### 0a-progress L1613: observed conversion seed424273 positive; pooled 3 seeds n94 +5.32pp CI[-.026,.132], still unpowered

- gameconv_changed48 seed424273, 60 games, 329s, fixed draft: 39 compared (24 changed-delta); actual .5000/margin
  +3.41; planner .5641/+7.36; paired aScore +.0641 SE .0692 CI[-.0715,.1997], margin +3.95 CI[-4.22,12.12]; 8 flips
  (5 L->W,2 W->L,1 D->L); phase1 0, phase2 +.25, phase3 -.214. Pooled 3 seeds n94: actual .4947 -> planner .5479,
  aScore +.0532 SE .0404 CI[-.0259,.1323]; changed subset n64 +.0781 CI[-.0378,.1941]. Direction 3/3 seeds positive,
  CI still crosses 0; no 4k/adoption. Next: fresh-seed accumulation/predeclared powered comparison. Mechanism OPEN.


### 0a-progress L1614: observed conversion seed424274 positive; pooled 4 seeds n139 +4.32pp CI[-.022,.108]; next live pilot post-draft-fix

- gameconv_changed48b seed424274, 60 games, 335s: 45 compared (29 changed-delta); actual .5333/margin -1.69; planner
  .5556/+1.31; paired aScore +.0222 SE .0594 CI[-.0941,.1386], margin +3.0 CI[-6.72,12.72]; 7 flips (4L->W,3W->L).
  Pooled 4 seeds n139: actual .5072/margin+0.23 -> planner .5504/+4.28, aScore +.0432 SE.0333 CI[-.0221,.1084];
  changed subset n93 +.0645 CI[-.0328,.1619]. Direction 4/4 positive, CI still crosses 0 narrowly; no 4k/adoption.
  Next: fresh 200-game live pilot post-L1607 draft fix (prior live pilots pre-fix); keep predictor vs observed separate.
  Mechanism OPEN.


### 0a-self-audit L1615 (24h mandate): reduced prototype maxActions=2 + unclustered SE; stop seed farming, complete depth/opponent then evaluate

- Diagnosed drift: after S7 green (L1603-L1611, incl. real draft bug L1607), L1612-L1614 repeated fresh-seed
  observed conversion on the same reduced planner; 80/139 (57.6%) pooled plans have exactly 2 own actions and none
  exceed 2 (default ares.fullround.maxActions=2 truncates lookahead, policy continues the round; root opponent one
  policy action; single outcome critic is both guide and leaf). Row-level SE ignored game/seed clustering; per-game
  flips -99..+87pt; pooled n139 +4.32pp CI[-.022,.108] is not powered.
- Plan changes: (a) instrument/quantify cap-hit + continuation counts, add >=3-own-action multi-phase fixture,
  compare maxActions=2 vs 4/6 on paired L1527 states, then implement full-round dynamic action budget; (b) real
  opponent continuation model (one-ply/policy mixture) and sensitivity check; (c) store game/seed id, report
  clustered game/seed CIs; no more identical maxActions=2 seeds, no live pilot/4k on reduced config.
- Rules persisted in AGENTS.md: row/gate must declare planner completeness config and REDUCED label; no
  mechanism claim from S7 green or cap-limited plans; fix binding reduced feature before more seeds; clustered CI.
- Avoided assumptions/falsifiers: cap represents full planner (falsify via cap-hit/length sensitivity), row-SE valid
  (falsify via cluster CI), single critic unbiased judge (falsify via observed aScore divergence).
- Single next action: depth-cap diagnostic + >=3-action fixture + paired maxActions=2 vs 4/6. Mechanism OPEN.


### 0a-progress L1617: live depth audit — maxActions=2 binding in 75.6% of live planner calls (2040/2700 cap-hit; mean own actions 1.574)

- 100-game live audit seed55683 plannerout_depth100 (243s, 0 failed): calls=2700, capHitPlans=2040 (75.6%),
  atCapPlans=1641 (60.8%), meanOwn=1.574; reduced-config aScore .435 CI[.342,.533] margin -6.6. Confirms
  default maxActions=2 truncates most live plans; prior 4-seed conversion rows described this reduced prototype,
  not full mechanism. Next: maxActions=4/6 runtime + paired sensitivity on same states, then full-round budget.
  Mechanism OPEN; no scaling/adoption.


### 0a-progress L1618: exhaustive depth4 intractable (>20min/20g); branchK pruning implemented, 16/16 green, depth4/K2 10g smoke running

- maxActions=4 exhaustive 20-game smoke timed out at 1200s (500 planner calls logged, capHit 209/500, atCap 128,
  meanOwn 2.236, 6.9M apply-RNG hits). Added branchK top-K immediate-action pruning in solvePlanner
  (pruneActionCandidates; default branchK=0 exhaustive); fixture extends 3-action plan to branchK=2; 16/16 green.
  Launched 10g maxActions=4 branchK=2 smoke seed55683. No strength/adoption claim; REDUCED config; mechanism OPEN.


### 0a-progress L1619: depth4+branchK2 tractable (20s/10g; cap-hit 36.5%); depth6/K2 smoke next

- plannerout_depth4k2_10 seed55683 10g maxActions=4 branchK=2: 20.3s exit0, 0 failed; aScore .6 CI[.31,.83]
  margin -6.0 (10-game subset, no strength claim); calls=200 capHitPlans=73 (36.5%) atCapPlans=43 (21.5%)
  meanOwn=2.085 vs depth2 exhaustive 75.6%/60.8%. Pruning makes depth4 ~40x faster than exhaustive depth4 and
  faster than exhaustive depth2; cap-hit still 36.5%, depth4 not fully sufficient. Next maxActions=6/K2 smoke +
  paired first-action/quality sensitivity. REDUCED config; mechanism OPEN.


### 0a-progress L1620: depth6+branchK2 10g smoke 55s, atCapPlans 8.5%, meanOwn 2.765; 100g same-seed diagnostic next

- plannerout_depth6k2_10 seed55683 10g maxActions=6 branchK=2: 55.4s exit0, 0 failed; calls=200 capHitPlans=64
  (32.0%), atCapPlans=17 (8.5%), meanOwn=2.765 vs depth4/K2 21.5% atCap / 2.085 and depth2 60.8% / 1.574.
  Tractable (~2.7x depth4 per wave); tiny aScore .7 no strength claim. Next: 100-game same-seed depth6/K2 diagnostic
  vs L1617 depth2; paired first-action sensitivity; REDUCED config; mechanism OPEN.


### 0a-progress L1621: depth6/K2 100g same-seed diagnostic .515/margin+1.18 vs depth2 .435/-6.6 (unpaired); atCap 12.2%; conversion diagnostic next

- plannerout_depth6k2_100 seed55683 100g maxActions=6 branchK=2: 273.3s exit0 0 failed; 51W/48L/1D aScore .515
  CI[.418,.611] margin +1.18 (same seed as L1617 depth2 .435/-6.6 but trajectories diverge, unpaired, n=100 wide CI
  — no strength claim). calls=2800: capHitPlans=928 (33.1%), atCapPlans=342 (12.2%), meanOwn=2.707; depth6/K2
  tractable and sharply reduces final-plan cap truncation. Next: observed full-game conversion on depth6/K2 fresh
  seed424275; paired first-action sensitivity metadata; REDUCED config; no adoption/4k. Mechanism OPEN.


### 0a-progress L1622: depth6/K2 observed conversion negative (42 rows: actual .5595 vs planner .4762, diff -.0833 CI[-.1885,.0218], margin -3.38); diagnose root pruning/leaf

- gameconv_depth6k2_changed48 seed424275, 60 games, 384s, fixed draft: 42 compared (24 changed); actual .5595/+11.45;
  planner .4762/+8.07; aScore -.0833 SE.0537 CI[-.1885,.0218], margin -3.381 CI[-14.68,7.92]; 6 flips (1 L->W,
  4 W->L,1 W->D); strata all negative; own-action distribution up to 6 actions. CI crosses 0, n42 single seed; not
  closure but contradicts depth2 positive-direction pool. Candidate causes: branchK=2 immediate-eval pruning at
  root/every node discards long-horizon actions; single-critic leaf overoptimism at depth6; seed variance. Next:
  root-unpruned/rootK diagnostic knob + paired first-action change check; no adoption/4k. Mechanism OPEN.


### 0a-progress L1625: root-exhaustive depth6/K2 seed424276 positive +.1818 aScore (row-level CI[.050,.314], 9L->W/1W->L); add gameIndex, replicate clustered

- gameconv_depth6k2rootx_changed48 seed424276, 60g, 337s: 44 compared (26 changed); actual .4659/+2.02 ->
  planner .6477/+12.23; aScore +.1818 SE.0672 CI[.0501,.3135], margin +10.20 CI[2.68,17.73]; 10 flips (9L->W,
  1W->L); own actions up to 6; strata p1 +.40, p2 +.118, p3 0; predMinusActual +.206. Supports L1623 root-pruning
  hypothesis; single seed n44 row-level CI, not adoption. Added gameIndex to OutRow JSON for game-clustered CIs;
  16/16 green. Next: fresh-seed replication seed424277 with clustered bootstrap; mechanism OPEN.


### 0a-progress L1626: root-exhaustive seed424277 negative (-7.95pp, 9 game clusters CI[-.167,0]); found maxPerGame per-phase bug, fixed total/game; run 48 independent games next

- gameconv_depth6k2rootx_b48 seed424277: 44 rows/9 games; actual .5227/-1.07 -> planner .4432/-6.30; aScore -.0795
  row-level CI[-.18,.021], margin -5.23; 6 flips (1L->W,1W->D,4W->L); all strata negative. Game cluster bootstrap
  9 clusters: aScore -.0808 CI[-.1667,0], margin -5.30 CI[-13.48,1.17]; 6/9 games 0, 3 negative, 0 positive.
  Pooled row-level with L1625 n88 +.0511 CI[-.036,.138] but L1625 missing gameIndex and only ~9 clusters; L1625
  +.1818 did not replicate. Fixed diagnostic maxPerGame to total rows/game (was per phase -> up to 6 rows/game,
  stopping at ~9 games); 16/16 green. Next: fresh-seed perGame=1 48 independent games with gameIndex cluster CI.
  Mechanism OPEN.


### 0a-progress L1627: independent-game perGame=1 conversion negative (43 games: actual .6744 -> planner .6047, -6.98pp; ADV 11/43 mean -.455); prior row-level pools invalid; controlled depth2 baseline next

- gameconv_depth6k2rootx_c48pg1 seed424278, perGame=1, 43 rows/43 games, 469s: actual 29W/14L .6744/+18.42;
  planner 26W/17L .6047/+9.56; aScore -0.0698 CI[-.221,.082], game-cluster bootstrap CI[-.209,.070]; margin
  -8.86 CI[-20.5,2.78]; 11 flips (4L->W,7W->L). ADV planner 11/43 rows mean -.455 vs non-ADV +.0625; 5 of 7 W->L
  flips are planner ADV skipping phase2 build. Pooled L1626+L1627 52 game clusters equal-game mean -0.0731
  CI[-.197,.051]. L1625 positive unreplicated; L1602-L1614 row-level CIs used perPhase sampling (~9 games/seed) and
  are invalid as precise evidence. Failure link: leaf mis-ranks phase2 builds vs skip / deep pruning / action-budget
  asymmetry. Next: controlled depth2 exhaustive perGame=1 seed424279; no scale/4k. Mechanism OPEN.


### 0a-progress L1628: depth2 exhaustive perGame=1 47 independent games neutral aScore 0.0000 (margin +7.43 CI crosses 0), no ADV pathology; depth6/K2 negative isolated to deeper pruning/leaf

- gameconv_depth2_pg1_48 seed424279, 47 rows/47 games, 478s: actual 28W/19L .5957/+2.06; planner 28W/19L
  .5957/+9.49; aScore diff 0.0000 CI[-.133,.133], margin +7.43 CI[-2.07,16.92]; cluster bootstrap (47 games)
  aScore -.0002 CI[-.128,.128], margin +7.42 CI[-2.15,16.70]; 10 flips (5L->W,5W->L); planner ADV 4/47 mean 0
  vs actual 2/47, non-ADV 0 (no ADV pathology). Depth6/K2 root-exhaustive negative remains; suspect deeper
  branchK=2 pruning/leaf distortion; next depth3 exhaustive speed smoke to separate pruning from horizon. No scale/4k;
  REDUCED config; mechanism OPEN.


### 0a-progress L1630: depth3 exhaustive perGame=1 20 independent games +10pp aScore CI[-.10,.30], margin -6.4 CI crosses 0; 4 flips; no ADV pathology; policy-prior pruning next

- gameconv_depth3x_pg1_24 seed424280, 20 rows/20 games, 216s: actual 10W/10L .500/+6.55 -> planner
  12W/8L .600/+0.15; aScore +.100 CI[-.096,.296], cluster CI[-.10,.30]; margin -6.40 CI[-22.69,9.89]; 4 flips
  (3L->W,1W->L); plannerADV 3/20 mean +.333, nonADV +.059; own actions up to3. Tiny n, no verdict; depth3 exhaustive
  no harm unlike depth6/K2 root-exhaustive -> suspect deeper immediate-eval branchK pruning. Next: policy-prior
  ranking for branchK using NeuralPolicy.probabilities; test depth6/K2/root-exhaustive policy-pruned. No scale/4k.
  Mechanism OPEN.


### 0a-progress L1633: policy-prior branchK pruning clearly negative on 37 independent games (-13.51pp aScore, cluster CI[-.243,-.027], all 5 flips W->L); stop policy pruning; test margin-critic branch ordering next

- gameconv_depth6k2rootxpol_pg1_40 seed424281 perGame=1: 37 rows/37 games; actual 21W/16L .5676/+4.54 ->
  planner 16W/21L .4324/-5.43; aScore -.1351 CI[-.2468,-.0235], cluster CI[-.2432,-.0270]; margin -9.97
  cluster CI[-15.784,-4.811]; 5 flips all W->L (2 ADV, 3 build->build); ADV 3/37 mean -.667, non-ADV -.088. Policy
  prior pruning does not fix and worsens harm; deeper K=2 pruning distorts search. Next: margin-critic
  (`stateSymmetricValue`) branch ordering in pruneActionCandidates (outcome critic only terminal leaf), then
  independent perGame=1 conversion. No adoption/4k; REDUCED config; mechanism OPEN.
