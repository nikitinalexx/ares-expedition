# Bundles — a version of the player, frozen

The night of 25/11 left a number ("51% against NETWORK") and no way to bring the player back. Git held the code, but a
player is **code + models + exact flags + opponent**, and three of those four were outside git. This file and the
`tools/bundle_snapshot.ps1` tool exist so that never happens again.

## The player card — every bundle must answer these eight questions

`docs/KNOWLEDGE.md` 0.1 defines the eight bricks of a player. A bundle's `RUN.json` (flags + commit + hashes) plus its
`docs/bundles/<name>.provenance.json` (where each critic came from) must answer all of them, or the bundle is not
comparable with anything:

| # | brick | answered by |
|---|---|---|
| 1 | engine / rules | `RUN.json.commit` |
| 2 | policy | `RUN.json.models.policy` + the policy's own `ce_metrics.json` |
| 3 | search | `RUN.json.flags` (every `-Dares.*`) |
| 4 | main critic ensemble | `RUN.json.models.value[]` + provenance (`corpus`, `target`, `dropped`, `auc`, `val_r2`) |
| 5 | phase critic | `RUN.json.models.phase` + provenance |
| 6 | mulligan critic | `RUN.json.models.mulligan` + provenance |
| 7 | opponent used for the number | `RUN.json.measurement` |
| 8 | measurement | the number in `RUN.json.measurement`: games, date, CI |

**The comparison contract** (from `KNOWLEDGE.md`): bricks 1, 3-8 identical, exactly one brick varied and named in the same
sentence as the result. Two corollaries that were paid for: never compare a single critic with an ensemble, and never
compare two policies under different critics — a critic is both a brick of a player and the ruler that compares players,
and the two roles are never mixed.



1. **A product claim is a bundle plus a measured number.** No number is quoted without the bundle it came from.
2. **A bundle is immutable.** `D:/ares/bundles/<name>/` contains
   - `models/` — a *copy* of every model directory the player loads (policy, each value model, phase, mulligan),
   - `classes/` + `cp.txt` — the compiled build, so the bundle does not depend on the working tree,
   - `RUN.json` — the commit, every `-Dares.*` flag, the sha256 of every model file, and the measured result,
   - `play.ps1` — launches exactly that configuration and **refuses to run if any model file changed**.
3. **Each bundle's `RUN.json` is committed to `docs/bundles/`**, so the manifest lives in git even if the disk is lost.
4. **Code changes that can move the player are made on a branch**, never in place on a `prod/` branch:
   - `prod/<date>-<name>` is a frozen, measured version;
   - `exp/<date>-<topic>` is where the work happens;
   - when an experiment wins, freeze a bundle, commit its manifest, tag `prod-<date>-<name>`, and branch `prod/<date>-<name>`.
5. A `prod/` branch is never edited. The next version is a new branch, so "the strongest player" is always a checkout away.

## Bundles

| bundle | commit | policy | critic ensemble | measured (date, games) |
|---|---|---|---|---|
| `2026-11-25_junk1_margin13` (tag `prod-2026-11-25-junk1`, `7fad786`) | the 25/11 build | `agent_junk1` | `v20k_margin_s1..s3` + phase `v_1118-0058_13_s1` + mulligan `v_1119_hand` | **47.05% [44.9, 49.2]** at 2000 (26/11) — the 25/11 number was 50.9% |
| `2026-11-26_champion_trio` | `82f0e6f` | `1120_clean5000` | `v20k_margin_s1..s3` + the same phase/mulligan | **45.8% [43.6, 48.0]** at 2000 (26/11) |
| `2026-11-26_ens5_champion` (tag `prod-2026-11-26-ens5`) | `82f0e6f` | `1120_clean5000` | `s1, s2, vsnet1, vsnet2, vsnet3` + the same phase/mulligan | **50.275% [48.1, 52.5]** at 2000 (26/11) |

`vsnet*` are margin critics trained on 20 000 **policy games against NETWORK** (`D:/ares/pack/vsnet20k`), not on
self-play: the corpus is the reason they help (LEDGER 183-185).

