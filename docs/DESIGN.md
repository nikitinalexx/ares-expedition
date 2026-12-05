# The player: bricks, ruler, plan world, and what "comparable" means

One page for the design questions. Evidence lives in `LEDGER.md` (row numbers below); laws in `METHOD.md`.

## 1. A player is eight bricks (not a model)

| # | brick | where it lives | notes |
|---|---|---|---|
| 1 | engine / rules | `RUN.json.commit` | two players on different commits are different players (L362) |
| 2 | policy | `models/policy` (14-15 heads) | a `--prev` chain: the champion has five links (L415) |
| 3 | search config | `RUN.json.flags` | 13 types, `phasePlayout`, `pairs`, `junkGate=MULLIGAN`, `junkMargin=50`, `determinize` |
| 4 | value trio | `models/value_1..3` | margin target, hand masked (268 columns), 20 000 games, R2 0.6557 |
| 5 | phase critic | `models/phase` | margin, masked, 18 000 games, AUC 0.913 - **the plan lives here** |
| 6 | mulligan critic | `models/mulligan` | margin, **unmasked**, 10 000 games, AUC 0.9132 |
| 7 | opponent used for a number | `RUN.json.measurement` | a number without an opponent is not a number |
| 8 | the measurement | `RUN.json.measurement` | games, date, CI; one 2 000-game cell carries +-2.5 (L204) |

**The comparison contract**: bricks 1, 3-8 identical, exactly ONE brick varied and named in the same sentence as the
result. Corollaries paid for: never compare a single critic with an ensemble; never compare across a commit.

## 2. The ruler is the league, never one matchup

- Members: the candidate, **past selves** (every accepted bundle, frozen by directory), **held-out selves**,
  **exploiters** (`RANDOM`, `SMART`, frozen `NETWORK`/`NETWORK_V2`). NETWORK and SMART are **anchors, never the ruler**
  (owner, 29/11).
- The evidence is a **cross-play matrix** (seats swapped); Bradley-Terry is only the summary. `ml/league.py`,
  `ml/league_run.py` (bundle cells use the value TRIO, and can play a pair both ways).
- Beside the rating: the **style table** (cards built, phase mix, standard-project share) so a rating gain cannot hide a
  degenerate player.
- Acceptance: not degenerate, and no loss beyond the interval on the held-out members. A single matchup never accepts.

## 3. A plan is tested by training a player IN a world (L418)

A plan (a hypothesis such as "draft in 5, build in 1 with the upgrade, 2 for blues, income 4") is a phase
distribution. **The weights below are the AGENT's, not the owner's** (L425): the owner gave a hypothesis and the
observation that NETWORK plays 1/2/5, never a distribution. Any style test from here treats the weights as an ARM
against the champion's own corpus as the control, and the UNIFORM profile is a mandatory arm (the null: maybe a
strong player has 0.2 for every phase). Nudging the
current player's phase pick measures the current player, not the plan (METHOD 1). The test is a loop:

```
lap k:  corpus = play(player_{k-1}, phaseProfile=P, rate=r_k)     # the world, written by the current player
        trio    = train_value(corpus, mask, champion recipe)      # card critics
        phase   = train_phase_value(corpus, margin, mask)         # the plan's critic
        mulligan= train_value(corpus, margin)                     # the candidate's own
        policy  = train_policy_ce(corpus, --prev player_{k-1})    # one more link
        guard   = play(no flag) -> per-phase distance to the world, measured in the CELL's config
        gate    = ml/brick_gate.py (calls comparable.py) must pass, else NO CELL
```

- **Verify the world's behaviour before generating at scale.** Ten games and a phase mix (or a blue-card count) tell you whether the
  arm does what its name says: on 05/12 a plan code meant to make the opponent an engine player produced **fewer** blue builds than
  our own seat (11.5 vs 14.6 a game) and it still called phase 3 in 15 % of picks - the code shapes cards and build phases, not the
  pick. The world that modelled the owner's wife needed a **distribution for the second seat only**
  (`-Dares.agent.phaseProfile2=1:0.25,2:0.35,5:0.25,4:0.10,3:0.05`, verified at 2.1 % of picks), plus the engine code for cards.
  A world is a claim about the games it produces, so it is checked like any other treatment.
- `phaseProfile=5:0.4,1:0.25,2:0.2,4:0.15` is a **distribution** (`-Dares.agent.phaseProfile`); `preferPhase=5,1,2` is a
  priority list that cycles and starves the economy (critic 01/12, section 3.1).
