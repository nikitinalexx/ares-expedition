# COPLAN round 20 (revised after Review 51) - the zero lineage: one more partial league-corpus link (zero_world vs frozen zero_cycle8, value_1 only), pilot-filtered before scale (16/12)

Co-planner proposal for the adversarial critic (revision of `docs/COPLAN_round20.md` after Review 51
`docs/reviews/critic_coplan_round20.md`; every required change in Review 51 §E 1-6 is incorporated below; prior set
honestly **low**). Read in full: `docs/LEDGER.md` L761-792 (L762/L765 rulers, L769 owner decision, L774-776
NO-GOs, L779-785 closed levers, L786-790 true-mask rounds, L791 round 18, L792 round 19 FILTER_REJECT),
`docs/COPLAN_round19.md`, `docs/reviews/critic_coplan_round19.md`, `docs/COPLAN_round18.md`,
`docs/reviews/critic_coplan_round18.md`, `docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`,
`docs/WHAT_IS_TRUE.md`; code/instruments read-only: `ml/gen_corpus.py` (`--opponent-bundle`, `--set`,
`corpus_identity`, `foreign_output`, `build_command`), `ml/train_value.py` (CLI, all-seat deployed recipe,
`--drop-prefix`, scale/split/metrics helpers), `ml/train_phase.py` (`is_validation_game`), `ml/pack_and_prune.py`,
`ml/pack_dataset.py`, `ml/pack_merge.py`, `ml/corpus_audit.py`, `ml/stop_pilot_screen.py` (helpers to mirror;
verdict mapping deliberately NOT copied), `ml/ares_data.py`, `ml/brick_gate.py`, `ml/league_run.py`,
`ml/bundle_vs_network.py`, `ml/comparable.py`, `ml/history_probe.py`, `ml/disk_audit.py`, `ml/tests/*`; Java
read-only: `SelfPlayRunner.java` (matchups/swap/noSwap), `DecisionLogs.java` (`seatOf`: 0/1 = our AGENT position,
3 = league AGENT_V2 member), `NeuralPolicy.java` (`models2`), `OnePlySearch.java` (`valueModel2`,
`valueModel.phase2`, `valueModel.mulligan2`, `strongSeat`; parity sites untouched in this plan),
`AgentDecisionService.java`.

Read-only verification done by this co-planner (no code, ledger, cell, generation or training was written or started;
this file is the only write): `C:/ares/bundles/zero_world/RUN.json` (16 flags = 12 non-model: search=oneply,
symmetric=true, pairs=true, phasePlayout=true, playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117,
determinize=true, determinizeSamples=1, 13 types, sell=false, layout 2026-12a; 4 model-path keys; no generator/
selfplay-only keys; policy `MODEL_INFO` data `C:/ares/pack/world_c8`, prev `C:/ares/runs/zero_cycle8/policy` = 9th
lap); model tree hashes: policy `ac0929a75198bb6f`, value_1 `47408ad3d8dbe26a` (data cycle7, 36000 games, dropped
268, masked_gain 0), value_2 `7cc7ce88f97ffd06` (data cycle8, 36k), value_3 `a84efd15882153b1` (data world_c8,
54k), phase `facae1db0518a6bf`, mulligan `7ea08f1e7264ec3a`; frozen past-self bundle
`C:/ares/bundles/zero_cycle8` exists with all six model dirs complete (`policy` 14 heads + `MODEL_INFO.json` data
`C:/ares/pack/cycle8`, prev `C:/ares/runs/zero_cycle7/policy` = 8th lap + `ce_metrics.json`; `value_1/2/3`, `phase`,
`mulligan` six files each), its `RUN.json` flags are identical to `zero_world` on every non-model key and differ only
in the four model-path keys; model tree hashes: policy `bfd365722a97ce1f`, value_1 `72b4c4eec73fda85` (v_c6, data
cycle6), value_2 `47408ad3d8dbe26a` (= v_c7), value_3 `7cc7ce88f97ffd06` (= v_c8), phase `3b20953ebb906b2f`,
**mulligan `7ea08f1e7264ec3a` byte-identical to `zero_world`'s** (both from `zero_cycle1/mulligan_nomask`; only
policy/phase/value_1/2/3 differ; do NOT assert all six differ); `C:/ares/pack/cycle8/manifest.json` (36 000 games,
2 825 738 raw rows / 2 619 207 kept = 72.76 kept/game; generator `C:\ares\bundles\zero_cycle7`, opponent_bundle
`C:/ares/bundles/zero_cycle6`, matchups `AGENT:AGENT_V2:1`, seed 8201, recipe.set
`["ares.agent.sell=false","ares.selfplay.noSwap=true"]`, seats 0/3, obsSize 1282, hash `bb5a02d3f816b7bb`, 14
types; BUILD_CARD 288 000 raw / 283 311 kept, STOP chosen 50 212 raw / 49 334 kept all count==1, 0 STOP count>=2,
cycle8 BUILD_CARD-only close share 0.121538, all-rows corpus_audit closeShare 0.13596); `C:/ares/pack/world_ps0`
manifest (1 422 675 rows, generator `C:\ares\bundles\zero_cycle8`, matchups `AGENT:AGENT:1`, phaseProfile
`1:0.33,2:0.38,5:0.25,4:0.03,3:0.01` rate 0.7, seed 9201, opponent_bundle `""`, set sell=false, seats 0/1, 1282/hash
`bb5a02d3f816b7bb`; BUILD_CARD 144 000 raw / 141 886 kept, STOP 38 364/37 798 all count==1, 0 STOP count>=2);
lineage history: cycles 2 and 4-8 were asymmetric `--opponent-bundle` league corpora against a frozen previous self
(`cycle{4,5,6,7,8}_gen.log`: models=zero_cycle{k-1}, models2=zero_cycle{k-2}; PLAN_ZERO.md cycle 2 via
`--opponent-bundle`; cycle8 manifest `opponent_bundle zero_cycle6`), the cycle8 corpus `zero_cycle7` vs `zero_cycle6`
trained the cycle8 bricks and the **cycle8-vs-cycle7 link paid +1.4** (4 000 pooled, SE 0.79, below the 3.0 bar,
L747; L752 composition bar 3.3), **+3.35 was the cycle7 link/corpus `cycle7` = `zero_cycle6` vs `zero_cycle5`**
(L746; `cycle7_gen.log`; v_c7 metrics data `C:/ares/pack/cycle7`); early own-play point gains
+11.6/+22/+15.5/+9.7/+3.5/+3.35/+1.4 (win % 61.6/72.2/65.5/59.7/53.5/53.4/51.4, L734/L737/L740/L743/L744/L746/
L747); `zero_world` vs `zero_cycle8` paid **+3.65 pooled over 4 000 games, SE 0.79** (bar 3.3; L749 corrected by
L752) - a modest edge, so the opponent is slightly weaker and trajectories are near-mirror; round-19 filter
`C:/ares/tmp/coplan19/pilot_filter.json` FILTER_REJECT exit 3 (1 001 boundary rows, novelty 1.125x, offline
`M_pilot-M0_vol` R2 -0.003574 CI [-0.004965,-0.002151], AUC -0.000243; no 18k/bundle/cell; free 187.36 GiB);
`D:/ares/tmp/names_2026-12a.json` exists read-only (1282 names: `mc` 87, `extra:round/40` 997,
`hand:cards/10` 1236, `hand:affordable_cards/10` 1255); live packs on C: `cycle8`, `world_ps0`, `seed_zero` + small
rulers `champ1282sp`, `champ12sp`, `served_net1282`; all Stage target paths below absent (`C:/ares/tmp/coplan20`,
`C:/ares/spl/coplan20_league_smoke`, `C:/ares/spl/coplan20_league_pilot`, `C:/ares/spl/coplan20_league18`,
`C:/ares/pack/coplan20_league_pilot`, `C:/ares/pack/league18`, `C:/ares/pack/league18_c8`,
`C:/ares/runs/zero_world_league`, `C:/ares/bundles/zero_world_league`, `C:/ares/tmp/coplan20/league_cell`);
no JVM/cell/training running; **C: ~187.34 GiB free**, 23 GiB RAM, RTX 3070 Ti 8 GiB.

## 1. State read: corrected precedent, exact new information, mechanism, prior

1. **Real best and fixed rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at
   4 000 (mean 100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap
   6.76, L765); served champion 65.3-66.6. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 %
   (L762). Owner constraints unchanged (L769): self-play only; develop as if no stronger teacher exists;
   champion/NETWORK fixed external rulers/diagnostic partners only, no champion/NETWORK games/models/data as
   teacher or corpus; no external-opponent corpora; no hand-written rules deployed (generator-only flags allowed);
   old-vs-new parked; no push to `main`; no served-player edit; never delete models/bundles; keep a pack only while
   a brick of the current best trio/seed trained on it; no D: writes; run `ml/disk_audit.py` before any space
   response. Owner steer after L791/L792: same-data tweaks exhausted; the next primary must **create new
   information** with a real mechanism and a pilot/filter before large spend; no same-data variants unless explicit
   hygiene unlocking a data engine; after two consecutive nulls on the same packs, no new single-brick/same-corpus
   variants.
2. **Round 19 result.** `ares.agent.explore.stop=BUILD_CARD:0.15` implemented/tested; 1 000-game pilot seed 37101
   produced 77 909 rows and 1 001 boundary STOP rows on count>=2 menus (cycle8/world_ps0 had 0), both seats,
   659/1 000 games, state novelty (affordable median 1.125x cycle8), balanced outcomes/close share, audit PASS; the
   offline value pre-screen failed non-degradation vs volume-matched current-cycle8 control (`M_pilot - M0_vol`
   held-out R2 **-0.003574** CI [-0.004965,-0.002151], AUC -0.000243 CI [-0.000946,+0.000472]). Per the locked
   rule: **FILTER_REJECT, no 18k, no merge/train/bundle/gate/cell**; exact pilot pack deleted; free 187.36 GiB.
   This closes only the p=0.15 BUILD_CARD forced-STOP value_1 corpus variant at 1k pilot (METHOD 12).
