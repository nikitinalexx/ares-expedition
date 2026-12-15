# Review 39 - 15/12, round 8: the co-planner's plan (`docs/COPLAN_round8.md`)

Adversarial critic (METHOD 27/28), round 8. Read in full: `docs/COPLAN_round8.md`; `docs/LEDGER.md` L761-768, L756,
L758, L718, L703; my review 38; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and the artefacts/code the plan cites (read-only):
`C:/ares/pack/cycle8` and `world_ps0` manifests/labels, `C:/ares/bundles/{zero_world,champion_nosell_l5,zw_donor_phase}`,
`C:/ares/runs/zero_world/*` and `zero_cycle8/v_c8`, `ml/disk_audit.py` (report run only), `ml/closed_branches.json`,
`ml/pad_model.py`, `ml/comparable.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/train_value.py`, `ml/gen_corpus.py`,
`ml/make_bundle.py`, `ml/column_probe.py`, `ml/common_pack_score.py`, `ml/tests/test_disk_audit_roots.py`,
`ObservationLayout.java`, `ObservationBuilder.java`, `Player.java`, `MarsGame.java`, `StateTransitionService.java`,
`PickPhaseState.java`, `PickPhaseProcessor.java`, `OnePlySearch.java`, `MlpValueModel.java`, `MlpPhaseModel.java`,
`NeuralPolicy.java`, `DecisionFile.java`, `PlayerIncomesFeature.java`, and the live `torch`/disk state. No code, plan, ledger,
cell or generation was started. C: has 91.4 GiB free; `torch 2.8.0+cu128` sees the RTX 3070 Ti.

**VERDICT: SIGNED WITH CHANGES.** The direction is right and the staging is good: ask the owner early; confirm or close the
one positive phase-donor lead before spending architecture days; run a zero-generation offline pilot with a pre-registered
kill; and make the layout bump testable as a one-brick swap against an exact padded port. The disk plan is also right in
substance. **But the pilot does not test the 40-column block Stage 3 would build, the Java snapshot hook and
`buildPublic` arithmetic have concrete traps, and the padding/gate tooling is missing three things the plan relies on**
(`--expected`, policy `modelHash`, and a league-runner CLI path for `--members` and declared ports). The changes below are
required before implementation.

---

## A. Stage 2 pilot: the pack is real, the 1014-column delta is not the 40-column block

Measured directly:

| check | result |
|---|---|
| `cycle8` manifest | **2 825 738 rows**, 14 types, `obsSize 1282`, hash `bb5a02d3f816b7bb`, recipe `games 36000` |
| `cycle8` label arrays | every type carries `game/seat/step/round/keep`; both seats present (0 and 3); `keep` true 2 619 207 rows; 36 000 games |
| predecessor reconstruction (6 000 sampled games, 436 048 kept rows) | `H_step` paired 218 860 rows (50.2 %, all 6 000 games); `H_round` paired 416 523 (95.5 %, all 6 000 games) |
| **round gap in `H_round`** | **only 75.7 % (315 476/416 523) are exactly one round apart**; gaps 2-13 for the rest (2: 75 393, 3: 18 104, ... up to 13) |
| width/mask | 1282 names; `cards:in_my_hand_` = 268; 1014 kept; concatenated snapshot+delta = 2028 columns |
| environment | `torch 2.8.0+cu128`, CUDA true, NVIDIA GeForce RTX 3070 Ti |

So the script's basic inputs are feasible: arrays exist, sorted by `step` works, and a 6 000-game subset gives hundreds of
thousands of paired rows. **Three things break the pilot's licence as written:**

1. **The representation mismatch is blocking.** The plan says the pilot uses `obs_t` after the hand mask and
   `delta = obs_t - obs_prev` of the **full 1014 kept columns** (lines 187-201), while Stage 3 builds **40 public history
   columns** (20 fields per seat). The 1014-column obs still contains the player's private hand summary, the latent plan
   bits, current-phase/build context and other fields that are not the proposed block (`ObservationBuilder` lines 632-691;
   the dropped prefix is only the 268 `cards:in_my_hand_` bits). A GO on 2028 full-delta columns licenses a different
   feature set, not `history:delta_[me|opp]_<field>`. Either run M1/M2 on the exact 40-column public field mapping the
   engine will expose (plus a separate full-delta arm as a diagnostic), or require the GO on the 40-column arm.
