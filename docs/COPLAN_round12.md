# COPLAN round 12 - the zero lineage: the structured hand/card-token set-encoder pilot on `cycle8` (16/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` rows L761-781 (especially L769 owner decision,
L771/L776 NO-GOs, L777-L779 round 10, L780-L781 round 11), `docs/COPLAN_round11.md`,
`docs/reviews/critic_coplan_round11.md`, `docs/COPLAN_round10.md`, `docs/reviews/critic_coplan_round10.md`,
`docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`, and the code/instruments: `ObservationBuilder.java`,
`CardFeatures.java`, `HandCardDecisions.java`, `BuildCardDecisions.java`, `BlueActionDecisions.java`,
`ml/history_probe.py`, `ml/sequence_probe.py`, `ml/weight_probe.py`, `ml/action_token_probe.py`,
`ml/train_value.py`, `ml/sequential.py`, `ml/ares_data.py`. Read-only pack checks: `C:/ares/pack/cycle8`
(manifest/recipe, `BUILD_CARD`/`PERFORM_BLUE_ACTION`/`PICK_PHASE`/`BUILD_INPUT` labels and sampled obs),
`D:/ares/tmp/names_2026-12a.json` (existing names file, read only), the live packs `cycle8`, `world_ps0`,
`seed_zero` + small rulers, `C:/ares/bundles/zero_world/RUN.json` and `zero_cycle8/RUN.json`, and the round-11 probe
logs `C:/ares/tmp/coplan11/{weight_probe,action_token_probe}.{json,log}`. No code, ledger, cell, generation or training
was written or started by the co-planner; this file is the only write. C: has **187.7 GiB free** (23 GiB RAM free,
RTX 3070 Ti 8 GiB); no D: writes.

## 1. State read and the data verification that decides the pilot

1. **Real best and rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (mean
   100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap 6.76, L765);
   served champion 65.3-66.6. The search carries: as-is 58.6, search=off 15.8, sell=true 0.8 (L762). The levers
   measured since are closed/null: own-play +1.4 closed; PS-0 world paid once (+3.65) then world2 -8.24 vs
   `zero_world` (L761; 54.12 vs 45.88) and world3/4 below bar; contested-economy clean seat-0 49.64; champion-brick
   donors value 47.89 / policy 50.65 / phase 50.85 over 16k; policy lap 49.81; junkMargin 50.0; mulligan noise; card
   rotation dead; target-clip +0.6; `determinizeSamples=4` 58.64; `playoutExtra=STANDARD_ACTION` 58.43; DRAFT playout
   invalid; corpPlayout 48.45; search-off policy-only value corpus 47.94/49.29; history 40-col delta NO-GO (L771);
   sequence-of-snapshots GRU K=16 NO-GO (L776); blue line tree CLOSED BY COST (L780); `pairsTop=3` 50.51 (L778);
   row-distribution weighted training NO-GO (L780); candidate-token action-conditioned pilot NO-GO (L781).
   The sequential ruler is built and calibrated (L779) and is **not** a strength lever; it is not used here.
2. **Owner constraint (L769), unchanged.** Self-play only; develop as if no stronger teacher exists; champion/NETWORK
   are fixed external rulers/diagnostic partners only; no champion games/models/data as teacher or corpus; no
   external-opponent corpora; no hand-written rules in the deployed player; old-vs-new parked; no push to `main`; no
   served-player edit; never delete models/bundles; keep a pack only while a brick of the current best trio/seed was
   trained on it (live packs `cycle8` 13.5, `world_ps0` 6.9, `seed_zero` 8.6 GiB + small rulers).
