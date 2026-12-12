# N2 pre-screen: is the terminal phase label POLICY-CONDITIONAL? (plan, 14/12)

Status: **for the critic's signature.** Both phase lines are dead (L712-L715): the 4-world terminal judge cannot select a
better phase over the deployed playout, and a 2-round playout buys +0.65 [-0.32, +1.68]. The remaining question is whether
the *label* is a property of the position or of **our own continuation** (METHOD 1). If the candidate ordering changes
when our continuation changes, a better teacher (N2) has a lever; if it is stable, the label is not policy-conditional and
the only remaining lever is the ruler (N3, the owner's call).

## Why the current instrument cannot answer it

`endMargin` (`OnePlySearch:3031`) plays the candidate's line to `GAME_END` with **our seat at the current AGENT** and the
other seat optionally at `judgeOpponent`. So `-Dares.agent.search.judgeOpponent=NETWORK` changes the **opponent**, not our
continuation - the wrong variable. The N2 question needs **our** seat's continuation changed, with the opponent held fixed.

## Instrument (measurement only; no live-path change)

1. **`judgeSelf`** (`-Dares.agent.search.judgeSelf=SMART|NETWORK`): in `endMargin`, set **our** seat's difficulty to
   `judgeSelf` before the playout; the other seat stays the current AGENT (or `judgeOpponent`, default AGENT). `judgeSelf`
   without `judgeAudit=true` and `judgeDump` **fails startup** (a flag that can do nothing must fail).
2. **A deterministic sampler**: `judgeSample()` currently uses `ThreadLocalRandom`, so two runs audit different decisions.
   Replace it with a hash of the decision's base seed (`Math.floorMod(seed, 1_000_000) < rate * 1e6`); the seed is
   deterministic (`nextSeed` is a hash of the state, seat and menu).
3. **Single-threaded runs** (`--threads 1`) so the global `judgeMax` cap audits the same first N decisions in the same
   order under both continuations.

Two runs, 500 games/seed 95, 4 worlds, `judgeMax=200`, a sample rate that yields >= 200 audited decisions: control
`judgeSelf=AGENT`, treatment `judgeSelf=NETWORK`. Join the dumps by `(game, seat, round, ids)` (and the obs hash as a
check).

## Readout and pre-registered bars

Per joined decision: the Spearman correlation of the per-candidate 4-world mean margins under the two continuations, and
whether the argmax agrees. Aggregate: the mean Spearman, the argmax-agreement share, and the paired gain of one
continuation's pick over the other's on the same margins.

- **The label is policy-conditional (N2 is licensed)** if the mean ordering Spearman is **< 0.50** or the argmax
  agreement is **< 60 %**. Then the next step is N2: a better continuation teacher (~2 days of Java + one judged corpus),
  and its first check is that the *stronger* continuation moves the ordering in the right direction.
- **The label is stable (N2 is not the lever)** if the mean Spearman is **>= 0.70** and the argmax agreement is
  **>= 80 %**. Then the limit is the world noise, and the next attempt is **N3, the ruler**: more games per arm or a
  lower-variance paired design, priced before it is proposed (the owner's call).
- Between 0.50 and 0.70: report and do not spend the 2 days; the next attempt is N3.

## Cost and failure modes

- ~1-2 h (200 decisions x 4 worlds x ~5 candidates x full game, twice, single-threaded). No corpus, no cell.
- **Failure mode:** `NETWORK` is a *different* continuation, not a *better* one. The pre-screen answers "does the label
  depend on the continuation", not "would a better one help". If it is unstable, N2's own pre-screen must show the
  stronger continuation moves the ordering toward the terminal best; otherwise N2 is a different label, not a better one.
- **A null is not a closure of the direction:** if stable, the label is a property of the position under our own play,
  and the constraint that binds is the **ruler** (the effect is real but below the 4-world noise), which is N3, priced
  and the owner's call.
