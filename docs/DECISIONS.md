# DECISIONS — every choice a player makes, and how VALUE decides it

Written from scratch (owner, 27/11) after the clean-room line showed that the failure was **not** in VALUE but in
**how VALUE was asked**. The axiom: a value trained on the games of any two players carries a real signal; `argmax` over
it must beat the player that generated the data. So every decision below is specified as *how the value is applied*, not
as a heuristic to hand-code.

## 0. The four laws

1. **V is a state evaluator.** A decision is `argmax_candidate V(afterstate(candidate))` against `V(now)` for "do
   nothing". Nothing else is a decision: no thresholds built into the menu, no special-case rules.
2. **The afterstate must be the real one.** Every effect the candidate triggers must be applied on the copy — placement,
   payment, on-built inputs, the opponent's forced reaction. A stub is worse than no search: it feeds the value a state
   the game will never reach. (Measured: the simulated build resolved placement with the first menu entry, and the whole
   line concluded "cards do not pay".)
3. **Delayed effects need a projection, not a label.** If the candidate's value is realised later (a phase, a card's
   future income), comparing the state right after the label change is comparing two nearly identical states. Project
   into the effect (play the phase out; read the value at the next decision) and compare there. (Measured: phase by
   label = uniform 20/20/20/20/20; phase by playout = +5.9.)
4. **Act only above a margin.** The value has error; an action whose gain is inside that error is a coin flip. Compare
   `V(after) - V(stop)` with a per-type margin and act only above it. This is the legacy "better than chance" gate
   (`doStandardTurnIfBetterThanChance`), and it is the difference between using the value and obeying its noise.
   **Measured exception (27/11): the build gate.** A one-step comparison of `V(after build)` against `V(stop)` says
   stop, because the payment is immediate and the card's return arrives later; forcing the build raised the same player
   from **18.8 % to 57.5 %** against RANDOM, while a projection (`projectBuilds`) did not fix it (14.5 %). For a
   delayed-return action the margin must be strongly negative — in practice, build whenever a legal card exists and let
   the value choose *which* card (that choice is worth +33.6 points over a random one).
