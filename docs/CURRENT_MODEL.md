# Current neural player — transfer / handoff card (L1384, 2026-12-21)

## TL;DR

- **Current best player bundle:** `C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid` (56.1 MiB; `RUN.json` built at commit `92daea75`).
- **Portable archive (model + md + docs + key changed sources + checksums):** `C:/ares/transfer/current_model_replay5_l1384.zip`.
- **Repo commit:** `f5bae6b8c7d7468f4a3c020575ded6bc5d406a2a` (local `main`; origin `https://github.com/nikitinalexx/ares-expedition`, not pushed by policy; push/transfer is owner action).
- **Player = learned replay5 value trio + existing policy/phase/mulligan nets + own-lineage MulliganRanker rule + fixed engine rules.** All training artifacts are own self-play only from the random-start zero lineage; no champion/SMART/NETWORK/external data or style targets.
- **Key play evidence:** replay5 values beat previous triple parent in a gated powered 4k swapped cell: **aScore .527875, 95% CI [.51238,.54337]**, avg margin **+3.014**, both directions positive (L1373). Aggressive mulligan defaults beat old ranker defaults: **.552875 CI [.537423,.568225]**, avg points +4.086 (L1360). Old historical baselines need `ares.agent.mulligan.ranker=false` (or explicit old threshold/max) to reproduce their pre-adoption behavior, because defaults are now active.

## 1. Bundle contents and architecture

Bundle path: `C:\ares\bundles\fresh_replay5_ranker5_values_gen1_phase_policy_hybrid`  
Observation layout: `2026-12a`, `obsSize=1282`, `observationHash=bb5a02d3f816b7bb`.  
Inference: pure Java `MlpValueModel` / `PureJavaValueNetwork` via `OnePlySearch` (no ND4J/DL4J/CUDA in the served pom).

### Value critics (loaded as `ares.agent.valueModel=v1,v2,v3`; averaged symmetric advantage in one-ply search)

MLP: `1282 -> 512 -> 256 -> 1`; `kind=value_mlp`; `target=margin` (margin/20, target clip ±3, export clip40, scale max99); `weightsCount=791045`; `dropped_columns=268` (duplicate `cards:in_my_hand_` masked during training; canonical `hand:*_hand` remains).

| member | best epoch | val R2 | val AUC | weights.bin SHA256 |
|---|---:|---:|---:|---|
| value_1 | 1 | 0.5726 | 0.9121 | `0849ea7e43a5d3f466c1d3a92eccc0b5b0b42dca2e81c4efd5251509ae69e42e` |
| value_2 | 2 | 0.5626 | 0.9099 | `bb8536978f7a19615b054caa14ac4076a0bdb5524583141ce2112d8e78fc744b` |
| value_3 | 1 | 0.5697 | 0.9132 | `aa6858d6ad84ba1e27b95a8b7db871792bdfc4a8b9e4a86f9c0129342e552f23` |

Training data for replay5 values: 5 own-lineage packs (7,253,125 rows pooled; 6,528,615 train / 724,510 val):
- `C:/ares/pack/gen4best_selfplay_18k_l1213` (1,444,136 rows)
- `C:/ares/pack/gen3best_selfplay_18k_l1184` (1,418,176 rows)
- `C:/ares/pack/replay_parent_selfplay_18k_l1261` (1,435,255 rows)
- `C:/ares/pack/triple_parent_selfplay_18k_l1288` (1,422,427 rows)
- `C:/ares/pack/fixed_rules_ranker5_parent_selfplay_18k_l1361` (1,533,131 rows; fixed rules + aggressive ranker default)
Training command recipe (seeds 1/2/3): `train_value.py --packed <five packs> --names C:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --hidden 512,256 --target margin --target-clip 3.0 --scale max99 --clip 40.0 --margin-scale 20.0 --seats 0,1 --epochs 4 --batch 4096 --lr 0.001 --weight-decay 0.001 --seed {1,2,3}`. Source artifacts: `C:/ares/runs/replay5_ranker5_values/value_{1,2,3}`.

### Phase critic and mulligan critic

- **Phase critic** (`models/phase`): MLP 512,256, margin target, sha `b6664d1d9d878ffc167cc38b649f1263fea444d10b37be9aa6de7dbdb8b083ea`; trained on `gen1_selfplay_18k_l1130` (rows 116,786/12,949, best epoch 6, val R2 .5087/AUC .8667; history artifact).
- **Mulligan critic** (`models/mulligan`): MLP 512,256, sha `e9a56e0164c0e7faaaa7e3c2dbd6d598be7f604b92a5b45c4a40cb1b63f506d8`; old near-chance critic (AUC .5112) but **overridden by the MulliganRanker rule** when MULLIGAN policy head is loaded.

