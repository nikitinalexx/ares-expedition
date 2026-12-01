# KNOWLEDGE — the single map of what we know

> **Read this first; before starting any line, search this file.** Every claim cites a ledger row (`L###`) or a document.
> The ledger is the evidence; this file is the index. If the two disagree, the ledger wins and this file is wrong.

Last consolidated: **27/11/2026, 10:45**. The ruler is the **league of past selves** (frozen bundles + held-out past
selves + exploiters, cross-play matrix) - see `PLAN.md`, "The global goal and the ruler (29/11)". `NETWORK` is a frozen
anchor used once as a curiosity, never the daily ruler; `NETWORK_V2` (86.4% for us, L188) and `SMART` are not verdicts.

> **28/11, the brick map — read `MINIMAL_VALUE.md` §11 before any loop run.** The product bundle scores **46.5 %** vs
> NETWORK with its own frozen classes, flags, policy and masked trio; the same value without the policy, or a
> policy-less player with `mustBuild`, is **1-4 %**. One masked seed of the product's own recipe is 13-17 %, three are
> 46.5 %. A value trained off the player's distribution (self-play only, or a NETWORK-heavy corpus without self-play)
> does not transfer (3.5 % / 12.75 %). 15 % exploration in the value corpus dilutes the labels (R² 0.65 → 0.51, the
> player 46.5 → 23.5 %). *Correction (28/11): at equal size 15 % guided exploration was BETTER - 23.5 % vs 17.75 %, R2 0.51 vs 0.42 (both 10k, same generator and mix); the apparent dilution was the 10k-vs-20k scale gap. The generator is the lever, not the label (L248).*
>
> **The tree is +10.4 (L261/263)** on the same value and opponent; its OUTCOME corpus does not distil (39.7 %, L262/264 - a score without wins). Distil its DECISIONS, not its game outcomes.
>
> **The 2026-11-29 line champion is frozen at D:/ares/bundles/2026-11-29_line (play.ps1, RUN.json, RECIPE.md): 62.05 % vs the 1-ply at 4 000, score 87.6, 20.6 builds/game.**
>
> **RANDOM is a screen, never the verdict.**

---

## 0. Bootstrap — if the context was just summarised, these are the facts that must not be lost

1. **Best honest player: 48.8% [47.3, 50.4] at 4000 games** (`2026-11-27_five_it1`). The honest player does **not** beat NETWORK.
2. **The peek is worth +5.4** (51.25 peek vs 45.8 honest at 2000, L190). Every "51%" was a peeking configuration (L178).
3. **The search is +14.9 over the policy** (30.9 alone → 45.8, L179); its value sits in the ten non-core menus (L182).
4. **Honesty is complete**: deck, opponent hand, corporations, oceans (`1dd52ea`).
5. **The critic's data axis is closed**: policy corpora best at 20k (48.9), deployment corpora 39.2 (L203), volume worse twice (L172, L202).
6. **PPO at 4 000-game steps is noise** (+1.0/0.0/−3.3, L197-199); **imitation of the search does not transfer** (47.0, L200).
7. **The active line is the Five-like league**, with the plan pre-registered in `docs/LEAGUE.md` (no per-step win-rate gate;
   teacher agreement `ml/agree.py` as the signal; judge the slope, not a point).
8. **Versions are bundles** (`docs/BUNDLES.md`): models+sha256+classes+RUN.json+launcher; `[CONFIG]` in every log.

---

## 0.1 The anatomy of a player — every strength claim decomposes into these bricks

A player is not "a policy". It is eight bricks, and **two players are comparable only if every brick but one is identical
in version and strength**. Any comparison that changes two bricks measures nothing (this is how the 25/11 "51%" and the
25-26/11 "seed lottery" confusion happened).

