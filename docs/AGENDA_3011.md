# Today's autonomous agenda (30/11, owner's request: do not wait to be pushed)

Protocol on EVERY wake-up (a background timer resumes the session):
1. **Re-arm the next timer first** (Start-Sleep 1500 s in the background; a 3600 s backup as well).
2. Do the next unfinished item below, commit, append the ledger row.
3. If an item is blocked on a measurement, check it, else move to the next item that is not blocked.

## Queue (in order)

1. **Decision-gap arm at scale** (running: 600 games, half the seats carry the plan bit, `-Dares.agent.preferCards` = the
   56 rarely-built cards). Read with `ml/gap_arm.py --pack C:/ares/pack/gaparm300 --bit 1`.
   - Acceptance: treated conversion >= 0.30 (currently ~0.57 in a 6-game probe against 0.33 control); margin difference
     >= -2; record both. If the conversion rises but the margin falls below -2 -> the cards are bad, `gap_allowlist`.
2. **Temperature exploration** (own play, no external opponents - the owner rejected AGENT:NETWORK/SMART corpora):
   - generate 2 x 2 000 games, `-Dares.agent.temperature=0` (control) and `=1.0` (treatment), same flags otherwise;
   - compare card/phase coverage (`ml/card_offered.py`, `ml/action_coverage.py --allow-plan-codes` if needed);
   - train a value on the T=1.0 corpus (3 seeds) and play it against the same-corpus control trio: the league decides.
3. **Plan-code styles** (already in the code): `planRandom=true`, `planNudges=true`, `planNudgeRate=0.5` - one coherent
   style per game; measure whether the corpus gains styles the greedy generator never produces (coverage + phase mix),
   then the same league cell.
4. **The build-card forcing at 100 %** (the arm still leaks ~40 % of the decisions to the search): find the remaining path
   with the `[PREF-REAL]` / `[PREF]` counters, and make the forcing total (a targeted change, tested).
5. Only after 1-4: the bundle update (a fresh trio that beats the old trio by the mirror-corrected rule) and the nightly
   integration (`ml/league_accept.py` in the night's acceptance step).

## Hard rules while working

- Acceptance is the league's mirror-corrected lower bound > 50 %, never AUC/R2 (six disagreements so far).
- No external-opponent corpora (owner, 30/11).
- A mechanism counts as wired only when a counter or a per-card census says so (two silent no-ops already: L375, L376).
- Tests green: `PhaseForkCaptureTest`, `PlanCodeContainmentTest`, `TableResourceCoverageTest`, `RelabelQArmSelectionTest`,
  `PreferCardNudgeTest`. Owner's uncommitted files untouched.

## Correction to the instruments (L381)

- The "gap quadrant" is the BOTTOM QUARTILE by construction - it can never measure breadth. Use **distinct cards built**
  and **median builds per card** for coverage; the quadrant only says WHICH cards are in the tail.
- Measured: 266/300 cards are built at least once, no offered card is never built, so the loop's problem is DEPTH, not
  discovery. The rotation redistributes depth; the union-vs-control cell decides whether it costs strength.

## Results so far today, and what they change

- **Style arms are free**: forcing rarely-built cards costs nothing in margin (L378, -0.03) and a style-shifted corpus
  trains a value that plays as well as the control at equal volume (L379, 49.9 %).
- **Temperature is free too** and widens practice (L380, 52.2 % against the control).
- **Coverage is not a breadth problem**: 266/300 cards are built at least once and no offered card is never built; the
  problem is DEPTH, and my "gap quadrant" (a quartile) could not measure breadth (L381).
- **Two styles in one corpus beat the same volume of plain games** (L382/L383): 56.5 % [52.1, 60.8] raw, the pair's own
  mirror is ~-1 point, corrected ~57.3 % [52.9, 61.6] - the first ACCEPTED gain of the style line, on a 1 500-game
  confirmation now.
- **The seat bias must be measured per pair**: the +3.5 I had been subtracting everywhere was one mirror whose CI included
  50; this pair's mirrors give -0.8 / -1.3.

## Next after the confirmation

1. If 1 500 games confirm: scale the rotation (4-6 disjoint style arms x 1 000 games), the same league cell; the gain
   should grow with the number of styles if the mechanism is real.
2. Then the real prize: a value trio on the rotated corpus against the DEPLOYED trio (`value_1..3`) - the acceptance that
   would make it a new champion value, with the bundle kept on five_it1's policy/phase/mulligan.
3. Keep `ml/league_accept.py` as the acceptance instrument and always run the pair's own mirror.

## Queue after the 16:00 findings (L388-L392)

Closed today: the frozen-scale experiment (a CLEAR LOSS: 17.4 % against value_1 while its money resolution looked better,
L391); the "23 sigma" and "5 heat" anomalies (both my unit errors - heat is /100 and the corpus holds 53 heat, plants 63,
and the value resolves them linearly, L392); "events ~1 per game" (a capped-corpus artifact: 10.46 events per game on 200
uncapped games, L387).

Live question: the corpus's rich TAIL is thin (heat >= 30 is 0.0 % of states, p99 is 10). The value extrapolates linearly
there, so the tail is a guess rather than a blank - worth a corpus that puts more games in it.

Running (item 1): the **income-style corpus** - 2 000 games with `planRandom=true, planNudges=true, planNudgeRate=0.5`,
whose income bit makes half the games build income cards (the existing plan-code nudge, no new code). Then:
  - census: does the tail get richer (share of states with heat/plants >= 30, mc >= 200)?
  - a trio on it vs the plain 2 000-game control (`fresh2k` trio), 1 500 games, the pair's own mirror.
  Acceptance: the mirror-corrected league lower bound > 50 %; the census is a gate, not the acceptance.

Then (item 2): the style rotation at 3 000+ games, because its effect (~+2.5 points, L389) is below the resolution of a
1 500-game cell and the day's lesson is that a 500-game cell overstated it by half.

Then (item 3): the bundle - a value trio that beats the deployed one by the rule, with the policy kept on five_it1.

## The scale experiment (started 17:45)

The style line's honest status (L395): a ~+2-3 point signal, comparable to the pair's own seat bias, so 1 500-game cells
cannot decide it. The decision is therefore made at SCALE:

- **`ml/rot_gen.py`**: ten disjoint sets of the least-practised project cards (258 cards split into 10 groups of ~26 by depth),
  2 000 games each with `planRandom` and the arm's bit -> a **20 000-game style-rotated corpus**, the same volume as the
  deployed value's corpus. Running with 6 threads (~6 h).
- Then: pack the ten arms as one corpus, train a trio, and play the **deployed trio** (value_1..3) - 5 000 games, with the
  pair's own mirrors. That is the only cell whose answer can matter: a value trained on a rotated 20k corpus against the
  value trained on a plain 20k corpus.

If it wins by the rule, the champion value becomes the rotated trio (policy/phase/mulligan stay five_it1's) and the loop
"generate with styles -> train -> accept by the league" is closed. If it does not, the style mechanism is real but too small
to move the deployed player, and the honest conclusion is that the corpus style is not where the remaining strength is.

Also running: the composition cell (`kinds` = income + gap-card styles against `uni` = two gap-card styles, 3 000 games) -
whether DIFFERENT KINDS of style compose.
