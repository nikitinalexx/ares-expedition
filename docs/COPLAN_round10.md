# COPLAN round 10 - the zero lineage: the last cheap search capabilities, then the ruler (16/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` L761-776, `docs/COPLAN_round9.md`,
`docs/reviews/critic_coplan_round9.md`, `docs/COPLAN_round8.md`, `docs/reviews/critic_coplan_round8.md`,
`docs/reviews/critic_stuck_round6.md`, `docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`, and the code:
`OnePlySearch.java` (tree, pairs, dead checks, `report()`), `HandCardDecisions.java`, `ml/gen_corpus.py`,
`ml/treatment_cell.py`, `ml/league_run.py`, `ml/disk_audit.py`. Read-only checks: `zero_world` and
`zero_world_polc8` RUN.json, `zero_world_treat` byte-identical to `zero_world` (sha256 prefix `2f4deb816e136062`),
`cycle8` manifest/recipe, live packs `cycle8` 13.47 GiB, `world_ps0` 6.88 GiB, `seed_zero` 8.63 GiB; C: ~187 GiB
free. No code, ledger, cell or generation was written or started by the co-planner.

## 1. State read (and two record corrections that decide the plan)

1. **Real best:** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (mean 100.8
   vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (8 000 pooled, gap 6.76,
   L765). Served champion 65.3-66.6.
2. **The search is the carrier (+43 points over search-off):** as-is 58.6, search=off 15.8, sell=true 0.8 (L762).
   Every brick/corpus lever measured since is closed or null: own-play ladder (+1.4, L747), PS-0 worlds (world
   +3.65 then world2 **-4.12**, different-profile world3, repeat world4 +1.2 below bar, L758/L761),
   target-clip +0.6 (L748), contested-economy 18k clean seat-0 one-brick 49.64 (L766), champion-brick donors
   value 47.89 / policy 50.65 / phase 50.85 over 16k (L767-770), policy lap 49.81 (L763), junkMargin 50.0
   (L760), mulligan/card rotation dead, search flags `determinizeSamples=4` 58.64 and
   `playoutExtra=STANDARD_ACTION` 58.43 (L768), `corpPlayout` 48.45 (L773), search-off self-play value corpus
   null at both 18k (47.94) and 36k volume-matched (49.29) (L774-775), sequence-of-snapshots encoder NO-GO
   (L776). Owner's constraint (L769): self-play only, develop as if no stronger teacher exists; champion/NETWORK
   are fixed rulers/diagnostic partners only; no champion games/data as teacher; no hand rules in the deployed
   player; never delete models/bundles.
3. **Correction 1 - the round-9 hand-over "multi-past-self league corpus" is not a new mechanism, and the zero
   lineage has already run it.** Read-only check of `C:/ares/pack/cycle8/manifest.json`: its recipe is
   `generator=zero_cycle7`, `opponent_bundle=zero_cycle6`, `matchups=AGENT:AGENT_V2:1` - the own-play "cycle"
   corpora ARE two-past-self league corpora. `zero_c10` was 30 000 games of `zero_world` vs `zero_cycle8`
   (L751) and regressed ~19 points; `zero_world2` (fresh PS-0 world merged with that c10 own-play) regressed
   -4.12 vs `zero_world` (L761). Old-line league was negative (L225); old past-champion own-play corpus 50.6 %
   (L484). A multi-past-self league repeats the closed own-play/league kind with weaker opponents; it is NOT
   chosen here absent a genuinely new mechanism. Likewise another PS-0 world from `zero_world` is exactly
   `world2` (fresh world + own-play from `zero_world`), which regressed -4.12; different-profile world3 and
   repeat world4 were closed by rule.
4. **Correction 2 - self-distillation/search-to-policy is a closed old-line mechanism, not an open zero-lineage
   bet.** Old line: search-as-teacher positive for the policy-only player (L140-150), neutral under the
   deployed search at L157/L163 ("the policy is not the bottleneck"), and Expert Iteration imitation of the
   search on 8 000 deployment games read 47.0 % vs 49.9 base (-2.9, L200). On the zero lineage the raw policy
   is 15.8 % vs NETWORK (L762) and swapping the policy lap is a null (49.81, L763): improving the policy
   cannot move the deployed carrier. Not re-proposed without a new mechanism.
5. **What is genuinely untested and cheap on the carrier.** The deployed search has two small capability gaps
   on the very component worth +43 points:
   - **Blue-action sequencing/extra activation:** the one-ply search orders phase-3 blue actions greedily
     (L516: the extra activation is used greedily in 84.3 % of games). The old line tried a depth-2 line tree
     over `PERFORM_BLUE_ACTION` (`tree=PERFORM_BLUE_ACTION, tree.turn=true, depth 2, breadth 3, budget 24`) and
     recorded 49.4 %, **but the row is VOID (L531/L590): the tree did not honour `treatPolicy`, so both seats
     ran the tree and the mirror was symmetric by construction.** The corrected blue-action *round playout*
     was a null (L601), which tests a policy continuation to the next phase pick, not a two-decision line where
     the search chooses at both our blue decisions with the policy prior. The line tree was later repaired and
     pinned (`TreeDriver` root/backup/menu-pinning fixes L589/L599; `treeAllowed` now requires `treatedSeat`,
     L590; `TreeFlagLivenessTest` covers the one-seat gate), but the blue-action tree was never re-measured
     one-seat. The menu is rare (~6 blue activations/game, not the ~700 build offers/game that made the
     BUILD_CARD line unaffordable, L602), so the old 5k-game cell cost ~2 948 s (~1.7 games/s), affordable.
   - **Build-card pair synergy beyond the top two:** `pairs=true` re-scores only the top TWO single-card
     candidates as a pair (`OnePlySearch` lines ~2348-2380). A card ranked 3rd/4th alone that forms the best
     synergy pair with the top card is never pair-scored. `pairs` itself was not proven in the old line (L169),
     but it is in the deployed config for the synergy mechanism; `pairsTop=K` (K=3) is a small, untested
     extension of the search's own existing mechanism on BUILD_CARD, the highest-volume real menu. No ledger
     row measures top-K pairs.
   - Other search leaves/mechanisms are measured closed or cost-blocked: projectBuilds 49.4 (L600), blue
     playout 50.5 (L601), PICK_PHASE line worse and 36x (L702), BUILD_CARD line >700 menus/game and unaffordable
     (L602), determinizeSamples 2/4 null (L598/L768), playoutExtra STANDARD_ACTION null (L768), corpPlayout
     null (L773), DRAFT_CARDS round playout invalid at a pending `DiscardCardsTurn` (L772/Review 40), flat tree
     over BUILD/PICK_PHASE cost-blocked or closed, search-side "better state" family null (L600-601).
6. **Ruler:** no sequential/alpha-spending monitor exists. The 4k pooled swap (SE 0.79) is the current cheap
   read; the record's remaining small/band readings (+1.2 world4, +1.5 phase donor at 8k, +0.6 clip, policy
   lap) sit below what 4k resolves. A calibrated sequential stopping rule is a constraint change that lowers
   the cost of future multi-arm small-effect work; it does not itself raise 58.6.