3. **Data verification of the 1282 observation (read-only, decisive for the pilot).**
   - Pack `C:/ares/pack/cycle8`: `obsSize` 1282, layout `2026-12a`, 36 000 games, 14 recorded types; the kept-row pool
     used by the value recipe is **2 619 207 kept rows / 36 000 games** (same pool as `ml/weight_probe.py`, L780; the
     pack holds 2 825 738 raw rows before `keep`).
   - **Hand identity bits = the 268 contiguous columns 729..996**, the names with prefix `cards:in_my_hand_`
     (`names[729]` through `names[996]`; verified contiguous and 268 long). These are exactly the 268 columns every
     value critic drops (`--drop-prefix cards:in_my_hand_`), leaving the 1014-column masked snapshot.
   - **Blue-table identities = 83 card classes PER SEAT, i.e. 166 columns, not 83 total**: `cards:my_blue_*` at
     **1070..1152** (83) and `cards:opponent_blue_*` at **1153..1235** (83). The two lists are the same 83 names, and
     all 83 are a **subset of the 268 hand-card names** (blue classes are hand vocabulary rows). The 268-card
     vocabulary in `cards:in_my_hand_*` order contains every blue class; the remaining 30 `cards:*` columns are
     aggregate/indicator columns (`on_table`, `science_on`, `max_double_payment`) and are not identity sets.
   - **Optional credits:** the 166 blue identity bits are **already present in the masked 1014 snapshot** (only the
     268 hand columns are dropped); the hand aggregate block (`hand:cards/10`, colour/tag counts, prices,
     affordable) is also present. So M0 already sees raw blue identity bits; only hand identity is withheld.
   - **Both seats are in `cycle8`.** Label `seat` takes values **0 and 3**, roughly 50/50 (e.g. `BUILD_CARD` kept:
     142 071 seat 0 / 141 240 seat 3; sampled types all ~50/50). `noSwap=true` pins the two seats; both are self-play
     lineage players (manifest recipe: generator `zero_cycle7`, opponent `zero_cycle6`, `AGENT:AGENT_V2:1`,
     `sell=false`). The hand bits are **private to the acting seat**: every row is `Decision.observation()` oriented
     to its own player as `me`/`my`; `cards:in_my_hand_*` is that row's player's hand only, and the opponent's hand is
     never in the vector (`ObservationBuilder.buildPublic` zeroes the hand block for the opponent's position). The
     blue blocks are from the acting seat's perspective (`my`/`opponent`), public. Value training on all kept rows
     (both seats) is the deployed recipe; no seat label is fed to the model.
   - Bits are binary 0/1 (sampled 3 000 kept rows/type, no other values); hand size mean ~9.3-11.3 (max 17-28 in
     sample), my-blue mean ~5.5-8.1 (max 23-25), opponent-blue mean ~5.5-7.3 (max 20-23); empty hand rare (0.03 % in
     `BUILD_CARD`, 2 % in `PERFORM_BLUE_ACTION`). The script must print full-pack set-size/coverage stats and
     fail loudly on any set exceeding its padded capacity or on non-binary/non-finite bits.
4. **Why this is the right next spend and what is new.** Round 11's own RULE ZERO hand-over (COPLAN round 11 Stage 4a /
   Review 42) is this pilot: a **structured, permutation-invariant, shared-card-embedding set/attention encoder**
   over the hand identity set and the two public blue-table identity sets, on existing `cycle8`, 2-4 h offline, zero
   generation. This is **not** raw hand unmask: raw unmask was closed as a strength lever (L309) and is kept only as
   the `M_hand` control; indeed L781 measured `M_hand` on `BUILD_CARD` at R2 +0.00414 / AUC -0.00081 and on
   `PERFORM_BLUE_ACTION` at +0.00723 / +0.00039 — near-null. The new mechanism is structural: one shared 268-card
   embedding table used by hand cards and blue-table cards of the same class, separate role pooling
   (hand / my blue / opponent blue), permutation invariance, and learned attention pooling over each set, so hand and
   table identity can share statistical strength and interact through the head. The motivating sufficiency hole is
   old and explicit (L211/L195: V cannot see which cards are in hand; masked-only V is hand-blind by construction);
   the pilot tests whether the structured representation extracts held-out margin signal that raw concatenation
   (`M_hand`) does not. **Honest prior:** low-to-moderate; a NO-GO is a real and useful closure of this encoder
   design on `cycle8` (METHOD 12: not all card architectures), and a GO licenses only a separate signed Java
   model-format design, not a build.

