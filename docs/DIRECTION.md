# DIRECTION - where this project goes, derived from the game's mechanics and the record

Written 09/12 after the owner asked for one thing: a long, reasoned account of where we are going, grounded in the mechanics of
the game and the cards, not in the habits the record has accumulated. The critic's Review 27 supplies the frame (six questions,
eight failure modes, the credibility test); this document answers them in order and ends with the direction it implies.

---

## 0. What the game actually is (from the rules, re-read today)

`docs/GAME_RULES.md`, verified against the code:

- **The round is the unit**: ~23 rounds, and a game ends the moment oceans, temperature and oxygen are maxed - often before the
  last phase resolves.
- **Every round both players pick one of five phases, simultaneously, with no repeats**; a third neutral "dummy" hand draws from
  a public pool. Every player takes part in every phase that was picked; the picker gets the upgraded version.
- **The five phases and their upgrades**: 1 build green (discount 6, or discount 3 + a second green at -12); 2 build blue/red (an
  extra project, or project-for-MC, or project-for-card); 3 run blue actions (double activation, or see three cards and keep the
  blue/red ones); 4 collect income (extra MC, or double production of greens); 5 draft (keep 2 or 4/3 or 8/2).
- **Production pays from the round after the build**: a card built in round *r* pays **23 - r** times. This is the single most
  important number in the game: an early build is worth roughly three times a late one of the same card.
- **Currencies**: MC, heat, plants, cards, TR; steel and titanium are **discounts**, not stocks (steel 2 MC on buildings,
  titanium 3 MC on space). TR is both score and MC income (`MC = income + TR` each collection), so terraforming compounds.
- **Scoring**: TR + forests + card VP + milestones + awards + resources stored on cards.
- **Hand limit 10**, sold down at the end of every round: a hand of ten is an asset, and a forced sale is a choice of WHICH card
  to lose, not an opportunity.

## 1. Who is the opponent (question 1 of 6)

The record has three rulers and they disagree by design: **65.8 % vs NETWORK** (fixed, weak opponent), **~53 % vs past selves**
(the league, saturated), **65 % vs a clamped caller**. The owner's real losses are to a human who builds a phase-3 engine and
lets us call it - an asymmetry the record measured (L501) and cannot model with a cell.

Consequence for the direction: **a lever must say which distribution it optimises.** A treatment that pays against NETWORK may
be neutral against a strong engine-builder, and the record has one example of exactly that (the engine-pricing pair: +1.77
against a caller, 50.8 against itself, L479/L481). The honest target for a "globally strong player" is **the strongest
self-play distribution plus the fixed benchmarks as guards**, and every claim must name its ruler.

## 2. The build question, measured today (question 2 of 6)

The owner's premise was "our player builds ~25 cards a game, NETWORK 42". On the census instrument (raw, uncapped corpora):

| corpus | our builds/game | rounds/game | builds/round | corr(builds, margin) |
|---|---|---|---|---|
| 200 games, self-play | **26.6** | 23.7 | 1.12 | **+0.503** |
| 120 games, vs NETWORK | **34.8** | 27.8 | 1.25 | **+0.446** |

Quartile profile vs NETWORK: **-10.4** margin below 31 builds, **+16.7** at 32-36, **+30.4** at 37-38, **+32.3** above 38. In
self-play the same monotone shape runs from **-28.5** to **+21.3**.

Two corrections to the premise: (1) **we already out-build NETWORK on this instrument** (34.8 against 34.9 - the "42" is not
reproduced; it may count standard actions or a different opponent), and (2) **the wins are the high-build games** anyway.

Timing, which is the mechanism and not a detail: builds in rounds <= 8 correlate **+0.377** with the realised margin and their
quartiles run **-11.2 / -4.6 / +11.8 / +27.1**; builds after round 16 correlate only **+0.201** and are not monotone. That is
exactly the `23 - r` law: an early card is an engine, a late card is a point.

**What this means**: build COUNT is not the binding constraint - build quality and timing are. The player already spends its
build opportunities; the games it wins are the games where those builds were early.

### The confound, and the test that removes it

"Wins correlate with builds" is not evidence: a winning position has money to build. In **self-play both seats share one game** -
the same dummy pool, the same globals, the same pace - so comparing the two seats' early builds removes the game-level confound
entirely (`ml/early_builds_within_game.py`, 200 two-seat games, seat 0 wins 102 and loses 96):

| | |
|---|---|
| seat 0's early-build lead when it WINS | **+1.16** builds |
| when it LOSES | **-1.12** builds |
| games where the seat with more early builds won | **118 of 171 = 69.0 %** (29 ties) |

