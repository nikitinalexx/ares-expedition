# PLAN — the current plan only (20/11)

## Current plan - 28/11/2026 (supersedes everything below)

**Goal.** A player that is stronger than the previous one, grown by its own loop, with no external opponent as the source or the ceiling.

**The global goal and the ruler (owner, 29/11).** The goal is a player that is strong **across styles**, not against one
opponent. It plays the hand it was dealt: every decision is "what can I maximise with these cards now", not "which plan
am I executing". It knows the whole card pool, including cards and lines no current player uses, and it finds new ones
by itself.
- **Strength is a property of a population, not a matchup.** The game is non-transitive: an income-heavy opponent
  punishes frequent phase 4, a build-heavy opponent punishes a slow engine, and one win rate flips with the opponent
  (62.05 % against one, 57.8/42.2 against another in a different config). The ruler is therefore a **league**: frozen
  past selves (every bundle), a **held-out** set the candidate never trained on, and **exploiters** (a sparring player
  selected to beat the current champion). A candidate is accepted on its **cross-play matrix** and its
  style-conditional table; a cell below 50 % is a named weakness. A single match - against NETWORK, the previous
  agent, or the last snapshot - is a screen, never the verdict.
- **The distillation trap (explicit).** "A new distilled snapshot beats an older distilled snapshot of the same
  tactic" is **not** strength. It is accepted only with held-out past selves beaten and no style cell lost. A ladder
  that only distils its own tactic is a closed loop, not growth.
- **Diversity is a gate, not a preference.** Per-decision-type and per-card coverage, phase mix, builds/game and the
  standard-project share are measured every generation; a win bought by collapse is not a win (the 29/11 decay:
  phase mix 20 % -> 7 % -> 2.2 %, mulligan declined in 100 % of rows, nothing looked).
- **Exploration is an output.** The loop measures coverage, turns a thin type or a dead card into exploration for the
  next generation, and records every known gap with a reason (`ml/gap_allowlist.json`). Finding new cards and new
  lines is the loop's job, not the owner's.
- **Evaluation cost and the meaning of a seed.** Many opponents need a **blocked design**, not "paired games": a set of
  world seeds (deck order, corporation offers, opponent hands) is shared by every cell of a block, seats are swapped,
  and the number of DISTINCT worlds is what the interval is computed over. A common seed does **not** keep two games
  identical after the first differing decision - and must not (METHOD 26: the deck shift is part of the effect). What it
  buys is (a) the same world at the fork, so the opening luck cancels within a block, (b) replayability, (c) a correct
  cluster bootstrap over worlds. Whole-game pairing is never claimed; decision-level counterfactuals (same K worlds,
  same continuation) are where pairing is strong.

**Principle (the invariant).**
`generator -> states -> honest labels -> VALUE -> search -> player`
The label is always the true outcome; VALUE extracts the signal; the search is the improvement. The only variable between iterations is the GENERATOR - the policy that decides which states get visited. Iteration 1 (a random player) worked because the generator was maximally diverse; the later loop collapsed because the generator became the greedy player itself.

**Measured facts this plan rests on.**
- Random 20k -> V1 48.8 %, V2 56.5 %, V3 62.25 % vs RANDOM at 4 000; V4 61.9 % = plateau.
- The plateau is the GENERATOR, not the value: self-play visited one style.
- At equal size (10k, same generator and mix), 15 % guided exploration was BETTER: 23.5 % vs 17.75 %, R2 0.51 vs 0.42 (L248). The earlier "exploration dilutes" compared 10k with 20k and measured scale.
- A hard named style is a handicap as a PLAYER (mirror: baseline 49.8 %, tags ~40 %), but a weak generator is still a valid source of states - the random player was weak and its corpus was the most useful we ever had.
- The ensemble is a brick of about **+5**, not +30: one seed of the shipped recipe is 40.6 % [36.4, 45.0], the trio
  45.8 % [43.6, 48.0] (L166). The 13-17 % arm differed in batch size and weight decay, not only in seed count (28/11
  audit).
- The product's 46.5 % anchor is NETWORK's world; it is retired as the ruler and may be used once at the end as a curiosity, not as a target.

**The generator ladder (each step one variable).**
- G0 **Lineage**: our own past checkpoints V1..V4 (and the exploratory player) as generators, ~2k games each, merged. Diversity from our own history, no hand labels.
- G1 **Soft exploration**: 15 % guided at BUILD_CARD/DRAFT_CARDS/PICK_PHASE, one coherent profile per game, never per-decision noise.
- G2 **Uncertainty**: with the three-seed ensemble, the generation root picks by `mean(V) + beta*std(V)`; beta = 0 at measurement. Explores where V is uncertain, no prior.
- G3 **Latent z**: one continuous vector per game modulating the policy; V learns the mixture; at play time the search picks z. Needs a schema change and a new model line - last.
- G4 **Randomised objective / weight-space mutation (ES)**: only if G0-G3 are flat.

**The measurement (fixed for every step).**
- Three masked seeds (`--drop-prefix cards:in_my_hand_`), target margin, 512/256, **batch 4096, weight decay 1e-3,
  dropout 0.2 on both hidden layers, 4 epochs** (the champion recipe; L62 and the 28/11 audit). The old loop recipe
  (batch 256, wd 1e-5, 6 epochs) is retired.
- Head-to-head vs the frozen P_n at 4 000 games; accept only if the 95 % intervals are disjoint and the effect is at least +3 points.
- Degeneracy profile: cards built per game, phase mix, standard-project share. A win bought by collapse is not accepted.
- RANDOM and SMART are screens, never the verdict. NETWORK is out of the loop.
- Novelty check for the generator: state distribution (phase mix, card families), not just win rate.

**Infrastructure gap to close first.**
The harness has no per-seat value model: both seats use `ares.agent.valueModel`. Add `ares.agent.valueModel2` for the strong seat (AGENT_V2), so (a) P_n vs P_n+1 is a direct head-to-head and (b) past checkpoints can be opponents. Default empty = today's behaviour.

**Order of work (revised after the 28/11 review).**
0. **Recipe audit (running).** The loop was trained with batch 256 / wd 1e-5 while the champion uses batch 4096 / wd 1e-3
   (L62). Retrain the existing 10k corpora on the champion recipe and re-measure the exploration/scale contrasts before
   any new corpus. Dropout 0.2 on both hidden layers is mandatory from here (owner, 28/11).
1. Tag-A/B: recorded as a diagnostic only (hard named styles are handicaps as players, ~40 % against the 49.8 % baseline).
2. `valueModel2`: done - the same model on both seats is 52.5 %, a weak seed on the strong seat gives the base 74 %.
3. **G1 alone** (15 % guided, same generator, 20k games, champion recipe), **three trios**, each against the frozen P_n:
   3 x 4 000 games, score margin primary, win rate secondary, seat split and degeneracy panel. Accept only if the median
   trio is at least +3 points and both the across-game and across-trio intervals exclude 50 %.
4. **Feature audit in parallel** (L208/L209/L211): if the features cannot express the winning combination, no generator
   will help; representation comes before G2/G3.
