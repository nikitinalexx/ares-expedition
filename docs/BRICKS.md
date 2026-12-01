# The bricks: what the champion is made of, and what the candidate must own to be comparable

Owner, 01/12: *"Из каких кирпичиков сложен чемпион? По каждому из этих кирпичиков нужно проверить претендента и убедиться,
что каждый из этих кирпичиков именно претендентский, а не чемпионский, и при этом кирпич сделан на том же уровне
качества, что и чемпионский. И только тогда можно будет сравнить."*

The rule behind it: a comparison is between two players, each built to its own spec at its own quality. If the candidate
borrows the champion's parts, or its parts are half-trained, the cell measures the borrowing, not the plan.

## The audit (champion `2026-11-27_five_it1` vs the world candidate `w0_*`, 01/12 14:10)

| brick | champion | candidate `w0` | own? | same quality? |
|---|---|---|---|---|
| **policy** | `train_policy_ce`, `prev=1120_clean5000` (a chain), corpus `five1126_2210_1`, 2 epochs, rows/game 8, 14 types | `train_policy_ce --prev <champion>`, corpus `w0_merged` (10 000 world games), 2 epochs, rows/game 8 | **no** - it is a fine-tune OF the champion, i.e. the champion is its initialisation (the champion itself is a chain, so the recipe matches, but the ancestor is borrowed) | **no** - 10 000 games vs the champion's corpus, and one lap against five |
| **value trio** | 20 000 games, 1 451 416 rows, batch 4096, 4 epochs, lr/wd 1e-3, hand masked (268), **R2 0.6557, AUC 0.9297** | 10 000 games, 771 858 rows, same recipe, masked, **R2 0.377 / 0.377 / 0.381, AUC 0.916 / 0.918 / 0.917** | yes | **no** - half the volume and **R2 0.27 lower** |
| **phase critic** | 18 000 games, target margin, masked, **AUC 0.913** | 10 000 world games, margin, masked, 66 599 PICK_PHASE rows, **R2 0.327, AUC 0.9055** | yes | **no** - half the volume, and the corpus has **zero phase-3 rows**, so the phase the world avoids is an extrapolation (the 27.6 % phase-3 hammering, L421) |
| **mulligan critic** | 10 000 games, target margin, **unmasked** (0 dropped), AUC 0.9132 | **the champion's** (`plan_accept.cell` hardcodes `valueModel.mulligan=<champion>/mulligan`) | **NO - borrowed** | n/a |
| **search config** | 13 types, `phasePlayout`, `pairs`, `junkGate=MULLIGAN`, `junkMargin=50`, `determinize`, `playout=MULLIGAN` | identical (the champion's `RUN.json` flags) | **borrowed** | yes - and it *should* be: the config is the deployment, not a candidate brick. Declare it, do not score it |
| **engine / classes** | shared commit | shared commit | shared | yes (the league's row 362 rule: one commit for all members) |

## What the table says

1. **Nothing in the candidate is at the champion's quality yet.** Value R2 0.38 against 0.66; phase 0.327; policy one lap
   against five; mulligan borrowed outright. A cell now would measure "a half-built player against a finished one" - the
   table-and-butter comparison the owner named.
2. **The candidate does own its card critics and its policy in the sense that matters**: they were trained on the world's
   games, with the deployment's recipe. The *ancestor* is the champion (the `--prev` chain), which is legitimate - the
   champion was built the same way from `1120_clean5000`.
3. **The mulligan is the one brick that is purely borrowed.** It must be trained on the world corpus before any claim,
   because the mulligan changes which cards the player keeps, i.e. what the plan has to build with.
4. **The phase brick is the one with a blind spot**, not just less volume: a corpus with zero phase-3 games cannot teach a
   critic to price phase 3. Volume alone would not fix it; the nudge rate must leave the avoided phase in the data.

## The spec for a comparable candidate (pre-declared)

| brick | requirement |
|---|---|
| corpus per lap | **20 000 games** (the champion's value volume), profile rate 0.5 for lap 1, decaying 0.5 -> 0.3 -> 0.1 -> 0 |
| laps | until the guard converges (the player's mix stops moving toward its own corpus), minimum 3, the champion had 5 links |
| value trio | 3 seeds, same recipe, masked; **its own held-out R2 within 0.05 of the champion's 0.66** before any cell |
| phase critic | margin, masked, trained on a corpus that CONTAINS the phases the plan avoids (rate < 1), AUC within 0.05 of 0.913 |
| mulligan critic | trained on the world corpus, margin (the champion's mulligan is unmasked), AUC within 0.05 of 0.9132 |
| policy | one `--prev` link per lap, so after k laps it has k links like the champion's chain |
| config | the champion's flags, declared as borrowed |
| guard | player mix closer to its corpus than to the champion's AND L1 <= 0.30 |
| cell | only then: A/B swap, 2 500 per direction, each side with its own critics |