### Policy heads (`models/policy`, 15 heads)

Hidden `256,128`; per-decision candidate MLP (`kind=phase_mlp`, clip 5.0); trained gen1 CE on `gen1_selfplay_18k_l1130` from `zero_cycle1` (see `models/policy/MODEL_INFO.json`, `ce_metrics.json`). Heads: BLUE_INPUT, BUILD_CARD, BUILD_INPUT, BUILD_PAYMENT, COLLECT_INCOME, DISCARD_CARDS, DRAFT_CARDS, MULLIGAN, PERFORM_BLUE_ACTION, PICK_CORPORATION, PICK_PHASE, SELL_CARDS, SELL_CARDS_LAST_ROUND, STANDARD_ACTION, UNMI_RT. Full per-head hashes are in `SHA256SUMS.txt` in the archive / `models/policy/*/weights.bin` in the bundle.

## 2. White-box MulliganRanker rule (current default: threshold 0.0, maxDiscards 5)

- Java: `src/main/java/com/terraforming/ares/services/agent/MulliganRanker.java`; hook `AgentDecisionService.java:1748-1752`; default properties `ares.agent.mulligan.ranker=true`, `rankerThreshold=0.0`, `rankerMaxDiscards=5` (per-AGENT_V2 overrides `rankerThreshold2`/`rankerMaxDiscards2` for paired cells).
- Weights: `src/main/resources/agent/mulligan_ranker.tsv` — **268 cards, L2 logistic (lambda=1) fitted on 36,000 own MULLIGAN seats from `triple_parent_selfplay_18k_l1288`, target win margin>0, weights centered to deck mean 0, intercept -0.012265**; file SHA256 `82a6ff828bd668c02218c61c94691eb53c91d24ca3c4479fbe28f346263c3dae`.
- Behavior: sequentially discard the lowest-weight remaining card while `weight < threshold` and `alreadyDiscarded < maxDiscards` (max5, order worst first); else STOP. L1360 liveness: AGENT 4,573 discards/seat vs old 2,011; 100% seats discard ≥1; tests `MulliganRankerTest` 4/4 + `OpeningDecisionsTest` pass.
- L1339 first ranker vs STOP cell: .54450 CI [.52903,.55988] (+4.033 pts, 3700/4000 seats, 2.01/hand).
- L1360 aggressive default vs old threshold −0.10/cap3: .552875 CI [.537423,.568225], avg points 91.679 vs 87.593 (+4.086), seats .545/.5495.

## 3. Fixed engine rules and metadata changes included in the current code

Four owner-approved functional fixes (Java):
1. `EosChasmaNationalPark.java:86`: +2 MC income on build.
2. `GhgProductionBacteriaActionProcessor.java:43`: single temperature trigger via TerraformingService (removed duplicate card loop).
3. `MartianStudiesScholarship.java:42-43`: id3 draws 1 and adds BLUE_RED extra build.
4. `AquiferPumpingActionProcessor.java:30`: `Math.max(0, 10 - steelIncome*2)` clamp.

Metadata/display fixes (no gameplay effect): `Trees.java` bonus PLANT 1 (was 3); `CelestiorCorporation.java` actual action description; `MayNiProductionsCorporation.java` name "MayNi Productions". `MarsUniversity` DYNAMIC-as-Plant is expected behavior per owner. HematiteMining wording left unchanged pending intent.

## 4. Flags and run/verify commands

`RUN.json` flags (paths inside RUN.json point to `C:\ares\bundles\fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/...`; update if you move the bundle):
```json
{
  "ares.agent.search": "oneply",
  "ares.agent.search.symmetric": "true",
  "ares.agent.search.pairs": "true",
  "ares.agent.search.phasePlayout": "true",
  "ares.agent.search.playout": "MULLIGAN",
  "ares.agent.search.junkGate": "MULLIGAN",
  "ares.agent.search.junkMargin": "117",
  "ares.agent.search.determinize": "true",
  "ares.agent.search.determinizeSamples": "1",
  "ares.agent.search.types": "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
  "ares.agent.models": "C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/policy",
  "ares.agent.valueModel": "C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/value_1,C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/value_2,C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/value_3",
  "ares.agent.valueModel.phase": "C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/phase",
  "ares.agent.valueModel.mulligan": "C:/ares/bundles/fresh_replay5_ranker5_values_gen1_phase_policy_hybrid/models/mulligan",
  "ares.obs.layout": "2026-12a",
  "ares.agent.sell": "false"
}
```
Note `ares.agent.sell=false`, search one-ply symmetric+pairs+phasePlayout, playout MULLIGAN, junkGate MULLIGAN junkMargin 117, determinize true, types list of 13.

