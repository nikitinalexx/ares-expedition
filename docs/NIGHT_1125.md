# Night 25/11 → 26/11 — why did the dep20k critic collapse the player to 19.45%?

Owner is asleep. Checkpoints at **2 / 4 / 6 / 8 / 10 hours** after start (start 23:03, 25/11).

## Timers (real ones, not labels)

The harness has no `sleep` tool, so each mark is a background shell that sleeps and then runs
`tools/checkpoint.ps1`; its completion notifies the agent with a snapshot (running processes, newest results, newest
models/corpora, disk, log tails). Armed at 23:03: **T+2h 01:03, T+4h 03:03, T+6h 05:03, T+8h 07:03, T+10h 09:03**.
Work does not stop between marks — the marks exist so that a stuck run is caught, and so that no arm is started that
cannot be measured before morning.


## What is measured and what it is not

- Product config (unchanged, deployment): policy `1120_clean5000`, triple = 13 types + pairs + phasePlayout +
  playout/junkGate = MULLIGAN + junkMargin 50, critics `v_1118-0058_13_s1` (phase) and `v_1119_hand` (mulligan),
  honest determinization (`determinize=true`, `determinizeSamples=1`).
- Baseline: the same config with the **margin ensemble** `v20k_margin_s1..s3` = **51.6% [48.5, 54.7]** vs NETWORK (1000 games).
- The failing arm: the same config with `v_dep20k_s1` alone = **19.45% [17.1, 22.0]** vs NETWORK (1000 games).

## Facts established before sleep (do not re-derive)

| check | result | what it rules out |
|---|---|---|
| `model.json` / `weights.bin` / `reference.json` of `v_dep20k_s1` | kind `value_mlp`, obsSize 1256, hidden 512x256, clip 40, `observationHash 99e231bd30b9cf8e`, reference check passes | a damaged or mis-laid-out export. `MlpValueModel.load` also verifies the sha256, so the runtime numbers are the trainer's numbers |
| sanity scenario set with the new critic | 10/10 obvious moves, 0 gate failures | a broken gate or an obviously broken player |
| new critic vs RANDOM, 200 games | **93.75%** (187/200) | "degenerate player that cannot play"; but it is 4 points below the ensemble's 98% (196/200) |
| ensemble vs RANDOM, 200 games, same triple | **98.0%** (196/200), `V(build)-V(stop) = +2536` | the `+2063` of the new critic is not an anomaly, and `0.0% chose stop` is normal for this config |
| corpus / recipe of the new critic vs the ensemble | batch **64 vs 4096**, weight_decay **1e-5 vs 1e-3**, `--drop-prefix cards:in_my_hand_` **268 columns vs 0**, val R² **0.516 vs 0.652** | "the new critic is better calibrated" — that earlier claim compared AUC across two different corpora with different label means (0.2168 vs 0.1875) and does not hold |

So the failure is **behaviour of the critic in the search**, not a loading fault. The first suspect is my own
recipe deviation (3 knobs at once), which violates one-variable-at-a-time.

### Two further facts, both mine to own

- **The `AUC 0.96` was an in-sample number.** `ml/value_auc.py` has no train/val split, and I pointed it at
  `C:/ares/data/dep20k`, the very corpus the critic was trained on. Held-out AUC from the trainer is **0.9087**, i.e.
  *below* the ensemble's 0.9231 on the same corpus. The claim "the new critic is much better calibrated" was wrong.
- **The corpus was generated with a peeking search.** `ares.agent.search.determinize` defaults to **false**, and the
  `dep20k` generation command never set it: the search scored draw-dependent builds against the real deck order. The
  deployment player is honest (`determinize=true`). So the corpus is not the deployment distribution, and it breaks the
  owner's fairness rule at the level of the training data.
- Corpus shape is **not** the problem: `ml/action_coverage.py` on dep20k (search-on, 3 chunks) and on champ20k
  (search-free) gives the same menu widths and the same concentration (BUILD_CARD entropy 4.07 vs 4.17, top option 19%
  in both, DRAFT 4.34 vs 4.41). "The search corpus is a narrow teacher" is dead.

### The causal test of the peek hypothesis (cheap, no new games)

| critic | honest search | peek search |
|---|---|---|
| margin ensemble | 51.6% [48.5, 54.7] | 50.85% [47.8, 53.9] |
| dep20k critic | **19.45% [17.1, 22.0]** | running |

If the peek column for the dep20k critic comes back near 50%, the cause is the train/serve mismatch on determinization
(a critic that learned values of a peeking player is misaligned with an honest search) and the fix is an honest corpus.
If it stays near 20%, the critic is simply worse and the search is razor-sensitive to critic quality — which is itself a
result worth a ledger row, because it explains the old 27.65% vs 38.58% critic swaps.

## Stage A (0–2 h): the recipe, one variable at a time

1. Pack `C:/ares/data/dep20k` → `C:/ares/pack/dep20k` (one pass; every later trainer reads the pack).
2. Retrain **the champion recipe** on dep20k: `--packed C:/ares/pack/dep20k --target margin --epochs 4
   --hidden 512,256 --batch 4096 --weight-decay 1e-3` (no drop-prefix), seed 1 → `v_dep20k_r2_s1`.
   Pass criterion for the recipe itself: **val R² ≈ 0.65** (champion level), AUC ≈ 0.93 on its own distribution.
3. 1000 games vs NETWORK, honest triple, that single critic.
   - ≥51.6%: the recipe was the cause; go to Stage C (ensemble of 3).
   - 45–51%: same ballpark, no lever; Stage B decides whether the corpus or the critic is at fault.
   - <30%: the corpus (search-generated self-play) is the problem, not the recipe → Stage B2.

## Stage B (2–4 h): is it the corpus or the recipe?

B1 (cheap, decides OOD): build a small corpus of **games vs NETWORK** with the full triple (2000 games), then compute
`ml/value_auc.py` for both critics on it. The critic is asked to judge positions against NETWORK; if the dep20k critic
collapses there while the ensemble does not, the cause is the **distribution** (self-play only), and the fix is to train
the critic on benchmark games as well.

B2 (if A fails hard): train the champion recipe on a **search-free** corpus of the same agent (champ-style). If that
restores ~51%, the search-generated corpus is the culprit: an on-policy search corpus contains only the search's chosen
actions and teaches nothing about the alternatives.

## Stage C (4–6 h): the ensemble, if a single seed holds the level

Three seeds of the best recipe → ensemble; 2000 games vs NETWORK under the honest triple. This is the only arm that is
comparable with the champion's 51.1% [48.9, 53.3] (2000).

## Stage D (6–8 h): the other open levers (only if the critic line is closed by measurement)

1. `nopairs` in honest mode (earlier +3.2 in a noisy sweep, never confirmed honestly): 1000 games, one variable.
2. `junkMargin` sweep {0, 50, 150} on discard/sell menus, 1000 games each, honest.
3. Two-ply on consistent worlds — only if a concrete site can average over worlds instead of leaves.

## Stage E (8–10 h): record and report

- `docs/LEDGER.md`: one row per closed question, with config label, games, CI.
- Short morning report: what the collapse was, what fixed it (or what proved it unfixable), the numbers, next lever.
