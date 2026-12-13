# The ZERO seed lineage: a from-scratch fighter from the absolute zero (plan, 15/12; for the critic)

Status: **for the critic's signature.** The owner's final spec: start from **absolute zero** - a random fighter that plays
phases 1-2 and defers the expensive standard projects - and from that same zero bring it up to a new champion with the
usual flow. The old and the new champion are pitted together ONLY at the very late optimized stage, for the qualitative
two-strong-players data.

## The seed (implemented, generating)

- **RANDOM decisions in the 1282 architecture (`AGENT_R:AGENT_R`), not the legacy `RANDOM`.** The legacy RANDOM logs
  **0 rows** (its decisions never pass `AgentDecisionService`), so a value/policy cannot train on it; `AGENT_R` (the same
  agent, uniform random decisions) is the same absolute-zero behaviour **with the rows** (1282 obs + candidates + the
  chosen).
- The owner's generator rules:
  1. **Ignore phase 3 maximally** (`-Dares.agent.phase3MinActive=99`): the random never picks 3; the phase 3 is played
     by the **dummy** (the shared pick), so the heat/plants shed and the rare blue actions still occur.
  2. **Always build in phases 1-2** when affordable (`UniformRandomAgent` non-stop + `-Dares.agent.buildAlways=true`).
  3. **In phase 3, stop vs action -> action** (`PERFORM_BLUE_ACTION` added to the act-over-stop list).
  4. **The expensive standard projects only with MC > 50** (`-Dares.random.spMinMc=51`; the `UniformRandomAgent`'s
     STANDARD_ACTION drops the SP_ kinds below the floor). The early game is <50 -> the projects are deferred.
- The corpus: 20 000 games, both seats the constrained random, the seed 1201; the raw on C:.

## The flow (the owner's "usual flow")

From scratch, **not warm-started from the champion**:

| cycle | corpus | generator | the flag |
|---|---|---|---|
| 1 | the zero seed (20k) | the random | on (the seed) |
| 2 | 12k | player1 | the seed's rules off (the learned player plays) |
| 3 | 12k | player2 | off |

Each cycle: the pack, the trio (3 seeds), the phase, the mulligan, the policy, the bundle; the player measured vs the
**served champion** in the same cell. The new champion is the cycle-N player that reaches (and, if the bar allows, beats)
the champion.

## The pre-screen (cheap, before the 2-night spend)

- **PS-0 (the seed fires):** rows > 0; the achieved phase mix (phase 3 ~5-10 % from the dummy, p1+p2 >= 0.50); the mean
  score/rounds coherent with a random world.
- **PS-1 (the basin):** the cycle-1 player's mix vs the **plain `AGENT_R`** (the same recipe, the unconstrained random):
  **L1 >= 0.10 above the trainer-seed noise floor** (the trio's three seeds on the same corpus). If L1 < 0.10 the seed
  rules do not determine the basin and the premise is refuted in ~3 h.
- **PS-2 (the lift):** the cycle-1 ladder (the cycle-1 player vs the champion, 2 500 one-way): the climb is a series, not
  one number.

## The evaluation and the bar

- The candidate vs the served champion, the A/B swap, 4 000/direction, both seats.
- **The new-champion bar:** pooled **>= 52.5 % [CI low > 50.5]**, both seats >= 50, **and** the shape signature (the
  phase mix, the builds, the channel). 50.0-51.5 with the mix moved = a within-basin / parity finding (report, do not
  ship). The parity itself (the from-scratch reaching the champion's strength) is the owner's first target; the beating
  is the bar.
- The deploy gate: two independent 16 000-game arms vs NETWORK (700/701), unpaired, >= 67.0, the league clean.
- **The old vs new:** at the very late stage, the served champion vs the new champion (the two strong players), the
  qualitative data.

## Risks the critic must weigh

- **L415:** a from-scratch policy loses (47.0 vs 49.9). The ladder is the mechanism; the first link is the seed. The
  climb's plausibility (the record's cycles paid +1.45/+0.86 near the teacher's ceiling) and the cost (cycles 4-5 if
  3 is short).
- **L672:** the recipe is saturated; the recipe is held fixed and the **data** is the only variable.
- **The zero's strength:** the random's games are chaotic; the value/policy from the zero may need more cycles than the
  champion's 5 links. Pre-register the ladder and the cost of the extra cycles.
- **The gate:** a different-distribution candidate cannot show the champion's R2 on the champion's pack (L699); the
  same-rows are reported, not applied; the cell is the verdict; the volume/distinct-net checks bind.
- **The disk:** the seed raw ~64 GB; the 20k EXPERIMENT packs were freed (the owner's instruction); all on C:.

## The one number

**PS-1's L1 (>= 0.10, above the trainer-seed noise floor)** - the premise test, ~3 h; then **the cycle-1/2/3 ladder vs
the champion** (the series); the **52.5 % [CI low > 50.5]** is the cycle-N bar with N priced; the old-vs-new at the very
late stage.
