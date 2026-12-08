# DIRECTION - where this project goes, derived from the game's mechanics and the record

**v2, after Review 28.** The owner asked for a long, reasoned account of where we are going, grounded in the game's mechanics and
the cards. The critic's Review 27 supplied the frame; Review 28 refused the first version's evidence and named the edits, and they
are in: the correlations are demoted to **associations**, the build-count comparison is declared **unreconciled**, the
three-way fork replaces my two-way one, the off-policy card head is **withdrawn as unidentified**, and the phase chapter is
re-aimed at the decision rule with a best-response opponent. What survives is a census programme and the questions that make it
worth running.

---

## 0. What the game actually is (from the rules, re-read today)

`docs/GAME_RULES.md`, verified against the code:

- **The round is the unit**: ~23 rounds; the game ends the moment oceans, temperature and oxygen are maxed, often before the
  last phase resolves.
- **Every round both players pick one of five phases, simultaneously, with no repeats**; a third neutral "dummy" hand draws from
  a **public** pool. Every player takes part in every phase that was picked; the picker gets the upgrade.
- **Phases and upgrades**: 1 build green (discount 6, or discount 3 + a second green at -12); 2 build blue/red (an extra project,
  or project-for-MC, or project-for-card); 3 run blue actions (double activation, or see three and keep the blue/red ones);
  4 collect income (extra MC, or double production of greens); 5 draft (keep 2, or 4/3, or 8/2).
- **Production pays only in rounds where phase 4 RESOLVES** - picked by either player **or the dummy** (`StateTransitionService`
  200-207). Measured on 200 uncapped self-play games (23.7 rounds): the two seats pick phase 4 in **24.9 % of rounds = 5.9 a
  game**, and the dummy's share of the public pool brings the true count to **~8-9 collections a game**. So income pays ~8-9
  times, NOT 23: the `23 - r` sentence this document carried in v1 (and `GAME_RULES.md` carried before it) was wrong by a factor
  of three, corrected in L620. A card built in round 3 gets **~5.4 more collections** from the two seats alone (r=8: 4.3; r=15:
  2.5; r=20: 1.0) - early still matters, ~3x earlier-to-late, but on a much smaller base.
- **Collection formula** (`CollectIncomeTurnProcessor` 39-58): `MC = mcIncome + TR + 4` for everyone, with the picker's extra
  being 4 (default), 7 (extra-MC upgrade) or 1 + double produce; heat/plants/cards follow their incomes. TR is score AND income,
  the one channel that compounds twice.
- **Currencies**: MC, heat, plants, cards, TR; steel and titanium are **discounts**, not stocks (steel 2 MC on buildings,
  titanium 3 MC on space).
- **Scoring**: TR + forests + card VP + milestones + awards + **resources stored on cards**.
- **Hand limit 10**, sold down at the end of every round.

## 1. Who is the opponent

Three rulers that disagree by design: **65.8 % vs NETWORK** (fixed, weak), **~53 % vs past selves** (the league, saturated),
**65 % vs a clamped caller**. The owner's real losses are to a human who builds a phase-3 engine and lets us call it - an asymmetry
the record measured (L501) and cannot model with a cell. **Every chapter below names its ruler**; a lever that pays only against
NETWORK is not a stronger player, and the record already has one example of exactly that (the engine-pricing pair: +1.77 against
a caller, 50.8 against itself, L479/L481).

## 2. The build question: what is measured, what is only associated

**Two definitions disagree and neither is reconciled.** The record's "~25 builds a game against NETWORK's 42" is a **played-deck**
count (cards on the table at the end); the census instrument counts **BUILD_CARD decisions that chose a card**, which reads
**34.8** on 120 uncapped games against NETWORK. 34.8 is *below* the 34.9 the same instrument would give a player building as often,
so "we out-build NETWORK" is **not established** - the two counters must be printed on the same games before any conclusion about
build quantity is drawn.

**What is association, not mechanism.** Builds correlate with the realised margin **+0.503** in self-play (200 uncapped games,
400 seat-games) and **+0.446** against NETWORK (120 games), with quartiles from -28.5 to +21.3 and -10.4 to +32.3; builds in
rounds <= 8 correlate **+0.377** against **+0.201** later, and only the early profile is monotone. That shape is **consistent
with** the `23 - r` law - a rule, not a finding. Review 28 is right that both numbers are **selection on the outcome**: a winning
position has money and cards to build.

**The one test that removes the game-level confound, and its own limit.** In self-play both seats share one game - the same
dummy pool, globals and pace - so the two seats' early builds can be compared inside the game (`ml/early_builds_within_game.py`,
200 games, seat 0 wins 102 and loses 96):

