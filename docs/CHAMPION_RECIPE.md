# The champion's recipe, decomposed - and what to apply to the zero lineage

The owner's instruction (13/12): *"take apart the previous champion's recipe piece by piece, optimise it, and apply it to
the current player."* This is the decomposition from the artefacts (no prose from memory), the diff against the zero
lineage's recipe, and the optimisations with their evidence.

## 1. The champion is a five-link chain, and the 1282 bundle is a PORT of it

`2026-12-12_ach1282/RUN.json`: `base = 2026-12-10_j117_remap` (the served 2026-12-09 champion ported to 1260, then
zero-padded to 1282); `changed = value_1 fine-tuned on the 22 achievement columns, every other weight and the mean/std
bit-identical`. Its policy chain (`MODEL_INFO.prev`): `2026-12-12_ach1282 -> 2026-12-07_policyit5_s2 -> 2026-12-07_phaseworld4
-> 1120_clean5000 -> 1118-2332_17`. **The bricks that actually play are `phaseworld4`'s** (the value trio, phase and
mulligan are carried from it).

## 2. The bricks, from their own `train_metrics.json`

| brick | corpus (games) | R2 | AUC | epochs | lr | scale | drop | target |
|---|---|---|---|---|---|---|---|---|
| value_1 | `planmix` (39 999) | 0.5483 | 0.9223 | 4 | 1e-3 | max99 | 268 | margin |
| value_2 | `it2` (20 000) | 0.6155 | 0.9340 | 4 | 1e-3 | max99 | 268 | margin |
| value_3 | `nocode/rot8+rot9` (19 999) | 0.5853 | 0.9340 | 4 | 1e-3 | max99 | 268 | margin |
| phase | `phaseworld4mix` (31 999) | 0.5687 | 0.9102 | 4 | 1e-3 | max99 | 268 | margin |
| mulligan | `it3` (19 999) | **-0.2144** | 0.5788 | 4 | 1e-3 | max99 | 0 | margin |

The value trio is **three DIFFERENT worlds** (a 40k mix, a 20k corpus, a 10-rotation set) - a decorrelated ensemble, the
shape L656/L684 measured (three copies read 43.4 %, three nets 50.0 %). The phase brick is trained on a **mix** (32k), not
on the newest corpus. The mulligan is **noise on the champion's own data too** (R2 negative, AUC 0.58).

## 3. The recipe's parameters are ALREADY in our tooling

`train_value.py`'s defaults are the champion's: `epochs 4`, `batch 4096`, `weight_decay 1e-3`, `hidden 512,256`,
`scale max99`, `lr 1e-3`, `--drop-prefix cards:in_my_hand_` (268), `--target margin`. The zero lineage has used them
verbatim (cycle 1: R2 0.6694/0.6708/0.6576; cycle 2: 0.6694/0.6388/0.6559; cycle 3: 0.6318). **The parameters are not the
difference; the DATA SHAPE is.**

## 4. The four differences that matter, and the optimisation of each

### 4.1 The trio's decorrelation - OUR BIGGEST STRUCTURAL DIFFERENCE

The champion's members are trained on three different worlds; ours are **nested** (seed 20k, then seed+c2 38k, then
seed+c2+c3 56k): every member contains the previous one, so the ensemble's members see the same games. The optimisation:
**train the three members on three different cycles' corpora** - {c2 18k, c3 17.9k, c4 18k} or {c2, the 56k merge, c4}
(the merge is a different world from c2/c4, so two of three are decorrelated). The gate's per-slot volume bar (0.9 x 20 000
= 18 000) is met by c2 (18 000) and c4 (18 000) and by the merge (55.9k); c3 alone (17 941) misses it by 59 games - a fact
to declare or to cover with the merge.

### 4.2 The phase brick on a MIX, not the newest corpus

The champion's phase brick (AUC 0.9102) trains on `phaseworld4mix` (32k); ours trains on the newest corpus alone (c3,
17.9k, AUC 0.8474 in the economy world). The optimisation: **train the phase on the cumulative mix** (74k after cycle 4),
as the champion does. The economy world's label variance is 2x the earlier worlds (0.77 against 0.34) - more rows help.

### 4.3 The junkGate's threshold is in the CHAMPION's V units

`search.junkMargin=117` came with the flags. MEASURED (13/12, on 5 000 BUILD_CARD rows of the economy corpus, both nets on
the same states): our V's prediction sd is **0.513**, the champion's **0.912** - a ratio of **0.56**, so the equivalent
threshold is **117 x 0.56 = 66 milli-logit**, and at 117 the gate is ~1.8x stricter for the new player (it suppresses
candidate actions the champion would take). The optimisation: **set `search.junkMargin=66`** in the bundle's RUN.json and
declare the derivation (the same states, the same forward pass, the sd ratio).

### 4.4 The mulligan: no action, but carry the champion's lesson

The champion's mulligan is noise (R2 -0.21, AUC 0.58) and the record's ceiling for the target is 0.554-0.558 (L496). Our
carried mulligan (AUC 0.5056, 0 dropped) is the same kind of brick. **Nothing to optimise**; the decision stays declared
as a null brick.

### 4.5 (Not a difference) The teacher's coverage

The champion's flags search 13 types; the record measured that the extra ten types are **neutral** and cost 2x per game
(L146: 48.7 % distilled all-type against the four-type policy; L147: every group within +-1.7). No change; the corpus is
already generated with the same coverage, and its 2x cost is the price of matching the deployed search.

## 5. The optimised recipe for the next links

1. **Trio**: three members on three DIFFERENT worlds (c2, the cumulative merge, c4) - the champion's shape, not the nested
   one. Volume: 18 000 / 55.9k+ / 18 000.
2. **Phase**: on the cumulative mix (the champion's `phaseworld4mix` shape), 4 epochs (the champion's, not our 6).
3. **Policy**: the newest corpus, `--prev` the previous cycle (the chain), 3 epochs (the champion's ce_metrics).
4. **junkMargin**: measured in the new V's units and declared (expected ~43, to be confirmed by the V's sd).
5. **Mulligan**: carried, declared null.
6. **Search config**: otherwise identical to the champion's (oneply, phasePlayout, pairs, determinize, 13 types).

## 6. What this changes for the current player

The cycle-3 player is 72 % against its own control and 49.4 % against the RANDOM anchor. The four optimisations above are
the champion's own answers to the same questions, applied to a basin that has no card economy yet: the decorrelated trio
(L684), the phase mix, the threshold in the right units, and the null mulligan. They are cheap (trainings, no new games
except the corpus already generating), and they are what "optimise the champion's recipe and apply it" means concretely.