Within one game, the seat that builds more by round 8 wins two games in three. That is a causal-shaped result, not a correlation
of levels - and it says where strength lives: **early build capacity**, which is a matter of money allocation, phase picks and
the card supply, not of building more in total.

## 3. The card-quality gap (questions 5 and 6)

The record's two numbers: **0.24 points per built card for us against 0.42 for the reference**, and the critic's correlation with
printed points **+0.093** (measured again today at +0.113/+0.140 with other targets, L613/L614). Put next to the timing law, the
picture is: we build enough, early enough, but we do not choose the cards that compound.

But the three ways to teach a critic a card have all failed on measurement, and the reasons are structural:

- **Accounting** (points + income x rounds - price): measures **2 of 6 channels** - a card can pay through a static on-build
  effect, an event, a blue action, points, triggers or recurring income, and the engine attributes none of them to the card
  (L619).
- **Pairwise worlds** (play each candidate to the end): needs ~**600 worlds per candidate** for +-1 point, and pairing does not
  help because a different draw shifts the deck (L615): **4.8M games per 2 000 decisions**. Dead by arithmetic.
- **A better target or a live hand**: three targets, none above +0.14, and the hand block moves V by 0.3 % because the margin
  target has no reason to price a card (L613/L614).

## 4. What is left, and why it is a different kind of object (the direction)

Every remaining question is about **choice**, not about value-of-position:

1. **Which card to build** (BUILD_CARD): the corpus already holds every candidate, the chosen one, the context and the outcome;
   the policy can score any state offline, so **propensities are computable without a single extra simulation**. That makes an
   **off-policy estimate of a card choice's advantage** the one affordable card signal: not "what is this card worth", but "what
   did choosing it in this state buy, across the games where it was chosen".
2. **Which phase to pick** (PICK_PHASE): simultaneous, no-repeat, with a public dummy pool - a **game against the opponent's
   pick**, not a state value. The phase critic prices a round; it does not model the opponent's simultaneous choice, and the
   wife-exploit is exactly that interaction.
3. **What to believe about the opponent's hand**: the determinizer shuffles unseen cards uniformly, while a human who builds blue
   telegraphs their phase-3 cards. A belief-weighted determinization is neither a new column nor a deeper search - it is a
   different uncertainty model, and it is the mechanism of the one asymmetry the record has measured but cannot express.

The first two are measurable with instruments the project already has (candidates, propensities, paired seeds, the judge). The
third needs one new idea and no new data.

## 5. The order I would work in, and why

**Chapter 1 (hours): the census, done properly.** 400 uncapped games of the current player against NETWORK *and* against a
phase-3 engine, recording for BOTH seats: cards seen (draft/reveal/card income), kept, sold to the limit, affordable, built; by
colour; points per built card; MC in and out per round. The instrument exists (`SelfPlayMain --record` with the row cap off); the
analysis exists in pieces (`game_census.py`, `builds_by_phase_vs_margin.py`). This table decides whether the 0.24-vs-0.42 gap is
**acquisition** (we do not see/keep the good cards) or **valuation** (we see them and choose wrong) - and those two have opposite
levers.

**Chapter 2 (a day): the choice-level card signal.** Build the off-policy advantage dataset from the existing corpus
(candidates, propensities, outcome), train a per-type head on BLUE_CARD-style choices, and pre-screen it against the judge on
held-out games - the L585 protocol, which already killed one over-optimistic card claim. Falsifier: the head's top choice agrees
with the held-out judge no more often than the deployed ranking.

**Chapter 3 (a day): the phase pick as a game.** Model the opponent's pick and the public dummy pool explicitly in the phase
critic's input (a distribution over what the other seat will pick, from the round and the table), and measure whether the pick
changes against a phase-3 engine - the one opponent we have a hypothesis about.

## 6. What must be true for any of this to mean "stronger player"

- The mechanism must be a **game rule** mapped to a decision (the `23 - r` law, the simultaneity, the hand limit), not a
  corpus statistic.
- Every claim names its **ruler**: NETWORK, the league, or the phase-3 engine.
- The instrument must be shown to see the effect **before** the effect is claimed (positive control, per Review 27).
- A null is written with its **MDE**: a 5 000-game cell resolves +-1.4 points, so "no effect above 1.4" is the only honest null.

## 7. What this document refuses

More compute on the policy loop (three points: +1.45, +0.86, -0.17/-0.03); another corpus of the same content (closed twice,
four seeds); any accounting label for a card (6 channels); any pairwise teacher (4.8M games); any search lever (the engine's own
interface makes line search unaffordable at frequent menus); any hand-tuned phase profile (L425: the profiles were ours, not the
owner's); and any change to the served player that is not accepted by two fresh seeds, its own anchor and a mirror above 50.
