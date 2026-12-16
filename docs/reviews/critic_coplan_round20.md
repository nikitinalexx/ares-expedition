# Review 51 - round 20: the co-planner's plan (`docs/COPLAN_round20.md`)

Adversarial critic (METHOD 27/28), round 20. Read in full: `docs/COPLAN_round20.md`; `docs/LEDGER.md` rows 761-792;
`docs/reviews/critic_coplan_round19.md`; `docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`; and read-only checks on
`ml/gen_corpus.py` (`--opponent-bundle`, `--set`, `corpus_identity`, `foreign_output`, `build_command`), `ml/stop_pilot_screen.py`,
`ml/train_phase.py` (`is_validation_game`), `ml/train_value.py` (CLI/metrics), `ml/ares_data.py`, `ml/corpus_audit.py`,
`ml/pack_and_prune.py`, `ml/pack_merge.py`, `ml/comparable.py`, `ml/brick_gate.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`;
Java `SelfPlayRunner.java` (swap/noSwap), `DecisionLogs.java` (`seatOf`, game-id reserve), `OnePlySearch.java`/`NeuralPolicy.java`
(`models2`, `valueModel2`, `.phase2`, `.mulligan2`); `C:/ares/bundles/zero_world/RUN.json` and all six model dirs,
`C:/ares/bundles/zero_cycle8/RUN.json` and models, `C:/ares/bundles/2026-12-12_ach1282/models`,
`C:/ares/bundles/champion_nosell_l5/{RUN.json,models}`, `C:/ares/pack/cycle8/manifest.json`, `C:/ares/pack/world_ps0/manifest.json`,
`C:/ares/tmp/cycle{4,5,6,7,8}_gen.log` and `world_ps0_gen.log`, `C:/ares/tmp/coplan19/pilot_filter.json`,
`C:/ares/tmp/league_champ_anchor4k_v2/*.json`, `D:/ares/tmp/names_2026-12a.json`, target-path absence, C: free, and the
`ml/tests/` files. No code, plan, ledger, cell, generation or training was written or started; this file is the only write.

**VERDICT: SIGNED WITH CHANGES.** This is new self-play corpus data (18 000 new games; not a same-data single-brick tweak),
the generator-only path is real and correct (`--opponent-bundle` + `--set ares.selfplay.noSwap=true`; seats verified {0,3};
recipe records exactly what the plan claims), and every command/path/bundle/gate/cell/anchor in the plan is feasible. **But the
plan misstates its own precedent and overstates its novelty in a way that must be corrected before implementation**: the zero
lineage's "own-play ladder" cycles 2 and 4-8 were themselves league corpora generated with `--opponent-bundle` against a frozen
previous self (verified), the nearest precedent (the cycle8 corpus, `zero_cycle7` vs `zero_cycle6`) paid **+1.4** (below the 3.0
bar, L747), **not +3.35** as the plan says twice; +3.35 was the cycle7 link/corpus `zero_cycle6` vs `zero_cycle5` (L746). So this
is one more partial link of the recipe the record declared **exhausted** (L747), not "an opponent distribution the mirror never
contains". The prior is **low**, not low-moderate. With the record corrected and the pilot/script spec fixed (floors, exact
denominators/VOID-vs-REJECT mapping, honest framing), the plan is an honestly-labelled low-prior data-freshness pilot and is
implementable. Exact changes are in §E.

---

## A. Scientific judgment: new information, mechanism, prior, consumer, recycling

1. **New information is real in the narrow sense, but the framing is wrong about the lineage.**
   - The corpus creates 18 000 new self-play trajectories/rows/outcomes from `zero_world` (AGENT) against frozen
     `zero_cycle8` (AGENT_V2 via `--opponent-bundle`), with `noSwap=true` pinning AGENT to seat 0 and AGENT_V2(league) to seat 3.
     It is genuinely new data on disk, within the owner's self-play-only/no-teacher constraints, and is not a same-data
     single-brick variant on existing packs. The owner steer and L792's RULE ZERO hand-over explicitly name "league corpus vs
     frozen past self (`--opponent-bundle`)" as an allowed next data-creation direction.
   - **Verified lineage fact the plan omits:** this is the *same generator recipe* the zero lineage already ran. `cycle5_gen.log`,
     `cycle6_gen.log`, `cycle7_gen.log`, `cycle8_gen.log` show `ares.agent.models=zero_cycle{k-1}/models/policy` and
     `ares.agent.models2=zero_cycle{k-2}\models\policy`, `--matchups AGENT:AGENT_V2:1`, `noSwap=true`; `cycle4_gen.log` shows
     `zero_cycle3` vs `zero_cycle2`; `PLAN_ZERO.md` records cycle 2 as asymmetric via `--opponent-bundle`. The live
     `C:/ares/pack/cycle8/manifest.json` confirms: `generator C:\ares\bundles\zero_cycle7`, `opponent_bundle
     C:/ares/bundles/zero_cycle6`, `matchups AGENT:AGENT_V2:1`, `seed 8201`, `set ["ares.agent.sell=false",
     "ares.selfplay.noSwap=true"]`, seats 0/3. Thus "an opponent distribution the mirror never contains" is rhetorical: the
     lineage's own ladder has used frozen-past-self league opponents since cycle 2, and cycle8 (the 36k-game corpus now merged)
     is such a corpus. The plan's own "What NOT to do" lists "own-play, ... league curriculum" as closed levers while proposing
     a league-vs-previous-self corpus; this contradiction must be resolved in words.
   - **What the distinction actually is:** the proposed run is *one more partial link* after the world hand-over: generator is
     the post-world best `zero_world` (cycle 9), opponent is the immediate previous bundle `zero_cycle8`, 18k games (half of the
     recent 36k links), merged with cycle8, and **only `value_1`** is replaced (`v_c7` -> `v_league`); policy, phase, `value_2`,
     `value_3` stay. That is a legitimate variant to test (the record has not measured a value_1 replacement trained on a
     *new* league corpus merged with cycle8), but it must be stated as a low-prior league-freshness/merge test, not sold as a
     new kind of world or a mirror-breaking discovery.