5. **Honesty: every projection runs in a sampled world, never on the real one** (owner, 27/11). The deck order, the
   opponent's hand and corporations, and the reward of an *unrevealed ocean* are hidden. A playout that reads them is a
   peek, and its gain is the price of the answer, not of the play. The engine's `Determinizer` shuffles exactly those
   pools (projects = opponent's hand + projects deck; corporations = offers + deck; unrevealed ocean rewards) while
   leaving the visible position untouched, and the seed is per **decision**, never per candidate, so every candidate is
   judged in the same world. Verified in the code: the playout path (`horizonScore`, `roundScore`) always determinises,
   independently of `-Dares.agent.search.determinize`, which only extends the same rule to the plain afterstate.
   For a **counterfactual label** (a row that teaches the value), sharing the world is not enough: both arms must be
   replayed in the same K worlds and the draws averaged, because one decision shifts the whole draw sequence - see
   METHOD 26.
6. **Sub-choices inside a projection are decisions too** (owner, 27/11). To judge a build, its placement, payment and
   inputs must be resolved — and they must be resolved by the same `argmax V`, nested with a depth cap, not by a hand
   heuristic. The engine's helpers (`AiCardBuildParamsService`, `AiCardActionHelper`) are a stopgap only: they make the
   afterstate real, but a heuristic inside the simulation is a choice the player never makes. The clean rule is
   depth-2: for each slot, fix the candidate, complete the rest by the same rule, build, read V.

Two corollaries matter as much as the laws:

- **Forced choices are not decisions.** "Sell down to the hand limit", "discard exactly N", "confirm game end" have a
  constraint, not a preference: the value only orders *which* card, never *whether*.
- **A menu is part of the model.** A decision is only as good as its candidate set. The menu must contain every legal
  option and nothing illegal; the engine builds it, and a missing option can never be recovered by the value.

## 1. The complete inventory

The engine has **15 learnable decision types** (`DecisionType`), **6 crisis types** and a set of forced turns
(`TurnType`). The learnable ones are the subject of this plan; crisis and forced turns are listed because they are
currently outside the value and must be audited, not ignored.

| # | decision | when | candidates | how VALUE decides |
|---|---|---|---|---|
| 1 | `PICK_PHASE` | start of a round | 1–3 legal phases | **projection**: play the round (or the phase) on a copy and read V at the next decision; act above a margin |
| 2 | `PICK_CORPORATION` | start of game | offered corporations + on-built input | afterstate after founding, **including** the corporation's production/resources/input |
| 3 | `MULLIGAN` | start of game | one card to discard, or stop | afterstate = discard + replacement draw; keep a card when `V(keep) > V(sell)` |
| 4 | `DRAFT_CARDS` | phase 5 (the draft) | one card to discard from the dealt set, until K remain | afterstate = the kept set; the card is lost, not paid for |
| 5 | `DISCARD_CARDS` | forced by an effect | one card of the hand, exact count | order only: argmax over V(after keeping the rest) |
| 6 | `SELL_CARDS` | voluntarily, any time | one card, or stop | **off by default**: the reference seat never sells voluntarily; if enabled, act above a margin |
| 7 | `SELL_CARDS_LAST_ROUND` | hand above the limit | one card, until the limit | order only: sell the least valuable card, never more than the limit |
| 8 | `STANDARD_ACTION` | phase 3 | standard projects, heat/plant/infra conversions, stop | afterstate with the placement done, act above a margin (the legacy gate) |
| 9 | `BUILD_CARD` | build phase | one card of the hand, or stop | afterstate of the **full** build (payment + inputs) vs stop, above a margin |
| 10 | `BUILD_PAYMENT` | after choosing a card | discount plans, MC/heat splits | afterstate per plan: spend the cheapest resource; no heuristic, the value is exact here |
| 11 | `BUILD_INPUT` | after choosing a card | one slot: phase, tag, target, discard | afterstate of the **whole build** with this slot fixed and the rest filled, not of the slot alone |
| 12 | `PERFORM_BLUE_ACTION` | phase 3 | one played blue action, or stop | afterstate of the full action + its inputs, above a margin |
| 13 | `BLUE_INPUT` | after choosing an action | one atomic input | afterstate of the **whole action** with this input, same rule as 11 |
| 14 | `UNMI_RT` | after raising TR, UNMI | pay 6 MC for 1 TR, or stop | afterstate: 6 MC against 1 TR at the current price |
| 15 | `COLLECT_INCOME` | phase 4 | one green `canPayAgain` card, or stop | afterstate of the second production |

Outside the value today, and therefore unmeasured:

| group | turns | why it matters |
|---|---|---|
| forced | `SKIP_TURN`, `GAME_END_CONFIRM`, `GAME_END`, `PICK_EXTRA_BONUS_SECOND_PHASE` | no choice, but `PICK_EXTRA_BONUS_SECOND_PHASE` is a real choice (which card for free) |
| crisis | `DRAW_CRYSIS_CARD`, `PLANTS_TO_CRISIS_TOKEN`, `HEAT_TO_CRISIS_TOKEN`, `CARDS_TO_CRISIS_TOKEN`, `CRISIS_CHOOSE_DUMMY_HAND`, `CRISIS_VP_TO_TOKEN` | six choices per crisis; if they are resolved randomly, the value never sees them and the player loses points there |
| effect resolution | `RESOLVE_*_WITH_CHOICE`, `SELL_VP` | card effects that need a target; if the engine picks a default, the effect is paid for and wasted |

The first audit task is not to improve any of them but to check whether the crisis and resolution turns have a **legal
choice** and who makes it. A random crisis answer is a leak the value can never fix.

## 2. The per-decision specification

Each block is: what the decision really is, the state the value must see, the trap that has already been measured, and
the acceptance test.

### 1. `PICK_PHASE` — the round's plan
The phase is not the decision; the *round it enables* is. A phase that unlocks two affordable cards is worth more than
a phase that unlocks nothing, and the state one label away cannot show it.
**Apply:** for each legal phase, play the phase on a copy with the player's own best actions (playout or projection),
then read V at the first real decision of the next round. Compare with the stop/alternatives above a margin.
**Trap (measured):** label-only comparison produced a uniform 20 % per phase; the playout produced +5.9. The legacy
NETWORK additionally uses the value of the best buildable card to choose between phases 1 and 2.
**Test:** phase mix per game must be non-uniform and stable; win rate vs the same player with a uniform phase mix.

### 2. `PICK_CORPORATION` — the opening plan
The corporation sets the whole engine (production, discounts, a special action), so its afterstate must include its
on-built effect, not just its identity.
**Apply:** afterstate after founding + input; compare the two offered corporations; the input slot is decided by the
same afterstate rule as `BUILD_INPUT`.
**Trap:** a corporation whose effect arrives later (a discount, an action) is undervalued if the afterstate only adds
the card. The input must be applied (e.g. which production the corporation raises).
**Test:** corporation mix; win rate of the chosen vs the rejected corporation over a fixed set of openings.

### 3. `MULLIGAN` — keep or sell the opening hand
Discarding a card gives money and loses the card. The state must show the discard **and** the replacement draw.
**Apply:** afterstate per discard step, with the already-queued discards applied too (the engine deals replacements for
the whole set).
**Trap (measured):** modelling only the candidate kept the queued cards in hand, so every step looked as good as the
first; the corrected mulligan answered "stop" in 100 % of rows in an earlier corpus. The reference RANDOM seat discards
nothing, so the null baseline must not discard either.
**Coupling:** the afterstate also founds the best of the two offered corporations (a hand is worth what it is with a
corporation), so a corporation whose on-built effect draws cards legitimately changes the hand as well — the swap must
be isolated when it is tested.
**Test:** cards discarded per game; win rate of "keep all" vs "sell all" vs the value's mix.

### 4. `DRAFT_CARDS` — the phase-5 draft
Phase 5 is the draft of this game (owner, 27/11): the player is dealt **5 cards and keeps 2** by default; the phase
upgrades turn it into 8/2 or 4/3, and special effects plus Luna Project Office add to both numbers
(`DraftCardsService`). The cards that are not kept are simply removed — there is no payment and no passing. (The
passing branch in `DiscardCardsProcessor` belongs to an expansion-card effect, not to this phase.)
**Apply:** the value chooses which cards to lose: afterstate = the hand after the discard, until exactly K remain. The
value must be able to rank cards, otherwise the draft keeps the wrong two.
**Trap:** a value that does not price cards keeps arbitrary ones, and every later build inherits the mistake. The
decision is a forced discard of a known count, so the value orders only, it never decides "whether".
**Test:** printed points of the kept cards; correlation of the kept cards' value with the outcome.

### 5. `DISCARD_CARDS` — a forced loss
The engine wants an exact count; there is no "stop".
**Apply:** for each step, argmax over V(after keeping the rest); the value orders, it does not decide whether.
**Trap:** treating it as a real decision makes the player discard an extra card to "improve" the state.
**Test:** the discarded cards must be the least valuable by the value's own ranking; count equals the required count.

### 6. `SELL_CARDS` — money against a card
**Apply:** off by default. If enabled, act only when `V(sell) > V(keep) + margin`.
**Trap (measured):** a value that prices money above cards liquidated the whole hand — 42.6 sales a game, 45 points
against the reference's 69. The reference seat never sells voluntarily.
**Test:** sales per game; if the value sells, the score must rise, not fall.

### 7. `SELL_CARDS_LAST_ROUND` — the forced sale
Same as a discard with a minimum: sell down to the limit, not below.
**Apply:** order only.
**Trap:** stopping early leaves the hand above the limit; selling extra throws points away.
**Test:** final hand size equals the limit or below; the sold cards are the least valuable.

### 8. `STANDARD_ACTION` — the tempo spend
This is where "better than chance" lives: a standard project costs money that a card could use.
**Apply:** afterstate with the placement done (forest/city/ocean cell chosen by the engine's placement heuristic, not
the first legal cell); act only if `V(after) - V(stop) > margin`. The margin is a property of the critic's error, not a
tuning knob: set it from the measured residual on this decision type.
**Trap:** acting on every menu item spends the engine's money on cheap conversions; never acting leaves TR on the table.
Both were seen at 20 points of margin in the clean-room null.
**Test:** TR, forests and standard-project count per game; win rate against the same player with a threshold of 0.

### 9. `BUILD_CARD` — the build gate
The card is bought now and pays over the remaining rounds, so the state after the build already contains the engine:
production, tags, resources on cards.
**Apply:** afterstate of the **full** build — payment plan and inputs applied — compared with stop, above a margin.
**Trap (measured, twice):** (a) the simulated build resolved placement with the first menu entry, so every card with
inputs looked worthless; (b) a critic that prices money above cards refuses every build that costs more than it returns
immediately. The afterstate must be real, and the margin must be below the card's real gain.
**The gate itself is the third trap (measured):** with money priced at ~0.3 points and a card at ~0.4, the one-step
comparison says stop for almost every build — yet forcing the build is worth **+38.7 points** of win rate on the same
player. The payment is immediate and the return is delayed, so this gate must be open by default; the value's job here
is *which* card (worth +33.6 points over a random choice), not *whether*.
**Test:** cards built per game, printed points built, win rate; the value's card ranking must correlate with what the
card scores.

### 10. `BUILD_PAYMENT` — spend the cheapest resource
A pure exchange: the same card, paid differently.
**Apply:** afterstate per plan; the value is exact here because only resources move. Collapse the Helion heat grid to
`{0, max}` × the four discount combinations: adjacent splits differ by one heat, below the value's resolution.
**Trap:** enumerating every heat split wastes the search budget on 1-unit differences (median menu is 1 option, the
schema pads to 200).
**Test:** the chosen plan must never pay more MC than a cheaper plan with the same card; no failed builds.

### 11. `BUILD_INPUT` — where the effect goes
The input is where a build is won or lost: a city cell, a tag, a microbe target, a Mars University discard.
**Apply:** for each slot, fix the candidate, fill the remaining slots, **build the whole card on a copy**, and read V.
Ranking the slot in isolation is not the same question.
**Trap:** filling the remaining slots with the policy's first answer makes the slot look bad for reasons that belong to
another slot.
**Test:** the value's ranking of slot candidates must agree with the full-build afterstate; win rate with inputs random
vs inputs by value.

### 12. `PERFORM_BLUE_ACTION` — use what is on the table
**Apply:** afterstate of the full action (with its inputs) vs stop, above a margin.
**Trap:** a blue action that costs resources can look good on the immediate state and starve the next build; the
afterstate must include the cost.
**Test:** blue actions per game; win rate against "never activate".

### 13. `BLUE_INPUT` — the action's target
Same rule as `BUILD_INPUT`: fix the input, complete the action, read V.
**Trap:** targets that are resources on cards (microbes, animals) are exactly the states the critic sees least often.
**Test:** resource cards' points per game (the clean-room player was 1.9 against the reference's 5.0).

