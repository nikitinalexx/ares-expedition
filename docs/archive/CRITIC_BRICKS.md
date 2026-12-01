# CRITIC_BRICKS — independent, adversarial review of `docs/BRICKS.md` (01/12 14:10)

Role: independent critic, METHOD 27/28. I did not write the brick audit and I did not run the w0 pipeline. I read
`docs/BRICKS.md`, `docs/WORLD_PIPELINE.md`, `docs/CRITIC_3011.md`, ledger 417-420, the trainers and the engine wiring, and
I ran **read-only** measurements: pack reads (`C:/ares/pack/w0_merged`, `C:/ares/pack/fresh20k`), the metrics artefacts under
`D:/ares/bundles/2026-11-27_five_it1/models` and `C:/ares/runs/{value,policy}/w0_*`, the two guard reports and the forward
cell under `C:/ares/tmp/w0_verdict/`, a flags diff against the champion's `RUN.json`, and a **same-rows cross-score of both
value trios and both phase critics** (six exported nets, 12 000 rows per corpus — the numbers in §1.2 are mine, not quoted).

Limits: no training run, no cell re-run. `D:/ares/pack/1123_champ20k` (the champion's value corpus) and
`D:/ares/runs/policy/1120_clean5000` (its policy ancestor) **do not exist on disk**, so the champion's bricks are reachable
only as exported weights. I could not verify which phase critic the 2 500-game diagnostic cell used: no cell writer records
the command (see §2, B-11).

---

## 1. Verdict in one page

### 1.1 The verdict

**REVISE.** The frame ("every brick is the candidate's and at the champion's quality, then compare") is right and it already
does its main job — it stops a cell today, which is why the 30.6 % cell is correctly labelled a diagnostic. But the audit is
**incomplete** (8 bricks missing, 2 misclassified), the **quality instrument is wrong** (R² measured at home on two different
corpora, and I measured that this overstates the gap by 0.11 and reverses sign), and the **policy row asks the wrong
question** (the ancestor is the treatment's carrier, not a borrowed part). The spec is close on volume, wrong on the phase
volume (4×, not 2×), and its guard threshold (L1 ≤ 0.30) is 2.2× *below* the instrument's own protocol offset, which I
measured at 0.594.

### 1.2 What I measured that changes the frame

**The R² comparison is a distribution statement, not a quality statement.** Same rows, same target, same six nets:

| held-out rows | champion trio (R²) | candidate trio (R²) | gap |
|---|---|---|---|
| `C:/ares/pack/fresh20k` — 20 000 games, deployment distribution, not in either training set (12 000 rows: BUILD_CARD, DRAFT_CARDS, PICK_PHASE) | **0.651** | **0.488** | **−0.163** |
| `w0_merged` validation games (the candidate's own corpus, train_value's game-split rule) | **0.507** | **0.666** | **+0.159** |

Each model is at home on its own corpus; the gap **reverses sign** when the rows are held fixed. The audit's headline
"R2 0.6557 vs 0.3846, 0.27 lower" is each model scored at home on a different population. Held fixed, the champion is
0.163 ahead on the deployment distribution and 0.159 behind on the world's. So:

* the candidate's value brick **is** behind — by 0.163, on the distribution where the cell is played — but not by 0.27;
* "within 0.05 of the champion's R²" is not a quality bar at all, because the number it names cannot be compared across
  corpora: I just moved it by 0.16 in both directions without touching a weight.

Same test for the plan's brick (the phase critic), on the same 20 000 PICK_PHASE rows of `fresh20k`:

| phase critic | R² | AUC |
|---|---|---|
| champion (`…/five_it1/models/phase`) | 0.5424 | **0.8786** |
| world (`C:/ares/runs/value/w0_phase`) | 0.4156 | **0.8338** |

The in-corpus numbers say AUC 0.913 vs 0.9055 (gap 0.0075); on common rows the gap is **0.045 — 6× larger**, and right at
the edge of the spec's own 0.05 bar. The phase brick is much weaker than the audit's table shows, for the same reason.

### 1.3 The guard is measuring the instrument (measured, not argued)

From `C:/ares/tmp/w0_verdict/{guard,champion_guard}.json` and the world corpus (`ares_data` read of `PICK_PHASE`, my read):

| mix | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| world corpus (`w0_merged`, 80 000 PICK_PHASE rows) | 26.1 | 22.4 | **0.0** | 18.0 | 33.6 |
| candidate, `guard.json` (100 games vs SMART) | 12.6 | 10.6 | **27.6** | 10.1 | 39.2 |
| champion, `champion_guard.json` (same protocol) | 5.2 | 37.5 | **41.5** | 3.6 | 12.2 |
| champion corpus (row 373, deployed flags) | 13.5 | 27.0 | **22.3** | 11.9 | 25.4 |

L1 distances: candidate→world **0.664**, candidate→champion-guard **0.816** (it "passes"), world↔champion corpus **0.537**,
and — the number that matters — **champion-guard→champion-corpus 0.594**. The champion's own behaviour, run through the
guard's protocol, sits 0.594 away from the corpus it wrote, i.e. **1.1× the entire world-vs-champion separation**. The
candidate's pass margin is 0.152, which is 26 % of the protocol offset it is being measured against.

Cause: `check_player.py:30-38` runs a **3-type** search (`BUILD_CARD,DRAFT_CARDS,PICK_PHASE` + `fullTypes=PICK_PHASE`),
no pairs, no junkGate, no determinize; the corpus was written by a **13-type** search with all of them
(`gen_corpus.py:93` reads the champion's `RUN.json`). L419/7ec8609 fixed the *opponent* half of the comparison (the
champion null is now measured), but the **target is still a corpus-protocol mix**. A candidate can pass this guard by
being 0.15 closer to a centre that is itself 0.594 off.

---

## 2. Is the brick list complete? (Q1)

**No.** The audit names 6 bricks; a player is at least 14. Below: the missed or misclassified ones, whether it is the
candidate's, and whether it must match the champion's *quality* or only its *spec*.

| # | brick | in BRICKS? | own / borrowed | what it must be |
|---|---|---|---|---|
| B-1 | **observation encoder + masking + layout hash** | no (only "masked" inside the value row) | shared (must be identical) | spec, per critic. The champion's value/phase carry `observation_hash 99e231bd30b9cf8e`; its **mulligan carries a different one, `bc449b7086b0736d`** (`…/mulligan/train_metrics.json`) because it needs hand identities. The candidate's value/phase are on `99e2` ✓, and it has no mulligan at all. The JVM checks `obsSize`, not the hash, so a wrong-layout net loads and misreads. **Assert the hash per critic in the cell artefact.** |
| B-2 | **the corpus itself**: generator config, row cap, opponent distribution, exploration, label source | no — it appears only as "games / rows" inside the value and phase rows | own (the states and labels are the world's) | must match the champion's *spec*, not its metric. Verified: the world was generated by the champion's `RUN.json` (13 types) ✓, at `--max-rows-per-game-type 8` (`gen_corpus.py:74`, `plan_gen.py:63`), symmetric `AGENT:AGENT` self-play, **no exploration** (nothing in `RUN.json` sets `ares.agent.explore`). Two differences the audit does not state: (a) the 18/11 critic corpora behind the deployed phase/mulligan are recorded as **"A vs the old champion"** games (one-sided: `RESULTS.md:2969`, margins +4.8/+9.2), and the artefacts show the same asymmetry in the targets — champion `label_mean` **+0.1875** (+3.75 points) and phase **+0.4011** (+8.0) against the world's **+0.0843** and **−0.0058** — so the champion's critics saw a different opponent population; `1123_champ20k` is not on disk, so its exact matchup cannot be verified; (b) the champion's **phase** corpus is a **separate 18 000-game corpus** (`1118-0058_13`), not the value trio's corpus — the candidate trains its phase critic on the value corpus's 8/game leftovers. |
| B-3 | **the generator (and its commit)** | no (folded into "engine / classes: shared commit") | own | The line is **false as written**: `RUN.json` records the champion at `ea291f2…` with **5 dirty files**; HEAD is `c5ace47`, i.e. **375 commits**, and `git diff ea291f2..HEAD` touches **12 player files, 906 insertions** (`OnePlySearch` +375, `AgentDecisionService` +361). Card/processor rules are almost untouched (`DiscardCardsProcessor` +8 lines), so the *cell* is fair (both seats on HEAD) — but the champion's bricks were built on a different player, and no pack or cell records today's commit. Record `git rev-parse HEAD` + dirty list in the pack manifest and the cell JSON. |
| B-4 | **the policy's ancestor / chain length** | yes, but **misclassified** (`BRICKS.md:14`, `:26-28`) | **the treatment**, not a borrowing — see §3 | the ancestor is the vehicle of the plan; the fair isolate is a control chain, not "five laps" |
| B-5 | **the trio seed draw** | no | own | row 173: four identically-trained trios span **7-9 points** with identical held-out metrics; row 19: swapping **one** member moves the player **7.4 points**. One trio per side is one draw. **≥ 3 disjoint trios per arm at the endpoint**, or the paired single-member swap. |
| B-6 | **the policy seed** | no | own | `train_policy_ce.py:318` `--seed` default 1; the candidate used the default once. The plan lives in the policy; one seed is one draw. ≥ 2. |
| B-7 | **exploration / temperature at generation** | no | own | the world corpus is a deterministic teacher's argmax inside the plan (no `explore` flag), so the policy can only imitate what the champion's search already does. That is the **L414 fixed point** by construction: a copy cannot beat the teacher. Declare q; the plan's value must come from the *profile changing the states*, which it does — but only if the policy is allowed to see decisions the search would not make (q > 0) or if the state distribution is what carries it. |
| B-8 | **rows per game (the cap)** | partly (policy row only) | own | value: verified equal in spirit — champion 1 451 416/20 000 = **72.6** rows/game, world 771 858/10 000 = **77.2**, both under 13×8 = 104, so both corpora were generated at cap 8 and 20 000 games reproduces the champion's volume (1.54 M rows). **phase: not equal** — champion **259 184/18 000 = 14.4** rows/game (cap 16), world **66 599/10 000 = 6.66**. That is **26 % of the champion's phase rows, not "half the volume"** (`BRICKS.md:16`). At cap 8 you need **32 400 games** to match the champion's phase rows; at cap 16, **18 000**. |
| B-9 | **the evaluation protocol (the cell)** | partly (`BRICKS.md:46`) | own | the cell must record what it ran: command, model + critic paths, hashes, commit, failure count, both directions. Today `forward.json` is 12 numbers; **there is no `backward.json` and no `world_verdict.json`** in `C:/ares/tmp/w0_verdict/`, so the 30.6 % has no swap and is not a verdict. The 12 fields cannot tell a reader which phase critic played. |
| B-10 | **the mulligan's per-seat wiring** | yes, as "borrowed" | **not borrowed — unavailable** | `OnePlySearch.java:1128-1129` applies `mulliganModels` to **any** seat; `SeatCritics` is wired only for the phase (`:671`). There is **no `mulligan2`**. So the doc's remedy ("train it on the world corpus") is not deployable as written: passing a world mulligan gives it to **both** seats, which changes the champion. Either add `valueModel.mulligan2`, or declare the mulligan **shared and held fixed for both seats** (then the champion in the cell is "champion with the same mulligan", which must be said). What cannot be said is "the candidate's mulligan is unverified" — it cannot exist. |
| B-11 | **the phase critic's seat wiring in the cell** | in the spec (`:46`), **not implemented** | — | `plan_accept.py:72-82` has **no `--candidate-phase` argument**, and `cell()` defaults both seats to `<champion>/phase` (`:51-52`). `plan_run.py:109-111` prints the next step as `plan_accept.py …` — i.e. **the documented next command would judge the plan with the champion's phase critic on both seats**, the exact incoherence `valueModel.phase2` was added to remove. Only `world_run.py:123-128` wires per-seat phases. |
| B-12 | **the champion's quality reference is not reproducible** | no | — | `D:/ares/pack/1123_champ20k` and `D:/ares/runs/policy/1120_clean5000` are **gone**. The champion's R² 0.6557, its "5 links" and its corpora exist only as claims. This is why the *bar* must be defined on rows both models can be scored on, and the chain length must be *measured*, not matched (§3). |

Two more, smaller, from the artefacts the audit quotes:

* `BRICKS.md:15` quotes the candidate trio as "0.377 / 0.377 / 0.381"; the artefacts are **0.3846 / 0.3765 / 0.3814**, and the
  champion's trio is **0.6557 / 0.6496 / 0.6518** — the audit quotes only the best member.
* `BRICKS.md:17` — the champion's mulligan is 143 968 rows/10 000 games = **14.4/game, cap 16**, hash `bc44…`: if a world
  mulligan is ever trained, it needs a **hand-bearing** pack build, not the `99e2…` pack.

---

## 3. Is "own vs borrowed" the right frame for the POLICY? (Q2)

**No, and the audit draws the wrong conclusion from the right observation.**

A `--prev` link from the champion is **the treatment's carrier**, not a borrowed part. The plan's only route into the
player is exactly this: a plan is a phase policy, and the phase policy is the weights. The champion itself is such a chain
(`ce_metrics.json`: `prev: …/1120_clean5000`), so "train from the champion" is not a shortcut, it is the recipe.

The audit's error is the comparison it implies: *candidate with 1 link vs champion with 5*. That comparison confounds the
plan with **chain maturity**, and it cannot be repaired by giving the candidate five laps, for two reasons:

1. **5 laps from the champion is a 6-link chain, not a 5-link chain.** "Equal links" from a different starting point is
   not equal.
2. **The champion's ancestor is gone**, so its 5 links cannot be reproduced or counted. "5" is a ledger claim
   (`AGENDA_3011.md:233`), not an artefact.

**The fairness rule.** Isolate the plan with a **control chain of the same length from the same starting point**:

```
A (plan arm)   = champion + k links, corpora written by the plan player at rates r1..rk
B (chain arm)  = champion + k links, corpora written by the champion at the SAME volumes and recipe (r = 0)
C (level)      = the frozen champion bundle, played as-is
```

The verdict is **A vs B** (both swap cells, each side with its own trio/phase). C is reported as the level, never as the
verdict. This buys three things:

* the chain-length term is **measured in B** and subtracted by construction, so the candidate does not have to match a
  number nobody can verify;
* if B ≈ C (which is what L414 found at k = 1: 50.7 % [49.3, 52.1]), then A-vs-B ≈ A-vs-C and the arm was cheap insurance;
  if B ≠ C, the audit has just discovered that its own "one lap vs five" objection was pointing at a real, sizeable effect —
  and the plan's number would otherwise have absorbed it;
* **B is free-ish**: its corpora are the champion's own distribution, which the machine already generates (`fresh20k`,
  `fresh50k`). At k = 1, B **already exists** as `C:/ares/runs/policy/ft20k_ce` (L412/L414) — the cheapest first check in the
  whole audit is `ml/policy_diff.py` of `w0_ce` against `ft20k_ce`, no games at all.

Verified for the record: the candidate's link is real — `C:/ares/tmp/plan_exp/w0_policy.log` says
**"warm start: 14 of 14 heads"**, so `BRICKS.md:14`'s claim is supported (though only by a log: `ce_metrics.json` does not
record `warm_started`, and `train_policy_ce.py:455` only refuses when **zero** heads loaded).

One more asymmetry the audit should state rather than imply: the champion's policy was trained through the **raw** loader
with `--max-chunks-per-type 10`, which is a no-op on packs (`train_policy_ce.py:138`), so the **candidate read its whole
10 000-game pack while the champion read at most 10 chunks/type**. "10 000 games vs the champion's corpus" is therefore
unverifiable and may be a candidate *advantage* per link.

---

## 4. The pre-declared spec (Q3): the numbers I would use

| item | `BRICKS.md` | what I would use | reason |
|---|---|---|---|
| corpus per lap | 20 000 games | **20 000** for the value trio | Verified by row arithmetic: 20 000 × 77.2 = 1.54 M rows against the champion's 1.45 M at the same cap. 20 000 is right. |
| phase corpus | 18 000 (implied, same corpus) | **18 000 games at `--max-rows-per-game-type 16`**, generated as a **separate** corpus (as the champion's was) | The champion's phase brick is 259 184 rows = 14.4/game; at cap 8, 18 000 games gives 144 000 rows (56 %) and at 10 000 gives 66 599 (26 %). Matching the brick means matching its rows/game, not its games. |
| rate schedule | 0.5 → 0.3 → 0.1 → 0 (`:38`); doc elsewhere `max(0.1, r−0.2)` | **r₁ = 1.0**, decay **gated on the guard passing with no flag**, floor 0 by lap 4 | L419 measured that r = 1.0 produces a coherent, non-degenerate world (drafts ×2.0, builds +21 %, same blowout share); nothing measured r = 0.5. At r = 0.5 the corpus is a blend (phase 3 ≈ 11 %), and the plan critic + value are then trained on a half-plan. Also: **keep phase 3 at 10-15 % in the corpus** — the plan is a reweighting, not a deletion. Deleting it is what produced the 27.6 % extrapolation (see §5). |
| laps | ≥ 3, champion had 5 | **3**, with **≥ 3 trio draws at the endpoint**; the per-lap curve is read only with a fixed instrument | 3 is the smallest number with one corpus written by a plan player *and* a readable derivative (lap 2→3). But a 1-2 point per-lap change against a 7-9 point trio-draw spread is not readable at one draw per lap — so either 3 trios per lap (expensive) or one trio per lap for the chain and the draw budget spent at the endpoint. |
| value trio quality | **"own held-out R² within 0.05 of the champion's 0.66"** | **both models scored on the SAME held-out rows, from two corpora** (deployment: `fresh20k`; world: the lap's own val games); require **ΔR² (candidate − champion) ≥ −0.03 with a game-clustered CI on the difference**, and **AUC ≥ champion − 0.01 on the same rows** | "Within 0.05 of 0.66" is unmeetable and meaningless: the same weights moved 0.16 in each direction when I held the rows fixed (§1.2); the champion's 0.6557 is one trio on a corpus that no longer exists; and row 173 shows R² identical to ±0.006 while play spans 7-9 points. R² can only be a **floor**, never a verdict. |
| phase critic quality | AUC within 0.05 of 0.913 | same-rows AUC, **≥ champion − 0.02**, measured on a phase corpus | Base-rate invariant, so AUC is the one metric that survives a corpus change — but only on the same rows: 0.913 vs 0.9055 at home becomes **0.879 vs 0.834** on `fresh20k` (§1.2). Keep params/hidden/epochs fixed (they are). R² is not comparable at all (the champion's phase artefact has no `val_r2`). |
| mulligan | trained on the world corpus, AUC within 0.05 of 0.9132 | **either add `mulligan2`, or declare it shared** — do not list it as a candidate brick | §2, B-10. |
| guard | player mix closer to its corpus than to the champion's **AND L1 ≤ 0.30** | per-phase: `|share − world_share| ≤ 0.05` for phases 1/2/4/5 and **phase 3 ≤ 0.10**; builds/game and kept→built within 10 % of the **world player's own** numbers, measured **in the same 13-type config**; plus the champion run twice through that same config as the null | The current guard's offset is 0.594 (measured) — a 0.30 threshold is 2× tighter than the instrument's own noise and would fail every player including the champion. The reference must be the **world's own player** (`plan_gen` at r = 1.0, no training) under the **cell's** config, not the corpus's mix. |
| cell | 2 500/direction, each side its own critics | **2 500/direction × 3 trio draws (15 000 games)**, both directions, conjunction rule (all draws' lower bounds > 50) | one draw at 2 500/direction gives se 0.71 (MDE80 ≈ 2.0) but excludes the ±3.5 draw term; 3 draws bring the draw term to ±2.0 and the total to ≈ ±2.1. A single-draw ±3.5 interval cannot decide a 2-point plan. |

**Is "within 0.05 of the champion's R²" the right bar?** No — and the alternative is *not* only "same corpus". Two facts:

1. A same-rows comparison is **possible and cheap** and I have already run it (six nets, 12 000 rows, ~5 minutes): it needs
   no training and no games.
2. R² still does not predict play: four trios with *identical* held-out metrics span 7-9 points (row 173), and the corpus
   history has nine metric-vs-play disagreements (L388-391, the sharpest a 0.597-R² trio losing 82 % of matches). So the
   **quality gate must be a conjunction**: same-rows metric (not-broken floor) **and** the behavioural gate
   (`check_player.py` non-degenerate: ≥ 3 builds, < 50 % standard projects in phase 3, no > 80 % single-phase share), **and**
   the draw count. A metric alone is a number, not a quality.

---

## 5. The champion is a noisy object (Q4)

Row 173 (four disjoint, identically-trained trios: 45.8 / 46.75 / 43.3 / 43.3; one seed alone 40.6; `{s1,s2,vsnet1}` 50.9)
and row 204 (the same bundle at 2 000 games three times: 47.35 / 49.175 / 46.70, **±2.5 at 95 %**) say three things:

1. **"The champion's quality" is a distribution over draws, not a number.** The audit's table reads like a spec sheet
   ("R2 0.6557", "AUC 0.9132"); the honest object is *this draw of the trio*, which is a member of a population spanning
   7-9 points of play. So no brick can be "at the champion's quality" in the sense the audit means — only "not detectably
   worse than this draw, on rows both can be read on".
2. **The candidate's brick thresholds must be floors, not targets.** Any threshold that a *different draw of the champion
   itself* would fail is not a quality bar. Concretely: a bar of "R² within 0.05 of this trio's R²" is a bar that a
   re-trained champion trio would fail (its play moves 7-9 points, and the R² at fixed play is stable, but the *next*
   corpus draw is not). The bar must be "the candidate's brick is not worse than the champion's *on the same rows*, by more
   than the brick's own re-draw noise" — and the re-draw noise of a critic's R² is unknown, which is why the floor + the
   behavioural gate is the only defensible form.
3. **The candidate needs draws more than it needs volume.** The measured same-rows deficit (0.163) is roughly one
   "distribution's worth" of training, not one trio draw's worth (a trio draw moves play 7-9 points but leaves R² within
   0.006). So adding games will move R²; adding trios will move the interval. The cell needs the second, the corpus needs
   the first, and they are not substitutes.

Consequence for the audit's own gates: `BRICKS.md:40-42` uses "within 0.05" three times. Each of those numbers is smaller
than the re-draw noise of the object it measures, and two of them (value, phase) are measured on populations the audit has
not compared. **A gate with a threshold below the measurement's noise is not a gate**; it is an instruction to keep
training until the number moves.

---

## 6. What would make the eventual comparison table-vs-butter again (Q5)

Three ways the agent can still fool itself **after** the brick audit, ordered by likelihood, each with the cheapest check.

### Risk 1 — the plan gets the credit for a chain link (the missing control arm)
The candidate is champion + 1 link on a *different corpus*. L414 already measured champion + 1 link on the champion's own
corpus at **50.7 % [49.3, 52.1]** — i.e. the chain term at k = 1 is small *but not zero*, and it is unknown at k = 3. If the
candidate wins, nothing in the current design separates "the plan" from "three more links on fresher data".
**Cheapest check (no games):** `ml/policy_diff.py` on `w0_ce` against `ft20k_ce` — both are champion + 1 link, different
corpora, both already on disk. If per-row agreement is > 90 %, the world corpus barely changed the policy and the plan is
not in the weights; if < 80 %, the treatment is real and the B arm is the only thing that can price it. ~2 minutes.

### Risk 2 — the plan is judged by the champion's critic (the borrowed brick in the *cell*, not the bundle)
`plan_accept.py` has no `--candidate-phase`; the cell defaults **both seats** to `<champion>/phase` (`:51-52`), and the
mulligan is global by engine wiring (`OnePlySearch.java:1128`). The documented next step (`plan_run.py:109-111`) is
`plan_accept.py`, i.e. it produces exactly that cell. The current evidence is already shaped by this: the missing
`backward.json` in `C:/ares/tmp/w0_verdict/` means the 30.6 % was one direction, no swap, no recorded command — so nobody can
say which phase critic produced the 27.6 % phase-3 share.
**Cheapest check:** make the cell write its command and critic paths into the JSON; assert `valueModel.phase2 == the
candidate's phase dir` and that the mulligan is declared shared. **~10 minutes of code, zero games.** Until then, no cell
number can be attributed to a brick.

### Risk 3 — the guard passes on a protocol difference (measured: 0.594)
The candidate passes at 0.664 vs 0.816 while the champion sits 0.594 from its own corpus under the same guard. The guard is
a coin flip weighted by a configuration change (3-type check_player vs 13-type generation), not by the plan. A candidate
that "keeps the plan" at L1 0.664 may simply be a phase-3-heavy player measured in a 3-type search — which is exactly what
`guard.json` shows: **27.6 % phase 3 and 0 % in the corpus**.
**Cheapest check:** run the **world's generator** (`gen_corpus` with `--phase-profile … --phase-profile-rate 1.0`,
champion bundle, no training) through `check_player --search --phase-search` with the champion's critics, 100-300 games,
and use *that* mix as the guard's target, with the champion's own run as the null. One command, ~15 minutes, no training.
If the candidate is nearer that target than the champion is, the plan survived; if not, the 0.664 was the protocol.

### The one I would bet on (bonus) — chasing the R² bar
`BRICKS.md:40` ("within 0.05 of 0.66") is currently unreachable: the candidate is 0.163 behind on the deployment rows and
0.159 *ahead* on its own. Twenty thousand games will not close a 0.163 gap that is mostly distribution (phase-3-free, longer
games, margin sd 46 vs 41.8); the pressure will be to add laps until the number moves, and a number that moves because the
corpus moved is the definition of fitting the bar.
**Cheapest check:** the 2×2 cross-score in §1.2 (`train_value --packed … --out` is not needed; the six nets are exported).
If the champion's trio scores 0.507 on the world's rows and the candidate's 0.488 on the deployment's, the gap is
distribution and the bar must be distribution-relative — before any lap is spent.

---

## 7. The specific changes I require (REVISE)

1. **Reclassify the policy row** (`BRICKS.md:14`, `:26-28`): the ancestor is the treatment's carrier, not a borrowed brick;
   add the **B control chain** (§3) and delete "one lap against five" as a quality statement.
2. **Add bricks B-1…B-12** (§2) to the table with own/borrowed and a *spec* requirement each: encoder hash per critic,
   corpus/generator/cap, teacher, exploration, trio draw, policy seed, commit, cell artefact, phase-seat wiring.
3. **Fix the mulligan row** (`:17`): it is **not available per seat**; either add `valueModel.mulligan2` or declare it
   shared-and-held-fixed for both seats, and say that the champion in the cell then carries it too.
4. **Replace the R² bar** with the same-rows cross-score + a floor + the behavioural gate (§4). Keep AUC, on fixed rows.
5. **Fix the phase volume**: 18 000 games at cap ≥ 16, or 32 400 at cap 8; a **separate** phase corpus, as the champion's was.
   "Half the volume" becomes "26 % of the rows" — that is the number that has to be closed.
6. **Replace the guard**: target = the world's own player under the cell's 13-type config; per-phase shares and the
   builds/kept→built mechanism; the champion through the same config as the null. Delete `L1 ≤ 0.30` (the offset is 0.594).
7. **Re-declare the schedule**: r₁ = 1.0, decay gated on the flag-free guard, floor 0 by lap 4; and **phase 3 stays at
   10-15 % in the corpus** — otherwise the plan is a deletion and the 27.6 % / 30.6 % is its price, not a training failure.
8. **Say which lap's bricks play** and **how many draws**: the audit's spec never states whether the cell's value is the
   lap-1 or lap-k trio, or the union; and with one trio per side the interval is ±3.5 (the draw term), which cannot decide
   a plan. 3 trios at the endpoint, or the verdict is "not shown".

With those, the frame holds and a cell would be a comparison of two players. Without them, the audit's own numbers are
already a table-vs-butter comparison: **0.6557 measured at the champion's home against 0.3846 measured at the world's**, and
a guard pass of 0.152 against a 0.594 instrument offset.

---

## 8. Appendix — measurements run for this review (read-only)

| measurement | how | result |
|---|---|---|
| world corpus phase mix | `ares_data` read of `w0_merged/PICK_PHASE` (80 000 rows) | 26.1 / 22.4 / **0.0** / 18.0 / 33.6; outcome mean 0.497, margin mean −0.15, sd 46.0 |
| world pack volume | `manifest.json` | 10 000 games, 20 chunks, 927 122 rows, cap 8/type/game (BUILD_CARD and PICK_PHASE exactly 80 000) |
| value trio, same rows | 12 000 rows of `fresh20k` (BUILD_CARD, DRAFT_CARDS, PICK_PHASE), target `clip(margin/20, ±3)`, export forward replicated in numpy | champion 0.638/0.650/0.641, ensemble **0.651**; candidate 0.482/0.475/0.470, ensemble **0.488** |
| value trio, world val rows | 12 000 rows of `w0_merged`, validation games by `train_value`'s hash split | champion ensemble **0.507**; candidate ensemble **0.666** |
| phase critic, same rows | 20 000 `fresh20k` PICK_PHASE rows | champion R² 0.5424 / AUC **0.8786**; world R² 0.4156 / AUC **0.8338** |
| phase volume | `train_metrics.json` | champion 259 184/18 000 = 14.4 rows/game (cap 16); world 66 599/10 000 = 6.66 (cap 8) |
| warm start | `C:/ares/tmp/plan_exp/w0_policy.log` | "warm start: 14 of 14 heads" ✓ |
| guard | `C:/ares/tmp/w0_verdict/{guard,champion_guard}.json` | L1 candidate→world 0.664, →champion-guard 0.816; champion-guard→champion-corpus **0.594**; world↔champion-corpus 0.537 |
| cell | `C:/ares/tmp/w0_verdict/forward.json` | 2 500 games, 0 failed, 0.306 [0.288, 0.324], points 75.3 vs 95.9, turns 26.9; **no `backward.json`** |
| commit | `…/five_it1/RUN.json` vs `git` | champion `ea291f2` + 5 dirty files; HEAD `c5ace47`; 375 commits; 12 player files, 906 insertions |
| traceability | `docs/LEDGER.md` tail | **row 421 does not exist yet** (the tail is 420). The 27.6 % / 30.6 % figures are cited from `C:/ares/tmp/w0_verdict/{guard,forward}.json`; a reader of the ledger alone cannot see them |

Arithmetic checks: 1 451 416/20 000 = 72.6; 771 858/10 000 = 77.2; 259 184/18 000 = 14.4; 66 599/10 000 = 6.66;
259 184/8 = 32 398 games at cap 8; 20 000 × 77.2 = 1.544 M (champion 1.451 M); 2 500/direction → se 1.0, swap se 0.71,
MDE80 2.0; trio-draw ±3.5 → ±2.0 at 3 draws, ±1.75 at 4.