## 2. Recommendation

**Primary spend (the whole 2-4 h): implement and run one locked, zero-generation offline pilot
`ml/set_probe.py` on `C:/ares/pack/cycle8` comparing five arms — `M0`, `M_hand`, `M0_cap`, `M_set`, `M_perm` — on
the same game-disjoint split, rows, target, recipe and seed, with pre-registered GO/NO-GO bars. No Java, no engine,
no layout change, no new corpus, no cell, no generation.** If GO: write a separate Java model-format design for a
later signed plan. If NO-GO: hand Stage 4b (another representation/constraint change) to a fresh co-planner/critic
with concrete candidates named below.

Ordered and clocked (one cell at a time; no cell/generation in this plan; offline GPU work must not overlap a running
cell):

| clock | stage | output / decision |
|---|---|---|
| 0:00-0:15 | Stage 0 read-only preflight: `ml/disk_audit.py`, hashes/live packs, confirm `cycle8` + names file, confirm no JVM/cell running | clean state, free GiB, known columns/baselines |
| 0:15-1:15 | Stage 1 implement `ml/set_probe.py` + `ml/tests/test_set_probe.py`; loud checks and permutation-invariance test; 1-2 min GPU smoke on a small subset/time-box | script live, all 5 arms train, checks pass |
| 1:15-3:00 | Stage 2 full locked pilot on `cycle8` (2 619 207 kept rows, 36 000 games; 5 arms, epochs 4, GPU) + game-clustered bootstrap/breakdowns | JSON + log + arm table |
| 3:00-3:30 | Stage 3 apply pre-registered GO/NO-GO; write JSON/log and hand the implementer the exact summary for ledger rows; if GO draft the separate Java model-format design brief; if NO-GO name Stage 4b next attempt | signed GO/NO-GO, queue not empty |

Soft budget up to 4 h; if implementation slips, time-box and do not alter the pre-registered design or bars. A
pipeline/smoke failure is **VOID (implementation)** (METHOD 14), fixed and rerun with the same locked config, never
recorded as a scientific NO-GO.

## 3. Ranked alternatives (honest priors, costs, verdict rule)

| # | spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Structured hand/card-token set/attention encoder pilot on `cycle8` (this plan)** | Named RULE ZERO hand-over (COPLAN round 11 Stage 4a / Review 42). Hand identity is the one measured sufficiency hole (L211) and is masked in the deployed value trio; raw unmask alone was closed as a strength lever (L309) and is near-null on held-out R2/AUC (L781). Shared 268-card embeddings across hand/my-blue/opponent-blue + permutation-invariant attention pooling is a genuinely different representation, zero generation, zero Java, existing self-play pack; tests whether structure beats raw concatenation and capacity controls. | 2-4 h offline (script/tests ~1-1.5 h, GPU ~15-45 min, analysis ~15-30 min); 0 generation, 0 Java, logs <10 MB; Java multi-day only after a separate GO design. | **PRIMARY.** GO iff all bars in §5.4 (M_set beats M0, M_hand, M0_cap; perm control clean); GO licenses a Java model-format design only; NO-GO closes this encoder design on `cycle8`, not all card architectures. Honest prior low-moderate. |
| **2** | **Cheap direct blue second-action pair scorer (new search mechanism, not the closed line tree)** | Blue menus are ~8/game (cap reached), extra activation used greedily in 84.3 % of games (L516); one-ply V ranks single blue actions only. Old blue *round playout* (policy continuation to next phase pick) was null (L601); old blue line tree is VOID/cost-closed (L531/L780) because `rootSeeds`/policy projections cost >12x; `pairsTop=3` was BUILD_CARD only (50.51, L778). A direct ordered-pair afterstate scorer among top-K blue candidates (apply a then b, read V(afterstate after b), fallback single-ply if the next our-decision is not `PERFORM_BLUE_ACTION`; no `processSimulation`, no determinization per line, treated-seat only) is a new, cheap estimator with a direct play readout. | 2-3.5 h: Java flag/tests/probe ~1-1.5 h, 20-game preflight (~5 min, require pair-opportunity menus >0 and wall time <=2.5x), one-seat 4k pooled cell ~30-45 min; 0 generation. Must be a separately signed design (touches `OnePlySearch`). | **Not this 4 h; named next if the set pilot closes.** Prior small/uncertain; two nearby negative priors (blue playout null, line-tree cost closure) and `pairsTop` null; direct play test is the verdict. Pre-registered PASS >=52.0 % & CI low >50.0; NULL <51.5; band repeat fresh seed; never at a budget that prunes STOP/third actions by weak policy prior. |
| **3** | **Stateful online recurrence trained game-interleaved** | The L776 GRU was a fixed K=16 window of prior kept snapshots (and L771 a 40-col hand-built delta); neither is a true recurrent value state propagated through the whole game with truncated BPTT. Could in principle infer hidden/deck/opponent-policy history the snapshot omits. But two history/sequence NO-GOs (L771/L776) are direct negative priors; `cycle8` is capped at 8 rows/type/game and cannot give clean contiguous trajectories (needs a new uncapped corpus); deployment inside one-ply search/afterstates/determinizations needs forked hidden state (multi-day Java semantics). | Generation ~35-40 min at ~1.8 games/s for ~4k uncapped games (~50 GB raw, deleted at pack), pack ~10-20 min, C: 187 free enough; training pilot 3-6 h; Java stateful build days if GO. | **Stage 4b candidate, not this 4 h.** Requires new self-signed pilot + generation; GO only licenses Java stateful design; low-moderate prior given L771/L776. |
| **4** | **Per-type dedicated value critic (e.g. `BUILD_CARD`, `PERFORM_BLUE_ACTION`) on existing `cycle8`** | `valueModel.types` exists; a menu specialist could fit the afterstate distribution where search spends decisions. Old-line BLUE_INPUT dedicated critic neutral (L182b); type specialists gave little; width/capacity family closed (L666); splitting the 2.62M-row pool shrinks each specialist's data 5-20x. | ~2-3 h offline + one-brick member/gate + 4k cell; 0 generation. | **Backup, low prior.** Offline specialist must beat the generalist on its own held-out menu rows on both R2 and AUC with clustered CI low >0 and capacity control before any cell. |
| **5** | **New public feature block** | Requires its own **measured deficit first**. The known old feature deficits are closed or encoded: hand identity is this pilot; 2-column engine bump is a linear functional of the 83 class bits, 0 information and already priced (L701); blue identities and hand aggregates are already in 2026-12a; the 40-col history delta was falsified (L771). | — | **Not chosen: no measured deficit; do not invent features without one.** |
| **6** | **Another self-play corpus / world / profile / contest** | Own-play ladder closed (+1.4), PS-0 world decayed (+3.65 then -8.24 world2, world3/4 below bar), contested-economy closed clean (49.64), search-off policy-only corpus closed (47.94/49.29), card rotation dead by census, multi-past-self is already the cycle kind. No genuinely new corpus mechanism is named. | 4-7 h generation/pack/train/cell + disk. | **Not chosen; do not recycle without a new mechanism.** |
| **7** | **Policy distillation / policy lap / search-as-teacher / score-breakdown or auxiliary targets / capacity/ensemble/soup / closed search flags** | Policy lap null 49.81 (L763); old-line Expert Iteration -2.9 (L200); raw policy 15.8 % (L762) but policy brick not the carrier; score-breakdown targets closed old-line (L13/L64/L88/L123); capacity/width closed (L666, L781 M0_cap R2-only inflation); ensemble/soup family closed; determinize/playoutExtra/corpPlayout/pairsTop/blue playout/junkMargin/mulligan/sell/donor bricks all closed/null. | — | **Rejected; do not recycle without a new mechanism.** |

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB and classes (expected ~187.7 GiB; live packs `cycle8`, `world_ps0`,
  `seed_zero` + small rulers; no deletion planned; no D: writes).
