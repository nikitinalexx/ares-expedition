# Night report 29-30/11 — what was measured, what it means

## 1. The card line is CLOSED as a value lever

- Paired labels (same state, every arm of the card menu, one world, K worlds) showed the **terminal margin has no power at
  K=3-4**: between-arm SD 11.4 against the K=3 noise 11.6 (F 0.958); the early region the same (F 0.881, true between-arm
  SD <= 4.0 points at 95 %).
- The only other continuation we have (SMART) gives the same null (F 0.670).
- The value's ranking of the arms is chance (0.523 / 0.438 / 0.568 across samples) - the samples disagree, which is what
  noise looks like.
- Engine-exact deltas (TR/income/cards/resources) explain 13 % of the value's within-state variation and their coefficients
  are not sign-identified (price collinearity): usable as **features**, never as labels.
- What remains open: a stronger continuation could convert a card into points - untestable until such a player exists.

## 2. The value is an aggregate reader, and that is not a defect

- The input blocks: context (incomes/TR/tags/counts) R2 0.614 alone, drop 0.205 when removed; the 268 hand-identity bits
  add 0.000 marginally (they are read - the mask test: value_1..3 have 268/268 zero weight rows - but they are a small share
  of the variance).
- An **empty table** is the clean place to read a card: one blue bit lifts V by +0.112 (2 % of the +3 MC lift) yet in the
  right order (AiCentral +0.44, ExperimentalTechnology -0.46). The value knows cards; it measures them at the scale of the
  table.
- The empty-table region is the worst-calibrated (R2 0.303, AUC 0.789 against 0.861/0.976 dense) and its **ceiling is 0.67**
  (deck variance 273 against 76 late): the game's future decides more early, as the owner said.

## 3. The league works, and the first thing it measured is the big lever

- Mirror control 53.5 % - a ~3.5-point seat bias to subtract.
- **The value alone swings the win rate by ~30 points**: value_1 (20 000 games) vs the gate values (2 000 games) 79.4/76.9 %,
  vs hand_u1 75.1 %. Ensemble members are interchangeable (50.9/48.1/53.0).
- A bundle is (models, classes, flags): the line bundle cannot be measured inside a 1-ply runner (its own flags run a tree
  that does not finish 60 games in an hour). Bundles go in one process per bundle against a fixed opponent.

## 4. The corpus is a narrow optimum

| change | vs value_1 |
|---|---|
| 2 000 games of the same corpus (rand2k) | **8.7 %** [6.0, 12.4] |
| 2 000 games of another corpus (vol2k) | 12.8 % |
| + cycle3 corpus | 19.8 % |
| + tree10k corpus | 13.7 % |
| 8 epochs instead of 4 | **7.2 %** |

- **Volume dominates** (clean test: same corpus/recipe/epochs, 2k against 20k).
- **Mixing dilutes** (two different corpora, two losses).
- **More epochs overfit** (best val loss at epoch 5, 7 % win rate).
- **AUC does not predict strength**: five independent pairs where the better-AUC model plays worse (0.961 against 0.907 and
  losing, etc.).

## 5. The one live question

At equal volume (2 000), the **current player's own games beat the old replay corpus 59.3 % [53.7, 64.7]**. The 20 000-game
version (`fresh20k`, 20 000 games generated with the champion's flags: fresh2k + fresh18k + fresh17k) is being generated and
will be trained as three seeds and played against value_1 and then against the old trio.

- If it does not lose, the self-play loop can feed itself: generate with the champion, retrain, accept by the league.
- If it loses, the replay corpus stays the anchor and fresh games are only an addition (which dilutes when mixed, L364).

## Housekeeping

- Tests green: `PhaseForkCaptureTest` 8, `PlanCodeContainmentTest` 4, `TableResourceCoverageTest` 1, `RelabelQArmSelectionTest` 4.
- The plan codes are zero in every pack and gated by a test + the pack audit.
- Owner's uncommitted files untouched.
