# KNOWLEDGE - what we know, what is closed, what is open

Read this after `AGENTS.md`. Every claim cites a ledger row (`L###`); the ledger is the evidence, this file is the index.
If the two disagree, the ledger wins and this file is wrong.

Last consolidated: **01/12/2026, 15:30**.

## 0. Bootstrap - the facts that must survive a context reset

1. **The champion is `2026-12-09_j117`** (frozen 09/12): the bricks of `2026-12-08_policyit6` with ONE flag changed, `junkMargin=117` - the gate the 64.96 record was measured with. The stop-baseline fix had put `bestOfStop` in the candidates' units (`round(V*1000)`) against candidates already in milli-units, which shifted the stop baseline by `1000*V(stop)` = -67 milli on MULLIGAN and loosened the junk gate by 1.3 junk-margins: the same bricks read **63.68 % over 8 000** on the current engine. Restoring the gate reads **65.8 % [64.3, 67.2] over 4 000** against NETWORK - +2.1 points over the same bricks at 50, level with the record (L591/L594). **The current anchor is that 65.8, not the older 64.96.** The 64.96 lineage: `2026-12-08_policyit6` = `2026-12-07_phaseworld4` with ONLY the policy replaced, distilled from the searcher's recorded choices - the corpus was written by the first distilled policy (`policyit5_s2`), then `train_policy_ce --prev <that policy>`; two fresh seeds agreed (64.96 at 16 000, 65.11 at 8 000); the loop saturates (+1.45 then +0.86). **Acceptance rule in force**: a candidate is frozen only after two FRESH seeds, each with its own 8 000-game anchor and 5 000-game mirror, both anchors clear of the champion and the mirror mean above 50 (L566/L570). The served player is `2026-12-09_j117`.
   until review 5 corrected it). Its own-corpus AUC is 0.9211 against the deployed 0.9130, and on the common pack it reads
   **0.9126 vs 0.8826** (fresh20k) and 0.9057 vs 0.8688 (planmix) with half the training rows - so the finding is "an 18/11
   critic was beaten by one from `it2`'s games", i.e. **staleness, not on-policy freshness** (L500). Against `planmix`, A/B swap
   with each seat's own value AND phase critics, 2 500 each: **53.14 % [51.76, 54.52] -> ACCEPT** (+3.1; L491) and **56.68 %
   [55.60, 57.77]** vs NETWORK over 8 000 games (57.05 / 56.31), **+2.8 [+1.3, +4.4]** over `planmix` (L507) - the largest jump
   in the lineage, from one brick. Its predecessor,
   `2026-12-04_planmix`, read **51.18 % [50.20, 52.15] over 10 000 games**
   against `it2` (two cells; +1.2, the conditional plan world ADDED to the player's own corpus, L488) and **53.87 % [52.78,
   54.96]** vs NETWORK over 8 000 games (L489). `2026-12-02_it2` was **+2.4 [1.0, 3.8]** over `it1` while its trio was *weaker
   by same-rows R2* (0.6319 vs 0.6455, L460) and read 52.0 % [50.9, 53.1] vs NETWORK (L469). Level rows vs NETWORK on the same
   engine: `2026-12-02_diverse` **50.1 % [48.6, 51.6]** (L435), `2026-11-27_five_it1` **41.8 % [40.2, 43.3]** (L435). The old
   **48.8 %** (L201) was measured on the 27/11 engine, against a NETWORK that could waste phase-upgrade cards, and is
   **retired as a bar**. 51.6 / 51.1 / 50.9 are peek-era numbers that do not reproduce (L178, L189).
2. **The peek was worth +5.4** (51.25 peek vs 45.8 honest at 2 000, L190); honesty is now complete - deck, opponent
   hand, corporations, oceans (`1dd52ea`).
3. **The search is +14.9 over the policy** (30.9 -> 45.8, L179); its value is in the ten non-core menus (L182).
4. **The critic's DATA axis is closed**: policy corpora best at 20k (48.9), deployment corpora 39.2 (L203), volume worse
   twice (L172, L202). The remaining critic axes are features and target.
5. **PPO at 4 000-game steps is noise** (+1.0/0.0/-3.3, L197-199). **One CE iteration from the champion is a null at
   +-2** (50.7 % [49.3, 52.1], L414) - the labels are the champion's own choices, so ~50 % is the fixed point.
6. **A plan cannot be bolted on** (L417, withdrawn): nudging the current player's phase pick measures the current player.
   A plan is tested by training a player IN a world that plays it (L418, `DESIGN.md` §3).