## 2. Recommendation

**Primary spend: two cheap, sequential one-seat search-capability cells on `zero_world`'s existing bricks -
NO new corpus, NO new brick, NO layout/architecture build. First measure the blue-action depth-2 line tree
properly one-seat (existing repaired machinery); if NULL, add and test `pairsTop=3` on BUILD_CARD. If both
are NULL, build the RULER constraint change (sequential stopping with pre-registered alpha spending and
calibration tests) and hand the strength search to a new constraint change with its own pilot, not another
closed lever.**

Ordered and clocked for the first 2-4 hours (one cell at a time, no generation while a cell runs):

| clock | stage | output / decision |
|---|---|---|
| 0:00-0:15 | Stage 0 read-only preflight: `py -3 ml/disk_audit.py` (record free GiB/classes); confirm `zero_world`, `zero_world_treat` byte-identical, `zero_world_polc8`, live packs; record baselines 58.6 / 43.24 | clean state, hashes, free GiB |
| 0:15-0:40 | Stage 1a tiny code/loud checks: add `treeProbe` (uses existing `rootSeeds` one-ply values, counts tree-vs-one-ply changed choices), print `[TREE] ... turn=true depth=2 breadth=3 iterations=24`; add the dead-flag/test rows | liveness probe + tests compile |
| 0:40-1:05 | Stage 1b 20-game preflight baseline vs blue-tree treated seat; check one-seat gate, `[TREE] menus (N treated, 0 other)`, `[TREE-PROBE] changed>0`, failures=0, wall-time ratio | GO/NO-GO on mechanism and cost |
| 1:05-1:55 | **Stage 1 cell**: blue-action line tree, one-seat A/B swap, 2 000 games/direction (4 000 pooled) | PASS / band / NULL |
| 1:55-3:15 | only if 1 NULL/band: Stage 2a implement `pairsTop` (K=2..4, `pairsProbe`) + tests + 20-game preflight/100-game divergence probe | live flag, changed share >=2 % of multi-candidate BUILD_CARD menus, cost <=2x |
| 3:15-4:05 | **Stage 2 cell**: `pairsTop=3`, one-seat A/B swap, 2 000 games/direction (4 000 pooled) | PASS / band / NULL |
| 4:05-4:15 | record rows and verdict; if PASS go to fresh-seed confirm; if both NULL start Stage 3 next | hand-over, queue not empty |