### 14. `UNMI_RT` — TR for money
**Apply:** afterstate: 6 MC against 1 TR at the current price; act above a margin.
**Trap:** 6 MC is above the value of 1 TR early and below it late; the decision must be taken per state, not per rule.
**Test:** UNMI games won vs UNMI games where the action was skipped.

### 15. `COLLECT_INCOME` — double production
**Apply:** afterstate of the second production; compare the cards' production.
**Trap:** the double production is a one-off; the value must see the produced resources, not the card.
**Test:** the chosen card must be the one with the largest production for the current need.

## 3. Cross-cutting rules (these broke the line, not the value)

1. **Null behaviour first (METHOD 24).** With the value switched off, the player must be comparable to the reference
   random. Ours was 10.5 % against 89.5 %: the pipeline, not the data, was the defect. Any experiment on top of an
   unmeasured null measures the null.
2. **The hand is part of the state.** 268 hand-identity columns were dead by construction; a card in hand must be
   priced below the same card on the table, and the value must be able to say so.
3. **Determinisation is shared across candidates.** One world per decision, not one per candidate; otherwise the
   comparison is between worlds.
4. **The menu is the model.** Legal, complete, and free of padding that costs search (the Helion grid).
5. **Thresholds come from the measured residual** per decision type, not from taste.
6. **A decision that is not taken is not a verdict.** Record "the current value does not price it"; never "it does not
   work" (owner, 27/11).

