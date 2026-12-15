# Review 38 - 15/12, round 7: the co-planner's plan (`docs/COPLAN_round7.md`)

Adversarial critic (METHOD 27/28), round 7. Read in full: `docs/COPLAN_round7.md`; `docs/LEDGER.md` L761-764; my round 6;
and the artefacts the plan cites: `C:/ares/runs/zero_econ/{v_econ,phase,policy}` metrics, `C:/ares/pack/econ18_c8` and
`econ18` (seat histograms), the bundles `zero_world`, `zero_world2`, `champion_nosell_l5`, `2026-12-12_ach1282`, the cells
`league_world_econ`, `league_b2_polc8`, `league_champ_anchor4k{,_v2}`, the generation log `econ18_gen.log`, the code
(`OnePlySearch` for `determinizeSamples`/`playoutExtra`/`treatedSeat`, `AgentDecisionService` for `sell2`,
`league_run.py` for `--gate-off`/`check_swap_pair`, `comparable.py`, `train_value.py` CLI, `gen_corpus.py`,
`bundle_vs_network.py`, `make_bundle.py`) and the live process. No cell was started: the anchor reverse
(`champion_nosell_l5-vs-zero_world`) is running; C: has 92.2 GiB free.

**VERDICT: SIGNED WITH CHANGES.** The plan's shape is right: the real best is `zero_world`, the search carries it
(sell-free 58.6 % vs search-off 15.8 % vs sell=true 0.8 % is the most informative table the lineage has produced), the
contested-economy retest is the correct next spend because the only brick-swap lever left unanswered is a **clean** test of
the corpus kind whose mechanism was measured to be the deficit, and the before-the-spend rules (bars, falsifiers, stop rule,
constraint-change hand-over) are pre-registered and priced. **Two of its conditions are blocking and two are mis-stated:**
Stage 3's pre-flight cannot see `playoutExtra` (the property is real but not printed, so the method-4 check would fail a
live flag); Stage 4's merge makes **all three** trio members share `cycle8` and the "nesting row" it relies on **does not
exist**; Stage 2's OOD caveat is one-sided (the `sellFlag` shift hits all three donors); Stage 4 mis-states what a failed
falsifier closes.

---

## A. The artifact claim: true, and it changes the reading of L764

Measured, not taken on trust:

| check | result |
|---|---|
| `zero_econ/v_econ` `train_metrics` | `rows_train 3 759 463 + rows_val 418 257 = 4 177 720` on `data econ18_c8` = **92.9 %** of the 4 495 519-row merge (seat 0 alone ~2.24M rows) |
| `zero_econ/phase` | `356 305 + 39 630 = 395 935` of the 432 000 `PICK_PHASE` rows = **91.7 %** (both seats) |
| `zero_econ/policy` | `data econ18_c8`, 13 types, 3 epochs, no seat filter (both seats) |
| `econ18_c8` `BUILD_CARD` seats | **215 384 seat 0 / 216 616 seat 3** (50/50); `PICK_PHASE` 216 092 / 215 908; `MULLIGAN` 52 834 / 155 937 |
| `econ18` `BUILD_CARD` seats | 70 938 seat 0 / 73 062 seat 3 |
| L764's "decline rose to 26.6 %" | it is the **generation log's two-seat counter**: `econ18_gen.log` `[SEARCH] 10 329 204 decisions offered a card to build, the policy declined 2 743 669 (26.6 %)` and `43.1 % of the choices differ` (7 587 207 decisions) - both seats, both configs. `zero_econ` in its own cell declines **7.4 %** (62 685 / 849 588) - unchanged; ours is 7.4 % in the reverse cell too |
| the champion's decline under `sell=false` | anchor log `[SEARCH] 1 820 357 offers, 130 731 declines = 7.2 %` **combined**; our seat in our cells is 7.4 %, so the champion's seat is ≈ 7.0 % - the 7 % vs 38 % gap was `sell=false` vs `sell=true`, not a policy property. The plan's inference is sound |