3. **Precedent corrected: this is one more partial link of the closed own-play/league recipe, not a new kind of
   world.** The zero lineage's "own-play ladder" cycles 2 and 4-8 were themselves **asymmetric
   `--opponent-bundle` league corpora** against a frozen previous self (verified `cycle{4,5,6,7,8}_gen.log`:
   `models=zero_cycle{k-1}` and `models2=zero_cycle{k-2}`, matchups `AGENT:AGENT_V2:1`, `noSwap=true`; PLAN_ZERO.md
   cycle 2 via `--opponent-bundle`; live `cycle8` manifest: generator `C:\ares\bundles\zero_cycle7`, opponent_bundle
   `C:/ares/bundles/zero_cycle6`, matchups `AGENT:AGENT_V2:1`, `noSwap`, seats 0/3). The cycle8 corpus
   (`zero_cycle7` vs `zero_cycle6`) trained the cycle8 bricks; the **cycle8-vs-cycle7 link paid +1.4** (4 000 pooled,
   SE 0.79, below the 3.0 bar, L747; L752: composition-aware bar 3.3), and **+3.35 was the cycle7 link/corpus**
   (`cycle7` = `zero_cycle6` vs `zero_cycle5`, L746). The own-play ladder was declared exhausted at that +1.4.
   Therefore "an opponent distribution the mirror never contains" is deleted: the lineage has used frozen-past-self
   league opponents since cycle 2, and the 36k cycle8 corpus now merged is such a corpus. `zero_world` vs
   `zero_cycle8` measured **+3.65 pooled over 4 000 games, SE 0.79, bar 3.3** (L749 corrected by L752) - a modest
   edge, so the opponent is slightly weaker and the league trajectories are near-mirror games in which `zero_world`
   is modestly ahead, a distribution close to cycle8/mirror. Prior is explicitly **low**.
4. **Exact new information created by this primary (owner protocol).** A **self-play league corpus**: 18 000 new
   games of `zero_world` (seat A, AGENT, deployed flags/layout/sell=false/search oneply) against the frozen past
   self `zero_cycle8` (seat B, AGENT_V2 via `--opponent-bundle`, its own 8-lap policy/phase/value trio/mulligan;
   both zero-lineage self-play, no external opponent, no champion/NETWORK data), generated with
   `--set ares.selfplay.noSwap=true` so seat 0 is always our generator and seat 3 is always the frozen past self.
   New information = **18 000 new self-play trajectories, rows, decisions and outcome margins on disk** (not a
   same-data single-brick tweak on existing packs; L792's RULE ZERO handover explicitly names a league corpus vs a
   frozen past self as an option). What differs from the closed ladder recipe: **only `value_1` is replaced**
   (`v_c7` -> `v_league`; policy/phase/value_2/value_3 kept), **18k games vs the 36k recent links**, generator is the
   **post-world-handover `zero_world` (cycle 9, not a cycle lap)**, the member trains on the merge
   **`league18 + cycle8` = 54 000 games**, and the run is **pilot-filtered offline before scale**. Honest mechanism
   caveat: the observation already includes the opponent's public state, and `zero_cycle8` differs only in policy
   lap 8 vs 9, phase on cycle8 vs world_c8 merge, and value trio {v_c6,v_c7,v_c8} vs {v_c7,v_c8,v_world}; the new
   corpus is only **1/3** of the merge (2/3 is old cycle8, whose corpus already trained `v_c8`), so this is a
   value-freshness/new-league-data merge test for one member, not a mirror-breaking world. The deployed player
   remains unchanged: generator-only `--opponent-bundle`/`noSwap` launch flags; candidate bundle copies
   `zero_world` flags unchanged except model paths and must contain no `opponent_bundle`/`noSwap`/generator keys.
   The primary consumer is `value_1` (`v_league`) trained at the deployed recipe (all seats; 268 `--drop-prefix`
   parity, NOT true hand mask) on observation + final margin; it sees new opponent-conditioned rows/outcomes, not a
   new label type.
5. **Closest positive/negative precedents beside it and why this pilot is still next.** Positive: world hand-over
   +3.65 pooled (L749, 4k pooled; then world2/world3/world4 decayed/regressed -4.12/+1.2/-2.8, L758, sign-audit
   L761); own-play ladder point gains +11.6/+22/+15.5/+9.7/+3.5/+3.35 then **+1.4 and exhausted** (L747); the
   lineage's best `zero_world` already contains a league-trained member `v_c8`. Negative: contested-economy league
   vs the served champion null 49.64 % clean seat-0 (L764/L766; champion data forbidden L769); policy-only value
   corpora 47.94/49.29 % (L774/L775); row weighting NO-GO (L780); history/sequence representation NO-GO (L771/
   L776); listwise policy distillation NO_GO (L791); four single-brick true-mask nulls 48.33/49.34/48.62/51.01
   (L787-790); forced-STOP exploration value pilot FILTER_REJECT (L792); METHOD 22: per-decision noise destroys
   coherence, a style/opponent-level variation is the right unit. The same mechanism kind "more/different self-play
   rows for one value member on a cycle8 merge" has mostly not paid except the world hand-over, which merged a
   designed distribution shift and rebuilt member + phase + policy as a cycle. Still chosen as the next **pilot**
   because it creates genuinely new data on disk within the owner's constraints, is cheap to pilot (1 000 games
   ~5.4 min, ~1.5 GiB raw deleted at pack; offline screen ~3 min), uses existing tested generator/instruments with
   no Java change, and is a named option in L792's handover; prior **low**, and a NULL/REJECT is a plausible outcome.
6. **Why not the other candidates now (ranked alternatives in §2).** Quality stop labels: directly targets the live
   stop gate, but current policy stop_rate is 0 on count>=2 card menus in round-18 TEST (parent/CE stop_rate 0; only
   count=1 STOP-only menus), the old critic stop gate was worse than policy stop (-2.5/-3 pts, L95), search-based
   "advantages" are the V fixed point (METHOD 17), and true paired counterfactual outcomes are expensive/noisy
   (world sd ~20-25 pts, low-K reliability failures L583/L615). It needs a new label design + stability/gap pilot;
   not a safe 2-4 h first spend. Search-amplified teacher: all amplifiers null as deployed players
   (determinizeSamples=4 58.64, pairsTop=3 50.51, bluePairs 49.79, corpPlayout 48.45, playoutExtra 58.43;
   L768/L773/L778/L784) with no teacher-quality evidence; round 18 distillation failed. Search parity cleanup:
   real code inconsistency (five inner-rank sites plain logit vs symmetricScore/valueAt, bestOfStop scale, duplicate
   choosePayment call), but behaviour-only (METHOD 1), no measured play deficit, and the owner requires the primary
   to create new information unless hygiene unlocks a data engine; this league generator does not use those inner
   completions as labels, so parity is a separate signed Java cleanup, not primary. Coherent all-member true mask /
   Stage 4b recurrence / owner-constraint change remain deferred with prior low after direct negatives.

## 2. Recommendation and ranked alternatives

**Primary (Stages 0-4, ~4-4.75 h including full corpus and one 4k cell; first go/no-go at Stage 2 pilot filter
~1:15-1:30): a 1 000-game self-play league pilot `zero_world` vs frozen `zero_cycle8` (`--opponent-bundle`,
`noSwap=true`) with a new pre-registered `ml/league_pilot_screen.py` liveness + distribution-sanity + outcome +
offline value pre-screen filter; only on PASS generate the 18 000-game league corpus, pack/audit, merge with cycle8,
train ONE `value_1` member `v_league` at the deployed recipe, build bundle `zero_world_league`, gate COMPARABLE
cycle 9 mask 268, and run one locked 4 000-game pooled one-brick swap cell vs `zero_world` (PASS >=52.0 % & CI low
>50.0; NULL <51.5; band repeat fresh seed). No bundle/gate/cell before Stage 2 filter PASS.** This is honestly
labelled as **one more partial link of the closed own-play/league generator recipe** (new data on disk, value_1
only, 18k, post-world generator, pilot-filtered), prior **low**.