7. **The hand mask is a real confound (268 columns, +1.6, L195/L416); the four plan-code columns are NOT** - corrected 09/12
   (L611): `plan:my_code_bit_0..3`, the last four observation columns, are **constant zero** in every pack (`it3`, `onpolicy3`,
   `planmix`, `plancond2`, `phaseworld4`: 20 000 rows each, one unique value) and at play, so a constant input is absorbed by the
   bias and the channel cannot bias a critic. The card-style closure (L408) is therefore **not** provisional on that account.
8. **The ruler is the league** (`DESIGN.md` §2): past selves + held-out selves + exploiters, cross-play matrix.
   NETWORK and SMART are anchors, never the ruler. Every acceptance is an A/B swap, not a borrowed mirror (METHOD 29).
9. **09/12, the night's closures (keep these before reopening anything)**: the draft critic died on a held-out judge split
   (+0.04, the winner's curse, L585); the fresher teacher `determinizeSamples=2` is a DIFFERENT teacher, not a better one -
   64.9 % [63.4, 66.4] against the champion's 65.8 (L598); the per-decision line tree is **unaffordable by the game's interface**
   (`BUILD_CARD` is offered ~700 times a game; 12.8x per game, no game finished in 5.4 min, L597/L602) though its three defects
   were fixed and pinned (L593/L599); and the two search treatments that had been measured against VOID cells are nulls when
   measured properly - `projectBuilds` 49.4 % [48.0, 50.8] (L600) and the blue-action playout 50.5 % [49.1, 51.9] (L601).
   **The instrument rule this bought**: a treatment must be shown to reach ONE seat and the ONE menu it is asked about before
   any number is read - `ml/treatment_cell.py` (the champion's weights at a second path + `treatPolicy`, swapped),
   `ares.agent.search.playoutExtra` (the one-seated additive playout set), `cell_design` refusing self-pair flag cells, and
   `TreeDriver` pinning its root decision.


> **02/12 (fixed, kept for the era): the NETWORK benchmark crashed on ~50 % of games on this build** (a two-upgrade card applies the same upgrade twice and the 29/11 rule throws, L433/BUGS.md). Every NETWORK number measured since 29/11 is computed on the survivors, and the 48.8 % bar itself is from 27/11 - before the rule. SMART and RANDOM are clean. Treat absolute levels as unmeasured until the benchmark is fixed.

## 1. The state in one table

| what | value | source |
|---|---|---|
| the champion (09/12) | `2026-12-09_j117`: the bricks of `2026-12-08_policyit6` (the policy chain `it5 -> it6`, the phase critic of `phase2`, the masked trio) with **one flag**: `junkMargin=117`, the gate the 64.96 record was measured with. **65.8 % [64.3, 67.2]** vs NETWORK over 4 000; the same bricks at the post-fix gate (50) read 63.68 over 8 000 - the stop-baseline fix had loosened the mulligan gate by 1.3 junk-margins | L591, L594 |
| the previous champion (04/12) | `2026-12-04_planmix`: `it2` with one value member trained on a **conditional plan world + the champion's own play** (40 000 games); **51.2 % [50.2, 52.2]** over `it2` (10 000 games, two cells), **53.9 % [52.8, 55.0]** vs NETWORK (8 000 games) | L488, L489 |
| the previous champion (02/12) | `2026-12-02_it2`: the same policy/phase/mulligan, trio `{it2_s1 (20 000 games written by it1), it1_s1, rot_nocode_s1}`; **52.4 % [51.0, 53.8]** against `2026-12-02_it1` over a swap, **while the trio's same-rows quality fell** (0.6319 vs 0.6455); 52.0 % [50.9, 53.1] vs NETWORK | L460, L469 |
| best NETWORK number, measured | **56.7 % [55.6, 57.8]** vs NETWORK, 8 000 games (two samples), `2026-12-05_phase1` | L507 |
| the bundle before that | `2026-12-02_it1`: trio `{it1_s1, fresh20k_ctrl_s1, rot_nocode_s1}`; 52.8 % over `diverse`, **51.5 % [50.5, 52.6]** vs NETWORK over 8 000 games in two samples | L444, L448 |
| the bundle it replaced | 50.1 % [48.6, 51.6] vs NETWORK, 4 000 games, `2026-12-02_diverse` | L435 |
| the previous champion, same engine | **41.8 % [40.2, 43.3]** vs NETWORK, 4 000 games, `2026-11-27_five_it1` | L435 |
| its configuration | champion policy chain + masked margin trio (20k, R2 0.6557) + phase critic (18k, AUC 0.913) + mulligan (10k, unmasked) + the 13-type honest search | `DESIGN.md` §1 |
| policy alone, no search | 30.9 % [28.9, 32.9] | L179 |
| the peek (unfair) | 51.25 % [49.1, 53.4] at 2 000 - +5.4 over honest | L190 |
| one 2 000-game cell carries | +-2.5; four identical trios span 42.2-50.9 | L173, L204 |

**Numbers that must never be quoted without their era**: 51.6 / 51.1 / 50.9 (peek + short samples), 73.17 % (vs SMART,
old), 49.9 % (2 000 games only), **48.8 % (27/11 engine, before the phase-upgrade rule; the same bundle reads 41.8 % on
today's engine)**. A number without a bundle and a `[CONFIG]` is a memory.

## 2. Which document owns what

| document | owns |
|---|---|
| `AGENTS.md` | the entry point: rules, the map, the commands |
| `docs/KNOWLEDGE.md` (this) | what is closed, what is open, which row proves it |
| `docs/LEDGER.md` | the evidence: one row per question, with config, games, CI, verdict |
| `docs/METHOD.md` | the laws an experiment must obey |
| `docs/DESIGN.md` | the eight bricks, the league, the plan world, what "comparable" means |
| `docs/NOW.md` | the live line, the queue, what blocks what |
| `docs/CRITIQUES.md` | the independent reviews and what was done about them |
| `docs/GAME_RULES.md`, `docs/BUGS.md` | the engine's rules and its known issues |
| `docs/archive/` | history - read only when a row points there |

## 3. CLOSED lines (do not re-open without a new mechanism)

### 3.1 Strength and baselines
- **The 25/11 "51 %" does not reproduce**: the commit that claims 51.6 measures 42.9 today; the frozen 25/11 bundle is
  47.05 % [44.9, 49.2]. (L178, L189)
- **The peek was worth +5.4**; the 25/11 "honesty is free" A/B used 1 000 games. (L190 vs L164)
- **The honest ceiling with this structure is ~48-49**: masked 48.93, N=4 48.48, stack 47.8, ens5 47.65. (L193-196)
- **NETWORK_V2 is not a benchmark** (we beat it 86.4 %). (L188)
- `projectBuilds` -1.8; `policyChoice` on the hand menus -7. (L192, L175)

### 3.2 The critic / value
- **Single critic << ensemble** (40.6 vs 45-50); **the seed lottery is real** (four identical trios span 42.2-50.9);
  more than three seeds saturate. (L166, L173, L177, L167)
- **Volume is not a lever**: 80k games 43.3 vs 48.9 at 20k. (L172, L202)
- **The data axis is closed on both sources**: policy corpora best at 20k; deployment-player corpora 39.2. (L203)
- **Exploration in the corpus is a deliberate weakening** (43.7, L168). **A search-generated corpus is a bad teacher**
  (29.65, L165).
- **Masking the hand is worth +1.6**; four-world averaging +1.2 at 4x cost; they do not stack. (L195, L194, L196)
- **A frozen-scale trio loses 82 %** while its money resolution is better - a training-time effect, pipeline exact. (L401)

### 3.3 Search mechanics
- **The search is +14.9 over the policy**; core three menus alone 33.3 vs 45.8 full. (L179, L182)
- `pairs` ~0; `phasePlayout` +2.6; `determinizeSamples` no gain without masking. (L169, L181, L170)
- **Flat deepening has never paid** (archive `docs/archive/TREE_SEARCH.md`: phase 2 rounds -8, samples=8 -6.3).
- **Forced phase 4 is the BEST** (+8.47) and phase 2 the worst (+1.20) in a paired 300-state fork - the phase table's
  "-19 for phase 4" was selection. (L405)
- **Five "smarter search" changes were tested on 03/12 and NONE pays alone**: a frozen past champion on the playout's other
  seat **52.5 % [51.4, 53.6]** (+0.5 +-0.8, L471); a hand-aware PIMC leaf **50.5 % [49.4, 51.6]** (-1.5, L472); a build
  playout **51.4 % [50.4, 52.5]** (-0.6 +-0.8, L473); their pair **52.2 % [51.1, 53.3]** (+0.2, L474); and the corrected
  engine-pricing cell, which read **+1.77 against `diverse`** (L479) but **REJECTED at 50.79 % [49.41, 52.17]** when the same
  weights played each other with the treatment on one seat (L481) - the +1.8 was the seat effect plus noise. The anchor
  decided whether an effect could exist at all: the same flags were flat against NETWORK (whose phase 3 is empty) and +1.8
  against an opponent with a real action engine, so **a treatment about the opponent's plan must be measured against an
  opponent whose plan is being priced** (L475). **What pays is data, not search**: a member trained on a fresh on-policy
  corpus is worth +2.4 to +3.6 per iteration (L460/L465). And a smart rule can be too rare to matter: the ocean denial
  occurs **0.032 times per game** and is worth ~0.2 points of win rate even played perfectly (L483) - so "does the search
  see it" was the wrong question, and the instrument that closes such ideas cheaply is a `[JUDGE]` line carrying the
  situation.

### 3.4 Learning the policy
- **PPO steps at 4 000 games are noise**; **imitation of the search does not transfer** (47.0, L200) - and one CE
  iteration from the champion is a null (L414).
- The champion is a **fine-tuning chain**: its `ce_metrics` records `prev=1120_clean5000`. A from-scratch policy is the
  recipe that loses (L415).

### 3.5 Fairness
- Determinize the deck, the opponent's hand, the corporations, **and the oceans** (`1dd52ea`). The search must never read
  a face-down reward.

### 3.6 The value trio (NEW, 02/12)

- **Members from different CORPORA beat three seeds of one corpus by ~5 points on the value axis and ~3.3 as a bundle**
  (L427-L432). The content of the extra corpus does not matter (the ten-style rotation and a fresh champion corpus are
  equivalent, L429); the effect saturates at about five points (L430/L431). The deployed trio's members were
  interchangeable (L360), which is why it was under-diverse.
- **This is not the style line**: L408's closure stands. A corpus that looked "stylish" was useful only because it was a
  DIFFERENT sample.
- **The fourth-member rule is NOT established** (L451/L452, review 3): the "fourth member" cell added the worst member
  (same-rows R2 0.5949) and read 49.2 %, which is dilution, not saturation; the `it1` cell replaced the trio's weakest
  member (0.6071) with a better one (0.6234, **+0.017**) and read 52.8 % - a quality upgrade confounded with "a new
  sample". **The first gain** (`diverse`, +3.3) has the signature diversity predicts (its worst member was BELOW the
  champion). The deciding test is a **quality-matched swap**: same-quality member, different corpus. Until it runs, the
  recipe in production is the one the gate now enforces (**three distinct corpora**, L454); the CAUSE of the second gain
  is open. The cost of one more sample is one 20 000-game generation (~3 h at 14 threads).
- **The gate that enforces this is `ml/brick_gate.py`** (L441): three distinct members, champion's mask, at the champion's
  same-rows level, chain counted not typed, called by `league_run` before any cell.
- **What pays is the PLAYER'S OWN recent play, not "a fresh strong sample"** (L484): a member trained on 20 000 games written
  by the past champion `diverse` - same-rows R2 **0.6274**, slightly BETTER than the member it replaced (0.6255) - reads
  **50.6 % [49.2, 52.0]** against the champion, i.e. nothing. The three accepted swaps (`it1` +2.8, `qmatch` +3.6, `it2`
  +2.4) all used a corpus written by the player being improved. So every iteration must generate a NEW self-play corpus, and
  the lever saturates only when the player's own play stops producing new states - which is the argument for a **plan world**:
  a world that plays differently generates states the player would never visit, the only way to add data saturated self-play
  cannot produce.
- **Plan worlds (04/12): the second lever, and the rule that makes one work** (L486/L488). A conditional world (leave phase 3
  when the opponent holds two blue cards; phase 3 21.4 % -> 12.3 % in a probe) trained ALONE is refused by the gate - same-rows
  R2 **0.585** against the champion's 0.625, because a critic specialises for its world. Trained on world + the player's own
  20 000 (40 000 games, same-rows **0.6286**), the same member reads **+1.2 [0.2, 2.2] over 10 000 games** and the anchor rises
  to **53.9 % vs NETWORK** (L489). So the levers that pay are **wider distributions of states** (a fresh on-policy corpus +2.4,
  a world +1.2); the ones that do not are **more samples of the same distribution** (a third iteration +0.4, a foreign corpus 0,
  an extra imitation link 0). A world is a complement to the on-policy recipe, never a replacement, and the next world is a
  different condition, not another lap of this one.
- **The five "world nulls" of 05/12-06/12 are CONFOUNDED with member quality** (L518, review 6, verified): every world member
  was 0.01-0.02 below the member it replaced on the common pack - and the member it replaced was `rot_nocode_s1` (0.6468), the
  STRONGEST of the trio, not the weakest (the wife candidate even replaced `planmix_s1`, 0.6286, with 0.6081). The gate compared
  each candidate to the opponent's `value_1` instead of the member actually swapped, so the downgrades passed. The one positive
  (`planmix`, +1.2, L488) is the mirror image: it replaced `it1_s1` (0.6234) with `planmix_s1` (0.6286), a quality upgrade, and
  its z = 2.35 sits under a Bonferroni threshold of 0.008 over six cells (family-wise error ~26 %) - **not resolved**. What
  stands: the phase-critic refresh (+3.1 self-play, +2.8 vs NETWORK) is a different test (one full-weight brick, same engine).
  The fair test for any world is a **quality-matched swap**; the gate now enforces the trio mean (>= champion - 0.005), and the
  bits class (mean 0.6393) is the first candidate above the champion trio (0.6336).
- **What an income (phase 4) pick means** (L457): it is chosen **broke and behind** - mean encoded cash 0.039 at an income
  pick against 0.067-0.072 at a build pick - with the **same hand** as a build pick (9.4 vs 9.7 cards). The rate barely
  moves with the score (9.1 % behind, 10.6 % ahead), so it is not a panic response; the OUTCOME of a game with an income
  pick collapses (12 % won when behind, 26 % when ahead, against 44 % / 63 % without). Read it as a **marker** of a broke
  position, not as a plan - and the `phaseBias` arms (income up / down against the NETWORK anchor) are what can settle
  whether it also COSTS points.

## 4. OPEN lines

| line | state | next step |
|---|---|---|
| **the plan world** (L418, L421) | the world is generatable and coherent (L419); one lap learns the plan in the policy prior (phase 5: 67 % vs the champion's 5.8 %) but a rate-1.0 world has no phase-3 games, so the critic extrapolated and the player hammered 3 (27.6 %) and lost 30.6 % (L421) | lap 1 at 20 000 games with **every** phase in the profile (3 at 10 %), then the k=1 isolate against `ft20k_ce` (`NOW.md`) |
| **the card-style line** (L408; see also the trio recipe below) | **CLOSED by a control** (L427/L429): with the mask fixed and the plan-code shortcut removed a rotation member reads 54.8 %, but a member trained on the champion's OWN corpus reads 54.2 % - the gain is ensemble DIVERSITY, not styles. The lever it exposed: the deployed trio is three seeds of one corpus (L360), and a member from a different corpus decorrelates it by ~4-5 points | test a trio whose three members come from three different corpora (`C:/ares/tmp/diverse_trio`) |
| **the league** | instruments exist and are used (`league_run.py` for a per-side cell, `bundle_accept.py` for one model set on both sides, `league.py` for the fit - now with GAP errors, L453); the night ends in a verdict | keep the champion frozen; a candidate enters only through its own A/B swap |
| **why an iteration pays** (L451/L460) | **quality is eliminated**: `it1` moved quality UP (+0.017) and gained +2.8; `it2` moved it DOWN (-0.0407 on the swapped member, -0.0136 on the ensemble) and gained +2.4. The one thing both did is train the new member on games the CURRENT PLAYER wrote | **fresh vs on-policy vs different-sample**: `qmatch` (matched quality, it1 corpus) and a corpus from neither the champion's play nor a corpus already in the trio (`w1_merged`) |
| **draw pricing** | the peek is 5.4; N worlds 1.2, masking 1.6, together 0 | a critic on the *distribution* (hand summary + deck composition) - an encoder decision |
| **depth (two-ply)** | designed, never measured on the honest baseline | the afterstate at the player's next decision, averaged over worlds |
| **mulligan2** | the engine has ONE mulligan critic for both seats, so a bundle cell cannot give the candidate its own | add the per-seat property like `valueModel.phase2`, with a test |

## 5. Repeat-error register (paid for, do not repeat)

1. **Never compare across a code/rule/config change** - the 51 % died that way. Every result carries `[CONFIG]`.
2. **Never judge a single update**; the verdict is the slope. 20k = one gradient step.
3. **Never compare a single critic with an ensemble**, nor trios with different seed counts.
4. **Never quote a 1 000-game number as a level** (+-3.1); finalists get 2 000-4 000.
5. **A critic corpus must be the strongest play available** - never exploration, never a search-generated corpus.
6. **An instrument without a split reports the training score.**
7. **A flag that can do nothing must fail, not log** (L410, L412, L416: three nights lost to silent no-ops).
8. **A lesson that is not an executable check will be repeated** - prose did not stop a one-lap cell, `ml/comparable.py`
   does.
9. **A correction carries its own uncertainty**, and prefer the design that cancels a bias to the one that estimates it
   (METHOD 29).
10. **A number without its command is a memory**; the bundle + `[CONFIG]` are the fix.

## 6. The two numbers to keep in view

- **48.8 % [47.3, 50.4]** - the best honest player. That is the number to beat.
- **51.25 %** - the same player with the deck visible. The gap is the size of the prize a legitimately deeper evaluation
  could win back.