| | |
|---|---|
| seat 0's early-build lead when it WINS | **+1.16** builds |
| when it LOSES | **-1.12** builds |
| decided games where the seat with more early builds won | **118 of 171 = 69.0 %** (29 ties) |

This removes the *game-level* confound but not the *within-game* one (the winning seat may still have had the better draws). The
clean test named by Review 28 and **not yet run**: use the deck shuffle as an exogenous instrument - the timing of the cards
drawn is random, so the early-build opportunity set is exogenous - and require the coefficient to survive with a 95 % interval
clear of zero. Until it does, this document says "early build capacity is where the difference lives", not "early builds win
games".

## 3. The card-quality gap, and the three-way fork that replaces my two-way one

**The census says the record was looking at the wrong channel.** 200 games against NETWORK, both seats, uncapped, with the
draw and score recorders this chapter needed (the phase-3 reveal and card income leave **no decision row**, so no earlier corpus
could see them):

| channel | our player | NETWORK |
|---|---|---|
| TR | 32.8 | 30.1 |
| forests | 11.1 | 9.7 |
| **printed card VP** | **13.9** | **16.1** |
| **resources on cards** | **31.2** | **15.6** |
| milestones | 3.8 | 5.4 |
| awards | 10.1 | 11.0 |
| **total** | **102.9** | **87.9** |

We **lose** the printed-points channel (0.24 against 0.42 per built card is real) and **win the largest channel in the table by
two to one** - stored resources, 31.2 against 15.6. The flow explains the plan: builds **35.8 against 39.9**, the phase-3 reveal
deals us **51.4 cards a game (24.9 kept)** against NETWORK's 0.06, and card income draws **73 against 89**.

So the card-quality question is not "which card scores" - it is **"which card STORES"**, and every instrument the project has used
for card quality (printed points, the hand mask, the draft critic) measured the channel we already lose. The critic's ratio
**+0.093** (re-measured +0.113 / +0.140, L613/L614) still says the trio cannot price a card; the census says which half matters.

My fork was "acquisition or valuation". It must be **three-way**, because money collapses into "acquisition" otherwise:

1. **Not seen** - the card never entered the hand (draft offers, the phase-3 reveal that keeps only blue/red and removes ~1.6 cards
   from the shared deck, card income, the starting hand and the mulligan). The census now counts these: the reveal alone hands us
   **51 cards a game** and we keep half. *Lever: draft, reveal, denial, income.*
2. **Seen but unaffordable** - in hand, no money or no build slot at the moment. *Lever: the economy, TR, income, phase 1's
   discount.*
3. **Seen and affordable, not chosen** - the valuation/search question. *Lever: the card head.*

**The census as specified cannot decide it**, because the *offered set* is partly invisible: the draft and build menus are
decisions and are recorded, but the **phase-3 reveal** and **card-income draws** are not decisions and leave no row. So chapter 1
needs a new recorder (cards drawn and their fate), not just an analysis of the existing corpora - that is the honest cost.

## 4. What was wrong with the three ways to teach a card (premise, not direction)

- **Accounting** (points + income x rounds - price): a card pays through **six channels** - static on-build effect, event, blue
  action, points, triggers, recurring income - and the engine attributes none of them to the card (L619).
- **Pairwise worlds**: ~**600 worlds per candidate** for +-1 point, and pairing does not help because a different draw shifts the
  deck (L615): **4.8M games per 2 000 decisions**.
- **Off-policy from the existing corpus** (my v1's chapter 2): **withdrawn**. The behaviour policy is the **search**, which is
  deterministic; the corpus records one chosen action per decision and not the search's V scores, so positivity fails (chosen
  propensity ~1, the rest 0). "Propensities are computable offline" was false. Three honest fixes exist and none is free: an
  **exploration corpus with a known propensity** (`--explore`), a **structural card yield used as a feature** (not a critic), or
  **a cell** for the aggregate of many choices.
- **A better target or a live hand**: three targets, none above +0.14; the hand block moves V by 0.3 % because the margin target
  has no reason to price a card (L613/L614).

## 5. The phase pick, re-aimed

The observation already carries `opponentPreviousPhase`, `dummyPoolMembership` and `dummyPoolSize`, and `phasePlayout` already
plays the round with the opponent's policy - so "learn a distribution over the opponent's pick" is a **re-parameterisation**, and
Review 28 is right to refuse it as written. To be more than that it must change the **decision rule**: a mixed/equilibrium phase
policy, or a belief conditioned on the opponent's style, tested against a **best-response opponent trained to exploit our phase
distribution** - not the existing clamped caller, and not the owner's wife (no external corpora, rule 6). Falsifier: the
best-response opponent's exploit rate falls and our anchor against it rises, or the pick entropy rises without losing the anchor.