2. **The +3.35 / +1.4 misattribution is a blocking factual error.** The plan says, twice (§1.4 and "The one number"):
   "the cycle8 link whose corpus was a league zero_cycle7 vs zero_cycle6 (`--opponent-bundle`, paying +3.35 as a cycle and
   contributing the deployed v_c8)" and "cycle8's recipe itself was zero_cycle7 vs zero_cycle6 and paid +3.35 as a cycle."
   The record says: L746 "cycle 7 ... +3.35 per link" (the cell cycle7 vs cycle6, whose corpus is `cycle7` = zero_cycle6 vs
   zero_cycle5, per `cycle7_gen.log` and v_c7 metrics `data: C:/ares/pack/cycle7`); L747 "cycle 8 beats cycle 7 by only +1.4
   ... below the 3.0 bar for the first time ... the own-play ladder is EXHAUSTED by its own derivative rule" (the cell
   cycle8 vs cycle7, whose bricks were trained on the 36k `cycle8` corpus = zero_cycle7 vs zero_cycle6). So the **closest**
   precedent — a 36k league corpus vs a frozen past self, used for a full cycle rebuild — paid **+1.4, below the bar**, and the
   deployed `v_c8` came from that below-bar link. The plan's only explicit positive precedent for "league link pays" is the
   wrong row. Also the early-ladder list "(+61.6/+72.2/+65.5/+59.7/+53.5/+53.4/+51.4)" are win percentages (aScore %), not
   point gains, and 51.4 % is the below-bar cycle8 link; the point gains were +11.6/+22/+15.5/+9.7/+3.5/+3.35/+1.4 (L734, L737,
   L740, L743, L744, L746, L747), with the last two at/below the 3.3 composition-aware bar (L752: every ladder cell is 4,000
   pooled, SE 0.79, not 8,000/SE 0.53).
   - Also cite `zero_world` vs `zero_cycle8` as **+3.65 pooled over 4,000 games, SE 0.79** (L749, corrected by L752; bar 3.3),
     not as a decisive win. It says the opponent is slightly weaker, so the league trajectories are near-mirror games in which
     `zero_world` is modestly ahead — a distribution close to cycle8/mirror, which is exactly why the prior is low.

