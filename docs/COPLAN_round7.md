# COPLAN round 7 - the zero lineage, the next day (15/12)

Co-planner's proposal, for the adversarial critic. Read: `docs/LEDGER.md` L740-764, `docs/reviews/critic_stuck_round6.md`,
the bundles `zero_world` / `zero_econ` / `champion_nosell_l5` / `2026-12-12_ach1282`, the packs `econ18` / `econ18_c8` /
`cycle8`, `OnePlySearch.java`, the raw cell/generation logs. No cell and no generation was started.

## State read (the facts that decide the plan)

1. **The real best is `zero_world`** (cycle 9, L761): 58.6 % [57.1, 60.1] vs NETWORK at 4 000 (L762), mean 100.8 vs 89.4;
   the champion-brick anchor `zero_world` vs `champion_nosell_l5` is running, forward read 44.63 % [43.1, 46.2], mean 81.8
   vs 85.9. The gap to the served bricks is ~5.4-7 points, not 15.
2. **The search is the carrier** (B1: as-is 58.6, search=off 15.8, sell=true 0.8). The policy lap is not a lever (B2:
   c8-policy swap 49.81 %). The contested-economy corpus link was null at +0.5 (B4, L764).
3. **Artifact check on B4 (new, important): the null is recipe-contaminated, not a clean test of the corpus.**
   - `econ18` has seats 0 (`zero_world`) and 3 (the served champion) 50/50; `econ18_c8` has 4 495 519 rows and 432 000
     BUILD_CARD rows, 215 384 seat 0 / 216 616 seat 3. The **value and phase bricks were trained on both seats**:
     `v_econ` rows 4 177 720 = 92.9 % of the full merge (seat 0 alone is ~2.1M), `phase` 395 935 of 432 000 PICK_PHASE
     rows = 91.7 % (seat 0 alone ~216k). `train_metrics.json` names `data = econ18_c8`; the value/phase row counts prove
     the mixed-seat training. The record's own rule: a league corpus's critic/policy must be read on the player's own
     seat, or it mixes two continuations (the mixed-corpus defect cost 12 points, `train_value.py --seat`).
   - The policy was trained on the same merge (all 13 types); its in-play stop rate is still 7.4 % (below).
   - `econ18` was generated with `sell=false` on seat 0 and `sell2=true` on seat 3; the merged pack was trained on both
     policies and both economy configs.
   - `zero_econ` also changed **all three bricks** (value member, phase, policy) on the merge, not one brick in a
     one-brick design. A null cannot attribute a positive member against negative phase/policy.
   - L764's sentence "the policy's decline rate on the merged corpus rose to 26.6 %" and its "43.1 % search-policy
     disagreement" are the **econ18 generation log's two-seat summary** (10 329 204 offers, 2 743 669 declines = 26.6 %;
     our seat alone is 7.4 %, the champion's sell=true seat the rest), not a change in the trained policy: `zero_econ`
     in its own cell still declines 7.4 % (62 685 / 849 588).
4. **The anchor log rules out the stop-propensity story as the gap explanation.** The `OnePlySearch` summary is a
   singleton counter over both seats: the anchor log reads 1 817 647 offers, 130 706 declines = **7.2 % for
   `zero_world` + `champion_nosell_l5` combined**. Under `sell=false`, the champion's policy therefore declines ~7 % too,
   like ours - the 7 % vs 38 % comparison was sell=true vs sell=false, not a property of the champion's policy that
   transfers with the flag. `OnePlySearch` in the deployed `rank=true` mode returns the policy's candidate when the
   policy picks STOP and only re-orders the cards with V (`OnePlySearch.java:2241-2303`, `policyChoice` empty) - so the
   stop decision is policy-side, but both players at sell=false stop at the same low rate. Do not spend a cell on a
   champion-policy stop swap.
5. **What is not a difference**: observation 1282 / hash `bb5a02d3f816b7bb`; hidden shapes 512x256 value, 512x256 phase,
   256x128 policy x 14 heads; target margin / scale max99 / clip 40; flags identical (RUN.json equal except models); value
   trios equal offline on the champion's own pack (0.588 vs 0.594, same +0.027 ensemble gain; A1/A2/A5/A6).

## Verdict: the next move

Not another bulk corpus (own-play, PS-0 world, another profile, vol60) and not an architecture build today. Spend the
day on three cheap, causal questions that remain unmeasured/defective, in this order:

1. **Re-test the contested-economy corpus cleanly** on the existing pack: train one member with `--seat 0`, swap ONE
   brick, keep `zero_world`'s phase + policy + flags. This is the only corpus kind whose mechanism (economy under
   contest) is measured to be the deficit. (~1 h, no generation, no new disk.)
