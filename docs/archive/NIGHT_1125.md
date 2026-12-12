# Night 25/11 → 26/11 — why did the dep20k critic collapse the player to 19.45%?

> **Read "Morning report (final)" at the end first.** It matters that every `51.x` figure below the "level" section is the
> 25/11 baseline that **did not reproduce** on 26/11 (LEDGER 178, METHOD §20). The night's relative comparisons were made
> back to back on one build and stand; the absolute level of the shipped player is **45.8% [43.6, 48.0] at 2000 games**.

Owner is asleep. Checkpoints at **2 / 4 / 6 / 8 / 10 hours** after start (start 23:03, 25/11).

## Timers (real ones, not labels)

The harness has no `sleep` tool, so each mark is a background shell that sleeps and then runs
`tools/checkpoint.ps1`; its completion notifies the agent with a snapshot (running processes, newest results, newest
models/corpora, disk, log tails). Armed at 23:03: **T+2h 01:03, T+4h 03:03, T+6h 05:03, T+8h 07:03, T+10h 09:03**.
Work does not stop between marks — the marks exist so that a stuck run is caught, and so that no arm is started that
cannot be measured before morning.

**Fixed at 01:05:** the first arming called `pwsh`, which this machine does not have, so T+2h fired on time and died
with `CommandNotFoundException` instead of printing the snapshot. The remaining marks are re-armed against absolute
times with `powershell -NoProfile -ExecutionPolicy Bypass -File tools\checkpoint.ps1`. (The failed shells for 4/6/8/10 h
are still sleeping and will also error out; ignore their notifications, the corrected ones carry the snapshot.)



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

**Measured at 00:05:** depos20k critic in peek mode = **19.5% [16.5, 22.9]** (600 games), i.e. identical to its honest
19.45%. **The peek mismatch is not the cause.** The corpus peeks, the deployment does not, but the player is just as bad
either way; determinization is a fairness fix, not the explanation.

## The cause, as measured one variable at a time

| arm (honest deployment triple) | vs NETWORK |
|---|---|
| 3-seed champion ensemble on search-free policy play (champ20k) — the shipped bundle | **51.6% [48.5, 54.7]** (1000) |
| **one** seed of that same ensemble (`v20k_margin_s1` alone) | **40.6% [36.4, 45.0]** (500) |
| 3-seed ensemble on the **search-generated** corpus (dep20k, peeking search) | **29.65% [26.9, 32.6]** (1000) |
| one seed on the search-generated corpus (best recipe) | 29.65% |
| one seed, my broken recipe (batch 64, wd 1e-5, hand columns dropped) | 19.45% [17.1, 22.0] (1000) |

Three conclusions, in order of size:

1. **Averaging the critic is worth more than any AUC difference measured so far: one seed 40.6% → three seeds 51.6%
   (+11.0 points).** The level of the shipped product does not come from one good critic; it comes from the average of
   three. This is the first measured lever of the night.
2. Corpus type still matters, but single-vs-single: 29.65% (search corpus) vs 40.6% (policy corpus) = **−11 points**.
   The earlier "−22" compared a single critic with an ensemble, which was an unfair arm.
3. My training-recipe deviation cost ~10 points on the same corpus (19.45 → 29.65).

### The two levers that then died, measured (00:40)

| arm | vs NETWORK | verdict |
|---|---|---|
| 7 seeds of the champion recipe (R² 0.646-0.656 each) | **50.45% [47.4, 53.5]** (1000) | the gain saturates at 3 — a bigger ensemble is not a lever |
| 3 seeds on 40 000 games of policy play with 25% uniform exploration (BUILD/DRAFT), 20% PICK_PHASE, 30% MULLIGAN; R² 0.618 | **43.7% [40.7, 46.8]** (1000) | **the drop is expected by construction, not a finding** (owner, 26/11): every explored decision replaces a chosen action with a random one — sometimes better, often much worse (selling a good card, a bad phase) — so the corpus is a weaker teacher and the critic learns weaker values. The only lesson worth keeping: a critic's corpus must be the *strongest* play available, never a perturbed version of it |
| `determinizeSamples=3` (average the leaf over three determinized worlds) | **48.9% [44.5, 53.3]** (500) | no gain at three times the search cost: the error is the critics themselves, not the world noise — the seed ensemble (+11) already showed where the variance lives |