| # | brick | what it is | where it lives |
|---|---|---|---|
| 1 | **engine** | the code and the rules it plays: commit, card set, deck composition | git commit (bundle's `RUN.json`) |
| 2 | **policy** | one model per decision type, its architecture, the corpus it was trained on, the objective and the number of iterations | `D:/ares/runs/policy/<name>` in the bundle |
| 3 | **search** | `oneply` + every flag: `types`, `pairs`, `phasePlayout`, `playout`, `junkGate/junkMargin`, `determinize(+Samples)`, `aggregate`, `symmetric`, `rank`, `mustBuild`, `projectBuilds`, `horizon`, `tree` | the bundle's `RUN.json` flags |
| 4 | **main critic** | the ensemble the search ranks with: which dirs, how many nets, masked hand or not, the corpus and recipe of each net | bundle `models/value_*` |
| 5 | **phase critic** | the critic that decides `PICK_PHASE` (a separate brick, not a detail of #4) | bundle `models/phase` |
| 6 | **mulligan critic** | the critic of the mulligan loop | bundle `models/mulligan` |
| 7 | **opponent** | whoever sits across the table **during the measurement** (NETWORK, its exact weights) | `-Dares.nn.model`, `--b` |
| 8 | **measurement** | games, concurrency, date, CI, and the `[CONFIG]` block | the result row + log |

**The contract for a valid comparison (fill it for BOTH sides before the run):**

- bricks 1, 3, 4, 5, 6, 7, 8 are **byte-identical** (same bundle versions, same flags, same opponent weights);
- exactly one brick differs, and it is named in the sentence with the result;
- when the varied brick is the **policy**, both sides must carry the **same critic ensemble, same number of nets**
  (a single critic was 40.6 against a trio's 45-50: L166 — that is a critic-count comparison, not a policy one);
- when the varied brick is the **critic**, both sides must carry the **same policy bundle** (and the same number of nets,
  or the row says "single vs ensemble");
- when the varied brick is a **flag of the search**, both sides carry the same policy and the same critics.

**Two roles of a critic, never mixed:**
1. as a **brick of the player** it is part of that player's strength (the champion's trio is part of the champion);
2. as a **ruler** for comparing two policies it must be **frozen for the whole line**, otherwise the derivative mixes two
   variables. A policy comparison uses the same ruler on both sides; the ruler's own improvement is its **own** line and
   its own step (and only then a new bundle is frozen).

---

## 1. The current state in one table

| what | value | source |
|---|---|---|
| **best honest player** | **48.8% [47.3, 50.4]** vs NETWORK, 4000 games — frozen `2026-11-27_five_it1` | L201 |
| the configuration behind it | champion `1120_clean5000` + masked-hand margin trio + phase `v_1118-0058_13_s1` + mulligan `v_1119_hand` + the full 13-type honest triple | `docs/BUNDLES.md` |
| masked honest base (no Five-like step) | 48.93% [46.7, 51.1] at 2000 — statistically the same as the above | L195 |
| policy alone, no search | 30.9% [28.9, 32.9] at 2000 | L179 |
| **the peek** (deck order visible, unfair) | 51.25% [49.1, 53.4] at 2000 — **+5.4 over honest** | L190 |
| does the honest player beat NETWORK? | **no** — 48.8 is a coin flip inside its interval | L201 |
| honesty status | deck + opponent hand + corporations + **oceans** all determinized | L191, `1dd52ea` |

**Numbers that must never be quoted without their era:** 51.6 / 51.1 / 50.9 (25/11, peek + short samples, do not reproduce:
L178), 73.17% (vs SMART, old), 49.9% (2000 games only; 4000 gives 48.8: L201). If a number has no bundle and no
`[CONFIG]`, treat it as a memory.

---

## 2. Which document owns what

| document | owns |
|---|---|
| `docs/KNOWLEDGE.md` (this) | the map: what is closed, what is open, which row proves it |
| `docs/LEDGER.md` | the evidence, 1 row per question with config, games, CI, verdict |
| `docs/METHOD.md` | the rules that a new experiment must obey (19 rules, several paid for with a night) |
| `docs/PLAN.md` | the programme: the learning-curve protocol, the league, full decision coverage |
| `docs/FIVELIKE.md` | **the flow itself**: what it is, one step end to end, the league, the four instruments, what 200k games/day buys, and what it is not |
| `docs/BUNDLES.md` | how a player version is frozen and reproduced (code+models+flags+number) |
| `docs/DAY_1126.md` | the 26-27/11 log: the baseline correction, the honesty cost, the Five-like night |
| `docs/NIGHT_1125.md` | the 25-26/11 log: the dep20k collapse, the seed lottery, the corpus laws |
| `docs/PIPELINE_IO.md`, `docs/NIGHTLY.md` | data volume, packing, disk rules, the nightly loop |
| `docs/TREE_SEARCH.md` | the tree/line search design and its measured arithmetic |
| `docs/GAME_RULES.md`, `docs/AI_PLAN.md`, `docs/BUGS.md` | the engine, the AI plan, known engine issues |

---

## 3. CLOSED lines (do not re-open without a new mechanism)

### 3.1 Strength and baselines
- **The 25/11 "51%" does not reproduce.** The commit whose message says 51.6% measures 42.9 today; the same bundle 45.8
  honestly, and the frozen 25/11 junk1 bundle is 47.05% [44.9, 49.2]. (L178, L189)
- **The peek was worth +5.4.** Peek 51.25 vs honest 45.8 at 2000 games, z≈3.9. The 25/11 A/B that called honesty "free" used
  1000 games. (L190 vs L164 corrected)
- **Honest ceiling with this structure is ~48-49.** Masked 48.93, N=4 48.48, stack 47.8, ens5 47.65 — all within noise. (L194-196, L193)
- **The champion and junk1 play the same player** under this config (profiles 9.8/29.6/38.8/6.2/15.8 vs 9.1/32.1/40.7/5.3/12.8),
  and honesty does not change the build behaviour. (L187)
- **NETWORK_V2 is not a benchmark** (we beat it 86.4%). (L188)
- `projectBuilds` is −1.8; `policyChoice` on the hand menus is −7 (the critic's card ranking earns its keep even on a bad
  trio). (L192, L175)

### 3.2 The critic / value
- **Single critic ≪ ensemble**: one seed 40.6 vs a trio at 45-50. (L166, corrected to +5±4)
- **The seed lottery is real**: four trios of identically-trained nets span 42.2-50.9 with identical metrics (L173); a
  median is worse (L177); more than three seeds saturate (L167); ens5 does not survive honestly (L193).
- **Volume is not a lever**: 80k games gave 43.3 both unmasked (L172) and masked (L202), against 48.9 at 20k.
- **The critic's data axis is closed on both sources**: policy games are best at the 23/11 20k corpus (L172, L202);
  games generated by the *deployment* player are worse even when the search is honest — 39.2% (L203), so the earlier
  dep20k result (L165) was not my broken pipeline. The remaining critic axes are **features and target**, not data.
- **Exploration in the corpus is a deliberate weakening**: 43.7 (L168; expected by construction, owner's correction).
- **A search-generated corpus is a bad teacher** (29.65 vs 45.8), and the earlier "AUC 0.96" was in-sample. (L165, METHOD 17-18)
- **Masking the hand identity is worth +1.6** honestly, at zero search cost (L195); averaging 4 worlds +1.2 at 4x cost (L194);
  they do not stack (L196).
- A dedicated critic per menu: the phase critic can be rebuilt from any policy corpus (L171), but **no menu needs one** —
  see 3.3.

### 3.3 The search mechanics
- **The search is worth +14.9 over the policy** (30.9 → 45.8). (L179)
- **The value is in the ten non-core types**: core three (BUILD_CARD, DRAFT_CARDS, PICK_PHASE) alone = 33.3 vs 45.8 full. (L182)
- **But those types are substitutes**: dropping BLUE_INPUT alone 46.7, BUILD_PAYMENT 45.3, STANDARD_ACTION 43.5 — each
  within noise of the baseline. Decomposing the +12.5 menu by menu is not possible at 1000 games. (L182b-d)
- `pairs` ~0 (L169); `phasePlayout` +2.6 (small, L181); `determinizeSamples` without masking no gain at N=3 (L170).
- **Flat deepening has never paid** (TREE_SEARCH.md: phase 2 rounds −8, samples=8 −6.3, build 0, input −1.5).

### 3.4 Learning the policy (Five-like)
- **PPO steps at 4 000 games are noise**: +1.0, 0.0, −3.3 around ~49 (L197-199); the 49.9 did not survive 4000 games (L201).
- **Expert Iteration does not transfer the search**: CE on 8000 honest deployment games = 47.0, 2.9 below the base (L200).
  The search wins by *re-evaluating positions*, not by a better habit.
- Earlier distillation line, same shape: all-13-type distillation worse than four-type; the junkGate loop collapsed; the
  phase teacher −8. (L146-152)

### 3.5 Fairness (hidden information)
- Determinize the deck (L164/L190), the opponent's hand, the corporations (`Determinizer`), **and the oceans** (L191, commit
  `1dd52ea`). The ocean peek was worth nothing (47.3 with it closed vs 45.8 open, noise) but it is now honest.
- **The search must never read a face-down reward**: a build that draws, an ocean spot, a hidden corporation.

---

## 4. OPEN lines, with the next concrete step

| line | state | next step |
|---|---|---|
| **the Five-like programme** | machinery correct (deployment corpus, GAE, PPO, gate), but no step has moved the honest level | run the **recorded protocol** (`PLAN.md`): 5 updates × 20 000 games with a **league** mix, judge the **slope** (1 update = "did it break", KL/entropy/top1), not the point |
| **league** | the ruler is implemented and used: `ml/league.py` (Bradley-Terry, known-answer test), `league_run.py`, `league_accept.py` (the value axis), `bundle_accept.py` (the policy axis), and the night's last step is now a mirror-corrected cell against the frozen champion (`night_loop.py`, `test_league_verdict.py`). NETWORK and SMART are frozen ANCHORS, never the ruler | keep the champion frozen; every candidate enters through its pair's own mirror (a borrowed bias flipped three verdicts on 30/11) |
| **the plan axis (L411)** | OPEN and untested: the 30/11 card rotation ran `planRandom` with `planNudges` OFF, so it closed *card identity* only. The plan code (income / non-green / blue-pressing / build-phases) is the axis NETWORK's 1/2/5 mix points at, but its mix is an association (L405: the phase table was selection) | the plan rotation corpus (`ml/plan_gen.py`, `planNudges` at a partial rate), then `ml/plan_strength.py` (which code wins inside the corpus) and `ml/plan_accept.py` (per-seat codes via `planCode2`). The CARD-style closure (L408) is PROVISIONAL: its two trios differed by hand masking (L416) |
| **draw pricing** | the peek was 5.4; N worlds buy 1.2, masking 1.6, together 0 | a critic trained on the *distribution* (hand summary + deck composition as features) — an encoder decision |
| **depth (two-ply)** | designed in TREE_SEARCH.md, never measured on the honest baseline | evaluate the afterstate at the player's NEXT decision inside the same world, averaged over worlds; target = the 5.4 the peek gave |
| **the 20k corpus protocol** | not yet run on this build | stage 1: one 20k update, guard only (KL/entropy/top1/does it break); stage 2: 5 updates, 100k games, slope |

---

## 5. Repeat-error register (the traps already paid for)

1. **Never compare across a code/rule/config change.** The 51% died that way (L178). Every result carries `[CONFIG]`.
2. **Never judge a single update.** 20k = one gradient step; the verdict is the slope (`PLAN.md`, owner 24/11).
3. **Never compare a single critic with an ensemble**, nor trios with different seed counts (L166, L173).
4. **Never quote a 1000-game number as a level** (±3.1); finalists get 2000-4000 (±2.2 / ±1.6).
5. **A critic corpus must be the strongest play available** — never exploration, never a search-generated corpus (L165, L168).
6. **An instrument without a split reports the training score** (METHOD 18: `value_auc` on its own corpus lied).
7. **Corpora are evidence**: pack the step's corpus, keep the pack, drop the raw (owner 25/11).
8. **Disk**: 1.8 MB per game at 8 rows/type, but 24 MB at 32 rows/type (BLUE_INPUT has ~270 candidates). Check free space
   before generating; 20k games ≈ 36 GB raw ≈ 9 GB packed.
9. **Don't kill a running arm on a guess**; cut the next arm instead (26/11: a 45-minute arm died one minute before finishing).
10. **A number without its command is a memory** (METHOD 20) — the bundle + `[CONFIG]` are the fix.

---

## 6. The two honest numbers to keep in view

- **48.8% [47.3, 50.4]** — the best honest player, 4000 games. That is the number to beat.
- **51.25%** — what the same player reaches when it may look at the deck. The gap is not a bug to restore; it is the
  size of the prize that a *legitimately deeper* evaluation can win back.
