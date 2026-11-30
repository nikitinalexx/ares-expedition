# LEAGUE — first results (30/11, ledger 356-366)

All cells: 300-400 games, seats swapped every game, one policy/flag set (the five_it1 bundle), only the value changed;
Bradley-Terry with 1 SE; **mirror control 53.5 % [48.6, 58.3]** - a ~3.5-point seat bias to subtract from every cell.

## The value field (ring 1 + 2)

| member | rating (400/ln10) | note |
|---|---|---|
| value_1 (20 000 games) | **+156.8 +/- 14.5** | the deployed critic |
| value_2 / value_3 | ≈ +48 to +55 +/- 15 | same corpus, other seeds - interchangeable |
| hand_m1 (masked) | +7.1 +/- 24.3 | one cell |
| hand_u1 (unmasked) | -35.7 +/- 16.9 | the mask is not the loss it looked like (E-A, L309, repeats) |
| gate_on | -62.5 +/- 18.2 | 2 000-game corpora |
| gate_off | -65.7 +/- 14.5 | 2 000-game corpora |

**The value alone swings ~30 win-rate points.** The gate null (L326) compared two weak siblings; the deployed value is in
another class.

## The corpus is a narrow optimum

| corpus | rows | val R2 / AUC | vs value_1 |
|---|---|---|---|
| rand20k (20k games) | 1.45 M | 0.656 / 0.930 | - |
| 2 000 games of rand20k | 0.4 M | 0.599 / **0.961** | **12.8 %** [9.5, 17.1] |
| rand20k + cycle3 (exploration) | 3.4 M | 0.583 / 0.869 | **19.8 %** [15.7, 24.7] |
| rand20k + tree10k | 1.69 M | 0.623 / 0.894 | **13.7 %** [10.2, 18.0] |
| rand20k, 8 epochs | 1.33 M | 0.594 / 0.878 | pending |

- **Volume matters** (2k of the same corpus loses 87 %).
- **Mixing hurts** (two different added corpora, two losses) - the critic is calibrated to ONE distribution.
- **More epochs overfit** (best epoch 5 of 8).
- **AUC does not predict strength** (the 2k model has the best AUC, 0.961, and the worst play).

## The bundle axis

A bundle is (models, classes, flags). The `line` bundle's own flags run a depth-2 tree that does not finish 60 games in an
hour, and under 1-ply flags its models score ~51 points a game. Bundles are therefore measured **one process per bundle
against a fixed reference opponent**, never head-to-head across commits (docs/LEAGUE.md).

## Acceptance (pre-declared)

`ml/league_accept.py`: mirror cell (seat bias) + duel cell (candidate vs incumbent); accept only if the **corrected** score's
lower 95 % bound is above 50 %. 400 games resolve ~+/-5 points; below that, more games, not more interpretation.

## Addendum — the self-generated corpus (L369-L372)

| cell | result |
|---|---|
| fresh2k (2 000 fresh games) vs vol2k (2 000 games of tree10k) | **59.3 %** [53.7, 64.7] |
| 2 000 games of rand20k (rand2k) vs value_1 (20 000) | **8.7 %** [6.0, 12.4] |
| fresh trio (3 seeds x 20 000 self-generated) vs the old trio | **52.9 %** [48.0, 57.7] (corrected ~49.4 %) |
| fresh single vs value_1 single | **45.5 %** [40.0, 51.2] |

- The self-play loop **reproduces** the champion's value at equal volume: parity, no acceptance.
- At small volume the source matters (fresh 59 % over old), at the champion's volume it does not (parity) - volume is the
  dominant factor.
- The fresh trio's metrics are worse (R2 0.58 / AUC 0.926 against 0.656 / 0.930) and its play is equal: the sixth time the
  metric and the play disagree.
- A 30 000-game corpus (`fresh30k`) is generating to test whether the volume curve is still rising at 20 000.