The first 2-4 h therefore give two direct play verdicts on untested search capabilities, not another corpus
gamble. If Stage 1 PASSES, skip Stage 2: run the fresh-seed 4k confirm and the level reads, then hand the
confirmed flag to the next plan.

## 3. Ranked alternatives (evidence vs speculation, cost, verdict rule)

| # | spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Stage 1: one-seat depth-2 line tree over `PERFORM_BLUE_ACTION`** | Old row VOID by symmetric treatment (L531/L590); corrected blue *round playout* null (L601) tests a different estimator (policy continuation) than a 2-decision search line. Line tree repaired/pinned; blue menu rare enough to be affordable (~1.5-2x game time). Search carries +43 pts. Self-play / existing bricks only, no new data. | ~1-1.5 h: tiny `treeProbe` + test (~20 min), 20-game preflight (~5 min), 4k pooled one-seat swap (~30-60 min; time-box 90 min). 0 new disk beyond logs/JSON. | **PRIMARY.** Preflight must show `treeMenusTreated>0`, `treeMenusOther==0`, `treeProbe changed>0`, 0 failed, wall time <=2.5x baseline; else VOID/time-box, not a null. Cell PASS >=52.0 pooled & CI low>50.0; NULL <51.5 closes this one-seat design (only with probe live); band 51.5-52.0 repeat fresh seed, combined 8k >=52.0 & CI low>50.0. |
| **2** | **Stage 2 (if Stage 1 NULL): `pairsTop=3` on BUILD_CARD** | `pairs=true` scores only top-2 single cards as a pair; a synergy card ranked 3rd/4th is never pair-scored. Small extension of the deployed search's own pair mechanism on a high-volume menu; untested in the record (`pairs` itself not proven L169, but kept in deployment). No new data. | ~2.5-3.5 h: Java property/loop/tests/probe (~1-1.5 h), 20-game preflight + 100-game divergence check (~5 min), 4k pooled cell (~35-60 min). 0 new disk. | **Stage 2 only if Stage 1 closes.** `pairsTop=2` must reproduce old choices bit-for-bit; invalid/without-pairs/tree overlap refuse loudly. Preflight `changed>=2 %` of multi-candidate BUILD_CARD menus, cost <=2x; else VOID/time-box. Same PASS/NULL/band rule as Stage 1. |
| **3** | **Stage 3 (if Stages 1-2 NULL): ruler constraint change - sequential stopping with alpha spending** | No monitor exists; 4k cells cost 25-45 min and the record is left with sub-2-point/band readings. A calibrated group-sequential monitor with pre-registered spending lowers future multi-arm cost. Does NOT raise 58.6 by itself; no new disk. | ~0.5-1 day: `ml/sequential.py` + per-game outcome plumbing + calibration simulations + tests. | **Fallback after both strength probes close.** Pre-register two-sided alpha 0.05, O'Brien-Fleming/Lan-DeMets spending, block looks (e.g., 500 games/direction), max look fixed; calibration tests: empirical type-I error under p=0.5 across 10 000 simulated trials within [0.045,0.055], power/known-effect check, monotone boundaries and final-look alpha exhaustion; refuse any claim until calibration passes. |
| **4** | **Self-play data distribution: multi-past-self league corpus** | Already the own-play/cycle kind (`cycle8` recipe = zero_cycle7 vs zero_cycle6); zero_world vs cycle8 (c10) regressed ~19; world2 merge -4.12; old-line league -2.7 (L225), past-self own-play 50.6 (L484). Weaker past selves add no new mechanism. | ~4-5 h for 18k+pack+train+cell; 36k ~6-7 h for volume match. | **NOT chosen.** Would need a genuinely new distribution component, not more weaker opponents. Reopening requires a new mechanism; if forced, pre-register a corpus-distribution falsifier (seat-A profile/channel divergence from cycle8 beyond noise) before any cell. |
| **5** | **Self-distillation / search-to-policy** | Old line positive only for policy-only (L140-150), neutral deployed (L157/L163), Expert Iteration -2.9 (L200); zero raw policy 15.8 % (L762), policy lap 49.81 (L763). Policy is not the bottleneck under search. | ~3 h for an 8k deployment-distill cell + train; prior negative. | **NOT chosen (closed old-line mechanism, zero-lineage policy null).** |
| **6** | **PS-0 world / another profile from zero_world** | `world2` was exactly fresh PS-0 world + own-play from zero_world and regressed -4.12; world3 wrong profile, world4 +1.2 below bar; world lever closed by rule. | ~4-6 h. | **NOT chosen.** No new mechanism; prior negative. |
| **7** | **Fix DRAFT_CARDS completed-turn afterstate + valid round playout** | Invalid today (pending `DiscardCardsTurn` would re-discard/throw, L772); hand-blind V on draft card identity; old per-type draft critic closed (L585). Real engine fix needed; rank lower than existing blue tree/pairs code. | ~3-4 h Java/tests + cell. | **Only as a later option if Stages 1-2 close and ruler is deferred**; not this first 4 h. |
| **8** | **Longer-horizon/non-snapshot architecture, deeper search, new corpus kinds** | Sequence-of-snapshots falsified L776; deeper line/tree closed by cost/pre-screen L602/L702; data-source option A declined L769; champion-only diagnostic. Any new architecture needs a NEW offline pilot and a multi-day build. | days. | **Named next constraint after the ruler, not this spend.** No build without a new pilot and critic signature. |

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB and classes. No deletion planned; if a run refuses space, run
  the audit first, never shrink the experiment; never delete models/bundles; no D: writes. C: ~187 GiB free.