2. **`H_round` is not "last round" in a third of its rows.** Because the pack samples at most 8 rows per game/type, the
   latest earlier round row is often 2-13 rounds old (75.7 % exact-one-round). That is not the delta the plan proposes.
   Restrict `H_round` to `round == current-1` (still abundant) or report/stratify by gap; align its definition with the
   engine's actual stored snapshot (section B).
3. **The gain rule has no capacity-matched null except Mperm.** M1/M2 double the first-layer input width, so they carry
   about 1.3M parameters against M0's ~0.79M. Mperm has the same count, but it subtracts an **unrelated game's whole
   observation** from the current one: its delta distribution and variance are not the true delta's, so `Mperm <= +0.002`
   is a weak control and can be satisfied simply because the wrong predecessor's delta is noisy/different. Use a
   row-permuted **computed delta** control (same delta marginal distribution, pairing broken) and/or a parameter-matched
   M0 (wider first layer), and state whether the `+0.002` bar applies to R2, AUC, or both (line 208 says R2; line 216 says
   "gain").

The split-by-game and train-only scaling are sound; the game-clustered bootstrap is the right unit; no label leakage is
created by an earlier state of the same game (split by game keeps both seats of a game on one side). The 1-2 h runtime is
plausible on the GPU, but **`ml/history_probe.py` does not exist yet** and its implementation time is not in the 3.5-4 h
today budget or the Stage 2 cost table. Add it (or reuse `train_value` plumbing) explicitly.

The plan's own caveats are honest: `cycle8` sampling is sparse, R2/AUC is not play strength (L172/L668), and a NO-GO
falsifies only the compact delta block. Keep those caveats, but fix the arm to the thing being built.

---

## B. Java encoder: correct architecture, with a wrong hook description, a hash trap, and an arithmetic trap

**Layout/hash.** `ObservationLayout` sets `VERSION` from `ares.obs.layout` (line 23), `ACHIEVEMENTS` only for `2026-12a`
(line 34) and `BUILDER` for `2026-12`/`2026-12a` (line 37). Adding `2026-13a` must extend both and add `HISTORY`.
**Critically, `ObservationBuilder.LAYOUT` (lines 207-212) only appends the BUILDER/ACHIEVEMENTS suffixes:** if
`2026-13a` merely enables both old booleans without adding its own `; layout 2026-13a: ...` suffix, `LAYOUT` is
byte-identical to `2026-12a` and the pack `observationHash` stays `bb5a02d3f816b7bb` even though the width becomes 1322
(the schema hashes change because they include `obsSize`, but the layout hash does not). Add a distinct history suffix and
a golden test that `2026-12a`'s string/hash is unchanged and `2026-13a`'s hash is new.

`ObservationBuilder.size()` is a hardcoded sum (lines 291-295), `names()` builds the list with the achievement block last
(lines 343-434), `build()` writes sequentially and checks `pos == observation.length` (lines 469-695), and `scales()`
fills trailing columns with 1.0 (lines 330-340). Add the 40 columns consistently in all four places and add the mask entry
for `2026-13a` (otherwise `loadMask` throws at startup, lines 224-252).

**`buildPublic` trap.** Lines 696-712 compute

```java
int privateEnd = observation.length - (ObservationLayout.ACHIEVEMENTS ? ACHIEVEMENT_SIZE : 0);
for (int i = privateEnd - PLAN_SIZE - HAND_SUMMARY_SIZE; i < privateEnd; i++) observation[i] = 0f;
```

That assumes the achievement block ends at `observation.length`. If the 40 history columns are appended after the existing
1282 (after achievements), `privateEnd` is 40 columns too late: the hand summary/plan are **not** zeroed and part of the
history is zeroed instead. This is a real leak/no-op trap. Change the private-end arithmetic to subtract
`HISTORY_SIZE` as well (or address the private blocks by explicit offsets), and add a test that `buildPublic` zeros the
hand summary/plan and still writes both seats' history columns.

**Round-transition hook.** `performStateTransferFromPhase` (StateTransitionService lines 190-280) is called at **every**
phase transfer (`fromState` 2-6 from the phase states, and from `PickPhaseState.updateState` line 34 with 0), and
`OnePlySearch.applyPhaseChoice` calls it with 0 for the phase-pick afterstate (lines 3370-3392). The next round is entered
only in the final `else` branch that sets `StateType.PICK_PHASE` (line 277). Hook the snapshot update **exactly there**
(or in a new method called there), not at the entry of `performStateTransferFromPhase`; otherwise the snapshot is reset
on every phase selection and on every search afterstate. `PickPhaseProcessor` sets `previousChosenPhase`/`chosenPhase`
when each player picks (lines 24-52), not at the round boundary.

