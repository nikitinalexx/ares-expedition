# COPLAN round 8 - the history constraint, piloted before it is built (15/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` L761-768, `docs/COPLAN_round7.md`,
`docs/reviews/critic_coplan_round7.md`, `docs/reviews/critic_stuck_round6.md`, `docs/CHAMPION_RECIPE.md`,
`docs/METHOD.md`, `docs/PLAN_ZERO.md`, `OnePlySearch.java`, `ObservationBuilder.java`, `ObservationLayout.java`,
`AgentDecisionService.java`, `MarsGame.java`/`Player.java` copy constructors, `ml/pad_model.py`, `ml/train_value.py`,
`ml/league_run.py`, `ml/bundle_vs_network.py`, `ml/gen_corpus.py`, the bundles `zero_world` / `champion_nosell_l5` /
`zw_donor_phase`, the packs (read-only: `disk_audit.py`, row/seat/game counts), and the raw donor-cell logs. No code,
ledger row, cell or generation was written/started. C: has **91.5 GiB free**; torch 2.8 + RTX 3070 Ti is present
(so the offline pilot is a GPU job, not a corpus).

## 1. State read (the facts that decide the plan)

1. **Real best:** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (mean 100.8 vs
   89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap **6.76**, L765).
2. **The frame is measured closed:** search is the carrier (as-is 58.6, search=off 15.8, sell=true 0.8, L762);
   search flags (`determinizeSamples=4` 58.64, `playoutExtra=STANDARD_ACTION` 58.43, L768) null; policy lap 49.81
   (L763); own-play ladder closed at +1.4 (L761); PS-0 world paid once (+3.65) then regressed (-4.12) and
   world3/world4 are local moves around a weaker player (L761); contested-economy corpus clean seat-0 retest 49.64
   (L766); champion-brick donors: value **47.89** (worse than ours), policy 50.65 (null), **phase 51.68 % [50.58,
   52.77] over 8 000** (both seeds positive, 0.32 below the pre-registered 52.0 bar, L767-768).
3. **Both bundles are the same snapshot architecture:** layout 2026-12a, 1282 features, hash
   `bb5a02d3f816b7bb`, hand masked 268 cols, 512x256 value/phase, 256x128 x 14 policy heads, margin/max99/clip40.
   The champion's bricks do not transfer individually into our body (value worse, policy null, phase weak +1.7);
   together they beat us by 6.76.
4. **What is NOT the input to the state:** the current observation is a pure snapshot. It has the round number,
   last round's phase picks, cumulative counts and current levels, but **no trajectory/delta** - not which state
   changed since the last round, not whether income/hand/table grew or was spent, not the opponent's recent move.
   The game's returns are delayed across rounds (income pays on phase 4; engines/cards compound; phase order
   matters). `ObservationBuilder.build()` has no history; `MarsGame`/`Player` keep only `previousChosenPhase`,
   `turns`, and current levels. The history constraint is therefore a real, untested gap - **but it is a
   representation bet: no measured deficit says the snapshot is what causes the 6.76 points.**
5. **Disk facts (read-only audit):** free 91.5 GiB. Packs: `cycle8` 13.5 PROVENANCE (v_c8, phase, policy);
   `world_ps0` 6.9 mis-labelled EXPERIMENT (the surviving component of `world_c8`, the current trio's `v_world`
   plus phase/policy); `seed_zero` 8.6 PINNED; rulers `served_net1282` 0.5, `champ1282sp` 0.5. Closed zero-lineage
   packs: `vol60` 23.0, `econ18` 8.8, `world2` 7.1, `world3` 7.1, `world4` 7.2 (EXPERIMENT); `econ18_c8` 21.9
   and `world4_c8` 20.2 (PROVENANCE of frozen, non-trio, closed bundles `zero_econ*` / `zero_world4`).
6. **A cheap asset the round-7 plan did not use:** `ml/pad_model.py` already pads an exported value/policy model
   with zero-weight appended columns; `comparable.py` already has a declared-port mechanism. Together they let a
   new-layout history test run as **a one-member swap against a bit-identical port of `zero_world`**, not a
   retrain of all four bricks. Gaps to fix (listed in Stage 3): `pad_model` does not stamp the new
   `observationHash`/metrics, and the port check does not understand its interleaved zero-padding layout.

## 2. Recommendation

**Primary constraint change: ARCHITECTURE - a compact history/state-transition observation block.**
Do **not** start with a learned recurrent/sequence network: it costs 2-3 days, needs a new layout anyway, and
there is no measured evidence that a recurrent net beats a small engineered delta block at 18k games. The
smallest mechanism that tests the history hypothesis is a fixed block of **last-round deltas** (current state
minus the same quantities at the start of the previous round, both seats), appended to the observation:
layout `2026-13a` = `2026-12a` + 40 columns (20 per seat). The bet is that **the value/search is missing the
direction and speed of the game state (investment/income/hand/table change), not another corpus or another
snapshot column.** It has a clear falsifier, a zero-generation offline pilot on existing packs, and a cheap
one-member play cell against a zero-padded port of `zero_world`.