So **the artifact claim is exactly true**, and it changes L764's reading: B4 tested a member trained on **two players' rows
and two economy configs** (a mixed-seat corpus: `train_value.py --seat`'s own help cites the measured 12-point cost of
exactly that) fitted into a bundle that **changed all three bricks at once**. L764's sentence "the CONTESTED-ECONOMY league
corpus is a NULL at its first link" is therefore a statement about *that bundle*, not about the corpus kind. The plan is
right to refuse "the corpus kind is closed": the corpus *was* real (the falsifier passed: our seat's card+resource 25.9 vs
own-play 24.5; the champion's seat 32.1), and its clean test has not been run. **Concur.**

One consequence the plan should carry: the same two-seat contamination means the *merge* is not a neutral volume bump - the
pretrained member saw the champion's rows labelled 1/3 of the time. Stage 1's seat-0 retrain on the same pack is the right
remedy: the seat-0 slice of `econ18_c8` is zero_world's own play in econ18 (18 000) plus `cycle8` (36 000, seat 0 only,
`noSwap` era) = **54 000 games, all our seat**, so the volume bar (18 000) holds with room.

---

## B. Stage order, costs, bars, seeds, commands: sound, with two wrong or blind checks

**Order.** Stage 1 before 4 (re-test the kind on the pack that exists before generating another), Stage 2 and 3 are
diagnostics that cannot pass without Stage 1's PASS, and the anchor read precedes everything. Correct. One sequencing note:
Stage 2 (the donors) reads "which brick carries the 5-7 point gap" **in our body and flags**; it does not depend on Stage 1
and can run while the stage-1 training finishes - but the one-cell rule forbids overlapping a cell with anything heavy, so
the sequential cost (1 + 1.5 + 1-1.5 h ≈ 3.5-4 h) is right.

**Stage 1 - verified.** `train_value.py --seat 0` exists (`:1000`; `--seats` is the list form, unused here). The bundle
keeps zero_world's `value_2`/`value_3` (= v_c8, v_world) and `phase`/`policy`/`mulligan`, replaces only `value_1` (v_c7,
the oldest) - one brick, and the corpus paths stay distinct (`cycle8`, `world_c8`, `econ18_c8`). The gate: `--laps 9
--lineage-cycle 9` is right (zero_world's policy is the 9th lap), **but note `comparable.main` passes the *declared*
`--laps`** (`comparable.py:600`), so `comparable.py` alone would pass a wrong lap count; the league gate counts the depth
itself (`brick_gate.laps`). Use the league run's gate as the authoritative check before the cell, and remember the
`lineage` block is a **hand edit** of RUN.json (`make_bundle.py` has no lineage flag - L763's first attempt was refused
for exactly this). Bar 52.0 / CI low > 50 at 4 000 pooled: SE 0.79, so "CI low > 50" is equivalent to a point > 51.55;
the two conditions are consistent and effectively "point >= 52.0". **But the rule leaves a band undefined**: `< +1.5`
(null) is < 51.5, PASS is >= 52.0, and 51.5-52.0 is neither. Say what happens there (repeat on a second seed).

**Stage 2 - verified and appropriate.** `--gate-off` exists (`league_run.py:480`) and prints "[GATE] OFF by request - this
cell is not evidence until the bricks are gated"; it is the only way the champion's donors (no `train_metrics` for
value_2/3 after the remap, a 5-lap policy, 1282 corpora that are deleted) can be celled. The donor bundles take
zero_world's flags, which are identical to `champion_nosell_l5`'s non-model flags (verified: no differing key) - so the
league's config check passes and the cell measures the bricks. The three commands' paths all exist. See C for the
interpretation.

