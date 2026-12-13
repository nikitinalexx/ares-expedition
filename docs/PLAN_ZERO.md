# The ZERO seed lineage - v3 (after Review 33; for the critic's third signature)

## v4 amendments (Review 34, `docs/reviews/critic_plan_zero_round3.md`; commit after `edf7be2b`)

1. **The gate separates the ladder from the deployment.** A LADDER cell binds: the gate's own-rows rows (R2 >= 0.6057, the
   masks, the volume, the member/exemption shape with the three distinct hashes), the two shape defects below, and Z2 + the
   profile. The foreign-pack dR2 / phase AUC / the constant mulligan bar / the lap count bind only the DEPLOYMENT gate - and
   the record now carries the reason: the SERVED champion reads R2 **-1.05..-0.76** on the seed's pack against the
   candidate's 0.20 on the champion's, so that bar orders the pair of worlds, not the pair of bricks.
2. **The mulligan's constant bar (0.8632) is DELETED** in `comparable.py`: it sat 0.298 above the champion's own same-rows
   reading (0.5654) and above the target's ceiling (0.554-0.558, L496). The same-rows row stays and the mask row stays.
   The zero cannot produce a mulligan brick (its discard labels are random, its margin sd 0.670): the brick is DECLARED
   null by construction, priced by the cell; no port of the champion's mulligan (the plan's premise forbids it).
3. **`--lineage-cycle N`** (`comparable.check` + `brick_gate`): the policy chain must be exactly N laps, the chain row
   leaves the ladder's gate, and the one-corpus exemption is refused beyond cycle 1. The ladder IS the chain.
4. **The derivative's "measured null" is withdrawn as one draw**: one extra training seed gives one difference, not an SD.
   The 3.0 bar is cited from L560 (four seeds, sd 1.2) and L204 (cell SD 1.28 at 2 000) - `SD(diff) = 1.48` at
   4 000/direction -> 95 % = 2.9. A cycle-specific null would need k >= 3 draws (~a night); not bought.
5. **The audit's raw deletion** no longer ignores errors and sizes BEFORE the delete (Review 34, E.1: the two defects L548
   pinned, re-introduced by the new `C:/ares/spl` root).
6. **The seed pack's recipe is PATCHED** (Review 34, E.2): the fix landed 14 minutes after the pack and the raw is gone, so
   the three rules (`buildAlways`, `phase3MinActive=99`, `spMinMc=51`), the `generator: "zero"` and a `recipe_patch` note
   citing the launch log's `[GEN]`/`[CONFIG]` lines were written into `C:/ares/pack/seed_zero/manifest.json`.
7. **The inherited `search.junkMargin=117` is a threshold in the champion's V units** (Review 34, E.4): the candidate's V
   prediction sd is 0.55 against the champion's 1.5, so the gate is ~2.7x stricter for the new player. DECLARED; the
   200-game profile reads the junkGate's fire count per game and the effect is priced by the cell.