**Ordered set for today (first 2-4 hours), sequential, one cell at a time:**
- **Stage 0 (0:00-0:30):** pre-flight, disk audit/cleanup plan, and **ask the owner the data-source question
  now** (no work on it until an explicit answer).
- **Stage 1 (0:30-1:45):** confirm the weak phase-donor lead at a larger pre-registered cell (one swap cell,
  4 000 games/direction = 8 000 pooled new, combined 16 000 with the existing 8 000) **before** spending days
  on architecture. If confirmed, a conditional 2 h fresh-phase-brick refresh probe; if not, the donor lead is
  closed and never quoted as a reason for the architecture bet.
- **Stage 2 (1:45-3:45):** **history pilot on `C:/ares/pack/cycle8` offline** (no cell, no generation, no new
  big disk): does adding the previous-round snapshot delta to the value critic improve held-out, game-clustered
  margin prediction over the snapshot alone and over a permuted-delta control? **GO/NO-GO for Stage 3.**
- **Stage 3 (conditional GO, tomorrow + day 3, ~1.5-2 days):** implement `2026-13a`; generate one 18k corpus;
  train `v_hist_on` and `v_hist_off` from the padded `zero_world` `value_1`; play the one-brick cell on vs off,
  then on vs the padded zero_world. If PASS, promote the candidate and hand to the next cycle; if NULL, close
  this history block and follow the branch in Stage 4.

**What would have to be true for history to pay:** (a) the pilot shows the previous-round delta adds
held-out information beyond the snapshot (not capacity/overfit: permutation control); (b) the Java block is
deterministically available in game copies/rollouts; (c) `zw_hist_on` beats `zw_hist_off` in a gated 4k swap
by >= +2.0 (>= 52.0 % pooled, CI low > 50.0), and beats `zw_pad` by the same bar. **What falsifies it:**
pilot NO-GO, or a null one-brick cell. That closes the promoted design (and the compact history block), not
the search: the next attempt is named in Stage 4.

## 3. Alternatives, ranked and priced (honest evidence vs speculation)

| # | constraint change / spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **ARCHITECTURE - compact history-delta block (`2026-13a`)** | snapshot lacks trajectory; delayed returns over rounds; all in-frame data/search/brick levers closed (L761-768). No direct deficit measured - a bet with a cheap kill. | 2 h offline pilot; **1.5-2 days** if GO (encoder ~6 h + tests, 18k corpus ~2-2.5 h, pack/train/cells ~4 h) + ~4-8 GiB pack, raw ~27-39 GiB peak | **PRIMARY.** GO pilot: delta R2 >= +0.005, AUC >= +0.002, game-clustered CI low > 0, permutation control <= +0.002. Cell PASS >= 52.0 (CI low > 50.0); null < 51.5 closes this block |
| **2** | **PHASE axis - confirm donor then refresh our phase brick** | only positive signal in the sweep: donor 51.68 % [50.58, 52.77] over 8k despite OOD `sellFlag` column (L768). But phase brick seed spread is measured at ~1.2 sd / 2.76 range (L560) and phase *ensemble* is closed (L171); maximum realistic gain ~1-2 points. In-frame, not a constraint change. | confirm cell ~1-1.5 h (8k pooled new, at measured 1.5-1.6 games/s ~1.5-2 h); conditional refresh 3 seeds train 1 min + 3 swaps ~2 h | Run as **Stage 1** because it is the only measured positive and cheap. CONFIRMED only if combined 16k pooled >= 51.5 and CI low > 50.0; then k=3-seed fresh phase-brick probe (packs `cycle8`, `world_ps0`, no new data) >= 52.0 mean or replicate; else close the donor lead |
| **3** | **DATA SOURCE - frozen champion as generator/teacher; or owner's own games** | breaks the separate-basin premise; champion-as-opponent contested corpus already clean-null (L766), champion bricks in our body: value worse, policy null, only phase +1.7. Owner's own games were previously declined (L718: not re-proposed without a new instruction). Still the cheapest *genuinely new* data if the owner allows it. | **~6 h** if yes: 18k games (~2-2.5 h) + pack (~0.3 h) + seat-filtered retrain (~0.5 h) + cell (~1.5 h), ~27 GiB raw peak + pack | **Blocked on owner's explicit word; ask in Stage 0** (exact wording section 4). Do not start, do not assume yes; no self-play violation |
| **4** | **RULER - sequential stopping / paired design** | L703: no instrument cheaper than 16k level orders 1 point; paired design's variance dividend measured 0.33 (not cheaper, NOW 08/12); sequential stopping never built. Does not strengthen the player; lowers the cost of future cells. | ~0.5-1 day to design/implement sequential stopping with calibrated alpha/spending rules + tests; no new disk | Fallback inside the owner's frame if both history and owner options close. It changes the ruler constraint, not the player; the 4k anchor is the last cheap instrument |
| **5** | **COMPUTE - deeper-search teacher** | line tree on BUILD_CARD 12.8x and no game completed in 5.4 min (L592/L602); round-spanning line >400x (L610); PICK_PHASE depth 36x picks worse (L702); leaf V is the same policy-conditional V (fixed point, METHOD 22). A 100-decision pilot could price headroom but the record already prices the family on this engine. | even a 100-decision pilot = several h + code; a corpus would be ~12.8x generation (~months) | **Not now.** Named only as a later attempt if a cheap narrower mechanism (e.g. one rare expensive menu) is proposed; not a today lever |
| - | **Closed, not recycled** | capacity/width 1024-512 worse (P2), 768x384 worse (L11), fourth member dilutes (L690), phase ensemble closed (L171), search flags/leaf/blue playout/projectBuilds/opponentPick over policy (L600/601/718/762/768), target clip/myscore/BCE/score-breakdown targets (L13/L64/L88/L123/L748), sell flag/sell=true (L762), policy lap (L763), contested economy (L766), own-play/world (L761), card rotation/census (L745), junkMargin/mulligan (L738/739/760) | - | Do not reopen without a new mechanism |