**Stage 3 - one check is blind.** `determinizeSamples` (`OnePlySearch:505`, used at `:2141`) and `playoutExtra`
(`:443`, used at `:2653` as `PLAYOUT_EXTRA.contains(type) && treatedSeat(me)`; `treatedSeat` is true for every seat when
`search.seat`/`treatPolicy` are empty, so the flag fires for our seat in the one-way NETWORK cell) are both **real
properties**; `bundle_vs_network.py --set KEY=VALUE` overrides the JVM properties (`:57-72`). **But `PLAYOUT_EXTRA` is
never printed**: the `[SEARCH] playout [...]` line prints `playoutTypes` only (`:889`), and `PLAYOUT_EXTRA` is not in the
dead-flag checks either (`:802-882`). The plan's pre-flight - "confirm the `[SEARCH]` config line prints `playout
[MULLIGAN, STANDARD_ACTION]` and no startup refusal" - **cannot succeed for a live flag**: the check would read the flag
as absent and the plan's own METHOD-4 rule would block the arm on a false negative. Change: one line in the `[SEARCH]`
print (`playoutTypes ∪ PLAYOUT_EXTRA`) and a dead-flag row for `playoutExtra` with an empty/unknown type, pinned by a
test; then the pre-flight is real.
Cost: `determinizeSamples=4` multiplies the V calls by 4 **only on draw-sensitive candidates whose probe actually draws**
(`:2131-2158`), so the plan's 1.4-1.8× is plausible; the 20-game pre-flight's `ms/call` prints the answer before the
4 000-game arm. The baseline (58.6 %, seed 18101) and the arms (21101/21102) are unpaired - the plan states it, and the bar
(62.0, ~3 sigma of the difference) is set for that. The confirm rule (a second 4k seed >= 60.5) is only ~1.7 sigma above
the baseline: either confirm at 62.0 or state the confirmation as weak.

**Stage 4 - see E.** The command has a path typo: `--packs econ_nosell18,C:/ares/pack/cycle8` (the first path lacks
`C:/ares/pack/`).

---

## C. Stage 2's donor cells: a fair diagnostic, with a symmetric caveat the plan makes asymmetric

`--gate-off` is appropriate and properly declared (the gate cannot pass the champion's bricks: no `train_metrics` for the
remapped value_2/3, a 5-lap policy against our lineage declaration, and old corpora deleted). The donor bundles are built
from `zero_world`'s flags, so the league's config equality check is satisfied and the only difference is the brick.

**The caveat is not what the plan says.** The champion's bricks were trained on a `sell=true` world; the observation carries
a sell flag (`ObservationBuilder` layout: `roundContext[.., sellFlag, ..]`), so **every** donor brick - value, phase and
policy alike - sees that one column shifted under our `sell=false` flags. The plan's sentence "a null on the value/phase
donor is a real statement about the brick in our body, a null on the policy donor carries the OOD caveat" is one-sided: the
shift is shared by all three. The right reading is the asymmetric one: **a positive is strong evidence (a donor brick that
beats ours *despite* the shifted column and the foreign body is better); a null is weak evidence (the brick may be better
but the body - our value trio, phase critic, policy or search - does not exploit it)**, which is exactly what the plan's own
"the gap is interaction/history" clause covers. Rewrite that sentence; the cell design itself is sound.

One more design note: the value donor is the champion's *full* trio `{value_1, value_2, value_3}`; on the champion's own
pack the two trios read 0.588 vs 0.594 (round 6, A1) - so the expected value-donor reading is ~50 ± 1.5, i.e. the three
donor cells are most likely to read all-null and hand the gap to "interaction/history". That is a legitimate outcome and
it is what the pre-registered rule says; it is worth stating in the plan that a null here is the *expected* result, not a
surprise, so the day is not read as three failures.

---

## D. Stage 3's flags: real, and one of them cannot be verified as the plan proposes

(Measured above.) `ares.agent.search.determinizeSamples` ✔, `ares.agent.search.playoutExtra` ✔, `--set` ✔,
`treatedSeat` ✔. The one change: print `PLAYOUT_EXTRA` in the `[SEARCH]` line (and guard it), or the pre-flight's
`playout [MULLIGAN, STANDARD_ACTION]` never appears. `determinizeSamples=4`'s cost is on the draw-drawing candidates of
draw-sensitive types only - the pre-flight's timing line is the measurement; the estimate is not wrong.

---

## E. Stage 4: the clean corpus is the right kind of test, the merge as written re-creates the sharing defect

**Is `zero_econ_s0` vs `champion_nosell_l5` (sell=false both seats) better than the B4 corpus?** Yes on the recipe: one
economy config on both seats (no `sell2` and no `sellFlag` shift in the corpus), seat-0 training, one brick. But note the
**opponent changes character**: the B4 corpus's champion played `sell=true` (its own economy) and its channel read 32.1
against our 25.9; `champion_nosell_l5` is the champion's bricks under `sell=false`, which the anchor shows still beats us
(56.7 % forward, reverse running) - but its *channel* under sell=false is not measured. The B4 corpus's falsifier passed
*with the selling champion*; whether the non-selling champion still contests the economy at 32 is an open question the
Stage-4 falsifier will answer only after 18 000 games. Two consequences: (i) keep the falsifier ✔; (ii) **if the falsifier
fails, the corpus is abandoned but the kind is NOT closed** - the plan's "else close the kind" must apply only to a
falsifier-passing, seat-0, one-brick null. A falsifier failure is a design failure ("this opponent did not contest under
sell=false; the sell=true corpus already showed the contest"), not a null of the mechanism. Fix the sentence.

**Merge with `cycle8`: the answer is no - and the "nesting row" it relies on does not exist.** After Stage 4 the trio would
be `{v_world, v_econ_s0, v_econ2}` with `data` = `world_c8` (world_ps0 + cycle8), `econ18_c8` (econ18 + cycle8) and
`econ_nosell18_c8` (econ_nosell18 + cycle8): **all three members trained on the same 36 000 `cycle8` games** (plus the
round-6 finding that the trio's members already correlate at r 0.92-0.97 - the ensemble is nearly one critic). The plan's
guard ("if the nesting row refuses the shared cycle8 merge ... fix before any cell") is a **no-op**: `comparable.py` has no
nesting row (only the path-string distinctness row), and `pack_merge` records no `sources` field (only `merged: true` and
the recipes), so the sharing cannot even be detected by the gate. The fix, and it is cheap: **train `v_econ2` on
`econ_nosell18` alone** (18 000 games = the volume bar exactly; seat 0 has rows for all 18 000 games, so `games` = 18 000
and the row passes; all three corpora are then game-disjoint), or declare the shared `cycle8` in the bundle's RUN.json and
accept the reduced diversity. `econ_nosell18_c8` (the merge) should not be built. And fix the path typo in
`pack_merge --packs econ_nosell18,...` -> `C:/ares/pack/econ_nosell18`.

**The rest of Stage 4** is sound: the `--set` flags are inherited from `zero_econ_s0`'s RUN.json (sell=false) for both
seats, `--opponent-bundle` sets the matchup to `AGENT:AGENT_V2:1` and the opponent's models only, `noSwap` pins seat 0 =
our bundle (verify in the 20-game pre-flight: seat 0 = zero_econ_s0, seat 3 = the opponent, both `[CONFIG]` lines
sell=false); the merge is otherwise the `planmix` shape; the triple "18k gen ~2.5 h, pack/merge/train ~0.6 h, cell 0.5 h"
and the 27 GiB raw / ~4 GiB pack are right (C: 92.2 GiB free now, so the peak leaves ~65 GiB - fine).

---

## F. Stop rule and RULE ZERO: adequate; three additions

The hand-over ladder is complete in kind: Stage 2's donor result routes to the brick's own training axis; Stages 1-3 closed
routes to a **constraint change** named and priced (history/sequence encoder 2-3 days; the owner's data/teacher 6 h and
needs his word; a deeper-search teacher priced first as a 100-decision pilot). That is RULE ZERO done properly. Additions
for this day:

1. **Name the ruler in the hand-over.** If all of 1-3 close, the plan's three constraint changes are all *player-side*; the
   record's own L703 says the ruler is the binding constraint for anything below ~1.5 points. The hand-over should say that
   the 4 000-game pooled anchor is the last cheap instrument, and that the next ruler change (a paired design or sequential
   stopping) is itself a named candidate if the player-side changes are not funded.
2. **One missing cheap arm today: the value-donor's reading is the precondition for the teacher option.** If Stage 2's
   value donor is the only one >= 52, "use the champion as teacher" becomes the named next move and its cost (~6 h) should
   be priced now, not after; the plan mentions it under constraint change (2), which is enough, but say that a value-donor
   positive selects it *before* the history encoder (cheaper, and it is the champion's own value, not a new architecture).
3. **The `[JUNK]`/mulligan/rotation/vol60 list is right**; add that `vol60` (60k, world2 vs c8) remains on disk as a *league
   world* candidate and is not deleted by today's work.

---

## The one number

**92.9 %** - the share of the 4 495 519-row merge (`econ18_c8`) that `v_econ` trained on: both seats. And **91.7 %** for
the phase brick. The B4 null is not a clean test of the contested-economy corpus; the plan is right to re-run the kind
seat-0, one brick, before any closure - and the clean retest costs ~1 h on the pack that already exists.

---

## What I sign, and what I refuse

**SIGNED:**

- the diagnosis (real best `zero_world`; search carries; policy lap closed; sell=true refuted; the gap ~7 points at NETWORK
  58.6 vs 65.8-66.6); the artifact finding (verified exactly); the refusal of "the corpus kind is closed";
- the four-stage order, the bars (52.0 / CI low > 50 at 4 000 pooled) and the pre-registered readings, the anchor read in
  pre-flight, Stage 2's `--gate-off` as a declared diagnostic, the constraint-change hand-over;
- the seat-0 retrain of a single member on the existing pack as Stage 1; the one-brick design of Stage 4.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (5):**

1. **Stage 3's pre-flight as written cannot pass**: `playoutExtra` is not printed in `[SEARCH]` (`OnePlySearch:889` prints
   `playoutTypes` only; `PLAYOUT_EXTRA` at `:443/:2653` has no print and no dead-flag row). Add the print
   (`playoutTypes ∪ PLAYOUT_EXTRA`) and a dead-flag check, pinned by a test; or the pre-flight must verify behaviourally.
2. **Stage 4 must not merge with `cycle8`**: `v_world`, `v_econ_s0` and `v_econ2` would all share the same 36 000 cycle8
   games, `comparable.py` has **no** nesting row and `pack_merge` records no sources, so the plan's "if the nesting row
   refuses" never fires. Train `v_econ2` on `econ_nosell18` alone (18 000 games = the bar) or declare the sharing; fix
   `--packs econ_nosell18` -> `C:/ares/pack/econ_nosell18`.
3. **Stage 2's caveat is symmetric, not one-sided**: the `sellFlag` column shifts for every donor brick; a null on the
   value/phase donor is not "a real statement about the brick" - a positive is strong, a null is weak (interaction). State
   also that all-null is the *expected* reading (the trios read equal offline).
4. **Stage 4's falsifier failure is a design failure, not a closure of the kind**; and the sell=false champion
   (`champion_nosell_l5`) has not been measured on the *channel* - only the sell=true champion was (32.1). Only a
   falsifier-passing, seat-0, one-brick null closes the contested-economy kind.
5. **Minor corrections**: the state read quotes the **stale v1** anchor forward (44.63 %, mean 81.8/85.9, `champion_nosell`);
   the `champion_nosell_l5` forward is **43.31 % [41.78, 44.85]** (1 716/2 251/33, mean 81.5/86.5), the reverse is running.
   `comparable.main` trusts the declared `--laps` (use the league gate, which counts); the `lineage` block is a hand edit.
   The Stage-1 rule's 51.5-52.0 band is undefined - say what happens there.

**RULE ZERO.** The day is well spent: Stage 1 is a clean test of the only corpus kind whose mechanism is measured to be
the deficit; Stage 2 turns the 7-point gap into a brick attribution; Stage 3 finishes the search-config re-derivation the
champion's inheritance left open. If all three close, the hand-over is named and priced (history encoder, owner's data,
deeper teacher) - and the ruler (the anchor at 4 000, running) is the number that tells the next plan whether the gap is
1 point or 7.