| # | spend | mechanism / evidence / prior | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Self-play league corpus vs frozen past self `zero_cycle8`, pilot-filtered, one `value_1` member (THIS PLAN)** | 18 000 new self-play games `zero_world` seat A (AGENT) vs frozen `zero_cycle8` seat B (AGENT_V2 via `--opponent-bundle`, `noSwap=true`, distinct 8-lap policy/phase/value trio; both zero-lineage self-play; no champion/NETWORK data). Same generator recipe as the closed own-play/league ladder (cycles 2 and 4-8 were `--opponent-bundle` league corpora vs a frozen previous self; cycle8 corpus `zero_cycle7` vs `zero_cycle6`; last cycle8 link +1.4 < 3.0, L747); the variant is new data on disk + only `value_1` replaced (`v_c7`->`v_league`, 18k vs 36k, post-world generator zero_world, merge league18+cycle8 = 54k, pilot-filtered). Deployed recipe all-seat parity (268 `--drop-prefix` caveat, not true mask). Pilot tests liveness/seats/outcome denominators, non-duplicate distribution sanity, and offline non-degradation vs volume-matched current cycle8 rows. Prior **low** (cycle8 league link +1.4 below bar/exhausted; world decayed/regressed; contested-economy vs champion null and forbidden; only world hand-over paid and rebuilt all bricks). | Stages 0-2 ~1:15-1:30 incl. pilot (~5.4 min, raw ~1.5 GiB deleted by packer; pack ~0.4 GiB deleted after archive; offline screen ~3 min); on PASS 18k ~97 min at ~3.1 games/s, raw ~27 GiB deleted by packer, pack ~7 GiB (~6.8); merge temp ~20.2 GiB created/deleted; train ~3 min; gate+cell ~30-35 min; total ~4-4.75 h; full box 7 h incl. confirm+anchors if PASS. | **PRIMARY.** First go/no-go = Stage 2 filter PASS (~1:15-1:30). Full corpus only if filter PASS and elapsed <=2:10. PASS cell >=52.0 & CI low >50.0; NULL <51.5 closes this league corpus variant (zero_world vs zero_cycle8, 18k seed38102, merged cycle8, v_league seed1, value_1 on zero_world); band repeat seed38104 combined 8k. No opponent shopping after NULL/REJECT. |
| **2** | **Quality stop labels for a policy/stop head (fresh signed plan; NOT raw forced STOP imitation)** | Directly addresses the live policy STOP gate, but no measured stop headroom yet: parent/CE stop_rate 0 on count>=2 card menus in round 18 TEST; old critic stop gate worse than policy stop (L95); search-consistent labels are V fixed point; paired counterfactual worlds noisy (L583/L615). Needs new label protocol (advantage-filtered/search-consistent or paired worlds) with stability/gap-vs-noise pilot and offline policy-head screen. | ~1-2 h pilot design+gen RANKING corpus (~1k games 5 min, raw ~1.5 GiB) + offline screen; full corpus + one-brick policy swap cell later; paired worlds much more expensive. | Named next alternative; not this plan. Prior low-moderate; requires its own signed pilot/filter before any cell. |
| **3** | **Search-amplified teacher corpus (one amplifier as LABEL teacher, not deployed player)** | Amplifiers null as deployed players (determinizeSamples=4 58.64 L768, pairsTop=3 50.51 L778, bluePairs 49.79 L784, corpPlayout 48.45 L773, playoutExtra 58.43 L768); teacher must be better, not only different; round-18 listwise NO_GO L791. | 1k pilot divergence/audit/liveness ~10-15 min, offline policy/value screen ~30 min; 18k + cell ~3 h+ if teacher-quality pre-screen passes. | Named next alternative; prior low. No 40 GiB on an unvalidated teacher. |
| **4** | **Search parity/consistency Java cleanup** | Real code debt: inner rankers `choosePayment` line 2049, `scoreBuildWith` line 2236, `rankBlueSlot` line 2270, `chooseCorporation` line 2362, `applyOfferedCorporation` line 3211 use plain `logit(me)` while main afterstate candidates use `symmetricScore`/`valueAt`; `bestOfStop` raw logit vs symmetric candidates (RANKING scale caveat; not live for action choice, tied to junkMargin); duplicate `choosePayment` call in `AgentDecisionService.playBuildCard`. Behaviour-only (METHOD 1), no measured deficit, search flags repeatedly null. | Own signed Java design/tests + 20-game preflight <=2.5x + one-seat 4k cell ~2-3 h, 0 generation. | Not primary; separate signed cleanup, useful before any future teacher/distillation corpus that relies on inner completions. Low prior as strength. |
| **5** | **Paired counterfactual stop/act labels / value distillation from stronger search** | Clean causal labels in shared worlds, but world noise high (old K=10 argmax agreement 39.6 %, L615; sd ~20-25 pts); value distillation from search scores is same-V fixed point unless a measured stronger teacher exists (none). | Days of compute unless a cheap stability pre-screen passes; separate signed plan. | Deferred until a stability/gap-vs-noise pre-screen succeeds. |
| **6** | **Coherent all-member true mask / Stage 4b stateful recurrence / owner constraint change** | Four single-brick true-mask nulls (48.33/49.34/48.62/51.01, L787-790); coherent mask needs fresh 36k regen (~3-4 h, 40-50 GiB) and low prior; recurrence direct negatives L771/L776 and multi-day Java; new teacher/data/ruler needs explicit owner sign and cost (L769 stands). | >5-6 h + disk or multi-day; explicit proposal. | Deferred; never present closure as endpoint. |

Other checks: the primary deliberately reuses the closed own-play/league **generator recipe** only as a new-data
pilot variant (value_1 only, 18k, post-world generator, merge league18+cycle8, offline pilot filter) under the
owner's new-data steer and L792's named handover; the closed ladder was exhausted at +1.4 (L747), so prior is low
and a NULL/REJECT is plausible. No other closed/null lever is recycled (PS-0 world, contested-economy, target-clip,
junkMargin, mulligan, card rotation, determinize/playout/pairsTop/bluePairs/corpPlayout, history delta, K16
sequence, row weighting, action-token/set-encoder/per-type, policy CE lap/donor, listwise distill, single-brick
true masks, sequential ruler, forced-STOP exploration p=0.15, raw forced-STOP imitation). No Java code change is
proposed; `--opponent-bundle`/`noSwap` path is existing and tested. No champion/NETWORK teacher/data/corpus.

## 3. Locked primary design

### 3.1 Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB (expected ~187.34 GiB; live packs cycle8 13.5, world_ps0 6.9,
  seed_zero 8.6 + small rulers; no deletion now; no D: writes). Confirm absent: `C:/ares/tmp/coplan20`,
  `C:/ares/spl/coplan20_league_smoke`, `C:/ares/spl/coplan20_league_pilot`, `C:/ares/spl/coplan20_league18`,
  `C:/ares/pack/coplan20_league_pilot`, `C:/ares/pack/league18`, `C:/ares/pack/league18_c8`,
  `C:/ares/runs/zero_world_league`, `C:/ares/bundles/zero_world_league`, `C:/ares/tmp/coplan20/league_cell`;
  create `C:/ares/tmp/coplan20` only after absence and record plan clock origin in
  `C:/ares/tmp/coplan20/plan_start.txt`. **Assert each target path absent immediately before every writing tool**
  (especially `pack_dataset`/`pack_and_prune`, which use `os.makedirs(exist_ok=True)` and do not refuse an existing
  pack output; `train_value`, copy/bundle, merge, cell).
- Confirm `zero_world` RUN flags (12 non-model + 4 model paths)/13 types/layout/sell=false and model tree hashes
  above; zero_world RUN contains no generator-only keys (`explore*`, `buildAlways`, `prefer*`, `phaseProfile*`,
  `planRandom/planNudges`, `generation.*`, `pressBlueActions`, `opponent_bundle`, `noSwap`).
- Confirm frozen past self `C:/ares/bundles/zero_cycle8/{RUN.json,models/*}`: RUN flags identical to `zero_world`
  on all non-model keys, differing only in the four model-path keys; all six model dirs complete; policy
  `MODEL_INFO` chain 8 laps data `C:/ares/pack/cycle8` prev `.../zero_cycle7/policy` (distinct from zero_world's 9
  laps/world_c8); record model tree hashes: policy `bfd365722a97ce1f`, value_1 `72b4c4eec73fda85` (v_c6, cycle6),
  value_2 `47408ad3d8dbe26a` (=v_c7), value_3 `7cc7ce88f97ffd06` (=v_c8), phase `3b20953ebb906b2f`, **mulligan
  `7ea08f1e7264ec3a` byte-identical to zero_world's** (shared `zero_cycle1/mulligan_nomask`). Only
  policy/phase/value_1/2/3 differ; do NOT assert all six differ. Opponent bundle is zero-lineage self-play, no
  champion/NETWORK/old-line data.
- Confirm `cycle8` and `world_ps0` manifests/recipes/row counts/seats (`cycle8`: generator `zero_cycle7`,
  opponent_bundle `zero_cycle6`, matchups `AGENT:AGENT_V2:1`, recipe.set
  `["ares.agent.sell=false","ares.selfplay.noSwap=true"]`, seats 0/3, 2 825 738 raw / 2 619 207 kept = 72.76
  kept/game, 288 000 raw BUILD_CARD / 283 311 kept, STOP-chosen count>=2 0; `world_ps0`: generator `zero_cycle8`,
  `AGENT:AGENT:1`, phaseProfile `1:0.33,2:0.38,5:0.25,4:0.03,3:0.01` rate 0.7, seed 9201, opponent_bundle `""`,
  set sell=false, seats 0/1, 1 422 675 raw / 141 886 kept BUILD_CARD, STOP count>=2 0, 1282/hash
  `bb5a02d3f816b7bb`); record all counts raw+kept/per-seat and the cycle8 all-14-types-kept close-share reference
  to `C:/ares/tmp/coplan20/preflight.json`. Confirm baselines 58.6 % vs NETWORK 4k seed 18101 (L762), 43.24 % vs
  `champion_nosell_l5` 4k/dir (L765), cell SE ~0.79 at 4k. Read round-19 `pilot_filter.json` exit 3 as context (not
  a pack/data source).
- Java unchanged: verify `target/classes` exists from round-19 build and run
  `mvn -s .mvn/settings.xml -q -DskipTests compile` exit 0 (no source edits; no pom/system.properties change).
  Run existing Python tests (must pass): `py -3 ml/tests/test_hand_mask.py`, `test_pack_merge.py`,
  `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_stop_pilot_screen.py` (under `ml/tests/`). No
  JVM/cell/training running. No owner question: L769 governs; both seats are zero-lineage self-play.

### 3.2 Stage 1 - new Python league pilot screen + tests (~0:15-1:00; no generation/cell yet)

#### 3.2a New analysis-only script `ml/league_pilot_screen.py` and `ml/tests/test_league_pilot_screen.py`

No Java change. Implement a new analysis script (no training output models exported; writes JSON/log only; `--out`
refuses existing preserving sentinel; mirrors `ml/stop_pilot_screen.py`'s tested offline pre-screen/scaling/split/
bootstrap helpers where appropriate, but **implements its own exit/verdict mapping**, because
`stop_pilot_screen.verdict_from_checks` maps all stats failures to exit 3 while this plan requires liveness/seat/
overlap failures to be VOID exit 1). Locked CLI:
```
py -3 ml/league_pilot_screen.py --pilot-pack C:/ares/pack/coplan20_league_pilot --cycle8-pack C:/ares/pack/cycle8 --names D:/ares/tmp/names_2026-12a.json --out C:/ares/tmp/coplan20/pilot_filter.json --bootstrap 4000 --seed 38101 --base-rows 300000 --epochs 1 --device auto
```
and the same script with `--pilot-pack C:/ares/pack/league18 --out C:/ares/tmp/coplan20/full_stats.json
--stats-only --seed 38102` for the full corpus (stats checks only, no torch import/training; returns PASS_STATS
exit 0 or FILTER_REJECT exit 3). It reads packed rows via `ml/ares_data.py` (`open_packed_type`/`keep` mask) across
all manifest types; all statistics reported on **kept** rows and separately all-raw; **seats are never assumed**
(record observed seats; league pilot/full expected exactly {0,3} under AGENT:AGENT_V2 + noSwap; cycle8 reference
observed 0/3). Checks and reported numbers:
1. **Liveness/integrity/expected-count/seat structure (VOID class if violated except quality checks):** total
   kept/all rows per type and total; distinct kept games; expected distinct kept games (script/shell: smoke 20,
   pilot 1 000, full 18 000); kept rows per game (pilot require total kept **>=55 000** OR kept/game **>=60**;
   full require **>=1 050 000** total kept OR kept/game >=60; expected pilot ~73k kept, full ~1.31M kept at 72.76
   kept/game); observed seats required **exactly {0,3}** both present, each seat share of kept rows in
   **[0.35, 0.65]**, per-seat kept >= **20 000** pilot / **>=400 000** full (expected ~655k/seat); 14 types present;
   obsSize 1282 and observationHash `bb5a02d3f816b7bb` equal to cycle8 (record; mismatch => VOID); record per-type
   raw and kept rows. Assert pilot game-id set disjoint from cycle8 game-id set (`assert_disjoint`, overlap =>
   VOID); record distinct-game counts and per-game kept-rate.