8. **The `BUILD_INPUT` head is absent** (the zero's corpus has none): declared; the search ranks the slot when the trio is
   loaded, and the 200-game profile counts how many `BUILD_INPUT` decisions fall to the uniform fallback. Cycle 2's corpus
   (the cycle-1 player builds) restores the head.
9. **The pre-screen**: Z2 and the profile are named: `ml/check_player.py --model <bundle>/models --games 200` plus the
   behaviour read (phase-3 rate, build-stop share, the card channel, the `BUILD_INPUT` fallback count, the mulligan's
   discard rate, the junkGate fire count).

Status: **v1 was REFUSED** (Review 32, `docs/reviews/critic_plan_zero.md`).
five cheap items: the trio shape (cycle 1 was unbuildable), the derivative bar (2.76 misread its own noise), signature
clause 4 (the champion fails it), clause 1 as a conjunct (a stronger player could be rejected), and the unstated player
configuration. v3 is v2 with those five written in, and with the world's sentence CORRECTED by measurement.

## The seed (SIGNED by Review 33; measured, packed, pinned)

`gen_corpus --zero --bundle 2026-12-12_ach1282` strips search/policy/critics/plan nudges and forces layout `2026-12a`;
the three rules arrive through `--set` (`buildAlways`, `phase3MinActive=99`, `spMinMc=51`) and are now recorded in the
recipe and in the corpus identity. 20 000 games, seed 1201, cap 16, `AGENT_R:AGENT_R`, 171 games/s.

| the five identity checks | measured |
|---|---|
| no learned player | `[POLICY] NO MODEL LOADED`, `[SEARCH] OFF`, **0** neural calls, **0** search calls, 10 929 928 fallbacks, and the new `[ZERO]` line |
| the width | obs 1282, hash `bb5a02d3f816b7bb` - the served champion's own |
| the floor, both directions | 0.00 % paid SP below 50 MC (0 of 125 866 phase-3 rows), 93.19 % at 50-60, 86.95 % above 60 |
| the build draw | uniform among the affordable cards (223-268 distinct cards), never index 0 |
| the seats' phase 3 | **0.000 %** both seats over 20 000 games |

The corpus: 2 550 460 rows (127.5/game), 320 000 `PICK_PHASE` rows (+49 % over the champion's phase brick of 214 131),
the pack 8.63 GiB, `disk_audit` PINNED (`seed_zero` added to the pin list), the 43.5 GB raw deleted at pack time.

### The world, corrected by measurement (Review 33, finding 2 - the v2 sentence was wrong)

The zero's games run **33.62 rounds** (min 19, max 60; the runner's own `rounds` field), not 17 - the "17" was the median
round of the capped rows, i.e. the middle of a 34-round game, and `ml/seed_report.py` now prints both, labelled. And the
zero does **not** terraform less: it buys the map.

| channel (points per seat) | the zero (20k) | the served champion (L725) | difference |
|---|---|---|---|
| TR | **32.5** | 28.7 | **+3.8** |
| forests | 12.2 | 10.5 | +1.7 |
| awards | 10.8 | 10.6 | +0.2 |
| cards | **1.75** | 10.4 | **-8.7** |
| resources on cards | **0.93** | 20.5 | **-19.6** |
| milestones | 1.4 | 4.2 | -2.8 |
| total | **59.6** | 85.0 | -25.4 |

**The zero is a map-buyer with an empty card economy**: it takes a paid standard project on 93-87 % of the phase-3 menus
above 50 MC (~7 paid SPs per game), and its card channel is 6 % of the champion's. That is the basin the ladder must
develop, and it is a statement about the world, not about a brick.

**The band is retired.** 60.2 (200 games) is the zero's own level, not a deviation from the legacy `RANDOM` seat's 74.7 -
a different algorithm by design. The guards are: the five identity checks, the **replication** (60.2 at 200 games, 59.6 at
20 000, -0.6 between samples) and the **degenerate-world screen** (score p1/p5/median/p95/max = 42/46/59/76/124; no
0-score seat, no stalled game, no type with 0 rows).

### The basin is the owner's call, and one lever is free

"The zero is broke" was wrong; the true sentence is "the zero is a map-buyer". If the owner wants the seed's card economy
alive, the cheapest lever consistent with his four rules is **`-Dares.agent.sell=false`** (voluntary selling is a behaviour
he never specified, default-on for AGENT seats; removing it simplifies the zero and leaves the hand intact) - one flag, one
200-game smoke. A softer SP take-rate at the threshold (50 % rather than 93 %) would need his word, because it is a
softening of his rule. Neither is applied: the seed is SIGNED as it is.

## The flow (the critic's five refusals written in)

### The trio shape (refusal 1): B1 at cycles 1-2, B2 at cycle 3

One corpus exists at cycle 1, and `comparable.require_distinct_corpora` refuses three seeds of one pack, while the
copy shape is refused for a fresh candidate and measured at -6.6 points (L684). So:

| cycle | corpus | the trio |
|---|---|---|
| 1 | the seed pack (20k) | **B1**: three DIFFERENT nets trained on the seed pack (seeds 1, 2, 3) under a new, explicit exemption `distinct_members_one_corpus` in `comparable.py` - a sibling of `allow_extra_mask`, justified by: no second corpus exists, the members are three nets (not one net copied), and the shape is retired the moment a second corpus exists |
| 2 | 18k, player 1, **asymmetric** (seat B = the cycle-1 player via `--opponent-bundle`) | **B1** on the c2 pack |
| 3 | 18k, player 2 | **B2**: {member(seed 20k), member(seed+c2 38k), member(seed+c2+c3 56k)} - three DISTINCT packs and three volumes, the champion's own shape (L656), no exemption |

The volume accounting is the pipeline's own: `train_value` writes `games` = distinct game ids in the pool, and
`comparable.effective_volume` reads exactly that, so a merged 20k+18k pack reads 38 000 against the 18 000 bar. The
cumulative member is built by `pack_merge` (a merge, not "the pack plus new games": no trainer takes two packs), and each
mix dies the moment its member exists (L521).

### The derivative (refusal 2): 2 x SD at the cell size actually run, plus a measured null

2.76 is a range of four cell scores from a MEMBER swap at mixed cell sizes (L560) - not the interval of a cycle-to-cycle
difference. The derivative is re-derived: two ladder cells at **4 000/direction** have SD 0.75 on cell noise alone
(SE 0.53 at 8 000) and 1.48 with the training/composition term, so

- **the cycle bar is 1.5 (cell noise alone) and 3.0 with the composition term** - the plan uses **3.0**, because a cycle
  change is a rebuilt trio, not one member;
- **the null is measured, not assumed**: the same cycle's training is repeated with a second training seed (one extra
  training, minutes, no new corpus) and celled identically; its difference from the first is the null the 3.0 is compared
  against. If the measured null exceeds 1.5, the bar becomes 2 x the measured SD and the record says so.