**`vol60` decision: NOT AT ALL.** It is 60k games of `zero_world2` (8.2 points behind the best) vs `zero_cycle8`,
same zero-lineage style, 23 GiB; as own-play it is the wrong player and as a league world it is the same kind
that closed (review 37/38). It cannot carry history columns (old 1282 layout). **Delete it in the Stage 0
cleanup** (with the other closed experiment packs), rather than keeping it as a bench ornament.

## 4. The owner question (ask in Stage 0, do not assume the answer)

> **Data-source constraint decision (explicit approval needed):** the zero lineage's own-play, plan-world and
> contested-economy corpora are all measured closed. May the self-play-only data rule be relaxed in either of
> these two narrow ways, or do you prefer neither?
> **(A) Champion as generator/teacher:** allow 18 000 games written by the frozen served champion
> `2026-12-12_ach1282` (or `champion_nosell_l5`) to be used, seat-filtered, to train **one** zero-lineage brick
> (the deployed player and its lineage stay ours; no champion brick is shipped); cost ~6 h + ~4-8 GiB pack.
> This breaks the separate-basin premise because the training distribution would carry the old champion's world.
> **(B) Your own recorded games:** add your human games as an extra training corpus (~1 day including extraction
> and a 500-game pilot); you declined this before, so it is not proposed again unless you now want it.
> If both are no, the plan proceeds within self-play via the history architecture constraint and, if that is
> falsified, the ruler constraint. No work on (A)/(B) starts before your explicit answer.

If the answer is **yes (A)**: the next 6 h after the pilot is one 18k generator/teacher corpus, packed, one
seat-filtered member trained and one-brick celled on the existing ruler; the design (which side's rows, which
brick) is written small and signed before generation. If **yes (B)**: a 500-game extraction/scoring pilot
first. If **no**: continue Stage 2/3 and then the ruler fallback.

## 5. Stage 0 - pre-flight and disk (0:00-0:30)

Read-only:
- `py -3 ml/disk_audit.py` (record free GiB and the class list; C: was 91.5 GiB on 15/12 evening).
- Confirm the three bundles and files exist and hashes match:
  `C:/ares/bundles/zero_world/RUN.json`, `C:/ares/bundles/champion_nosell_l5/RUN.json`,
  `C:/ares/bundles/zw_donor_phase/RUN.json`, `D:/ares/tmp/names_2026-12a.json`;
  confirm `C:/ares/pack/cycle8` and `C:/ares/pack/world_ps0` manifests (44 000 games together, 1282 width,
  hash `bb5a02d3f816b7bb`).
- Cheap phase diagnostic (minutes, read-only): score both phase critics on the same `cycle8` rows:
  `py -3 ml/common_pack_score.py --pack C:/ares/pack/cycle8 --types PICK_PHASE --names D:/ares/tmp/names_2026-12a.json --models C:/ares/bundles/zero_world/models/phase,C:/ares/bundles/champion_nosell_l5/models/phase --rows 20000`
  Record R2/AUC of each; it tells whether the donor's +1.7 is quality or behaviour.
- Send the owner question (section 4). Record the question and any reply next to the plan; no work before a reply.