Other flags/defaults in current code (not in RUN.json): MulliganRanker defaults threshold 0.0 / maxDiscards 5, `ares.agent.mulligan.ranker=true`. To reproduce a pre-L1360 historical baseline, pass `-Dares.agent.mulligan.ranker=false` or old threshold/cap properties explicitly.

Build/run (Windows, C:-only):
- JDK 21+ recommended (`mvn -q -DskipTests compile`; if private ~/.m2 active use `mvn -s .mvn/settings.xml compile`).
- Example compare cell: see `C:/ares/tmp/zero_ownplay_r1/run_mulligan_dose_cell_l1359.py` and `ml/gen_corpus.py` / `ml/league_run.py` / `ml/bundle_accept.py`; standard powered cell is 4k swapped (2k/direction), adoption bar pooled 95% CI low >0.50.
- Check player: `py -3 ml/check_player.py --model C:\ares\bundles\fresh_replay5_ranker5_values_gen1_phase_policy_hybrid --games 60 --search --value-model <...>` (see `--help`).
- Pack/corpus tools: `py -3 ml/gen_corpus.py --bundle C:\ares\bundles\fresh_replay5_ranker5_values_gen1_phase_policy_hybrid --matchups AGENT:AGENT:1 --games 18000 ...` (requires a gate JSON via `ARES_PLAN_GATE` for >200 games; read `AGENTS.md`). `ml/pack_and_prune.py --data DIR --out PACK` packs then deletes raw.

## 5. Play and static reference results

- **Adoption cell L1373:** replay5 vs triple parent, 4000 swapped games, 0 failed; **2092W/1869L/39D = .527875 CI [.51238,.54337]**, mean margin +3.014, median +3; both directions .5200/+2.506 and .5357/+3.521; channels TR 31.90/30.85, forests 11.98/11.51, cards 10.81/10.84, resourceCards 20.95/19.97, milestones 4.91/4.52, awards 10.67/10.51. New parent adopted.
- **Pilot L1370:** 200 games 0 failed, 110.02s, replay5 .5100, points 92.405 vs 88.755 (+3.65), seats 51-48/49-48, fallbackCalls0.
- **Static L1368/L1376/L1378:** replay5 best AUC+R2 vs triple on all six own packs tested; per-type R2 improved on 14/14 types on new aggressive pack (L1376). Static is diagnostic only, not play evidence (L1352 fixedpack harm .456875 remains caution).
- **Training completion L1368:** seeds1/2/3 exit0, 7,253,125 rows each, dropped268, best epochs 1/2/1, val R2 .5726/.5626/.5697, AUC .9121/.9099/.9132, shas `0849ea7e43a5`/`bb8536978f7a`/`aa6858d6ad84`.

## 6. Where the full truth lives (references)

- `docs/WHAT_IS_TRUE.md` — current one-paragraph stage + agreed state (L1383).
- `docs/LEDGER.md` — compact evidence rows L824+; key recent rows: **L1312/L1334** ranker fit/implementation, **L1360** aggressive adoption, **L1361-L1362** aggressive-ranker corpus, **L1364-L1368** replay5 training/capacity/static, **L1369-L1373** replay5 bundle/pilot/adoption cell, **L1375** owner gate clarification, **L1376/L1378** static checks, **L1379** owner-authorized ~100 GiB cleanup, **L1380-L1383** resumed corpus and host-reboot diagnosis.
- `AGENTS.md` — operating rules, owner constraints, self-imposed pre-registration gate (`diagnostic_only` offline train/bundle path), research loop; **owner constraints that remain fixed** (own self-play only from zero lineage; no copying external/SMART/NETWORK/champion; champion ruler only; C:-only/no D:; no main/served edits; no model/bundle deletion; no subagents unless asked).
- Open background work at handoff: corpus `C:/ares/data/replay5_parent_selfplay_18k_l1374` (resumed, 11,000 games done at L1383, generating 7,000 more from current bundle). Resume helper: `C:/ares/tmp/zero_ownplay_r1/launch_l1374.py` (same gate `C:/ares/tmp/gates/replay5_parent_selfplay_18k_l1374.json`, frozen HEAD `0187cfd2`; log `..._gen.log`, part1/part2 archives; remove partial `*.tmp` before resume; after completion pack to `C:/ares/pack/replay5_parent_selfplay_18k_l1374`, run `C:/ares/tmp/zero_ownplay_r1/filter_pack_sidecars_l1382.py` to filter ~403 old partial sidecar games). Next research step: train next-generation value trio on old fourpacks + L1362 + L1374 (`replay6`), or continue white-box/rule audit / mulligan-style rule mining; old ranker L1342 and pre-ranker L1337 packs were deleted in L1379 cleanup.
- Model producers: `ml/train_value.py`, `ml/train_policy_ce.py`, `ml/make_bundle.py`; bundle `RUN.json` commit recorded `92daea75`; current repo HEAD `f5bae6b8` includes docs/cleanup/resume only after bundle build.