- Confirm `C:/ares/pack/cycle8/manifest.json`: `obsSize` 1282, layout 2026-12a, 36 000 games, recipe generator
  `zero_cycle7`, opponent `zero_cycle6`, matchups `AGENT:AGENT_V2:1`, set `ares.agent.sell=false`,
  `ares.selfplay.noSwap=true`, max rows 8/type/game; confirm `D:/ares/tmp/names_2026-12a.json` exists and is a
  1282-name list. Confirm `zero_world/RUN.json` (lineage cycle 9; value trio `zero_cycle7/v_c7`, `zero_cycle8/v_c8`,
  `zero_world/v_world`; flags unchanged; layout 2026-12a; search oneply) and the baseline numbers in §1.
- Confirm no JVM cell/generation is running (kill/avoid overlap; one cell at a time; offline GPU probe is not a cell
  and must not run alongside one). No owner question: L769 governs; everything is self-play `cycle8` only.

## 5. Stage 1-3 - the locked `ml/set_probe.py` pilot

### 5.1 Data, split and locked recipe

- Input: existing `C:/ares/pack/cycle8` (read-only), existing names list `D:/ares/tmp/names_2026-12a.json` (read
  only; no D: writes). Zero generation; zero new pack.
- Pool: all kept rows of the pack exactly as the deployed value recipe / `ml/weight_probe.py` (empty `TYPES_FILTER`,
  `keep` mask honoured): expected **2 619 207 rows, 36 000 games**. Both seats (0 and 3) included; no seat filter
  (value training is perspective-oriented and uses all kept rows; report per-seat breakdown).
- Split: **by game**, the trainer's own game-hash split via `train_value.load_packed` with `val_fraction=0.1`,
  split seed 1 (the `v_c8` / `weight_probe.py` convention; expected train 2 356 780 / val 262 427 rows, val 3 600
  games); assert zero game overlap. All arms share the identical rows, split, ordering, target and metrics.
- Target: `clip(margin/20, -3, 3)`; scaling `max99` on training rows only (99.9th percentile of |x| per column,
  zero → 1); train 4 epochs at batch 4096, Adam lr 1e-3, weight_decay 1e-3, hidden snapshot branch `[512, 256]`,
  final epoch weights evaluated (no early stopping, no val-based model/epoch/hyperparameter selection; all arms same
  seed `33001`, deterministic generators; arm-specific seeds fixed in code and printed). Report parameters/seconds.
- Metrics on held-out rows: margin R2 (`hp.r2_score_weighted`) and sign-AUC (`hp.auc_weighted`, `hp.auc_labels`,
  draws 0.5). Paired differences vs `M0` with **200-resample game-clustered bootstrap 95 % CI**
  (`hp.cluster_bootstrap`) and **two disjoint held-out game halves** (`hp.half_gains`), exactly the existing probes'
  machinery. Report per-type (all types with >=50 val rows), per-round bands (0-4, 5-11, 12+), per-seat (0 vs 3),
  hand-size quartiles, and top-frequency hand-card groups (val n>=500) for M0/M_hand/M_set plus gains; all
  diagnostics, never GO conjuncts.

### 5.2 Arms and exact architecture (same rows/split/seed/epochs; `M0`/`M_hand`/`M0_cap`/`M_perm` are controls)

All snapshot inputs use the same 1014-column masked or 1282-column unmasked matrix and the same max99 train-only
scaling; all arms share the snapshot MLP shape `[512, 256]` (ReLU, linear head) unless matched:

1. **`M0` (masked snapshot baseline, deployed recipe):** 1014 kept columns (all names not starting
   `cards:in_my_hand_`) -> 512 -> 256 -> 1; 651 265 params (reproduce the existing masked baseline).