- Confirm `C:/ares/bundles/zero_world/RUN.json` (cycle 9, 1282, hash `bb5a02d3f816b7bb`, 13 search types,
  pairs=true, phasePlayout=true, playout=MULLIGAN, determinizeSamples=1, sell=false), `zero_world_treat` is
  byte-identical to `zero_world` (`ml/treatment_cell.py:_same_tree`), and the live packs `cycle8`, `world_ps0`,
  `seed_zero` exist. Record baselines: `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4 000 (seed 18101); 43.24 %
  [42.16, 44.33] vs `champion_nosell_l5` 4 000/direction (L765); cell rule SE 0.79 at 4 000 pooled.
- No owner question: L769 answered no to champion/teacher data; all rows here are self-play/one-seat
  treatments on `zero_world`'s own bricks. Nothing runs on `main` or touches the served player.

## 5. Stage 1 - the blue-action line tree, measured one seat (first 1-2 h)

**Question:** does a one-seat depth-2 line tree over `PERFORM_BLUE_ACTION` (the search choosing our next
two blue-action decisions with the policy prior, planning activation order and holding the extra activation)
beat the deployed greedy one-ply V on `zero_world`?

**Why it is open:** old `tree=PERFORM_BLUE_ACTION` 49.4 % was VOID because `treeAllowed` did not honour
`treatPolicy`, so both seats ran the tree (L531/L590); the corrected blue *round playout* null (L601) is a
different continuation (policy plays the round, not search at our second blue decision). The line tree was
repaired and pinned after L589/L599 and `treeAllowed` now honours `treatedSeat`; the blue-action one-seat
question has never been measured. It is a rare menu (not the unaffordable BUILD_CARD line).

**5.1 Tiny code change (loud checks, METHOD 4)**
- Add `-Dares.agent.search.treeProbe=true` (default false): fail startup if `treeTypes` is empty or
  `ares.agent.search` is not `oneply`; on tree-answered decisions of the treated seat only, compare the
  tree/root chosen candidate id with the argmax of the existing one-ply `rootSeeds` values (already computed
  for the tree); count `menus`, `changed`, `failed`; print
  `[TREE-PROBE] PERFORM_BLUE_ACTION menus=... changed=... fallbacks=...` in `report()`. Probe off in cells.
- Print the line-tree settings in the startup line: `[SEARCH] tree [PERFORM_BLUE_ACTION] turn=true depth=2
  breadth=3 iterations=24` (today only `tree [...] budget ...` prints, so the mode is not visible in the
  `[SEARCH]` line; `[CONFIG]` does print all properties).
- Tests (`SearchConfigLivenessTest`/`TreeFlagLivenessTest`): `treeProbe` without tree throws; treeProbe with
  search=off throws; a treatment keyed to the other seat changes nothing and probe records 0 treated menus;
  one fixture where tree changes the one-ply choice reports changed>0; deterministic same-seed.
- Do not change any existing behavior; the probe is off in the cell.

**5.2 20-game preflight (~1-2 min, 4 threads)**
First record a baseline 20-game mirror of `zero_world` on the same seed (no tree) for wall time, then the
treated run using the existing byte-identical copy (or let `treatment_cell.py` ensure it):
```powershell
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan10_blue_pre --games 20 --games-per-chunk 20 `
  --matchups AGENT:AGENT_V2:1 --threads 4 --max-rows-per-game-type 8 --seed 29000 `
  --bundle C:/ares/bundles/zero_world_treat --opponent-bundle C:/ares/bundles/zero_world `
  --set ares.agent.search.treatPolicy=C:/ares/bundles/zero_world_treat/models/policy `
  --set ares.agent.search.tree=PERFORM_BLUE_ACTION `
  --set ares.agent.search.tree.turn=true --set ares.agent.search.tree.depth=2 `
  --set ares.agent.search.tree.breadth=3 --set ares.agent.search.tree.iterations=24 `
  --set ares.agent.search.treeProbe=true `
  --set ares.agent.sell=false --set ares.selfplay.noSwap=true