### The signature (refusals 3 and 4): a diagnostic with two pre-registered consequences

| # | clause | measured by | consequence if missed |
|---|---|---|---|
| 1 | our phase-3 pick rate: **<= 5 % at cycle 1** (identity check - the seed is 0.000 % by design), **>= 12 % by cycle 3** | `seed_report.py` / `phase_mix.py` | if the candidate clears the strength bar: **ships**, and the miss is the trigger for the named next attempt (the callable-phase-3 seed). If it misses the strength bar too: the derivative rule decides |
| 2 | the phase-3 menus ~20 % of rounds | Z0 identity only (the census is censored by the row cap; at cycle 2 the seats can call it and clause 1 measures that) | reported, never a veto |
| 3 | `BUILD_CARD` stop **<= 70 % by cycle 3** (seed 82.4 %, champion 38 %, L699) | the pack's chosen-id histogram | report; a 70 %+ cycle 3 is the poverty finding |
| 4 | the card+resource channel **>= 30 % of the champion's** (>= 9.3 of 30.9 points) by cycle 3 | `seed_report.py` prints the split | report; it prices the recovery of the channel the seed lacks |

**The signature is NOT a conjunct of the strength verdict.** The verdict is the pooled swap (below); the signature's misses
are findings with the consequences above. A 53.0 % player at 8 % phase-3 ships and its signature is the next line's brief.

### The player's configuration (refusal 5): fixed, identical for the ladder and the cells

The candidate bundle carries the **served bundle's RUN.json flags verbatim**, with only the model paths replaced by the new
bricks: `ares.agent.search=oneply`, the 13 `types`, `search.phasePlayout=true`, `search.playout=MULLIGAN`,
`search.junkGate=MULLIGAN`, `search.junkMargin=117`, `search.determinize=true`, `determinizeSamples=1`,
`ares.obs.layout=2026-12a`. Nothing is added or removed per cycle, and the same flags appear in the bundle's RUN.json, so
the evaluation config is the deployment config (METHOD 16/32). The search is ON because the deployed player has it: the
cell measures the bricks, not a flag nobody declared.