2. **`M_hand` (raw-unmask control — the closed L309 lever kept as a control, not a ban):** full 1282 columns
   (1014 masked + 268 hand identity bits) -> 512 -> 256 -> 1; 788 481 params.
3. **`M0_cap` (capacity control):** masked 1014-column snapshot MLP with first hidden width `h1` chosen to match
   `M_set`'s exact parameter count (`match_width`, exact counts printed; expected `h1=526`, ~669 059 params, gap <=
   max(500, 1 % of `M_set` params); if the match gap exceeds that, exit non-zero). Rules out a width-only gain.
4. **`M_set` (primary structured set/attention encoder):**
   - Snapshot branch: 1014 masked columns -> 512 -> 256 (ReLU) = `h_snap` (256); **full masked snapshot retained**
     (including raw blue bits and hand aggregates), so `M_set` contains `M0`'s information and a gain is the
     incremental structured-card signal.
   - Card vocabulary: the 268 `cards:in_my_hand_*` names in their column order; map each `cards:my_blue_*` and
     `cards:opponent_blue_*` name to its index in that same 268-name vocabulary (all 83 per seat exist; assert).
   - Extract three binary sets per row (dynamic padded slot arrays + masks, hard cap 64 slots/set; loud failure if
     exceeded; empty set → zero pooled vector): `H` = hand identity cols 729..996, `MB` = my blue cols 1070..1152,
     `OB` = opponent blue cols 1153..1235.
   - **Shared embedding** `E = nn.Embedding(268, 64)` used by all three sets for the same card class (no hand-written
     card props/mechanics/tags/prices — learned identity embeddings only). For each role `r in {H, MB, OB}`:
     tokens `T = E[ids_r]`; **mean pool** `m_r = mean(T)` (64); **attention pool** with one learned role query
     `q_r in R^64`: scores `T @ q_r / sqrt(64)`, masked softmax over present slots, `a_r = sum(softmax * T)`
     (64); `z_r = concat(m_r, a_r)` (128). Concatenate `[z_H, z_MB, z_OB]` (384) with `h_snap` (256) -> linear head
     640 -> 1. Permutation invariant by construction (no slot positions); empty sets contribute zeros.
   - Expected exact params: snapshot 651 008 + `E` 17 152 + 3 queries 192 + head 641 = **668 993** (print exact;
     `M0_cap` matched to this).
5. **`M_perm` (shuffled-card / permutation control):** identical `M_set` architecture and capacity, but the row's
   `(H, MB, OB)` set triple is permuted **across rows within each split separately** (train among train rows, val
   among val rows; fixed seed; padding masks/lengths move with the set), preserving exact set-size and card-marginal
   distributions including the joint triple, breaking pairing with that row's snapshot and outcome. Assert the
   permuted set arrays differ from the originals.

No other variants, no architecture search, no tuning after seeing validation; optional diagnostics (if time) are
reported separately and never change the verdict.

### 5.3 Loud checks and tests (METHOD 4; `ml/set_probe.py` + `ml/tests/test_set_probe.py`)

Exit non-zero on any of: names file missing / length != 1282; pack `obsSize` != 1282; hand prefix count != 268,
`cards:my_blue_` count != 83, `cards:opponent_blue_` count != 83; any blue name missing from the 268-name hand
vocabulary; any card-identity bit outside {0,1} or NaN/inf; any row exceeding slot cap / bad padding; missing
`keep/game/seat/round/margin`; NaN/non-finite obs/labels; <10 000 train rows or <1 000 val rows; overlapping game
split; `M_perm` arrays identical to real sets; parameter-match gap > max(500, 1 %); permutation-invariance unit test
fails (random slot permutation of a batch gives max output diff > 1e-5); non-finite predictions; output JSON exists
without explicit overwrite flag. Print: column resolution (indices/counts), set-size stats (mean/max/empty share)
and card coverage (distinct card IDs in train/val) for H/MB/OB, rows/games/train/val counts, val games, seeds,
arm param counts, seconds, all CIs/halves/breakdowns; write `C:/ares/tmp/coplan12/set_probe.json` and `.log`. Tests:
column resolution/mapping, set extraction/masks, exact permutation invariance, parameter matching, loud failures
(wrong width/counts, non-binary bits, overlapping split, identical perm, missing labels). A 1-2 min GPU smoke (e.g.
fixed small subset/1 epoch on a subset of games; not a gate) must show all 5 arms train, finite predictions, perm
control differs and parameter match passes before the full run.