**Snapshot semantics are under-specified.** The plan gives three different quantities: "current state minus the same
quantities at the start of the previous round" (line 49-50), `H_round` = latest earlier row with `round < current`
(line 193-194), and "current observation values minus stored snapshot" with `previous = currentRound,
currentRound = current` (lines 236-241). The last is not a definition of which array is subtracted; and "first round both
= initial state so deltas are 0" is false if deltas are `current - initial` during round 1's actions (they become
non-zero as soon as the player builds). Write one explicit equation and state when a snapshot is taken (start of current
round vs start of previous round), what round 1 emits (special-case zero), and make the pilot extract the same equation.
Test round 1 zeros, a known signed change after one round, and equality of `MarsGame` copy / rollout snapshots.

**Copies/determinization/playouts.** `MarsGame(MarsGame copy)` copies players with `new Player(...)` (lines 115-134), and
`Player(Player copy)` copies fields one by one (lines 97-163). A snapshot field must be deep-cloned (arrays copied, not
shared) in `Player`'s copy constructor; then search copies, rollouts and determinization inherit and mutate their own
state. `ObservationBuilder.build` must remain side-effect-free. Given the exact round-wrap hook, the search's simulated
round wraps update the copy correctly; add a test that two copies one action apart diverge only in their own snapshots and
that a rollout wrapping a round does not mutate the parent. Also check any game persistence/caching path if snapshots are
expected in live games.

**The 20 fields are not all existing observation columns, and some are not what their names suggest.** Checked against
`D:/ares/tmp/names_2026-12a.json` and `PlayerIncomesFeature`:

| proposed field | what exists / what it means |
|---|---|
| `mc` (87), `plants` (88), `heat` (89), `steel/titanium/plants/heat/card_income` (82-86), `forests` (80), `played_cards_count` (90), `blue_cards_count` (91), `green_cards_count` (92), `hand_cards_count` (93) | present in the legacy V2 block; `PlayerIncomesFeature` writes them (lines 54-73); `hand_cards_count` here is `player.getHand().size()`, a public count, not the private hand-identity bits; V2 columns are normalized by `AiConstants.NORMALIZATION_VECTOR` |
| `mc_income` (81) | **is `player.getMcIncome() + player.getTerraformingRating()`** (`PlayerIncomesFeature:59`): TR is already folded in |
| `win_points` (79) | legacy meaning is `countWinPointsWithoutResources(player, game) - player.getForests()` (`PlayerIncomesFeature:56`), not the source-blind total; total points live in `score:my_winning_points` / `score:opponent_winning_points` (names 727-728; `ObservationBuilder:525-527`) |
| `terraforming_rating`, `tr` | **absent** from the 20-field observation names (`tr` appears only inside `cards:*_max_double_payment_tr/10`); if a separate TR delta is wanted, it must be a new scaled field from `Player.getTerraformingRating()`, not "same scale as an existing column" |
| `tags_space`, `tags_earth`, `tags_science`, `tags_building` | **absent as those names**; the existing public columns are `tags:my_space/5`, `tags:op_space/5`, ... (names 1048-1069; `ObservationBuilder:591-618`) |

All of the proposed underlying quantities are public (the V2 table block and tags/score blocks are not zeroed by
`buildPublic`; the private hand summary/plan are separate). But "current observation-unit values minus stored snapshot
values (same scale as the existing columns)" has no defined meaning for the five absent/new fields, and `mc_income`
already contains TR. Publish the exact name map, index/scales, whether `win_points` is the legacy V2 field or the score
block, and how TR and /5 tags are computed for both seats in `buildPublic`. New-player/default initialization must be
specified alongside the first-round rule.

**Model hash loading.** `MlpValueModel` already throws on `obsSize` mismatch (lines 59-64); it stores `observationHash`
(line 54) but never compares it to the encoder. The line the plan is thinking of is not a value-vs-encoder warning:
`OnePlySearch.warnOnHashMismatch` (lines 926-949) only prints when loaded critics disagree **with each other**, and
`comparable.same_rows_auc` warns when a phase/mulligan brick's hash differs from the pack (lines 236-244). Adding a hard
hash-vs-encoder check is still sensible (centralise the expected hash; `SelfPlayMain` currently computes it ad hoc in
`--mode layouthash`, lines 97-120), but state the actual today behaviour.

