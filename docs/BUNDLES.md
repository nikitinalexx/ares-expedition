# Bundles — a version of the player, frozen

The night of 25/11 left a number ("51% against NETWORK") and no way to bring the player back. Git held the code, but a
player is **code + models + exact flags + opponent**, and three of those four were outside git. This file and the
`tools/bundle_snapshot.ps1` tool exist so that never happens again.

## The rule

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
| `2026-11-25_junk1_margin13` (tag `prod-2026-11-25-junk1`, `7fad786`) | the 25/11 build | `agent_junk1` | `v20k_margin_s1..s3` + phase `v_1118-0058_13_s1` + mulligan `v_1119_hand` | rug: measurement running at 2000 games |
| `2026-11-26_champion_trio` | `82f0e6f` | `1120_clean5000` | `v20k_margin_s1..s3` + the same phase/mulligan | **45.8% [43.6, 48.0]** at 2000 (26/11) |
| `2026-11-26_ens5_champion` (tag `prod-2026-11-26-ens5`) | `82f0e6f` | `1120_clean5000` | `s1, s2, vsnet1, vsnet2, vsnet3` + the same phase/mulligan | **50.275% [48.1, 52.5]** at 2000 (26/11) |

`vsnet*` are margin critics trained on 20 000 **policy games against NETWORK** (`D:/ares/pack/vsnet20k`), not on
self-play: the corpus is the reason they help (LEDGER 183-185).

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