## 7. Reminders / 24-7 operation on the new machine (so the other AI keeps working like this one)

This machine ran three OpenCode/Rune automations; reproduce all three on the new computer (and verify with `tools.automation.list()` that each is active with a future `nextDueAt`):

1. **Auto-continuation, every 5 minutes.** Script `auto_continue.ps1` (included in archive under `tools/auto_continue.ps1`): if no `auto_continuation.lock` younger than 20 min and **no active `java`/`python`/`py` process**, it runs `opencode-cli.exe run --session <SESSION_ID> --auto "<CONTINUE RESEARCH NOW prompt>"`; it writes the lock around the call and removes it in `finally`. On this machine it was registered as automation `aut_289089fa4001RQvln51ZLp16Vg`; on the new machine either recreate via the automation manager or adapt the script: change `C:/ares/tmp` paths, replace the CLI lookup path for the new OpenCode install, replace fallback session id with the new session id, and schedule every 5 min (Windows Task Scheduler `powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/ares/tmp/auto_continue.ps1` or cron).
2. **Watchdog, every 30 minutes.** Prompt (included as `automation_prompts/watchdog.txt`): `WAKE watchdog: check current line progress (do not assume a round number; read the latest ledger/WHAT_IS_TRUE). If no active stage is running or work has stalled at a completed/failed stage, immediately launch/continue the next signed co-planner, critic, implementation, cheap pilot, or cell; never sit idle overnight. Respect C:-only, no D:, no main/served edits, no model/bundle deletion, and the owner directive not to launch subagents. IMPORTANT: after handling this wake you MUST RECHARGE this reminder before ending your turn: call tools.automation.list(); if this watchdog is missing, paused, done, or not scheduled soon, create/reactivate a replacement scheduled in the next 30 minutes, then verify tools.automation.list() shows an active watchdog with a future nextDueAt. Never leave the search without an active reminder. Keep chat compact.` Registered here as `aut_285e18713001hrl9NDCW0g1eDy`. Every wake must end with `tools.automation.list()` showing active future `nextDueAt` (recharge by recreating/updating if missing or >30 min away).
3. **Daily research self-audit, every 24 hours.** Prompt (included as `automation_prompts/self_audit.txt`): asks why research is not producing results, 1-3 global-plan changes, 1-3 operating-rule changes persisted in `AGENTS.md`, assumptions to falsify, and single most informative next action; records briefly in ledger. Registered here as `aut_288f3e9a8001Ji8jee6PIDe2IX`.

On a Linux/macOS new machine, implement equivalent cron/systemd timers invoking the same OpenCode CLI/API with the same three prompt files; on Windows use Task Scheduler. The auto-continuation process check is important: it must skip if any `java`/`python`/`py` research process is active so it does not interrupt a running corpus/cell. Recharge watchdog after every wake; keep C:-only/D:-avoidance and all owner constraints from `AGENTS.md`.

## 8. Archive layout

`C:/ares/transfer/current_model_replay5_l1384.zip`:
- `bundle/` — complete bundle (`RUN.json`, `models/policy/...`, `models/value_{1,2,3}`, `models/phase`, `models/mulligan`)
- `docs/CURRENT_MODEL.md` (this file), `docs/WHAT_IS_TRUE.md`, `docs/LEDGER.md`, `AGENTS.md`
- `src/main/resources/agent/mulligan_ranker.tsv`
- key source files changed in this work under `src/...`, `ml/...`
- `SHA256SUMS.txt` — SHA256 of every file in the archive (except itself)


## ADDENDUM L1444 (new host, 2026-12-22) - new current best bundle

C:/ares/bundles/fresh_local_replay6_anchored_values_replay5_bricks_hybrid replaces the value trio only (policy/phase/mulligan same as replay5; 16 flags non-model equal). Value_1/2/3 trained from replay5 values (--init-from) with lr 1e-4, 1 epoch, on the local 4-pack own-lineage mixture (L1386 18k + local purepolicy/phase/hybridpolicy 4k packs; 2,580,037 rows); shas 137cd5152a65096c/8db6c46b9076f325/2527c89d02ca9326. Adoption: fresh 8k swapped confirm 4057W/3877L/66D = aScore .51125, 95% CI [.500296,.522204], avg margin +0.846 (L1444); prior 4k cell .513875 CI [.498386,.529364] (L1442); pilot .5825/+6.49 (L1441). Local packs live in C:/ares/pack/local_replay6_*_4k_l1438; recipe/ledger rows L1438-L1444.