Coverage of the exploration corpus is why it was tried: the mulligan is declined in 100% of the shipped corpus, a
recorded gap. The gap is real, but paying for it with uniform noise in every menu costs more than the gap is worth.

So the night's picture: the corpus must be the **strongest, unperturbed policy play** (search corpus and exploration both
hurt), and the critic must be the **average of 3** (more seeds do not help). The remaining untested axis of data quality
is volume on that same distribution: 80 000 games of the same policy play are being generated (the old critic was said
to want ~150 000, the shipped one has 20 000).

### Two arms queued off the "3 seeds are the lever" result (01:00)

1. **Volume at the same distribution**: 80 000 policy games (no search, no exploration) → pack → 3 seeds → 1000 games.
   The shipped critic sees 20 000 games and its val loss rises after epoch 1, i.e. it overfits; 5x the games is the
   cheapest untested lever on the *right* distribution.
2. **Ensemble the phase critic.** `PICK_PHASE` is 40% of decisions and its critic (`v_1118-0058_13_s1`) is a single net
   with a corpus that no longer exists on disk (`C:/ares/pack/1118-0058_13` is gone). Three phase critics are trained on
   the `PICK_PHASE` rows of the champion corpus (new `train_value.py --types PICK_PHASE`, validated: 150 179 of the
   160 000 packed rows selected). Controls: shipped single critic (51.6%), one new seed alone, the three-seed average.
   Without the single-seed arm, a difference would confound corpus and seed count — the same error corrected above.
3. **Is the 3-seed level a property of averaging, or of THESE three seeds?** The 7-seed ensemble (which contains s1-s3)
   came out at 50.45%, so the extra seeds did not add. The sharper question: does a *disjoint* trio reach the same level?
   `{s5,s6,s7}` at 1000 games answers it. If it lands near 51%, averaging is the mechanism; if it lands near the
   single-seed 40.6%, the shipped 51.6% is a selected subset and the product is a lottery ticket — which would change the
   whole strategy (seed selection by held-out strength rather than by AUC).

**Answer at 02:00:** `{s5,s6,s7}` = **46.75% [43.7, 49.8]** (1000) against 51.6% for `{s1,s2,s3}`. The two trios are made
of nets with identical training metrics (R² 0.646-0.656 against 0.652, AUC 0.928-0.930 against 0.929), so the ~5-point
gap is **composition, not quality**. The ensembles are not exchangeable, and the shipped 51.6% carries an extra
uncertainty of roughly ±5 points from which three nets happened to be averaged. Consequence for every future product
number: measure finalists at 2000+ games and never quote one trio's number as the level of the recipe.

## THE RESULT OF THE NIGHT: the product level is a seed lottery (04:40)

The control that was supposed to test the corpus instead destroyed the assumption behind every earlier number. All of
these are the same policy, the same triple, the same training code and corpus, honest measurements against NETWORK, and
**all of them were measured tonight on the current build**:

| critic used by the search | vs NETWORK |
|---|---|
| one seed (`s1`) | 40.6% [36.4, 45.0] (500) |
| {s1, s2, s3} — **the shipped ensemble, on this build** | **45.8% [43.6, 48.0]** (2000) |
| {s1, s2, s4} — one member swapped | 44.25% [41.2, 47.3] (1000) |
| {s1, s2, vsnet1} — third member from the benchmark corpus | **50.9% [47.8, 54.0]** (1000) |
| {s5, s6, s7} | 46.75% [43.7, 49.8] (1000) |
| {s8, s9, s10} — trained tonight, same pack, same recipe | 43.3% [40.3, 46.4] (1000) |
| {vol80k s1, s2, s3} | 43.3% [40.3, 46.4] (1000) |
| benchmark corpus trio | 42.2% [39.2, 45.3] (1000) |
| all seven `s1..s7` | 50.45% [47.4, 53.5] (1000) |
| all seven, median instead of mean | 44.75% [41.7, 47.8] (1000) |
| six nets (shipped trio + benchmark trio) | 48.85% [45.8, 51.9] (1000) |

`s1-s3` and `s8-s10` were trained by the same command on the same pack; their held-out metrics are indistinguishable
(R² 0.643-0.652, AUC 0.928-0.930). **Within one build, the trio moves the level from 42.2 to 50.9 — 8.7 points.** So:

1. **The seed is a lever of the same size as every mechanism tried tonight**, and nothing in training metrics predicts
   which three nets are good.
2. **Under the current build the shipped trio is mid-pack (45.8), not the top**: `{s1,s2,vsnet1}` (50.9) and the 7-seed
   mean (50.45) are the best draws. The 51.6% that used to be quoted belongs to the previous build and must not be
   compared with tonight's numbers (see the level section above).
3. Consequently **every critic comparison made tonight by swapping whole trios has an uncertainty of ±6-8 points**, and
   the "ensemble is worth +11" claim must be restated: one seed 40.6 against a trio around 45-47 is about **+6**, and
   against the best trio +10. The honest statement is "+6 ± 4".
4. For the product this is a warning and a lever: a retrain of the recipe fields 43-47 unless the trio is chosen, and the
   choice must be made **by measured strength, confirmed on fresh games**, not by AUC.
The trio composition moves the level by ~5 points between trios of identical nets. With a 1000-game CI of ±3.1, a whole-trio
swap has an uncertainty of ~±6 points. That is the width of every critic effect measured tonight (search corpus −11,
exploration −8, volume −8), so each is 1.5-2.5 sigma — suggestive, not established. From here the design changes to a
**paired one**: keep two seeds fixed and change ONE member, so the trio-composition noise cancels:

- `{s1,s2,s3}` = 51.6% (known) is the anchor;
- `{s1,s2,s4}` isolates the composition term (same corpus, a different third net);
- `{s1,s2,vol1}` isolates the corpus term (same pair, a third net from the 80k corpus).

Without the first control, a 5-point drop of `{s1,s2,vol1}` could not be attributed to the corpus at all.

## The current level is 45.8%, not 51.6% (08:10) — open, with the card change excluded

The shipped bundle (champion policy + `v20k_margin_s1..s3` + the full honest triple) measured tonight at 2000 games:
**45.8% [43.6, 48.0]**. The same bundle was recorded on 25/11 as **51.1% [48.9, 53.3] at 2000** (LEDGER 160). The gap is
5.3 points, about five binomial standard errors, so it is not game noise. What has been excluded and what has not:

- **Excluded by the owner's judgement: the card change.** The base microbe cards starting with two microbes are too
  small a rule to move a player by five points, and the observation encoder never saw them anyway.
- **Excluded by reading the code: my own change of tonight** (`-Dares.agent.search.aggregate`, default `mean`). The mean
  path is arithmetically identical to the previous `logit()` — `sum / nets.size()` — and `symmetricScore` likewise; the
  median is only taken when the property is set. The default deployment path is unchanged.
- **Still open: which code and which bundle the 25/11 numbers came from.** Tonight's runs used
  `D:/ares/runs/policy/1120_clean5000`; the previous session also had `D:/ares/tmp/search4_bundle` in play, and a
  500-game re-measurement of that bundle on this build is running to see whether it holds ~51 today.

Until that is resolved, **51.1% must not be quoted as the level of the current build**, and every number in this file is
labelled with the build it came from (night of 26/11, post-card-change).

**Measured at 08:30 — it is not the bundle.** Three independent policy bundles on this build, same triple and ensemble:

| bundle | vs NETWORK |
|---|---|
| `1120_clean5000` (the champion) | 45.8% [43.6, 48.0] (2000) |
| `agent_junk1` | 46.6% [42.3, 51.0] (500) |
| `search4_bundle` (the previous session's playable bundle) | 46.9% [42.6, 51.3] (500) |

The three agree at 46-47 against recorded levels of 50.9-51.1 for the same policies. So the drop is **global to the
engine**, not to a policy file. The Java changes between the 25/11 measurements and now are: the two-microbe card change
(`1845905`, excluded by the owner), the buffed cards leaving the buffed deck (`ece434e`), the full removal of those classes
and enum values plus their entries in the agent's microbe set and the frontier/Network2 helpers (`2429101`), and tonight's
inert median flag (`0840323`). The agent path was checked for the removal — `MicrobeCards` is read only by the
`preferSet=microbe` handicap (off by default) and `TableResourcesFeature`/frontier/Network2 feed other difficulties, not
`AGENT` — so the removal *should* be inert too, yet the level moved.

**Next step is a bisect, not a guess:** build `1845905^` (the commit before the card change), measure 500 games with
`1120_clean5000` + the ensemble, and compare with 46%. That splits "rules" from "the removal commits" in one run.


## Closing the "it is the aggregate" hypothesis (06:15)

A median over the ensemble instead of the mean (`-Dares.agent.search.aggregate=median`, seven nets) gives
**44.75% [41.7, 47.8] at 1000** — *below* the mean over the same seven (50.45%). So the spread is not a minority of
extreme nets dragging the mean; the nets genuinely differ in usefulness to the search, and a median cannot repair that
(the vote of the mediocre majority wins instead).

The remaining mechanism: a weaker critic is harmful when it *re-ranks the card menu*, i.e. when it overrides the
policy's card choice. That is testable with an existing flag, no code: `policyChoice=BUILD_CARD,DRAFT_CARDS` keeps the
policy's card and lets the critic decide only whether to act at all. If the bad trio `{s8,s9,s10}` (43.3%) climbs back
towards 50% with that flag, the fragility lives in the card ranking and the product can be made seed-insensitive; if it
stays at 43%, the fragility is in the act/stop and money decisions, and the product's level really is a draw.

**Measured at 07:05:** `policyChoice=BUILD_CARD,DRAFT_CARDS` on `{s8,s9,s10}` = **36.35% [33.4, 39.4] at 1000**, i.e.
**7 points WORSE** than the same trio at 43.3%. So the critic's card ranking carries real value even when the trio is the
worst measured, and the fragility cannot be removed by trusting the policy's card instead. (This agrees with the earlier
rejection of the flag on 18/11 and closes the "override less" idea for the hand menus.) The seed lottery therefore lives
in *how well* the nets rank cards, and the only known way to pick better nets is to measure them.


## The decision audit is not a cheap screen yet (03:40)

`judgeAudit` (paired worlds, every candidate played out to the end, opponent NETWORK, two worlds, 150 decisions) was run
for the shipped ensemble and for one seed — a pair whose strength is 51.6% against 40.6%. It does **not** order them:

| audit statistic | ensemble (51.6%) | one seed (40.6%) |
|---|---|---|
| BUILD_CARD, agreement with the played-out best | 41.9% | 41.2% |
| BUILD_CARD, judge's pick gains over the value's | +12.28 pts | +9.09 pts |
| DRAFT_CARDS, agreement | 75.0% | 43.8% |
| DRAFT_CARDS, judge's pick gains | +2.18 pts | +5.50 pts |

The two statistics disagree on which critic is better, and the "best of two noisy worlds" estimate is biased upward (the
world moves one decision by sd ~24 points, the report's own decomposition). At this budget the audit measures the noise,
not the critic. To use it as a screen it needs **at least six worlds plus the out-of-sample split** (`--split 4`), which
is a 3x budget and a separate piece of work. Until then, critic quality is judged by win rate at 1000+ games, and the
audit only tells the truth about *individual* decisions.






## Disk event (00:50)

The 40 000-game raw corpus took 72.6 GB and left `C:` at 29.9 GB — a violation of the "nothing heavy on `C:`" rule and
enough to fail the next pack. `C:/ares/data/dep20k` (35.8 GB) was **moved to `D:/ares/data/dep20k`** (kept: it is the
record of the failed arm, and `ml/value_auc.py` needs raw chunks), `C:/ares/data/expl_pol40k` (72.6 GB) was deleted after
its pack was verified (`C:/ares/pack/expl_pol40k`, 8.9 GB). `C:` is back to **138 GB**, `D:` **270 GB**.


## Stage B (revised at 00:10): give the corpus real counterfactuals

The generator already supports exploration (`ares.agent.explore`, `ares.agent.explore.guided`) — AlphaZero-style root
noise over the search's own scores. Two arms, both with the champion recipe:

1. `expl_pol40k`: 40 000 policy-play games with 25% uniform exploration on BUILD_CARD/DRAFT_CARDS, 20% on PICK_PHASE,
   30% on MULLIGAN (the mulligan is declined in 100% of the old corpus - a recorded coverage gap). Cheap (~30 min).
2. If arm 1 holds the level: the same recipe on a search corpus with **guided** exploration (competent but varied),
   which is the deployment-strength analogue. Costs ~3 h at honest determinization.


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

## Morning report (final, 09:00)

**First, the correction that matters more than anything below: the 51% baseline does not reproduce.** The commit whose
own message recorded "51.6% at 1000" (`7fad786`) was rebuilt in a separate worktree and re-measured today: **42.9%
[38.6, 47.3] at 500**. The current build gives **45.8% [43.6, 48.0] at 2000** with the champion, 46.6% with junk1 and
46.9% with `search4_bundle`. So the card change is not the cause (the pre-change build is the lowest of the four), and the
product's recorded level of ~51% is not the level of any build I can rebuild. Since the 25/11 commands were never stored,
what differed cannot be recovered. `SelfPlayMain` now prints every `-Dares.*` property and the argument list as
`[CONFIG]` lines, so this cannot happen again; METHOD §20 and LEDGER 178 record it.

**The question you left me: why did the dep20k critic collapse the player to 19.45%?** It was three of my own faults,
and each one is now measured:

1. **My training recipe deviated from the champion's** (batch 64 instead of 4096, weight decay 1e-5 instead of 1e-3, and
   I dropped the 268 hand-identity columns with `--drop-prefix`). Fixing the recipe alone moved the same critic from
   **19.45% to 29.65%**.