```
Required (else VOID, not a null): `[CONFIG]` shows the tree properties and `treatPolicy`; `[SEARCH] tree
[PERFORM_BLUE_ACTION] turn=true depth=2 breadth=3 iterations=24`; `[TREE] N menus (X on the treated seat, 0
on the other)` with X>0; `[TREE-PROBE] PERFORM_BLUE_ACTION menus>0 changed>0 failed=0`; 0 failed games;
20-game wall time <=2.5x the same-seed baseline (if exceeded, STOP: time-box, do not run a truncated cell).
Also check `[SEARCH] one-ply ... obs 1282, hash bb5a02d3f816b7bb, rank=true, pairs=true` and both seats
sell=false.

**5.3 Cell (only after preflight)**
```powershell
py -3 ml/treatment_cell.py --bundle C:/ares/bundles/zero_world --name blue_tree `
  --flag ares.agent.search.tree=PERFORM_BLUE_ACTION `
  --flag ares.agent.search.tree.turn=true --flag ares.agent.search.tree.depth=2 `
  --flag ares.agent.search.tree.breadth=3 --flag ares.agent.search.tree.iterations=24 `
  --games 2000 --seed 29001 --out C:/ares/tmp/coplan10/treat_blue_tree `
  --question "does a one-seat depth-2 line tree over PERFORM_BLUE_ACTION (planning activation order and extra activation) raise win rate over one-ply V?" `
  --rule "PASS pooled swap >= 52.0% and CI low > 50.0; NULL < 51.5; band 51.5-52.0 repeat fresh seed and combine to 8k"