---

## C. Padding/port machinery: several missing pieces, and two claims are not true of current code

**`pad_model.py` exists and pads correctly, but the planned commands are incomplete.** `pad()` interleaves zeros into
`mean/std` and every `W_obs` row (lines 39-79); `main()` has `--expected` and `--extra` both defaulting to 0 (lines
103-104), with `extra = args.extra or max(0, args.expected - obs)` (lines 119 and 145). The Stage 8.3 instruction "Pad ...
with `--schemas C:/ares/spl/hist_schema`" omits `--expected 1322` (or `--extra 40`), so every single-model call exits
"nothing to pad"; `--schemas` is used only for the policy branch. Fix every pad command.

**Policy `modelHash` is a blocking omission.** zero_world's policy `model.json` carries both `schemaHash` and `modelHash`.
`DecisionFile.Schema.modelHash()` hashes `type|obsSize|candidateFeatures|observationLayout` (lines 70-81), and
`NeuralPolicy.checkSchema()` checks `modelHash` **first** and returns, ignoring `schemaHash` when present (lines 89-105).
`pad_model` currently sets only `schemaHash` (line 78; policy no-change branch line 157) and never updates `modelHash`.
A padded policy would keep the old 1282 `modelHash` and fail at load. Worse, the chunk schema written by
`DecisionFile.Schema.toJson()` contains `hash` but **not** `modelHash` (lines 83-87), so `current_schemas()` over a chunk
directory cannot supply it (lines 82-97). Use `SelfPlayMain --mode schemas` (it writes `hash`, `modelHash`, `obsSize`,
`maxCandidates`, `candidateFeatures` for every `DecisionType`; `NeuralPolicy.schemaDetails()` lines 194-206) or extend the
schema source; pad and stamp both hashes. A 20-game `--zero` chunk is also not guaranteed to contain all 14 policy heads
(SELL_CARDS, UNMI_RT are rare), so either use the schema dump or fail loudly if any required head is missing.

**The port check is narrower than the plan assumes.** `comparable._declared_port` (lines 131-157) tests
`remapped[:len(source)] == source` and trailing zeros only — not the interleaved `W_obs` padding — so the plan is right
that it must become a structural padding check (mean old==source/mean pad==0, std old==source/std pad==1, every old row
prefix and zero suffix, other tensors exact). But it is currently called only for **value** members (`is_port_member`,
lines 160-171, used in `comparable.check` value section). `brick_gate.gate()` handles phase/mulligan declared ports by
**fingerprint byte-equality** (lines 217-233), not `_declared_port`; padded phase and mulligan are not byte-equal and will
fail. `comparable.check`'s phase/mulligan sections (lines 455-515) also expect `train_metrics` and do not consult the port
declaration. Extend the port declaration/validation to phase, mulligan and the policy's schema/model hashes; supply
consistent `padded_from` metrics/provenance (or skip quality rows as a declared port, as the gate intends). Otherwise
"gate both with a port declaration" cannot pass.

**The new layout has no gate pack or yardstick registered.** Both `league_run.GATE_PACK_BY_WIDTH` (lines 56-59) and
`brick_gate.COMMON_PACK_BY_WIDTH` (lines 34-39) contain 1256/1260/1282 only. For a 1322 candidate they fall back to
`fresh20k` (1256); the gate reads shifted columns or refuses. Creating `hist_net1k` is necessary but not sufficient:
register `1322: "C:/ares/pack/hist_net1k"` in both maps. `comparable.CHAMPION_BY_WIDTH` (lines 29-31) also lacks 1322;
`league_run` passes the opponent bundle as the reference (`reference = BUNDLE_MEMBERS[b]`, lines 295-305), so
`zw_hist_on:zw_hist_off` can compare two 1322 bundles, but a standalone `comparable.py` gate with the pinned champion
fails "no yardstick on this layout" unless `--champion` is a 1322 port or the map is extended.

