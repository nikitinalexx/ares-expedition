# Review 43 - 16/12, round 12: the co-planner's plan (`docs/COPLAN_round12.md`)

Adversarial critic (METHOD 27/28), round 12. Read in full: `docs/COPLAN_round12.md`; `docs/LEDGER.md` L195, L211, L309,
L761-781; my review 42; `docs/PLAN_ZERO.md`; `docs/NOW.md`; and the code/artefacts the plan cites (read-only):
`ObservationBuilder.java`, `CardFeatures.java`, `HandCardDecisions.java`, `BuildCardDecisions.java`,
`BlueActionDecisions.java`, `ml/history_probe.py`, `ml/sequence_probe.py`, `ml/weight_probe.py`,
`ml/action_token_probe.py`, `ml/train_value.py`, `ml/sequential.py`, `ml/ares_data.py`, `C:/ares/pack/cycle8`
manifest/labels/observations, `D:/ares/tmp/names_2026-12a.json`, the round-11 probe JSON/logs, and the `zero_world`/
`zero_cycle8` RUN files. No code, plan, ledger, cell, generation or training was started. C: has 187.7 GiB free;
`ml/set_probe.py` and `ml/tests/test_set_probe.py` do not exist yet (new, as planned); `ml/weight_probe.py`,
`ml/action_token_probe.py`, `ml/arch_probe.py` and `ml/sequence_probe.py` all exist.

**VERDICT: SIGNED WITH CHANGES.** The data verification is correct on every asserted column group, the parameter
arithmetic is exact (M0 651 265, M_hand 788 481, M_set 668 993, M0_cap h1=526 → 669 059, gap 66), the owner constraints
are respected, and the M_set/M_hand/M0_cap/M_perm design is a sensible first structured-card pilot. **But the loader
returns a 1282-wide matrix even when `drop_columns` is passed (the 268 hand columns are zeroed, not sliced), so reusing
`weight_probe.py`'s pattern would make M0 1282-wide with 791 045 buffers-included params instead of the 1014-wide
651 265 model the plan specifies; `train_value.fit_value` also selects the best validation epoch, contradicting the
plan's "final epoch, no validation-based selection"; and one full-pack set statistic is understated (max hand = 50, not
17-28).** Fix the changes below before implementing.

---

## A. Data claims verified (and the full-pack boundary)

Checked against `D:/ares/tmp/names_2026-12a.json` and `C:/ares/pack/cycle8`:

| claim | result |
|---|---|
| names length | 1282; hand prefix `cards:in_my_hand_` count **268**, indices **729..996**, contiguous, all suffixes unique (268 unique) |
| exact dropped columns | `train_value.dropped_columns(names, "cards:in_my_hand_")` = exactly 729..996 (268); kept = 1014 |
| blue columns | `cards:my_blue_` **83**, indices **1070..1152**, contiguous; `cards:opponent_blue_` **83**, indices **1153..1235**, contiguous; the two 83-name lists are the same 83 names |
| blue ⊆ hand | every blue suffix exists in the 268 hand suffixes (both my and opponent) |
| blue in masked snapshot | indices 1070..1235 are all in the 1014 kept columns (only 729..996 are dropped); raw blue identity bits and the `hand:` aggregate block (1236..1255) remain in M0 |
| remaining `cards:*` | **30** columns: 4 `cards:*_on_table_MatterGenerator/FilterFeeders`, 4 `cards:*_science_on_PhysicsComplex/FibrousCompositeMaterial/10`, 22 `cards:*_max_double_payment_*` — no other card identity set is omitted |
| both seats | `cycle8` labels have seats 0 and 3; `noSwap=true`, recipe `zero_cycle7` vs `zero_cycle6`, both self-play lineage players; rows are decision observations oriented to the acting seat (`cards:in_my_hand_` is that seat's hand only) |
| bit values | sampled 50 000 kept BUILD_CARD and 50 000 kept PERFORM_BLUE_ACTION rows: all hand/my-blue/opponent-blue bits are `{0, 1}`; no non-finite values |
| multiplicity check | in those 50 000-row samples the sum of hand identity bits equals `hand_cards_count` for every row (no duplicate card class in hand observed); the representation is binary presence, so duplicate copies of one card class would collapse to one token — state this explicitly as a semantic limit of the observation/set encoder |
| **full-pack sizes** | scanning all 2 825 738 rows of `cycle8`: **max hand set = 50**, max my-blue = 27, max opponent-blue = 27; empty hand = 18 718 rows (~0.66 % overall; BUILD_CARD sample 0.01 %, PERFORM_BLUE_ACTION ~2 %). The plan's sample maxima (hand 17-28, blue 23-25) understate the cap check; cap 64 is still safe (margin 14) but the script's full-pack stats/refusal must print **50/27/27**, not the sample numbers |

The plan's data section is otherwise correct: hand identity is private to the acting seat; M0 masks hand identity but keeps
blue identities and hand aggregates; M_hand (1282) is the raw-unmask control; the 268-card shared vocabulary and 83 blue
subset mapping are sound. One minor wording point: the `cards:my_on_table_*` and `cards:*_science_on_*` columns are
card-specific indicators/values (8 columns), not broad identity sets; counting them in the 30 non-set `cards:*` columns is
fine, just do not imply they are all aggregate quantities. The binary-presence/multiplicity limit should be stated in §1/§5:
the pilot's H/MB/OB sets are sets of card **classes present**, not multiplicities; in the observed pack hand counts equal
distinct class counts, so this is not a defect for cycle8, but a future deck with duplicate copies would lose multiplicity.

---

## B. Architecture, parameter counts, training semantics and feasibility

**Parameter arithmetic is exact** (confirmed against the plan):
- M0: 1014×512+512 + 512×256+256 + 256+1 = **651 265** (learned weights; standardization buffers excluded).
- M_hand: 1282×512+512 + 512×256+256 + 256+1 = **788 481**.
- M_set: snapshot branch 1014×512+512 + 512×256+256 = **651 008**; `nn.Embedding(268,64)` = **17 152**; 3 role queries ×64 =
  **192**; concat 256+384=640 → linear head 640+1 = **641**; total **668 993**.
- M0_cap: first hidden 526: 1014×526+526 + 526×256+256 + 256+1 = **669 059**, gap **66** vs M_set 668 993;
  `match_width` finds 526; the earlier L781 h1=546 was matched to M_act's 694 145-param target, so 526 here is correct.
- Note the deployed value models (`v_c8` etc) are saved 1282-wide with the 268 hand columns' weights masked to zero:
  `weight_probe.py` M0 logs `791045` params (788 481 learned + 2 028 mean/std buffers, at width 1282 with zeroed columns);
  the plan's M0 is the functionally equivalent 1014-column sliced model. Keep the parameter-count convention explicit
  (model.parameters() only, excluding std buffers) so M0/M_hand/M0_cap/M_set are comparable.

**Blocking implementation trap - 1014 must be a slice, not `drop_columns`:** `train_value.load_packed(..., drop_columns=drop)`
zeroes the dropped columns in place (`train_value.py` lines 735-738) but keeps the observation width **1282**
(`pool["obsSize"]` is 1282; `weight_probe.py` M0 therefore has 791 045 params, not 651 265). `action_token_probe.py` does the
right thing by loading full rows and slicing `full[:, kept]` for the masked snapshot. `set_probe.py` must do the same:
load full 1282 rows once, build `masked = full[:, kept]` (1014) for M0/M0_cap/M_set's snapshot branch, use `full` (1282)
for M_hand, and extract H/MB/OB sets from the full columns. Do not pass `drop_columns` and assume the input is 1014; assert
shapes and learned-parameter counts in the smoke/tests (M0 651 265; M_hand 788 481; M0_cap 669 059; M_set 668 993).

**`fit_value` selects the best validation epoch - the plan says final epoch.** The plan explicitly locks "final epoch
weights evaluated (no early stopping, no val-based model/epoch/hyperparameter selection)" (lines 136-139), but
`train_value.fit_value` stores the state at the epoch with lowest validation loss and returns that `best` state
(lines 446-450/452-455). If `set_probe.py` reuses `fit_value` unmodified, it silently performs validation-based epoch
selection per arm, contradicting the pre-registered rule and changing the M0 baseline. Implement an explicit final-epoch
training loop for all five arms (or add a validated `final_epoch=True` path to the trainer, with a unit test that the
returned state is the last epoch and no validation selection is used). Keep max99 scaling fit on training rows only,
target `clip(margin/20,-3,3)`, Adam lr 1e-3 wd 1e-3 batch 4096, 4 epochs, identical rows/split/order across arms; report
per-arm seeds (the plan's "all arms same seed 33001" vs "arm-specific seeds fixed in code" should be stated as a base
seed plus recorded deterministic arm offsets, or one seed with deterministic initialization; both are fine if recorded and
all arms share the same split/order).

**M_perm is an association/capacity control, not a card-order permutation.** Permuting the `(H, MB, OB)` set triple across
rows within each split separately preserves exact set sizes, masks, card marginals and joint triple; it tests whether the
row-specific association adds gain beyond capacity/marginals, and it is the right analogue of the prior probes'
M_perm. Permutation invariance itself is a separate property (mean/attention pooling is order-free by construction; the
unit test must permute random slots/masks and assert output difference < 1e-5, including padded and empty slots). Name
M_perm "cross-row set-triple association control" rather than "shuffled-card" to avoid confusion. Make the permutation
**cross-game** (or assert no row receives a set from the same game) so there is no residual same-game set/outcome
correlation; small but free to guarantee. Keep `M_perm`'s snapshot branch as M0/M_set's masked snapshot (the raw blue bits
inside the snapshot are part of the state) and permute sets only; this is what the plan says.

**GO criteria.** The M_set−M0 and M_set−M_hand thresholds (R2 ≥ +0.005/AUC ≥ +0.002 and +0.002/+0.002, clustered CI lows
>0, both game halves positive both metrics) are sound and stringent; M_set has fewer learned parameters than M_hand
(668 993 vs 788 481), so beating M_hand is a strong structural test. M_set−M0_cap requires only R2>0 and AUC>0 with CI low
>0 both; that is defensible for a capacity control, though adding both halves positive (as all other conjuncts have)
would be more consistent. M_perm−M0 ≤ +0.002 on both is fine. The primary endpoint is the held-out full pool; per-type/
round/seat/hand-size/top-card breakdowns are appropriately diagnostics only. A GO is a representation licence only, not a
play or Java-build licence; the plan states this correctly, and the "M_set contains M0's information" observation is right
(masked snapshot branch + set branch), so the comparison to M0 is an incremental-signal test while M_hand carries the
closed L309 raw-hand information as a control.

**Training feasibility and memory/time.** Full `cycle8` kept pool is 2 619 207 rows; weight_probe logs 6 arms on this
pool at 82-104 s each on the 3070 Ti (full 1282-width MLPs), so 5 arms at 4 epochs are GPU-plausible in ~15-45 min even
with set extraction/embedding overhead. The machine's stated **23 GiB free RAM** and 8 GiB VRAM make implementation
details critical: load observations once from packed memmap, extract sets in vectorized numpy chunks (no per-row Python
loop over 268+83+83 bits), store padded indices compactly (int16/uint8, masks), use dynamic per-batch padding capped at
64, and implement M_perm by row index mapping rather than duplicating all set arrays; never materialise a full float32
copy of 2.62M×1282 (~13.4 GiB). The full-pack max set sizes (H=50, MB/OB=27) fit cap 64. The 1-2 min GPU smoke must
measure peak host RAM/VRAM and time, and the 2-4 h budget is credible only with this design; state it explicitly and
record the smoke timing/watermark.

---

## C. Tests and loud checks

The planned checks cover names/width, prefix counts, blue subset, binary/finite bits, labels/keep, game overlap, row
counts, slot cap/padding, parameter match, M_perm differs, permutation invariance <1e-5, non-finite predictions and
no-overwrite output. Add these to prevent the traps above and the remaining silent failures:
- **column/range integrity:** assert the resolved hand indices are exactly 729..996, blue ranges exactly 1070..1152 and
  1153..1235, hand names unique, blue suffix sets equal between my/opponent and subset of hand names; print the 30
  remaining `cards:*` non-set columns; assert the 1014 kept/masked slice shape;
- **full-pack set stats:** scan all kept rows, print mean/max/min/empty for H/MB/OB and card coverage; fail if any set
  exceeds 64 (observed maxima 50/27/27), fail on non-binary/non-finite bits anywhere; report the binary-presence /
  multiplicity limitation;
- **empty sets and attention masks:** unit test that an all-masked/empty role yields exactly the zero pooled vector,
  finite outputs and no NaN softmax; test random slot permutation with padding/masks; test M_perm changes arrays and maps
  sets across games (not same-game rows);
- **training semantics:** test final-epoch state returned (not best-val-loss epoch), all arms same rows/split/order and
  scaling fit on train only, parameter counts exclude buffers and match 651 265 / 788 481 / 669 059 / 668 993; print exact
  counts; smoke must run all five arms and fail on non-finite predictions/time-box rather than silently dropping an arm;
- **memory/time smoke:** measure peak RAM/GPU/time on the subset; if the full run risks 23 GiB free RAM, the script must
  fail/time-box as VOID (implementation), not alter the locked design or bars;
- The existing planned checks (missing labels, NaN, wrong counts, overlap, identical perm, missing candidate/width
  failure, JSON overwrite refusal) are otherwise the right METHOD-4 set.

---

## D. Plan-level: owner constraints, ranking, costs, RULE ZERO, and record

- **Owner constraints respected.** `cycle8` is self-play only (`zero_cycle7` vs `zero_cycle6`, `sell=false`, both
  lineage players); no champion/NETWORK teacher, games or opponent corpus; no hand-written card properties/mechanics/
  tags/prices/decision rules (shared card embeddings are learned from outcomes; card identity index only); no Java/cell/
  generation/pack/layout change; no edits to `zero_world`, served player or `main`; no deletions; C: 187.7 GiB free, no D:
  writes (D: names file read only); no owner decision. Good.
- **Ranking/alternatives and Stage 4b.** The structured set-encoder is the named RULE ZERO hand-over from Review 42;
  Stage 4b names concrete next attempts with triggers (stateful online recurrence with new uncapped corpus ~4k games/50 GB
  raw deleted at pack; cheap direct blue second-action pair scorer; per-type critic with a pre-screen requirement). That
  satisfies RULE ZERO; a NO-GO closes only this encoder design on cycle8 (METHOD 12), a GO licenses only a separately
  signed Java model-format design. The 2-4 h timeline (1 h script/tests + smoke, 1.75 h full pilot, 0.5 h analysis) is
  plausible with the memory/streaming caveat above; record/time-box a VOID rather than a scientific NO-GO on pipeline
  failure. The plan's "no new pack/corpus, only <10 MB JSON/log" and disk statements are right.
- **Record accuracy / files.** `C:/ares/tmp/coplan11` logs and JSON exist and match the plan's L781 quotes; `ml/arch_probe.py`
  and `ml/sequence_probe.py` exist (the former is an old outcome/BCE architecture A/B, not a set/action probe);
  `ml/set_probe.py` is properly new. Plan line 53 `world2 -8.24 vs zero_world` is correct; L309/L195/L211 references are
  consistent with the ledger. Update line 58's sample max to the full-pack 50/27/27 (cap 64 safe), state the M0
  param-count convention, and keep L38/L63 as old-line priors (not a cycle8 measurement).
- **No-silent-no-op table additions:** add the 1014-slice shape assertion (not `drop_columns` zeroing), final-epoch/no
  validation selection test, full-pack max/cap and multiplicity report, empty-attention/mask test, cross-game M_perm
  assertion, and memory/time smoke note; all other new paths have adequate loud checks.

---

## The one number

**1 014** — the masked baseline is the **sliced** 1014-column matrix; `train_value.load_packed(drop_columns=...)` zeroes the
268 hand columns but keeps width 1282 (`weight_probe.py`'s M0 logged 791 045 params including buffers), whereas the plan's
M0 is 651 265 learned params at width 1014. The full pack's max hand set is **50**, not the sample's 17-28 (cap 64 is still
safe).

---

## What I sign, and what I refuse

**SIGNED:**

- the data verification (hand 268 contiguous 729..996; blue 83+83 at 1070..1152 / 1153..1235, identical suffix lists
  subset of the 268 hand vocabulary; blue bits present in masked 1014; 30 remaining `cards:*` non-set columns; both seats
  and acting-seat perspective; binary bits);
- the parameter arithmetic (M0 651 265; M_hand 788 481; M_set 668 993; M0_cap h1=526 -> 669 059 gap 66; snapshot branch
  651 008 + E 17 152 + queries 192 + head 641);
- the structured M_set architecture (shared 268-class embedding, role mean + masked attention pooling, empty=zero,
  snapshot branch retained, permutation invariant by construction) and the M0/M_hand/M0_cap/M_perm control structure;
- the pre-registered GO conjuncts, the "GO only licenses a Java design" rule, the owner-constraint compliance, Stage 4b
  concrete next candidates, and the 2-4 h zero-generation/zero-Java scope.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (7):**

1. **1014-slice trap:** load full 1282 rows and explicitly slice `kept` for M0/M0_cap/M_set's snapshot branch; use full
   1282 for M_hand and set extraction. Do not use `load_packed(drop_columns=...)`-zeroed width-1282 data as the 1014
   M0; assert shapes and learned-param counts (M0 651 265 / M_hand 788 481 / M0_cap 669 059 / M_set 668 993) in smoke and
   tests.
2. **Final-epoch semantics:** implement final-epoch evaluation for all five arms (or a validated final-epoch trainer
   option); `train_value.fit_value` currently returns the best-val-loss epoch (lines 446-455), contradicting the pre-
   registered "no early stopping/no val-based selection". Add a test that the returned state is the final epoch, keep
   max99 train-only, same rows/split/order across arms, and record seeds unambiguously.
3. **Full-pack data stats/multiplicity:** replace the sample maxima with full-pack checks: max hand **50**, my-blue **27**,
   opp-blue **27**, empty hand 18 718/2 825 738; cap 64 is safe; fail loudly if any set exceeds cap or any bit is not
   binary/finite. State the binary-presence semantics (duplicate card classes would collapse; sampled rows have
   hand count == distinct identity count).
4. **M_perm specification/naming:** it is a cross-row set-triple association/capacity control, not a within-set card-order
   shuffle; make the permutation cross-game (or assert no row receives a set from its own game) and keep it within each
   split separately; permutation invariance remains a unit test (<1e-5 with padding/masks/empty sets). Keep its snapshot
   branch as the masked snapshot and permute H/MB/OB together; assert arrays differ.
5. **Loud checks/tests:** add column-range/contiguity/blue-suffix-equality checks (not just counts), all-masked/empty
   attention finite-zero test, M0 width-1014 (not 1282-zeroed) test, final-epoch/no-val-selection test, cross-game perm
   test, full-pack stats/cap failure, parameter-count convention (buffers excluded), non-finite prediction refusal, and
   output overwrite refusal. Update the no-silent-no-op table with these.
6. **Memory/time feasibility:** state the vectorized/chunked set extraction, compact padded arrays, dynamic per-batch
   padding (cap 64), single memmap load, index-based M_perm (no duplicated padded matrices), and no full float32 copy of
   2.62M×1282 (~13.4 GiB) given 23 GiB free RAM; the 1-2 min smoke must report peak RAM/VRAM/time, and a resource failure
   is VOID/time-box, never a NO-GO. The 2-4 h estimate is credible only with this implementation.
7. **Minor consistency:** consider requiring both game halves positive for the M_set−M0_cap conjunct as for the other
   comparisons (or state why not); keep parameter-count convention explicit; update line 58 full stats and line 176
   naming; keep L38/L63 as old-line priors and the existing record corrections; no owner question is needed.