- A world can be **conditional**: `-Dares.agent.phaseProfileWhen=...` plus `-Dares.agent.phaseProfileCondition=` switches to a
  second distribution when the condition holds. Two conditions exist: `opponentBlueAtLeast:N` (the owner's "leave phase 3 when
  his engine is stronger") and `myBlueAtLeast:N` (the relative half, "call 3 when MY engine is fatter", 06/12); an unknown
  condition fails at start-up instead of never firing
  (owner's "leave phase 3 when his engine is stronger"). Generator-only: nothing about the profile is in the observation,
  so the player must have LEARNED the switch. Check that it fires with two short probes (base vs base+when) and compare the
  phase mix; a corpus-wide average is confounded by states where the phase is not even worth taking (04/12: 21.4 % -> 12.3 %
  in the probe, no visible difference in the pooled rows).
- **A world's states are ADDED to the player's own corpus, never substituted.** A member trained only in the conditional
  world read same-rows R2 0.585 against the champion's 0.625 and was refused by the gate (-0.041): a critic specialises for
  its world. Trained on world + the player's own 20 000 (40 000 games, same-rows 0.6286), the same world is worth
  **+1.2 points [50.2, 52.2] over 10 000 games** (L488) - half of a fresh on-policy corpus (+2.4), so a world complements the
  on-policy recipe instead of replacing it.
- The rate must keep the avoided phases **in the data**: at rate 1.0 the world had zero phase-3 games, so the phase
  critic extrapolated and the player hammered phase 3 in 27.6 % of rounds (L421). Keep every phase at >= 10 %.
- Iterate until the guard converges; the champion has five links, so >= 3 laps is the minimum for any claim.

## 4. What "comparable" means - and where the audit was wrong (critic, 01/12)

`ml/comparable.py` refuses a cell (non-zero exit) unless: value trio = **three DISTINCT samples** (one member per corpus
since L430/L431; three seeds of one corpus are interchangeable, L360) with the champion's mask and at its same-rows level;
phase critic with the champion's mask; the candidate's OWN mulligan; >= 3 laps; the guard within its bar.

Since 02/12 the gate is **executed, not quoted** (`ml/brick_gate.py`, L441): it reads the candidate's bricks from its own
`RUN.json`, **counts** the policy chain from `MODEL_INFO.json` instead of accepting a typed number, scores every member on
ONE common pack (`--common-pack` is mandatory - the own-rows fallback would refuse a good candidate for being trained on a
different corpus), and `league_run.run_cell` refuses to start a cell whose candidate fails, or whose two seats disagree on
the phase/mulligan weights (compared by content hash, since a bundle that re-uses an older critic records the older path).
`--gate-off` is the only bypass and it prints that the cell is a diagnostic, not evidence.

The critic's REVISE (docs/archive/CRITIC_BRICKS.md) corrected four things:

1. **R2 across two corpora is a distribution statement, not quality.** Same rows: champion 0.651 vs candidate 0.488 on
   `fresh20k` (neither trained there); on the candidate's own rows the sign reverses (0.507 vs 0.666). The bar must be
   **same-rows dR2 >= -0.03 with a clustered CI**, not "within 0.05 of 0.66".
2. **The guard was measuring the instrument.** `check_player.py` searches 3 types, the corpus was written by a 13-type
   search, so the champion itself sits 0.594 from its own corpus - more than the entire world-vs-champion separation.
   The guard must compare against **the world player under the cell's config**, per phase, +-0.05.
3. **Bricks missing from the audit**: the encoder hash per critic (the mulligan's is `bc44...`, not `99e2...`), the
   corpus itself (row cap, exploration, asymmetric corpora, a separate phase corpus), the **generator's commit** (the
   champion's corpus came from `ea291f2` + 5 dirty files, 375 commits back), the trio draw (7-9 points, L173), the policy
   seed, the exploration (a deterministic teacher makes L414's fixed point by construction), the cell artefact (command,
   critic paths, both directions).
4. **The chain is the treatment, not a borrowed brick.** Fair isolate: A = champion + k links on PLAN corpora vs
   B = champion + k links on CHAMPION corpora at the same volume (B exists at k=1: `ft20k_ce`, L414).

## 5. Open gaps in the machinery

- `mulligan2` does not exist: the engine has one mulligan critic for both seats, so "the candidate's own mulligan" is not
  deployable in a bundle-vs-bundle cell yet (the phase twin `valueModel.phase2` was added on 01/12).
- `plan_accept.py` has no `--candidate-phase`: the "next step" it prints judges the plan with the champion's phase critic.
- The champion's own corpus and its policy ancestor are **gone from disk**; a like-for-like same-rows comparison has to
  use a corpus neither side trained on (`fresh20k`).