## 4. The plan, in order

**Stage 1 — audit (no training).**
For every type in the inventory: who decides it today, with what candidate set, and what the player does with the value
switched off. Deliverable: a table of types × (decider, candidates, null behaviour). Gate: the null player is within a
few points of the reference random.

**Stage 2 — per-type application.**
Implement the specification above for one type at a time, in this order (by measured cost): `BUILD_CARD` →
`BUILD_INPUT` → `PICK_PHASE` → `STANDARD_ACTION` → `BLUE_INPUT`/`PERFORM_BLUE_ACTION` → `DRAFT_CARDS` →
`PICK_CORPORATION` → `COLLECT_INCOME`/`UNMI_RT` → the forced ones. Each type is accepted only if the player with the
value beats the same player with a random choice **on that type**, at 2 000 games.

**Stage 3 — the cycle.**
Corpus from the current player with quiet sampling + coverage; train V on new + replay; measure the new player against
the previous one at 4 000 games. Accept a step only on a replicated win rate, never on validation loss.

**Stage 4 — the ceiling.**
When steps stop paying, the question moves to the representation (what the critic can see) and the projection depth,
not to more data.

## 5. What is already measured (so it is not re-derived)

| fact | number |
|---|---|
| label-only phase comparison | uniform 20/20/20/20/20 |
| phase playout | +5.9 |
| simulated build with the first placement | cards priced ~12x below cost |
| voluntary selling by a money-pricing critic | 42.6 sales/game, 45 points vs 69 |
| our pipeline's null vs the reference random | 10.5 % |
| value from 10k random games, own pipeline | AUC 0.80 (reference), 0.83 (ours) |
| value player above its own null | 17.7 % vs 12.3 % |

