# LEAGUE — the ruler for "stronger", instead of one matchup

Owner's rule (2026-11-29): NETWORK and the previous agent are **anchors, never the ruler**. Strength means "beats a
population of past selves, held-out selves and exploiters", because a single matchup can be won by a degenerate player
(the 95 % vs RANDOM model that never built a card, L~250) and a mirror can be won by a shared-terraforming artefact.

## Members

| Class | Who | Why it is in the roster |
|---|---|---|
| **Current** | the bundle under test (`policy`/`phase`/`mulligan`/`value`) | the candidate |
| **Past selves** | every accepted bundle, frozen by directory hash (`D:/ares/bundles/*`) | a member cannot regress against its own history |
| **Held-out selves** | checkpoints NOT used as training opponents (early/late in an iteration, the gate variants) | punishes a style that only beats the parent |
| **Exploiters** | `RANDOM`, `SMART`, and the frozen `NETWORK`/`NETWORK_V2` | must not lose to the dumb ones; the weak anchor detects collapse |
| **Mirror** | the candidate against itself (different seats) | the seat and the shared-track check |

A member is a *fingerprint*: the four model directories + the search config (`search=oneply`, the 13 types, symmetric,
pairs, the playout/junk settings). Two members with the same fingerprint are the same member.

## The ruler

1. **Cross-play matrix**: every member plays every other member, seats swapped every game, N games per cell.
2. **Rating**: Bradley-Terry (or Elo) fitted to the matrix, with the CIs from the games, not the ratings; the matrix is
   the evidence, the rating is the summary.
3. **Style table** next to it: cards built per game, phase mix, the phase-3 spend mix, the standard-project share - the
   acceptance profile (the 2026-11-14 rule) for every member, so a rating gain cannot hide a degenerate player.
4. **Acceptance**: a new bundle replaces the incumbent only if (a) its profile is not degenerate, (b) its BT rating does
   not fall below the incumbent's CI lower bound on the **held-out** members (not on the parent), and (c) the mirror vs the
   parent is not a loss beyond the interval. One matchup never accepts a member; the matrix does.

## Blocks (blocked, L336)

The matrix must be **paired**: the same opening replayed by every member, or the comparison is a fresh sample per cell and
the intervals are wrong. The engine cannot yet replay a game: a `--seed` on the thread stream gave 89.5 vs 87.5 points on
two "identical" runs, because turns are applied asynchronously (a processor may run on another thread, outside the scope).
The blocker is a **game-scoped seed** carried by the turn executor and every drawing service, not the matrix code.

Until then, the matrix runs unpaired, states that in words, and uses a block size large enough that the between-game
variance is averaged (the same rule the compare runner already follows: the CI is computed from independent games).

## Cost

A 2-player game with the product search is ~1-3 s of CPU at 12 threads. 8 members x 8 cells x 400 games = 25 600 games
(~7-10 h on this box). A cheaper ring (3 opponents per member) is 9 600 games. The nightly runs the ring; the full matrix
runs when a bundle is proposed for acceptance.

## What the league does NOT answer

- Which card is worth what: that is the paired labels (METHOD 26) and the value calibration, a brick, not a player.
- Whether a **new plan** is good: METHOD 1's rule stands - a plan is gated on the derivative of its curve, and the value
  may not arbitrate an untrained plan.

## Correction (30/11, L362/L365): a bundle cannot be played head-to-head in one runner

A bundle is the tuple **(models, classes, flags)**, and the two champions differ in all three: the `line` bundle ships its
own `classes/` and its flags enable a depth-2 tree (16 iterations), so a 60-game mirror inside the 1-ply runner never
finished, and under 1-ply flags its models score ~51 points a game. A head-to-head cell between two bundles therefore
measures flag/code mismatch as much as strength.

The ruler for bundles:

1. Each bundle runs **its own `play.ps1`**, one process per bundle, against a **fixed reference opponent** (the same
   opponent and the same game count for every member), and its score/points are recorded.
2. Members are ranked by their score against the reference, with the same mirror correction the value axis uses (a bundle
   against itself gives the seat bias).
3. Only bundles built on ONE commit may be compared head-to-head; across commits the reference-opponent method is the
   only valid comparison.

The value axis (one policy, one flag set, two critics) is unaffected and remains the league's clean evidence.
