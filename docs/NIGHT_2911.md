# Night 29-30/11 — the owner is away for ~10 hours; do not stop

This file is the agenda. The owner asked for continuous work with reminders. A background heartbeat timer resumes the
session every ~40 minutes; on each resume: **re-arm the next timer first**, then do the next item, then commit.

## Where the line stands (read the ledger rows below before acting)

- 325-326: the two benchmarks - NETWORK_V2 sees the cards (268 hand flags), the old NETWORK only counts; AiCentral is
  1.3-1.55x the sell floor late.
- 327-328: the gate null is uninformative at the margin (the +2 acceptance sat at the MDE); the +0.96 card signal survives
  MC/hand/score/build controls (0.95-0.96 retained).
- 329-332: RelabelQ paired worlds (state seed, scoped RNG); the representation review acted on: plan codes are a generator
  label (zero in every pack, gated by a test + the pack audit), green/red identity struck, the resource list complete.
- 333-340: the offline instruments (value_oracle 2e-7, pair_check, train_pairs, action_coverage plan gate); the capped menu
  no longer labels the lowest card ids; the stop arm always has a label.
- 341-346: paired labels: 120/200-state samples; the terminal margin has **no power at K=3** (F 0.958, true between-arm SD
  <= 4.5); the value's 0.568 is ~23 % of the 0.80 ceiling (Spearman-Brown), i.e. weak skill, not "not skill".
- 347-351: the value is an **aggregate reader** (context R2 0.614 alone, drop 0.205); the identity bits are masked in the
  product (268/268 zero weight rows) and unmasked in the gate values; "0.000 marginal" is NOT a reading.
- 352-353: the worst-calibrated region is the **empty table** (R2 0.303, AUC 0.789 against 0.861/0.976 dense), and its
  ceiling is **0.67** (within-state deck variance 273 vs 76 late) - the game's future, not only the value.

## The open item: the early fork (running)

`C:/ares/tmp/pairs_early300_k4.json` - 300 early states (turn <= 6, empty table), 4 arms, K=4 worlds.

On completion:
1. `py -3 ml/pair_check.py --rows C:/ares/tmp/pairs_early300_k4.json --model C:/ares/runs/value/gate_off_s1`
   (it prints the weighted pairwise accuracy, the reliability, and the ANOVA line MSB/MSW/F + the implied true SD).
2. `py -3 ml/pair_check.py --rows ... ` on the same file restricted to table <= 0.12 if the file mixes (the run already
   caps the turn, so it should not).
3. Record a ledger row: F, the implied SD, the accuracy against the **0.67 ceiling**, and whether the arms differ.

Decision (pre-declared):
- **F <= 1.3** -> the early region does not open the card line either; the card line is CLOSED as a value lever. Go to the
  league (below) and to the corpus/nightly health checks.
- **F > 1.3** -> a card effect exists in the early region; the next experiment is the content features limited to that
  region (hand aggregates: sum TR, income, action count, max printed WP, duplicates) with a held-out-CARD evaluation of the
  per-card identity model, and the region calibration re-measured afterwards.

## The league (parallel, the new ruler)

`docs/LEAGUE.md` has the design. The blocker is blocks (a game is not reproducible from a seed, L336), so the first matrix
is UNPAIRED and says so.

1. Write `tools/league.ps1`: a roster of members (product bundle, the gate variants as held-out selves, NETWORK, SMART,
   RANDOM), the pair list, the compare command per pair, the JSON out per pair.
2. Run a small ring first (each member against 3 others, 400 games per cell) and fit Bradley-Terry from the pair results
   (wins/games, seats swapped), with the style table (cards built, phase mix) next to the rating.
3. Acceptance per the design doc: a new bundle replaces the incumbent only if its profile is not degenerate and its rating
   does not fall below the incumbent's CI lower bound on the HELD-OUT members.

## Housekeeping on every wake

- `git status` must show only the owner's own uncommitted files (AGENTS.md, ml/train_network_v2*.py, RegolithEaters.java,
  tools/value_cycle.ps1, ml/decision_profile.py). Do not touch those.
- `mvn -s .mvn/settings.xml test -Dtest=PhaseForkCaptureTest,PlanCodeContainmentTest,TableResourceCoverageTest,RelabelQArmSelectionTest`
  must stay green.
- Commit with a message that names the ledger row.

## Update 30/11 ~00:40 — the league's first finding changes the priority

L356: the **value alone** swings the win rate ~**30 points** (champion value_1 79.4 % vs gate_off, 76.9 % vs gate_on,
75.1 % vs hand_u1; mirror control 53.5 % [48.6, 58.3], i.e. a ~3.5-point seat bias that must be subtracted from every cell).
The gate null (L326) compared **two weak siblings**; the deployed value_1 is in another class. The card line stays closed
(L354/L355: even under SMART the arms are indistinguishable, F 0.67), but the VALUE line is wide open - and it is the axis
the owner always said mattered.

Next (in this order):
1. Finish the value-axis ring (3 cells still running: gate_off-gate_on, hand_u1-hand_m1, gate_off-hand_u1).
2. Add the ensemble members and the line bundle's value to the ring: `v2` = champion/value_2, `v3` = champion/value_3,
   `line` = D:/ares/bundles/2026-11-29_line/models/value_1. Cells: champion:v2, champion:v3, v2:v3, champion:line.