## 6. Test coverage of the semantics

`DecisionSimulationSemanticsTest` pins what each action does to the state, against the engine's own processor. Green
today (9 checks): selling pays 3 MC and removes the card; the end-of-round sale pays the same; the mulligan swaps one
card for one from the deck and costs nothing (with the corporation founding isolated); a discard removes the card and
pays nothing; UNMI is −6 MC +1 TR; a temperature step is 8 heat +1 TR; a phase pick lands in the state; a build on a
**captured real position** moves the card from the hand to the played pile and spends money; an unknown type is refused
rather than silently returning an unchanged copy.

The suite already paid for itself: it found that the mulligan drew the *whole* stale sample instead of exactly `queued+1`,
and that it removed queued ids absent from the hand while still drawing replacements, so the simulated hand grew.

Still to pin (each is a captured position or a crafted state):

| decision | check |
|---|---|
| `PICK_CORPORATION` | founding sets the corporation and applies its on-built production/input |
| `BUILD_PAYMENT` | two plans for the same card leave exactly the resources each names (MC vs heat vs discounts) |
| `BUILD_INPUT` | the placement really happens (a tile on the board, a tag taken, a resource on the named card) |
| `PERFORM_BLUE_ACTION` / `BLUE_INPUT` | the action's effect is applied with the named target, and its cost is paid |
| `COLLECT_INCOME` | the chosen card's production is collected a second time and only that card's |
| the crisis turns | who answers them today, and whether a legal choice exists at all |