5. **G0 lineage** only after G1 is settled, and only as one variable on top of it.
6. G2 uncertainty (std only, not a value-ranked plan) and G3 latent z last.
7. Tree-over-a-line as a separate teacher only after the generator line is settled (0.08-0.2 games/s).
8. **Counterfactual labels (28/11 evening).** The deck shifts after every decision, so a label fork must share the K
   determinised worlds and average (METHOD 26). `--mode relabel` implements one state / two labels (exploratory game vs
   the deployed player's continuation). The measured sign flip (+1.5 unpaired vs -4.5 paired at K=2) says the current
   policy's build is not better than a random one at these states. If that holds at 2k states, switch to **per-action
   `Q(s,a)` labels**: fork every candidate (or the top-k) in the same K worlds, record the afterstate observation and
   its continuation margin, and train the value on afterstates. The search already reads `V(afterstate)` per candidate,
   so this is the quantity it consumes.
9. **The tree is the improvement operator (28/11).** The flat PUCT on `BUILD_CARD`+`PICK_PHASE` with the V3' value is
   **+7.25 points at 2 000 games** (L261). Its OUTCOME corpus does not distil: the distilled 1-ply is 40.1 % against
   V3' (L262), because the engine builder wins and the blue-action rows are winner-heavy. The right distillation is the
   tree's DECISION - its chosen action (policy target) or its candidate scores (value-ranking target), never the game
   outcome. `tree10k` raw is kept; repack with `--candidates` and train `ml/train_policy_ce.py`, or use the `RelabelQ`
   candidate scores. The tree may also be deployed directly if ~7 s CPU per game is acceptable.

### 28/11 night - the tree line (current state)

- **P_n+1 = tree + policy.** Flat PUCT on `BUILD_CARD`+`PICK_PHASE`, the policy trained on the tree's chosen actions as
  the PUCT prior: **58.4 %** against the 1-ply at 4 000 (1-ply 41.6 %, z -10.6), score 82.4 against 61.4, normal length
  (~29 turns). Budget 8 is as good as budget 16 - the prior carries the search.
- **The fast student.** The same policy on `BUILD_CARD`+`PICK_PHASE` inside a plain 1-ply gives **53.3 %** (value seat
  46.7 %, z -3.0); five menus do not add (53.3 vs 53.4). The tree's search still adds ~5 points beyond the policy.
- **What distils:** decisions, not outcomes. The outcome corpus is 39.7 % (margin) / 41.2 % (outcome) and prolongs the
  game; the policy prior is 58.4 %.
- **Running:** `teacher10k` from tree+policy1 -> `policy_tree2` -> eval (the second distillation iteration).
- **Next levers, in order:** (1) policy iteration while it compounds (teacher = the new tree+policy); (2) the LINE tree
  (`search.tree.turn=true`, depth 3-4) with the policy prior - the flat tree saturates at the prior; (3) Q-ranking on the
  tree's candidate scores (`RelabelQ`, `tree10k_cand`) for a value that ranks candidates, not the chosen action; (4) an
  absolute screen against SMART/RANDOM (never NETWORK) to know where the tree+policy stands.

**What would falsify this plan.**
- A three-seed ensemble trained on a mixed-generator corpus that does not beat P_n at 4 000 with disjoint intervals means generator diversity is not the binding constraint; the next suspect is representation (features), not more data.
- A head-to-head baseline of the same model on both seats that is not ~50 % means the instrument is broken and no ladder number is valid.

**Risks.**
- Self-referential drift: the population can converge to a local style. Antidote: the generator population + novelty check + the archive.
- Label contamination: the generator must be coherent per game; never per-decision noise.
- Disk and memory: pack and delete the raw corpus; chunk size follows rows per game (afterstates OOM at 5 000-game chunks).

---

History and the reasoning that produced it: `docs/LEDGER.md` (what we ran and concluded) and `docs/METHOD.md` (the rules). Older plan documents are
in `docs/archive/` and are not current.

## Where we stand

* **Champion**: 73.17% [72.3, 74.0] vs SMART (10 000), **39.8%** vs NETWORK.
* **The practice lever is real but bounded**: one fine-tune on 5 000 fresh self-play games gives **75.16%** [73.94, 76.23], and the second iteration
  **74.53%** [73.30, 75.75] - flat, and the health panel shows a *behaviourally identical* player (LEDGER 43). So +2 once, then a converged fixed
  point. It is the first measured gain over the champion, and it is not a loop that keeps paying.
* **The NETWORK gap is tempo, not conversion**: NETWORK plays twice the red cards (8.6 vs 4.2 per game) and wins TR, printed points, milestones and
  awards; the agent wins the resource-card channel by 10 points. Against NETWORK the agent is 43.25% [40.2, 46.4] after two practice steps.
* **Why the old readings were wrong**: the 30-point gap between a specialist's own critics and the champion's is critic quality and off-policy
  labels, not plan-conditionality (VERIFICATION_1). The value is plan-conditional by definition; it was never the binding constraint.

## The plan

**One loop, and it is the practice loop.**

1. Generate 5 000 games with the current best player (~1 h).
2. Fine-tune the champion's policy on them (~1 min), **with `--max-chunks-per-type` set to use the whole corpus**, and later with forced rows masked
   (P2) once the flag exists.
3. Measure at 5 000 against SMART and 1 000 against NETWORK (~1.5 h).
4. Keep the new bundle if it is better; repeat. Stop when two consecutive iterations are flat within the noise model (±4 points at 5 000 games).

Three things to fix inside the loop, in order, each cheap:

* **the half-corpus default** (`--max-chunks-per-type 10` on a 20-chunk corpus): one run tells whether the full corpus trains better;
* **the flag and mask for forced rows** (P2): required before any nudge is used again, including the red/event one;
* **the red/event practice arm** (R), and the economy arm (E) as its control: same size, same recipe, same critics, both benchmarks - because the
  owner's objection is right that more red cards may simply be a consequence of a stronger economy.

The specialist/gate/two-target machinery is **shelved** until the practice loop stops paying. None of it is needed for the +2, and the control
says the plan was the wrong unit.

## The health panel: strength must not be bought with degeneration, but a strong degenerate is KEPT

Owner's rule (20/11): keep the hand on the pulse, and do not let strength come from collapse - but if a degenerate player is stronger, keep it anyway,
because it becomes a **gatekeeper** for testing generalists later.

Instrument: `ml/health.py` (13 unit tests). Five families of numbers, computed from the corpus each iteration generates: profile (builds, acceptance,
standard projects), phase diversity (per-game entropy), card diversity (colour entropy, distinct cards, HHI), **adaptation to the corporation**
(how far each corporation's phase mix moves from the global mix - 0 means the deal is ignored), and the score composition spread.

**It is a classifier, not a veto:**

| outcome | classification | what happens |
|---|---|---|
| wins and no metric collapsed | **generalist improvement** | becomes the new best and the reference for the next panel |
| wins but a metric collapsed beyond tolerance | **specialist / gatekeeper** | kept and labelled; it becomes a fixed strong opponent for testing generalists; it does NOT become the reference, and it does not close the search for a general player |
| does not win, panel fine | an ordinary failed iteration | archived |
| does not win, panel collapsed | a degenerate dead end | archived with the numbers |

The thresholds are relative to the reference (builds ±20%, acceptance ±10%, standard projects ±30%, phase entropy ±20%, colour entropy ±15%, distinct
cards ±20%, adaptation ±30%). They exist to detect *collapse*, not to define a good player: there is no healthy profile in this project, and a
measured count never becomes a norm.

**First panel (p1's corpus against the champion's):** acceptance 0.711 vs 0.814 (**collapse, -13%**), phase entropy 0.468 vs 0.531 (-12%, inside
tolerance), colour entropy 0.864 vs 0.893, distinct cards 2.84 vs 3.25 (-13%, inside), standard projects 1.03 vs 0.91, and **adaptation to the
corporation 0.041 in both** - the player barely changes its plan with the deal, which is the owner's "dynamic specialist" question and the next
thing the panel makes measurable.

## Invariants
* No analytic valuation of a position (microbe chains cannot be priced; the same resource has different prices for different plans).
* No imitation of SMART, NETWORK or human games; they are benchmarks only.
* No ranking of an alternative by a player incompetent at it.
* No volume for volume's sake (10 000 games of one plan added nothing).
* Targets and weights live on the **round grid** (a plan's number of decisions is not a clock).
* Everything written is tested; every claim carries a measured number or a gate.

## Next steps, with cost

**Closed by measurement, do not re-open without a new number:**

* *more search* and *a better one-step critic*: the corrected audit (benchmark as the rollout opponent, split sample) shows **+0.56 +- 0.75** at the phase
  against SMART, **-0.24 +- 0.76** against NETWORK, and **+0.01 +- 0.62** at the build (LEDGER 50).
* *forcing card content*: red, green and microbe arms all lose on both benchmarks (LEDGER 44-46).
* *practice beyond one step*: iteration 2 on the whole corpus is flat (74.53 vs 75.16), and the 10 000-game volume conclusion is confounded by the
  trainer's `--max-chunks-per-type` default; iteration 2 used the whole corpus and still converged (LEDGER 43, 47).
* *the late game as a defect*: the second-half drift is symmetric (wins +16.8, losses -21.1). What is asymmetric is the **early lead**, which predicts
  LOSING to NETWORK: -14.9 points at 1 000 games (LEDGER 51).
* *a better NETWORK_V2 in `advanced_ai`*: the committed model is the best of the five and scores 37.75% against NETWORK (behind our 41.7%); the documented
  25-round player is the older single-tower generation (LEDGER 56).
* *the corporation choice*: the audit (now wired into `chooseCorporation`) gives **-0.16 +- 1.45** out of sample - the 27-63% spread is the deal and the hand,
  not a choice error (LEDGER 57).
* *the conditional build-phase arm*: already run (`PlanCodes` 8, 64% build phases). The specialist went 44.75 -> 54.4 -> 44.6 on its own critics, and the
  fine-tune on that corpus is 74.88% against the clean fine-tune's 75.16% - the plan contributes nothing (LEDGER 42, RESULTS 21/11).

**Open, in order of cost:**

1. **Value diversity screen** (running, ~40 min): play the champion with an ensemble of 2 own critics + 1 critic trained on ANOTHER style (build-phase, anneal05,
   microbe). The value is plan-conditional; the question is whether its errors are uncorrelated enough for the ensemble to price the tempo line better. 500 games
   against NETWORK per variant, baseline on the same sample. A screen, not a claim (effects under 1.5 points need 10 000 games).
2. **A population corpus** (~2.5 h): generate self-play with a DIFFERENT plan code per seat (`PlanCodes` is already in the observation, so the value can learn
   Q(s, code)), then train policy and critics and evaluate **without** codes on both benchmarks. This is the legitimate way to add style diversity without using
   SMART/NETWORK as teachers, and it attacks the measured cause: the corpus is a mirror, so the value never learns the price of adapting.
3. **A rush arm** (~2.5 h): the rules allow a rush - the game ends when the planet is maxed and only the raiser gets TR - and the measured lengths say why it
   matters: the agent's own games end at **26.7** rounds, NETWORK's at **30.3**, and the matchup at **29.2** (LEDGER 53). A rush needs ~1.2 parameter
   steps/round from one player (all 31 steps) against the agent's current 0.58; **no game in any corpus ends before round 23**, so the strategy is absent
   and must be generated before it can be judged. One-step search will reject it by construction (its continuation is our own non-rushing policy).
4. **The specialist / two-line corpus with a plan-neutral gate V0** (the expensive path, owner-postponed): the only version where the line is not forced.

**Measurement rules that came out of this week:** the result comes from the engine's `ScoreBreakdown`, never from the trajectory; a per-seat quantity is
oriented by the recorded seat (the agent is seat 0 in 46/100 games); the same-policy continuation cannot judge a plan, so any plan claim must say which
continuation judged it.


**External review:** the plan, the ledger and the method are under adversarial review by an outside model - see `docs/reviews/README.md`,
`LETTER_1.md`, `CRITIQUE_1.md` and `VERIFICATION_1.md`. A reviewer's objection is handled like any other claim: with a measurement. The first
round has already changed the plan (the critic main effect, the off-policy nudges, the corpus-size confound, V0's failure), and its strongest
objection - "you diagnosed API as a plan pathology" - is now confirmed by the clean-fine-tune control.

## What is deliberately not in this plan

More sampling depth, more determinisations, the flat/line tree as a play-time default, other value targets, wider nets at this data volume,
analytic valuations, imitation, and any ranking produced by the player whose competence is the question.

## The target question: two targets, not one (20/11)

Everything measured today says a single value cannot serve both jobs it is given:

* as a **tactical critic** it must know the plan it is finishing (measured: the same policy is +10 points under its own critics and -10 under
  another plan's);
* as a **judge between plans** it must be neutral about which plan is being executed, or it will always prefer its own.

Our single `V` (final margin, trained on our own games) is plan-conditional, so it does the first job only. The fix is not a third target for the
same network; it is **two targets for two roles**:

1. **The specialist's value: Q(s, plan).** Target = the final margin of games where that plan was committed. This is what the specialist loop
   already trains, and it is the right target *for executing the plan*.
2. **The gate's value: V0(s).** Target = the mean final margin when, from `s`, **both seats play a fixed, plan-neutral policy** (uniform random) to
   the end. Unbiased by construction: the reference policy is not the learning policy, so the label carries no plan. It ignores competence on
   purpose - the gate compares what the position holds, and the specialists supply the skill.

**Why this is the plan's answer to "find the right target", and not another guess.** It is the only formulation in which the two measured failures
disappear at once: the label no longer depends on our plan (so it is valid across plans), and it is unbiased (the continuation is fixed). It is also
exactly what the owner's NETWORK_V2 did: a value trained on random play, then a phase played out to the end and evaluated with it - which produced
dynamic switching between styles.

**The instrument that decides it (`menu oracle`).** For a sample of real states, for every candidate of the menu, play the game to the end with the
random continuation in K determinised worlds and record the mean margin. This is plan-neutral ground truth for ranking candidates. Then the question
"which target is right" becomes measurable: train `V` on each candidate target from the SAME corpus, and score each by its agreement with the
oracle on held-out menus (top-1 and rank correlation). The current target (final margin) is the baseline; the neutral target and the round-grid
lambda-return are the challengers.

**Cost.** The oracle labels one state per round per seat: 2 000 games x 11 rounds x K = 22 000K full games; with K = 2 and 14 threads that is
~10 minutes. Training one critic per target is ~5 minutes; the agreement script is seconds.

**Falsifiable prediction:** a gate built on V0 beats a gate built on any specialist's value or on the champion's value at equal data. If it does
not, the "two targets" decomposition is wrong and the gate has to be learned directly on outcomes (a contextual bandit over plans).

## Throughput: only changes that cannot change a decision (owner, 20/11)

Measured baseline (practice2 run, 14 threads): **1.07 games/s**, 26 485 observation builds per game, and the perf counters split the CPU as
**observation 36 007 s against critics 7 476 s** - 83% versus 17%. The network is not the bottleneck; the observation is.

Done, and both are semantics-preserving:

* **streams removed from the hot path** (`ObservationBuilder`): the opponent lookup, the hand identity bits (83 x hand with a `getCard` per pair) and
  `onTable` now resolve the card instances once and then loop;
* **flat `Card[] byId` table in `CardService`**: `getCard` used to walk every expansion map plus four more maps per call (up to eight hash lookups,
  millions of calls per game); it is now one array index, with the old method kept as `slowGetCard` and an equivalence test over ids 0..11 000.

**Rejected by the owner, and not to be re-proposed:** dropping the public (opponent) observation, and pruning candidate menus by the policy prior.
Both change what the search sees, i.e. they buy speed with quality.

Still allowed if needed, because neither can change a decision: JVM/GC flags (young generation, G1 tuning), thread count, and hoisting repeated work.
Anything that alters the candidate set, the observation or the value is out of scope for throughput.

## Night of 20/21: the R/E arm protocol (autonomous run, owner asleep)

Run with `ml/run_arm.ps1 -Name red -Colour red -Rate R` and the same for `green`; everything is identical except the colour, including the base
bundle (the clean fine-tune at 75.16%), the critics, the corpus size (5 000), the training recipe and the two benchmarks.

* **Manipulation strength is a measured parameter, not a setting of taste.** At rate 1.0 the colour nudge is a compulsion: the smoke corpus came out
  97.6% red with 0.8 builds a game, i.e. the player stops building anything else and starves. The arms therefore run at a rated preference (0.3 or
  0.5, chosen by a 100-game smoke that keeps the red share in a plausible band ~25-35% and the build count off the floor).
* **Success is not "R wins"**: the owner's objection is that more red cards may simply follow from a stronger economy. So E (green) is not optional -
  the interesting outcomes are R > E (red is causal), E > R (the economy is the cause, as the owner suspected), or R ~ E ~ champion (the NETWORK gap
  is not in card colour).
* **Every arm goes through the health panel** (generalist vs specialist/gatekeeper) and is measured against both benchmarks.

### Microbes are a RESOURCE plan, not a tag (owner's correction, 20/11)

The first attempt used the MICROBE tag, and the owner rejected the definition: the tag says almost nothing, because the cards that matter are defined by
the microbe RESOURCE they hold, produce, consume or hand over. The set is now explicit (`MicrobeCards`), built from the owner's list plus the code:

* holders and producers: AnaerobicMicroorganisms, ConservedBiome, Decomposers, DecomposingFungus, ExtremeColdFungus, FilterFeeders,
  GhgProductionBacteria, NitriteReductingBacteria, RegolithEaters, SelfReplicatingBacteria, SymbioticFungus, Tardigrades, ViralEnhancers;
* consumers: Worms, BacterialAggregates;
* red one-shots with `CardAction.ADD_MICROBE`: ControlledBloom, Cyanobacteria, ImportedNitrogen, ImportedNutrients;
* the buffed variants of the same cards.

Instrument: `-Dares.agent.preferSet=microbe` (with `-Dares.agent.tagNudgeRate`), same rated-preference protocol as the colour arms.
Metric: `ml/tag_metric.py --microbes`, which sums the nine microbe counters of `TableResourcesFeature` at each seat's last round - the microbe resource
actually held on cards, not the number of tags played.

Why this matters beyond microbes: it is the first axis defined by a card's *mechanism* rather than by its label, which is what the plan's content axis
was supposed to be.

## Current step (21/11): the decision audit, and the 10k cycles postponed by the owner

The owner's decision: 10 000-game specialist cycles are postponed - they are long, and their outcome is vague. So the next step is the cheapest direct
measurement we can still make: **the decision audit**, which answers "is our value ranking the plan decision the way the game's own outcome does" on real
decisions of the champion.

* `judgeTypes` (default PICK_PHASE) lets the audit cover any decision type, and `ml/judge_report.py` (9 tests) turns the log into two numbers per type: the
  agreement between the value's ranking and the end-of-game judge's, and the points the judge's preferred candidate gains over the value's choice.
* First run: the champion, PICK_PHASE, 8 worlds, 400 decisions, 200 games vs SMART.
* What each outcome means: high agreement and a small advantage -> the champion is already one-step-optimal at the phase pick, and the search has no
  headroom there (the review's C1 holds, and the plan must look elsewhere); low agreement and a positive advantage -> there are decisions where the value
  is wrong in a way the game's own outcome sees, and that is the first measured target for a better value or a better label.

## The dynamic player (24/11): two specialists and an opening gate

The owner's goal is not "a better NETWORK" but one player that can play **both** plans and chooses by the opening: several good blue cards -> phase 3,
otherwise phases 1/2. The traps we already measured (ledger 108-115) say the choice cannot be a per-round phase head: it learns the opponent's plan from
the opponent's state, and transplanting a plan onto a value trained for another plan keeps the costume but loses the competence (3.15%).

What works, as measured: the **seed + practice loop** (rows 126-128). A random-cohort value (batch 64, lr 1e-3, early validation) beats RANDOM 86-91% and
SMART 24-31%; five thousand self-play games of its own value plus a warm-start fine-tune lift it by +2.8 to +10.6 against SMART, and in a head-to-head
round robin the practiced values dominate their raw seeds (mean score 0.59 against 0.42-0.52). The seeds differ in the card/scorecard channels, not the
phase share, and the practice amplifies those differences.

The dynamic player therefore needs three pieces, in this order:

1. **A phase-3 specialist** — the missing competence. The value must be trained on games where phase 3 is actually played (`-Dares.nn.forcePhase=3`,
   which takes phase 3 whenever the rules allow it and falls back to the value otherwise), because at the ordinary 10-12% share the corpus holds too few
   blue decisions. Health panel: phasedist (phase-3 share must rise), cardaudit (win% on the blue carriers must rise towards SMART's), and only then the
   win rates.
2. **A phase-1/2 specialist** — already the practiced seed line (it plays phases 1/2 in ~70% of the picks); the practice loop keeps improving it.
3. **A gate on the opening hand**, not on the round. The gate's own data is the two specialists' games: for each opening hand and the plan that was
   played, the outcome. A small model (hand features -> which plan's expected score is higher) picks the plan for the whole game; the specialist's value
   then plays it. The gate must be trained and measured after the specialists exist, because the population corpus (rows 108/112) had a plan code only
   nudged onto one policy, and its opening x plan interaction was a couple of points, i.e. no usable signal.

The order matters: competence first, gate second. A gate over two incompetent plans measures only which costume is cheaper.

## The unified plan (24/11): fast policy, advantage loop, search only as a teacher

This replaces the scattered "next steps" with one dependency order. The measured facts it rests on: the seed value line saturates at
59% vs SMART (rows 133); search allocation over a fixed value does not help and a line tree costs 0.03 games/s (rows 8/9); strong
opponents are poison while we win ~7% of their games (rows 86/132); forcing phase 3 costs 7.2 points (row 134); NETWORK's style
cannot be copied head by head (rows 116-118).

**The target is one architecture, not three experiments.** A policy network plays every decision fast (no projections, no search);
a value is its critic; the improvement signal is the advantage computed from game outcomes with the value as baseline; search runs
only on a few critical decisions and only to produce better policy targets ("search as a teacher, not at inference"). Opponents
come from a league of our own checkpoints. This is OpenAI Five's shape (policy + value, no search at play, league self-play), with
the AZ piece added where it is affordable: distillation from a shallow search at PICK_PHASE and large builds.

**Phase 0 - baseline and instrument (hours).** Measure the real policy-only throughput on the AGENT line (200-500 games, 4-12
threads): games/s, rows per game, GB/day at a row-sampling rate. Gate: a number, not an estimate. Existing runs disagree (0.85
games/s for the 1 000-game AGENT vs SMART compare with projections, 15-24 games/s for policy self-play), so the fast path must be
measured with projections off and search off.

**Phase 1 - the fast path (1-2 days).** Policy plays all decisions without search/projections; batched inference; target >= 50
games/s (>= 4M games/day). Log per-type action coverage and top1 margins from the first run.

**Phase 2 - the advantage loop (the core, ~1 week).** On-policy games from the current policy against a league sampler (past
checkpoints + the seed line); GAE/advantage with the value baseline; PPO-clipped updates of policy and value from a rolling buffer
(stream, not dumped files: 1M games is ~0.5-1.2 TB of rows); entropy/epsilon exploration; the AGENTS.md coverage gates as
acceptance criteria. Gate: beat the 59% seed line vs SMART by a margin outside the 500-game CI, with a healthy card/phase profile.

**Phase 3 - search as a teacher (1 week, after Phase 2 works).** One-ply first, then two-ply with the opponent's best reply, only
at PICK_PHASE and large builds; the policy target is the visit distribution (or the margin softmax) of that search. This is the
part of AlphaZero that pays here: the search improves the policy target, while inference stays fast.

**Phase 4 - privileged critic / opponent predictor (parallel, optional).** The critic may see both hands during training
(centralized training, decentralized execution); the actor stays legal, so `ObservationCompletenessTest` holds. A separate
opponent-hand predictor head, trained with full information, feeds its prediction to the actor at play - this is how the "average
opponent" knowledge survives when the cards are hidden. A/B: same loop with and without the privileged critic.

**Phase 5 - the dynamic player (the owner's goal).** Two plan specialists (phases 1/2 and phase 3 **gated by activatable cards**,
not forced - row 134 closes forcing), then an opening-hand gate that picks the plan for the whole game. The gate is trained on the
specialists' games and measured head-to-head; a gate over incompetent plans measures nothing (row 108/112).

**Closed lines, do not reopen without a new measurement.** Full playouts per decision; more search allocation over a fixed value;
partial or full NETWORK clones (4-5%); NETWORK-only corpora while we lose ~93% of those games; forcing phase 3; SMART circles as a
strength lever (row 89: 72% SMART, 30.5% NETWORK).

### The learning-curve protocol (owner's correction, 24/11)

A 20 000-game corpus is **one gradient step of policy iteration**, not a verdict on the method. Dota-class systems ran millions of
games per day as tens of updates per day; the strength is the **slope of the curve over many updates**, not the delta of one
batch. (The value line improved on 5-10k corpora because it is offline supervised learning on a new distribution - a different
animal from a policy-gradient step.)

What each stage asks, and when:

| stage | games | question | instrument |
|---|---|---|---|
| 1. correctness | 1 update (20k) | did the step do what the math says, or did it break the player? | KL(new vs old) small, entropy not collapsing, top1 stable, win rate vs the frozen parent not below ~47% (breakage guard), value AUC stable |
| 2. signal | 5 updates (100k) | is the curve rising? | 2 000-game evaluation every 5 updates against the frozen parent and SMART (+-2.2); plot the trend, not the points |
| 3. scaling | 20-50 updates (0.4-1M) | does the slope persist or plateau? | same schedule; hyperparameters are changed only on the curve, never to rescue one batch |

So update #1 is judged only on "does it break?", update #5 on "is the slope positive?", and a plateau after ~1M games is a real
finding about the method, not a failed batch. With 1 000-game evaluations (+-3.1) a single-update verdict is mostly noise; that is
why the per-20k number is a guard, not a conclusion.

If the curve stays flat: diagnose in this order - (a) advantage signal (correlation of A = outcome - V with the chosen action's
later value), (b) baseline calibration on the current policy's states, (c) exploration share q and entropy, (d) lr/KL. Each is a
one-variable run on the same corpus, not a new campaign.

### Strength and breadth are two axes, not one (owner, 25/11)

The health panel catches **degeneracy** (never building, one phase, standard projects instead of cards); it must not become a
"balance" quota. A single plan may genuinely be the strongest, and if the measured curve says so, that is a finding: keep that
model as a checkpoint and as a benchmark, do not delete it for the sake of variety.

The owner's goal is the other axis: a player that can execute phases 1/2 **and** 3 and picks by the opening. So every strong
model is reported on two numbers - strength (head-to-head, SMART, NETWORK at milestones) and breadth (phase mix, cards built, how
it does when the plan is forced on/off) - and the flexible player is compared against **the best specialist**, not against an
average. A flexible player that is 5 points weaker than the best specialist may still be the right product; a "balanced" player
that is 20 points weaker is not. Keep the specialist checkpoints (history) either way, and do not force diversity into the policy
gradient: breadth comes from the plan portfolio and the gate, not from a penalty on the strongest line.

### Every decision is a target (owner, 25/11)

The owner's point: a player that picks the right option in a phase-3 chain, or the right payment/input parameters, can take
**about one extra point per phase** - roughly +7 points a game across the seven phases. So the loop must eventually cover **all
decision types**, not just the two bootstrap heads, and the search/distillation must eventually reach every decision, not only the
strategic ones.

The scaling order is set by the per-type pulse, not by taste:
1. **frequency x leverage**: how often the type appears, and how much its top1-vs-top2 value margin (or advantage SNR) says the
   choice is close. A type where the value's top two candidates are always far apart needs no search; a type where they are
   within noise is where a point per decision hides.
2. **stability**: extend a type only when its KL at the per-type lr is in the healthy band (the phase head needed 1e-6 where
   BUILD_CARD needed 1e-5), otherwise the step destroys the head before it can learn.
3. **search as a teacher**: one-ply first, then two-ply, on the types whose margins are thin; the improved choice is distilled into
   the policy so inference stays fast. The bootstrap covers PICK_PHASE and BUILD_CARD; the next candidates by leverage are
   BUILD_PAYMENT, BUILD_INPUT, DRAFT_CARDS, BLUE_INPUT and STANDARD_ACTION.

The loop's acceptance stays the same at every width: a positive slope against the frozen parent, a healthy profile (cards, phases,
coverage), and the per-type pulse reported for every update.

### PPO + GAE is untested and must be built (owner's correction, 25/11)

**What was actually measured, precisely.** The policy-gradient arm was **REINFORCE with a value baseline**: A = outcome - V(s),
behaviour-corrected by the exploration mixture, one epoch, no GAE, no ratio clipping. That arm was neutral at q=0.1 and cost ~4
points at q=0.35 (rows 137-139). It is **not** PPO and **not** GAE, and it must not be quoted as "policy gradients do not work".
This distinction matters because GAE changes the effective sample from games to decisions (x1 850), which is exactly the
variance problem the REINFORCE arm suffered from.

**The build, in order.**
1. **Trajectories from the corpus.** The records carry `game`, `seat`, `step`; group rows by (game, seat) and order by step. The
   decisions of different types interleave, so merge the types before the GAE pass.
2. **Value at every step.** Score V(s_t) for every row with the critic. The critic must be trained on the CURRENT policy's
   trajectories (on-policy), not a foreign corpus; otherwise the bootstrap is biased (the constant-baseline arm reproduced the
   foreign-critic scores exactly, so the critic is the next thing to fix, not the reward).
3. **GAE.** δ_t = r_t + γ V(s_{t+1}) - V(s_t) with r = 0 everywhere except the terminal step (outcome, or margin/20 as the shaped
   variant); A_t = Σ (γλ)^k δ_{t+k}. Normalise A per batch; report its SNR.
4. **PPO.** ratio = π_new(a|s) / π_old(a|s); loss = -E[min(ratio·A, clip(ratio, 1-ε, 1+ε)·A)] + entropy; 2-4 epochs over the
   same batch, clip 0.2, KL early stop. The first step without clipping measured KL 0.757 and -5 points (row 137) - that is the
   failure PPO exists to prevent.
5. **Exploration for the loop.** Sample from the policy with a temperature or top-k, not uniform over the whole menu (uniform
   q=0.35 cost 4 points, row 138; q=0.1 was neutral). Never explore a decision whose top1-top2 margin is large.
6. **A/B.** Same 20 000-game budget as the REINFORCE arm, same evaluation (2 000 games against the frozen base), pulse per type.
   Success = a positive step with KL in [0.01, 0.05] and entropy not collapsing; failure = another neutral step, which then
   makes the game-count question real.

Until the A/B runs, the search-distillation loop is the working lever and stays the default.

### Disk hygiene is a scheduled check, not a memory test (owner, 25/11)

The owner's correction: the last cleanup freed 60 GB on C: but missed `C:\ares` (another ~120 GB) until he pointed at it. The
mechanism that prevents the repeat is `tools/disk_audit.ps1`:
1. it scans the **top level of C: and D:** (so a forgotten root like `C:\ares` appears without anyone remembering it), then drills
   into every directory above 2 GB and lists its children, the top files above 1 GB, the free space, and the new/grown entries
   against the previous snapshot (`D:/ares/tmp/disk_audit.json`);
2. it prints delete candidates: only disposable data (`data`, `stage`, `tmp/bench_*`, `tmp/sl_*`, `tmp/profile_*`, `tmp/plan_*`,
   `logs`) older than `MaxAgeDays` (3), and **never** `models`/`runs`/`pack` or anything modified in the last 6 hours;
3. `-Clean` deletes those candidates, skipping any directory with a file written in the last 6 hours (the running loop is safe).

Cadence: run the audit at **every timer wake** and before every long run; delete the loop's corpora right after training (they live
on C: for speed, ~30-40 GB peak). This is now part of the standing plan, not a reaction to a full disk.

**Corpora are evidence (owner, 25/11).** The loop used to delete each corpus right after training, which destroyed the full 20k
corpora of cycles 1-3 and forced a regeneration when the lr sweep needed the SAME corpus - the one-variable rule broke and the
partial leftover confounded the attribution. Rule: the corpus of the current step stays until that step is validated (or packed
with `ml/pack_dataset.py` and the raw chunks dropped); only superseded corpora are deleted, two steps behind.

### Full decision coverage (owner, 25/11)

The teacher matrix (row 145) over 13 types: the search changes **90% of discards, 70% of last-round sells, 61% of mulligans, 52%
of build inputs, 56% of blue inputs, 53% of drafts, 38% of card builds, 35% of corporations, 25% of payments, 21% of standard
actions**. No type is "small" until its own A/B says so; the phase is the only exclusion with a measured reason (-8 and -22).

The order of work:
1. **All-type corpus** (10 000 games, search on the 13 types; ~2.4 games/s, the price of coverage), distill every head, and compare
   with the four-type policy at 2 000 games. This tests whether the extra types add on top of cards/drafts/blue/standard.
2. **Attribution**: if the all-type policy wins, ablate groups (rare types together, payments/inputs together) to find where the
   gain came from; if it loses, find which head carried the loss by distilling subsets on the same corpus (the method that diagnosed
   the phase failure).
3. **Every later loop** reports the per-type matrix and covers all types that measured positive, not a hand-picked four.
Cost note: coverage is 4x slower per game (2.4 vs 9.4 games/s), so the corpus size for the all-type arm is 10k first; a 20k scale-up
follows only if the direction is positive.

## The release gate: a bundle is not a product until it passes compatibility (owner, 25/11)

The flow failure of 25/11: a bundle trained under the **generation** configuration (search on BUILD_CARD/DRAFT, value v_pop4k, no
pairs/playout) was measured under the same narrow configuration, called "43.18% vs NETWORK", offered to the owner as playable, and
labelled a success - while the champion is deployed under a different triple (13 search types, the v_1118 margin ensemble, pairs,
phasePlayout, playout). The two numbers were not comparable, and the narrow config left the phase to the policy argmax, which is
why the player picked an empty phase 3.

**The compatibility matrix.** The deployed behaviour is a function of three things: the **policy** bundle, the **value** bundle(s),
and the **search config** (types, pairs, playout, junkGate, phasePlayout). A bundle is validated for one triple only. Changing any
component invalidates the validation; a policy trained as the teacher's student under triple A is a *prior* under triple B, and
nothing guarantees it covers the states/candidates B's search visits.

**Pre-flight checklist (before any bundle is offered as playable).**
1. Paths exist and load: policy heads, value model(s), phase/mulligan models; the observation hash matches the encoder.
2. **Training triple == deployment triple** (policy was distilled/PPO-trained under the same search types and values), or a
   compatibility test exists under the deployment triple (below).
3. Behavioral sanity: 200 games vs RANDOM, within 5 points of the reference bundle's sanity.
4. Deployment-config benchmark: 2 000 games vs the reference player (head-to-head) and vs NETWORK, with the CI; the number is
   labelled with the triple.
5. Profile: phase mix and cards per game; no empty phase 3, no one-phase collapse; the mix is reported, not ignored.
6. Only then the bundle is called playable; the owner gets the path, the exact properties, and the numbers with CIs.

**A-to-Z for a candidate:** (a) define the deployment triple from the reference player; (b) train the policy under that triple
(or prove compatibility); (c) sanity vs RANDOM; (d) head-to-head vs the reference under the triple; (e) NETWORK benchmark under the
triple; (f) profile; (g) only then ship. Any failure returns to (b) with a diagnosis, not to the owner.

## The repeat-error register (permanent checks)

| error we kept repeating | symptom | permanent check |
|---|---|---|
| wrong reference | "success" vs the agent baseline while the champion is stronger | every comparison names the reference and its own CI; the champion is the bar |
| config mismatch | policy-only number vs search-everywhere champion; empty phase 3 | release gate steps 2 and 4: the training triple must equal the deployment triple |
| closing a mechanism by my implementation | "PG neutral", "phase search useless", "coverage does not pay" | METHOD-14 triage before any negative row |
| no bundle sanity | 68% vs RANDOM bundle ran for three cycles | 200-game sanity before the head-to-head (METHOD 15) |
| success on a small sample | 52.5% on 20 games quoted as a result | no number without its CI and sample size; 2 000 games minimum for a product claim |
| deleting evidence | 20k corpora deleted, lr sweep forced a regeneration | corpora stay until the step is validated (PLAN, disk hygiene) |
| hand rules replacing learning | the phase-3 K-card gate | the owner's rule: no patch for a learnable decision; fix the mechanism (value projection) |

The register is the point: each row is a mistake that already cost days; the check is what makes the next occurrence visible before
the owner has to see it.

## Backlog: squeezing the current structure if the Five-like loop stalls (owner, 25/11)

Prioritised by measured leverage, not by taste. Each item is a one-variable experiment under the PRODUCT triple, evaluated at
2 000 games vs NETWORK (and head-to-head vs the current candidate), with the release gate.

1. **A better critic (highest measured leverage).** The same policy scores 27.65% with v_pop4k and 38.58% with the margin
   ensemble; the margin ensemble then lifted the champion from 43.0 to 47.9 and the junk1 policy to 50.9. Train a critic on the
   CHAMPION's states (not the population corpus), margin target, several seeds; compare the ensemble's ranking on 2 000 games.
   Cost: ~2 h per critic plus one benchmark. This is the cheapest path to more points and the one the Five-like loop needs anyway.
2. **Search-dial sweep (cheap, one dial at a time).** `stopMargin`, `junkMargin` (50 vs 0/100), `junkGate` types (add DISCARD or
   SELL), `pairs` on/off, `phasePlayout` on/off, `horizonTypes` for PICK_PHASE, `mustBuild`. Each is a config flag already in the
   engine; 2 000 games each. The champion's values were tuned by hand, not swept.
3. **Finish the teacher coverage.** The matrix shows the untrained-in-the-teacher heads disagree with the search a lot:
   BUILD_INPUT 52%, PERFORM_BLUE_ACTION 41%, PICK_CORPORATION 35%, BUILD_PAYMENT 25%. They are in the deployment search but their
   policy heads were never distilled under the product triple; a corpus with the stability-calibrated lr (1e-5 at 20k) and the
   per-head sanity is the next coverage step.
4. **Soft targets instead of argmax.** The distillation copies the search's chosen index. `SearchScores` already hands the
   per-candidate scores to the logger; teaching the policy the search's DISTRIBUTION (or the margin-weighted top-k) instead of one
   hard label should reduce the cementing of noisy teacher choices, especially in the hand-dependent menus.
5. **Phase projection, measured.** The product profile is 8.6/31.2/40.2/5.9/14.2; phase 3 is 40% against the champion's 16%. Count
   the activatable cards at each phase-3 pick (the blue-action menu is available at build time), and test `horizonTypes=PICK_PHASE`
   / `phasePlayout` variants. The empty phase 3 was a config artefact; whether 40% is too much is a measurement, not a rule.
6. **Hand-dependent decisions, with the right target.** junkGate works for discard/sell (55.4% vs core); the mulligan is a redraw
   (owner), and the one-step critic has AUC 0.51 there. Try a hand-aware critic (the `.mulligan` property exists) trained with a
   playout target, and the junkGate/junkMargin dial on the mulligan count.
7. **Two-ply / opponent reply (higher ceiling, higher cost).** The search scores our afterstate; a bounded two-ply (our top-k x the
   opponent's best reply by their value) is the part of AlphaZero the current one-ply lacks. Implement it behind a flag, measure the
   cost per game, then 2 000 games. Only worth it if the critic is already good (item 1).
8. **A league for the teacher corpus (medium).** Generate against the champion and our own checkpoints (the owner allows strong
   opponents as data); the label-skew warning applies when we win ~7%, so mix with peers rather than replacing them.
9. **Ensemble and calibration (cheap).** More margin seeds, and the search's units (logit x 1000 vs margin/20) checked against the
   calibration; a mis-scaled critic biases every comparison even when its ranking is right.
10. **Encoder speed (infrastructure).** 0.6 s of CPU per game caps the iteration rate; a 2-3x encoder improvement buys more
    experiments per day, which compounds more than any single dial.
11. **The plan gate (the owner's dynamic-player goal, separate axis).** A portfolio of a phase-1/2 specialist and a phase-3
    specialist with an opening-hand gate. This is not a strength squeeze; it is the breadth goal, and it needs both specialists
    competent first.

The order is the default: 1 and 2 first (cheap, measured), then 3-6, then 7-9, with 10 as the infrastructure side quest and 11 as
the separate product axis.

### 29/11 early - the LINE is the strongest player

- Depth-2 line (turn tree, breadth 4, 16 iterations) + policy1: **64.4 %** vs the 1-ply at 1 000 (35.6 %, z -9.11), score 89.5 vs 57.1, turns 28.4; 200 games 64.0 %. The 4 000-game confirmation is running.
- The flat tree+policy1 (58.4 % at 4 000) is the fast deployment; the line is the strength ceiling.
- The line-policy distillation is NEGATIVE at partial scale (flat tree+policy_line 46.4 %, fast student 47.6 %, L272); a line corpus OOMs at 8 threads and needs a restart pipeline.
- Next: the 4 000 confirmation, the degeneracy profile (cards/phase/standard at score 89.5), a bigger line budget (breadth 6 / 32 iterations), and the deployment cost (9.6 ms/decision, ~78 s CPU/game).

### 29/11 - the head-to-head, the conclusions and the next plan

**The result.** The previous product champion (its value/policy/phase/mulligan on the AGENT seat) beats the line champion **57.83 % against 42.17 %** at 300 games (z 2.71; score 88.4 against 78.3; 30.4 turns). Confounds: the match ran under the new global config (no pairs, 11 types, sell/mulligan off) and the previous phase/mulligan critics were global; the previous is not at its measured config, but the direction is clear.

**Conclusions.**
1. The line is a real search improvement inside the loop: 62.05 % against the 1-ply at 4 000 (+24), profile healthy (20.6 builds, phases 22/19/25/28/6). The search is the lever the loop lacked.
2. The loop self-play value (V3') is behind the product league/masked value: the same line that beats the 1-ply 62/38 loses to the product 42/58. The search does not compensate for the value/policy gap.
3. The product bricks (policy, phase/mulligan critics, masked league trio) are the missing strength; the self-play line reached its ceiling against the product.
4. The ruler changes: the 1-ply is a screen; the product bundle is the anchor. A gain against the 1-ply is not a gain against the product.

**Next plan (ordered).**
- E1 (the key combination): the product value/policy/phase/mulligan + the line tree on BUILD_CARD+PICK_PHASE (the line replaces the 1-ply on those menus). Match against the product, 1 000-2 000 games, under the product config (pairs=true, 13 types, its sell/mulligan) and under the loop config, to separate the config from the line. Acceptance: the line+product beats the product with disjoint intervals; otherwise the line is not additive to the product.
- E2: if E1 wins, adopt line+product as P_n+1; measure against NETWORK once (the absolute) and the profile.
- E3: if E1 is flat/loses, the next lever is the value at the leaves: a critic trained on the line+product games (outcome or margin, balanced, audited), used at the line leaves; measure against the product.
- E4: the Q-ranking of the line candidates for a value that ranks, not just the chosen action.
- E5: the profile/degeneracy (builds, phases, score per turn, standard projects) and the deployment (two players, fine).

**Rules.** The product bundle (2026-11-27_five_it1) is the anchor; the 1-ply is a screen; the line bundle (2026-11-29_line) is the loop best. Head-to-head at 1 000-4 000 with disjoint intervals; the degeneracy profile; the corpus audit; no NETWORK as the source or the daily ruler.

### 29/11 - the corrected plan after the review

The 57.8/42.2 is a **CONFIG comparison**, not a player verdict: the match ran under the line globals, which removed the
product bricks (`rank=true`, `pairs=true`, the 13 types). Champion-vs-champion is structurally unanswerable because
every knob is global; the measurable is the **SAME-PIPELINE DELTA**. The agreement falsifier is measured: the line
differs from the product 1-ply on **17 % of the real BUILD_CARD decisions** (83/100, 2 games) - not a no-op.

**The C0->C3 ladder** (one pipeline, one variable at a time, 1 000 games each; a per-seat `rank` flag so the base seat
is fixed):
- C0: the product as shipped (`rank=true`, `pairs=true`, 13 types, the phase/mulligan critics).
- C1: C0 + the value build gate (`rank=false` on the tested seat).
- C2: C1 + the flat PUCT on BUILD_CARD (`tree=BUILD_CARD`, budget 16).
- C3: C2 + PICK_PHASE at depth 2 (`tree.turn=true`, `tree=BUILD_CARD,PICK_PHASE`).

The base seat is the same 1-ply product in every arm; only the tested seat changes. C1 is predicted to be the likely
winner; the line delta is predicted <= 2.

**The clean E1** (the product bricks + the line, the tree as the only difference): both seats use the product value,
policy, phase and mulligan; `tree.seat` puts the line on one seat; the phase/mulligan critics stay on for both (both
arms are the product, no leak); swap the seat (`tree.seat=AGENT_V2` 2 000, then `AGENT` 2 000); acceptance >=54 % after
1 000, then >=53 % at 4 000 total with the paired interval excluding 50; else "not additive".

**Code fixes before E1**: `policy_tree` has 8 heads vs the product 13 (retrain on 13 or restrict the types); the phase
critic hijacks the PICK_PHASE tree (`currentNets` fixed at the root type); `pairs` and the tree are mutually exclusive
on BUILD_CARD (`search()` returns before the rank/pairs block); `choosePayment` requires `models` and ignores `models2`;
`heuristicPhase` fires on AGENT_V2.

**The NETWORK exception**: the product trio is the 45/40/15 league (NETWORK 40); using it at the leaves uses NETWORK-era
data. Either use it only as the frozen anchor/pipeline and write the exception down, or train a new leaf critic without
NETWORK for the line.

**The metric**: the same-pipeline delta is the measurable; the product is the pipeline; the 1-ply is a screen; NETWORK
once at the end as the absolute. 4 000 games/arm, the paired delta, the degeneracy profile.

**Process rule (owner, 29/11):** every conclusion that changes the plan is reviewed by an independent critic BEFORE the next experiment; the findings and the accepted/rejected points are recorded (METHOD 27). A plan that was not reviewed is a proposal. **Closing a direction is also the critic's verdict, not the agent's** (METHOD 28): the agent brings a closure dossier - config, interval, controls, noise floor, one-variable statement, METHOD-14 checks, MDE - and the critic rules CLOSED / OPEN (implementation) / REPEAT. The ledger may not say "closed" before that verdict.

### 29/11 - E0.5, the decision-level falsifier (for review before running)

E0 passed: the product flags verbatim, `AGENT` vs `AGENT_V2`, **50.8 % [47.7, 53.9]** at 999 games (1 failed) - the
runner and the seat are unbiased.

The falsifier: reuse the `ChoiceAgreement` capture of the product's REAL `BUILD_CARD` decisions, keep only the states
where the line and the 1-ply choose **different** candidates (~17 % in the 100-state sample), and for each diverging
state fork the snapshot twice:

- arm F: the flat/1-ply candidate;
- arm L: the line candidate;

each followed by the SAME product 1-ply continuation in the SAME K=2 determinised worlds (common seeds, `Determinizer`),
so the only difference is the one decision. Score = the realised margin of the product's player at the end; the metric
is the mean (L - F) over the diverging states.

Acceptance: mean (L - F) > 0 with a 95 % CI excluding 0 at ~100 states x K=2; if <= 0, the 17 % divergence is noise at
the decision level and the line direction is dead (with the E1 seat swap as the second falsifier).

Controls: the same state with the flat candidate in both arms (must be 0); the line candidate in both arms (must be 0).

### 29/11 - the flat PUCT is the champion; the corrected next plan (for review before running)

Verified (L279): the flat PUCT and the "line attempt" choose the same candidate on **195/200 real BUILD_CARD states
(97.5 %)**; the line is dead code. The 62.05 % champion is the **flat PUCT on BUILD_CARD+PICK_PHASE**
(`tree=BUILD_CARD,PICK_PHASE`, `tree.budget` 32, the policy prior) over the V3' value + `policy_tree`; the
`tree.turn`/`depth`/`breadth`/`iterations` flags are no-ops. The bundle reproduces the player; its RECIPE is corrected.

The 57.8/42.2 product-vs-champion is a **CONFIG comparison** (the product's `rank`/`pairs`/13 types were removed); the
mirror E0 passed: 50.8 % [47.7, 53.9] at 999 games.

The next plan (one variable at a time, the product pipeline, the product's flags verbatim):

1. **Instrument fixes (mandatory before any arm):** the per-seat `rank` (`rankSeat`) with the `pairs`/junk gate
   decoupled from the rank; the policy heads (`policy_tree` 12 vs the product 14 - retrain on 14 or restrict the
   types); the phase critic in the PICK_PHASE PUCT (disable it for the tree seat or use the general value); the
   `choosePayment`/`models2`; the `heuristicPhase` on `AGENT_V2` (it overrides the PICK_PHASE result after the search).
2. **E1:** the product's flags verbatim (the E0 config), both seats the product, the flat PUCT on ONE seat
   (`tree.seat`), the phase/mulligan on both; 2 000 + the seat swap 2 000; acceptance >=54 % at 1 000 (screen), then
   >=53 % at 4 000 with the seat-blocked interval excluding 50; a null is "not additive".
3. **C3 rung only after E1:** the PICK_PHASE PUCT with the phase critic fixed, compared within the product pipeline.
4. **Skip C1** (L218: the value gate 49.1 vs the forced 57.5; the forced gate is the product's `rank=true`) and the
   underpowered decision-level E0.5 (sd 25; n=100 -> MDE ~7; the predicted delta <=2).
5. **NETWORK exception:** the product trio is the 45/40/15 league; use it only as the frozen pipeline/anchor, with a
   NETWORK-free leaf critic within one iteration of any adoption.

The ruler: the same-pipeline delta; the product's 46.5-49 % (its config) as the absolute anchor; NETWORK once at the end.

### 29/11 - the review's findings are tests, not notes

Every silent no-op the review found is now either impossible or red in CI (L280):

- `pairs=true` with `rank=false` -> startup error (pairs are scored inside the rank block);
- `junkGate` with `rank=false` -> startup error (the gate is decided inside the rank block);
- `pairs=true` with `tree=BUILD_CARD` -> startup error (the tree returns before the pairs block);
- tree overlapping `horizonTypes` / `playout` / `policyChoice` -> startup error (the tree never reads them);
- a critic in `valueModel2` alone now enables the search, and the payment/input/corporation guards use both sets;
- `PolicyHeadCoverageTest`: a bundle cannot declare a search type its policy has no head for unless the type's own
  switch disables it (`mulligan=false`, `sell=false`);
- `ChoiceAgreement` restores the `tree.*` properties (a leaked `tree.turn=true` turned later searches into the line).

`TreeFlagLivenessTest` remains red by design: the depth-2 line is dead and must be repaired or rejected fail-fast;
until then nothing may be credited to it. The product and champion configurations are asserted to still construct.

Still open for the next review: `RelabelGreedy`'s `Force` matches a candidate index, not an id; `RelabelGreedy` has
no `inSearch()`/`IN_EVAL` guard; the continuation seeds are not pinned (so a same-candidate control is not 0). Those
belong to the falsifier tools, and no run of them starts before they are fixed.

### 29/11 - PICK_PHASE passed (L281); the BUILD_CARD rung, for review before any run

The chance PICK_PHASE screen passed: the tree seat is **53.37 % [51.19, 55.56]** over 2 000 games (53.95 on
`AGENT_V2`, 52.8 on `AGENT`; both the same sign), product flags verbatim, `tree=PICK_PHASE`, `tree.budget=32`. The
profile gate (the tree seat's phase mix and builds against the product's own) is being measured now. The result is a
same-pipeline delta, not a strength claim.

**The next question.** Does the allocator add on `BUILD_CARD` **while the product keeps its own stop rule**? The
earlier E1 failed to ask this: it replaced the product's stop with the value gate (L218: 49.1 vs 57.5) and dropped
`pairs`, so its null was predicted by two existing measurements. E2 changes one thing.

**Instrument first (no run before it exists).**
- `tree.stop=policy|value` (default `value`, so the frozen champion is unchanged): with `policy`, the tree allocates
  only over non-stop candidates and returns the policy's stop unchanged. Without it the tree is the value gate again.
- `tree.prior=policy|uniform` (default `policy`): the control that switches the prior off (METHOD 24) without
  touching the samples.
- Both are refused by the new fail-fast when combined with a flag that would silently override them.

**Arms (product flags verbatim except the one variable).**
- **C0 (control):** the product config, `pairs=false` on BOTH seats, `rank=true`, tree off. Pairs is turned off on both
  seats because the tree returns before the pairs block; turning it off on one seat would be a second variable.
- **C1:** C0 + `tree=BUILD_CARD`, `tree.stop=policy`, `tree.budget=32`, on ONE seat (`tree.seat`), 1 000 games + the
  seat swap 1 000. The only difference is which card gets how many samples: the policy still decides stop, and the
  cards are compared through the same V(afterstate) the 1-ply uses.
- Acceptance: pooled tree seat >= 53 %, interval excluding 50, both blocks the same sign, and the tree seat's
  builds/phase mix within the product's band. A null retires the BUILD_CARD rebuild.
- **Attribution, only if C1 passes:** `tree.prior=uniform` (1 000 + swap) to separate the prior from the extra
  samples; then `tree.budget` 4 (each candidate about once) to separate "more samples" from "allocation".
- **Pairs rung, separate:** add `pairs` back on both seats and implement the pair score inside the tree's leaf, one
  variable, 1 000 + swap. Not part of C1.

**Cost.** 4 JVM runs for C1 (two arms x two seats) plus 4 for the attribution, ~20 min each at the observed rate.

**Not done here.** No corpus is written (the per-type coverage audit does not apply); NETWORK is not an opponent; the
result, if positive, is "the allocator adds to this pipeline", not "the player is stronger than X".

**Review of E2 (29/11, adversarial) - do not run it as written.** The findings, in order:
1. **C0 is not the product.** `pairs` fires on every BUILD_CARD with >2 candidates; switching it off on both seats
   makes C1 "product minus pairs plus tree", two changes against the product and one against an unmeasured player, and
   the delta cannot be added to L281 (which ran `pairs=true`).
2. **The transfer is structurally unsupported.** L281's leaf is a phase round playout (high variance); BUILD_CARD's
   leaf is `V(afterstate)` (low variance). The plausible mechanism - averaging a noisy leaf - is mostly absent on the
   ported menu, and L281's +3.4 is unattributed (no prior-off, no budget control).
3. **Zero-visit candidates are silently deleted.** `selectByPuct` seeds unvisited candidates at `stopValue` and `best`
   updates only on a visited pick, so a card the PUCT never samples cannot win; on a 10-15 card menu with budget 32 the
   tail is at risk and nothing counts it.
4. **No common random numbers.** The 1-ply scores all candidates under one seed; the tree uses `baseSeed + step` per
   sample, so the candidate means are unpaired and the argmax is partly world luck (METHOD 26).
5. **`tree.stop=policy` is not enough.** `mustBuild`, `stopMargin(s)`, `junkGate` and `fullTypes` also live in the rank
   block after the tree's early return; the equivalence holds only for the exact product flags and is untested.
6. **Tree menus skip all instrumentation.** The early return is before `menuDecisions`/`decisions`/`stops`/
   `disagreements`/`SearchScores.put`, so the arms' diagnostics are not comparable and a self-play corpus from this
   config loses the tree seat's BUILD_CARD labels - an asymmetric corpus (the L280 class).
7. **Power.** 4 000 pooled gives SE ~1.1 and MDE ~3.1; 2 000 gives MDE ~4.4, and the acceptance point sits on the only
   prior estimate (~50 % power). "Budget 4 = each candidate once" is false on a 10+ card menu; C0 is one mirror run,
   not two.

**Corrected order.**
1. Close the profile gate (the tree seat's builds/phases against the product's own).
2. **Attribute L281** on the menu that already pays, before porting: the same 2 000 protocol with `prior=uniform`, and
   a round-robin allocation at budget = candidate count (samples vs allocation). If the gain is the extra samples on a
   high-variance leaf, BUILD_CARD (low-variance V) should not reproduce it.
3. **A decision-level V-gap falsifier** decides whether any 4 000-game port is worth running: capture N real
   PICK_PHASE states, value the 1-ply pick and the tree pick under the SAME K worlds, and require a positive paired gap
   with a CI excluding 0. If the tree does not pick better phases on the same worlds, the game-level +3.4 is not skill.
4. Only then BUILD_CARD, and only with: every candidate visited at least once and counted, common random numbers across
   candidates, `stop=policy` preserving every rank-block override (or an explicit restriction), and a decision on
   instrumentation/corpus symmetry (the tree seat cannot write BUILD_CARD rows as it stands).

Nothing of E2 is run before steps 1-3.

**Review of the corrected step (29/11, second pass) - the instrument was wrong before it was built.**
- Fatal: the tree's allocation and the 1-ply derived the same seed for the same state, so an evaluation through that
  stream would re-score the pick on its own samples; `search.seed` pins only the determinizer, while the round playout
  spends unseeded `ThreadLocalRandom` in the AI services; round-robin at budget = candidates is the 1-ply under another
  seed, not an attribution cell; 2 000/arm is underpowered for a prior-vs-uniform difference below the 3.4 total; the
  profile gate was read on played cards and a 52-vs-53 win count.
- Fixed before use: `decisionSeed(base, salt, ...)` with separate search/evaluation salt namespaces, an
  `allocationSeed` that refuses to run without `search.seed`, and a `PhaseGap` tool that evaluates both picks with
  explicitly fresh seeds and asserts `E_k` outside `[S, S+32)`. `DecisionSeedTest` 6/6.
- Profile gate (L284): phases 12/30/32/10/17 -> 8/32/37/8/16 %, played cards 29.0 -> 30.48; no collapse, no phase above
  40 %. A safety check, not a band and not a strength claim.
- The tool's remaining limit is explicit: the playout's engine RNG is not pinned, so the design is root-paired, not
  fully paired. The same-pick control is the falsifier for the tool itself; if it is as large as the gap, the gap is
  not measurable this way and the direction is closed.
- Order: pilot `PhaseGap` (20 states x 2 worlds) to size the paired sd; then 200 states x K=4 with a state-clustered
  bootstrap; then `prior=uniform` and a forced one-sweep on the SAME states (allocation vs samples); then a 4 000-game
  confirmation. BUILD_CARD only after its own V-leaf gap with `pairs` kept.

**METHOD 28 verdict on L287: OPEN (implementation), not CLOSED.** The agent's own reading ("the effect is real and
small, compatible with +3.4 %") is withdrawn: a point below the design's MDE with a CI including 0 is not "real". The
2 000-game +3.4 % stands, unattributed. The verdict's reason: the interval is inflated by an instrument whose
same-action control is not noise-free (sd 0.037; exactly 0 on ~70 % of states), so the design cannot resolve the effect
it is aimed at.

**Fix applied (L288).** Every `ThreadLocalRandom` draw on the engine/AI path goes through `ScopedRandom`; `roundScore`
pushes a seeded `Random((seed + k) ^ PLAYOUT_SALT)` around `playRound`, shared by both arms. Unscoped, `ScopedRandom` is
the thread's ordinary random, so production behaviour is unchanged (110 call sites). Tests: `PlayoutDeterminismTest`
(the same candidate and seed price exactly identically with the round-playout leaf), `ScopedRandomTest` 3/3.

**Next measurement (pre-declared).** Re-run `PhaseGap` 200 states x K=4, the same config and seed. Acceptance:
- same-pick control exactly 0 on **100 %** of states (a deterministic pin, not mean-zero);
- all-state mean > 0 with a game-clustered CI excluding 0;
- diverging-state mean > 0 with one pre-declared test (sign test p < 0.1, or a CI excluding 0);
- report the ICC and the diverging-state control, not only the all-state mean.
If the sd falls to ~0.06, the observed 0.016 is ~4 SE and resolved at 200; if it is still <= 0 with a CI excluding a
positive value **after** the pin, the PICK_PHASE mechanism is closed (and the 2 000-game result gets its own replication
row). A positive gap licenses the attribution (`prior=uniform`, forced one-sweep on the same states), never a
BUILD_CARD port by itself: that needs its own V-leaf gap with `pairs` after the tree.

**METHOD 28 verdict, round 2 - leaf CLOSED, game-level OPEN (replication).** The pinned `PhaseGap` is clean (control
exactly 0 on 100 %, ICC ~ 0, disjoint seeds) and on it the tree's phase pick is not better by its own leaf: gap -0.003,
95 % CI [-0.022, +0.017]; diverging -0.007 (34/48, p 0.14). The unpinned +0.016 is not reproduced; the gap's sd is
unchanged by the pin (0.140), so that reading was sampling variation, not a bias. The closure trigger was mis-specified
(a null question needs an equivalence margin, not a sign), 600 states is the wrong spend on an uncalibrated leaf, and
there is no calibration between one round and ~200 phase decisions: a zero leaf gap and a +3.4 game effect are not
contradictory.

**The final measurement of the direction (pre-declared, no third appeal).** Replication in the units of the claim, on
the pinned code: product flags verbatim, the same bundle, `search.seed` off (or a per-game salt, pre-declared), no
NETWORK, no corpus; tree=PICK_PHASE, budget 32, prior=policy; `tree.seat=AGENT_V2` 2 000 + the seat swap 2 000 (4 000
pooled; 2 000 pooled is ~55 % power for 3.4). Acceptance: pooled >= 52 %, game-level binomial CI excluding 50, both
blocks > 50, gross profile check on the same run. Met -> the game claim survives the pin; only then the attribution
arms (`prior=uniform`, one-sweep) at game level. Missed -> **the PICK_PHASE direction is CLOSED**.

**What may not be built on:** no attribution and no BUILD_CARD port may cite the leaf gap; the port needs its own
V-leaf gap with `pairs` after the tree. Reusable assets: `ScopedRandom`, `PhaseGap`, the exact control, the
seed-disjointness assertion.

**Replication result (pinned code, pre-declared) - the rule's uncovered zone.** 2 000 + seat swap 2 000, `search.seed`
off, product flags verbatim: tree seat 51.1 % (arm A) and 52.1 % (arm B); **pooled 51.62 % [50.08, 53.17]** over
4 000; both blocks > 50; the CI excludes 50 by 0.08 pp. The pre-declared "met" bar was >= 52 %, and the "missed" clause
was "<= 51 or the CI includes 50": 51.62 is in neither. L281 (pre-pin) was 53.37 % [51.19, 55.56]; the difference is
-1.75 pp, z -1.28, and the pin changed the playout RNG implementation, so the pre-pin games do not describe the pinned
player. Profile on the same config: phases 8/31/35/10/16 vs the product mirror 12/28/34/10/16; no collapse.

The honest reading, pending the critic's verdict on the gap: the game-level effect, if any, is ~1.6 pp (CI barely
excluding 50), not the +3.4 claimed; the leaf mechanism is already CLOSED. No attribution and no BUILD_CARD port may
cite either; the port still needs its own V-leaf gap with `pairs`.

**METHOD 28 final verdict: PICK_PHASE is CLOSED as a strength brick.** The pinned replication is ~1.6 pp (CI
[50.08, 53.17], the lower bound inside the interval-method spread and with half-credited draws), below the pre-declared
52 % bar, and with no decision-level mechanism (L290: leaf gap -0.003, diverging 34/48). Not adopted, not attributed:
the attribution arms are not run (a two-arm difference at this size has MDE ~4.4 pp, and there is no mechanism to
attribute). The tree stays off in the product config; the ~2.7x search cost on that menu is not bought by a <= 1.6 pp
edge with no mechanism. The pre-pin 53.37 is not reproduced at its own size, and the pin changed ~110 RNG sites, so the
data cannot separate "pre-pin was high by chance" from "the pin changed the player"; both are said. **BUILD_CARD is not
closed by this row**: it needs its own V-leaf gap with `pairs` after the tree, and its prior is now lower.

**Next direction (proposal, for the critic before any run).** The search-menu line is exhausted for now. The global
goal is the league/growth ruler, not another menu: frozen past selves, a held-out set, exploiters, a cross-play matrix,
a style table and coverage gates (the 29/11 goal block). The concrete league plan - roster, blocks, seeds, matrix,
acceptance, cost - is written and sent to the critic before any run (METHOD 27). The alternative, if the owner prefers
one more local line, is the BUILD_CARD V-leaf gap with `pairs`; it does not need the league and can run first.

### 29/11 - the phase-style gap: a gated build specialist, not a forced preference (for review before any run)

The owner's observation, measured: NETWORK picks **35 / 39 / 4 / 2 / 21 %** (phases 1-2 = 74 %, phase 3 = 4 %), our
product player **12 / 28 / 34 / 10 / 16**; the champion 9.2 / 30.8 / 38.4 / 5.6 / 15.9 (L54, L292). Our player is the
activation player; NETWORK is the build/card-throughput player. The gap is real.

**Already closed - do not repeat:**
- a forced phase-1/2 preference in the corpus (2 000 games, rate 0.5) gave **10.9 % vs NETWORK** (L114): the preference
  makes games played by a player that does not know the plan, and imitating them teaches the plan's incompetence;
- a forced plan at rate 1.0 gave 44.25 % with an oscillating corpus (L20, L33); forcing phase 3 gave -7.2 vs SMART
  (L134). A plan is judged by a **specialist trained for it**, not by a player forced to pick it (METHOD 1/4);
- the phase mix alone is not a degeneracy signal (L37); the named target is the **combination**: the agent's clock with
  NETWORK's income channels (L54).

**The plan (one variable at a time).**
1. **Diagnose, no training.** At every PICK_PHASE, count the opportunity (phase 1 legal, a green card buildable, a
   paying upgrade) and the conversion (when phase 1 is picked, is a green card built; the score breakdown of those
   games). The question: is the gap a **menu** (no green cards) or a **choice** (cards present, phase 3 picked)?
2. **The gate.** A legal player rule `phase1MinGreen`: phase 1 is selected only when a green card is buildable or the
   upgrade pays. Test it on ONE seat, 2 000 games vs the base, with the phase mix and the phase-1 conversion. A gated
   specialist is a specialist; a blind preference is the closed route.
3. **If the gate is not worse and improves the phase-1 cell:** generate a corpus with the gated style (coherent per
   game), train the value on the game outcomes (V3' recipe), and distil the **search's** decisions into the policy (not
   the forced picks - METHOD 17). Audit the phase mix; the new player at play time has **no nudge**.
4. **League.** The specialist enters the roster; the gate/league chooses the style per game; cross-play matrix,
   held-out, exploiters (the 29/11 goal block).

**Acceptance.** The gated player is non-inferior overall; the phase-1 conditional win rate and the build conversion
improve; the new player's phase-1 share rises without degeneracy; a head-to-head vs the base at 4 000 with a CI, then
the league table. A negative is a dossier for the critic (METHOD 28), not a closure.

**Review of the phase-1 plan (29/11, adversarial): NOT EXECUTABLE.** The gate `phase1MinGreen` is L114 with a filter:
phase 1 is `BUILD_GREEN_PROJECTS`, everyone gets one green at full price when it resolves, and the pick buys a -6
discount or a second build at -12; we hold greens in 100 % of games, so "a green in hand" is near-constant and the gate
is affordability - money, not the phase. `buildPhaseWithWork` already implements it. The named phase teacher is
negative (L134, L143), the forks are unpaired (`baseSeed + step`, the opponent's pick drawn from the seed), the
acceptance is the gate's own condition, and the league controller does not exist. The premise is also inconsistent: the
product is at parity (50.9 %, L156) and builds more cards in the honest comparison (17.6 vs 12.5, L159); the mixes
differ, the deficit is not established.

**E0 result (raw tree10k corpus, 80 000 PICK_PHASE rows).** The packed value corpus keeps no chosen id, so the phase was
read from the raw decisions (cycle3 raw is gone; tree10k raw exists).

| phase | share | mean margin | win |
|---|---|---|---|
| 1 | 20.7 % | +4.41 | 53.8 % |
| 2 | 20.3 % | -1.43 | 48.6 % |
| 3 | 21.2 % | **-7.79** | 43.4 % |
| 4 | 23.0 % | **+11.78** | 60.1 % |
| 5 | 14.8 % | -10.51 | 41.1 % |

Descriptive and confounded by the policy's own selection (the phase is picked in different positions), so not causal.
It does **not** support "phase 1 is the weakness": phase 1 is the second-best, and the weak rows are phases 3 and 5.

**Corrected first experiment (for review before running).** A paired fork at PICK_PHASE: at every state where phase 1
is in the menu and a green is affordable at -6 (in-process predicate), fork A = take phase 1, B = the policy, in ONE
world (one determinisation seed, one opponent pick, one continuation policy), K = 4, read the next pick and the final
margin, cluster by game. If A's paired mean margin is <= 0 (CI upper < +2), close the phase-1 direction without a
corpus. If > +2, the gate is a menu probe at a measured firing rate, seat-swapped, against a fixed roster opponent,
common blocks, 4 000 games, accepted on the gate-off retrained player, never on the cell. The same fork is the test for
phases 3 and 5, where the descriptive table points.

**Owner's correction (29/11): phase 5 is a fishing strategy, not a weak phase.** NETWORK plays phase 5 ~21-25 % because
it hunts powerful cards. Its rule (`mayPlayPhaseFiveAi`) compares the network's value before with the projected value
after the draft: the projection adds the number of cards (5/2, 8/3 with upgrades, +0.45 per card seen), counts bad and
positive cards by simulating each card's build and reading the network, and adds +5 cards for a thin hand; the draft pick
is `AiPickCardProjectionService` - simulate building each offered card and read the network's value change. Its phase 5
is a **signal-driven search**, not a habit.

Our phase 5: the phase choice is the search/policy, but the value was trained with the hand identity masked
(`drop-prefix cards:in_my_hand_`), so it cannot price the specific drafted card; the draft pick is the policy head (the
search is equally blind), trained on our games where phase 5 is ~15 % of picks. The E0 -10.51 margin is therefore
conditional on **our** phase-5 play, not a verdict on the phase.

Next (for review): measure the **conversion** of drafted cards (drafted -> built/played/points) against NETWORK on one
corpus with both seats; then the causal fork for phase 5 under the NETWORK fishing condition (thin hand). If the
conversion is the gap, the fix is a draft card-value signal (a critic with the hand identity visible on DRAFT_CARDS, or a
build-projection signal), not a phase-5 frequency target.

**Owner's audit (29/11): the card blindness is systemic.** Toggling a hand-card bit: `value_1..3` and `phase` move
by **0.0**; only the `mulligan` critic sees the hand. The menus whose action is a card are therefore blind where the
search ranks them: DRAFT_CARDS, DISCARD_CARDS, SELL_CARDS, SELL_CARDS_LAST_ROUND, the card-choice sub-decisions of
BUILD_INPUT (Mars University discard, card targets) and BLUE_INPUT (hand discard, draw-and-keep), the phase-5 choice, and
the "build A now vs B later" part of BUILD_CARD (the built card is on the table, the remaining hand is not). The
mulligan is the one card menu whose dedicated critic sees the hand.

Level of the miss: a training workaround (the hand mask, measured +1.6 vs RANDOM at L195 and confounded with seed count
at L239) was carried into the V3' recipe; the `search.types` list inherited the blind menus; and no test asserted the
contract **"a critic may rank a type only if it can distinguish that type's candidates"**. Behaviour tests (mirror,
coverage, profile) and the global R2/AUC cannot see it, because the policy often agrees and the mask leaves the global
metrics unchanged.

**Fix order (to the critic before any training):**
1. Stop the blind ranking now: policy-only (or search off) for the hand-card menus; measure the player before/after on
   one config. This is a config/behaviour change, not a model change.
2. Train the general value and the phase critic **hand-visible**, with the owner's decay property (L211): an unrealised
   card's value decays to zero by the last round, tested as a property of V (dV of a hand card by round), not as a
   price. The mulligan critic is the existence proof.
3. The phase-5 mechanism: an expected-value comparison over the actual draft cards with OUR hand-visible value (sample
   the deck, score the cards, compare with V(now) and the opponent's draw) - the logic, not a port; the old NETWORK
   count proxy is rejected.
4. A per-type sensitivity test in CI: every type the search ranks must show a non-zero response to its action.

**Owner's directive (29/11): V must see the hand; the card blindness is the next line.** The audit (L295/L296): value_1..3
and the phase critic move by 0.0 when a hand-card bit toggles; only the mulligan critic sees the hand. The search ranks
DRAFT/DISCARD/SELL, the card sub-decisions of BUILD_INPUT/BLUE_INPUT and the phase-5 choice with a blind critic. The
mask was a measured workaround (L195: +1.6 vs RANDOM; the 29-point comparison at L239 is confounded with seed count) and
the owner's re-framing (L211) states the requirement: V must see the hand, and an unrealised card's value must decay to
zero by the last round - a property of V, not a price.

**E-A (one variable: the mask).** Train three seeds with the V3' recipe on the same pack (`rand20k + cycle3`), batch
4096, wd 1e-3, dropout 0.2, 4 epochs, target margin, **with `--drop-prefix cards:in_my_hand_` removed**. Measure:
1. the sensitivity test per critic (the hand-bit dV must be > 0; the red test goes green);
2. the **decay curve**: dV of a hand card by round on a held-out sample; it must fall toward 0 at the last round (the
   acceptance is a curve, not a price; a flat/rising curve means the value credits unrealised cards);
3. the player: 2 000 + seat swap 2 000 against the masked trio in the same config, same search, with the profile and
   the hand-card decisions; the corpus is unchanged, so the mask is the only variable;
4. the per-type search: re-enable the hand-card menus only after 1-2 pass; until then the search is policy-only/off
   for those types (a separate config test, the immediate safety change).

**E-B (only if E-A hoards).** A decay objective: the value's target is the final margin, where an unbuilt hand card is
worth 0; the mid-game overvaluation is the calibration gap. The candidate is a paired counterfactual constraint: for
states that differ by one hand card, the value difference must not exceed the card's realisable points times the
remaining-round fraction. This is a new signal; it needs its own design and review before training.

**E-C (after the value).** The phase-5 mechanism: an expected-value comparison over the actual draft cards with OUR
hand-visible value - sample the deck, score the cards through the hand bits, take the top `cardsToKeep` of a sampled
`cardsToSee`, compare with V(now) and the opponent's draw. The logic is the correct expectation, not a code copy of
NETWORK_V2; the old NETWORK count proxy is rejected. Before the game run: a decision-level check that the phase-5 value
ranks the actual draft cards in the right order on held-out states.

**Acceptance for E-A:** the sensitivity test green; the decay curve monotone toward 0 (pre-declared bins); the player
not worse than the masked trio at 4 000 games (CI), and the hand-card per-type audit improves; no NETWORK as source or
ruler. A negative or a hoarding result is a dossier for the critic (METHOD 28), not a closure.

**Hand-visible value - review correction (29/11).** The plan is not executable as written; the corrected design:
- **The decay target is the SELL FLOOR (3 MC + tag/blue synergy), not 0.** A card in hand is a real option; "dV -> 0"
  would reward ignoring it. The acceptance is a decline toward the floor by turns-remaining, not to zero.
- **The `symmetricScore` confound is tested first.** Unmasking makes `V(me_private)` price my hand while
  `V(opponent_public)` zeroes the opponent's hand; the symmetric leaf then gains +1/2 of my hand value,
  candidate-dependent. That can manufacture the "hoarding" L239 attributes to the mask. Pre-registered arm:
  `symmetric=false`.
- **The masked control is retrained on the same pack** (`rand20k + cycle3`, 3 seeds, same recipe/seeds); L239's trio is
  a different corpus and seed count, so it is not the control.
- **The player arm keeps the hand menus enabled** (METHOD 16); the policy-only safety change is a separate
  behaviour-only arm.
- **Round axis** = turns-remaining fraction, pre-declared bins (50.3 % of SELL rows have turn > 14).
- **Sensitivity test** = per-type spread over the ACTUAL menu candidates, above the N=1 determinisation noise.
- **Teacher signal** on `rand20k` is checked per card before blaming the value; if it is at noise, the corpus changes.
- **Power**: 4 000 games has MDE ~3.1; a <= 1.5 effect needs 10 000, with a stated non-inferiority margin.
- `load_packed` gets the schema-hash check.

**Stage 0 (no training, ~1 day):** pack integrity, per-card teacher signal, the separate safety arm. **Stage 1 (E-A):**
3 unmasked + 3 masked seeds on the same pack/recipe; per-type spread, card ordering, decay to the sell floor, the
10 000-game player in the deployment config, plus `symmetric=false`. **E-B** only if (i)-(iii) pass and the symmetric-off
player hoards. The owner's directive (V sees the hand) stands; the mask is not the only suspect.

**Phase-1 forced-pick gate: CLOSED (METHOD 28 final).** The v2 fork meets the pre-declared rule: mean -1.34 <= 0, CI upper
+0.22 < +2; the gate is not a +2 lever. It is not "no effect" (a 2.85-point loss is compatible) and not "phase 1 is bad".
Scope: the forced pick, in a mirror, with the deployed hand-blind continuation. The specialist, a forced build, a
hand-visible phase value and another opponent are **not tested**. v1's -2.98 is invalid and must not be quoted; E0's
+4.41 is a selected cell. Residual instrument fixes before reuse: the build-extra branch misreads `priceLimit=12`; the
`Force.afterChoice` lacks the `inSearch` guard and the build-state/discount check; the conversion is world-0 only.

**Next: the hand-visible value first.** Stage 0 (in progress): the pack hand block is honest (L300), the teacher signal
per card on `rand20k` and the separate safety arm remain. Then E-A (3 unmasked + 3 masked, same pack; the sell-floor
decay, the per-type spread, the 10 000-game player, `symmetric=false`). The phase-3 fork (`--require activatable`) comes
after the hand-visible phase value; phase 5 after that, with our own expected-value-over-cards mechanism.

**Stage 0 result: the card signal is in `cycle3`, not `rand20k`.** Per-card point-biserial vs the final margin, split by
game: `rand20k` has 3/268 cards with |t| > 3 and a **train/test correlation of +0.07** (no stable card signal);
`cycle3` has **31/268**, max |t| 5.45, **train/test +0.53**, with plausible signs (LightningHarvest/Windmills/Economic
Growth positive; SyntheticCatastrophe/ExperimentalTechnology negative). The effect sizes are small (~0.02 r, ~0.4 margin
points per card) but stable - enough to learn an ordering. Consequence: E-A trains on **`cycle3`** (or a weighted mix),
not on `rand20k` alone; the V3' mix dilutes the card signal. This is a data finding (METHOD 4/14), not a mask finding.

Next: E-A on `cycle3` (3 unmasked + 3 masked, same recipe), the sell-floor decay, the per-type spread, the 10 000-game
player, and the pre-registered `symmetric=false` arm; the separate safety arm (blind menus policy-only vs on). Then the
phase-3 fork (`--require activatable`), phase 5 after the hand-visible phase value. The phase-1 forced-pick gate is
CLOSED (L301); the specialist and the hand-visible value are not.

**Owner's correction on the card signal (29/11): it is player-conditional.** A low or negative per-card correlation can be
the current player's misuse, not the card's worth: SyntheticCatastrophe needs a red card on the table and the right
target; ExperimentalTechnology can buy an upgrade the player already owns and lose 1 TR, while its tags/effects still
carry value. A value trained on the blind player's outcomes learns the misuse. The hand-visible value needs a competent
card-use corpus and/or a **card-content teacher** (tags, printed points, price/income, effect), and its card ordering is
validated **conditional on the opportunity** (a red card for Synthetic, an unowned upgrade for Experimental), not by a
global margin correlation. Stage 0's `cycle3` +0.53 shows the corpus can teach the cards the current player can use; the
cards it cannot use need the content/projection signal.

E-A is started on `cycle3`: unmasked seed 1 and the masked control seed 1, same recipe (batch 4096, wd 1e-3, dropout 0.2,
4 epochs, margin target), the hand menus enabled (METHOD 16). The acceptance is the per-type spread above the
determinisation noise, the card ordering conditional on the opportunity, the decay to the sell floor, and the player in
the deployment config, with the pre-registered `symmetric=false` arm. The global per-card margin correlation is not the
acceptance.

**E-B, for review before training (after the three offline properties).** The properties: (a) PASSES - the value
discriminates every card menu (DRAFT spread 0.067 vs 0.057, DISCARD 0.115 vs 0.101, SELL 0.097 vs 0.101, BUILD 0.080 vs
0.077, noise ~0); (c) FAILS by **underpricing** - at the end a hand card is worth 0.27x its 3 MC sell floor (0.00071 vs
0.00263), while the masked value prices it at 0; (b) INCONCLUSIVE - the competent-use ridge has R2 0.005 and its
Spearman with the value's hand ordering is -0.055, so the comparator cannot certify either way. The owner's examples
(Synthetic, Experimental) are the same fact: the current corpora price the player's *misuse*, not the card.

The target, therefore, is not a decay cap but a **floor + content**:
1. **Floor constraint.** Train the value with an auxiliary hinge on a sample of states: `dV(hand card) >= sell floor`
   (3 MC, i.e. 3/mc_divisor in the encoder's units) at the end of the game, and a non-increasing decay toward it by
   turns remaining. The hinge is on the model's own dV, sampled from the pack, so it needs no new labels. The main
   margin loss is unchanged.
2. **Card-content teacher.** A per-card prior from the card's static content (printed points, tags, price/income, the
   effect's direction) as an auxiliary target for the hand bit (or as an added feature). The comparator for the ordering
   is the content table, not the noisy ridge; the (b) test is re-run against it.
3. **Competent corpus.** Only after 1-2: games generated by the hand-visible player (the floor/content value) so the
   cards are used, not merely held; the cycle3 states remain the base, the exploration covers the unplayed cards.
4. **Phase 5** after that: the expected-value-over-cards mechanism with the calibrated value.

Acceptance for E-B: the (c) property passes (last-bin hand dV >= the sell floor, CI; the mid-game decay non-increasing);
the (a) spread does not fall; the player (3 unmasked seeds vs 3 masked on the same pack) is not worse at 10 000 games
(the single-seed screen was -2.1/-5.2); the card ordering against the content table is positive; then the phase-5
decision-level check. A negative is a dossier for the critic (METHOD 28).

**The competent corpus (1), for review before the run.** The generator: the hand-visible player (`hand_u1` value + the
product policy/phase/mulligan) with **guided exploration** on the card menus (BUILD_CARD, DRAFT_CARDS, DISCARD_CARDS,
PICK_PHASE at ~15 %), 10 000 games, the same engine, the decisions recorded, then packed. One variable: the CORPUS (the
data), against the current corpus/generator; the recipe and the player config unchanged. Inside the same arm, the floor
guard (ratio to +3 MC in the same state, engine-built) and the content features (points/tags/price/income/effect) may be
added - they are the guard and the representation, not a separate arm.

The value: the same recipe on the mix, hand-visible. The eval: the new value + the product policy vs the masked control
(same pack/recipe/seeds), 10 000 games, **superiority with a pre-declared margin** (the E-A single-seed screen was
-2.1/-5.2; non-inferiority is not an acceptance); the per-type spread, the card-specific decay, the identity swap
(engine-built), the card-conditioned conversion, and the degeneracy profile. Cost: 10 000 games (~30 min), the pack and
the training (~1 h), the eval (~2 h).

Kill: if the corpus player is not superior, the data route under this generator is closed; the next would be the
content features alone, and no further unmask-only spend.

**Stage C gate: UNRESOLVED at the +2 threshold (the 10k is null but underpowered: the design MDE is ~2.8, power ~52 %).** gate_off value 4 902 / gate_on value 5 002 / 96 draws;
bScore **50.5 % [49.5, 51.5]**, z -1.0; the gate's val R2 advantage (+1.9) did not translate; the average points +1.3
with no win change. The points/blue style gate neither helps nor hurts at 10 000 games.

**What the card line established (one place):**
- The hand blindness is real and systemic: value_1..3/phase dV=0 on a hand card; the mulligan critic is the exception;
  NETWORK_V2 has per-card hand flags, the old NETWORK only a count (L295/L296/L325).
- Unmask-only is CLOSED as a lever (E-A); the identity weights are uncalibrated, not absent.
- Through the engine, the card prices are card-specific: early **0.26-0.57x** the sell floor (underpriced option),
  late **1.1-1.5x** (AiCentral 1.31/1.55, AntiGravity 1.13/-0.27 depending on the mask); the masked aggregates rank
  more strongly than the unmasked on every menu (L315/L318).
- The new 2 000-game corpora carry a strong per-card signal (+0.96) but the conversion drafted->built is **1.0-1.4 %**;
  the player drafts cards it rarely builds.
- The points gate (the only cheap coherent style shift) neither moves the phase mix nor the player.

**The options (for the critic):**
1. **The floor/content target** for the early underpricing (a value change; the property: early hand card >= its
   option value, not the sell floor only). The measured gap is early, not late.
2. **A content-based corpus gate** (the owner's "expensive powerful cards late": WP + TR + tags + income, one coherent
   style per game), which the points-only gate does not express.
3. **Paired card data** (METHOD 26): the same state, two cards, one world - the only label that teaches *which* card.
4. **The league** (the global ruler) with the current player as a member, the hand-visible value as one brick.
The content vector is **features only** (the aggregable dimensions), never a 60-70-effect-flag target; the one-hot
identity already is the effect.

**Representation review (29/11) — what it changed.** The plan bits (`plan:my_code_bit_0..3`) are a generator label, not a
position; they are zero in every pack (audited) and now gated: `PlanCodeContainmentTest` 4/4 + `ml/action_coverage.py`
refuses a codepack (exit 2) unless `--allow-plan-codes`. The **green/red table identity is NOT a hole** (its footprint is
TR/tags/incomes/points) — struck. The table resource list is complete for the played pool (Penguins/Pets are EXPERIMENTAL;
`TableResourceCoverageTest`). Duplicate hand cards collapse to one bit - known, small.

**The content gap (v4, not on the current packs).** The state has card *identity* (a one-hot per class) and no card
*content*: the hand summary carries counts/tags/colour/price but **no printed WP, no TR, no income, no action count**, the
three dimensions the owner named plus the one that decides an action chain. The owner is right that a 60-70-effect table is
pointless; the review is right that a one-hot generalises to nothing - so the minimal v4 adds **5-6 aggregable columns**
(hand sum/max printed WP, hand sum TR, hand income sum, hand action count, duplicates), never an effect table.
Test (falsifier, pre-declared): hold out 20 % of card CLASSES, train with and without the columns, compare the pairwise
ordering on the HELD-OUT cards; no gain ⇒ keep identity only and record the falsification. This needs a new corpus (the
columns change `ObservationBuilder.size`), so it does not ride on the gate packs and does not block the paired labels.

**Paired card labels — first read (29/11).** `RelabelQ` (one state, every arm, one world; stop arm always labelled; arms drawn
by the state seed; arms run in parallel across states) produced 120 BUILD_CARD states / 401 rows, 99 % with a real spread
(mean 22 points). The deployed value's **pairwise accuracy is 0.438 [0.373, 0.503]** — it does not rank the arms of a build
menu better than a coin, the hard number behind the hand-blindness audit. `train_pairs` on 96 train states reaches 0.371 on
the 24 held-out states (deployed 0.377 there): 96 states cannot teach 268 one-hot identities, which is the content argument
in numbers. Next: the **label's reliability** (does one world predict another? the ceiling any model faces, per-world
margins are now stored) and a **scaled sample**; only then v4 content features with the held-out-card falsifier.

**Card line: CLOSED as a value lever (30/11, L354).** The pre-declared early fork fired against it: in the empty-table region
(300 states, K=4) the arms of a build menu are indistinguishable (F 0.881, true between-arm SD <= 4.0 points at 95 %), the
value's card ranking is 0.523 [0.476, 0.569], and the label's K=4 ceiling (0.80 reliability, ~0.90 accuracy) is unreachable
because the arms are not distinguished at all. Combined with L344 (the terminal margin closed at the whole-game level) this
closes the direction "a better value teaches which card". What was established on the way and stays: the value is an
**aggregate reader** (context R2 0.614, drop 0.205; L347), the product value_1..3 are **masked** (268/268 zero hand weights)
while the gate values were **unmasked** (L351), the **empty table is the worst-calibrated region** (R2 0.303, AUC 0.789) and
its ceiling is **0.67** (deck variance 273 against 76 late, L353), and printed points explain nothing of card value (r=+0.063,
L338). The one door the critic left open is the CONTINUATION: a plateaued policy cannot convert a card into points, and only a
stronger continuation would test it - not more states, not more worlds.

**Next: the league as the ruler** (`docs/LEAGUE.md`). v0 runs the value axis (six cells x 400 games, AGENT vs AGENT_V2 with
two value models, Bradley-Terry with SEs). The full roster of past bundles needs per-seat model loading, which the runner
does not have; that is the next engineering item, and until then every league comparison is UNPAIRED and says so (L336).

**The league's first results (30/11, L356-L360).** The ruler works and the first thing it measured is the lever nobody had
isolated: **the value alone swings the win rate by ~30 points** (the deployed value_1 79.4 % / 76.9 % / 75.1 % against
gate_off / gate_on / hand_u1, mirror control 53.5 %). The three ensemble members are interchangeable (50.9 / 48.1 / 53.0),
so the trio is one value; the line bundle's value loses 75.9 % when held to the five_it1 policy, which is a MISMATCH
(the line value is masked and was trained with the line policy), so the bundle axis is the fair cell (running).

Why the gap: **identical recipe, 10x the games** (value_1: 20 000 games, val R2 0.656; the gate values: 2 000, R2 0.50) -
so the gate null was not evidence against corpus work, and the lever is data volume. The 2 000-game subset of the same
corpus is training now; the league will rank it against value_1. Acceptance for any new member is the mirror-corrected cell
(`ml/league_accept.py`): replace the incumbent only if the corrected lower bound is above 50 %.

**State at the end of the night (30/11, ledger 356-370).** The card line is **closed as a value lever**: the paired
terminal-margin label has no power (F 0.958 at K=3, 0.881 early; true between-arm SD <= 4.0 points at 95 %), the other
continuation (SMART) gives the same null (F 0.670), and the engine deltas are features, never labels. What the line did
establish stays: the value is an **aggregate reader** (context R2 0.614, drop 0.205; the hand bits are read but small), it
orders cards correctly at an empty table (AiCentral +0.44, ExperimentalTechnology -0.46), the empty-table region is the
worst calibrated (R2 0.303, AUC 0.789) and its ceiling is 0.67 (deck variance 273 against 76 late).

The ruler is now the league (`docs/LEAGUE.md`, results in `docs/LEAGUE_RESULTS.md`): the **value alone swings ~30 win-rate
points**, the mirror gives a 3.5-point seat bias, the ensemble members are interchangeable, and a bundle cannot be played
head-to-head across commits (its flags/classes differ; one process per bundle against a fixed reference).

The corpus is a **narrow optimum**: 2 000 games of the same corpus score 8.7 % against the 20 000-game champion, two
different added corpora cost 80-86 %, and 8 epochs cost 93 % - while the validation AUC/R2 never predicted the strength
(five pairs). At 2 000 games the current player's own games beat the old replay corpus 59.3 % [53.7, 64.7].

Open (running): a 20 000-game fresh corpus (the champion's own flags) trained as three seeds, then the equal-volume source
cell (`fresh20k` vs value_1) and the trio-vs-trio cell. Acceptance: `ml/league_accept.py`'s mirror-corrected lower bound
above 50 %.