## 6. The cards themselves, parsed from the sources (the catalogue the owner asked for)

`ml/card_catalogue.py` reads all 367 card classes (the income figures include `payAgain` effects and are therefore an upper bound
for cards that replay production rather than adding a permanent channel - the parser says so):

| colour | cards | mean price | mean printed points | share with an income channel | share that IS a blue action |
|---|---|---|---|---|---|
| GREEN | 181 | 14.3 | 0.26 | **81 %** | 5 % |
| BLUE | 98 | 11.7 | 0.29 | 6 % | **100 %** |
| RED | 53 | 12.0 | 0.43 | 62 % | 0 % |
| CORPORATION | 35 | 34.7 | 0 | 0 % | 100 % |

The structure that falls out and that the whole direction has to respect:

- **Green is the economy** (four fifths of it carries an income channel), blue is the **action engine** (every blue card is an
  action, almost none has automatic income), red is **events and one-shot effects**.
- Therefore the income timing bites hardest on green, but on a smaller base than v1 claimed: a green card built in round 3 pays
  **~5.4** collections from the two seats (~8 with the dummy), in round 8 **~4.3**, in round 15 **~2.5**, in round 20 **~1**. The
  same card is still an engine early and a rounding error late - and the phase-1 upgrade (a second green at -12) is the only way
  to buy two of them in one round - but income is worth about a third of what the wrong law made it worth.
- **Points are not the currency of the catalogue**: the mean printed points per card is 0.26 (green) to 0.43 (red), while a single
  income unit over fifteen collections is worth several times that. The 0.24-vs-0.42 "printed points per built card" gap the
  record quotes is therefore a **small** part of the score; the resources-on-cards channel (4.1 vs 16.8) is the one that moves the
  final score, and it is invisible to both the printed-points metric and to `CardYieldWriter`.
- **The blue engine is a phase-3 plan, not a degeneracy**: 98 blue cards, all actions, and our player takes phase 3 far more often
  than NETWORK (26 % against 2 % in the record's profile). Whether that is strength against NETWORK and a leak against an
  engine-builder is exactly the asymmetry the wife-exploit measures and the league cannot.

## 7. What the document still owes a reader (Review 28's missing pieces)

1. **The card catalogue table**: class (production engine / point card / resource bank / converter / blue action / event), price,
   printed points, incomes, resources, the `23 - r` value at rounds 3/8/15/20, deck share (192 green / 101 blue / 55 red), hand
   pressure, and whether it can be denied by the phase-3 reveal. This is the table the owner asked for, and it does not exist yet.
2. **The phase marginal-value table**: the five upgrades by state (extra build or -6; extra project or project-for-MC/card; double
   activation or reveal; extra income or double production; keep more cards), with TR compounding `1 + (23 - r)`.
3. **Confidence intervals clustered by game and seat** on every correlation quoted here - they are point estimates today.
4. **The cost per chapter**, honestly: chapter 1 needs a *card-flow recorder* (the reveal and income draws are not decisions),
   chapter 2 needs an exploration corpus or a search model, chapter 3 needs a best-response opponent trainer.
5. **The ruler per chapter**: chapter 1 measures the distribution itself; chapter 2 is judged against the champion by a swap;
   chapter 3 is judged against a best-response caller with the NETWORK anchor as the guard.

## 8. The order, as signed by Review 28

**Chapter 1 only, and only as a census**: reconcile the build definition (played deck vs chosen decisions on the same games),
add the offered set, final card VP including resources on cards, affordability, sold-to-the-limit and the reason for a stop, and
demote the correlations to associations with pre-treatment/opportunity controls or the draw-timing instrument. That table decides
the three-way fork, and each outcome buys a different chapter: acquisition -> draft/phase-3/income/denial; unaffordability ->
the economy; valuation -> the card head, and only after the exploration-corpus or structural-yield problem is solved.

## 9. What this document refuses

More compute on the policy loop (three points: +1.45, +0.86, -0.17/-0.03); another corpus of the same content; any accounting
label for a card; any pairwise teacher; any off-policy head built on the existing corpus (positivity fails); any search lever (the
engine's interface makes line search unaffordable at frequent menus); any hand-tuned phase profile (L425 - the profiles were ours,
not the owner's); and any change to the served player that is not accepted by two fresh seeds, its own anchor and a mirror above 50.
