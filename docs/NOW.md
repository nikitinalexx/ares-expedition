# NOW - the live line, the queue, and what blocks what



**ONE CELL AT A TIME (owner, 11/12).** A mirror JVM runs with concurrency 14; two of them on a 16-CPU box saturate everything and
every measurement crawls. When several experiments are queued, run them SEQUENTIALLY - one mirror, then the next - and never start
a corpus while a cell is running. If a run must be abandoned to make room, kill the JVM by its command line (the python parent
alone leaves the JVM alive).

## 15/12: the ZERO seed - a from-scratch fighter from the absolute zero (the owner's frame)

**The owner's frame.** Every method so far optimizes the champion's own basin: the current champion sits on a 1-2 km hill,
and a random jump lands in the plain. So the next champion must come from a DIFFERENT SEED - a different basin - developed
from absolute zero with the usual from-scratch flow. The old and the new champion are pitted together ONLY at the very late
optimized stage.

**The seed (generating, `C:/ares/spl/seed_zero`, 20 000 games).** Random decisions in the 1282 architecture (`AGENT_R`, L727:
the legacy `RANDOM` logs 0 rows and cannot be trained on), with the owner's four generator rules: phase 3 ignored maximally
(the dummy plays it, `phase3MinActive=99`), always build in phases 1-2 (`buildAlways` + the `UniformRandomAgent` non-stop),
stop-vs-action -> action in phase 3 (`PERFORM_BLUE_ACTION`), and the expensive standard projects only above 50 MC
(`spMinMc=51`, the `STANDARD_ACTION` SP filter in `UniformRandomAgent`). ~2 games/s, ~10 k rows per 60 games.

**The flow (`docs/PLAN_ZERO.md`, at the critic).** Cycle 1 on the zero seed, cycles 2-3 at 12k with the seed's rules off, each
cycle: the pack, the trio, the phase, the mulligan, the policy; the ladder against the SERVED champion, the bar pooled
>= 52.5 % [CI low > 50.5] both seats + the shape signature. Pre-screen: PS-0 (the seed fires: phase 3 ~5-10 %, p1+p2 >= 0.50,
rows > 0), PS-1 (the basin: the cycle-1 player's mix vs the plain `AGENT_R`'s, L1 >= 0.10 above the trio's noise floor),
PS-2 (the cycle-1 ladder vs the champion).

## 13/12 (night): the phase-Q line is SIGNED - a candidate-aware Q from cross-fitted terminal labels

**The first new signal in months.** The three fresh co-planners (game economy, architecture, learning signal) were run per
the owner's protocol and their proposals were checked against the ledger, not adopted. `ml/judge_crossfit.py` on the L702
pilot log: on the 146 audited PICK_PHASE decisions (4 paired worlds), the within-game cross-fit reads **+2.74** margin
points per decision [2.04, 3.51], **split-half reliability 78.8 %** (chance 20 %), and the mean survives dropping the top
10 decisions (+1.80). That is a real, stable terminal ordering - **but it is an ORACLE over the phase-start `v`, not the
deployed playout** (`applyOn(PICK_PHASE)` ends at `performStateTransferFromPhase(copy, 0)`; the served picker is
`roundScore`, `phasePlayout=true`). The record's prior over the deployed picker is ~0 (L585 +0.04, L50 +0.56).

**The signed plan** (`docs/PLAN_PHASE_Q.md`; the adversarial critic refused twice and signed after six edits plus two
residual clauses): a candidate-aware `Q(s,c)` (`MlpPhaseModel` shape, 6 candidate features), target = menu-centred,
winsorised (+-3 sd) paired-world mean terminal margin; treatment = a hard switch in the band
`playout_top - playout_second < T`, default OFF, `phaseQ` + `phasePlayout=false` fails startup.
- **P0-A** (ceiling, no training): the within-game cross-fit over the **playout's** pick, game-clustered. Bar **>= +1.0**.
- **P0-B** (the licence): a **capacity-matched** learner (~108 parameters: candidate features x a pre-registered 17-summary
  state set), trained on 350 games, validated on 150 **game-disjoint**, **banded**. Bar: clustered CI low > 0, mean
  >= +0.5 / treated, winsorised-5 % >= +0.25, positive >= 45 %, drop-top-5 > 0, agreement with the fold-B pick
  >= reliability - 0.10 and >= 45 % raw. **Kill on any one.** The 5 000-game corpus and the level are downstream only.
- **Pre-registered before the dump was analysed:** `N = 100` treated decisions; `T` = the smallest band with >= N treated
  on the **train** split (never the argmax on the licence sample); the level = two independent 16 000-game arms vs NETWORK
  (700/701), the **unpaired** difference CI low > 0 **and** the absolute point >= 67.0 (L574).
- RULE ZERO: a P0-A weakness goes to the 16-world tail diagnosis; P0-A strong + P0-B fail goes to a capacity/corpus-matched
  2 000-game learnability run before the mechanism is called dead; all fail -> the continuation teacher (priced, ~2 days).

**Instrument (built, suite 309/0/3):** `JudgeDump` writes one JSON line per audited decision (game id, seat, round, the
1282 obs, candidate ids/features, the [4][5] matrix, the phase-start `v`, the playout's pick, the policy's pick, the
`argmax v`, the top-2 gap, the picker tag, `phasePlayout`); `judgeSample` (default 1 = the old audit) spreads the P0
audits across games/rounds; `judgeDump` without `judgeAudit` or with `judgeSample=0` **fails startup** (the no-op rule).
P0-ran: 500 games of the served bundle, `judgeSample=0.02`, `judgeMax=500`.

**P0 result (L712): the 4-world judge fails over the deployed playout.** 466 audited decisions over 305 games: the
ceiling is **-2.25** [-4.72, +0.46] (positive 23.4 %), in the pre-registered band **-3.73** [-6.62, -0.51]; split-half
reliability **33.6 %** (chance 20 %); the 108-parameter learner -2.09 [-4.12, -0.14] with agreement 27.7 %. But
in-sample the 4-world oracle over the playout's pick is **+8.38** (median +3.25, positive 64.4 %; the playout equals it
on 35 % of decisions), so the headroom exists - **4 terminal worlds cannot select it**, and the pilot's 78.8 % was a
property of the depth line's divergent states. The **16-world tail diagnosis** (100 decisions) is running; if it
survives, the label is real and the corpus needs 16 worlds (x4); if not, the mechanism is dead and the continuation
teacher is the named constraint change.

**L713 - the uniform population is dead, the high-spread line is a replicated licence.** The 16-world diagnosis
(100 decisions) reads +4.63 [-1.41, +10.21] on the uniform sample (n=32 val, reliability 40.6 %, learner -1.14): positive
but not significant. **Stratified by the terminal candidate spread**, however, the 4-world cross-fit over the playout's
pick is **+7.10** [+2.41, +11.95] in the top 20 %, **+14.68** [+6.85, +22.64] in the top 10 % (n=48, reliability 52.1 %),
**+20.80** [+8.45, +32.90] in the top 5 %; the 16-world dump reproduces it (top 10 %: +15.68, positive 70 %). The playout's
own top-2 gap is **uncorrelated** with the terminal spread (r = 0.070), and the cross-fit is negative in every top2Gap
quartile - so the playout is myopic exactly where the choice matters, and its confidence cannot gate the fix. The next
plan (v3, built with a fresh co-planner): a **spread-gated candidate-aware Q**, trained on a 4-world judged corpus and
gated by the **Q's predicted spread**; pre-screened by (a) corr(Q spread, actual spread) and (b) the gated paired gain on
held-out games. If the Q's spread is as uninformative as the playout's gap, the next attempt is a state-feature gate,
then the continuation teacher.

**L714 - Q0.1 kills the high-spread licence before any corpus.** The v3 co-planner named the cheapest kill: the
+14.68 stratum was selected by a spread computed on **all four** worlds, including the two that score the gain. Recomputing
with the spread on the **choosing** fold only: fold A top 10 % **-0.10** [-6.95, +6.72], fold B **+5.01** [-3.63, +13.66],
top 20 % +1.07/+1.93 - the pre-declared bar (>= +4.0, CI low > 0) fails. **The stratum was selection on the scored fold,
not a learnable state property.** The phase-Q line stops here. The next attempt is **N1, the horizon**: a 2-round phase
playout (`pick2`) scored by the same 4-world terminal margins, a search-shape change with no learning and no corpus.