**Caveat on every bundle frozen before 26/11 14:40:** their compiled classes predate the ocean fix (`1dd52ea`), so their
search read the face-down reward of each unrevealed ocean spot before choosing where to place. The card deck was already
determinized; the oceans were not. Those bundles are historical records of what was measured, not the product to ship.


## How to use

```powershell
# play exactly the frozen version (verifies every model hash first)
powershell -File D:/ares/bundles/2026-11-26_ens5_champion/play.ps1 `
    --mode compare --a AGENT --b NETWORK --games 2000 --concurrency 8 --out D:/ares/tmp/x.json

# freeze a new version out of the current tree
powershell -File tools/bundle_snapshot.ps1 -Name <date_name> -Policy <dir> -ValueModel <dir,dir,dir> `
    -PhaseValue <dir> -MulliganValue <dir> -Note "<what it is>"
```

The launcher prints nothing extra and obeys the same CLI as `SelfPlayMain`, so a bundle is also the thing to hand to a
human game.

## The 25/11 record (recovered from the session log, 26/11)

This is the exact record behind "51%", persisted here because it used to exist only in the conversation:

```
-Xmx16g -XX:+HeapDumpOnOutOfMemoryError
-Dares.agent.search=oneply
-Dares.agent.search.symmetric=true
-Dares.agent.search.pairs=true
-Dares.agent.search.phasePlayout=true
-Dares.agent.search.playout=MULLIGAN
-Dares.agent.search.junkGate=MULLIGAN
-Dares.agent.search.junkMargin=50
-Dares.agent.search.determinize=true
-Dares.agent.search.determinizeSamples=1
-Dares.agent.valueModel=D:/ares/runs/value/v20k_margin_s1,D:/ares/runs/value/v20k_margin_s2,D:/ares/runs/value/v20k_margin_s3
-Dares.agent.valueModel.phase=D:/ares/runs/value/v_1118-0058_13_s1
-Dares.agent.valueModel.mulligan=D:/ares/runs/value/v_1119_hand
-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN
-Dares.agent.models=D:/ares/runs/policy/1120_clean5000
-Dares.nn.model=D:/ares/runs/network3/net_sp_it2.zip
UI difficulty: AGENT
```

Measured with it on 25/11, **1000 games against NETWORK**: peek 50.85% [47.8, 53.9], honest
(`determinize=true`, N=1) **51.6% [48.5, 54.7]**. This is exactly the model set frozen in
`2026-11-26_champion_trio` (the champion + `v20k_margin_s1..s3` + phase + mulligan).

The scripts that ran it are now versioned: `docs/records/2026-11-25_fair_ab.ps1` (the peek/determinized A/B, 1000 games,
`--a AGENT --b NETWORK`), `docs/records/2026-11-25_prodtest.ps1` (the three-case product test), and the surviving log
`docs/records/2026-11-25_fair_ab.log`. They had lived in `D:/ares/tmp` — outside git — which is exactly how the version
became unrecoverable. The log holds only the peek line; the honest line was never written, which is why the 51.6% could
not be re-read from a file.

Two facts that must be kept next to it:

- On 26/11 the same frozen bundle measures **45.8% [43.6, 48.0] at 2000 games**. The two intervals barely touch; the
  difference is 5.8 points at a combined z≈2.1, i.e. the 25/11 number was a 1000-game estimate and has not held up.
  A 4000-game run of the frozen bundle is the measurement that settles it.
- The UI maps its «Ares (learned + search)» radio to `AGENT_V2`, while the 25/11 instruction said «UI difficulty AGENT»
  and every benchmark uses `--a AGENT`. With `-Dares.agent.models2` unset, `AGENT_V2` falls back to the same policy set
  (`NeuralPolicy.choose`: `strongAnswer && !strongModels.isEmpty() ? strongModels : models`) and its two extra heuristics
  (`noEmptyPhase3`, `phase5Rate`) default to off, so the two difficulties should play identically — but the label in the
  UI is not the difficulty in the benchmark, and that is a trap worth removing.