```
- 2 000 games/direction = 4 000 pooled, one-seat A/B swap via `treatPolicy`; `treatment_cell.py` verifies
  the `_treat` copy byte-identical and `design.treatment=true` skips both brick gates (the byte proof is the
  gate, stated); `check_swap_pair` must print both directions and pooled score, direction gap <=5. Read the
  cell log: one-seat `[TREE] X treated / 0 other` must hold in both directions (the treated seat is the
  `_treat` policy path); if zero treated menus or missing log/config -> VOID.
- **Pre-registered rule:** PASS = pooled >= 52.0 % and 95 % CI low > 50.0 %; NULL = pooled < 51.5 % closes
  this one-seat blue-action line-tree design; band 51.5-52.0 = repeat on fresh seed 29002 (4k pooled),
  adopt only if combined 8k pooled >= 52.0 with CI low > 50.0. Do not rerun a single lucky seed.
- If PASS (or combined band pass): fresh-seed 4k repeat (seed 29010) must also clear 52.0/CI low>50.0;
  then, before calling it a head, report one 4k NETWORK arm (baseline 58.6) and one champion-brick anchor
  (baseline 43.24, `champion_nosell_l5` alignment) with a copy bundle carrying the flag in RUN.json (do not
  edit `zero_world` or the served player). No 16k deploy gate until NETWORK >=65.

## 6. Stage 2 (if Stage 1 NULL/band): `pairsTop=3` for BUILD_CARD (~2.5-3.5 h)

**Question:** does extending `pairs=true` from the top two single-card candidates to the top three (all
ordered pairs among the top K, existing `scorePair`/`applyBuild` semantics) change BUILD_CARD decisions
materially and raise win rate over the deployed top-2 pair search?

**6.1 Implementation and loud checks**
- New `-Dares.agent.search.pairsTop=N` integer, default 2; accept only 2..4 (non-integer/out-of-range
  refuses at startup); refuse `pairsTop` set while `pairs=false`; refuse with `tree=BUILD_CARD` (already
  refuses pairs+tree=BUILD_CARD). `pairsTop=2` must reproduce the existing pair loop and choices bit-for-bit
  on a fixed fixture (test).
- **Seat gate (critical):** the pair block must use `int pairsK = treatedSeat(player) ? pairsTop : 2;` so
  the flag changes ONLY the treated seat's menu (the deployed two-seat owner otherwise stays at top-2);
  refuse startup when `pairsTop != 2` and BOTH `treatPolicy` and `search.seat` are empty (a global top-3
  would treat both seats and a self-pair would be a symmetric mirror reading ~50 by construction, L588/L590).
  Add a test that a `pairsTop=3` keyed to the other seat leaves the treated-seat choices and pair count
  identical to K=2.
- Generalize the pair block: select top K distinct non-stop, finite candidates by single score (K =
  pairsK); for each ordered `(a,b)`, `a != b`, call existing `scorePair` on a fresh copy and update
  `scores[top[a]]` if better (same rule as today; K=2 exactly the existing behavior). Print
  `[SEARCH] pairs top=K (treated seat only)` and in `report()`
  `[PAIRS] top=K treated_menus=... calls=... changed=...` (count menus where the final best non-stop card
  changed from the top-1 single score, or add a probe counter).
- Add `-Dares.agent.search.pairsProbe=true` (preflight only; fail if `pairs=false` or `pairsTop` set with
  pairs=false): on the treated seat, count menus where the top-K pair winner differs from the old top-2 pair
  winner (compute the top-2 pair scores on fresh copies for the probe only); print
  `[PAIRS-PROBE] top=K menus=... changed=...`; probe off in the cell.
- Tests: K=2 equivalence; K=3 calls 6 pair scores (for 3 candidates) and updates the right card; stop card
  excluded; NaN rejected candidates excluded; one-seat gate via `treatPolicy`; invalid values/dead combos
  refuse; deterministic same seed.

**6.2 Preflight and divergence gate (20 games, 4 threads)**
```powershell
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan10_pairs_pre --games 20 --games-per-chunk 20 `
  --matchups AGENT:AGENT_V2:1 --threads 4 --max-rows-per-game-type 8 --seed 29100 `
  --bundle C:/ares/bundles/zero_world_treat --opponent-bundle C:/ares/bundles/zero_world `
  --set ares.agent.search.treatPolicy=C:/ares/bundles/zero_world_treat/models/policy `
  --set ares.agent.search.pairsTop=3 --set ares.agent.search.pairsProbe=true `
  --set ares.agent.sell=false --set ares.selfplay.noSwap=true
```
Required: `[SEARCH] pairs top=3`; `[PAIRS-PROBE] top=3 menus>0` and changed on **>=2 % of multi-candidate
BUILD_CARD menus** (if <2 % the mechanism is too rare to cell at 4k: stop and record a no-cell mechanism
finding); 0 failed; wall time <=2x baseline (K=3 pair calls 6 vs 2; if >2x STOP/time-box). If changed==0 or
probe missing -> VOID/no-op, fix instrument first.

