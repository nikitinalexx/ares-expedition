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