**Disk cleanup (after the report and before any generation; never delete models/bundles):**
1. **First fix the audit's mislabel:** add `world_ps0` to the protected/PINNED class (it is the surviving
   provenance of the current trio's `v_world`, phase and policy; `train_metrics.data` names the deleted merge
   `world_c8`), with a test in `ml/tests/test_disk_audit_roots.py` that `world_ps0` is never classified
   EXPERIMENT. **Do not run `--delete-packs` before this change** - today it would delete `world_ps0`.
2. Run `py -3 ml/disk_audit.py` and confirm the deletable list is **exactly** the closed zero-lineage experiments
   `vol60` (23.0), `econ18` (8.8), `world2` (7.1), `world3` (7.1), `world4` (7.2) = **53.2 GiB**; archive their
   manifests to `C:/ares/tmp/deleted_packs_manifests/`; then
   `py -3 ml/disk_audit.py --apply --delete-packs`. Verify the deletion (paths absent, free GiB up, audit clean).
3. Separately, after the critic/signing confirms the closed rows, add the frozen closed zero-lineage bundles
   (`zero_world4`, `zero_econ`, `zero_econ_s0`) to `ml/closed_branches.json` so `world4_c8` (20.2) and
   `econ18_c8` (21.9) become CLOSED and can be deleted by the same verified pass (**+42.1 GiB**). If adding
   them is disputed, keep them; the plan does not depend on deleting PROVENANCE packs - 53.2 GiB already leaves
   ~145 GiB free, enough for the 27-39 GiB raw peak + ~8 GiB pack.
4. **Keep:** `cycle8`, `world_ps0`, `seed_zero`, rulers `served_net1282`/`champ1282sp`, all old-line packs and
   all bundles/models. Nothing on D: is written or deleted.

## 6. Stage 1 - phase-donor confirmation (+ conditional fresh-phase probe) (~1-1.5 h)

The donor is the only positive lead in the sweep; it must be either confirmed or closed before the architecture
bet, not left as a "maybe". One cell, one at a time:

```powershell
py -3 ml/league_run.py --axis bundle --pairs zw_donor_phase:zero_world --swap --games 4000 --seed 24101 `
    --gate-off --out C:/ares/tmp/coplan8/league_phase_confirm8k