**The league commands cannot be run as written.** `BUNDLE_MEMBERS` only contains `champion`, `champ1202`, `it1`, `line`
(league_run lines 39-46); names such as `zero_world`, `zw_donor_phase`, `zw_hist_on`, `zw_hist_off`, `zw_pad` are unknown
unless `--members name=C:/ares/bundles/...` is passed (parser lines 488-491). Every `league_run --axis bundle --pairs ...`
command in Stages 1, 1b and 3 lacks `--members` and exits `unknown bundle member`. Also `league_run.main` has no
`--design`, `--port-of` or `--extra` argument and calls `run_cell(..., seed=args.seed)` without passing `design`
(lines 469-497); the `design`/`port_of` path in `run_cell`/`gate_member` (lines 250, 265, 299) is therefore unreachable
from the CLI. The plan must either add a CLI path for the design/port declaration (and pass it to `run_cell`) or use a
runner that invokes `run_cell(design=...)`; do not plan to rely on `--gate-off` here.

**`zw_pad:zw_pad` is not an equivalence test.** A self-pair reads ~50 % by construction and cannot show that padded play
matches `zero_world`; moreover one JVM has one global encoder and loaders refuse an `obsSize` mismatch
(`MlpValueModel:59-64`, `MlpPhaseModel:75-81`), so `zw_pad` (1322) cannot be celled directly against `zero_world` (1282).
Use a function test (padded model vs original model logits on the same old 1282 observations, including arbitrary nonzero
history columns, tolerance 1e-6) in Python/Java plus a smoke game to show the bundle runs. `make_bundle --flags-from`
correctly repoints model paths (lines 116-128), so the zw_pad RUN flags are otherwise fine.

**`--zero-suffix` is new and feasible, but needs the right gate accounting.** No such flag exists today; `--drop-prefix`
exists (train_value lines 1035-1038, 86-104, 1350-1359) and `--init-from` loads source mean/std/weights (lines 316-338),
so zeroing the suffix before train/val while warm-starting from a padded model whose suffix has `mean=0, std=1, W=0`
leaves the suffix weights at exactly zero/0/1 (zero gradient and zero weight decay on zero weights). That part is sound.
But `--drop-prefix history:delta_` would make `dropped_columns` = 268 + 40 = 308 and trip `comparable.check`'s mask row
(`found["dropped"] == 268`, lines 353-354), and it applies `mask_features` and the invariance gate (`masked_gain <=
1e-6`, lines 1350-1359). If the new `--zero-suffix` is used, implement the same explicit assertion (weights == 0, mean ==
0, std == 1, invariance to nonzero suffix input), keep `dropped_columns` at 268 and record the zero-suffix separately so
the gate knows the declared control; add the test. (`train_value --packed cycle8,world_ps0` **is** supported:
`load_packed` splits comma-separated packs at lines 780-784; no change needed there.)

**`gen_corpus --zero --zero-layout 2026-13a` is real; the schema path is fragile.** Both flags exist (`gen_corpus.py`
lines 366-371), `--zero` strips models/search/plan and forbids `--set ares.obs.layout` (lines 29-32, 51-59, 66-69), and a
stopped run finishes its open chunk (`SelfPlayRunner:241-242`). But 20 games may not contain all policy types; prefer
`SelfPlayMain --mode schemas`, or assert coverage. `ml/column_probe.py` is not a "chunk stats / all-zero stop" check: its
CLI requires a pack, names and `--add` columns and computes a predictive AUC probe (lines 136-140); implement a direct
chunk-column nonzero/variance print or new check for the 13a preflight. `ml/history_probe.py` and
`ml/tests/test_pad_port.py` do not exist yet; create them as planned.

---

## D. Stage 0 disk plan and owner question

**Disk facts confirmed, with two errors and one age trap.**

- `disk_audit.py` read-only today: `world_ps0` is indeed EXPERIMENT (age 1.4 d, "no frozen brick was trained on it"):
  `pack_owners` sees `v_world`/phase/policy metrics pointing at `C:/ares/pack/world_c8` (the deleted merge), not at
  `world_ps0`; `referenced_packs` has no `world_ps0`. The plan is right that `--apply --delete-packs` would delete it
  today; adding it to `PINNED` (lines 55-67) with a test in `ml/tests/test_disk_audit_roots.py` (the file exists and
  currently tests root resolution/deletion only) is required before any deletion.
- **`world_ps0` is 18 000 games** (`cycle8` 36 000 + `world_ps0` 18 000 = **54 000**, not the plan's 44 000; its
  manifest has 1 422 675 rows, 1282 width, same hash). Fix line 120 and the provenance description: `v_world`'s
  `train_metrics.data` is the deleted merge `world_c8` whose surviving components are `world_ps0` + `cycle8`.