**6.3 Cell**
```powershell
py -3 ml/treatment_cell.py --bundle C:/ares/bundles/zero_world --name pairs_top3 `
  --flag ares.agent.search.pairsTop=3 --games 2000 --seed 29101 `
  --out C:/ares/tmp/coplan10/treat_pairs_top3 `
  --question "does extending BUILD_CARD pair scoring from the top-2 to the top-3 single-card candidates raise win rate?" `
  --rule "PASS pooled swap >= 52.0% and CI low > 50.0; NULL < 51.5; band 51.5-52.0 repeat fresh seed and combine to 8k"
```
Same one-seat swap, logging, PASS/NULL/band, fresh-seed confirm (seed 29102 repeat, 29110 confirm), 4k
NETWORK/champion anchors before naming a head. A NULL closes only the top-K pair extension on this search
(K=3; not "pairs are useless", METHOD 12).

## 7. Stage 3 (if Stages 1-2 NULL): the ruler constraint change (~0.5-1 day)

**Deliverable:** `ml/sequential.py` (new, no player change) implementing group-sequential monitoring for
the one-seat A/B swap / two-sided test of p=0.5 with draws half:
- pre-registered two-sided alpha = 0.05, O'Brien-Fleming (or Lan-DeMets) alpha spending, a fixed number of
  equally spaced looks (design blocks, e.g., 500 games/direction = 1 000 pooled per look up to a fixed max
  4 000 games/direction = 8 000 pooled), z boundaries computed from the spending function, stop for
  efficacy or futility (pre-registered futility bound: e.g., conditional power < 0.10 or point below the
  pre-declared null line at a look); no optional stopping without spending; final-look alpha exactly 0.05.
- **Plumbing and loud checks:** requires per-game outcomes from the cell runner (or deterministic chunk
  runs that append rows with seed + look index); refuse to run if per-game results are missing or if looks
  are not monotone in games; print at every look `[SEQ] look k games n score z boundary verdict`; write a
  JSON record with all looks and the spent alpha; never overwrite a previous cell's outputs; fail loudly on
  parse/seed mismatch.
- **Calibration tests before any claim:** 10 000 simulated null trials (p=0.5) across the full look schedule:
  empirical type-I error within [0.045, 0.055] (and report the exact MC interval); known-effect simulation
  (e.g., p=0.52 and p=0.53) shows expected early stopping/power; monotone boundaries and final alpha
  exhaustion are unit-tested; a regression test that peeking at every 500 games without spending is refused.
- **What it does and does not do:** it does not raise 58.6 and is not a strength claim; it makes a future
  multi-arm campaign of small effects cheaper and honest. No cell is run under the sequential rule until the
  calibration tests pass and a critic signs the first use.

**RULE ZERO hand-over if all three stages close:** the next attempt is not another recycled lever. The
remaining constraint changes are: data (declined by the owner, L769), ruler (built here), compute/deeper
teacher (closed by cost/pre-screen on the current engine), and architecture/representation (sequence-of-
snapshots falsified L776; a different representation must propose a NEW offline pilot and a new 2-4 h
go/no-go, not a silent multi-day build). A fresh co-planner/critic chooses among a new architecture pilot
and a new self-play-only mechanism from the survivor list; "closed, therefore done" is not a verdict.

## 8. Pre-registered stop rules, disk, and what NOT to do

- **Stop rules:** one cell at a time; no generation during a cell; 4 000 pooled = 2 000 games/direction;
  PASS `>=52.0 %` & CI low `>50.0 %`; NULL `<51.5 %`; band `51.5-52.0` repeat fresh seed and adopt only
  combined 8k `>=52.0` & CI low `>50.0`; a VOID/no-op preflight (missing print, zero treated menus, zero
  probe changes, failed games, cost over cap) is fixed or time-boxed, never recorded as a null; direction
  gap >5 refused by the swap guard; `--gate-off` never used to hide the treatment (the byte-identical `_treat`
  copy + `design.treatment=true` is the declared treatment gate).
