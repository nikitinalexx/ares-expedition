# The margin ruler: validate the continuous margin before any margin-only ship (plan, 14/12)

Status: **for the critic's signature.** The end-game cell (L722) is a **win-rate null** (0.495 [0.484, 0.506]) with a
**continuous margin of +1.67 points/game** (forward +0.55, reverse +2.78) - the exact case the signed plan flagged: a
straddling win-rate CI is decided by the margin readout, **but only after the margin ruler is validated**.

## Why the win rate is the wrong instrument here

The end-game treatment changes ~10-18 decisions per seat in the window. At ~0.2-0.4 win-rate points each, the expected
win-rate effect is 0.5-1.5 points, i.e. at the 16 000-game level's resolution (~0.7-1.0). The win rate is **one bit per
game**; the engine already computes the final score margin (`countWinPoints`), which is a **continuous** readout with
roughly the same per-game variance but ~2-4x the sensitivity at the same n. The record has never validated the margin as
a ruler: L703 showed the **static score** ranks the known-effect players backwards; the **level** (win rate) orders them
correctly but costs 16 000 x 2. This plan tests whether the **continuous final margin** is a valid ruler.

## The validation (the L703 known-effect pair, 4 000 x 2 each)

The L703 candidates have **known effects** (+2.8, +2.4, -14 win-rate points). Run three cells against the served
champion (or against the same reference in each), **4 000 games/direction with the A/B swap** (the one-seat instrument),
and read the **continuous final-score margin** (the `CompareResult`'s average win points, extended to the per-game
margins - see the instrument below). Pre-registered:
1. The **margin** must order the three candidates **correctly** (+2.8 > +2.4 > the -14), with the +2.8-vs--14 and the
   +2.4-vs--14 differences' CIs clear of 0.
2. The **win rate** at the same games is reported as the control; if it cannot order them at 4 000 x 2 while the margin
   can, the margin is the more sensitive ruler (the point).
3. The **margin->win-rate mapping** is pre-registered: the pooled margin delta / the pooled win-rate delta on the three
   cells, so a margin-only ship states its win-rate projection explicitly.

The instrument: `SelfPlayMain --mode compare` records the per-game final score margins (a small addition to the
`CompareResult`/the runner: the `aMargins`/`bMargins` or a per-game file), so the **winsorised** margin and its CI are
computable; the averages alone are not enough (the tail is unguarded). `ml/margin_ruler.py` computes the three cells'
margin deltas, the winsorised-5 % means, the game-clustered CIs, and the margin->win-rate mapping.

## The end-game ship proposal (if the margin ruler validates)

If the margin orders the known effects correctly, the end-game cell's **+1.67 margin** is a **ship proposal to the
owner**: the deploy is his; the proposal states the win-rate projection (the mapping), the window's cost (~2x the
base search), and the exact flag (`terminalWindow=0.5`). It is NOT an automatic ship: a margin-only ship without the
owner's decision and the L703 validation is a new ruler used post hoc (the critic's condition).

## The failure branch, priced (RULE ZERO)

If the margin ruler **fails** (the margin does not order the known effects, or its CI is too wide at 4 000 x 2):
- The end-game win-rate null **stands**; the end-game line closes.
- The next attempt is a **constraint change**: a new label/architecture for the phase decision - the decision-level
  signal is real (+1.79) but the live transfer through V/endMargin is null; the candidate-aware model on the window's
  decisions (the Q's shape at the P1 recipe) is the first task, priced ~1 h training + the window's judged dump; or the
  owner's own games are **not** re-proposed (his instruction).
- The margin ruler itself is closed as an instrument with a number (the L703 pair's ordering).

## Cost

The three validation cells: 3 x 8 000 games at ~5 500 s/cell ≈ 5 h, plus the per-game margin recording (~0.5 day of
Java) and `ml/margin_ruler.py` (~1 h) - ~1 day. The end-game cell's per-game margins can be recorded in the same
instrument for free on a re-run if needed.

## Why it is not a generic recipe

It is the engine's own final score (`countWinPoints`), already computed for the game-ending branch of the search and for
every game result; the plan asks whether that number is a valid **ruler** for a treatment, validated against the known
effects the record already owns, before any ship. No learning, no new corpus, no opponent distribution.