**L715 - N1, the horizon, is killed by its signed pre-screen.** A 2-round phase playout changes the pick on **59.2 %** of
decisions but buys only **+0.65** [-0.32, +1.68] terminal margin points over the live 1-round playout (positive 31.3 %,
n=483, 302 games) - the bar was mean >= +4.0 with CI low > 0. The playout's myopia is **not** a one-round-vs-two-round
artefact; the same null as the generic horizon lever, now on the strongest search feature. The phase-Q line (L712-L714)
and the horizon line (L715) are both dead. The next attempt is **N2's pre-screen**: a 1-2 h ordering-stability check -
re-judge a small fixed set of decisions under a **different continuation** (`judgeOpponent=NETWORK` vs `AGENT`) and
measure the candidate-ordering correlation. If stable, the label is not policy-conditional and N2 is not worth its ~2
days, leaving N3 (the ruler, the owner's call); if unstable, N2 has a lever.

**L716 - the null: the 4-world judge's phase ordering is nearly random, and the ruler is the binding constraint.**
The same-continuation split-half ordering Spearman is **+0.126** [+0.074, +0.182] with argmax agreement **32.8 %** at 4
worlds (464 decisions), and **+0.223** [+0.107, +0.336] / **44.0 %** at 16 worlds (100 decisions). The phase candidate
ordering is dominated by each world's deal; the 4-world judge cannot rank phases, so the N2 pre-screen (is the label
policy-conditional?) is undecidable at 4 worlds and the Q/horizon lines inherited this noise. The next attempt is
**N3's scaling pre-screen**: 100 decisions at 64 worlds (~2 h), the 32/32 ordering Spearman and argmax agreement. If it
reaches >= 0.5 / >= 65 %, the ruler is affordable and a 64-world judged corpus is the next plan; if it saturates near
0.25, the terminal-playout judge cannot rank phases at any affordable W, and the next constraint change is a **different
label** (a model of the phase's effect without terminal playouts) or the owner's own games, priced before it is proposed.

**L717 - N3: the label ordering approaches the bar, the value does not.** At 64 worlds the 32/32 ordering Spearman is
**+0.468** [+0.370, +0.565] (argmax 50.0 %; Spearman-Brown predicted 0.53-0.71), but the 108-parameter learner's banded
value is still **~0** (-0.31 all, -0.27 band, CI covers 0) on 100 decisions. Even a near-reliable label yields a learner
no better than the playout, so the 144 h 64-world corpus is **not licensed**. The label's ordering does scale
(0.126 -> 0.223 -> 0.468), which says the noise model is right; the value is the blocker. RULE ZERO: the next attempt is
the **cheap-label first task** (1 h, the existing 466 decisions) - a learner on a **non-terminal** phase payoff (the
immediate round's TR/income/resources, which needs no playout) to test whether any affordable label carries value; if
yes, the design is ~2 days; if no, the next constraint change is the owner's own games (priced) or the ruler. A fresh
co-planner is building the v4 direction now.

**L718 - v4.1, the live opponent model, is NULL.** The one-seat cell (the served champion 2026-12-12_ach1282, the
byte-identical `_treat` copy on C:, `treatPolicy` + `opponentPick=POLICY`, 4000 games/direction, A/B swap, unpaired)
reads forward **0.5231** [0.5076, 0.5386], reverse **0.477**, **pooled 0.500 [0.489, 0.511] REJECT**. The forward's +2.3
was the AGENT-vs-AGENT_V2 **seat** effect - exactly what the swap cancels (L574); the `[OPPONENT-PICK]` counter fired, so
the policy path is live, not a no-op. The uniform opponent in the phase playout is **not** a strength defect: pricing the
real opponent's concentration (phase 3 ~30 %, phase 4 ~12 %) does not pay. The phase lever is now closed on every axis
the record has measured (Q, horizon, opponent model). RULE ZERO: the next attempt is the **cheap-label value task**
(1-2 h: a learner on a **non-terminal** phase payoff at the existing 466 decisions plus a small cheap-label dump), then
the **ruler** (sequential stopping / a lower-variance paired design), priced before proposed. The owner's own games are
**not** re-proposed (his explicit instruction); the 144 h Q corpus is not licensed (value ~0 at 64 worlds). The 20k corpus
arm 3 was stopped to give the cell the CPU (15k/20k; arm 3 to re-run).

**L719-L722 - the end-game line: a real decision-level signal, a null win rate, a POSITIVE margin.** The end-game
stratum (the window `max(oxygen_left, temperature_left, oceans_left) <= 0.5`) is the first held-out, game-clustered signal
over the deployed playout: **+1.79** [+0.96, +2.67] per window decision (n=118, 97 games; wins5 +1.69, drop-top-5 +1.17),
while the mid-game is -1.31. The signed plan added a `terminalWindow` branch (the exact full-game `endMargin` instead of
`V` in the window; a misfire is a cost, not a fallback) and the one-seat cell (terminalWindow=0.5, 4 000/direction, A/B
swap): the **win rate is null - 0.495 [0.484, 0.506]** - but the **continuous margin is +1.67 points/game** (forward
+0.55, reverse +2.78). So the decision-level gain did not transfer to the win rate at 8 000 games, while the margin
readout sees an effect the win rate cannot resolve - exactly the case the plan flagged. The average margin is not
winsorised and the per-game distribution is not recorded. The next attempt is the **margin ruler's validation** (the L703
known-effect pair at 4 000 x 2, ~1 day): if the continuous margin orders the known +2.8/+2.4/-14 players correctly, the
end-game +1.67 is a **ship proposal to the owner**; if not, the win-rate null stands and the end-game line closes, handing
the search to a new label/architecture constraint change, priced.

## 12/13: the strength line is CLOSED by measurement, and the ruler is the binding constraint

*(Superseded 13/12 by the phase-Q line above: the closures below are findings about designs, not the end of the search -
RULE ZERO. The ruler remains the binding constraint for any cell, and the phase-Q plan measures from 16 000 x 2.)*

Today closed the last two axes with numbers, not opinions: the observation (L701 - the 2-column engine bump is a linear
functional of the 83 class bits, 0 information, and the served trio already prices the encoded engine at V t +23.2/+27.4
against the margin's +18.7/+20.7) and the search (L702 - the PICK_PHASE line costs 36x and picks WORSE on the 40 % of states
where it diverges: +0.35 margin points, positive 16.4 %, against an oracle's +2.51). The pilot also exposed two live silent
no-ops, now refused at startup and pinned.

The final question was the ruler (L703): three candidates with KNOWN play effects (+2.8, +2.4, -14) were remapped to 1282 and
scored on the foreign ruler - the static score ranks them EXACTLY BACKWARDS (rho = -1; the -14 player reads best), and the
mirror's two known pairs are transductive. So no instrument cheaper than a 16 000-game level orders a 1-point difference, and
every remaining mechanism is smaller than that.

Program: accept the player (65.83 pooled, the strongest measured, the two correctness fixes, league clean), keep the gate and
the disk instruments, and spend the next nights on the game's correctness (BUGS #3) and the UI. Another corpus, layout or
architecture is 0 for 3 at parity - the record now says so with rows, not with a feeling.

## 12/12 (night): the value-freshness line is CLOSED, the disk paid for the instrument

S2 was signed to settle whether a from-scratch member on the SERVED player's own play can hold one slot of the real trio.
A 1 000-game 1282 pack of the served player against NETWORK (`served_net1282`, 87 677 rows) became the first 1282 pack that
JUDGES - every earlier one was written by the candidate's own generator. On it the member reads **-0.0309 by its slot**
(0.4904 against 0.5213), below the pre-declared -0.010; on the player's own pack the same bytes read +0.0241. The difference
is the pack. C2's 20 000 games are refused, and the lever "more of the player's own recent play" is closed for this player
(L699).

What the day bought instead: the gate's blindness is written down and its ruler exists (L697); the disk's CLOSED class
deleted 63.2 GiB of closed-branch provenance in one verified run (L698); and the next line is named - the 2-column
used-count of activated blue cards (L691), priced by a paired level at 1282.

## 12/13 (the working protocol, owner): plans are built jointly, then held to a verdict

A plan is formed **with at least one subagent** (a co-planner given the facts - rules, architecture, constraints - and the
question), implemented by me alone once signed, and judged by the adversarial critic before it runs. When a plan is exhausted,
a NEW co-planner is launched for the next one; the queue is never allowed to run empty. The critic judges; the co-planner
generates. Today's first application: three fresh lenses (the game's economy, the architecture of the value/policy, the
learning signal) were launched to build the next strength plan together, not to grade one I had already written.

## 12/13 (the permanent task, owner): the search never ends

**The permanent task is to find a better player. There is no end state.** Every "closed" row in the ledger is a fact about a
DESIGN, not a ceiling on the player: it retires a line and hands the search to the next one. A reply that closes an axis
without naming the next attempt is an unfinished reply; a reply that says "we are strong enough" is a wrong reply.

**The standing queue** (a closing item is replaced, never left as the last word):
1. The 20 000-game 1282 self-play corpus (generating 13/12) -> one value member at the deployed recipe -> one slot of the
   real trio -> gate on `served_net1282` -> mirror 2 000/dir (bar 49.5) -> level 16k x 2 (bar 67.0). Closes the VOLUME axis
   with the strongest generator, or licenses the level.
2. If the volume closes: the owner's own games as data (the only genuinely new information; needs his rule change), a ruler
   below 1 point (sequential stopping, never built), or a new architecture (a sequence encoder over the game's history - the
   observation is a snapshot, the game is a sequence; no measured deficit, a bet with a plan).
3. Never "nothing left": if a class closes, the next class is named in the same reply with its cost.

## 12/12 (evening): the Test player on Heroku had NO configuration at all

The deployed player was the raw policy - "only standard projects, builds nothing" - and the cause is not the champion: the
agent reads `System.getProperty("ares.*")` only, so neither a Spring property file nor a Heroku config var reaches it, and
`SPRING_PROFILES_ACTIVE=prod` being set only proves that the prod file was read, not that it could configure anything. The
Heroku default web process for Spring Boot also ignores `$JAVA_OPTS`. The configuration now lives in the **`Procfile`** at the
repo root (the champion's RUN.json flags, model paths at `models/` in the slug) and `ProcfileConfigTest` checks the artefact
itself. The pass/fail after a deploy is one grep of `heroku logs` for `SEARCH` and `POLICY`; `[SEARCH] OFF` or
`[POLICY] NO MODEL LOADED` means the flags did not arrive (L695/L696). The push is the owner's; nothing is red in the tests
this change touches (21/21 + 3/3).

## 11/12 (evening): the live line is the WARM START

The card line is closed by rule (L663). The card-objective and the per-card yield are done; nothing about a card is measured
except by the value net. What is live:

1. **The warm start** (L675/L677): fine-tune the padded champion (the 1260 remap, whose BUILDER columns are exactly 0.0000) on a
   small 1260 corpus. 2 000 games give **42.05 % [40.52, 43.58]** in the mirror against the remapped champion - 6 points better
   than a from-scratch member with ten times the data - and the BUILDER weights move to 0.006-0.007 (2 000 games) / 0.040-0.057
   (20 000). This is the only mechanism so far that buys the correctness fix without paying the play.
2. **The queue**: an 8 000-game corpus generated by the champion WITH a recipe (champ12k, running) -> fine-tune --init-from
   -> mirror -> if the lower bound clears 45 %, the **LEVEL cell** (8 000, seed 700: ship at >= 66.0 with the lower bound >= 65.0).
3. **If the warm start plateaus below 45 %**, the untested variable is CONTRAST: no corpus on disk has a different POLICY on the
   other seat, and the champion's own trio was trained on a mixture of worlds (planmix = a world + own-play). The shape to
   generate: gen_corpus --bundle <champion> --opponent-bundle <a frozen past self> --matchups AGENT:AGENT_V2:1, still self-play.
4. **What must not be repeated** (L674): a cell whose two sides differ in anything but the declared brick (	reatment_check now
   refuses it), a corpus with no generator record, a metric (R2/AUC) used as a gate, and a claim cited by an L-number that does
   not exist (ml/ledger_check.py).

Updated 07/12, 17:30. Older day-notes are in `docs/archive/`.

## 05/12 (afternoon): the wife's exploit was MEASURED WRONG - and review 5 caught it

**The correction (L500)**: the data does **not** show the player feeding a fatter engine. `ml/phase3_feeding.py` prints
`won when picking 3` then `won when NOT picking 3`; I read the two columns the other way round, so two ledger rows reported a
penalty that is an advantage. Re-derived with a cluster bootstrap over games: in the "he is fatter" stratum picking phase 3
wins **+1.43 pp [+0.79, +2.13]** MORE, not less. The exploit claim is **withdrawn**; what survives is descriptive - the
champion trims phase 3 by 4.9 points when the opponent's engine is up (36.1 % -> 31.2 %), and the residual picks do at least
as well. **L501 then showed even that trim is a confound**: holding the round fixed, the call rate depends on OUR blue cards
(0.21 at 0 -> 0.35 at 6+) and is flat in the opponent's (0.31-0.35 at every level), so own and opponent engines were moving
together. The plain answer to the owner's question is therefore **no: the player does not price the opponent's engine when it
picks a phase**, and that is the asymmetry a human uses. The instrument now spells its columns out and prints the interval.

**What happened**: she knew the computer would pick phase 3, built strong phase-3 (blue) cards, activated them every time it
did, and won again. The mechanism she exploited is real *in the game* (every player takes part in the called phase, so a call
feeds the opponent's engine) and the engine already models it in its phase playout - but our own games do **not** show the
champion losing those calls (L500), and its call rate does not move with the opponent's engine at all (L501). So the exploit is
not a leak in the data; it is an **asymmetry the player does not represent**, and the thing to build is a world where the
opponent's engine is genuinely fatter - which the running wife world is not (its blue stock is not higher, review 5).

**The world built from it** is now a **distribution probe, not an exploit test** (review 5), and its cell is in: a member
trained on it, added to the player's own corpus and swapped in for the oldest value member, reads **49.18 % [47.80, 50.56] ->
REJECT**, both directions below 50 (L503). So the non-caller world is not a lever, and "stale" alone is not sufficient for a value
member - the phase critic paid because it was stale **and** decisive. It holds an opponent that refuses
to call phase 3 (`-Dares.agent.phaseProfile2=...`, 3.5 % of picks against our 26.5 %) with the engine code 6, at 12 000 games.
It does not model a fatter engine: its `blue_cards_count` at phase picks is **0.241 against our 0.290-0.301**, so the cell
"against the champion playing the engine plan" is really "against a champion that does not call 3", and it is named that way
now. Whether a player trained against a non-caller generalises is still worth one cell; stopping "the leak" is not, because the
leak was a reading error.

**The owner's model of the missing concept** (L504): build for phase 3, do **not** call it, let the opponent call it, and spend
phases 1-2 on income - "the golden mean wins, so with growth he will find it; he just has no such concept and no data to extract
it from". Written down as a reason and a prediction: a **mirror cannot teach it** (both seats call equally, so "let him call"
is not a deviation that pays - the same structural point as L484, but about the OPPONENT'S PLAN instead of the sample), so the
world that can is the **abuser**: seat B with a fat engine (`--opponent-active-cards`, built tonight) that calls phase 3 heavily
(`--phase-profile2 3:0.55,...`). Predictions: the member beats that abuser more than the champion does, and its own phase-3 rate
**falls** as the opponent's engine grows (`ml/phase_gradient.py`) - which no champion has done yet.

**Night 05/12 -> 06/12, corrected by review 6 and by the owner (L518/L519)**: the five "world nulls" (49.2 / 49.5 / 47.1 /
48.7 / 48.3) are **confounded with member quality** - every world member was 0.01-0.02 below the member it replaced, and the
member it replaced was `rot_nocode_s1` (0.6468), the STRONGEST of the trio, not the weakest; the gate compared against the wrong
baseline. The one positive (`planmix`, +1.2) is a quality upgrade and z = 2.35 sits under a Bonferroni threshold of 0.008 over
six cells (~26 % family-wise) - **not resolved**. What stands is the phase-critic refresh (+3.1 self-play, +2.8 vs NETWORK),
which is a different test. The gate now uses the trio mean (>= champion - 0.005), the bits class (mean 0.6393 > champion 0.6336)
is the first candidate above it, and the fair test for any world is a **quality-matched swap**. Also measured: `BUILD_PAYMENT`
has a single candidate in 84.7 % of rows, so it is not a lever (L519).

**OPEN (owner's decision): the engine-strength column** - the one lever the night did not close. Why a column and not a world:
behaviour is learnable (-0.402 weight when the count is masked, L510) but loses to the count while the count exists, and the count
is genuinely informative (masking it costs 2.5 points, L511). The INCOME world was the other candidate and it is a null too
(**48.7 % [47.3, 50.1]**, L512, with 1+2 at 60.5 % of picks): 1-2 quality lives in the build/upgrade menus the SEARCH decides,
so a value member cannot improve it - the lever there is a teacher (a policy corpus), not a corpus for the critic. Design sketch, to be judged before any code: encode the opponent's
engine in the count's units, e.g. `ctx:opponent_engine_score = sum over their blue cards of (activations last round + 1)` or a
composition summary (how many of their blues are per-round actions vs one-shot), and add the same for ourselves so the difference
is representable. The proxy test that must pass before training: in a regression of the VALUE on the new column with the count
included, the new column must carry weight (otherwise it is a second proxy of the count), and the same ablation that gave -0.40
must then give the same number WITH the count present. Cost: every brick retrains (value trio, phase, mulligan) on the existing
packs - there is no new data step, because the encoder change re-derives the observations - and a new common pack for the gate.

**The complement the owner named - the INCOME specialist** (queued after the abuser, L504/L505). His reading: the wife can
afford to skip phase 3 because she plays 1-2 much better, so the player's real deficit is the economy, not the phase rule. A
world for it: `gen_corpus --phase-profile 1:0.35,2:0.35,4:0.10,3:0.10,5:0.10` (1-2 heavy, every phase kept >= 10 %), a member on
world + own, one brick replaced. Checks: the cell, and two instruments that already exist - `ml/phase4_state.py` (is income still
a "climb out of a hole" move or a planned one?) and the economy curve in its output (hand, megacredits, buildable cards per
colour at the moment of the pick). A plan world of this shape paid +1.2 when it was about phase 3 (L488), so the prior is a
small gain, not a leap.

**Two instrument bugs found on the way** (both would have hidden work):
- `run_cell(..., swap=True, extra=...)` played the treatment on the forward direction only, so a swapped average compared a
  treated side with an untreated one - fixed and pinned (`test_league_extra_swap`).
- the gate compared phase/mulligan bricks by their own training AUC against a constant measured on another corpus; the
  deployed mulligan reads **0.5664** on the common pack, not 0.9132 (L493). Same-rows comparison now, with a test.

## 05/12: the oldest brick was the live one - the phase critic

**Champion: `2026-12-05_phase1`** - `2026-12-04_planmix` with **one brick replaced: the phase critic**, trained on `it3` -
**`it2`'s** 20 000 games from 03/12, not the current player's (the record said otherwise until review 5). On the common pack it
reads **0.9126 against the deployed 0.8826**, with half the training rows: the finding is **staleness**, not on-policy
freshness. Against
`planmix`, A/B swap with each seat's own value AND phase critics: **53.14 % [51.76, 54.52] -> ACCEPT** (+3.1, L491) - larger
than the plan-world corpus (+1.2) that was meant to be the innovation of the week.

**Why nobody had tested it**: `league_run` refused any pair whose phase critics differed ("the JVM has one phase critic"), so
a bundle that changed its phase critic could not be measured at all. The engine reads `.phase2`/`.mulligan2` per seat; the
runner now wires both and a test pins it. A missing capability hid a real lever - the same lesson as the treatment keyed to a
policy path (L481).

**Already in the same vein** (04/12): the champion's phase picture against `it2` - nearly the same plan with a tilt away from
phase 3 (32.6 % vs 34.2 %) and into income (10.2 % vs 8.7 %); a single-direction 200-game win count is *not* a measurement
(46.75 % there against the 51.2 % swap, L490).

## 04/12: the plan world is the second lever - and the only one that paid

**Champion: `2026-12-04_planmix`** (frozen 04/12, pointer moved, `tools/play_web.ps1` serves it and now reads the pointer
instead of carrying a hand-written path). It is `2026-12-02_it2` with **one value member replaced**: `planmix_s1`, trained on
40 000 games = the **conditional plan world** (20 000 games where phase 3 halves, 21.4 % -> 12.3 %, when the opponent holds two
blue cards) **plus** the champion's own 20 000. Same-rows R2 **0.6286** (gate green, chain 3). Two independent A/B-swap cells,
2 500 per direction each: 51.18 / 51.04 and 52.40 / 50.08 -> pooled **51.18 % [50.20, 52.15] over 10 000 games -> ACCEPT**
(L488). +1.2 over the previous champion, about half of a fresh on-policy corpus (+2.4).

**Against NETWORK, the new champion**: **56.68 % [55.60, 57.77]** over 8 000 games in two samples (57.05 and 56.31) - the
largest jump in the lineage (41.8 -> 50.1 -> 51.5 -> 52.0 -> 53.9 -> **56.7**), **+2.8 [+1.3, +4.4]** over planmix, from ONE
brick (L507).

**Against NETWORK, the previous champion**: **53.87 % [52.78, 54.96]** over 8 000 games in two samples (54.5 and 53.2), against the previous
champion's 52.0 % [50.9, 53.1] - lineage 41.8 -> 50.1 -> 51.5 -> 52.0 -> **53.9** (L489). The NETWORK delta over it2 is
**+1.9 [+0.3, +3.4]**, i.e. real but only on the edge; the self-play verdict is the +1.2.

**What the night closed, in order**:

| lever | reading against the champion | verdict |
|---|---|---|
| `it3`, third on-policy iteration | 50.4 % [49.0, 51.8] | REJECT - the lever is **two laps, not a loop** (+2.8, +2.4, +0.4; L485) |
| `div`, a corpus written by a past champion (`diverse`) | 50.6 % [49.2, 52.0] | REJECT - a foreign corpus does not substitute for the player's own (L484) |
| `link1`, one more CE link on the champion's own corpus | 49.2 % [47.9, 50.6] | REJECT - imitation of the champion's own choices is a fixed point (L487) |
| **the conditional plan world, ADDED to the champion's own data** | **51.2 % [50.2, 52.2] over 10 000** | **ACCEPT** (L488) |
| the same world trained ALONE (world only) | R2 0.585 vs 0.625 on common rows | refused by the gate (-0.041): a world's critic specialises for its world |

**The rule that comes out of it**: the levers that paid are **wider distributions of states** - a fresh on-policy corpus
(+2.4) and a world the player does not create (+1.2); the levers that did not are **more samples of the same distribution**
(third iteration, a foreign corpus, an extra imitation link). A plan world is therefore the second brick of the recipe, not a
replacement for the first, and the next world (a different condition: opponent cities, being behind on TR, a rare situation)
is the obvious next brick.

**Instrument built on the way**: `ml/bundle_accept.pooled` (with `ml/tests/test_cell_pool.py`). The first pool averaged the
cells' scores but summed only the FORWARD wins, printed 26 % over 10 000 games, and would have closed a real +1.2 as a null;
the pool now refuses counts that do not add up.

**Queue**: (1) the phase display - the new champion against the previous one, per seat, uncapped rows (`head_to_head.py` ->
`seat_phases.py`): who picks which phases and who wins; (2) a **league corpus** (`gen_corpus.py --opponent-bundle`, still
self-play but the OPPONENT varies - the champion vs a frozen past self), the first data that shows the critic positions where
the opponent's engine is far behind or ahead; (3) a **second condition** for the plan world if the league is a null.

## 03/12: what the day settled

**Champion: `2026-12-02_it2`** - beats `it1` by **+2.4 [1.0, 3.8]** and reads **52.0 % [50.9, 53.1]** against NETWORK over
8 000 games in two samples (L460, L469). Lineage on the same engine: 41.8 -> 50.1 -> 51.5 -> 52.0. A third accepted swap
(`qmatch`, +3.6 over `diverse`, L465) repeats the one recipe that pays: **a member trained on games the current player
wrote** (3 h of generation, 2 min of training); the trio's same-rows quality moves in both directions across those swaps, so
quality is not the cause.

**Search: five changes tested, none pays.** A frozen past champion in the playout **52.5 % [+0.5 +-0.8]** (L471); a
hand-aware PIMC leaf **50.5 % [-1.5]** (L472); a build playout **51.4 % [-0.6 +-0.8]** (L473); the pair **52.2 % [+0.2]**
(L474); and the corrected engine-pricing cell, which looked like **+1.77** against `diverse` (L479) but **REJECTED at
50.79 % [49.41, 52.17]** in a same-weights A/B (L481) while changing nothing the instruments count (L480).

**Plan: the income mix is at its peak.** Forced income up (12.5 %) **50.6 %**, forced down (3.1 %) **51.2 %**, deployed
(6.1 %) **52.0 %**, phase 2 forced up **51.8 %** (L476) - an inverted U with the champion at the top, so it is not
over-using income.

**Cards and phases, corrected at 1 000 games** (L477): the favourites are nearly identical (top-5 rho **0.90**, top-10 0.83);
the difference is the mid-tail, the top-10 % share grows (+4.2 points) and the tail half is unchanged - so "a flatter middle,
thinner tail, different favourites" was a 200-game artefact (L440/L455 marked). "Diversity travels with winning" is confirmed
at **65.8 % [62.6, 69.0]** and survives the build-count control in every stratum. A small phase-1 shift is still not
demonstrable (55 % in the <= 5-point stratum) although a larger phase-1 share reads 64 %.

**The ocean question, answered by frequency** (L482/L483): the owner's situation (ocean card in hand, opponent on phase 3,
holding the on-flip engine, >= 15 MC) occurs **0.032 per game** - once in thirty - so perfect play there is worth ~0.2 points
of win rate, below anything a cell can resolve. The instrument is the gain: a `[JUDGE]` line that carries the situation turns
any such idea into a frequency plus a paired margin in an evening.

**Next candidates if the plan world does not pay** (cheapest first): (a) a **new policy link** - the on-policy lever
closed at two laps because the critic caught up with the policy, and a new link moves the distribution again (L485);
(b) a **league corpus** - 20 000 capped games of `it2` against a frozen past self (`models2` = `2026-12-02_it1`), which keeps
self-play (no external opponent) but varies the OPPONENT rather than the sample; the seat labels make the opponent's rows
separable (`--seat`), so the member can be trained on our own perspective only; (c) the fair four-member saturation test.

**The plan world, if it is reopened** (the only instrument for the owner's adaptation idea, L478 - design, not started):
the generator's `phaseProfile` is a fixed distribution, so "leave phase 3 when the opponent's engine is stronger than
mine" needs a CONDITIONAL profile - `-Dares.agent.phaseProfileWhen=opponentBlueAtLeast:2` plus a second distribution - about
50 lines and a test in `AgentDecisionService` (the conditional-on-buildability logic is the precedent). Then one lap:
20 000 games in that world (~4-5 h), a member, a gate, and a cell. What it buys if it works: states the current player would
never visit, which is exactly what saturated self-play cannot produce (L484).

**Both of those closed on the night of 03/12 -> 04/12.** `div` (a corpus written by `diverse`) reads **50.6 % [49.2, 52.0]**
and is rejected: a past champion's games do not substitute for the player's own (L484). `it3` (the third on-policy
iteration) reads **50.4 % [49.0, 51.8]** and is rejected too - so the lever is **two laps, not a loop**: +2.8, +2.4, +0.4
(L485). What remains is the instrument that generates states the player does not create: the **conditional plan world**
(`phaseProfileWhen` + `phaseProfileCondition=opponentBlueAtLeast:2`, verified to fire: phase 3 falls 21.4 % -> 12.3 %), whose
lap is generating. Deferred: the fair four-member saturation test, `determinizeSamples=2`.

## 06/12 (evening): the sequence axis is closed, the phase brick is the only lever

**Two instruments, one answer.** The owner's question - can the order of the phase-3 activations (and the extra activation) be
planned - was measured twice on the current value function: a round playout per blue-action candidate read **51.15 %** in its
first cell and **50.36 % [49.38, 51.33] pooled over 10 000** after the replicate (L527/L529); a line tree over the same menu
(depth 2, breadth 3, budget 24) read **49.37 % [47.99, 50.75]** (L531). Both are neutral, so either the 1-ply ranker already picks
what a 2-deep search would (the doubling is used in 84.3 % of games, L516) or the critic's error dominates the sequence - and no
depth helps the second case.

**The balance of two days.** One lever has paid: the **phase critic** (+3.1 at L491, +2.0 at L528). Everything search-side is
neutral: five arms (L471-L474, L481), `projectBuilds` (L526), the blue playout (L529), the blue tree (L531). Everything
corpus-side is neutral or confounded: five worlds (L503/L510-L513), the plan world's replication attempt (L523, where the member
was a -0.017 downgrade), the bits class (L524, equal quality and -4 points in play).

**Queue**: the champion's NETWORK anchor (two 4 000-game samples, **63.00 % [61.94, 64.06]**, L532) -> a replicate of the
phase2 accept (pool 10 000, the L529 rule) -> `phase3`, the on-policy phase lap: 12 000 games written by this champion, a phase
critic on them, one cell -> `value3`, the same recipe on the VALUE trio, reusing the `onpolicy3` pack that `phase3` writes (no
second generation), replacing whichever slot is weakest on a neutral pack.

## 07/12: what the phase brick pays for - four corpora, and the first rule was wrong

The owner's "power, not point-hunting" line, taken seriously: the phase brick is the only one that has paid, so the night asked
**what about its corpora makes them pay**. Measured on the TRAINING MIX (world + `it3`, the object the member actually fits), with
the reference mix measured from the player's own play rather than a stale constant (review 8):

| corpus (training mix) | phase 3 | phases 1+2 (player: 0.376) | L1 from own play | cell |
|---|---|---|---|---|
| own play + it3 (`onpolicy3mix`) | 0.311 | 0.395 | 0.105 | **49.0 %** (L535) |
| plan world + it3 (`plancond2mix`) | 0.236 | **0.455** | 0.156 | **+2.3** (L533) |
| contrast world + it3 (`phaseworld4mix`) | 0.232 | **0.421** | 0.184 | **+2.0** (L540) |
| income world + it3 (`phaseworld6mix`) | 0.240 | **0.371** | 0.190 | **0.0** (L543) |

**Two rules died and one survived.** (1) "The farther the world, the bigger the gain" is false: the two paying mixes are the
middle two by distance (0.156, 0.184) and the farthest (0.190) paid nothing - and the original L1 numbers (0.109/0.259/0.461) were
computed against a **stale hard-coded reference** and on the world instead of the mix (review 8). (2) "Avoid phase 3 and it pays"
is false: the null mix calls 3 at 0.240, the same as the winner's 0.232. (3) What IS monotone across all four is the share of
**build-phase decisions** in the corpus: 0.371 -> 0.0, 0.395 -> 0.0, 0.421 -> +2.0, 0.455 -> +2.3. The reading that fits: the phase
critic learns what a phase is worth from the states a BUILD decision leads into, and a world that spends its mass on income
(always legal, changes least) teaches it nothing.

**Four points, one cell each: a hypothesis, not a law**, and its own test is a world with phases 1+2 high and phase 4 NORMAL,
predicted before the corpus exists.

**The quality side is a tie, not a paradox**: on the same 10 000 `fresh20k` PICK_PHASE rows the three members read AUC
**0.9142** (the null's), **0.9138** (the champion's), **0.9136** (`phase2`'s) - equal quality, different behaviour, so the lesson
is "quality is a floor", not "the winner fitted better" (L544, correcting L535's cross-corpus phrasing).

**The 2x2 is IN (L545/L546/L549)**: against an opponent clamped to call phase 3 the champion is **+3.56 +- 1.36** over its
predecessor, and **+1.98 +- 1.36** against a second clamped caller; the clamped non-caller arm read 88-89 % for both sides and is
**saturated** (uninformative), while NETWORK (a natural non-caller) reads 62.65 against 63.00. So the record says: **better against
opponents that call phase 3, equal against NETWORK, not generally stronger** - and both clamped opponents are forced-phase
cripples (they build 0.23 against our 0.41), so this is a difference against cripples, not a measured 'caller skill'.

## 07/12 (night): what the day established, and the plan that follows from it

**Established, with the instruments of the day:**

| fact | evidence |
|---|---|
| the phase critic's **corpus effects are inside the seed spread** | same corpus (the champion's), `--seed 2`: **50.22 % [48.84, 51.60]** (L557); six corpora spanned -2.2..+3.1 with no covariate (L552) |
| the caller test's "-3.56" was a **mixed-seat artefact** | 50.3 % of that corpus's rows were the crippled opponent's own decisions; dropping them returns the member to **64.58 %**, i.e. -0.48 +- 1.35 from the champion (L556/L559) |
| **the anchor is flat** across two champions | 63.00 (phase2) vs **62.65** (phaseworld4), -0.35 +- 0.76 (L542) |
| the **mirror is saturated** near 50 | both seats play the same critic; the 10 000-game pools are 49-52 (L535/L540/L543) |

**What that forbids:** a single-cell accept (L529), a corpus claim without seeds (L557), and reading a mirror cell as "strength" (L542/L545). **What it licenses:** the fixed-opponent rulers, which have headroom - NETWORK **62.65-63.00 %** over 8 000 games (+-1.1), a clamped caller **65 %**, a clamped non-caller (saturated at 88-89 %, so a weak ruler).

**The plan, in order, each with its pre-declared rule:**

1. **P1 (running) the four-seed spread** - seeds 3 and 4 on the champion's corpus, one cell each. Rule: if the four scores span >= 2 points, every future corpus accept must be a **k = 3-seed mean** with its spread quoted; a 5 000-game cell alone can no longer accept anything.
2. **P2 re-state the champion** - with the four seeds, report the mean and the spread. If the mean is <= 50.5, the phase corpus axis is **CLOSED** and `2026-12-07_phaseworld4` is recorded as "not distinguishable from `2026-12-06_phase2`" in `KNOWLEDGE` and the bundle's NOTES. Cost: the cells are already running.
3. **P3 a power audit by opponent type** - the champion against four fixed opponents: NETWORK (62.65), a clamped caller (65.06), a clamped non-caller, and an age-matched older champion (`2026-12-02_diverse`). The **weakest matchup** is where the next work goes; the winner is not the one with the best mirror number. Cost: 4 cells, ~3 h.
4. **P4 the value trio on a contrast world** - the trio has never been trained on a world whose phase plan differs (every value member came from own-play corpora), and the three slots are cheap to test. One member on `phaseworld4` + `it3`, replacing the slot the gate calls weakest, **2 seeds**, cell against the champion **and** the anchor. Rule: only a seed-consistent move survives.
5. **P5 only then, a policy lap** - the policy has never been retrained in this lineage (it is inherited from the 27/11 bundle). `train_policy_ce` on the champion's games is the largest untested surface; it is listed last because it costs the most and its last two attempts were nulls.

**Retired for now:** hunting another corpus for the phase critic (six corpora, no predictor, L552/L557), and any search-side idea (five arms, projectBuilds, playout, tree - all null, L471-L531).

## 08/12 (plan v3, after review 13): a real paired ruler, one capacity knob, a pilot

**What review 13 changed** (it refused to sign v2 and named why): the pairing was not real - `--seed` was dropped by the compare
path and `runCompare` never pinned the game's draws - so the first job was to make the instrument honest, not to plan around it.
Done: the compare path pushes `Random(seed * 1_000_003 + i)` per game, writes the outcome (1 / -1 / 0 draw / 2 failed) **and the
deck fingerprint** per game, and `ml/paired_cell.py` pairs only games with the same deck and no failure, scores draws 0.5, and
carries a **self-pair test**: the same bundle against itself returns exactly 0.000. That test passes (300 games, seed 31).

1. **P1 - the paired ruler: real, but it does NOT make cells cheaper (measured).** The same-deck design is verified (deck
   fingerprint per game, self-pair exactly 0.000) and every cell records per-game outcomes, but the calibration on a real pair
   gives a variance dividend of **0.33**: the arms' outcomes on one deck are negatively correlated (980 discordant of 2 500),
   so a paired 2 500-game cell is no sharper than an unpaired one. What survives is the **record** (reproducibility, discordant
   counts, a verifiable who-played), not a cheaper ruler. A 1-1.5 point question still costs 2 500-4 000 games; the honest
   levers on that are reuse (already used) and sequential stopping (not built).
2. **P2 - capacity, ONE knob.** L11 already probed 768x384 and lost ("capacity without data is worse"), so the claim is narrower:
   width only (1024-512), **4 epochs for both arms**, a **trio over the champion's THREE CORPORA** (`planmix`, `it2`,
   `rot/nocode` - not three seeds: `comparable.py` refuses duplicate corpora, L438/L444, and holding the corpora fixed is the
   point), pre-screened by `ml/arch_probe.py` on one pack (10 minutes before 32 000 games). Rules: accept pair
   `--a candidate --b champion --opponent champion` (a mirror has one result per game and cannot be paired); **16 000 pooled,
   delta >= +1.0 with the interval clear of zero, both seeds positive, anchor floor >= champion - 0.5** (L542: a self-play
   champion whose anchor moved -0.35); the null's bound is +-1.1 at 16 000, so a null is a real null and not "at the ceiling".
3. **P3 - the offline teacher, as a PILOT.** `RelabelQ` forks 8 whole-game playouts per position; 150 000 positions is ~156 h, so
   the pilot is **300 positions, K >= 10 worlds**: does the label survive its own worlds (reliability), does the argmax differ from
   the deployed search, and can a student fit it at all. Only a pilot that answers those three earns a corpus. No one-day clause:
   either the pilot says yes, or the line is dropped with its numbers.
4. **P4 - the phase decision: DROPPED.** The axis is closed by four seeds (52.01/50.22/49.40/49.25, L560), the headroom at that
   decision is <= 1.6 points by the oracle test (L49), and a +1.5 bar would sit at the ceiling. Pairing reduces noise; it does not
   create signal.
5. **P5 - the free corpus (new, from review 13).** `-Dares.compare.record` exists and **no ml runner uses it**: shipped this
   session as `bundle_vs_network.py --record DIR` (with `-Dares.compare.seed`), so a 16 000-game anchor writes a corpus in the
   deployment distribution at zero generation cost. Rules attached: the seat filter (`--seats 0,1`, the L556/L559 lesson) and the
   pack retirement of rule 7 apply to it like any other corpus.

**What would make us stop** (pre-declared, so the plan cannot drift): if P2's trio does not clear +1.0 on 16 000 with both seeds
positive, and the P3 pilot does not show a reliable label that the student can fit, then the honest statement is that this
architecture is at its ceiling for the levers measured, and the next conversation is a representation change, not a night of cells.

## 08/12 (plan v4): the stop condition fired - the next line is the REPRESENTATION

Plan v3's own stop rule was: if P2's trio does not clear +1.0 and the P3 pilot shows no reliable label, then this architecture is at
its ceiling for the levers measured. Both happened, in one evening:

- **P2 refuted by its pre-screen** (4 minutes): 1024-512 is worse offline than 512-256 (val 0.3438 vs 0.3344, both best at epoch 1).
- **P1 demoted by its own calibration**: the paired ruler is real but its variance dividend is **0.33**, so pairing does not make a
  cell cheaper; the champion is not distinguishable from its predecessor in the paired mirror either (+2.5 points, interval through
  zero).
- **P3 closed by its pilot** (5 minutes): at BUILD_CARD with K = 10 worlds the per-world argmax agrees with the mean only **39.6 %**
  (chance 33 %), the best-vs-second gap is **2.5 points** against a **20-point** world sd - the counterfactual label is noise, so
  no corpus of it can teach a critic.

**What is left, and why it is a representation and not another experiment**: the record already names the hole - the deployed critic's
card valuation correlates **+0.093** with what a card scores, and a 0-point card is valued ABOVE a scoring one (L208); the hand's
card-identity block is masked to zero on purpose (L211, worth +29 points as a workaround, L239). The critic cannot see the one thing
the owner says decides the game. The levers tried so far (corpus, target, capacity, search, policy, teacher) all sit downstream of
that blindness.

**P6 - the representation probe, in two steps.**

1. **The feature (Java, ~1 h).** Add to the observation, for the TABLE and the HAND: the sum of printed victory points, the count of
   scoring cards, and the max printed point (six columns, normalised), next to the existing `win_points`/`score:*`. The layout hash
   changes, which is the point: the pack records it, so a corpus trained on the new columns cannot be confused with the old one.
2. **The probe (one seed, ~3 h).** A 4 000-game self-play corpus written by the champion with the new columns, one masked critic
   trained on it + `it3`, its own **4 000-game anchor** against NETWORK. Rule: a first signal (>= +1.0 over the champion's 64.96 %)
   licenses a two-seed confirmation at 16 000; anything else closes the representation line the same way P2 and P3 closed.

**Why this is not "another corpus"**: the corpus is the vehicle, the change is what the network can SEE. If the critic still cannot
price a card with the points in front of it, the conclusion is about the learning target or the game's variance, not about the data.

## 08/12 (plan v5.1, after review 18): pre-screen first, judges instead of cells, and the fresher teacher

Review 18 refused v5 and named why: three of six items would have spent a night measuring a threshold re-tune as "a level move",
a difference-in-choices as "a better choice", and a corpus statistic as "a better player". The edits are in. **Every item now has a
pre-screen that costs an hour or less; a cell is a guard, never the primary readout.**

**PLUGS**

0. **The opening question is answered** (L584): at K = 200 worlds the deployed critic orders the early build candidates the way the
   worlds do **62.8 %** of the time - the owner was right, the choice is skilled, and the critic partly knows it. Teaching it this
   way is too expensive (275 rows per 60 000 playouts), so the instrument is kept and the lever is not pursued.
1. **Re-probe only the POLICY-DEPENDENT levers** - the ones with a policy term inside: the blue round playout (running), the blue
   tree, `projectBuilds` (`projectToNextDecision` plays with the policy), and `playoutOpponent` against a frozen self (the one that
   was never tested with the current league). `pairs` and `junkGate` are **out**: they are value-and-threshold levers with no policy
   term, and `junkGate=MULLIGAN` is already on in the champion. Primary readout: **decision divergence + the judge** on the states
   where the lever changes the choice; the cell is a guard. A revive needs > **51.4** (50 + 2 SE at 5 000, not 52.0).
2. **After the stop-baseline fix, re-tune `junkMargin` - do not re-cell.** The fix shifts the stop-vs-candidate gap by about
   `1000 * V(stop)` (~+50 milli), which is exactly the tuned `junkMargin=50`: the threshold now means something else. Readout: the
   **decision-change count** on fixed states and a re-tune, not 400 games (SE 2.5).
3. **The free corpus, gated.** `bundle_vs_network --record` writes the anchor games in the deployment distribution; but the anchor is
   65/35, **more lopsided** than L203's corpus, and lopsided labels are the mechanism that closed that axis. Gate: `--seats 0,1`
   **and** `--balance-outcome`, label spread reported against `it3`'s sd **42.3** before any training; if the spread is wider, the
   corpus is cut.

**SERIOUS**

S1. **Repair the line tree - it is two bugs, not one.** `TreeDriver.root()` returns `pathList.get(0)` while `backup()` clears the
   list (-> -1), **and** a new driver is built per iteration so no visits accumulate. Repair: hoist the driver, keep the root, seed
   unvisited candidates with `V(afterstate)` rather than `V(now)`, report the **pruned share** (breadth-by-prior can only confirm the
   policy's top 3), and read the leaf with `projectToNextDecision` (the code's own comment calls the mid-turn afterstate
   off-distribution). Falsifier: the **judge** on the states where the repaired line diverges from the flat PUCT - not a 5 000-game
   mirror, which cannot resolve +-1.0.
S2. **A hand-visible draft critic, as a per-type brick.** DRAFT_CARDS is the one menu where the search (not the policy) picks -
   4 candidates and **zero stop choices in 159 990 rows** - so a per-type critic is load-bearing there. Plumbing:
   `valueModel.types=DRAFT_CARDS:DIR` (the general per-type slot), not a new `valueModel.draft` property. Pre-screen:
   `judgeAudit=true`, `judgeTypes=DRAFT_CARDS`, 200-400 decisions (resolution ~2.5-3 margin points at 400 states, ~2 500 states for
   1 point). Falsifier: the judge on DRAFT states shows no gain over the masked trio. `card_advantage` is demoted to a **corpus
   diagnostic** - its per-card advantage is defined by the critic under judgement (L524's lesson).
S3. **The fresher teacher - the one line that extends the lever that has paid twice.** `determinizeSamples=2` has been deferred
   since 02/12: the search averages two determinized worlds before ranking, which is a *teacher* change (the distillation target),
   not a search-depth change. Mechanism: the policy loop paid +1.45 then +0.86 as it approached its teacher's ceiling; a better
   teacher moves the ceiling. Falsifier: the divergence between the two-world teacher and the current one is negligible on fixed
   states, or the distilled policy does not clear the anchor guard (>= champion - 0.5) with two seeds.
S4 (cut by review 18): the value refresh on the deployment corpus - a repetition of L203 under a worse confound, unless the plug-3
   gate passes and the spread is comparable.

## 08/12 (night): S1 is repaired and alive; the anchors are re-running

**S1, the line tree - repaired (the plan's biggest serious item).** The flag was dead code twice over: `TreeDriver.backup`
cleared the path list that `root()` read, and `OnePlySearch` built a new driver for every line, so no visit could ever add up.
`TreeFlagLivenessTest` now builds the search from SYSTEM properties (the old `@TestPropertySource` version never reached
`System.getProperty`, so it measured a search with no critics at all) and on 8 sampled BUILD_CARD menus the line answers **8**
and differs from the flat PUCT on **7**. `TreeDriverTest` pins both bugs (visits accumulate, a different menu cannot inherit
the root, a seeded candidate starts from V(after)). The repair also seeds unvisited root candidates with `V(after the
candidate)` instead of `V(now)`, reads the leaf with `projectToNextDecision`, and reports the pruned share.

**Plug 2, measured (L587).** The stop-baseline fix moved the mulligan behaviour: 13.54 removals/game at `junkMargin=50`
against 12.85 at 117. An 8 000-game anchor of the current champion is running (seeds 91/92, 4 000 each) against 64.96
[64.22, 65.70]; the first sample reads 63.52 [62.02, 65.00].

**Queue.** Tree cost gate -> the flag cell (2 500 + 2 500, `ml/tree_line_cell.py`) -> S3's divergence screen
(`ml/teacher_divergence.py`, samples 1 vs 2 on the same seeds, a strict upper bound on the deal-sensitive share).

## 08/12 (night, corrected): four treatments were never measured, because the gate did not reach them

Two instrument findings changed what the plan may claim.

1. **The flag cell was a symmetric mirror (L588).** `run_cell` passes `extra` as JVM-wide `-D` properties: with the same bundle
   on both seats a global search flag treats BOTH players, and the cell must read ~50 % whatever the lever does. **L586 (blue
   playout) is void**, not a null. `cell_design` now refuses a self-pair flag cell whose flag is not a seat-B flag.
2. **The seat gate did not reach the treatments it claimed to gate (L590).** `search.seat` / `treatPolicy` gated only `horizon`,
   `playoutOpponent` and the leaf models; `playout` and `projectBuilds` were applied to both seats, and the tree honoured only
   `tree.seat`. So **L526 (`projectBuilds`), L527/L529 (blue playout) and L531 (the blue line) are void** - three of the rows
   behind "all search-side levers are neutral". Fixed in the engine (both branches and `treeAllowed` now require the gate),
   pinned by a test (a treatment keyed to the other seat leaves our choices identical, 6 of 6), and wrapped in
   `ml/treatment_cell.py` (the champion's weights at a second path + `treatPolicy`, swapped).

The plan's plug 1 is therefore not a re-probe of measured nulls: the playout, the projection and the line have **never** been
measured one-seated. S1 (the repaired line) is the first cell through the corrected instrument.

## 08/12 (night): the anchor moved, the line is alive and expensive, the judge decides next

**The champion's level dropped by 1.3 points and the record's rule fired (L591).** Post-fix anchor: **63.68 % over 8 000**
(seeds 91/92: 63.52, 63.84) against the recorded **64.96 [64.22, 65.70]** - just outside the pre-declared band. `2026-12-09_j117`
is frozen: the same bricks, `junkMargin=117`, the gate the record was measured with. It is anchoring now (4 000, seed 96)
against 63.68. If 117 does not recover the level, the `applyOn` DRAFT_CARDS branch (the draft menu became scorable for the
first time) is the next suspect.

**S1: the line is alive, honest and expensive (L592).** 12.8x the champion per game at depth 2 / breadth 3 / 12 iterations
(44.7 s against 3.55 s for 10 games, 0 failed). The cost run also found two defects that no test and no earlier cell had:
a child node built in one determinised world was reused on a different menu (the engine refused an out-of-range choice), and
a line that stopped answering let the simulation play the game out (the 30x of 20/11, now bounded). Both fixed, both pinned.
The falsifier runs on 6 iterations: 40 audited BUILD_CARD menus with the end-of-game judge, the line's pick scored against the
ranking's pick on **held-out** worlds (`ml/tree_judge_run.py` -> `ml/tree_judge.py`).

## 09/12 (00:xx): the served player is `2026-12-09_j117` - the gate was the whole story

Post-fix anchor of the champion's bricks: **63.68 % over 8 000** against the recorded 64.96 - outside the pre-declared band.
`2026-12-09_j117` (the same bricks, `junkMargin=117`) reads **65.8 % [64.3, 67.2] over 4 000** against NETWORK: **+2.1 points**
over the same bricks at 50, level with the record. So the stop-baseline fix loosened the mulligan gate by 1.3 junk-margins and
that was the whole drop; the `applyOn` DRAFT_CARDS branch is cleared. The pointer moved (`L594`), `docs/PLAY.md` updated.

**What this costs the next candidate**: the league's current anchor is 65.8 [64.3, 67.2] at 4 000, not 64.96 at 16 000. A new
bundle must clear that number with its own anchor, and the record's older cells stay as history with their own gates stated.

## 09/12 (night): S1 parked for a structural reason; S3 asked the cheap way

**S1 (the line tree) is parked, and the reason is not a null (L597).** The repaired line answers, differs from the flat PUCT and
from the champion's `pairs` ranking on 8 of 8 sampled menus - so the lever is real - but `BUILD_CARD` is asked about **2 500 times
per game** (the engine offers a build per card per turn), and a line costs a simulation per iteration: 12.8x the champion per
game. At that price the judge pre-screen dies with an OOM after two games, as a lone JVM. That is the same shape as the 20/11
"30x", now explained. A future attempt must first make the line cheap (one line per round, or a menu with few calls).

**S3 is being asked the cheap way first.** The fresher teacher (`determinizeSamples=2`) as a **player** flag against NETWORK,
4 000 games, compared with the champion's **65.8 [64.3, 67.2]**. If the flag pays, it ships with no corpus and no training; if it
is a null, distillation from that teacher is much less likely to pay either, and the night's finding is written with its number.

## 09/12 (plan v6.3, after review 22): one item, its denominator measured, and two readouts fixed

Review 22 cut the item v6.2 put first and measured the denominator of the one that remains. The plan is now one line and one
gate, in the order the measurements dictate.

**P1 - the sale-menu gate.** The denominator is MEASURED (`C:/ares/pack/onpolicy3`, 12 000 games, PINNED): the sale menu has
96 000 rows (8 a game), only **19 330 (1.61 a game) offer a STOP**, and **19 330 of 19 330 take it - 100 %**; the chain is N = 12
median / 17 p90 / 34 max, so the sale's stop is a CHAIN the policy exits at the first opportunity. The gate's effect is therefore
not an "override share": it is a new stopping point in that chain (sell k more cards, +3 MC each), and the readout is **STOP
offers per game, the share taken, the chain length, and cards sold / MC raised per game**. Drop rule: fewer than 0.2 sale
decisions changed per seat per game. The thresholds come from the gap distribution on THIS menu (N ~ 12-34), not the mulligan's
+0.18 at ~10, and they need `ares.agent.search.junkMargins=TYPE:N` (`parseMargins`) plus per-type `[JUNK]` counters, because
`junkMargin` is one global float and the counters are named after the mulligan. Work: (a) `junkMargins`, (b) per-type counters
or an isolated-gate run declared as such, (c) a seat-gate test on SELL menus - then the pre-screen, then a cell only if the
denominator moves.

**P2 - cut, with the reason written down.** `playoutOpponent` bites only where no live `AGENT_V2` seat exists, i.e. the NETWORK
anchor, the one opponent with an empty engine (L475) - and there it was read twice: **+0.5 +- 0.8** (L471) and **+0.2** in the
pair (L474). Where a live second bundle exists, the simulated opponent IS that bundle, so the flag is a no-op (L466); the
design that would bite and have a live engine - live clone, simulated frozen self - needs a third model set, which L466 says
does not exist. What remains is a **browser-only flag**: the owner's human opponents build engines, and no cell can express
that. If it ships, it ships DECLARED as browser-only with no bench claim, and the settings refuse `playoutOpponent=AGENT_V2`
with an empty `models2` (an AGENT_V2 seat with no policy path is a fallback at best).

**L2 - search INSIDE the round, units corrected.** `PICK_PHASE` is 46.79 a game for BOTH seats = **23.4 per seat**, so the cost
estimate halves - good news. The round boundary is `playRound`'s predicate with `driver.decisionsMade() > 0` (without it the line
stops before applying the root candidate and the flag becomes a silent no-op that looks like a null), the negative control is
depth 1 answering no intra-round menu, and `tree.depth` comes from `ml/decision_profile.py` with `--max-rows-per-game-type 0`,
divided by seat and by rounds. The judge must be reachable where the readout needs it (a driver->audit callback) or the readout
is divergence-only with the judge declared as a separate pass. Cost gate: budget 6, and the 20-game judge pre-screen must finish
in ONE JVM.

**L3 - a 30-minute gated pre-screen.** `ml/corpus_audit.py --base <it3 pack>` with its own defaults (`--max-type-delta 0.15`,
`--min-close`, `--min-close-ratio 0.5`) and `marginStd` not wider than **42.3**, plus `ml/balance_pack.py` per type. Any candidate
then follows L370: two fresh seeds, its own anchor clearing 65.8's interval, a mirror above 50.

**Order.** P1's instrument (a, b, c) -> P1 pre-screen on fixed states at two thresholds -> P1 cell only if the denominator moves
-> L2's engine work, its cost, its readout. Each line states the number that closes it.

**Refused**: L1 (L203 + L437/L560 + L572), L3 as a line, plug (b), another phase corpus, the target swap, capacity, the draft
critic (L585), the fresher teacher (L598), the per-decision build line (L602), `playoutOpponent` as a bench lever (this row),
and any hand rule.

## 09/12 (the day's ledger, one screen)

**Served**: `2026-12-09_j117`, **65.8 % [64.3, 67.2]** vs NETWORK (4 000), lineage restored
(j117 -> policyit6 -> policyit5_s2 -> phaseworld4).

**Closed today, each by its own rule and each before a night was spent**

| item | number | row |
|---|---|---|
| stop-baseline fix cost the level | 63.68 over 8 000 vs 64.96; `junkMargin=117` restored 65.8 | L591/L594 |
| the junk gate on the FORCED end-of-round discard | **62.36 %** = -3.4 points | L606/L607 |
| the junk gate on the DELIBERATE sale | 0.18 sales/seat/game, below its 0.2 floor | L608/L609 |
| the per-decision line tree (BUILD_CARD) | 12.8x, then unaffordable (~700 offers a game) | L597/L602 |
| the round-spanning line (PICK_PHASE) | >400x (one game > 600 s against 2.2 s) | L610 |
| the plan-code channel | constant zero in every pack and at play: inert | L611 |
| the hand-visible critic (BLUE_INPUT) | corr +0.113 vs deployed +0.093, decay 0.212 > 0.10 | L613 |
| the objective axis (margin / outcome / myscore) | +0.113 / +0.140 / +0.079; none passes decay | L614 |
| four earlier "nulls" | were symmetric mirrors; re-measured: projectBuilds 49.4, blue playout 50.5 | L588/L590/L600/L601 |
| disk | C: 38 -> 117 GiB, then 109 after the new corpora | L603 |
| provenance | the champion's `built_from` had been overwritten with its own copies; restored | L612 |

**The one thing that is genuinely open** (CORRECTED 10/12, L640): the record said the observation carries "**no resource stocks**
(mc, steel, titanium, plants, heat appear only as income and as candidate deltas)". That is **wrong** and was measured so:
`mc`, `plants` and `heat` ARE observation columns (`PlayerIncomesFeature` writes the three stocks next to their incomes; measured
maxima 0.50 / 0.25 / 0.41 on `fresh20k`), and **steel and titanium have no stock at all** in this game - `Player` carries only
`steelIncome`/`titaniumIncome`, and `DiscountService` turns them into a discount (`2 MC per point on building cards`, `3 MC on
space cards`, plus Advanced Alloys/Phobolog); the income columns are already in the observation. L622's 33.4 % is
`resourceCards` - resources on animal/microbe cards - already encoded by `TableResourcesFeature`. What remains genuinely missing
is **one milestone type (BUILDER)**, worth ~0.3 points by the whole-channel figure (+0.78 ± 0.95, L627), so the layout bump is a
correctness fix paid for by the owner's rule (L625), not a strength lever. The winning points collapsed into ONE number stays a
design decision (14/11) and is the only unmeasured lever of that kind.

**Running**: the policy loop's third iteration (12 000 games written by the current champion, two fresh seeds, two 8 000-game
anchors) - the only lever that has ever paid, run because a third point beats an extrapolation.

## 09/12-10/12 (night): the owner's two observations became two fixes, and the curriculum found its weak spot

**1. The search was blind to milestone points (L623-L625).** `assignMilestones` runs only at a state CHANGE (`MarsGame:273`), so
a one-ply afterstate scored a card as if completing a milestone gave nothing - and the same blindness hid `AustellarCorporation`'s
**+3 TR** and `Zoos`' animal, whose effects fire inside `assignMilestones`. The valuation copy now refreshes its milestones with a
real `MarsContext` and RUNS those effects; `OnePlySearch` injects `CardResourceService` for it. The diagnostic counter reads
**1 046 changed valuations in 3 games**, and the take-rate check shows Austellar is offered in 6.5 % of picks and taken in 3.25 %
(half its offers) - the owner's "never saw it taken" was frequency, not refusal.

**The fix stays by the owner's rule** (a projection that cannot see an award is wrong regardless of the win rate), and two CLEAN
anchors on the final code read **67.11 % [65.64, 68.55]** and **66.05 % [64.57, 67.50]**, pooled **66.58 +- 1.03 over 8 000** -
**+0.78** against the pre-fix 65.8, i.e. positive but inside the noise. **The served player's level is now 66.6 +- 1.0**, and that
is the bar the next candidate must clear (L627). The pair of anchors taken while the Austellar context was being compiled was
**discarded**, not averaged in.

**2. The league curriculum, iteration 1 (L624),** per the signed Review 29: 12 000 games of the champion against four past selves,
and the per-opponent table names the weak spot the method needs - the player loses ONLY to `policyit6` (84.8 against 85.7) and
beats phaseworld4 by 3.6, phase2 by 3.9, diverse by 14.6. The phase critic trained on that league reads R2 0.5595 / AUC 0.9187;
`2026-12-09_curr1phase` is frozen and its **held-out** evaluation (`it3`, `planmix`, plus the clamped caller; coverage = the
MINIMUM) is running - that is the only thing that can sign the method.

## 10/12 (morning): the delayed reward is MEASURED, and the critic prices it with the wrong sign

**The curriculum's first candidate is refused, and the refusal is the finding (L628).** `2026-12-09_curr1phase` - the champion
with ONLY `models/phase` refitted on 12 000 games against four past selves - beats the held-out self **`it3` 56.6 % [54.1, 59.1]**
(+6.6) and gives back **-3.4** against the clamped caller (61.67 % against the champion's 65.06). The second held-out self,
`planmix`, was refused by the gate (phase AUC 0.8815 against 0.9108): an old bundle below the bar is not a fair opponent. The
method bites on the distribution it was built for and costs everywhere else - so **iteration 2 puts the caller IN the mixture**
(`ml/league_curriculum2.py`: 4 selves + the phase-3 caller, 12 500 games), and both held-out cells are the acceptance, not one.

**Austellar: the association (L629), then the CAUSAL answer that reverses it (L634).** A natural experiment on 1 200 games read
the margin **+26.87** where Austellar was taken against **+18.62** where it was declined - **+8.25 +- 14.91**, positive and
unresolved. The paired arm settled it: the same 1 200 seeded deals played twice, once with `-Dares.agent.preferCorporation=10204`
(taking it on **95/95 offers**), the other as the champion plays (**30/95**). The join is by DEAL - the logged `game` id is a
creation-order counter, so a uid join finds 0 of 1 200; the mulligan hand is a fingerprint of the seeded deck and all 1 200 deals
join uniquely with identical offer sets. **Forcing the corporation costs -11.71 points on the offers** (95 % CI [-20.50, -2.91])
**and -0.93 on the whole game.** The champion's selective 31.6 % is RIGHT, the +8.25 was selection, and the item is closed.

**What the probe found, and what it got wrong (L630-L633).** The cue is in the observation (`milestone_*_isAustellarPick`, progress,
and a score that already includes the +3) in **1.79 %** of pack rows, and the critics do use it: removing the token raises V for the
phase critic by 0.1139 (**-2.3 points**, and -3.4 in rounds 1-8) and by 0.055/0.000/0.086 for `value_1..3`. The DEPLOYED aggregate -
the per-row median the pick actually reads - prices it at **-0.28 points**, and the twins moved that to +0.52 with val AUC/R2
unchanged (L631-L633). **I read that as a bias to remove; the causal arm says it is the truth**: the token is an entailment of a
CHOSEN action, so its weight carries the opportunity cost of the corporation it replaced, and `2026-12-10_twins` is REJECTED
before its cells because it pushes the player toward the action the arm measures as harmful. The twin instrument is valid for cues
the player does NOT choose, never for the entailment of an action.

**The instruments added:** `ml/austellar_paired.py` (two arms on the same deals, joined by the mulligan hand; reports take rates,
the discordant table and the paired margins), `ml/critic_probe.py` (does the critic use a cue, per member AND on the deployed
aggregate), `ml/austellar_density.py` (how often the cue is in the data), `ml/curriculum_phase.py` (pack -> phase brick -> frozen
bundle with the mask/export checks in front), `ml/caller_clamp.py` (the crude best response with the champion in the same cell as the
ruler), `-Dares.agent.preferCorporation` + `gen_corpus --prefer-corporation` (the exploration arm), `train_value --token-twins`.

### The night's queue (fixed before the cells, so a wake does not have to re-derive it)

1. **The curriculum, iteration 2.** The caller arm died on its first attempt because `--opponent-prefer-phase` needs an
   `AGENT_V2` seat and the generator refused the no-op (that refusal is the discipline working). It now runs as
   `--opponent-bundle <champion> --matchups AGENT:AGENT_V2:1 --opponent-prefer-phase 3`. Then
   `py -3 ml/curriculum_phase.py --pack D:/ares/pack/curr2 --tag 2026-12-10_curr2phase` and
   `py -3 ml/curriculum_accept.py --candidate D:/ares/bundles/2026-12-10_curr2phase --games 1500 --seed 201`.
   The verdict needs BOTH cells: `it3` clearing 50 by 2 SE **and** the caller clamp not worse than the champion in the same cell.
2. **The causal value of taking Austellar - DONE (L634).** The same 1 200 deals played twice: forcing it on every offer (95/95)
   costs **-11.71 points on the offers** [-20.50, -2.91] and -0.93 on the whole game. The champion's 31.6 % take rate is right and
   the item is CLOSED. The join had to be the mulligan hand, not the uid (the game id is a creation-order counter).
3. **The twins candidate - REJECTED (L634).** `2026-12-10_twins` moves the aggregate's price of the token from -0.28 to +0.52
   points, i.e. toward the action the causal arm measures as harmful; the bundle stays frozen as evidence, its cells are not run,
   and the twin instrument is reserved for cues the player does NOT choose.
4. **The lesson to carry (and it is the opposite of the morning's reading)**: a cue that marks a CHOSEN action's entailment is priced
   by the action's opportunity cost, and the rule-shaped argument "it can only pay, so its price must be non-negative" is wrong at
   the level of an action. The probe says what a weight is; only the paired arm says which direction is right - so a cue change is
   accepted on the arm (take rate AND margin), never on the probe. For a cue the player does not choose, the probe plus the twin is
   still the right first move.
5. **BUILDER is invisible (L636, owner: fix it when there is time)** - the milestone pool has 11 types, the observation 10, so in
   **27.1 %** of games (measured: 72.9 % of round 0-1 rows show three milestones in play, 27.1 % show two) one milestone has no
   columns at all: no progress, no opponent progress, no `isAustellarPick`. The fix is four columns plus a hard guard that throws on
   any milestone type without a column; it changes the layout hash and therefore **starts a new brick lineage** (an old bundle and a
   new bundle cannot share a JVM cell), so it is a plan for the critic and it is batched with any other layout gap we know of.

### The evening's verdict: the league curriculum lost, and the control says why (L637, L638)
The one-way protocol with the champion in the SAME cell - the only fair ruler for a past self - turned the morning's readings over:

| cell | `curr2phase` (with the caller) | champion in the same cell |
|---|---|---|
| vs `it3` | 57.53 % | **62.83 %** |
| vs `planmix` | 54.63 % | **57.83 %** |
| vs the clamped caller | 60.07 % | **64.03 %** |

The candidate is behind on all three, **including the caller cell it was built for**. The control (`2026-12-10_curr2nc`, the same
recipe on the four selves alone, no caller) reads 56.47 % against `it3` and 54.87 % against `planmix` - **the caller is exonerated
and the corpus is the cost**. The named confound is volume (67 243 league PICK_PHASE rows against the champion's 214 131 world-mix
rows, and that mix pack no longer exists), so the volume-matched replay (`curr2wr`: league + `phaseworld4` + `planmix`, 415 574
rows) is the last control of the night; if it recovers the champion's level the league corpus is merely small, if it does not the
league corpus is the wrong teacher for this brick. Iteration 1's "+6.6 vs it3" is retroactively not a gain: it was a swapped cell
with no baseline.

### 10/12 (night): the new layout is live and its first bundle is frozen

The signed layout batch (L641) executed: the encoder carries the eleventh milestone (**BUILDER**) behind `-Dares.obs.layout=2026-12`,
all five controls pass with the tokens the critic demanded (L644), and the remapped champion's anchor against NETWORK read
**67.1 % [65.6, 68.6] at 4 000** - the lineage is valid. The first corpus of the lineage (`curr4`, four remapped selves, 10 000
games at cap 16, ~160 000 phase rows) is packed at **1 768 238 rows, hash 3a7c235af05cbbf9**, and `2026-12-11_L1260` is frozen
(trio AUC 0.895-0.899 / R2 0.553-0.560, phase AUC 0.9078 / R2 0.5987, the champion's policy and mulligan remapped).

Two things the night taught about the new lineage:
1. **The candidate gate refuses a first-lineage bundle by design** (one corpus for three members, 10 000 games against the
   champion's 20 000, the champion's mulligan, and the common pack `fresh20k` is the old layout). Its mirror against the remapped
   champion is therefore run with the gate OFF and DECLARED - a comparison of two bundles in the same layout, not a promotion.
2. **A new-layout bundle needs `ares.obs.layout` in every cell's JVM** (`league_eval --layout 2026-12`); without it the models are
   1260 wide and the encoder produces 1256, which the loader reports as "retrain it".

### The new lineage does NOT need to be restored - it starts at full strength (11/12, morning)

The remapped champion (`2026-12-10_j117_remap`) carries the champion's own policy, trio, phase and mulligan at **67.1 % [65.6,
68.6]** against NETWORK - so the layout cost nothing: the old bricks survive the remap as the SAME function, and the 22-30 % of the
first two fresh bundles is a FRESH-trio deficit, not a loss. The lineage's base is therefore at the champion's level already, with
BUILDER visible and unused, and the work is to IMPROVE on it, not to rebuild it.

That changes the next bundle's shape: a trio of **three distinct corpora** - the champion's remapped `value_1` (planmix, the strong
style), `curr5` (20 000 league games) and `curr6` (the plan world at cap 16) - which is the replay design the record already uses
(L438/L444 require distinct corpora per member; two fresh seeds of one corpus add a seed, not a sample). If that trio beats the
remapped champion in the mirror, it replaces the base; if not, the base stays and the corpus keeps growing.

### The morning after L645: volume first, then COMPOSITION

`curr5` (20 000 games, cap 8, four remapped selves, C:) is the volume test for the new lineage's trio. If it lands at the champion's
level the lineage is alive; if it does not, the next variable is COMPOSITION, and the command is the one the champion's own best
value brick was built with - a plan world:

    py -3 ml/gen_corpus.py --out C:/ares/data/curr6_policyit6 --games 5000 --threads 14 `
        --bundle D:/ares/bundles/2026-12-10_j117_remap --opponent-bundle D:/ares/bundles/2026-12-08_policyit6_L1260 `
        --phase-profile "5:0.35,1:0.25,2:0.2,4:0.1,3:0.1" --max-rows-per-game-type 8

`planmix` (the corpus of `value_1`, 3.1M rows) was exactly that kind of world, and the phase bricks showed that composition separates
bricks at the same volume (L642/L643). Both variables are now cheap: 20 000 games are ~5 h on the SSD and a brick is 15 minutes.

The next corpus should be **20 000 games** (the gate's volume rule: 90 % of the champion's 20 000 per brick) at cap 8-16 depending
on disk; `curr4` at 10 000 is the lineage's pilot, not its measurement.

### The owner's lever: the row cap, not the games (10/12)
The corpus logger keeps **8 rows per decision type per game** (`gen_corpus --max-rows-per-game-type 8`), and most types land
exactly on the cap (`curr2`: BUILD_CARD 8.00, DRAFT_CARDS 8.00, PICK_PHASE 8.00, ...; 93 rows a game in total, 0.49 MB of pack a
game). But a seat makes **~23 phase picks a game** (L610), so the cap keeps a THIRD of the phase decisions and throws away the
other two thirds - the volume loss is largest exactly where the brick is weakest. Raising the cap to 16 doubles the rows at no
simulation cost (the logger counts the same walks); 12 500 games would go from 1.16 M rows / 6 GB of pack to ~2.3 M / 12 GB on a
disk with 404 GiB free, and PICK_PHASE would reach 200 000 rows against the champion's 214 131. **This is the missing control for
tonight's volume confound**, and it is cheaper than replaying old packs. The next corpus is therefore specified as
`--max-rows-per-game-type 16`, same opponents and games as `curr2`, so the comparison with tonight's brick changes one variable.
It is running as `curr3` (four selves, no caller - L638 exonerated it - on **C:, the SSD**, raw deleted at pack time), and the
first arm confirms the arithmetic: **178 rows a game, 16.00 phase picks a game (was 8.00), 2.28 GB of pack per 2 500 games**, so
the merged pack lands at ~9 GB and ~160 000 phase rows.

**The same pack is the trio's volume test.** `curr3` carries all fifteen decision types, so once the phase brick has been read, the
value trio (three seeds of the current recipe: margin, hand block masked, 4 epochs) trains on it and is measured against the
champion in the same cells - the more important brick gets the same one-variable question, and the pack already exists, so the
cost is three trainings (minutes) and the cells.

**Cap 24 is not the next step after all.** Reaching the same 160k phase rows at cap 24 needs only ~7 000 games (23 picks a game),
so cap 24 x 7 000 and cap 16 x 10 000 have the SAME phase volume - and the record's labels are per game, so more games buy more
outcome diversity for the same rows. `curr3` is therefore already at the volume point that L639 recommends, and if it lands within
~2 points of the champion the phase line has no further volume step worth paying: the next block is the SIGNED layout batch
(`docs/PLAN_LAYOUT_BATCH.md`).

## 09/12 (v6.6 step 1 CLOSED): the hand-visible critic is not the lever - the OBJECTIVE does not see cards

The signed plan's first step is done and it closes the item: a critic trained on `BLUE_INPUT` by the mulligan recipe (no hand
mask, the current layout) is a healthy model (val **R2 0.739, AUC 0.953**) that still cannot tell a scoring card from an income
card - correlation with printed points **+0.113** against the deployed critic's **+0.093**, a 0-point card reading dV
**+0.0019** against a scoring card's **+0.0025** - and it fails the signed decay bar (**late/early 0.212** against 0.10): a held
card keeps a fifth of its "value" in the last quarter, where it scores nothing (L613).

**What that says.** The hand block is not inert because it is masked; it is inert because the **margin target** does not reward
card identity. Unmasking it moves the model's mean V by ~0.3 % per card. So the next question is not "which menus to unmask" but
**"is there an objective that values a card, and is it worth a night?"** - and that is a plan question, not an experiment: the
record already has two probes there (a card-advantage target at +0.415 split-half, and the offline-teacher closure: label 39.6 %
stable, gap/noise 0.125).

The instrument gained: `ml/card_value_check.py --types BLUE_INPUT --by-round` - the decay test is now a permanent check for any
value brick, pack-only, minutes.

## 09/12 (plan v6.6, signed by review 26): the hand-visible critic, measured offline first

Review 26 SIGNED the direction and rewrote two steps so they are executable. The order is now offline -> audit -> per-seat ->
cell, because the plan's audit-first order spent the long pole before the cheap mechanism check.

**Step 1 (minutes) - train the critic and check what it does to card value.** `train_value --packed it3 --out
C:/ares/tmp/handvis_blue --types BLUE_INPUT --target margin --names <obs names>` (the mulligan recipe: it sees the hand). Then two
offline checks, both from the pack, no games:
- **card value**: flip each `cards:in_my_hand_X` bit on the BLUE_INPUT rows and read dV from the hand-visible model. Printed
  points are the floor (the deployed critic reads **+0.093**, L208), and a card that scores nothing must not outrank a scoring
  one.
- **decay**: the same dV grouped by `round/40`. Pre-declared bar: the mean of the last quarter of the game is **<= 10 % of the
  early mean**, interval including 0 - an unbuilt hand card must be worth nothing by the last round (L211).
`ml/card_value_check.py` needs `--types BLUE_INPUT` and `--by-round` (it hardcodes `PICK_PHASE`/`COLLECT_INCOME` today and only
targets printed points), and "values a card by what it does" must be measured against a non-circular target or struck.

**Step 2 (hours, underpowered by design) - the slot-level judge audit.** No `applyOn` branch: `BLUE_INPUT`/`BUILD_INPUT` are
**slot sequences inside a pending action**, the candidate is a value in the partial input map, and the action runs only after the
remaining slots are filled with the card - `applyOn` has neither. The audit reuses `rankBlueSlot` (resp. `scoreBuildWith`), so
the log carries the **slot kind**, the analysis filters to card slots, `judgeWorlds=8` with a 4/4 held-out split per slot, and
the MDE is stated: **a null below 2.5 margin points closes "no effect above 2.5", not the item** - the card effect is 0.2-0.4
points, so the audit is a sanity check and the CELL is the readout.

**Step 3 - the per-seat twin.** `typeModels` is read with no seat (1493/1589); add `typeModels2` +
`typeNetsFor(player, type)` in both score paths and the seat-gate liveness test. The cell then uses
**`valueModel.types2=BLUE_INPUT:<dir>` on the strong seat** with `types` empty - `valueModel.types` is global and would treat
both seats (the L588/L590 class, sixth time).

**Step 4 - one cell**, 5 000 games swapped on one seat; then the champion cell with L370's acceptance (two fresh seeds, own
anchor against 65.8 [64.3, 67.2], mirror above 50).

**Stop rules.** Step 1: the decay bar or the printed-points floor fails -> close the menu, try `BUILD_INPUT` only if the
mechanism check passes there. Step 2: no readout above the MDE, and the cell decides. Step 4: inside 50 +- 1.4 -> the menu is
not a lever.

**Second**: `BUILD_INPUT`/`DISCARD`/`SELL` after BLUE_INPUT, and the build-heavy teacher only once the teacher's card judgement
moves (L579/L580, L95, L48).

**Refused**: more compute on the policy loop (L570/L573/L572), a new observation column before the fit is fixed (L511), a 4th
member from an existing pack (L451/L452), the league as a lever (L574), an `applyOn` branch for the slot menus (review 26), and
everything v5.1-v6.4 closed.

## 09/12 (plan v6.4 WITHDRAWN): the plan-code channel is inert, so there is no night to spend

The item was "drop the four `plan:my_code_bit_*` columns from the critic and measure the swap". Its mechanism rested on KNOWLEDGE
item 7, which has carried the claim since 05/12 that the deployed trio is confounded by a channel it cannot see. **The claim is
false (L611), and the check took five minutes**: `plan:my_code_bit_0..3` are the last four observation columns, and they are
**constant zero** in every pack - `it3`, `onpolicy3`, `planmix`, `plancond2`, `phaseworld4`, `fresh20k`, `nocode` - and at play
(`GameService` assigns a code only under `-Dares.agent.planRand`, which no bundle sets). A constant input is absorbed by the bias,
so dropping it is an exact no-op up to a re-fit; the reviewer reached the same conclusion independently and refused the plan
(Review 24), and KNOWLEDGE item 7 is corrected: the hand mask is the real confound, the plan-code channel is not.

The two guards stay and are what keep the channel dead: `ml/action_coverage.py` exits 2 on a non-zero plan column, and
`PlanCodeContainmentTest` holds 4/4.

**Where that leaves the board.** Every named axis is now closed by measurement, not by assumption: the phase corpus (four seeds),
the value's data axis (L203/L437/L560/L572), the target (AUC), capacity (pre-screen), the draft critic (winner's curse, L585), the
mulligan (L495), the fresher teacher (L598), the plan-code channel (L611), and every search lever (L600/L601/L602/L610). The
champion stands at **65.8 % [64.3, 67.2]** and is unchanged.

So the next step is not another experiment: it is a choice of investment, and it goes to the critic before anything runs - more
compute on the ONE loop that has paid (policy distillation: +1.45 then +0.86, saturating), or a new class of observation
FEATURE (the only critic axis KNOWLEDGE item 4 leaves open).

## 09/12 (day): P1 closed on both sale menus; L2 is the last item and is measuring its cost

**P1, the junk gate beyond the mulligan - CLOSED, twice, without a candidate.**
- The FORCED end-of-round discard (`SELL_CARDS_LAST_ROUND`, a hand above 10 at the end of a round - the owner's rule, L607):
  extending the gate there at the threshold the sweep derived (500, the gate as selective as the mulligan's 30 %) reads
  **62.36 % [60.85, 63.85] against the champion's 65.8** - **-3.4 points**. A forced discard is not an opportunity: the gate
  widened the choice of WHICH cards to drop and sold cards that still had value.
- The DELIBERATE sale (`SELL_CARDS`, offered next to a build in phases 1-3, 123 times a game per seat): at threshold 0 the
  gate would sell on 83.9 % of them, and the filter that keeps the tail (1000) moves only **0.18 sale decisions per seat per
  game** - below the plan's own 0.2 floor. **The stop rule fired** (L608/L609). The owner's framing is recorded with the row:
  a hand of ten cards is an asset, and aggressive selling lowers both the score and the number of cards built.
- The gate stays a mulligan instrument; the champion is unchanged. Both experiments cost one 4 000-game cell and two sweeps.

**L2 - search INSIDE a round (the plan's last item).** Instruments in place: the round-boundary stop in `treeTurnChoice`
(`tree.round=true`, pinned to `decisionsMade() > 0`), the depth-1 negative control in `TreeDriverTest`, and the measured depth
of **~16 decisions per round per seat** (uncapped profile of 200 games: 377 intra-round decisions a game per seat against 23.7
phase picks). The first step is the cost gate (`ml/round_line_cost.py`, budget 6): a lever that cannot finish a game is not a
lever (L602).

## 09/12 (morning): where the night landed

| line | verdict |
|---|---|
| the served player | **`2026-12-09_j117`**, **65.8 % [64.3, 67.2]** vs NETWORK (4 000). The stop-baseline fix had loosened the mulligan gate; `junkMargin=117` restored the behaviour the 64.96 record was measured with (L591/L594) |
| S3 - fresher teacher (`determinizeSamples=2`) | **NULL at the cheapest step**: 64.9 % [63.4, 66.4] against 65.8, and ~1.6x slower. The teacher is different (200/200 games diverge, L595) but not better, so the policy loop's saturation is not determinisation noise, and no corpus/training was spent (L598) |
| S1 - line tree | **PARKED, structurally**: alive and not a `pairs` rewrite (8/8 menus differ), but `BUILD_CARD` is asked ~2 500 times a game and a line costs a simulation per iteration -> 12.8x per game (L597). Three defects found and fixed by running it: a child node reused across determinised worlds, a stale root indexing a new menu, and an UNPINNED root (the tree searched whatever menu the simulation raised first, L599). With the pin, liveness is 8/8 answered |
| four VOID rows | L586, L526, L527/L529, L531 were symmetric mirrors or unhit seat gates (L588/L590). The instrument that replaces them: `ml/treatment_cell.py` (the champion's weights at a second path + `treatPolicy`, swapped) |
| `projectBuilds` | **NULL, properly measured**: 49.4 % [48.0, 50.8] over 5 000 games, one seat, swapped (L600) - the same conclusion the void row claimed, now supported |
| blue-action playout | **running** on the same instrument (`playoutExtra=PERFORM_BLUE_ACTION`) |

**Rule the night added**: an instrument must be shown to reach ONE seat (and the ONE menu it is asked about) before a number is
read; `cell_design` refuses a self-pair flag cell, `TreeFlagLivenessTest` pins the seat gate, and the tree pins its root menu.

## The line

**A powerful player, built by discipline rather than by hunting levers** (owner, 06/12: "if you play powerfully it beats the
wife anyway"). After two nights the record is simple: one solid lever (the phase critic, +3.1 self-play / +2.8 NETWORK) and a
long list of nulls, most of them confounded. The line from here is four rules, each with an instrument:

1. **Quality is a FLOOR, not a predictor** - `ml/brick_audit.py` shows the champion did not deploy its strongest members
   (bits_fresh 0.6625, rot 0.6468 against planmix 0.6221, L520), and the gate keeps the trio mean within 0.01 of the champion's
   so a downgrade cannot sneak in. But the bits class then read **46.0 % [44.6, 47.4]** in play while its trio was *above* the
   champion's on the same rows (L524): same-rows R2 measures the corpus, not the states the search evaluates, so quality is a
   floor and never a reason to expect a gain. The gate stays; the audit chooses bricks; neither predicts play.
2. **Quality-matched swaps** - a world is tested by replacing a member of EQUAL same-rows quality, otherwise the cell measures
   the quality change (L518: five nulls, every member 0.01-0.02 below the slot it replaced).
3. **Clean inputs - open, and the first form failed** - the per-card presence bits carry what the aggregates carry on the
   corpus (bits-only 0.6288 vs counts-only 0.6234; the count's unique R2 is 0.0007, L515), but the bits CLASS lost 4 points in
   play at equal quality on neutral packs (L524 corrected by L530), so the aggregates stay and the bits experiment is closed as a
   player, not as a measurement.
4. **Sequence planning is the untested axis** - every menu is ranked one action ahead by V; the only lookaheads are the phase
   round playout and the two-build pair, and the bracket doubling is used greedily today (84.3 % of games use it, L516).

The ruler stays the league (DESIGN 2); NETWORK is an anchor, and the phase critic is the brick most likely to move it.

## Night 01/12 -> 02/12: the style line closed, a real lever found

| test | result |
|---|---|
| **E1** - one rotation member (mask fixed, plan-code shortcut removed) swapped into the deployed trio | **54.8 % [53.4, 56.1]** (L427) |
| **the control** - the same swap with a member trained on the champion's OWN corpus | **54.2 % [52.8, 55.6]** -> the gain is **diversity**, not styles (L429) |
| **a trio from two corpora**, then **three corpora**, then all three foreign | 55.1 %, 54.8 % (L430, L431): the effect doesn't grow past ~5 points |
| **the bundle** - champion policy/phase/mulligan + the three-corpus trio, against the champion, each side with its own critics | **53.3 % [51.9, 54.7] over 5 000** (L432) |
| **the phase forks** on the world player | +0.79 [−1.39, +2.99] / +0.47 [−1.56, +2.54]: bounded, not settled (L428) |

**The recipe that came out of it**: one value member per CORPUS, at least two corpora - not three seeds of one sample. The
deployed trio's members were interchangeable (L360) and any member from a different 20 000-game corpus decorrelates the
ensemble by 3-5 points. The corpus's content does not matter (styles and a fresh champion corpus are equivalent), so
this is not the style line coming back: it is an ensemble property.

**Deployed for the browser**: `D:/ares/bundles/2026-12-02_diverse`, and `tools/play_web.ps1` now serves it by default.
Its level against NETWORK is now measured: **50.1 % [48.6, 51.6]** on the repaired engine (L435).

**Dropped**: the multi-lap plan world (L425). Its forks are bounded (L428) and its phase collapse is unexplained; it is not
worth another night.

## 02/12 (22:23): `2026-12-02_it2` is the champion - and QUALITY is eliminated as the reason

| what | result |
|---|---|
| against `2026-12-02_it1`, swap, 2 500 each | as AGENT 52.06 %, as AGENT_V2 52.68 % -> **52.4 % [51.0, 53.8] -> ACCEPT**, 0 failed (L460) |
| the trio's same-rows quality | **DOWN**: 0.6319 against 0.6455 - the replaced member (`fresh20k_ctrl_s1`, 0.6662) was the STRONGEST |
| the new member | `it2_s1`, trained on 20 000 games written by `it1`: own-rows R2 0.6155 / AUC 0.934, 2 minutes of training |
| the pair's side effect | 0.6 points (52.06 vs 52.68) - against 4.1 for `it1` vs `diverse`, so the AGENT/AGENT_V2 offset is not a constant |
| against NETWORK | **52.0 % [50.9, 53.1]** over 8 000 games in two samples (52.4 and 51.5, 0 failed; the pool excludes 50, either sample alone does not) - L469 |
| served in the browser | yes (`tools/play_web.ps1`) |

**Why this is the day's cleanest evidence**: `it1` gained +2.8 by moving the trio's quality UP, `it2` gained +2.4 by moving
it DOWN. Two gains of the same size with opposite quality changes cannot both be quality; what they share is that the new
member is trained on games **the current player itself wrote** - a fresh ON-POLICY sample. The cost is one 20 000-game
generation (~3 h at 14 threads) plus ~2 minutes of training, with the policy, phase, mulligan and search untouched.

## 02/12 (earlier): `2026-12-02_it1` was the champion - accepted, but WHY it wins was open

**`2026-12-02_it1`**: the `2026-12-02_diverse` policy, phase and mulligan **unchanged**, and the trio's first member
trained on **20 000 games written by the champion itself** (a corpus that did not exist before).

| what | result |
|---|---|
| against `2026-12-02_diverse`, swap of both model-set assignments, 2 500 each | as AGENT 50.8 %, as AGENT_V2 54.9 % -> **52.8 % [51.4, 54.2] -> ACCEPT** (L444; "seat" corrected to "side" by L450) |
| the brick gate, before the cell | **COMPARABLE**, same-rows dR2 **+0.007**, phase 0.913, mulligan 0.9132, 14 heads, chain **3 counted** (L441) |
| against NETWORK, 8 000 games in two directions, own flags | **51.5 % [50.5, 52.6]** (51.4 and 51.7 separately, 0 failed) - above parity for the first time (L448) |
| served in the browser | yes - `tools/play_web.ps1` default |

**What this does NOT settle** (review 3, L450-L456): the member it replaced (`w1_s1`) was the trio's **weakest** on
same-rows R2 (0.6071) and the member it added (`it1_s1`) reads **0.6234** - the gate's dR2 moved from -0.010 to +0.007,
exactly that +0.016. So **+2.8 is at least as consistent with a critic-quality upgrade as with corpus diversity**, and the
diversity claim for this bundle is withdrawn until a **quality-matched swap** runs. The fourth-member cell that suggested
"saturation" added the **worst** member (0.5949) and is dilution (L452). The first gain (`diverse`, +3.3) still has the
signature diversity predicts. The deployed recipe is what the gate now enforces: **three DISTINCT corpora** (L454).

**The owner's question about his vector, answered** (L440-L443/L445): the new champion is **not wider** (134 vs 136 distinct
greens, entropy 0.895 vs 0.901) and **not more top-heavy** (top-5 19.0 % vs 20.7 %), its tail is thinner (12.4 % vs 15.1 %)
and its **ordering of the favourites changed wholesale** (rank corr 0.48: titanium/energy up, draw/scholarship down). At
20 000 games of its own the shape reproduces to 0.1 points and **every one of the 144 green cards is built >= 5 times**
(L442). Diversity does travel with winning inside a game (+0.15 win rate, L443) but **both champions average 10.0 vs 9.8
distinct greens** - the edge is the ordering, not the spread. On phases, a small phase-1 shift is **not detectable**
(54 % [~41, ~67]) while the composition that separates winners is **more phase 2 (77 %) and far less phase 4 (18 %)** - an
association with an endogeneity caveat, not a plan (L445).

## 02/12: a new champion, and what it cost to find

**`2026-12-02_diverse` is the champion** (frozen with `RECIPE.md` in its bundle dir): the old champion's policy, phase and
mulligan **unchanged**, the value trio built from **three different 20 000-game corpora** instead of three seeds of one.

| what | result |
|---|---|
| against the old champion (A/B swap, 5 000 games) | **53.3 % [51.9, 54.7]** -> ACCEPT (L432) |
| against NETWORK (4 000 games, repaired engine) | **50.1 % [48.6, 51.6]**; the old champion on the same engine **41.8 % [40.2, 43.3]** (L435) |
| the brick gate (same-rows dR2, phase, mulligan, heads, chain) | **COMPARABLE** (L439) |
| its plan | a blue/red engine against SMART (2: 37 %, 3: 43 %), the classic mix against the old champion (L436/L437) |
| its green cards | same diversity, thinner tail, a DIFFERENT set of favourites (titanium/energy up, draw down; rank corr 0.48, L440) |

**The benchmark was broken and is fixed** (L433/L434): NETWORK crashed on ~50 % of games since the 29/11 phase-upgrade rule
(a card applied the same upgrade twice); the fix stops the AI offering an upgrade it already owns. Every NETWORK number
between 29/11 and 02/12 was computed on survivors and the old 48.8 % bar predates the rule - it is retired.

**The style line stays closed** (L427/L429): a rotation member and a member trained on the champion's own corpus gain the
same +4-5, so what pays is ensemble DIVERSITY, not the corpus's content.

**Running**: `it1`, 20 000 games written by the new champion itself (~15:05), then one member on it -> bundle
`2026-12-02_it1` (that member + `fresh20k_ctrl_s1` + `rot_nocode_s1`) vs the champion, swap, 2 500 per direction.

**The night of 02/12 -> 03/12, in order** (each step gates itself; one cell at a time):

| # | what | state |
|---|---|---|
| 1 | `it1` vs NETWORK, two independent samples | **done: 51.5 % [50.5, 52.6]** (L448, corrected L453) |
| 2 | `it2`: a 20 000-game corpus written by `it1` -> member -> cell vs `it1` | **done: 52.4 % [51.0, 53.8] ACCEPT** - quality went DOWN (L460) |
| 3 | `it2` vs NETWORK, two samples | **done: 52.0 % [50.9, 53.1]** (L469) |
| 4 | `qmatch`: a member on the it1 corpus at half the training | **done: 53.6 % [52.2, 55.0] over `diverse`** (L465) |
| 5 | `playoutOpponent` with a frozen past champion (weak-probe SMART replaced before it ran) | **done: 52.5 % [51.4, 53.6] vs the plain 52.0 % -> +0.5 +-0.8, neutral** (L471) |
| 6 | **the hand-aware PIMC leaf** (`valueModel.leaf`): `V(my full obs) - V(their full obs)` on the determinised hands | **running**: sample A **50.3 % [48.8, 51.9]** - the arm looks NEGATIVE; sample B in flight |
| 7 | **the build playout** (`horizon=1` on `BUILD_CARD`, `horizonStop`): a build candidate played to the end of the round, so the opponent's phase 3 is inside the comparison | queued after (6). Cost measured: 8.0 s/game at 2 threads vs ~4.5 (~1.8x) -> ~80 min per 4 000-game cell |
| 8 | three phase **treatments** vs NETWORK: income up (`4:0.1` -> 12.5 %), income down (`4:-0.05` -> 3.1 %), builds up (`2:0.05` -> 48.3 %) | queued |
| 9 | the 1 000-game paired corpus (`it1` vs `five_it1`) for the card/phase instruments at 5x the sample | queued |
| 10 | **hand-blind discards** (`policyChoice=DISCARD_CARDS`, or an unmasked per-type critic for the hand menus) | queued |
| 11 | **the separating test**: a member from a 20 000-game corpus written by `diverse` (strong, NOT the current player) - fresh sample vs on-policy | queued last (~4.5 h including the cell) |
| - | the fair saturation test (`four`, a fourth member of average quality) and `determinizeSamples=2` | deferred |

**The night runs SERIALLY, one cell at a time** (no two cells compete for the 16 cores): `it2` (**done**) -> `qmatch` ->
`four` -> `it2` vs NETWORK (two samples) -> the three phase treatments + the 1 000-game paired corpus. If `qmatch` pays, the
next question is **on-policy or just a different sample**: the same matched-quality swap with `w1_merged` (20 000 games from
the plan world, neither the champion's play nor a corpus already in the trio) separates the two.

**Review 3 of the day** (docs/CRITIQUES.md, L450-L456) found that three of the day's explanations were overstated while the
champion itself stands: the "seat asymmetry" is the AGENT/AGENT_V2 side (the cells balance seats inside every run); the
`it1` gain is confounded with a +0.017 R2 upgrade of the weakest member; the "fourth member" cell was dilution; direction A
of the NETWORK measurement includes 50; the card-shape differences are nulls at 200 games; and the phase result is one
endogenous axis. Every superseded ledger row now carries a marker, and the two false instrument claims (`cell_log` not
wired into `league_run`; the gate not enforcing distinct corpora) are fixed and tested by mocking the failure.

**Note**: the new champion costs ~2.4x the CPU per game (1 151 decision rows/game), so a 20 000-game iteration is ~5 h.

**The instruments that came out of the owner's questions** (02/12):

| question | answer |
|---|---|
| did he get stricter (fewer, stronger greens) or wider? | **neither**: same diversity (134 vs 136 distinct, entropy 0.895 vs 0.901), a flatter middle (top-5 19.0 % vs 20.7 %, tail-half 12.4 % vs 15.1 %), and a **different ordering** (rank corr 0.48) - L440 |
| is that shape real or small-sample noise? | **real**: on his own 20 000-game self-play corpus both seats read 0.895 entropy / 19.0 % top-5 / 12.3 % tail-half and correlate 0.988; at 23 000 builds he builds **every** one of the 144 green cards >= 5 times - L442 |
| does "more different greens" win? | **+0.15 win rate inside a game** (54.1 % vs 34.7 %), surviving a build-count control only when a player is short of cards; but both champions average **10.0 vs 9.8** distinct greens, so diversity is not the edge - the ORDERING is - L443 |
| in games between the two champions, who picks which phases and who wins? | new **53.25 %** (105/3/92), phase mixes within one point of each other (13/28/32/10/17) - L437 |

**The number in the browser** (L458/L459): the UI's win probability is now a **display-only outcome critic**
(`C:/ares/runs/value/outcome_it1_s1`, 2 min to train on the champion's own corpus, AUC 0.932, already calibrated as it comes
out - Brier 0.1136 against an isotonic ceiling of 0.1136). The margin trio it used to show was biased low by 7-13 points
(50 % shown where 62.7 % won). In a decided game the outcome critic reads 99.5 % where the trio reads 98.8 %, with the actual
rate 100 % over 209 rows; the search is untouched (`-Dares.agent.valueModel.display` is never read by the ranking), and
`tools/play_web.ps1` serves it by default.

**The brick gate now runs** (`ml/brick_gate.py`, L441): it reads a bundle's own `RUN.json`, counts the policy chain instead
of accepting a typed number, scores every trio member on one common pack, and `league_run` refuses a cell whose candidate
fails it or whose two seats disagree on the phase/mulligan weights. `--gate-off` is the only way past, and it says so.

## The queue after lap 1

0. **The k=1 isolate** (the critic's fair comparison, `CRITIQUES.md` §Review 2 item 4): both policies have ONE link from
   the SAME ancestor (the champion), the same value/phase/mulligan, and differ only in **which corpus the link was trained
   on** - the plan world (`w1_ce`) versus the champion's own play (`ft20k_ce`, L414). That is a pure policy-corpus cell:

   ```
   py -3 ml/bundle_accept.py --candidate C:/ares/runs/policy/w1_ce \
       --incumbent C:/ares/runs/policy/ft20k_ce \
       --value D:/ares/bundles/2026-11-27_five_it1/models/value_1,.../value_2,.../value_3 --games 2500
   ```

   It answers "does the plan corpus teach more than the champion corpus at equal chain length and equal volume", and
   nothing about the full candidate - which is the point.
1. `ml/comparable.py` - the brick gate, with `--common-pack fresh20k` (same-rows dR2 >= -0.03). At lap 1 it will still
   fail on the chain (>= 3 laps) for a FULL bundle comparison; the k=1 isolate above is legitimate at k=1 and says so.
2. Guard + per-phase distance against the world player **under the cell's config** (not the 3-type profile).
3. A/B swap, 2 500 per direction, each side with its own critics (`valueModel.phase2`), 3 trios if the point is within
   2 points.
4. Only if that isolate is positive: laps 2-3 (rate 0.5 -> 0.3 -> 0.1 -> 0) until the guard converges, then the full
   comparison.

## Blocked / open

| item | why it blocks | next step |
|---|---|---|
| `mulligan2` does not exist | a bundle cell cannot give the candidate its own mulligan; the champion's is used for both seats | add the per-seat property like `valueModel.phase2`, with a test |
| `plan_accept.py` has no `--candidate-phase` | its printed "next step" judges the plan with the champion's phase critic | add the flag, default to the candidate's |
| the champion's corpus and ancestor are gone | a same-rows comparison must use a corpus neither side trained on (`fresh20k`) | use `fresh20k` for the dR2 check |
| the guard's protocol | `check_player.py` searches 3 types, the corpora are 13-type | measure the world player under the cell's config |
| the style line (L408) | PROVISIONAL: masking + plan-code shortcut (L416, L420); E1 (`style_member.py`) is prepared, cells not run | run E1 after the world lap |

## Facts to keep in hand

- Best honest player: **48.8 % [47.3, 50.4]** vs NETWORK at 4 000 games (`2026-11-27_five_it1`, L201). No parity exists;
  51.6 / 51.1 / 50.9 are peek-era numbers that do not reproduce.
- One 2 000-game cell carries **+-2.5**; four identically-trained trios span 42.2-50.9 (L173, L204).
- The policy axis at ONE iteration: **50.7 % [49.3, 52.1]** (L414) - a null at +-2, not a closure.