3. If the spread is recipe/corpus (a 30-point gap is enormous), the next experiment is ONE variable at a time on the corpus
   the champion used: (a) the same corpus with the gate recipe, (b) the gate corpus with the champion recipe. The league
   ranks the four values; the winner answers which factor carries the 30 points.
4. Every cell from now on reports the mirror-corrected score (subtract the seat bias measured in the mirror).

## Update 30/11 ~02:00 — the narrow optimum, and the last clean factor

L363-L367 pinned the corpus+recipe in three dimensions at once: **2 000 games of the champion's own corpus lose 87 %**
(volume), **adding other corpora loses 80-86 %** (distribution), **8 epochs lose 93 %** (training amount). No knob improves
value_1; the only lever left is **more games of the SAME generation**.

Running now: `ml/gen_corpus.py --games 2000 --matchups AGENT:AGENT:1` with the champion's flags (chunks at
`C:/ares/data/fresh2k`, ~1 000 games/hour with the full 13-type search, so ~2 h for 2 000).

When it finishes:
1. `py -3 ml/pack_dataset.py --data C:/ares/data/fresh2k --out C:/ares/pack/fresh2k`
2. `py -3 ml/train_value.py --packed C:/ares/pack/fresh2k --out C:/ares/runs/value/fresh2k_s1 --target margin --epochs 4
   --hidden 512,256 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --seed 1`
3. League cells (value axis, 300 games each, mirror-corrected):
   - `fresh2k` vs `vol2k` - THE clean test: 2 000 fresh games from the champion vs 2 000 games of the old replay corpus;
   - `fresh2k` vs `champion` (value_1) - how far a 2k fresh corpus is from the 20k one.
4. If `fresh2k` > `vol2k` by a clear margin, the distribution of the current player is richer and the path is a long
   generation (20k games, ~20 h over several nights). If they are equal, only volume matters and the same conclusion holds
   with a different wording: generate, and generate long.

Every acceptance from now on goes through `ml/league_accept.py` (mirror-corrected, pre-declared rule).

## Update 30/11 ~01:55 — volume confirmed cleanly; the last test is running

`rand2k` (2 000 games of rand20k, same recipe/epochs) vs value_1 (20 000): **8.7 % [6.0, 12.4]**. With the corpus held fixed,
2 000 games cost 91 % of the matches - **volume dominates, the source is second order at this scale** (at 2 000 games fresh
data still beat old data by 9 points, L369).

Running: `fresh18k` (18 000 more games with the champion's flags, 8 threads, ~1 game/s, chunks of 500). When it finishes
(~06:30-07:00):
1. pack `fresh2k + fresh18k` -> `C:/ares/pack/fresh20k`
2. train **three seeds** (`fresh20k_s1..s3`, the champion's recipe)
3. cells:
   - `fresh20k_s1` vs `value_1` (300 games) - the decisive equal-volume source test;
   - if it is not a loss, the fresh **trio** vs the old trio (`value_1,value_2,value_3` as a comma ensemble) 400 games.
4. If the fresh ensemble wins the mirror-corrected cell, it becomes the champion value: the bundle is five_it1's policy/phase/
   mulligan with the fresh trio, and the league acceptance (`ml/league_accept.py`) is the rule that records it.

If `fresh20k` loses: the replay corpus stays the anchor, fresh games are an addition (which we know dilutes when mixed, L364),
and the honest recommendation is to keep generating and keep the replay corpus as a fixed share.

## Final results of the night (05:30)

**L371-L372 — the self-generated corpus at the champion's scale:**
- fresh trio (3 seeds x 20 000 self-generated games) vs the old trio: **52.9 % [48.0, 57.7]**, mirror-corrected ~49.4 % - **parity**.
- fresh single vs value_1 single: **45.5 % [40.0, 51.2]**.
- The two cells bracket 50: the loop **reproduces** the champion's value but does not beat it. No acceptance; the champion stands.
- Sixth metric disagreement: the fresh trio's R2 0.58 / AUC 0.926 is worse than the old trio's 0.656 / 0.930, and its play is equal.

**Running:** a **30 000-game fresh corpus** (`fresh30k`, the champion's flags, 10 threads, ~6 h). The question it answers: is
the volume curve still rising at 20 000 games or has it plateaued? L370 says volume dominates and L372 says the loop can
produce that volume itself - so the next acceptance test is the trio trained on 50 000 fresh games against the old trio.

**What the morning should do (in order):**
1. Read the 30k result: pack (`C:/ares/pack/fresh50k` = fresh20k + fresh30k), train three seeds, the trio cell against the
   old trio via `ml/league_accept.py`'s rule.
2. If it is a gain: the champion value becomes the fresh trio and the bundle is five_it1's policy/phase/mulligan with it;
   then the loop is closed (generate -> train -> accept) and every night adds games.
3. If it is flat: the volume curve has plateaued at ~20 000 for this generator; the next lever is not more of the same games
   but a different GAME (stronger opponent in the matchups, or the exploration temperature) - one variable at a time.