2. **The corpus was generated by the search**, not by the policy. Every recorded action is the argmax of the critic that
   generated it, so the data encodes that critic's ranking instead of what wins. Same recipe on policy play: the shipped
   level of the previous build. Single-vs-single the search corpus costs ~11 points.

3. **The "AUC 0.96 is much better" claim I gave you was in-sample** — `value_auc.py` has no split and I pointed it at the
   training corpus. The trainer's own held-out AUC for that model is 0.9087, *below* the ensemble's 0.923.

Ruled out by measurement, not argument: determinization/peek mismatch (19.5% in peek mode), afterstate scoring
(`projectBuilds` 19.1%), a damaged export (the loader verifies sha256 and replays the trainer's forward pass), a
degenerate player (93.75% against RANDOM), a phase pathology (9.1/27.0/39.5/8.0/16.4), and a narrow corpus (action
coverage identical to the search-free corpus).

**The finding that matters more than the collapse: the critic ensemble is a lottery.** On this build, trios of nets
trained by the same command on the same corpus score **43.3, 43.3, 44.25, 45.8, 46.75 and 50.9** against NETWORK, with
identical held-out metrics (R² 0.64-0.65, AUC 0.928-0.930). Swapping one member of a fixed pair moves the player by 6.6
points. So any critic conclusion drawn by swapping whole trios — including tonight's — carries ±6-8 points, and the
shipped trio is mid-pack under the current build. Recorded as METHOD §19; the design moved to paired single-member swaps.

**Closed tonight, each with a measurement:** more seeds (7 = 50.45%, saturation), an exploration corpus (43.7% — a drop
that is expected by construction, since 25% of decisions become random and often worse; the owner's point, kept only as
"a critic corpus must be the strongest play"), 5x the data on the same distribution (43.3%), a phase-critic ensemble
(48.6%), averaging over determinizations (48.9%), `nopairs` (47.5%), a median instead of a mean over the ensemble
(44.75%), trusting the policy's card over the critic's (36.35%), and mixing two corpora in one ensemble (48.85%).

**The candidate the night produced:** `{s1,s2,vsnet1}` — the shipped pair plus one critic trained on 20 000 **policy
games against NETWORK** (1.6 h to regenerate) — measured **50.9% [47.8, 54.0] at 1000**, against 45.8% for the shipped
trio on the same build and 44.25% for `{s1,s2,s4}`. A whole trio from that corpus is a bad draw again (42.2%), so it is a
usable *source* of nets, not a better recipe.


**What I would do next** (in order): (0) re-establish the baseline properly — with `[CONFIG]` in every log, measure the
current build at 2000 games on a quiet machine and make that the reference, replacing every 51.x number; then (1) confirm
`{s1,s2,vsnet1}` against that reference at 2000 games and, if it holds, make the benchmark corpus the second source of
critic nets; (2) treat critic selection as an explicit search — train 10-15 seeds and pick the trio by measured strength,
with a 2000-game confirmation on fresh games so the selection is not noise; (3) only then return to the search's depth
(two-ply over consistent worlds).