### 5.4 Pre-registered GO / NO-GO (all conjuncts; primary endpoint = held-out full pool)

**GO iff every one holds:**
1. **vs masked baseline:** `M_set - M0` held-out R2 >= **+0.005** AND AUC >= **+0.002**, 200-resample
   game-clustered 95 % CI low > 0 for both, and both disjoint held-out game halves positive for both metrics.
2. **vs raw-unmask control:** `M_set - M_hand` R2 >= **+0.002** AND AUC >= **+0.002**, clustered 95 % CI low > 0 for
   both, and both disjoint halves positive for both.
3. **vs capacity control:** `M_set - M0_cap` R2 > 0 AND AUC > 0 with clustered 95 % CI low > 0 for both.
4. **shuffled-card control clean:** `M_perm - M0` R2 <= **+0.002** AND AUC <= **+0.002**.
5. **integrity:** all rows/split/seed/epochs identical across arms; parameter match and permutation-invariance
   checks pass; no NaN/leak; smoke liveness passes.

**NO-GO** if any conjunct fails. No partial GO, no retuning, no fresh-seed chase, no post-hoc change of bars;
pipeline/VOID failures are fixed and rerun with the identical locked config, never recorded as NO-GO. A NO-GO
falsifies **this structured shared-card-embedding set/attention encoder design on `cycle8`**; it does not falsify all
card architectures or all representation changes (METHOD 12). A GO licenses **only** a separate signed Java
model-format design (pure-Java inference of the shared embedding + set pools + snapshot MLP, layout unchanged
2026-12a because hand bits are already in the observation; trainer/export, test, bundle and future one-brick 4k cell
design signed first) — not a build in this plan.

## 6. What a GO licenses, and the RULE ZERO hand-over (never "closed, therefore done")

- **If GO:** implementer records the GO adjudication; a fresh design brief (not code here) specifies the Java
  model-format, export parity, non-hand-written-rule check (learned embeddings only), and a separate one-brick play
  cell plan (likely replace `value_2` with a member trained on `cycle8`, keeping 3 distinct corpora and 36k volume;
  PASS/NULL/band as rounds 9-11, no `--gate-off`). No Java/engine/layout/cell work in this pilot.
- **If NO-GO:** hand Stage 4b to a fresh co-planner/critic (owner protocol) with these concrete named next attempts
  and triggers, ranked as in §3:
  1. **Stateful online recurrence trained game-interleaved (truncated BPTT per game):** needs a new uncapped
     self-play corpus (not `cycle8`'s cap-8 sparse rows; ~4k uncapped games at ~1.8 games/s ≈ 35-40 min + pack+cleanup,
     ~50 GB raw deleted at pack; C: 187 GiB headroom); offline pilot must beat masked M0, capacity-matched and
     shuffled-history controls on held-out margin R2/AUC with clustered CI low >0 and both halves positive; GO only
     licenses a separate Java stateful-model/search-semantics design. Prior low-moderate (L771/L776 negative).
  2. **Cheap direct blue second-action pair scorer** (new mechanism, not the closed line tree and not the null
     round-policy playout): Java implementation/tests/probe, 20-game preflight requiring pair-opportunity menus >0
     and wall time <=2.5x, then a one-seat 4k pooled swap cell (PASS >=52.0 & CI low >50.0; NULL <51.5); requires
     its own signed design; prior small/uncertain.
  3. **Per-type critic** only if a later pre-screen beats the generalist on its own menu rows with both metrics and
     capacity control; low prior.