## The evaluation and the bar

- `ml/league_run.py --axis bundle` (NOT `bundle_accept`, which gives one value trio to both seats), the A/B swap,
  **4 000/direction** (8 000 pooled, SE 0.53).
- **The verdict: pooled swap >= 52.5 % with the CI low > 50.5.** The two directions are diagnostics (L718: a forward +2.3
  that was pure seat effect). The power is stated: ~50 % against a true +2.5, ~15 % against +1.5 - accepted for a
  new-basin candidate; the derivative protects the spend.
- The deploy gate unchanged: two 16 000-game arms vs NETWORK (700/701), unpaired, >= 67.0 with the CI low > 66.6 (L627).
- The old vs new champion: at the very late stage, qualitative.

## The pre-screen

- **Z0**: the five identity checks + the game length (33.62 rounds) + the channel split + the degenerate screen. Fails ->
  the seed is not the seed. (Signed; kept as a re-check per regenerated corpus.)
- **Z1**: the decision mix (builds/round, the standard-action take-rate by MC band, blue activations, draft declines) -
  the novelty instrument Review 31 names; L1 reported, never a bar.
- **Z2**: the cycle-1 player 200 games vs RANDOM within 5 points of its class.
- **The gate**: `ml/comparable.py` on every trio BEFORE its cell (volume, distinct corpora or the declared B1 exemption,
  R2 >= 0.6057 on the candidate's own rows). The R2 on a random world is unmeasured; a refusal there is a gate finding,
  recorded, not a cycle failure.

## The disk (numbers corrected; the audit extended)

| object | measured |
|---|---|
| the seed raw | **43.5 GiB** (2.18 MB/game), deleted at pack time |
| the seed pack | **8.63 GiB** (0.2 x the raw - the pack is far cheaper than the E table assumed) |
| a cycle raw (18k) | ~39 GiB, deleted at pack time |
| a cycle pack | ~9 GiB |
| the c2 peak | ~39 raw + 9 pack + 9 seed pack ~ **57 GiB** (C: has ~90) |

`disk_audit.py` now scans **`C:/ares/spl`** as well as `C:/ares/data`, so the flow's own raw is in the report it prints
before each pack step (it was invisible: "RAW: 0.0 GiB" on the day the seed's raw was 43.5 GiB). The 25 GiB floor stays
`gen_corpus`'s preflight. Nothing new on D:.

## Risks

- **The zero has no card economy** (cards 1.75): the ladder's first job is to grow the channel that is empty; the
  signature's clause 4 prices it, and the economy is the named constraint change if the ladder stalls.
- **The phase brick's cold start**: cycle 1's `PICK_PHASE` menus have no phase-3 candidate (`PickPhaseDecisions.build`
  removes it), so the first phase brick never sees the choice the lineage exists to test - declared; cycle 2's corpus is
  checked for phase-3 picks before its phase brick is judged.
- **The gate's R2 on a random world** is unmeasured (`comparable.py` before the cell decides).
- **The floor's endgame exception**: `AgentDecisionService.endgame` offers the paid projects ALONE (the agent's own
  endgame menu has no stop), so the floor is gated on a stop being present; 14 721 rows (4.6 %) of the seed are that menu.
- **The disk**: the numbers above; the audit prints at each pack step.

## The one number

**The null derivative of one cycle (one extra training seed, same pack, celled identically) - the number the 3.0 bar is
compared against.** Then the ladder: cycle k beats k-1 by > 3.0 (or 2 x the measured null SD) or the line hands over to
the named next attempt (**the callable-phase-3 seed**), and if that fails too, the constraint to change is the **economy**:
a world where a seat can afford a card (the zero's empty card channel is the measurement that asks for it).