3. **Mechanism and consumer.** The primary consumer is one value member `v_league` trained at the deployed recipe on
   `league18_c8 = league18 (18k) + cycle8 (36k)` = 54 000 games, replacing `v_c7` (trained on cycle7 = 36k). The value net
   consumes observation + final margin per row (all seats, deployed recipe), so it sees the new trajectories/outcomes but no new
   label type. The stated mechanism (critic learns to price positions against a non-identical opponent) is weak:
   - the observation already includes the opponent's public state, and `zero_cycle8` differs only in policy lap 8 vs 9, phase
     on cycle8 vs world_c8 merge, and value trio {v_c6,v_c7,v_c8} vs {v_c7,v_c8,v_world};
   - the new corpus is only **1/3** of the merge; 2/3 is the old cycle8 corpus, and replacing `v_c7` with a member trained partly
     on cycle8 duplicates `v_c8`'s corpus inside the trio. A PASS would confound league-distribution data with refreshing
     value_1 onto cycle8 + volume (the plan's attribution caveat says this; keep it prominent and do not overclaim).
   - The honest positive/negative precedents to put beside it: own-play ladder +1.4 then exhausted (L747); world hand-over +3.65
     (L749, 4k pooled) but later world links +1.2 then regression/-2.8 (L758, sign-audit L761); contested-economy league vs
     champion null 49.64 % clean seat-0 (L766); policy-only value corpora 47.94/49.29 % (L774/775); four single-brick true-mask
     nulls 48.33/49.34/48.62/51.01 (L787-790); listwise distill NO_GO (L791); forced-STOP exploration value pilot FILTER_REJECT
     (L792). Same mechanism kind "more/different self-play rows for one value member on cycle8 merge" has mostly not paid
     except the world hand-over (which merged a designed distribution shift and rebuilt the member + phase + policy as a cycle).

4. **Pilot/filter: the design is cheap and reasonable, but the bars as drafted are partly trivial, partly underspecified, and
   some floors are wrong by an order of magnitude.** Round 19's offline pre-screen took 177 s on the GPU; reusing it here for a
   1000-game pilot (~5.4 min generation, ~0.4 GiB pack) is cheap and appropriate before a ~27 GiB raw spend. Specific problems
   are in §E/§B:
   - full-corpus floors `kept rows >=100 000 total, each seat >=20 % and >=20 000 rows` are ~8 %/3 % of expectation
     (expected ~1.31M kept rows, ~655k/seat; cycle8 is 2,619,207 kept / 36,000 = 72.76 kept/game), redundant, and would pass a
     run missing 92 % of its rows; pilot floor `distinct pilot games > 0` is also far too weak;
   - the shift criterion is OR of a quantized median-ratio band (near-always true/false by discretization), TVD(seat0, seat3),
     and TVD(pilot seat0, cycle8 seat0); it is only a non-duplicate sanity gate (fine), but TVD/denominator/quantile definitions
     and raw-vs-kept conventions must be exact, and the plan should record a real opponent-behaviour divergence readout;
   - `M_pilot - M0_vol` thresholds copy round 19's ad-hoc bars; acceptable as a pre-registered conservative filter, but the plan
     must give exact slice/denominator definitions and add an explicit VOID (exit 1) vs FILTER_REJECT (exit 3) mapping; the
     mirrored `stop_pilot_screen.verdict_from_checks` maps every stats failure to FILTER_REJECT, whereas the plan wants broken
     seats/noSwap/game overlap to be VOID, so the new script must implement and test that mapping explicitly.

---

## B. Read-only verification of code/data/feasibility claims

1. **`gen_corpus.py` `--opponent-bundle` / `--set` / noSwap / seats — verified.**
   - `build_command`: with `--opponent-bundle DIR` it appends `-Dares.agent.models2=DIR/models/policy`,
     `-Dares.agent.valueModel2=DIR/models/value_1,DIR/models/value_2,DIR/models/value_3`,
     `-Dares.agent.valueModel.phase2=DIR/models/phase`, `-Dares.agent.valueModel.mulligan2=DIR/models/mulligan`, and rewrites
     `--matchups AGENT:AGENT:1` to `AGENT:AGENT_V2:1` only when the argument equals `AGENT:AGENT:1`; the plan passes
     `AGENT:AGENT_V2:1` explicitly, so matchups stay as given. `--set KEY=VALUE` appends `-DKEY=VALUE` and is included in
     `corpus_identity` and `recipe.set` (sorted) — `ares.selfplay.noSwap=true` is recorded and resumes refuse a different set.
   - `recipe` records `generator = os.path.abspath(args.bundle)` (so `C:\ares\bundles\zero_world`), `opponent_bundle =
     args.opponent_bundle` (the CLI string; asserting `"C:/ares/bundles/zero_cycle8"` matches if passed with forward slashes),
     `matchups`, `seed`, `max_rows_per_game_type`, and `set`. `zero_world/RUN.json` has 16 flags (12 non-model: search=oneply,
     symmetric=true, pairs=true, phasePlayout=true, playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117, determinize=true,
     determinizeSamples=1, 13 types, layout 2026-12a, sell=false; 4 model-path keys) and contains no generator-only keys
     (verified). So the locked command's `recipe.set == ["ares.selfplay.noSwap=true"]` is exact (sell=false comes from the bundle
     flag, not from `--set`, unlike cycle8's recipe which had both entries).
   - `SelfPlayRunner.run`: `boolean swap = !Boolean.parseBoolean(System.getProperty("ares.selfplay.noSwap", "false")) &&
     ScopedRandom.nextBoolean();` — with `ares.selfplay.noSwap=true`, `swap=false`, `first = matchup.a()` = AGENT,
     `second = matchup.b()` = AGENT_V2, so AGENT is always the first computer/player position (0). `DecisionLogs.seatOf`:
     non-AGENT seats return 3, AGENT returns `players.indexOf(me)` = 0. Verified on live cycle8: PICK_PHASE seats are exactly
     `{0: 144140, 3: 143860}`, game ids unique (36000 games, uint64 random high-32-bit base + counter so cross-corpus game ids are
     disjoint in practice); `is_validation_game` is a game-hash split, so pilot vs cycle8 disjointness assertions will pass and
     are meaningful.
   - Java properties are live, not dead: `NeuralPolicy` reads `ares.agent.models2` (strong policy); `OnePlySearch` reads
     `valueModel2`, `valueModel.phase2`, `valueModel.mulligan2` and selects them per seat via `strongSeat(player)`; the cycle8
     startup log line prints `[POLICY] models=14 from .../zero_cycle7/models/policy, strong=14 from ...\zero_cycle6\models\policy,
     layout=2026-12a` and `[CONFIG] ares.agent.models2=...`, `[CONFIG] ares.selfplay.noSwap=true`. The plan's required smoke log
     checks (`[SEARCH] one-ply on`, `[POLICY] models=14`, raw obs 1282/hash, recipe exact) are achievable; add the `[CONFIG]
     ares.agent.models2=...`/models2-path check (or `strong=14 from ...zero_cycle8`) so the opponent model is proven live.
   - Seats `{0,3}` verified for AGENT:AGENT_V2:1 + noSwap; the plan is right to require seats not assumed and to reject/void a
     broken noSwap (`{0,1}` would be an implementation failure).

2. **Bundles/packs/hashes/names — verified.**
   - `C:/ares/bundles/zero_world/RUN.json`: flags as plan lists; `built_from.value = [C:/ares/runs/zero_cycle7/v_c7,
     C:/ares/runs/zero_cycle8/v_c8, C:/ares/runs/zero_world/v_world]`, policy `zero_world/policy` data `world_c8` prev
     `zero_cycle8/policy` (9th lap), phase data `world_c8`, cycle 9. Model tree hashes match the plan's list: policy
     `ac0929a75198bb6f`, value_1 `47408ad3d8dbe26a` (metrics data cycle7, games 36000, dropped 268, masked_gain 0),
     value_2 `7cc7ce88f97ffd06` (data cycle8, 36k), value_3 `a84efd15882153b1` (data world_c8, 54k), phase
     `facae1db0518a6bf`, mulligan `7ea08f1e7264ec3a`; weightsCount 791045, hidden [512,256], model.json weightsSha256
     `0fe15677...` (v_c7).
   - `C:/ares/bundles/zero_cycle8/{RUN.json,models}` exists, all six dirs present and complete: policy has 14 type heads +
     `MODEL_INFO.json` (data `C:/ares/pack/cycle8`, prev `C:/ares/runs/zero_cycle7/policy` = 8th lap) + `ce_metrics.json`;
     value_1/2/3, phase, mulligan each have the six files (`history.json`, `model.json`, `model.pt`, `reference.json`,
     `train_metrics.json`, `weights.bin`). Non-model RUN flags are identical to `zero_world`'s; only the four model-path keys
     differ. Tree hashes: policy `bfd365722a97ce1f`, value_1 `72b4c4eec73fda85` (v_c6, data cycle6), value_2
     `47408ad3d8dbe26a` (= v_c7), value_3 `7cc7ce88f97ffd06` (= v_c8), phase `3b20953ebb906b2f`; **mulligan
     `7ea08f1e7264ec3a` is byte-identical to `zero_world`'s** (both built from `zero_cycle1/mulligan_nomask`). Stage 0 must
     state that mulligan is expected equal (do not assert all six differ).
   - `C:/ares/pack/cycle8/manifest.json`: rows 2,825,738 (sum over 14 types: BUILD_CARD 288,000, PICK_PHASE 288,000,
     BUILD_PAYMENT 288,000, DRAFT_CARDS 288,000, PERFORM_BLUE_ACTION 288,000, SELL_CARDS_LAST_ROUND 287,999,
     STANDARD_ACTION 288,000, BLUE_INPUT 281,519, BUILD_INPUT 247,949, DISCARD_CARDS 128,931, MULLIGAN 72,000,
     PICK_CORPORATION 72,000, UNMI_RT 6,700, COLLECT_INCOME 640), obsSize 1282, observationHash `bb5a02d3f816b7bb`, 14 types,
     recipe as above (generator `C:\ares\bundles\zero_cycle7`, opponent_bundle `C:/ares/bundles/zero_cycle6`, matchups
     `AGENT:AGENT_V2:1`, seed 8201, set sell=false+noSwap=true). `world_ps0` manifest: rows 1,422,675, generator
     `C:\ares\bundles\zero_cycle8`, `AGENT:AGENT:1` with phaseProfile `1:0.33,2:0.38,5:0.25,4:0.03,3:0.01` rate 0.7, seed 9201,
     `opponent_bundle ""`, set sell=false, 1282/`bb5a02d3f816b7bb` (plan's recipe summary omits the phase profile but its key
     facts/seats/row numbers match; add the phaseProfile fields if quoting the recipe).
   - `D:/ares/tmp/names_2026-12a.json` exists read-only, 1282 names; indices 87 `mc`, 997 `extra:round/40`, 1236
     `hand:cards/10`, 1255 `hand:affordable_cards/10`; 268 `cards:in_my_hand_` drop columns and 268 V2 `hand:*_hand` identity
     columns (421..688) remain alive under `--drop-prefix` (deployed parity, not a true mask — the plan states this correctly).

3. **Pilot screen script feasibility — feasible, with spec fixes in §E.**
   - `ml/league_pilot_screen.py` does not exist (as expected); `ml/stop_pilot_screen.py` (522 lines) and
     `ml/tests/test_stop_pilot_screen.py` (10 tests) are a sound template. The offline arms, bootstrap (`history_probe.
     cluster_bootstrap`), split (`train_phase.is_validation_game`), scaling (`train_value.scale_by_max`), and metrics exist
     and ran in round 19 in 177.2 s on the 3070 Ti (report: base 300,000 / extra 57,844 / eval 100,000 / scale 200,000;
     M0 R2 0.6387/AUC 0.9098; M0_vol 0.6680/0.9131; M_pilot 0.6645/0.9129; `M_pilot - M0_vol` R2 -0.00357 CI
     [-0.00497,-0.00215], AUC -0.00024, hence FILTER_REJECT).
   - Expected 1000-game pilot rows: ~78k raw / ~73k kept (cycle8 ratio 72.76 kept/game; round 19 pilot was 77,909 raw rows,
     1000 games), so ~58k pilot-train and ~14.5k pilot-eval rows; the `>=1 000`-row league slice is trivially met. Full 18k:
     ~1.41M raw, ~1.31M kept. The plan's full-corpus floors ("kept >=100 000 total, each seat >=20 000") are therefore ~8 % and
     ~3 % of expectation and redundant with each other; see §E.
   - The new script's `--stats-only` full call receives `--names`, `--cycle8-pack`, `--out`, `--seed 38102`; stats-only should
     skip torch/training and return a stats verdict (PASS_STATS 0 / FILTER_REJECT 3), distinct from the pilot's GO/REJECT/VOID.
   - `pack_meta` on a 1.31M-row full pack keeps ~40 MB of label arrays in RAM (fine on 23 GiB); pilot pre-screen obs ~2.7 GB
     float32 (fine). No blocker.
   - `ares_data.open_packed_type` returns `cands` (PackedCandidates with `ids`, `offsets`, `count`) and `chosen` index;
     packed candidates are unpadded, so `row_chosen_ids` (offsets+chosen, bounds-checked) is the correct extraction; "handle
     padding" in the plan is slightly misleading — state "validate count>0, 0<=chosen<count, flat index in range over packed
     offsets; PICK_PHASE ids are phases 1..5 (candidate ids, not indices)".

4. **Packer/audit/merge/train/gate/cell/anchor commands — verified real and feasible.**
   - `corpus_audit.py --pack --base --json-out` exists; `--base` takes a pack path; exit 0 PASS/1 REJECT. It computes over
     all rows of each type (not kept mask), skips COLLECT_INCOME and types <1000 rows, and compares per-type outcome means
     (>0.075 reject) and close share (<0.5x base reject). Round 19's `corpus_audit --base` JSON shows `pilot_corpus_audit.json`
     `closeShare 0.13596` on all pack rows, while the screen's BUILD_CARD-only cycle8 close share was 0.12154 — so the plan
     must state which close-share denominator the new screen uses and compute cycle8 reference identically.
   - `pack_and_prune.py --data --out --candidates --space-ratio 0.4` exists; deletes raw only after packer exit 0 + readable
     manifest + rows>0 (`shutil.rmtree` without ignore_errors); `pack_dataset.py` itself does not refuse existing out, so the
     Stage 0 / pre-writer absence assertions are essential (plan has them). `pack_merge.py --packs league18,cycle8 --out
     league18_c8` exists, refuses existing out by default, checks obsSize/hash/layout equality and free space, inputs
     untouched; expected ~20.2 GiB (cycle8 ~13.5 + league18 ~6.8).
   - `train_value.py` CLI flags in the locked command all exist (`--packed --out --names --drop-prefix --target margin
     --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3
     --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1`). Deployed `v_league` command matches v_c8/v_world
     recipe; metrics write `data`, `games`, `rows_train/rows_val`, `dropped_columns=268`, `masked_gain`, `weightsSha256`,
     `val_r2`, `auc`. `comparable.py` reads metrics from `train_metrics.json` (corpus string + games), not the pack directory,
     so deleting the temp `league18_c8` after export/verify before the gate/bundle steps is safe (as in prior rounds).
     Expected `games=54000` if game ids are disjoint: cycle8 36000 + league18 18000, with game ids from random high-32-bit
     bases; verify exact and VOID on mismatch as planned. 4.24M-row / 4-epoch training ~180-200 s per prior runs.
   - Bundle `zero_world_league`: replace only `models/value_1` six files from `C:/ares/runs/zero_world_league/v_league`, update
     `built_from.value[0]` to that run dir, update all four model-path flags to own new bundle paths, preserve `built_from.
     policy/value[1..2]/phase/mulligan/flags_from/commit`, lineage cycle 9 note; assert no opponent/noSwap/explore/generation/
     prefer/phaseProfile keys and non-model flags equal `zero_world` excluding exactly the four model-path keys; other five
     model tree hashes equal `zero_world` (mulligan included), value_1 hash distinct. Correct and necessary.
   - Gate `brick_gate.py C:/ares/bundles/zero_world_league --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9
     --champion C:/ares/bundles/2026-12-12_ach1282/models`: paths exist; lineage mode requires policy chain exactly 9 laps
     (zero_world's policy chain is 9 laps; preserving it passes) and per-slot volume >= 18,000 with distinct corpora
     league18_c8/cycle8/world_c8, mask 268, 14 heads; no `--gate-off`/`--extra-mask` on candidate. Verified `--champion`
     argument is a models root (`.../models`).
   - Cell command `league_run.py --axis bundle --pairs zero_world_league:zero_world --swap --games 2000 --concurrency 12
     --seed 38103 --members zero_world_league=C:/ares/bundles/zero_world_league/models,zero_world=C:/ares/bundles/zero_world/
     models --out C:/ares/tmp/coplan20/league_cell` matches the CLI; `--members` expects the MODELS dir (`<bundle>/models`) as
     the plan passes; `--swap` runs both directions (`--games 2000` = 2,000 games per direction, 4,000 pooled); gates: candidate
     strict for `a` (each leg's first bundle), opponent lenient for `b`; both bundles share non-model flags; swap guard
     direction gap <=5. PASS/NULL/band/confirm rules consistent with prior rounds.
   - Anchor commands: `bundle_vs_network.py --bundle --games 4000 --seed 18101 --out` matches CLI; champion anchor
     `league_run --axis bundle --pairs zero_world_league:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --members
     zero_world_league=.../models,champion_nosell_l5=.../models --out ...` (forward, no `--gate-off`) and reverse
     `--pairs champion_nosell_l5:zero_world_league ... --gate-off --members champion_nosell_l5=.../models,zero_world_league=
     .../models` match L765's `C:/ares/tmp/league_champ_anchor4k_v2` conventions (seed 0, 4,000 games each direction = 8,000
     pooled; forward clean because candidate strict gate compares zero_world_league against champion_nosell_l5 reference as
     champion, opponent lenient; reverse needs declared `--gate-off` because champion_nosell_l5 as candidate `a` cannot prove
     its remapped value_2/3 corpora). Correct as written.
   - Paths/state: `C:/ares/pack/served_net1282`, `C:/ares/bundles/2026-12-12_ach1282/models`, `champion_nosell_l5/models`,
     `D:/ares/tmp/names_2026-12a.json` exist; all Stage target paths (`C:/ares/tmp/coplan20`, `spl/coplan20_league_*`,
     `pack/coplan20_league_pilot`, `pack/league18`, `pack/league18_c8`, `runs/zero_world_league`, `bundles/zero_world_league`)
     are absent; C: free 187.34 GiB; no D: writes; planning smoke/pilot/full estimates match measured cycle8 throughput
     (3.1-3.3 games/s at 14 threads in `cycle8_gen.log`; 1000 games ~5.4 min, 18k ~97 min; raw ~1.53 MiB/game measured
     round18 5.975 GiB/4k -> 1.5 GiB pilot, 27 GiB full; pack ~7 GiB; temp merge ~20.5 GiB; `check_space` 18k at 2.2 MB/game
     requires 65.7 GiB, plan's require >=67 GiB is consistent/conservative). Pilot raw ~1.5 GiB, pilot pack ~0.4 GiB; free
     trajectory plausible. Retention: pilot pack deleted after archive (PASS or REJECT), full league18 kept only while
     candidate stands/provenance on PASS, deleted after archive on NULL/REJECT, temp mix deleted after export/verify, run/
     bundle/models never deleted. No D: writes.

---

## C. Prior levers, deployed isolation, owner constraints

- The primary is new corpus generation, not a same-data single-brick tweak, and not a search flag. But it IS the generator
  recipe of the closed own-play/league ladder (cycles 2/4-8, closed at cycle8 +1.4 < 3.0, L747) plus the world-handover merge
  shape; the plan must say so and reconcile its "no old closed lever recycling (own-play, ..., league curriculum)" line.
- Deployed isolation: `--opponent-bundle` and `ares.selfplay.noSwap=true` are generator-only launch flags read by the
  generator/runner; `zero_world`'s RUN has no such keys; candidate `zero_world_league` must assert no `noSwap`/`opponent*`/
  `explore*`/generation/prefer/phaseProfile keys and non-model flags equal `zero_world`; same for recipe `set` exact
  `["ares.selfplay.noSwap=true"]`. Good.
- Owner constraints all respected: self-play only (both seats zero-lineage past selves; no champion/NETWORK games, models,
  data, teacher or corpus; fixed rulers only as anchors after PASS), no external-opponent corpora, no hand-written deployed
  rules (no Java change; generator flags only), old-vs-new parked (champion brick anchor is the established fixed external
  ruler after PASS), no main push/served edit, never delete models/bundles (only packs/raw/temp mix), no D: writes (names file
  read-only), `disk_audit.py` before any space response; no raw forced-STOP imitation.
- Mask caveat correctly stated: `--drop-prefix cards:in_my_hand_` drops 268 deployed-parity columns, leaves the 268 V2
  `hand:*_hand` identity columns (421..688) alive; do NOT call it a true hand mask; no `--extra-mask`; gate 268.
- Attribution caveat present; strengthen: v_league is 2/3 cycle8 (already v_c8's corpus) + 1/3 league18, replaces v_c7
  (cycle7); a PASS shows the one-brick bundle is stronger but does not isolate league-opponent data from cycle8 refresh/volume;
  name the cycle8-only/volume-matched (or own-seat/attribution) control as a later signed follow-up, not a claim.

---

## D. What the plan gets right

- Honest self-play-only, no-teacher, no-D:-write design; generator-only flags with no Java change; explicit new-information
  section in form, smoke + 1000-game pilot + packed audit + offline value pre-screen before the 27 GiB raw spend; reuses the
  tested round-19 pre-screen design (`stop_pilot_screen.py`) with game-disjoint split, volume-matched M0_vol control,
  separate pilot-eval league slice, paired game-clustered bootstrap and pre-registered GO/REJECT thresholds.
- Verified exact seats {0,3} under noSwap with AGENT:AGENT_V2:1 and `--opponent-bundle`; recipe asserts exact generator/
  opponent_bundle/matchups/seed/max_rows/set and no other perturbation; target absence before every writer; `--out` refusal;
  pack/raw retention and exact raw deletion paths; disk/clock/box rule (7 h, 2:10 cutoff at filter PASS) internally consistent;
  cold-ops checks (nulls, self-checks, one-cell-at-a-time, no gate-off on candidate, reverse ruler-side gate-off only,
  `--members` models paths, anchor seeds/out paths exact, forward/reverse gate logic verified).
- Exact `value_1` replacement with four model-path flags updated and `built_from.value[0]` updated; lineage cycle 9 gate;
  deployed recipe all-seats parity with 268 drop-prefix caveat correctly labelled not true mask; attribution caveat present;
  honest base rate ("NULL is a plausible outcome", prior low-moderate — should be low); ranked alternatives and RULE ZERO
  hand-over non-endpoint; no closure as endpoint.

---

## E. Exact changes required before implementation

1. **Correct the precedent and reframe the new information honestly (blocking; §1.3/§1.4/§2 table/§5/§6/one-number).**
   Replace every "+3.35 for the cycle8 league link zero_cycle7 vs zero_cycle6" statement with the record: the cycle8 corpus
   (`zero_cycle7` vs `zero_cycle6`, generator `zero_cycle7`, opponent `zero_cycle6`, `AGENT:AGENT_V2:1`, noSwap, 36k) trained
   the cycle8 bricks; the **cycle8-vs-cycle7 link read +1.4** (51.4 %, below the 3.0 bar; L747; L752: 4,000 pooled, SE 0.79,
   composition bar 3.3). **+3.35 (53.35 %) was the cycle7 link/corpus `cycle7` = `zero_cycle6` vs `zero_cycle5`** (L746;
   `cycle7_gen.log`; v_c7 metrics `data: C:/ares/pack/cycle7`). Fix the early-ladder list to state win% and point gains
   (+11.6/+22/+15.5/+9.7/+3.5/+3.35/+1.4, L734/L737/L740/L743/L744/L746/L747), not "paying +61.6...". State explicitly that
   cycles 2 and 4-8 were asymmetric `--opponent-bundle` league corpora vs a frozen previous self (`cycle{4,5,6,7,8}_gen.log`
   models=zero_cycle{k-1}, models2=zero_cycle{k-2}; `cycle8` manifest `opponent_bundle zero_cycle6`; PLAN_ZERO cycle 2), so the
   proposed primary is **one more partial link of the same closed own-play/league recipe**, not "a distribution the mirror
   never contains"; delete that overclaim in §1.3/table/one-number. State what is actually new: 18k new self-play trajectories/
   rows/outcomes (new corpus data, not a same-data tweak; L792 named league vs frozen past self as an option), and what differs
   from the closed ladder: value_1 only (policy/phase/value_2/value_3 kept), 18k vs 36k, generator = post-world-handover
   `zero_world` (not a cycle lap), merge league18+cycle8, offline pilot filter. Set prior explicitly **low**; cite
   `zero_world` vs `zero_cycle8` +3.65 pooled with L752 correction (4,000 pooled, SE 0.79, bar 3.3). Reconcile the "What NOT
   to do" line listing "own-play ... league curriculum" as closed (this is that generator recipe); say plainly why it is still
   the next pilot (new data / owner steer / L792 handover) while acknowledging the ladder was exhausted at +1.4. Demote §6 #5
   "other past-self opponents" so a NULL/REJECT is not followed by opponent-shopping; a different opponent is not licensed
   without a new signed plan and a mechanism/constraint change.

2. **Fix the full-corpus and pilot liveness floors / observed-count checks (blocking; §3.2a/§3.4/§4).** Expected full 18k
   kept rows ~1.31M (~72.76 kept/game from cycle8 2,619,207/36,000), ~655k/seat; the drafted `kept >=100 000 total, each seat
   >=20 000` are ~8 %/3 % of expectation and redundant, and `distinct pilot games > 0` is far too weak. Pre-register and check
   expectation-anchored liveness: distinct kept games == 18,000 (pilot == 1,000; smoke == 20; read from manifest/labels and
   record); total kept rows >= ~1.0-1.1M for full (or kept/game >= 60) and >= 55,000 for pilot; observed seats exactly {0,3}
   required for league (both present, each share in [0.35, 0.65]; broken noSwap/{0,1} -> VOID), per-seat kept >= 400k full /
   >= 20k pilot; 14 types, obsSize 1282, observationHash `bb5a02d3f816b7bb` equal to cycle8, keep-mask counts per type reported
   raw and kept. Define every denominator: outcome mean and close share on all kept rows across all 14 types (overall and
   per seat), and compute the cycle8 reference with the identical all-types-kept convention (round 19's 0.12154 cycle8 close
   share was BUILD_CARD-only; corpus_audit's 0.136 is all-rows; state which and keep one convention); report close share with
   its exact numerator/denominator; record raw vs kept with separate counts.

3. **Define TVD/shift/pre-screen precisely; classify checks VOID vs FILTER_REJECT (blocking; §3.2a/§3.3).**
   - Shift: chosen ids are candidate ids via packed `cids` (offsets+chosen, bounds-checked as `row_chosen_ids`; packed rows are
     unpadded, `chosen` is an index); use kept rows only; PICK_PHASE support is the union of observed ids (phases 1..5);
     `TVD(p,q)=0.5*sum_i |p_i - q_i|` over that support; state denominators and row subsets for each TVD (pilot seat0 vs
     pilot seat3; pilot seat0 vs cycle8 seat0); feature quantiles with exact numpy convention and seat-0 kept subset; report
     raw and kept separately. Label (a)/(b)/(c) strictly a non-duplicate/distribution **sanity** gate (the [0.98,1.02] median
     ratio is near-always satisfied by discretization; not a strength claim) and record an opponent-divergence readout (seat-0
     vs seat-3 PICK_PHASE TVD and BUILD_CARD chosen-id/STOP shares, per seat) as mechanism-liveness evidence.
   - Offline pre-screen: state the script reuses/mirrors `stop_pilot_screen.py` helpers and give exact formulas/denominators:
     all 14 types kept rows; cycle8 val = `train_phase.is_validation_game(game,0.1)` (game-disjoint; assert row pools disjoint
     from eval); pilot eval = hash `<200` of `(uint64(game)*2654435761)%1000`, rest pilot-train, assert pilot/cycle8 game ids
     disjoint and `N_pilot_train > 0`; base 300,000 cycle8-train rows (seed 38101), M0_vol extra = an equal count of
     row-disjoint cycle8-train rows (exclude base and val; assert exact size equality and disjointness), M_pilot extra = all
     pilot-train kept rows (row count exactly equal to M0_vol extra); shared max99 scaling fitted on a deterministic 200k
     base-train sample (no val/pilot); target `clip(margin/20,-3,3)`; ValueNet [512,256], Adam lr 1e-3 wd 1e-3 batch 4096,
     1 epoch, seed 1, same base rows/split/order across arms; eval on a deterministic 100,000-row sample of cycle8-val rows
     across all types (seed 38102, report denominator), R2/AUC via train_phase/history_probe helpers, paired game-clustered
     bootstrap B=4000 seed 38101 for `M_pilot - M0_vol` and `M_pilot - M0` (only M0_vol gated; report both); league slice =
     all kept pilot-eval rows across 14 types (~14.5k expected; floor >=1,000), finite predictions, pred std > 1e-4, MAE ratio
     = mean|y-pred| on pilot-eval / mean|y-pred| on cycle8-val of M_pilot in the clipped target units <= 2.0 (report exact
     numerators/denominators). Keep GO bars: R2 >= -0.002, AUC >= -0.001, paired 95 % CI low R2 >= -0.003 and AUC >= -0.002.
   - Exit/verdict mapping: implementation/crash/format/liveness/seat/overlap/refusal failures => **VOID exit 1** (fix/rerun
     identical config; do NOT silently label as FILTER_REJECT); only outcome/close/shift/league-slice/offline bars (or
     `corpus_audit` reject) => **FILTER_REJECT exit 3**; PASS => exit 0; `--stats-only` => PASS_STATS exit 0 or FILTER_REJECT
     exit 3 with no torch import/training. `--out` refuses existing preserving sentinel. (The mirrored `stop_pilot_screen`
     maps all stats failures to exit 3, so this mapping must be new code, not copied.) Update the unit-test list accordingly:
     kept/all-type & seat-share & expected-floor math; chosen-id extraction/TVD known values; feature indices; shift truth
     table; disjoint split/no-overlap/refusal; deterministic volume-matched extra exact size & disjointness; outcome/close
     checks; arms exact extra counts/finite metrics/league slice; stats-only skips training; VOID vs FILTER_REJECT vs PASS
     truth table; `--out` exists refusal preserving sentinel; small synthetic CPU/GPU smoke (<10 s) training all arms finite,
     no mocking/Assumptions.

4. **Stage 0/2/3 corrections (small but exact).** State `zero_cycle8` mulligan is byte-identical to `zero_world`'s (tree hash
   `7ea08f1e7264ec3a`; shared `zero_cycle1/mulligan_nomask`) so Stage 0 must only require differences in policy/phase/value_1/2/3
   (values shifted: `zero_cycle8` = v_c6/v_c7/v_c8 hashes `72b4c4ee`/`47408ad3`/`7cc7ce88`; `zero_world` = v_c7/v_c8/v_world
   `47408ad3`/`7cc7ce88`/`a84efd15`), not "all six differ". Add smoke log `[CONFIG] ares.agent.models2=...zero_cycle8\models\policy`
   (or `[POLICY] models=14 ... strong=14 from ...zero_cycle8...`) + `[CONFIG] ares.selfplay.noSwap=true` and assert
   no other generator perturbation keys beyond noSwap; require raw smoke/read seats exactly {0,3} both present, obs 1282,
   valid chosen indices. Quote `world_ps0` recipe phaseProfile fields if the recipe is summarized. Add distinct kept games ==
   18,000 to the Stage 3 full checks and delete `league18` after archive on any full-corpus failure (already stated; keep);
   ensure the pilot is not left on disk on PASS (delete exact pilot pack after archive). Keep the 2:10 filter-PASS cutoff and
   7 h box; note the pre-screen takes ~3 min (round 19 177 s) in Stage 2 timing.

5. **Stage 4/bundle/gate/cell/anchors confirmations (keep exact commands; write the remaining exact prompts).** Confirm
   `--members` values are the `<bundle>/models` directories (as written); `--games 4000` on the champion anchor is 4,000 games
   per direction (forward run 4,000 + reverse run 4,000 = 8,000 pooled, seed 0, matching `league_champ_anchor4k_v2`); forward
   candidate gate strict without `--gate-off`, reverse ruler-side `--gate-off` only (verified `league_run.gate_member` strict on
   `a`, lenient on `b`); confirm cell 38110 is 4,000 pooled (2,000/dir), band repeat seed 38104 combined 8,000 pooled. Keep
   `league18_c8` temp deleted after export/verify (comparable reads metrics only; safe), `games=54000` exact distinct-game
   check (VOID on mismatch), `dropped_columns=268`, 791045 weights, [512,256], 1282, hidden config checks, `val_r2>0` sanity;
   `--drop-prefix cards:in_my_hand_` 268 is deployed parity and NOT a true hand mask (V2 hand cols 421..688 alive; no
   `--extra-mask`; no true-mask claim). Bundle: only `models/value_1` six files replaced; four model-path flags point to own new
   bundle; `built_from.value[0]` updated; other `built_from`/`flags_from`/`commit` preserved; no opponent/noSwap/explore/
   generation/prefer/phaseProfile keys; non-model flags equal `zero_world` excluding the four model-path keys; other five model
   hashes equal `zero_world`; new value_1 hash distinct; lineages/corpora strings league18_c8/cycle8/world_c8 distinct. Keep the
   attribution caveat (2/3 cycle8 merge + v_c7 replacement; a PASS does not isolate league data) and name the follow-up
   cycle8-only/volume-matched attribution control. Keep no post-hoc tuning, no gate-off on candidate, no model/bundle deletion,
   no D: writes, no main/served edits, no champion/NETWORK data/teacher/corpus.

6. **RULE ZERO hand-over / record.** Keep the ranked alternatives and non-endpoint framing; in §6 #5 explicitly lower other
   past-self opponents (the own-play league recipe closed at +1.4; a different opponent is not a rerun and needs its own signed
   plan and mechanism, not post-NULL tuning). Correct "The one number" to state 18,000 new league games of `zero_world` vs
   frozen `zero_cycle8` = one more partial link of the closed own-play/league recipe (cycles 2/4-8; last cycle8 link +1.4 <
   3.0), generated/pilot-filtered/merged and tested as one `value_1` member, with prior low and no champion/NETWORK teacher/
   data/corpus; the search never ends.

---

## The one number

**+1.4** — the actual pool of the closest precedent (the cycle8-vs-cycle7 ladder link, whose cycle8 corpus was the league
`zero_cycle7` vs `zero_cycle6`), below the 3.0 derivative bar at which the own-play ladder was declared exhausted (L746/L747/L752);
the plan's "+3.35 for the cycle8 link" belongs to the cycle7 link (`cycle6` vs `cycle5`). The proposed 18,000-game corpus is new
data within the owner's constraints and the locked generator/merging/gate/cell commands are real and feasible, but it is one
more partial link of that same recipe (cycles 2/4-8 were all `--opponent-bundle` league corpora, verified), with prior **low**.
With the §E changes (corrected precedent/framing, expectation-anchored floors, exact pilot/TVD/VOID-REJECT spec, bundle/gate/
anchor confirmations) the plan is signable and executable; without them it overstates novelty and could pass a 27 GiB spend on
floors a broken corpus would clear.