```

- `--games 4000` is per direction (8 000 pooled new); combined with prior seeds 23103/23113 (8 000 pooled) =
  **16 000 pooled, SE 0.62**. Budget 1-1.5 h at the prompt's cell timing; the donor logs show 21-23 min per
  2 000-game direction (~1.5 h for this cell), so treat overrun as the cell's cost, not a reason to shrink it.
- **Checks (METHOD 4, no silent no-op):** read the cell log: `[CONFIG]` must show `valueModel.phase2` =
  `C:/ares/bundles/champion_nosell_l5/models/phase` and `valueModel2`/`models2` = `zw_donor_phase`; the swap
  guard (`check_swap_pair`) must print both directions and the pooled score with direction gap <= 5; if either
  is missing the cell is VOID, not a result. `--gate-off` is declared because the champion donor cannot pass
  the candidate gate (L767).
- **Pre-registered rule:** **CONFIRMED** = combined 16k pooled **>= 51.5 %** and 95 % CI low **> 50.0 %**;
  **CLOSED** = combined point < 51.0 or CI low <= 50.0; band 51.0-51.5 = no promotion/no more donor cells.
  Record the row either way.
- **If CONFIRMED -> Stage 1b (conditional, ~2 h, no new corpus):** test whether a fresh zero-lineage phase
  brick can reproduce it. Train 3 seeds of the same phase recipe on the existing packs (concatenated `--packed`
  avoids a merge pack; phase training is 21 s/run):
  ```powershell
  py -3 ml/train_value.py --packed C:/ares/pack/cycle8,C:/ares/pack/world_ps0 `
      --out C:/ares/runs/coplan8/phase_s2 --types PICK_PHASE --target margin `
      --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 6 --seed 2
  ```
  (repeat seeds 3, 4; also one candidate on `cycle8` alone and one on `world_ps0` alone if time allows). Build
  each bundle with `make_bundle --flags-from zero_world` keeping zero_world's policy/value trio/mulligan and
  replacing only `phase`; gate with `comparable.py`/league gate; run `league_run --axis bundle --pairs
  <candidate>:zero_world --swap --games 2000 --seed 24110 --gate-off` (4k pooled, ~45 min each measured). Rule:
  adopt a phase candidate only if the **k=3 seed mean** >= 52.0 % with CI low > 50.0 and every seed >= 50.0;
  do not adopt a single lucky seed (L560). If no fresh brick passes, **close the phase axis for this lineage**
  even though the donor was real (a foreign brick is not a lineage brick).

## 7. Stage 2 - the offline history pilot (the 2-4 h go/no-go, zero cells, zero generation)

Implement `ml/history_probe.py` (new, no engine/Java change, no new pack). It uses the existing `cycle8` pack's
saved observations and labels only.

**Inputs / construction**
- Pack: `C:/ares/pack/cycle8` (36 000 games, 2 825 738 rows, 1282 cols, both seats present in labels
  `game/seat/step/round`; `keep` mask honoured; hand prefix `cards:in_my_hand_` dropped as in every critic ->
  1014 kept columns, or keep all 1282 and drop in model; be explicit and print the width).
- Reconstruct per-`(game, seat)` sequences from all decision types' label arrays sorted by `step`; sample a
  deterministic subset (e.g. 6 000 games / up to 300 000 rows with predecessors; seed 24120).
- For each row build two **predecessor** relations, not neighbours by index:
  - `H_round`: the latest earlier row of the same `(game, seat)` with `round < current round` (the delta the
    proposed engine block will compute: current state minus previous-round snapshot);
  - `H_step`: the immediately preceding recorded row of the same `(game, seat)` with smaller `step` (within
    the same round, where one exists).
  Print coverage: paired rows, games, median round gap, same-round share, rows dropped without predecessor.
  If < 10 000 paired rows or coverage < 25 % of sampled games -> pilot VOID (implementation), not a null.
- Features: snapshot `obs_t` (after the hand mask), and `delta = obs_t - obs_prev` (same width). Full 512x256
  net; same rows, same seed, same split by **game** (80/20), target margin/20, scale max99, clip 40, epochs 4,
  batch 4096. No scale leakage: fit mean/std on train only.

**Arms (identical shape/rows/epochs/seed)**
1. `M0`: snapshot only.
2. `M1`: snapshot + `H_round` delta (concatenated; 2028 cols).
3. `M2`: snapshot + `H_step` delta (2028 cols).
4. `Mperm`: snapshot + `H_round` delta whose predecessor is **shuffled across games** (permutation control for
   the extra input capacity/regularisation; must not beat M0 by more than +0.002 R2).

**Readout and pre-registered rule**
- Held-out R2 (margin) and AUC (sign of margin, draws 0.5), each with a **game-clustered bootstrap** (200
  resamples of held-out game ids; 95 % CI on the paired difference vs M0).
- Print a per-decision-type breakdown (BUILD_CARD, PICK_PHASE, DRAFT_CARDS, others) and a per-half split of
  the held-out games (two disjoint halves of game ids).
- **GO** only if at least one of `M1`/`M2` has `R2 - R2(M0) >= +0.005` **and** `AUC - AUC(M0) >= +0.002`, the
  clustered CI low > 0, the gain is positive in both game halves, and `Mperm` gain <= +0.002. Otherwise **NO-GO**.
- Output `C:/ares/tmp/coplan8/history_probe.json` with rows, split, metrics, CIs, permutation and coverage.
  The script refuses a wrong obs width/names length, a pack without labels, overlapping split games, or NaNs
  (fail loudly, non-zero exit). Expected runtime ~1-2 h on the 3070 Ti.
- **Caveats stated now:** `cycle8` is capped at 8 rows/type/game, so predecessors are sparse samples, not the
  full sequence; offline R2/AUC is a sanity readout, not play strength (AUC did not predict play in L172/L668);
  a NO-GO falsifies **the compact previous-round delta block and the cheap "snapshot is missing trajectory"
  hypothesis**, not every possible recurrent encoder; a GO only licenses the one-brick history cell below.

## 8. Stage 3 - conditional build: `2026-13a` history-delta block + one-brick cell (if Stage 2 GO; ~1.5-2 days)

**8.1 Engine / encoder (6-8 h including tests)**
- `ObservationLayout`: add `2026-13a`; it inherits `BUILDER` and `ACHIEVEMENTS` from 2026-12a, and adds
  `HISTORY = "2026-13a".equals(VERSION)`. **Verify `2026-12a` still yields the exact old layout string and
  hash `bb5a02d3f816b7bb`** (golden check); the old layout must be byte-identical.
- `ObservationBuilder.names()`: append 40 columns after the existing 1282 (order fixed, names carry the block):
  `history:delta_[me|opp]_<field>` for 20 fields: `mc`, `mc_income`, `heat`, `plants`, `heat_income`,
  `plants_income`, `card_income`, `steel_income`, `titanium_income`, `win_points`, `terraforming_rating`,
  `hand_cards_count`, `played_cards_count`, `blue_cards_count`, `green_cards_count`, `forests`, `tags_space`,
  `tags_earth`, `tags_science`, `tags_building`. Values are current observation-unit values minus the stored
  snapshot values (same scale as the existing columns); public fields only; `buildPublic` writes the same
  history columns for the opponent seat (they are all public).
- History state: add a per-player snapshot to `Player`/`MarsGame` (a small fixed array + round), **copied in
  the copy constructors**; update deterministically at the round transition (`performStateTransferFromPhase` /
  the transition into `PICK_PHASES`): `previous = currentRound`, `currentRound = current`; first round both =
  initial state so deltas are 0. Copies in search/rollouts inherit and update it with the simulated state, so
  `ObservationBuilder.build` stays deterministic and side-effect-free. Add tests: (1) layout width = 1322
  (or the chosen width) with exact names; (2) first-round history zeros; (3) after income/build one round,
  deltas match the expected signed changes for both seats; (4) identical under `MarsGame` copy and inside a
  rollout; (5) old `2026-12a` names/hash unchanged; (6) `v3_mask.json` gets a `2026-13a` entry identical to
  `2026-12a` (or `loadMask` refuses a missing key loudly).
- `ObservationLayout.VERSION` is printed in `[CONFIG]` and the pack manifest records `observationHash`; every
  model loader already refuses an obsSize mismatch; also make `MlpValueModel`/`NeuralPolicy` refuse a
  hash mismatch when a bundle's model hash differs from the encoder (today value hash mismatch is only a
  warning - for this branch a 1282 model must not silently load under a 1322 encoder; fail loudly).
- `D:/ares/tmp/names_2026-13a.json` regenerated from `ObservationBuilder.names()`; `train_value.py` refuses a
  `--names` length != pack width.

**8.2 Tools (so the port is gated, not declared away)**
- `ml/pad_model.py`: (a) pad all five brick types to the new width and **stamp the new observationHash /
  schemaHash** from the new-layout chunk schemas; (b) write `train_metrics.json` with a `padded_from` block
  (source model path + weights sha256 + padding width) and a fresh `reference.json` for the padded model (or
  remove the stale one; Java's `checkReference` must not read a 1282 reference against a 1322 model);
  (c) verify bitwise on old 1282 inputs that padded logits == old logits (<=1e-6) and print it; (d) test in
  `ml/tests/test_pad_port.py`.
- `ml/comparable.py` / `brick_gate.py`: teach the `ported_from` check the **padding layout** (mean 0/std 1 and
  zero W for appended columns, all old columns byte-equal to source) - a changed old weight or non-zero padded
  column must fail the port check. A padded bundle can pass the gate as a declared port; otherwise it is
  refused, never `--gate-off` by habit.
- `ml/train_value.py`: add `--zero-suffix N` (zero the last N observation columns in train/val and require
  their exported weights stay exactly 0/mean 0/std 1; print the count; refuse wrong N/width). Pinned by a
  test that a nonzero suffix input has zero effect on `v_hist_off`.
- `ml/gen_corpus.py` / `pack_dataset.py`: record the new layout/hash in `recipe.json`/manifest; refuse mixed
  layouts in `load_packed`.

**8.3 Port `zero_world` to 1322 (no retraining; exact control)**
1. Make a tiny new-layout chunk for schemas (model-less zero launch or schema dump):
   `py -3 ml/gen_corpus.py --out C:/ares/spl/hist_schema --games 20 --zero --zero-layout 2026-13a --set ares.selfplay.noSwap=true`
   (confirm 20 finished games, schema shows obsSize 1322 and the new hash).
2. Pad each `zero_world` brick to 1322 with `--schemas C:/ares/spl/hist_schema`:
   `model.json`/weights for `values 1..3`, `phase`, `mulligan`, and the `policy` bundle (candidate features
   unchanged; policy bundle uses the per-type schema hashes).
3. Build `C:/ares/bundles/zw_pad` with `make_bundle --flags-from zero_world` (values = padded value_1..3;
   policy/phase/mulligan = padded) then set `ares.obs.layout=2026-13a` in its `RUN.json` and add a lineage
   note "padded port of zero_world to 2026-13a, zero history weights". Run a 100-game `league_run --axis bundle
   --pairs zw_pad:zw_pad` or a 20-game smoke: if padded weights are exact, its play matches `zero_world`
   (the control is a function of the same old columns; history weights are zero). Record the check.
   *(This port is what makes the layout bump cheap: no full retrain is needed before the first history test.)*

**8.4 One 18k history corpus + one-brick history treatment**
- Generate 18 000 games of the padded zero_world (`zw_pad`), same self-play shape as the previous corpora,
  new layout, seed 25201, raw written to C: only; preflight 20 games must print `[CONFIG]` obs layout 2026-13a
  and the padded model paths and non-zero history columns in the logged observation (check via a small stats
  print or `ml/column_probe.py` on a chunk; if history columns are all zero, the encoder is a no-op -> stop).
  ```powershell
  py -3 ml/gen_corpus.py --out C:/ares/spl/hist18 --games 18000 --games-per-chunk 500 `
      --matchups AGENT:AGENT_V2:1 --threads 14 --max-rows-per-game-type 8 --megabytes-per-game 1.4 `
      --seed 25201 --bundle C:/ares/bundles/zw_pad --opponent-bundle C:/ares/bundles/zw_pad `
      --set ares.selfplay.noSwap=true
  py -3 ml/pack_and_prune.py --data C:/ares/spl/hist18 --out C:/ares/pack/hist18 --candidates --space-ratio 0.4
  ```
  Expected ~2-2.5 h at 2-2.5 games/s; raw ~27-39 GiB peak (C: ~145 GiB free before cleanup, so ample); raw
  deleted only by `pack_and_prune` after a verified pack; pack ~5-8 GiB. Keep `hist18` only while the history
  branch is live; delete when its member exists / branch closes.
