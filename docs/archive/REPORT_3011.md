# Day report 30/11 — what the league measured, and what is left

## The one-paragraph summary

The card-representation line is closed as a value lever; the **value is the lever** (~30 win-rate points between a
20 000-game critic and a 2 000-game one); the corpus is a **narrow optimum** (mixing other corpora costs 80-86 %, more
epochs cost 93 %, and self-generated volume plateaus after 20 000 games); **styles are free and worth ~2-3 points once, but
they do not compose** (more styles and different kinds of style add nothing). Every acceptance is the league's
mirror-corrected lower bound above 50 %, with the mirror measured **for the exact pair** - and that last rule cost three
verdicts today, because a borrowed or unmeasured seat bias is as large as the effects we are measuring.

## Closed today (with the number that closed it)

| Direction | Verdict | Evidence |
|---|---|---|
| Card identity as a value lever | closed | paired terminal-margin labels: F 0.958 (whole game), 0.881 (early), 0.670 (SMART continuation); true between-arm SD <= 4 points |
| The gate corpus (points/blue) | closed as a corpus lever | 10k mirror 50.5 % [49.5, 51.5]; the +1.9 val R2 did not transfer |
| Volume beyond 20 000 self-generated games | plateau | 20k trio 52.9 %, 50k trio 51.6 % against the old trio - no gain from 2.5x |
| Mixing other corpora into the training set | closed | +cycle3 19.8 %, +tree10k 13.7 % against value_1 |
| More epochs (8 instead of 4) | closed | 7.2 % against value_1 |
| Frozen (corpus-independent) input scales | closed as a loss | 17.4 % [15.6, 19.4] against value_1 while its money resolution looked better |
| Kind diversity of styles | closed | income+gap vs two gap styles 49.2 % [47.4, 51.0] at 3 000 games |
| "Events are ~1 per game" | my measurement error | 10.46 per game on 200 uncapped games (the corpus caps 8 rows per type) |
| "23 sigma per animal", "5 heat" | my unit errors | the buffer holds a scale; heat is /100 and the corpus holds 53 heat, 63 plants |

## Open, and what would decide it

1. **The 20 000-game style-rotated corpus** (running: ten disjoint arms x 2 000 games). Against the deployed trio, 5 000
   games with the pair's own mirrors. This is the last big test of the corpus-style line; expectation is explicitly low
   after L397, and a ~50 % landing is a legitimate result.
2. **The deployed player's profile**: with the deployed flags it plays 13.5/27.0/22.3/11.9/25.4 and 54.1 cards per game,
   which matches its corpus; the POLICY's own prior is skewed (0.5 % phase 1), but the search overrides it, so the prior
   is a robustness risk (any arm that lets the policy pick phases is off-distribution), not a current defect.
3. **Where strength could still come from**: not the card representation (closed), not the corpus style beyond ~2-3 points
   (closed today), not more of the same games (plateau). The remaining untested axes are the policy's own training and the
   search budget at play time - both cost real CPU per move, so the league is the only honest judge.

## Instruments built today (all under `ml/`, tested or self-checked)

`value_oracle.py` (numpy forward pass, 2e-7 against reference.json), `resolution_probe.py` (per-dimension slope inside the
data's range), `card_offered.py --combine` (per-card offers/builds/conversion across packs), `event_rate.py`,
`titanium_events.py`, `frozen_scale.py`, `league.py` (Bradley-Terry with a known-answer test), `league_run.py`,
`league_accept.py` (mirror-corrected acceptance), `pair_check.py` (state-clustered pairwise accuracy), `train_pairs.py`,
`rot_gen.py`, `gen_corpus.py`, `train_subset.py`, `gap_arm.py`, `card_census.py`, `region_calibration.py`.