- The five deletable closed experiments match the audit after protecting `world_ps0`: `vol60` 23.0, `econ18` 8.8,
  `world4` 7.2, `world3` 7.1, `world2` 7.1 = **53.2 GiB**. The retention rule (L756) says keep only packs of the current
  best trio/seed; `vol60` is `zero_world2` vs `cycle8` and is not a current-brick pack, so deleting it is right. Keep
  `cycle8`, `world_ps0`, `seed_zero` and rulers; no D: writes/deletes.
- **The deletion command will not free 53.2 GiB as written.** `disk_audit.py` defaults `--min-age-days 1.0` (lines
  219-224) and only deletes packs with `age >= min_age_days` (lines 316-320). Today `vol60` 0.5 d, `econ18` 0.3 d,
  `world4` 0.8 d and `world3` 0.9 d are younger than a day; only `world2` 1.1 d qualifies. Either wait until they age
  past one day or explicitly pass `--min-age-days` with `--i-know-it-is-fresh` after this sign-off/owner confirmation
  (the cooling-off exists for a reason; L558), and record what was actually deleted. The plan's free-space estimate
  assumes all 53.2 GiB are freed.
- `closed_branches.json` is the right mechanism. Verified owners: `world4_c8` (20.2 GiB) has only owner `zero_world4`
  (closed by L758); `econ18_c8` (21.9 GiB) has owners `zero_econ`, `zero_econ_s0` (closed by L764/L766). Adding those
  bundle names makes them CLOSED and deletable by the same pass; they are not needed for the history day, so optional
  and subject to the same age guard. They are not in `closed_branches.json` today.
- **Existing provenance gap:** L756 already deleted `cycle7`, while `zero_world`'s trio still contains `v_c7` whose
  `train_metrics.data` is `C:/ares/pack/cycle7`. The current trio is therefore not fully reconstructable on disk even
  after protecting `world_ps0`; record that fact rather than presenting the trio as fully preserved.

**Owner question.** The plan's question is not wrong in intent but uses the wrong rule's name: champion-as-generator is
still self-play (a past self, not an external opponent); what it breaks is the zero lineage's **separate-basin rule**
("old and new champion meet ONLY at the very late optimized stage", `PLAN_ZERO.md`/`NOW.md`; the plan itself says
"breaks the separate-basin premise" at line 102). Ask explicitly whether the separate-basin rule may be relaxed for one
seat-filtered brick, while stating the external-opponent self-play-only rule is unchanged and no champion brick ships.
Keep "no work on (A)/(B) until an explicit answer" and record the reply next to the plan. **Drop option (B)** or mark it
not-proposed: L718 records the owner's explicit instruction that his own games are not re-proposed without a new
instruction, yet the plan includes them in the owner question (line 103-104). If (A) is later approved, the signed design
must specify which champion config (`2026-12-12_ach1282` vs `champion_nosell_l5`), which side's rows, seat filter,
sell-flag world and brick before generation.

---

## E. Stage 1 phase confirmation: sound idea, wrong SE, missing runner wiring

- The confirm cell is right in principle: the phase donor is the only positive lead (L768: 51.68 % [50.58, 52.77] over
  8 000), below the 52.0 bar by 0.32; 4 000 games/direction swap yields 8 000 new pooled, 16 000 combined with prior
  seeds 23103/23113 (verified prior `members` files show seed 23103 for the phase donor; L768 gives 23113 for the
  repeat). Cost 1-1.5 h is plausible at the measured 21-23 min per 2 000-game direction.