- Also make the foreign gate ruler for the new layout: 1 000 games of `zw_pad` vs NETWORK packed as
  `C:/ares/pack/hist_net1k` (~10-15 min, ~0.5 GiB), so the gate has a foreign common pack on 2026-13a.
- Train two value members from the **same padded `zero_world` `value_1`**, same rows/seed/epochs, differing
  only in the history columns:
  ```powershell
  py -3 ml/train_value.py --packed C:/ares/pack/hist18 --out C:/ares/runs/coplan8/v_hist_on `
      --init-from C:/ares/bundles/zw_pad/models/value_1 --target margin --names D:/ares/tmp/names_2026-13a.json `
      --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1 --scale max99 --clip 40
  py -3 ml/train_value.py --packed C:/ares/pack/hist18 --out C:/ares/runs/coplan8/v_hist_off `
      --init-from C:/ares/bundles/zw_pad/models/value_1 --target margin --names D:/ares/tmp/names_2026-13a.json `
      --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1 --scale max99 --clip 40 --zero-suffix 40
  ```
  Check `v_hist_off`'s last 40 columns are exactly zero/mean0/std1 in its exported weights (fail loudly) and
  `v_hist_on`'s are non-zero; check both `train_metrics` has the new layout hash and data `hist18`; each ~15 min.