2. **Distribution-sanity check + opponent-divergence readout (kept rows only):** candidate chosen ids from packed
   `cids` via `offsets + chosen` (packed candidates are unpadded; validate `count>0`, `0 <= chosen < count`, flat
   index inside offsets range, mirror `row_chosen_ids`); PICK_PHASE ids are candidate ids (phases 1..5), support =
   union of observed ids across the compared subsets; `TVD(p,q) = 0.5 * sum_i |p_i - q_i|` over that support;
   report exact row denominators/subsets (pilot kept seat0 vs pilot kept seat3; pilot kept seat0 vs cycle8 kept
   seat0) and each subset's chosen-id histogram. Report opponent-divergence readout: PICK_PHASE TVD(seat0,seat3),
   BUILD_CARD chosen-id distribution/TVD and STOP-id (65535) share per seat (pilot and cycle8), per-seat top chosen
   ids, as mechanism-liveness evidence (not a strength claim). Public-feature quantiles on kept seat-0 rows vs
   cycle8 kept seat-0 rows using names indices `mc` (87), `hand:cards/10` (1236), `hand:affordable_cards/10`
   (1255), `extra:round/40` (997): use exact numpy convention (`median = np.median(float64 column)`,
   `p90 = np.percentile(..., 90, method="linear")`, mean float64; record); report raw and kept separately. **Hard
   shift sanity (non-duplicate only, not a strength claim):** at least one of (a) any of the four feature median
   ratios pilot/cycle8 outside **[0.98, 1.02]**, (b) PICK_PHASE TVD(seat0,seat3) >= **0.02**, (c) PICK_PHASE
   TVD(pilot seat0, cycle8 seat0) >= **0.02**. Note the median-ratio band is near-always satisfied by
   discretization; this gate is only a non-duplicate sanity alongside the bundle-hash proof.
3. **Outcome/label health (non-degeneracy; exact denominators):** compute over **all kept rows across all 14
   types** (overall and per seat; raw reported separately), and compute the cycle8 reference with the **identical
   all-14-types-kept convention** (do NOT use the BUILD_CARD-only 0.121538 or corpus_audit all-rows 0.13596
   numbers interchangeably; report numerator/denominator for both pilot and reference). Pilot seat-0 outcome mean
   in **[0.30, 0.70]** and seat-3 outcome mean in **[0.30, 0.70]**; all outcome/margin values finite; report
   margin mean/sd overall/per seat; close share `|margin| <= 5` (all kept 14 types) >= **0.5 x** cycle8 reference
   close share computed identically all-kept-14-types.