- **The SE is wrong.** At 16 000 independent games `sqrt(0.25/16000) = 0.00395`, i.e. **0.40 percentage points**, not
  0.62. (The observed 8 000 CI [50.58, 52.77] has half-width 1.10, SE ~0.56.) At 16k, the 95 % low is about point −
  0.77; therefore "combined >= 51.5 and CI low > 50" is effectively just **point >= 51.5**, and "CI low <= 50" is
  subsumed by "point < 51.0". Keep the pre-registered rule if you like it, but state that the CI condition is redundant
  at this n and quote the correct SE. Pool by W/L/D counts across independent seeds (games independent; report each
  seed's direction gap; swap guard already refuses >5-point direction gaps).
- **The command is not runnable as printed** because it lacks `--members zw_donor_phase=C:/ares/bundles/zw_donor_phase,
  zero_world=C:/ares/bundles/zero_world` (see C). The `[CONFIG]` check is also written wrong: with
  `--pairs zw_donor_phase:zero_world --swap`, the forward cell has `ares.agent.valueModel.phase =
  C:/ares/bundles/champion_nosell_l5/models/phase` and `.phase2 = C:/ares/bundles/zero_world/models/phase`; the reverse
  cell flips them. `models`/`models2` are `/models/policy` paths, not bundle roots, and `models2`/`valueModel2` are the
  B side (zero_world), not `zw_donor_phase`. Check the per-direction `members-*.json` files (or the `[CONFIG]` line
  with the expected side for that direction), not one fixed `.phase2` assertion.
- **Stage 1b timing/output conflict.** The conditional fresh phase probe is ~2 h (3 trainings of 21 s + 3 × 4k swap
  cells ≈ 2.25 h at 45 min each), not included in the "Today ~3.5-4 h" total (which lists only Stage 0 + Stage 1 cell +
  Stage 2). The `--out C:/ares/runs/coplan8/phase_s2` command is repeated for seeds 2,3,4 without a distinct `--out`
  per seed (the second run would share/overwrite the first); use `phase_s2`, `phase_s3`, `phase_s4`. The Stage 1b cell
  commands also lack `--members` and flip opposite the `--gate-off` sentence "gate with comparable.py/league gate"; if
  the candidate passes the gate, do not hide it under `--gate-off`, and if it fails, record the failure rather than
  calling it a cell. **Ordering:** Stage 1 cell before Stage 2 is fine (cheap lead first), but if Stage 1 confirms,
  Stage 1b's 2 h of cells plus Stage 2's 1-2 h cannot both fit today's 3.5-4 h sequential budget with the one-cell rule.
  Run Stage 2 (offline pilot, no cell) before Stage 1b or defer Stage 1b to the next day; state the choice.

---

## F. Stop rules, RULE ZERO, and the day's no-silent-no-op table

The stop rules and RULE ZERO hand-over are adequate in kind: Stage 2 NO-GO -> owner data-source if approved, else ruler
(sequential stopping/paired design); Stage 2 GO + cell NULL -> close compact block but keep tooling as infrastructure;
cell PASS -> full history cycle; phase lead confirmed only if fresh probe passes k=3; no push to main, no served-player
edits, no bundle/model deletion, no cell overlap. The "what does not get done" list is honest. Add the missing loud checks
in section C (port/width/CLI/pad modelHash/schema completeness/zero-suffix invariance/column stats/del disk age) and
state that a pilot GO licenses only the exact pilot features, not a recurrent encoder; the plan already says a NO-GO
falsifies only the compact block.

---

## The one number

**1 014 vs 40** — the pilot's M1/M2 would add a delta of all **1 014** kept observation columns (including private hand
summary, plan bits and round context), while Stage 3 would build **40** public history columns. A GO on the former does
not license the latter; make the pilot test the actual 40-column block (and note the 16k SE is **0.40**, not 0.62).

---

## What I sign, and what I refuse

**SIGNED:**

- the decision to treat this as an architecture/representation constraint change, with a zero-generation offline pilot
  and a pre-registered kill;
- the Stage 0 disk diagnosis (world_ps0 mislabel, the five closed experiments, protecting cycle8/world_ps0/seed_zero/
  rulers), the `closed_branches` mechanism as optional and owner/ledger-gated, and the owner-question-first rule;
- the Stage 1 phase-donor confirmation as the first cell (with the corrected SE, members and config checks);
- the Stage 3 direction: padded zero-world port as exact control, one-brick on/off cell, bar 52.0/CI-low>50, null <51.5,
  and the Stage 4 hand-over;
- the honest caveats that the pilot is a sanity read and AUC/R2 is not play strength, and that the full architecture
  cycle is only paid after GO.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (11):**

1. **Stage 2 must test the exact 40-column public history block** (or require the GO on that arm; keep 1014 as a
   diagnostic only). Restrict `H_round` to exact consecutive-round predecessors (or stratify/report the 24.3 % multi-gap
   rows); add a distribution-preserving delta-permutation control or parameter-matched M0, and state the metric for the
   +0.002 control; cost the new `ml/history_probe.py`.