- Build bundles from `zw_pad` (one value member swapped at value_1, all padded control bricks otherwise), hand
  lineage notes "history one-brick, cycle 10":
  `C:/ares/bundles/zw_hist_on` = `{v_hist_on, zw_pad/value_2, zw_pad/value_3}` + padded policy/phase/mulligan;
  `C:/ares/bundles/zw_hist_off` = same with `v_hist_off`.
  Gate both with `comparable.py` + the league gate (port declaration for padded bricks; hist18 is a new corpus
  for the trained member; same layout 2026-13a; lineage cycle 10 if the policy chain is declared as the
  padded 9-lap chain - record what the gate counts, do not type a hopeful cycle). If the gate refuses the
  port, fix the declared-padding check before any cell (METHOD 4); do not hide it under `--gate-off`.
- **Cells (pre-registered, sequential):**
  1. Mechanism: `py -3 ml/league_run.py --axis bundle --pairs zw_hist_on:zw_hist_off --swap --games 2000 --seed 25202 --out C:/ares/tmp/coplan8/league_hist_on_off`
     → 4 000 pooled, SE 0.79. **PASS >= 52.0 % pooled with CI low > 50.0**; band 51.5-52.0 repeat on seed
     25203; NULL < 51.5 closes the compact history block (do not run a recurrent encoder on this licence).
  2. New-best gate (only if 1 PASS): `zw_hist_on` vs `zw_pad`, 2 000/direction swap, seed 25204; PASS >= 52.0
     and CI low > 50.0. Then a 4 000-game NETWORK reading (baseline 58.6) and the champion-brick anchor
     (baseline 43.24) before calling it the new ladder head; deploy gate stays closed until NETWORK >= 65.
  3. Interpretation guard: check `hist18`/logs that history columns vary (not constant) and the two arms'
     decisions differ only through the history columns; if `hist_on` and `hist_off` produce identical
     decisions in a preflight sample, the treatment is a no-op -> stop and diagnose (METHOD 4).

## 9. Stage 4 - stop rule, branches, and the next attempt (RULE ZERO)

This plan stops a LINE, not the search. Every branch names the next attempt and its trigger:

- **Stage 2 NO-GO:** do not build `2026-13a`. The compact history-block hypothesis is falsified on existing
  data; record the pilot JSON and row. Next, in order: (a) if the owner answered **yes** to champion-as-
  generator/teacher (or games), run the 6 h data-source test (design signed separately); (b) if the answer is
  **no/unanswered**, build the **RULER** constraint change (sequential stopping with a pre-registered
  alpha-spending rule and calibration tests, ~0.5-1 day; paired design's 0.33 dividend is already known); the
  next architecture attempt would be a **longer-horizon learned sequence encoder only after a new pilot**
  (e.g. full uncapped trajectories of a small 2k corpus vs the 18k snapshot baseline), not a re-run of this
  one-brick test.
- **Stage 2 GO but cell NULL (`on vs off` < 51.5):** close the compact history block; the layout, port and
  tooling stay as a measured negative (and as infrastructure); same hand-over as above.
- **Stage 2 GO and cell PASS:** the history block is a real lever; the next plan is the full history-on cycle
  (train phase + policy on `hist18`/a second history corpus with the padded port, gate and cell against
  `zw_hist_on`), then the ladder's next corpus with history features. Do not stop at one member.
- **Stage 1 phase lead CONFIRMED:** if the history line is NO-GO and the fresh phase-brick probe passes its
  k=3 rule, the phase brick becomes the next attempt; if the fresh probe fails, the phase axis is closed even
  though the donor was positive.
- **Stop rules for the day:** one cell at a time; no generation while a cell runs; no 16k deploy spend;
  no push to main; no edits to the served player; no deletion of models/bundles; the co-planner does not edit
  code/ledger.

## 10. No silent no-ops (METHOD 4) - every new path has a loud check

| new flag / path | what must fail loudly / check |
|---|---|
| `ml/history_probe.py` | refuses wrong pack width/names, missing labels, <10k paired rows or coverage <25 %, overlapping game split, NaNs; prints counts, coverage and permutation control; writes JSON and exits non-zero on failure |
| `ares.obs.layout=2026-13a` / history block | old 2026-12a names/string/hash unchanged (golden test); new names count/width exact; `v3_mask.json` entry present or `loadMask` throws; tests that history deltas are zero in round 1, signed/correct after a round, copied in `MarsGame` copies and rollouts, and public in `buildPublic`; `[CONFIG]` prints layout |
| model loaders on width/hash mismatch | value/policy loaders throw on obsSize or observation-hash mismatch (no silent shifted-column read); all padded models carry new hash/reference |
| `ml/pad_model.py` padding | prints old->new width, verifies old-column logits bitwise <=1e-6, stamps new hash/schema, writes `padded_from` metrics and fresh reference; test rejects a changed old weight or non-zero pad weight |
| `comparable.py` / `brick_gate.py` declared port | verifies the padding transform byte/column-wise; refuses an undeclared pad; test with one altered old weight and one nonzero pad |
| `train_value.py --zero-suffix N` | refuses wrong N/width/names, zeroes exactly the suffix, asserts exported weights/mean/std of the suffix stay exact zero/0/1, prints count; test that suffix values cannot change predictions |
| corpus layout | `gen_corpus` recipe/manifest records 2026-13a + hash; `load_packed` refuses mixed widths; preflight 20 games print layout, model paths and non-zero history columns; all-zero history -> stop |
| Phase confirm cell | log shows `valueModel.phase2=champion_nosell_l5/models/phase` and both valueModel sets; swap guard prints pooled/direction gap; `--gate-off` declared; missing line = void |
| Disk deletion | audit protection test for `world_ps0`; manifest archived; `delete_pack` verifies path gone; free-space/audit printed before/after |

## 11. Costs, what does not get done, and disk

- **Today (~3.5-4 h):** Stage 0 0.5 h + Stage 1 cell 1-1.5 h + Stage 2 pilot 1-2 h (sequential; no overlap with
  cells). Output: phase lead confirmed/closed; history GO/NO-GO; owner question sent; ~53 GiB freed.
- **If history GO (~1.5-2 days):** Java encoder + tests ~6-8 h; port/tools + checks ~2 h; 18k corpus ~2-2.5 h;
  pack ~0.3 h; two value trainings ~0.5 h; gate/cells ~1-1.5 h (excluding the conditional 1b phase probe and
  the optional closed-branch pack deletion). No new disk beyond the one corpus.
- **Not done now:** no new own-play/world/contested-economy corpus; no PS-0 reprofile; no policy lap; no
  junkMargin/mulligan/card-rotation/sell/target/ensemble/width/deeper-search work (closed); no full learned
  recurrent network before the pilot; no vol60 use; no owner data or champion teacher without explicit word; no
  16k deploy gate (NETWORK is 58.6 < 65); no change to served player or `main`; no deletion of bundles/models;
  no ledger edits by the co-planner.
- **Cost honesty:** the architecture bet's full price is real (2-3 days if the cell needs a full cycle); the
  pilot and the one-member port are designed so the expensive part is only paid after a cheap, pre-registered
  signal. If the critic judges the offline pilot too weak a licence for even the 1.5-day build, the smallest
  signable alternative is the **owner question + ruler** (sections 4 and 9), with the history pilot kept as a
  2-hour measurement.

## The one number

**1282 -> 1322**: the observation is a snapshot. The next constraint change adds 40 public columns of last-round
delta (both seats, 20 fields) to test, on existing packs first and one gated cell later, whether the missing
information is the game's *trajectory* rather than another corpus or another snapshot feature - with a
permutation control and a pre-registered kill, and with the owner's data-source question asked in parallel
rather than assumed.