2. **Decompose the 5.4-7-point gap against `champion_nosell_l5`** with three one-brick donor cells (value trio / phase /
   policy). This converts "remaining gap" from a story into a brick attribution. (~1.5 h, no training.)
3. **Re-derive the two unresolved search flags on this lineage** (`determinizeSamples=4`, `playoutExtra=STANDARD_ACTION`),
   one-way at 4 000 vs NETWORK against the 58.6 baseline. The search carries 43 points and its config was inherited from
   the champion, never re-derived here. (~1.5 h, no generation.)
4. **Only if (1) passes**: one fresh clean contested-economy corpus against `champion_nosell_l5` (same sell=false flags
   on both seats, no sellFlag shift, seat-0 training, one-brick). (~3.5-4 h + disk.)

If stages 1-3 all close, the day ends in a **stop rule and a constraint change**, not another knob.

## Ranked alternatives

| # | spend | answers | cost | pre-registered rule |
|---|---|---|---|---|
| 1 | **B4 clean retest**: `v_econ_s0` on `econ18_c8 --seat 0`; one-brick value swap in `zero_world`; 4k pooled cell | is the contested-economy corpus a lever once the mixed-seat defect and the 3-brick change are removed? | ~1 h (train 15 min, bundle/gate 10 min, cell 30 min), 0 new disk | PASS = pooled >= 52.0 % and CI low > 50.0 at 4k (2k/dir swap). Null (< +1.5) closes the contested-economy corpus for good; pass opens stage 4 |
| 2 | **Gap decomposition**: `zero_world` with champion_nosell_l5's value trio / phase / policy, one at a time, vs `zero_world`, 2k/dir swap, `--gate-off` declared (diagnostic) | which brick carries the 5-7-point gap in our own body and flags? | ~1.5 h (3 cells x 28 min; bundles 5 min) | a brick "carries" if pooled >= 52.0 % and CI low > 50.0; all < +1.5 => the gap is interaction/history, not one brick |
| 3 | **Search re-derivation**: two one-way NETWORK arms, 4 000 each, `--set ares.agent.search.determinizeSamples=4`; `--set ares.agent.search.playoutExtra=STANDARD_ACTION` | can the inherited search config buy points on this V/policy? | ~1-1.5 h (~30-55 min/arm), 0 disk | promote only if arm >= 62.0 % at 4k (>= +3.4 over 58.6, ~3 sigma vs baseline); then an independent 4k seed must repeat >= 60.5; otherwise null |
| 4 | **Fresh clean contested-economy corpus** vs `champion_nosell_l5` (only if 1 passes) | does the clean corpus kind hold its gain? | ~3.5-4 h (18k gen ~2.5 h, pack/merge/train ~0.6 h, cell 0.5 h), ~27 GiB raw peak + ~4 GiB pack, raw deleted at pack, mix deleted at member | channel falsifier passes (our seat card+resource > own-play 24.5; opponent > ours); one-brick seat-0 cell >= 52.0 pooled & CI low > 50.0; else the kind is closed after one clean positive |
| - | Constraint change if 1-3 close: architecture (history/sequence encoder, ~2-3 days) OR data source (owner's word: his games or champion-as-teacher, ~6 h) | only if every in-frame lever is measured closed | priced, not today | named below |

Why not the others:
- **Own-play link / volume**: six links decayed 61.6 -> 51.4 and closed at +1.4 (L747); the volume prior is from another
  line (L676; critic round 6 B3). **PS-0 world**: paid once (+3.65), world2 regressed (-4.12), world3/4 are local moves
  around a weaker player (L761). **Policy lap swap**: B2 49.81, both lineage policies decline ~7 % in play. **junkMargin /
  mulligan / card rotation / sell flag / target-clip / afterstates / capacity / outcome-BCE-myscore**: all measured null
  or closed (L748, L760, L738/9, L745, L762, L226, L64/L88/L614, L666, L701).
- **vol60**: 60k games of `zero_world2` vs `cycle8` - a weaker generator (8.2 points behind the best) of the same
  lineage style; as own-play it is the wrong player, as league world it is the same kind as already-closed league
  corpora. Not today.
- **Training objective**: margin/max99/clip40 is identical in both bundles; clip 1.5 null; pairwise/listwise has no
  affordable label (L615); TD bootstrap exists in `train_value.py` but its validation loss is computed against the
  terminal margin while the trained target is remaining margin, and it has no tests - not a first-day bet.
- **Ruler**: the anchor now running is the parity reading; 4k pooled (SE 0.79, ±1.6) is the mirror ruler and 4k NETWORK
  is the level ruler. No cheaper ruler work today; no 16k deploy-gate spend until NETWORK >= 65.
- **Architecture/feature**: identical to the champion on every measured axis; no missing observation column; sequence
  encoder is a multi-day constraint change, named below, not runnable today.

## Stage commands (exact)

### Pre-flight (10 min, read-only)
- Read the anchor reverse result and write the pooled `zero_world` vs `champion_nosell_l5` number.
- Confirm `C:/ares/pack/econ18_c8` exists and `D:/ares/tmp/names_2026-12a.json` is available; confirm C: >= 90 GiB free.
- For stage 3, 20-game pre-flight (`--games 20`) of each `--set` to confirm the `[SEARCH]` config line prints
  `samples=4` / `playout [MULLIGAN, STANDARD_ACTION]` and no startup refusal (METHOD 4 no-op rule).

### Stage 1 - B4 clean retest (seat 0, one brick)  ~1 h
```powershell
py -3 ml/train_value.py --packed C:/ares/pack/econ18_c8 --out C:/ares/runs/zero_econ_s0/v_econ_s0 `
    --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1 --seat 0

py -3 ml/make_bundle.py --out C:/ares/bundles/zero_econ_s0 `
    --flags-from C:/ares/bundles/zero_world/RUN.json `
    --policy C:/ares/bundles/zero_world/models/policy `
    --value C:/ares/bundles/zero_world/models/value_2,C:/ares/bundles/zero_world/models/value_3,C:/ares/runs/zero_econ_s0/v_econ_s0 `
    --phase C:/ares/bundles/zero_world/models/phase `
    --mulligan C:/ares/bundles/zero_world/models/mulligan
```
Add the lineage block (`cycle 9`, policy chain 9; note "B4 clean retest, seat-0 only, one-brick value"). Gate:
```powershell
py -3 ml/comparable.py --policy C:/ares/bundles/zero_econ_s0/models/policy `
    --value C:/ares/bundles/zero_econ_s0/models/value_1,C:/ares/bundles/zero_econ_s0/models/value_2,C:/ares/bundles/zero_econ_s0/models/value_3 `
    --phase C:/ares/bundles/zero_econ_s0/models/phase --mulligan C:/ares/bundles/zero_econ_s0/models/mulligan `
    --laps 9 --lineage-cycle 9 --common-pack C:/ares/pack/served_net1282
```
Cell:
```powershell
py -3 ml/league_run.py --axis bundle --pairs zero_econ_s0:zero_world --swap --games 2000 --seed 23101
```
Note the row count/bias in the result: the member trains on ~2.1M seat-0 rows (not 4.18M); if the gate's own-rows
R2/volume rows flag it, record the number rather than hiding it; the play cell is the verdict.
- PASS (>= 52.0 pooled, CI low > 50.0): `zero_econ_s0` becomes the new ladder head; run a 4k NETWORK reading
  (`bundle_vs_network --bundle C:/ares/bundles/zero_econ_s0 --games 4000 --seed 21103`) as the sanity level (baseline
  58.6), then go to Stage 4.
- NULL (< +1.5): close the contested-economy corpus axis completely (the cleanest form of the corpus did not move the
  player); do not generate Stage 4.

### Stage 2 - gap decomposition (diagnostics, gate-off declared)  ~1.5 h
Build three bundles from `zero_world`'s flags, each replacing exactly one model group with `champion_nosell_l5`'s:
```powershell
# value trio donor (policy/phase/mulligan = zero_world; value = champion_nosell_l5 value_1..3)
py -3 ml/make_bundle.py --out C:/ares/bundles/zw_donor_value --flags-from C:/ares/bundles/zero_world/RUN.json `
    --policy C:/ares/bundles/zero_world/models/policy `
    --value C:/ares/bundles/champion_nosell_l5/models/value_1,C:/ares/bundles/champion_nosell_l5/models/value_2,C:/ares/bundles/champion_nosell_l5/models/value_3 `
    --phase C:/ares/bundles/zero_world/models/phase --mulligan C:/ares/bundles/zero_world/models/mulligan
# phase donor (everything zero_world except models/phase)
py -3 ml/make_bundle.py --out C:/ares/bundles/zw_donor_phase --flags-from C:/ares/bundles/zero_world/RUN.json `
    --policy C:/ares/bundles/zero_world/models/policy `
    --value C:/ares/bundles/zero_world/models/value_1,C:/ares/bundles/zero_world/models/value_2,C:/ares/bundles/zero_world/models/value_3 `
    --phase C:/ares/bundles/champion_nosell_l5/models/phase --mulligan C:/ares/bundles/zero_world/models/mulligan
# policy donor (everything zero_world except models/policy)
py -3 ml/make_bundle.py --out C:/ares/bundles/zw_donor_policy --flags-from C:/ares/bundles/zero_world/RUN.json `
    --policy C:/ares/bundles/champion_nosell_l5/models/policy `
    --value C:/ares/bundles/zero_world/models/value_1,C:/ares/bundles/zero_world/models/value_2,C:/ares/bundles/zero_world/models/value_3 `
    --phase C:/ares/bundles/zero_world/models/phase --mulligan C:/ares/bundles/zero_world/models/mulligan
```
Cells (one at a time):
```powershell
py -3 ml/league_run.py --axis bundle --pairs zw_donor_value:zero_world --swap --games 2000 --seed 23102 --gate-off
py -3 ml/league_run.py --axis bundle --pairs zw_donor_phase:zero_world --swap --games 2000 --seed 23103 --gate-off
py -3 ml/league_run.py --axis bundle --pairs zw_donor_policy:zero_world --swap --games 2000 --seed 23104 --gate-off
```
Interpretation (pre-registered): a brick carries part of the gap if its donor reads >= 52.0 % pooled with CI low > 50.0;
within ±1.5 = null for that brick; the gap is whatever the three do not explain (interaction/history). Caveat: donor
bricks were trained on the champion's sell=true world; under sell=false their observation `sellFlag` differs; a null on
the value/phase donor is a real statement about the brick in our body, a null on the policy donor carries the OOD caveat.

### Stage 3 - search flag arms (one-way vs NETWORK, 4k each)  ~1-1.5 h
```powershell
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --games 4000 --seed 21101 `
    --set ares.agent.search.determinizeSamples=4 --out C:/ares/tmp/net_zero_world_det4.json
py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world --games 4000 --seed 21102 `
    --set ares.agent.search.playoutExtra=STANDARD_ACTION --out C:/ares/tmp/net_zero_world_stdplay.json
```
Baseline is L762's 58.6 % (seed 18101, same engine/flags). Rule: promote only if an arm reads >= 62.0 %; confirm on a
separate 4k seed >= 60.5 %. Otherwise close the flag. Cost note: `determinizeSamples=4` doubles-to-quadruples V calls on
draw-sensitive menus (~1.4-1.8x cell time); `playoutExtra=STANDARD_ACTION` runs a round playout on that menu (~1.3x).

### Stage 4 - fresh clean contested-economy corpus (conditional on Stage 1 PASS)  ~3.5-4 h
Difference from the corpora that failed: (a) the opponent is `champion_nosell_l5`, the measured 55.6 %-vs-us player with
the **same sell=false flags** on both seats - no sellFlag distribution shift, and it is the actual 5-7-point gap we must
close; (b) training is **seat 0 only** on both value and, if a full cycle follows, phase/policy; (c) one brick at a time.
Pre-flight 20 games; confirm seat 0 = our bundle, seat 3 = opponent, both `[CONFIG]` lines sell=false.
```powershell
py -3 ml/gen_corpus.py --out C:/ares/spl/econ_nosell18 --games 18000 --games-per-chunk 500 `
    --matchups AGENT:AGENT_V2:1 --threads 14 --max-rows-per-game-type 8 --megabytes-per-game 1.4 --seed 23201 `
    --bundle C:/ares/bundles/zero_econ_s0 --opponent-bundle C:/ares/bundles/champion_nosell_l5 `
    --set ares.selfplay.noSwap=true
py -3 ml/pack_and_prune.py --data C:/ares/spl/econ_nosell18 --out C:/ares/pack/econ_nosell18 --candidates --space-ratio 0.4
py -3 ml/pack_merge.py --packs C:/ares/pack/econ_nosell18,C:/ares/pack/cycle8 --out C:/ares/pack/econ_nosell18_c8
py -3 ml/train_value.py --packed C:/ares/pack/econ_nosell18_c8 --out C:/ares/runs/zero_econ2/v_econ2 `
    --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1 --seat 0
```
Build `zero_econ2` with the two kept members (replace the oldest `v_c8`, keep `v_world` and `v_econ_s0`, new `v_econ2`),
zero_world flags, same policy/phase/mulligan as the parent; gate with `comparable.py` (if the nesting row refuses the
shared `cycle8` merge, merge with the new corpus's own-play half or declare the nesting - fix before any cell); cell
`league_run --axis bundle --pairs zero_econ2:zero_econ_s0 --swap --games 2000 --seed 23202`.
Falsifier: measure the new corpus's channel split (our seat card+resource must be > own-play 24.5, opponent's > ours);
if not, the corpus did not contest and is abandoned. Verdict: PASS >= 52.0 pooled & CI low > 50.0; else close the kind.
Disk: 18k raw ~25-27 GiB peak, packed ~4 GiB; raw deleted by `pack_and_prune`; delete `econ_nosell18_c8` the moment
`v_econ2` exists (L521); never delete models or bundles.

### Stage 5 - stop rule and hand-over (RULE ZERO)
- **If Stage 1 passes**: continue the contested-economy line (Stage 4; then a second clean link only if Stage 4 clears
  +2.0); all other stages are optional/second priority.
- **If a Stage 2 donor reads >= 52.0**: the next plan's target is that brick's training axis (value corpus/objective,
  phase data/recipe, or policy training), not another corpus kind; the day's remaining time goes to its smallest test.
- **If Stages 1-3 all close (or false)**: write the rows and hand the search to a **constraint change**, explicitly:
  1. **Architecture (primary inside self-play)**: a history/sequence observation encoder (the state is a snapshot, the
     game is a sequence; no measured deficit, a bet with a plan). Cost ~2-3 days: Java encoder + names/hash change +
     one 18k corpus + retrain trio/phase/policy + gates/cells; not runnable in this day.
  2. **Data source (owner's word required)**: train on the owner's own games (already declined by him) or use the
     stronger frozen self (`champion_nosell_l5`) as the **generator/teacher** rather than only the opponent. Cost ~6 h
     for 18k games + pack + seat-filtered retrain + cell; it breaks the separate-basin premise and needs the owner's
     explicit decision; not run today.
  3. **Compute budget**: a deeper-search teacher (line on BUILD_CARD costs ~12.8x/game, L602; 36x PICK_PHASE depth is
     closed) - priced first as a 100-decision pilot, not a corpus.

## Adversarial to this plan (what would make each fail; what already rules it out)

- **Stage 1** fails if the mixed-seat defect is smaller than the record's -12-point precedent (both seats may be
  distinguishable through the `sellFlag`/opponent features, and the extra rows may even have acted as augmentation). If
  the seat-filtered member still reads 50 ± 2, the contested-economy corpus closes for both defects - a stronger
  closure than B4's. Row-count drop (4.18M -> ~2.1M rows) could also cost the member; the gate's own-rows diagnostics
  and the fixed 4 epochs make that visible without a confound.
- **Stage 2** cells cannot tell "this brick is better" from "this brick is more compatible with the champion's other
  bricks" if the donor bricks were trained on sell=true; the policy donor also carries the OOD caveat. All three nulls
  would mean the gap is the joint history/interaction, in which case the next plan does not touch a single brick.
- **Stage 3** would miss a true +1.5 point flag (4k one-way cannot resolve it at a 62 % bar); that is intentional - a
  flag that cannot show +3 is not worth a 16k spend now. The old-line evidence for both flags was weak (+1.2 z=0.8;
  +2.1 z=1.1) and on another line; that is why the bar is high. Determinism/liveness must be read from the `[SEARCH]`
  line, or the cell is void (METHOD 4).
- **Stage 4** can still be null if an 18k link is below the 3.0 bar even with the clean recipe; the pre-registered bar
  +2.0 is a screen, and a pass needs a replicate/bigger cell or a NETWORK reading before claiming a new best. If the
  contested-economy kind pays once then decays like the world lever, close it after one repeat.
- **What is already ruled out, not recycled**: own-play link/volume; PS-0 world/reprofile; policy lap swap; junkMargin;
  mulligan; card rotation; sell flag; target-clip; afterstates; capacity/width; observation; outcome/BCE/myscore;
  phase Q/horizon/opponent; projectBuilds; blue playout; line tree; deterministic peek; vol60 as own-play; owner's own
  games without his word; deploy gate (needs NETWORK >= 65); any push to main.

## The day's cost and what does not get done

Sequential, one cell at a time, no generation during a cell. After the running anchor ends:
Stage 1 ~1 h -> Stage 2 ~1.5 h -> Stage 3 ~1-1.5 h = ~3.5-4 h; if Stage 1 passes, Stage 4 adds ~3.5-4 h (~7.5 h total).
Disk: Stages 1-3 use 0 new GiB; Stage 4 peaks ~27 GiB raw + ~4 GiB pack, raw deleted at pack and mix deleted at member,
C: stays >> 40 GiB free. Not done: any new corpus unless Stage 1 passes; any architecture/encoder work; any 16k arm;
any deletion of models/bundles; any change to the served player; no league/generation while the anchor runs.