2. **Java layout:** add `HISTORY` to `ObservationLayout`, extend `BUILDER`/`ACHIEVEMENTS`, append a **distinct 2026-13a
   suffix to `ObservationBuilder.LAYOUT`** (golden test old hash unchanged/new hash new), update `size()/names()/build()/
   scales()` and the `v3_mask.json` entry, and **fix `buildPublic`'s `privateEnd` arithmetic for the appended 40
   columns** (and test no private hand-summary/plan leak while history is written for both seats).
3. **Snapshot hook/semantics:** update the stored snapshot only at the real round-wrap transition into
   `StateType.PICK_PHASE` (`StateTransitionService:277`), not at every `performStateTransferFromPhase` call (also used by
   `PickPhaseState:34` and `OnePlySearch:3391`). Define one exact formula/timing (round 1 zero by explicit rule), deep-copy
   the arrays in `Player`/`MarsGame` copy constructors, and test copy/rollout/determinization plus a round-boundary action.
4. **Field map:** replace the five absent/misnamed fields with the real columns/units (`tags:my_*/5` & `tags:op_*/5`;
   score block or explicitly legacy `win_points`; `mc_income` already includes TR; define a separate scaled TR field if
   wanted), document all 20 outputs and initial-state handling, and keep all history fields public.
5. **Padding/schemas:** add `--expected 1322` (or `--extra 40`) to every pad command; stamp `observationHash` for value
   bricks and **both `schemaHash` and `modelHash`** for policy bricks; use `SelfPlayMain --mode schemas` JSON (or
   equivalent) because chunk schemas lack `modelHash` and a 20-game launch may miss rare heads; assert all required policy
   heads are present; write `padded_from` metrics and fresh/removed reference; add `ml/tests/test_pad_port.py`.
6. **Port/gate/runner wiring:** extend `comparable._declared_port`/`is_port_member` to the interleaved padding transform
   **and to phase/mulligan** (replace `brick_gate`'s phase/mulligan fingerprint-only port path) and policy hash checks;
   register `1322: C:/ares/pack/hist_net1k` in `league_run.GATE_PACK_BY_WIDTH` and `brick_gate.COMMON_PACK_BY_WIDTH` (and
   provide a 1322 yardstick for standalone `comparable`); add `--members name=path` to **every** league command and expose
   a CLI path for `design`/`port_of` in `league_run.main` (currently unreachable) rather than relying on gate-off; declare
   lineage cycle 9 (laps=9) for the one-brick history bundle, not a hopeful 10 without a policy lap.
7. **`--zero-suffix`:** implement it as a declared control with explicit zero-input training plus exported-weight/mean/std
   and invariance assertions; keep `dropped_columns` at 268 and record the zero suffix separately so the gate mask row is
   not tripped (or use a declared mask waiver); test that suffix values cannot change predictions.
8. **Disk command/claims:** add `world_ps0` to `PINNED` with its test before any deletion; fix 44 000 -> **54 000** games;
   fix the deletion command for `--min-age-days 1.0` (only world2 qualifies today) or explicitly override the cooling-off
   with `--i-know-it-is-fresh` after sign-off; note the already-deleted `cycle7` provenance gap for `v_c7`; keep
   `closed_branches` additions optional and ledger-gated with the same age check.
9. **Stage 1:** correct SE 0.62 -> **0.40** and state the CI condition is redundant at 16k; add `--members`; replace the
   fixed `.phase2`/`models2` assertion with a per-direction check (forward: `.phase` = champion donor, `.phase2` =
   zero_world; reverse flips; model paths are `/models/policy`, not bundle roots); give the three Stage 1b seeds distinct
   `--out` dirs; resolve the gate-off contradiction and the 2 h Stage 1b vs today's 3.5-4 h/ordering conflict.
10. **Owner question:** reword from "self-play-only data rule" to the zero lineage's **separate-basin rule** (champion as
    past-self generator is still self-play; external-opponent rule unchanged); state no champion brick ships; keep no work
    until explicit answer and record it; remove option (B) (owner's own games) per L718 unless the owner has given a new
    instruction; require the signed small design of option (A) before generation.
11. **Loud checks / exact commands:** replace the `column_probe.py` "chunk stats" claim with a real all-zero/variance
    check; give the exact `hist_net1k` command and register it; do not use `zw_pad:zw_pad` as an equivalence proof — use
    function-level padded-vs-original logits on old 1282 observations (and a separate smoke); keep the existing
    `train_value --packed` comma-list (verified supported) and the `gen_corpus --zero --zero-layout` flags as written.