- No owner decision is requested: L769 already declines champion/NETWORK as teacher/data; every stage uses existing
  self-play `cycle8` and the zero lineage's own bricks; no main/served edit; no deletions; no D: writes.

## 7. Stop rules, disk, no-silent-no-op table, and what is NOT done

- **Stop rules:** one cell at a time (no cell in this plan); no generation; offline GPU run must not overlap a cell;
  pre-registered single split/seed and GO bars above; no early stopping/tuning/seed shopping; VOID != NO-GO; NO-GO
  closes only this design on `cycle8`; GO only licenses a separate Java design; no `--gate-off` (no cells here); no
  sequential-ruler post-hoc use; no ledger edits by the co-planner (implementer appends rows after the verdict).
- **Disk/retention:** `cycle8` read-only, no new pack/corpus/mix, no deletion of models/bundles, only small JSON/log
  under `C:/ares/tmp/coplan12/` (<10 MB); C: stays ~187.7 GiB free; no D: writes (existing D: names file read only).
- **What is NOT done:** no Java/engine/layout/model-format/bundle; no cell; no corpus generation/pack/merge; no
  champion/NETWORK games/data/teacher/opponent (L769); no external-opponent corpus; no hand-written card
  properties/mechanics/tags/prices/decision rules in the model or deployed player (embeddings learned from self-play
  outcomes only); no recycling of closed levers (own-play/PS-0 worlds/contested economy/policy lap/target
  clip/score-breakdown targets/row weighting/hand raw-unmask as a lever/history delta/sequence K=16/candidate token/
  width-capacity-ensemble/determinize-playout flags/pairsTop/blue tree/junkMargin/mulligan/card rotation/sell/donor
  bricks); no edits to `zero_world`, the served player or `main`; no old-vs-new champion comparison; no deletion of
  models/bundles; no new feature block without a measured deficit.

| path / check | loud check / test |
|---|---|
| `ml/set_probe.py` | names length 1282, obsSize 1282, hand=268 / my_blue=83 / opp_blue=83, blue subset of 268 vocab, bits binary/finite, labels/keep present, split no game overlap, >=10k train/>=1k val, slot cap/padding, parameters match, perm arrays differ, permutation invariance <1e-5, non-finite prediction refusal; writes JSON+log; prints columns/set stats/card coverage/params/CIs/halves/breakdowns |
| `ml/tests/test_set_probe.py` | unit tests for column resolution/mapping, set extraction/masks/empty sets, exact permutation invariance, capacity match, and each loud failure (wrong width/counts, non-binary, overlap, identical perm, missing labels) |
| `M0` / `M_hand` / `M0_cap` / `M_set` / `M_perm` parity | identical rows/split/seed/epochs/target/scaling; exact param print; M0 reproduces expected masked baseline approximate; M_set has >0 distinct card embeddings touched in train and val; M_perm differs from M_set; no arm silently skipped |
| owner / disk / record | self-play `cycle8` only; zero generation; no D: writes; no model/bundle deletion; no cell; no Java/layout/bundle; co-planner writes only this file; implementer records ledger rows after the verdict |

## The one number

**2-4 h offline, zero generation, zero Java: one locked `ml/set_probe.py` run on existing `cycle8` (2 619 207 kept
rows, 36 000 games, game-disjoint 90/10 split) with five arms (`M0`, `M_hand`, `M0_cap`, `M_set`, `M_perm`); GO only
if `M_set` beats `M0` by R2 >= +0.005 and AUC >= +0.002, beats raw-unmask `M_hand` by R2 >= +0.002 and AUC >= +0.002,
beats `M0_cap`, with clustered 95 % CI lows > 0 and both game halves positive on both metrics, and `M_perm - M0`
<= +0.002 on both; a GO licenses only a separate Java model-format design; a NO-GO closes this structured
set/attention encoder design on `cycle8` and hands Stage 4b to a fresh co-planner with the game-interleaved recurrence
and cheap blue second-action pair candidates named.**