4. **Cheap offline value pre-screen (game-disjoint held-out; exact formulas; all 14 types kept rows; mirrors
   stop_pilot_screen.py helpers):**
   - Fixed game split: cycle8 val games = `train_phase.is_validation_game(game,0.1)` (same convention as v_c8;
     assert train/val game sets disjoint, disjoint from all pilot games); cycle8 train rows = complement. Pilot
     games split deterministically by `uint64(game)*2654435761 % 1000 < 200` = pilot-eval (~20 %), rest pilot-train
     (~80 %); assert no pilot game in cycle8; require `N_pilot_train > 0`.
   - Shared scaling `max99` fit on the base cycle8-train row sample (deterministic **200 000-row** sample of
     cycle8 train rows, seed 38101, no val/pilot); target `clip(margin/20,-3,3)`; architecture `ValueNet` hidden
     `[512,256]`, Adam lr 1e-3 wd 1e-3 batch 4096, **1 epoch**, seed 1, cuda if available else cpu, finite
     assertions; all arms share exact base rows, split, target, scaling, seed/order.
   - Arms: `M0` = deterministic base **300 000** kept cycle8-train rows (seed 38101); `M0_vol` = `M0` + **an
     equal count of row-disjoint cycle8-train rows** (volume-matched to `N_pilot_train` rows; exclude base and val;
     deterministic sampling without replacement; assert exact size equality and disjointness from base/val);
     `M_pilot` = `M0` + **all pilot-train kept rows across all 14 types** (row count exactly equal to `M0_vol`
     extra); no cycle8-val rows in any training arm.
   - Evaluate all arms on fixed held-out cycle8 validation rows (deterministic **100 000-row** sample of kept
     cycle8-val rows across all types, seed **38102**, report denominator) with R2 and AUC (train_phase/
     history_probe/train_value metric helpers), paired game-clustered bootstrap `B=4000` seed 38101 for
     `M_pilot - M0_vol` and `M_pilot - M0`; report estimates and percentile 95 % CIs; **only `M0_vol` gated**;
     report `M_pilot - M0` positive direction but do not gate it. **League slice** = all kept pilot-eval rows
     across all 14 types (expected ~14.5k): require row count >= **1 000**, predictions finite, prediction std >
     1e-4, and MAE ratio = `mean|y - pred|` on pilot-eval / `mean|y - pred|` on cycle8-val of `M_pilot`, in the
     **clipped target units** `y = clip(margin/20,-3,3)`, <= **2.0** (report exact numerators/denominators).
   - **Pre-registered GO/REJECT rule (offline fit cannot order play, L524/L668; no positive-gain bar imposed, only
     non-degradation vs volume-matched current-cycle8 control and non-pathological league slice):** **GO iff
     ALL**: liveness/seats/expected counts/disjoint tests pass; outcome/close checks; shift sanity; separate shell
     `corpus_audit.py --base cycle8` exit 0; offline `M_pilot - M0_vol` R2 >= **-0.002** AND AUC >= **-0.001**
     with paired 95 % CI low R2 >= **-0.003** and AUC >= **-0.002**; league slice >= 1 000 rows, finite,
     std>1e-4, MAE ratio <=2.0.
   - **Exit/verdict mapping (new code; tests must pin):** implementation/crash/format/liveness/seat/expected-count/
     overlap/refusal failures => **VOID exit 1** (fix/rerun identical config; do NOT silently label as
     FILTER_REJECT); only outcome/close/shift/league-slice/offline bars (or `corpus_audit` reject) => **FILTER
     REJECT exit 3**; PASS => **exit 0**; `--stats-only` => **PASS_STATS exit 0** or **FILTER_REJECT exit 3**
     with no torch import/training; `--out` existing => refusal preserving sentinel. (Do not copy
     stop_pilot_screen's mapping of all stats failures to exit 3.)
   - Unit tests `ml/tests/test_league_pilot_screen.py` (must pass; no mocking/Assumptions skip): kept/all-type &
     seat-share & expected-floor math; chosen-id extraction via offsets+chosen bounds checks and TVD known values
     (identical/orthogonal/phases union) ; feature indices 87/997/1236/1255 and quantile convention; shift truth
     table; disjoint split/no-overlap/refusal; deterministic volume-matched extra exact size and disjointness from
     base+val; outcome/close-share all-14-types-kept denominators incl. cycle8 identical convention; offline arms
     exact extra counts/finite metrics/league-slice formulas and MAE ratio clipped units; stats-only skips
     training/torch; truth table VOID vs FILTER_REJECT vs PASS (and stats-only PASS_STATS/REJECT); `--out` exists
     refusal preserving sentinel; small synthetic **CPU/GPU smoke (<10 s)** trains all arms with finite metrics.
     Existing suites (`test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py`,
     `test_stop_pilot_screen.py`) also pass.

### 3.3 Stage 2 - cheap 20-game smoke + 1 000-game league pilot and filter BEFORE any full corpus (~1:00-1:25)

Run sequentially on C:, no cell/training concurrently, archive logs/JSONs under `C:/ares/tmp/coplan20/`; delete
exact smoke/pilot paths only after checks as stated; assert outputs absent immediately before each command.

1. **20-game smoke** (seed 38100, 4 threads, ~10-20 s; raw <0.1 GiB; assert out absent):
```
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan20_league_smoke --games 20 --games-per-chunk 20 --matchups AGENT:AGENT_V2:1 --threads 4 --max-rows-per-game-type 8 --bundle C:/ares/bundles/zero_world --opponent-bundle C:/ares/bundles/zero_cycle8 --seed 38100 --set ares.selfplay.noSwap=true
```
Save `smoke.log`. Require exit 0, 20/20 0 failed, `[SEARCH] one-ply on`, `[POLICY] models=14`, obs 1282,
recipe generator absolute `C:\ares\bundles\zero_world`, recipe `opponent_bundle == "C:/ares/bundles/zero_cycle8"`,
matchups `AGENT:AGENT_V2:1`, `recipe.set == ["ares.selfplay.noSwap=true"]` (exact only set entry), seed/max_rows 8
exact, no other generator perturbation keys (zero_world RUN no generator flags asserted Stage 0), and log proves
the opponent model is live: `[CONFIG] ares.agent.models2=C:/ares/bundles/zero_cycle8/models/policy` (or `[POLICY]
models=14 ... strong=14 from ...zero_cycle8...`), `[CONFIG] ares.selfplay.noSwap=true`. Read raw smoke chunk(s)
with `ares_data.read_decisions` **before deleting smoke** (smoke is not packed): rows>0, distinct kept games ==
**20**, seats observed **exactly {0,3}** both present, obs 1282/hash check, chosen indices valid/bounds-checked; if
seats wrong (noSwap broken), 0 rows, missing models2/noSwap config -> VOID implementation/preflight, not a null.
Archive `smoke_audit.json`; delete ONLY exact `C:/ares/spl/coplan20_league_smoke` after verify.
2. **1 000-game pilot** (seed 38101, 14 threads, ~5.4 min; raw ~1.5 GiB; target absent; `check_space` needs
   1000*2.2 MiB + 25 GiB + 2 GiB ≈ 29.2 GiB; free ~187 GiB):
```
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan20_league_pilot --games 1000 --games-per-chunk 250 --matchups AGENT:AGENT_V2:1 --threads 14 --max-rows-per-game-type 8 --megabytes-per-game 2.2 --bundle C:/ares/bundles/zero_world --opponent-bundle C:/ares/bundles/zero_cycle8 --seed 38101 --set ares.selfplay.noSwap=true
```
Save `pilot_gen.log`; require 1000/1000 0 failed, startup one-ply/POLICY models=14/opponent-live config proof/obs 1282,
recipe exact generator/opponent_bundle/matchups/seed/max_rows/set, no other perturbations; record summary/rows.
**Packing order (exact):** raw log/recipe check first, then assert pack out absent and pack with:
`py -3 ml/pack_and_prune.py --data C:/ares/spl/coplan20_league_pilot --out C:/ares/pack/coplan20_league_pilot --candidates --space-ratio 0.4`
(log `pilot_pack.log`; tool deletes raw only after packer exit 0 + readable manifest + rows>0; on failure raw
kept/nonzero). All corpus statistics/filter run on the **packed** pilot rows after pack (pack -> packed audit ->
screen). If pilot is rejected/abandoned before packing, archive logs/summary/recipe and delete exact raw
`C:/ares/spl/coplan20_league_pilot`; if `pack_and_prune` fails and repair is abandoned, archive failure then
delete exact raw path.
3. **Pilot filter (all must pass before 18k):**
   - `py -3 ml/corpus_audit.py --pack C:/ares/pack/coplan20_league_pilot --base C:/ares/pack/cycle8 --json-out C:/ares/tmp/coplan20/pilot_corpus_audit.json` exit 0.
   - locked `league_pilot_screen.py` command from §3.2a (~3 min / round-19 style 177 s) exit 0 + logged JSON;
     inspect all checks true, distinct kept games == 1 000, total kept >=55 000 (or kept/game >=60), seats exactly
     {0,3} with shares in [0.35,0.65] and per-seat >=20 000, outcome means both seats [0.30,0.70] and close share
     >=0.5x cycle8 identical all-14-kept-types reference, shift sanity true, offline `M_pilot - M0_vol` R2 >=
     -0.002/AUC >= -0.001 and CI lows >= -0.003/-0.002, league slice >=1 000 finite std>1e-4 MAE ratio <=2.0 in
     clipped target units.
   - **Liveness/crash/format/seat/expected-count/overlap failure = VOID exit 1** fix/rerun identical config;
     **audit/outcome/shift/league-slice/offline failure = FILTER REJECT exit 3**: no 18 000-game corpus, record
     exact failed criterion, archive logs/JSONs and **delete exact pilot pack `C:/ares/pack/coplan20_league_pilot`**
     (raw already deleted by packer); next steps §6. On **PASS**: archive `pilot_gen.log`, `pilot_pack.log`,
     audit/corpus/filter JSONs; **delete exact pilot pack `C:/ares/pack/coplan20_league_pilot`** after archive
     (not provenance; full corpus is evidence). Do not leave the pilot on disk on PASS or REJECT.
   - **Clock rule (one consistent rule):** declared box is **7 h total for Stages 0-4 + confirm/anchors if PASS**;
     start the 18 000-game generation **only if filter PASS and elapsed <= 2:10 from plan_start**; if PASS occurs
     after 2:10, stop after recording pilot GO and hand the full corpus to the next signed step (do not start a
     ~2 h generation with insufficient box). Nominal Stage 2 ends ~1:25 (pilot ~5.4 min + pack + audit + ~3 min
     pre-screen).

### 3.4 Stage 3 - full 18 000-game league corpus, pack, audit (~1:25-3:35)

Preflight: assert `C:/ares/spl/coplan20_league18`, `C:/ares/pack/league18` absent immediately before run; record
free (expected ~187 GiB; `gen_corpus.check_space` needs 18 000*2.2 MiB ≈ 38.7 GiB + 25 GiB floor + 2 GiB ≈
**65.7 GiB**; require free >=67 GiB; if refused run `disk_audit` first); no cell/training/JVM. Locked command (C:
only; seed 38102; exact generator/opponent/noSwap; AGENT:AGENT_V2 self-play vs frozen zero_cycle8):
```
py -3 ml/gen_corpus.py --out C:/ares/spl/coplan20_league18 --games 18000 --games-per-chunk 500 --matchups AGENT:AGENT_V2:1 --threads 14 --max-rows-per-game-type 8 --megabytes-per-game 2.2 --bundle C:/ares/bundles/zero_world --opponent-bundle C:/ares/bundles/zero_cycle8 --seed 38102 --set ares.selfplay.noSwap=true
```
Save `full_gen.log`; expected ~95-100 min at ~3.1 games/s, raw ~27 GiB (round18 5.975 GiB/4k), pack ~7 GiB
(~6.8). Required: exit 0, summary 18 000/18 000 0 failed, 36 chunks/type + RANKING sidecars, recipe generator
`C:\ares\bundles\zero_world`, `opponent_bundle == "C:/ares/bundles/zero_cycle8"`, matchups `AGENT:AGENT_V2:1`, seed
38102, max_rows 8, `recipe.set == ["ares.selfplay.noSwap=true"]`, no other generator perturbation; log
`[SEARCH] one-ply on`, `[POLICY] models=14`, opponent models2/noSwap config proof, obs 1282. On pre-pack
rejection/crash/abandonment: archive log/recipe/summary, delete **exact raw `C:/ares/spl/coplan20_league18`** (verify
path) rather than leave ~27 GiB orphaned; fix/rerun only for VOID. Pack (assert pack out absent before):
`py -3 ml/pack_and_prune.py --data C:/ares/spl/coplan20_league18 --out C:/ares/pack/league18 --candidates --space-ratio 0.4`
(log `full_pack.log`); require exit 0, manifest readable nonzero, obsSize 1282/hash `bb5a02d3f816b7bb`, 14 types,
recipe preserved/exact (generator, opponent_bundle, matchups, seed 38102, set), raw deleted by tool (27 GiB
freed); archive manifest/recipe/summary. **Packed audit after pack:** run
`ml/corpus_audit.py --pack C:/ares/pack/league18 --base C:/ares/pack/cycle8 --json-out C:/ares/tmp/coplan20/full_corpus_audit.json`
exit 0 and full-corpus checks via `league_pilot_screen.py --pilot-pack C:/ares/pack/league18 --cycle8-pack
C:/ares/pack/cycle8 --names D:/ares/tmp/names_2026-12a.json --out C:/ares/tmp/coplan20/full_stats.json
--stats-only --seed 38102`: distinct kept games **== 18 000** (read from labels; mismatch => VOID/failure no
merge); **total kept rows >=1 050 000** (or kept/game >=60; expected ~1.31M kept at ~72.76/game), observed seats
**exactly {0,3}**, each seat share in **[0.35,0.65]** and **>=400 000 rows** (expected ~655k/seat), 14 types,
outcome means both seats in **[0.30,0.70]**, close share all-kept-14-types >=0.5x cycle8 identical reference,
shift sanity true, labels finite, games disjoint from cycle8; **PASS_STATS exit 0** required. **Any full-corpus
audit/stat failure: no merge/training; archive finding, delete exact `C:/ares/pack/league18` pack after archive
(experiment with no brick), free restored.** Record C: free ~180 GiB after pack.

### 3.5 Stage 4 - temp merge, value_1 member, bundle, gate, locked cell, anchors (~3:35-4:45; 7 h box end)

1. **Temp mix + train member** (`v_league`, deployed value recipe seed 1): assert `C:/ares/pack/league18_c8`,
   `C:/ares/runs/zero_world_league/v_league` absent immediately before; snapshot input pack manifests/bytes to
   `C:/ares/tmp/coplan20/input_packs_pre.json`; merge (never `--overwrite`; `pack_merge` refuses existing out and
   checks obsSize/hash/layout/free `needed*1.1`):
```
py -3 ml/pack_merge.py --packs C:/ares/pack/league18,C:/ares/pack/cycle8 --out C:/ares/pack/league18_c8
```
   Log `merge_league18_c8.log`; require merged=true, both absolute sources, obsSize 1282, observation hash
   `bb5a02d3f816b7bb`, rows sum, 14 types, inputs unchanged; archive manifest; temp ~20.2 GiB C:-only (cycle8 ~13.5
   + league18 ~6.8), deleted after member export/verify (inputs untouched; `comparable`/gate read
   `train_metrics.json` strings only, so deleting temp `league18_c8` after export/verify before gate/bundle is safe).
```
py -3 ml/train_value.py --packed C:/ares/pack/league18_c8 --out C:/ares/runs/zero_world_league/v_league --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1
```
   Save `train_v_league.log`. Require exit 0; metrics `data="C:/ares/pack/league18_c8"`, **`games=54000` exact
   distinct-game count** (verify exact distinct count and game IDs disjoint across packs; mismatch => VOID),
   `rows_train`/`rows_val` sum of inputs (record exact), `dropped_columns=268`, `masked_gain<=1e-6`, config
   epochs4/batch4096/lr1e-3/wd1e-3/seed1/rows0/max99/clip40, finite best_epoch/val_r2/auc with `val_r2>0` sanity;
   exported model 1282 wide hidden [512,256], weightsCount 791045, weights hash distinct from
   v_c7/v_c8/v_world/all run models; `w1` zero on 268 appended hand cols and export checks pass. **Mask caveat:**
   `--drop-prefix cards:in_my_hand_` (268) is the deployed recipe and matches gate 268, but leaves the 268 V2
   hand-identity columns `hand:*_hand` 421..688 alive — the known Review 46 defect, intentionally not fixed here to
   keep one treatment and gate parity; do **not** call it a true hand mask. No `--extra-mask`, no true-mask
   retrain. **Seat caveat:** deployed recipe trains on all recorded seats (both zero-lineage self-play players;
   generator zero_world + frozen zero_cycle8; no external data/teacher); `--seat 0` is NOT used here to preserve
   recipe/gate comparability with v_c8/v_world (both trained on all seats of their packs). Crash/nonfinite/wrong
   counts/mask/export = **VOID** (fix/rerun identical config; never overwrite existing out). Genuine `val_r2<=0` =
   scientific NO-GO without cell (record metrics; archive then delete temp mix and new pack after verdict; v_league
   run kept). After successful export/verify: archive and delete **only exact temp mix `C:/ares/pack/league18_c8`**
   (mix whose member exists; L521), record free restored ~180 GiB.
2. **Bundle** `C:/ares/bundles/zero_world_league`: assert absent; fresh copy of `zero_world`, replace ONLY the six
   files of `models/value_1` from `v_league` (assert exactly `history.json`,`model.json`,`model.pt`,
   `reference.json`,`train_metrics.json`,`weights.bin`, no stale); update ALL **four** model-path flags to own new
   bundle paths (`ares.agent.models`, `ares.agent.valueModel`, `ares.agent.valueModel.phase`,
   `ares.agent.valueModel.mulligan`); `built_from.value[0]` -> `C:/ares/runs/zero_world_league/v_league`; preserve
   `built_from.policy`, `value[1]`, `value[2]`, `phase`, `mulligan`, `flags_from`, `commit`; `lineage` cycle 9 note
   (self-play league corpus zero_world vs frozen past self zero_cycle8, AGENT:AGENT_V2, noSwap=true both seats, 18k
   seed38102 + cycle8 merged, v_league seed1, value_1 replaced, others unchanged). **Assert new bundle RUN.json has
   no `ares.selfplay.noSwap`/`ares.agent.opponent_bundle`/`opponent*`/`explore*`/generation/prefer*/phaseProfile*
   keys**; non-model flags equal `zero_world` excluding only the four model-path keys; model tree hashes of the
   other five (policy, value_2, value_3, phase, mulligan) equal `zero_world`; new value_1 hash distinct; corpora
   strings league18_c8/cycle8/world_c8 distinct; refuse existing output.
3. **Gate** (no `--gate-off`, no `--extra-mask`):
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_league --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models
```
   Save `brick_gate_league.log`; require exit 0, COMPARABLE; shape rows: three distinct corpora (league18_c8,
   cycle8, world_c8), per-slot volume >=18 000 (54 000/36 000/54 000), own-rows R2>0 sanity, mask 268, policy 14
   heads, lineage cycle 9/laps==9; record diagnostics. Non-mask refusal stops/records gate finding (no cell); never
   alter weights/metrics, never `--gate-off`.
4. **Locked 4k pooled one-brick swap cell** (assert out absent; one cell at a time; no generation; ~25-30 min;
   `--members` values are the `<bundle>/models` directories; `--swap` runs both directions with `--games 2000` =
   2 000 games/direction = 4 000 pooled):
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_league:zero_world --swap --games 2000 --concurrency 12 --seed 38103 --members zero_world_league=C:/ares/bundles/zero_world_league/models,zero_world=C:/ares/bundles/zero_world/models --out C:/ares/tmp/coplan20/league_cell
```
   Save `league_cell.log`; required: both owner gates `comparable on served_net1282`; `[LEAGUE] net counts
   [3, 3]`; `failedGames=0` both direction JSONs; swap guard forward/reverse/pooled gap <=5; sidecars; both
   bundles non-model flags equal; no `--gate-off`. Missing/failed/crashed/zero-game/log error = VOID fix/rerun
   identical; never NULL.
   - **Pre-registered verdict:** PASS = pooled >= **52.0 %** and 95 % CI low **> 50.0 %**. NULL = pooled <
     **51.5 %** closes this league corpus variant (zero_world generator vs frozen zero_cycle8 opponent, noSwap,
     both seats, 18 000 games seed 38102, merged with cycle8, `value_1` member v_league seed1) on zero_world. Band
     51.5-52.0 = repeat fresh seed **38104** identical command/out `league_cell2` (4 000 pooled); adopt only if
     combined 8 000 pooled >=52.0 and CI low >50.0, else NULL.
   - **On PASS:** fresh-seed confirm **38110** (`league_confirm`, 4 000 pooled = 2 000/dir, same command/out
     `C:/ares/tmp/coplan20/league_confirm`) must also reach pooled >=52.0 & CI low >50.0; then fixed-ruler anchors
     (no deploy/push/main/served edit):
     * NETWORK 4k seed **18101** baseline 58.6 (L762):
       `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_league --games 4000 --seed 18101 --out C:/ares/tmp/coplan20/net_league.json`
       (capture stdout to `C:/ares/tmp/coplan20/net_league.log`; log does not self-persist).
     * Champion-brick anchor **4 000 games per direction** (forward cell 4 000 + reverse cell 4 000 = 8 000
       pooled), seeds **0** (unseeded convention of L765), baseline 43.24 [42.16,44.33], separate forward/reverse
       cells pooled; forward candidate gate strict **no `--gate-off`** (`--extra-mask` NOT needed, mask 268),
       reverse declared ruler-side **`--gate-off` ONLY** as L765 requires (the champion control bundle cannot
       prove distinct corpora); never `--gate-off` on candidate cell; `--members` values are `<bundle>/models`:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_league:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --members zero_world_league=C:/ares/bundles/zero_world_league/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan20/champ_league_fwd
py -3 ml/league_run.py --axis bundle --pairs champion_nosell_l5:zero_world_league --games 4000 --concurrency 12 --seed 0 --gate-off --members champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models,zero_world_league=C:/ares/bundles/zero_world_league/models --out C:/ares/tmp/coplan20/champ_league_rev
```
       Record 0 failed, forward/reverse/pooled/gap; no gate-off on Stage 4/confirm/candidate cells.

## 4. Stage table, disk/retention, clock, no-silent-no-op table, what NOT to do

**Clock (one consistent rule):** declared box **7 h total for Stages 0-4 plus post-PASS confirm+anchors**; clock
origin `C:/ares/tmp/coplan20/plan_start.txt`. Nominal: Stage 0 0:00-0:15; Stage 1 Python new script+tests
0:15-1:00; Stage 2 smoke/pilot/pack/filter 1:00-1:25 (offline screen ~3 min; **first go/no-go at ~1:15-1:30,
inside the 2-4 h first window**); **start 18k only if filter PASS and elapsed <=2:10** (else record pilot GO and
hand full corpus to next signed step); Stage 3 1:25-3:35 (~97 min gen + pack/audit); Stage 4 3:35-4:45
(merge/train/bundle/gate/cell); confirm+anchors if PASS 4:45-6:50. No other cutoff; obey the one 2:10 filter-PASS
cutoff and stop before starting the full corpus if filter REJECT or insufficient box.

| stage | time | paths / checks | loud checks / tests |
|---|---|---|---|
| 0 preflight | 0:00-0:15 | `ml/disk_audit.py` (~187.34 GiB); target paths absent immediately before each later writer; `zero_world` RUN flags/hashes/no generator keys; `zero_cycle8` bundle present, RUN non-model flags identical, six model dirs, policy chain 8 vs 9, model hashes recorded (only policy/phase/value_1/2/3 differ; **mulligan `7ea08f1e7264ec3a` byte-identical to zero_world**); cycle8/world_ps0 manifests/recipes (incl. world_ps0 phaseProfile fields)/counts/seats + cycle8 all-14-kept-types close reference; baselines 58.6/43.24; plan clock | existing Python suites `test_hand_mask.py`, `test_pack_merge.py`, `test_brick_gate.py`, `test_policy_prev_guard.py`, `test_stop_pilot_screen.py` pass; `mvn -s .mvn/settings.xml -q -DskipTests compile` exit 0 (no Java edits); assertions fail loud; no JVM running |
| 1 Python screen/tests | 0:15-1:00 | new `ml/league_pilot_screen.py` (analysis only; exact CLI incl. `--stats-only`; kept/all stats raw+kept per type; observed seats not assumed, league requires exactly {0,3}, share [0.35,0.65], per-seat >=20k pilot/>=400k full; distinct kept games expected 20/1000/18000; kept floors >=55k pilot / >=1.05M full or kept/game>=60; packed chosen id via offsets+chosen bounds-checked, PICK_PHASE union support ids; TVD=0.5*sum|p-q|; numpy median/p90 conventions & seat-0 kept subset; shift OR-gate sanity + opponent-divergence readout; outcome/close over all 14 kept types with identical cycle8 reference; offline arms M0 300k seed38101/M0_vol +N_pilot_train disjoint cycle8-train/M_pilot +all pilot-train kept rows 14 types, max99 200k base sample, [512,256] 1 epoch seed1, eval 100k cycle8-val seed38102, league slice>=1000 finite std>1e-4 clipped-target MAE ratio<=2.0, paired game-clustered bootstrap B4000 seed38101, report M_pilot-M0 not gated; explicit VOID exit1 vs FILTER_REJECT exit3 vs PASS exit0, stats-only PASS_STATS 0/REJECT 3 no torch; `--out` refuses existing); new `ml/tests/test_league_pilot_screen.py` ~12 tests incl. synthetic smoke <10s + truth table mapping + stats-only + sentinel refusal | unit tests + existing suites pass; script refuses existing out; no Java change |
| 2 smoke+pilot filter | 1:00-1:25 | 20-game smoke seed38100 (`coplan20_league_smoke`) raw audit seats exactly {0,3}/rows/obs1282/hash/chosen valid before delete; 1 000-game pilot seed38101 (`coplan20_league_pilot`, ~5 min, raw ~1.5 GiB) -> `pack_and_prune` (raw deleted by tool, pack out absence asserted) -> packed audit + `corpus_audit.py --base cycle8` + `league_pilot_screen.py` (~3 min); archive JSON/log; delete pilot pack after archive on PASS and REJECT | smoke: 20/20 0 failed, one-ply/POLICY14/obs1282, `[CONFIG] ares.agent.models2=...zero_cycle8...` (or strong=14 from ...zero_cycle8), `[CONFIG] ares.selfplay.noSwap=true`, recipe exact generator/opponent_bundle/matchups/seed/max_rows/set `["ares.selfplay.noSwap=true"]` no other perturbation, raw rows>0 distinct kept games 20 seats exactly {0,3} both present. pilot: 1000/1000 0 failed, recipe exact, audit exit0, distinct kept games 1000, total kept>=55k (or kept/game>=60), seats exactly {0,3} each share [0.35,0.65] and >=20k, outcome means both [0.30,0.70], close all-14-kept-types>=0.5x cycle8 identical reference, shift sanity true, offline `M_pilot-M0_vol` R2>=-0.002/AUC>=-0.001 CI lows>=-0.003/-0.002, league slice>=1000 finite std>1e-4 clipped-target MAE ratio<=2.0; liveness/crash/seat/overlap=VOID exit1 fix/rerun, only quality fail=FILTER_REJECT exit3 no scale |
| 3 full corpus | 1:25-3:35 | start only if filter PASS & elapsed<=2:10; assert targets absent; record free ~187 GiB (need ~65.7 GiB; require >=67); `gen_corpus.py --out C:/ares/spl/coplan20_league18 --games 18000 --games-per-chunk 500 --matchups AGENT:AGENT_V2:1 --threads 14 --max-rows-per-game-type 8 --megabytes-per-game 2.2 --bundle C:/ares/bundles/zero_world --opponent-bundle C:/ares/bundles/zero_cycle8 --seed 38102 --set ares.selfplay.noSwap=true` (log `full_gen.log`; raw ~27 GiB, 36 chunks/type + RANKING); pack_and_prune to `C:/ares/pack/league18` (assert absent; raw deleted by tool on success; on pre-pack rejection/abandonment archive then delete exact raw `C:/ares/spl/coplan20_league18`); packed audit + `corpus_audit.py --base cycle8` + `league_pilot_screen.py --stats-only` | 18 000/18 000 0 failed; recipe generator absolute zero_world, opponent_bundle `C:/ares/bundles/zero_cycle8`, matchups AGENT:AGENT_V2:1, seed 38102, max_rows 8, recipe.set exact `["ares.selfplay.noSwap=true"]`, no other generator perturbation; manifest 14 types/1282/hash `bb5a02d3f816b7bb`/rows/recipe; **distinct kept games == 18 000**, total kept >=1.05M (or kept/game>=60; expected ~1.31M at ~72.76/game), seats exactly {0,3} each share [0.35,0.65] and >=400k (expected ~655k/seat), outcome means both in [0.30,0.70], close all-14-kept-types>=0.5x cycle8 identical reference, shift sanity true, audit exit0; PASS_STATS exit0 else archive + delete exact raw if pre-pack or exact `league18` pack after archive; no JVM/training overlap; free ~180 GiB after pack |
| 4 merge/train/bundle/gate/cell | 3:35-4:45 | assert targets absent before each writer; `pack_merge.py --packs league18,cycle8 --out league18_c8`; train `v_league` locked command (all seats deployed recipe, 268 `--drop-prefix`, NOT true mask); verify export; delete exact league18_c8 after export/verify (safe: comparable/gate read metrics strings); build `zero_world_league` only value_1 six files; assert no opponent*/noSwap/explore*/generation/prefer*/phaseProfile keys and non-model flags equal zero_world excluding only four model-path keys; other five model hashes equal zero_world; value_1 distinct; gate `brick_gate ... --common-pack served_net1282 --lineage-cycle 9 --champion 2026-12-12_ach1282/models`; cell `league_run --axis bundle --pairs zero_world_league:zero_world --swap --games 2000 --concurrency 12 --seed 38103 --members ... --out C:/ares/tmp/coplan20/league_cell` | merge rows/obs/hash/14 types/source/input bytes unchanged; train data league18_c8, **games 54000 exact distinct** (VOID on mismatch), dropped 268, masked_gain<=1e-6, finite val_r2>0/auc, 1282/[512,256]/791045, distinct weights hash; export/input/metrics fail=VOID; bundle only value_1 six files changed, four model-path flags, built_from.value[0], lineage cycle9, all flags/hashes asserted; mask caveat 268 deployed parity/V2 hand cols 421..688 alive/not true mask/no extra-mask; gate exit0 COMPARABLE shape rows; cell `--members` `<bundle>/models`, 0 failed, net counts [3,3], both gates comparable, swap gap<=5; PASS>=52.0 & CI low>50.0; NULL<51.5; band seed38104 combined 8k>=52.0 & CI low>50.0; PASS confirm 38110 4k pooled (2k/dir) then anchors NETWORK 4k seed18101 baseline58.6 + champion L765 forward/reverse 4k/dir seed0 (8k pooled) baseline43.24 with exact members and ruler-side gate-off only reverse, no gate-off candidate |
| owner/record | end | self-play only (`zero_world` + frozen zero-lineage `zero_cycle8` both AGENT/AGENT_V2; no external opponent/code; no champion/NETWORK data/teacher/corpus; fixed rulers only anchors after PASS); no hand-written rules deployed; no Java edits; no main/served edit; no model/bundle deletion; no D: writes; co-planner writes only this file; implementer appends ledger after verdict; handover §6 | no closure as endpoint; archive recipes/manifests/logs/pilot JSONs under `C:/ares/tmp/coplan20/`; on PASS keep `league18` as provenance while candidate stands; on NULL/REJECT/FILTER_REJECT archive then delete exact pilot pack (pilot) or `league18` pack (full; experiment; v_league run/bundle kept; no models/bundles deleted) |

**Disk/retention.** Pilot raw ~1.5 GiB + pilot pack ~0.4 GiB C: only; `pack_and_prune` deletes raw on success;
packed audit/screen; delete pilot pack exact after archive on PASS/REJECT (not provenance). Full raw ~27 GiB
deleted by `pack_and_prune` after pack; full pack `league18` ~7 GiB (~6.8; keep only while candidate/member stands;
on NULL/FILTER REJECT/any full-corpus failure delete after archive per rule 7); temp mix `league18_c8` ~20.2 GiB
created only for training, deleted immediately after export/verify (inputs league18/cycle8 untouched); run
output/bundle ~60 MB; logs/JSONs <100 MB; C: free ~187 -> ~160 during raw -> ~153 during pack -> ~180 after raw
delete/pack kept -> ~160 during mix -> ~180 after mix delete (all ample over 25 GiB floor); no D: writes (names
file read-only from D:); never delete models/bundles/live packs (`cycle8`, `world_ps0`, `seed_zero`, rulers). If any
run refuses for space: run `ml/disk_audit.py` first and delete only per classes; never shrink the experiment; never
delete models/bundles. **Pre-pack rejection/abandonment:** archive logs/summary/recipe then delete exact raw
`C:/ares/spl/coplan20_league18` (or exact pilot raw if before pack); never leave ~27 GiB orphaned.

**No-silent-no-op table (new checks).** No new Java flag is introduced; existing `--opponent-bundle` is proven
live by Stage 2 smoke: recipe `opponent_bundle`/matchups `AGENT:AGENT_V2:1`/seed/set exact, startup
`[POLICY] models=14`, `[CONFIG] ares.agent.models2=C:/ares/bundles/zero_cycle8/models/policy` (or `strong=14 from
...zero_cycle8`), `[CONFIG] ares.selfplay.noSwap=true`, raw seats exactly {0,3} both present, chosen valid, rows >
0; `noSwap=true` required and recorded in recipe.set exact; absence of opponent/noSwap keys asserted in candidate
bundle RUN.json. New `ml/league_pilot_screen.py`: `--out` refuses existing preserving sentinel; packed keep mask/all
stats; seats read not assumed; disjoint-game set assertion; chosen-id extraction via packed offsets+chosen with
count/chosen/flat bounds checks (candidate ids, PICK_PHASE union support); TVD/shift/outcome/close checks with
explicit 14-type kept denominators and identical cycle8 reference; numpy quantile convention; offline split
game-disjoint/no overlap/volume-matched extra rows exact size/row-disjoint from base+val; league slice row
floor/finite/std/clipped-target MAE; finite metrics with exact arms/epochs/seed/scaling; explicit VOID exit1 vs
FILTER_REJECT exit3 vs PASS exit0 mapping (new code, not copied from stop_pilot_screen); stats-only skip
torch/training with PASS_STATS/REJECT codes; failure/NaN/overlap => loud nonzero; unit tests. Pipeline checks:
recipe `set` exact only noSwap, zero_world RUN no generator flags, zero_cycle8 bundle flags equal zero_world
non-model and differs only four model paths, candidate bundle RUN no opponent*/noSwap/explore*/generation/prefer*/
phaseProfile keys and non-model flags equal zero_world excluding exactly four model-path keys; target absence
asserted immediately before every writer (`pack_dataset` does not refuse existing out; `pack_and_prune` failure keeps
raw/nonzero); `pack_merge` refuses existing out/checks hash/layout/free; `train_value` data/games/rows/mask/config/
export/hash checks; `brick_gate` no `--gate-off`/`--extra-mask`; cell fresh out, net counts, failedGames=0, gap<=5;
PASS/NULL/band exact; no post-hoc tuning; no champion/NETWORK data as teacher/corpus; no raw CE/listwise on forced
STOP labels; no opponent switch after seeing pilot.

**What NOT to do.** No bundle/gate/cell before Stage 2 filter PASS; no 18k if filter rejects or elapsed >2:10 at
filter PASS; no changing opponent/seed/flags/bars after seeing pilot data (no zero_cycle4 substitution, no
multi-past-self mix, no post-NULL opponent shopping without a fresh signed plan); no second mechanism or generator
perturbation (exact `--set` only noSwap; zero_world flags only); no `--seat` filtering on `v_league` training in
this plan (deployed recipe parity; own-seat-only is a possible future attribution control, not silently mixed); no
true-mask claims (`--drop-prefix` 268 deployed parity only; no `--extra-mask`); no search-parity Java changes in
this plan; no champion/NETWORK games/models/data as teacher/corpus (fixed rulers only after PASS); no external
opponent corpus or hand-written rules. **Reconciliation of the closed-lever list:** the plan reuses the closed
own-play/league generator recipe (cycles 2/4-8; last cycle8 link +1.4 below the 3.0 bar, ladder exhausted at L747)
only as a **new-data pilot variant** (value_1 only, 18k vs 36k, post-world generator zero_world, merge
league18+cycle8, offline pilot filter) under the owner's new-data steer and L792's named handover; prior is
explicitly low and NULL/REJECT is a plausible next ledger fact, after which no opponent shopping follows. Truly
closed levers NOT recycled: PS-0/world profile, contested economy, target-clip, row weighting, token/set-encoder,
history delta, K16 sequence, policy CE lap/donor, listwise distill, single-brick true masks, mulligan/junkMargin/
sell/card rotation, determinize/playout/pairsTop/bluePairs/corpPlayout/playoutExtra, forced-STOP exploration
p=0.15, raw forced-STOP imitation, sequential ruler. No `--gate-off` on candidate cell, no `--extra-mask`, no
`--overwrite`/`--force`; no deleting models/bundles/live packs; no edits to `zero_world`/served/`main`; no D:
writes; no ledger edits by co-planner; no deploy/push; no single-seed accept or closure without next attempt.

## 5. What a PASS licenses, attribution caveat, and what a NULL/REJECT closes (METHOD 12)

- **PASS** (pooled >=52.0 & CI low >50.0, fresh confirm 38110 4k pooled also PASS, anchors recorded): the self-play
  league corpus (zero_world generator vs frozen past self zero_cycle8, AGENT:AGENT_V2, noSwap=true both seats,
  18 000 games seed 38102, merged with cycle8) produced a stronger one-brick `value_1` member (`v_league`, seed1)
  on `zero_world`; candidate bundle `zero_world_league` is frozen as evidence, not deployed/pushed/served here. Keep
  `league18` pack as provenance while candidate stands. **Attribution caveat (prominent):** `v_league` is trained
  on `league18 + cycle8` (54 000 games; **2/3 cycle8** - the corpus that already trained `v_c8` - plus only **1/3**
  league18) and replaces `value_1` (`v_c7`, trained on cycle7, 36 000 games); a PASS shows the one-brick bundle is
  stronger but does **not isolate league-opponent data from cycle8 refresh/volume** (and duplicates v_c8's corpus
  inside the trio). Claiming the league mechanism specifically requires a **cycle8-only / volume-matched
  attribution control follow-up** (e.g., a value_1 member trained on cycle8-only/extra current self-play at matched
  volume, or an own-seat-only league control) in a later signed plan. Deployed value recipe trains all seats of both
  zero-lineage players; no external data/teacher was used.
- **NULL (<51.5) or band fail after combined 8k:** closes **this self-play league corpus variant (zero_world
  generator vs frozen zero_cycle8 opponent, AGENT:AGENT_V2, noSwap=true, both seats, 18 000 games seed 38102,
  merged with cycle8, value_1 member v_league seed1 on zero_world)**, not all league corpora with other past selves
  (a different opponent needs a new signed plan and a mechanism/constraint change, not post-NULL tuning), not
  quality-labelled stop-policy data, not search-amplified teacher corpora, not search-parity hygiene. Archive
  recipe/summary/manifests/screen; delete exact `league18` pack after verdict (experiment; frozen v_league
  run/bundle not deleted); C: free restored. Do not tune opponent/seed/bars or retrain on hidden splits; no cell
  after NULL.
- **FILTER REJECT at Stage 2 (exit 3):** closes only this 1 000-game pilot design/variant (zero_world vs
  zero_cycle8, noSwap, seed38101, offline pre-screen bars/arms), not the general league-corpus family or other
  mechanisms; no 18k, no merge/train/bundle/gate/cell; archive logs/JSONs, delete exact pilot pack after archive;
  hand to §6 fresh co-planner. Do not switch opponent post hoc or edit bars.

## 6. RULE ZERO hand-over (ranked concrete next strength attempts; never "closed, therefore done")

1. **Quality stop labels for a policy/stop head (fresh signed plan; NOT raw CE/listwise imitation of random forced
   STOP):** design must create **quality** stop/act targets without external teacher: e.g. search-consistent/
   advantage-filtered labels with a pre-registered stability and gap-vs-noise pilot, or paired counterfactual
   stop-vs-act outcome labels in shared determinized worlds; pilot first measures label frequency, reliability/
   split-half stability, gap vs world noise (old L583/L615 failed at small K; sd ~20-25 pts) and an offline
   policy-head fine-tune screen with game-disjoint held-out stop/act agreement/regret + playable flip target; only
   GO licenses one-brick policy-swap cell. Prior low-moderate (parent/CE stop_rate 0 on count>=2 card menus; old
   critic stop gate worse -2.5/-3 L95; labels may be V fixed point). Not automatic from round-19 raw forced-STOP.
2. **Search-amplified teacher corpus (fresh signed plan):** choose one amplifier that changes decisions without
   claiming stronger player (`determinizeSamples=4` or pairs/playout combination as LABEL teacher, not deployed
   player); first 1 000-game pilot measures teacher divergence/audit/liveness and an offline label-quality screen
   against the generator's own decisions (teacher must show measurable quality, not only difference); then 18k ->
   policy CE and/or value member cell. Prior low (each amplifier null as deployed player L768/L773/L778/L784;
   round-18 listwise NO_GO L791).
3. **Search parity/consistency cleanup (cheap Java design, 0 generation):** fix/declare inner rankers using
   `symmetricScore`/`valueAt` at `choosePayment` line 2049, `scoreBuildWith` line 2236, `rankBlueSlot` line 2270,
   `chooseCorporation` line 2362, `applyOfferedCorporation` line 3211, decide the documented
   `bestOfStop`/RANKING scale caveat, cleanup duplicate `choosePayment` call; staged loud tests + 20-game
   liveness/cost preflight <=2.5x + one-seat 4k cell vs zero_world (treatment via `treatPolicy`, no gate-off).
   Honest status: cleanup/possible strength, prior low, useful before any teacher-label corpus that relies on
   inner completions; never claim it creates data.
4. **Paired counterfactual stop/act labels in shared worlds / value distillation from stronger search:** only after
   a pilot pre-screen shows label stability/gap > noise; high compute; separate signed plan.
5. **Other past-self opponents / league corpora (demoted; only with a fresh signed plan and mechanism/constraint
   change):** the own-play league generator recipe was declared exhausted at the cycle8 link +1.4 (L747); a
   different frozen past self (zero_world2/zero_cycle4/multi-self) is **not** a post-NULL/REJECT rerun and is not
   licensed by this plan - it would need its own signed plan, a stated mechanism/constraint change, and its own
   pilot/filter (no opponent shopping). If this league variant PASSes, a cycle8-only/volume-matched attribution
   control is the named verification before claiming the league mechanism specifically.
6. **Coherent all-member true-mask ensemble / stateful recurrence / explicit owner constraint change:** deferred;
   coherent mask needs fresh 36k regen (~3-4 h, 40-50 GiB) and prior low after four single-brick nulls; recurrence
   direct negatives L771/L776 and multi-day Java; any champion/NETWORK teacher or new data constraint needs
   explicit owner sign and cost (L769 stands; ruler built L779 not a strength lever). Never present closure as an
   endpoint.

## The one number

**+1.4** — the actual pool of the closest precedent (the cycle8-vs-cycle7 ladder link, whose 36k cycle8 corpus was
the league `zero_cycle7` vs `zero_cycle6`, `--opponent-bundle` + noSwap; cycles 2 and 4-8 were all
`--opponent-bundle` league corpora vs a frozen previous self), below the 3.0 derivative bar at which the
own-play/league ladder was declared exhausted (L746/L747/L752: 4,000 pooled, SE 0.79, composition bar 3.3; +3.35
belongs to the cycle7 link/corpus `zero_cycle6` vs `zero_cycle5`). The proposed **18 000** new self-play league
games of `zero_world` (seat A/AGENT) vs frozen `zero_cycle8` (seat B/AGENT_V2 via `--opponent-bundle`,
`noSwap=true`) are **one more partial link of that closed own-play/league recipe**, distinguished only as new data
on disk (value_1 only, 18k vs 36k, post-world generator zero_world, merge league18+cycle8, offline pilot filter),
with prior **low**; gated by a **1 000-game pilot** (seed 38101: distinct kept games 1000, total kept >=55k or
kept/game>=60, seats exactly {0,3} each share [0.35,0.65] and >=20k, outcome means both seats in [0.30,0.70],
close share all-14-kept-types >=0.5x cycle8 identical reference, distribution shift sanity vs cycle8,
`corpus_audit --base cycle8` exit 0, cheap offline value pre-screen arms `M0` 300k cycle8-train seed38101 /
`M0_vol` +N_pilot_train row-disjoint cycle8-train / `M_pilot` +all pilot-train kept rows 14 types, eval 100k
cycle8-val seed38102, `M_pilot - M0_vol` held-out R2 >= -0.002, AUC >= -0.001, CI lows >= -0.003/-0.002 and
pilot-eval league-slice >=1000 finite std>1e-4 clipped-target MAE ratio <=2.0; explicit VOID exit1 vs FILTER
REJECT exit3 vs PASS exit0 mapping) before ~27 GiB raw (~7 GiB pack), then one `value_1` member `v_league` on
`league18 + cycle8` merge (deployed recipe all seats, 268 `--drop-prefix` deployed parity, V2 hand cols 421..688
alive, NOT true hand mask, no `--extra-mask`), bundle `zero_world_league` (only `models/value_1` six files, four
model-path flags, built_from.value[0], other five hashes/equal flags, no opponent/noSwap/explore/generation/
prefer/phaseProfile keys), gate COMPARABLE cycle 9 mask 268, one 4k pooled swap cell seed 38103 (PASS >=52.0 % and
CI low >50.0; NULL <51.5 closes only this variant; band repeat seed 38104 combined 8k), confirm seed 38110 4k
pooled and fixed-ruler anchors NETWORK 4k seed18101 + champion 4k/dir seed0 (8k pooled) only after PASS. Self-play
only (no champion/NETWORK teacher/data/corpus); never delete models/bundles; no D: writes; non-endpoint RULE ZERO
handover: the search never ends.