- **Disk/retention:** no new pack/corpus is generated; preflights are tiny raw dirs under `C:/ares/spl/`
  (delete after reading or leave for audit; no pack); C: stays ~187 GiB free; never delete models/bundles; D:
  gets no new work/writes. If anything is written in C:/ares/tmp/coplan10, keep logs/JSON with the rows.
- **What NOT to do now:** no multi-past-self league corpus (already the own-play kind; cycle10 regressed
  19, world2 -4.12, old league negative); no self-distillation/Expert Iteration (closed old L200/L163, policy
  lap null L763); no PS-0/world profile rerun (world2 was that and regressed -4.12); no champion/NETWORK
  teacher/generator/opponent corpus (L769); no hand-written rules in the player; no layout bump or
  architecture build without a new pilot; no recycling of closed levers (targets, width/ensemble, history/
  sequence, search-off corpus, contested-economy, donors, junkMargin/mulligan, card rotation, sell, deeper
  tree, projectBuilds, blue playout, determinize/playoutExtra flags, corpPlayout, DRAFT invalid playout);
  no edits to the served player/main; no deletion of models/bundles; no co-planner ledger edits.

## 9. No silent no-ops (METHOD 4) - every new path has a loud check

| path / flag | loud check / test |
|---|---|
| `ares.agent.search.treeProbe` | refuses with empty `tree` or search!=oneply; counts treated-seat tree decisions vs existing one-ply `rootSeeds` argmax; prints `[TREE-PROBE] TYPE menus changed fallbacks`; preflight requires menus>0, changed>0, fallbacks=0; off in the cell; tests for one-seat gate and missing tree/search=off refusal |
| blue-action tree startup/config | `[CONFIG]` prints all tree properties; startup line prints `tree [...] turn=true depth=2 breadth=3 iterations=24`; `[TREE] N menus (X treated, 0 other)` with X>0; preflight wall time <=2.5x baseline; missing line/zero treated = VOID |
| `treatment_cell.py --bundle zero_world` | `zero_world_treat` byte-identical to `zero_world` (sha256 printed); existing differing copy refuses; design `treatment=true`; swap guard prints both directions and pooled <=5 gap; logs show `treatPolicy` and both seat policy paths |
| `ares.agent.search.pairsTop` | integer 2..4 only; refuses without `pairs=true`; refuses with `tree=BUILD_CARD`; refuses `pairsTop != 2` with both `treatPolicy` and `search.seat` empty; applies K only where `treatedSeat(player)` is true (other seat stays K=2); K=2 bit-identical fixture test; one-seat-gate test; prints `[SEARCH] pairs top=K (treated seat only)` and `[PAIRS] menus/calls/changed`; invalid/out-of-range throws |
| `ares.agent.search.pairsProbe` | refuses with `pairs=false`; treated-seat only; prints `[PAIRS-PROBE] top=K menus changed`; preflight requires changed>=2 % of multi-candidate BUILD_CARD menus; off in the cell; cost guard <=2x |
| Stage 3 `ml/sequential.py` | refuses missing per-game outcomes/non-monotone looks/seed mismatch; prints every look and spent alpha; calibration 10 000 null trials type-I error in [0.045,0.055]; final alpha 0.05; monotone boundary and no-unspent-peeking tests; no claim before calibration passes |
| disk | `disk_audit.py` run in Stage 0; no pack deletion; no D: writes; models/bundles untouched |

## The one number

**Two 4 000-game one-seat cells (~4 h total, 0 new corpora):** first the blue-action depth-2 line tree
(old row VOID, never measured one-seat; existing repaired line tree, rare affordable menu), then `pairsTop=3`
on BUILD_CARD (untested synergy pairs beyond the deployed top-2); PASS means `>=52.0 %` pooled with CI low
`>50.0` and a fresh-seed confirm; if both close, build the calibrated sequential ruler (no player gain) and
hand the strength search to a new constraint change with its own pilot - never to another past-self league,
which this lineage already ran as the own-play ladder.
