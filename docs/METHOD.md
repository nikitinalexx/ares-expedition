# METHOD — the errors we paid for, and the rules that prevent them

This file exists because of one specific mistake, made repeatedly over weeks, that made a whole ledger of results say the opposite of
what it measured. Read it before designing an experiment. Every rule below is tied to a measurement in `docs/archive/RESULTS.md`.

## 1. The error, named precisely

> **A treatment that changes BEHAVIOUR without changing the TRAINING DATA is a statement about the current player, not about the thing
> being tried.**

The instance that exposed it (20/11): we forced our phase-3 player to pick phase 1 and measured 44.25%, with a corpus that trains
25-33%. We recorded "forcing a plan does not work / that plan is bad". What it actually measured is "a player trained on one plan is
incompetent at another". The second statement is trivially true and says nothing about whether the other plan is good.

Why it is seductive: the number is real, the corpus is real, and the label ("these games were lost") is honest. Everything is honest
except the conclusion, because the games were played by an incompetent player of that plan.

## 2. Which of our own results were affected (and which were not)

Affected - they must never be quoted as evidence about the mechanism:

| row | what it actually measured |
|---|---|
| forcing a plan (`phaseBias`) -> 44.25%, its corpus trains 25-33% | a phase-3 player forced onto phase 1; never a phase-1 specialist |
| the mulligan learned from explored games -> 0 discards | random discards in games where discarding was never a plan |
| "heavy exploration -> corpus -> 21%" read as "phase diversity does not pay" | only that random single decisions destroy coherence |

Not affected, and this boundary matters for honesty: every search/target/volume/capacity experiment (2-round horizon -8, 8
determinisations -6.3, build and input playouts, the tree -1.5, margin vs 3-step TD, 5k vs 10k games, wide nets at 2k games) changed the
ESTIMATOR on the same trained player, so each is a clean statement about that player.

## 3. The rules

1. **No conclusion about a plan from games where the policy was not trained for it.** A plan is judged by a specialist that converged on
   it, nothing else. Conversely: a plan is not "bad" because our current player cannot play it.
2. **The value may not arbitrate exploration.** `V` and any search on it reject an untrained plan by construction - this is the fixed
   point, restated. Exploration at the plan level is value-blind; the value's job is to play well the plan it was trained for. (Measured
   consequence: "guided exploration" by search score gave 14%, and could not have done otherwise.)
3. **Gate on the DERIVATIVE, not the level.** A new plan's question is "is its curve still climbing" (44% -> ? after each iteration). A
   specialist that flattens below the champion is a real negative; one still rising after two iterations is not.
4. **Cost is per plan.** The value is plan-conditional, so each plan needs its own bootstrap (~2-5 iterations at 1.5-4 h). The portfolio
   ("how many plans can we own") is a budget question, not a hope.
5. **Saturation is per plan.** 500 -> 1 250 -> 5 000 games climbed 11.6% -> 30% -> 73% and stopped: that is one plan's saturation. 10 000
   games of the old plan say nothing about how much a new plan needs.

## 4. Checklist before any experiment

1. Does the treatment change the **data**, or only the **behaviour**? If only behaviour - the result is about the current player, and must
   be written as such.
2. Which player is the treatment trained for? If none, do not draw conclusions about the mechanism.
3. What is the **gate on the derivative**, and how many iterations does the mechanism get before it is judged?
4. Is the claimed effect larger than the effect of **alternating seeds**? If it is under 1.5 points, it needs 10 000 games.
5. Which existing measurement **contradicts** this hypothesis, and what would make me drop it?

## 5. Background facts these rules rest on (all measured)

- **The fixed point.** `V` estimates the futures of the current policy; the search ranks by `V`; the corpus contains only its states. So
  resolution, depth, volume and capacity amplify the same value (`docs/archive/RESULTS.md`, many rows); they do not change plans.
- **The value is policy-conditional.** My 200 MC -> +2.92 logits, the opponent's -> -2.20; the same +1 income is priced 6.5 / 9.0 / 12.1
  MC by three different corpora against the rules' ~15. There is no strategy-independent position value in this game, and no analytic
  valuation can replace one (microbe chains cannot be priced; the owner's steel example).
- **No two policies share a world.** One shifted choice changes every later draw, so "the same world for two candidates" does not exist;
  variance questions are answered by holding the policy and varying the world, differences between plans by averaging over many states.
- **10 000 games of one plan added nothing** (73.17% -> 72.72%): volume is not the lever, and the 5 000-game point is where one plan's
  corpus saturated.

## 6. Why this file is short

It contains only rules that were paid for with a wrong conclusion. Add to it when a new mistake is found - with the measurement that
exposed it, and with the boundary of what was actually shown.

## 6. The same error in a new costume: grading an alternative by an incompetent player

The behaviour-cell table of 20/11 ranked cells by the mean margin of the CURRENT player's games in them. It is the 44.25% mistake again: a
cell is a way of playing, and a player that cannot play it loses in it - so the cell "looks bad" and would be dismissed, while a
specialist trained for it could put it at the top. Worse, the descriptor is built from the score composition, which is an outcome, so the
cell assignment itself changes with competence.

**The rule:** no alternative is ranked by the results of a player whose competence at that alternative is the thing in question. Alternatives
are ranked by a specialist trained for each of them, and the axis of any comparison must be an ACTION defined before the outcome (a
commitment: first phase, first card), not an outcome-derived property.

Checklist addition: *is the quantity that ranks the alternatives produced by the same player whose competence is being tested?* If yes, the
ranking is a statement about the player, not about the alternatives.

## 7. An oracle's argmax is worthless without a split sample

The audit of 400 phase decisions: an end-of-game judge, asked to pick the best phase over 8 worlds, "gained" **+7.49 points** over the value's choice -
because it picked the maximum of eight noisy estimates. Made to choose on 4 worlds and paid on the other 4, the same judge gained **-0.26 +- 0.79**.

Rule: any oracle-based label or claim must select on one set of worlds and be evaluated on a disjoint set. An in-sample maximum is not evidence; it is
the winner's curse, and here it was 7.5 points of it.

## 8. An evaluator that continues with the same policy, against the same opponent, cannot judge that policy

Found by the owner's check (21/11), in the decision audit:

* **The rollout was self-play.** `makeSeatsPlayable` only converts human seats, so in an AGENT-vs-SMART comparison both rollout seats played OUR policy. The
  "end-of-game margin" the judge reported was therefore the self-play margin - exactly the quantity V was trained on. The audit then only proves that V
  agrees with itself: the fixed point restated, not a measurement.
* **The continuation is the policy.** For a decision whose payoff needs a different continuation (a plan), a one-step rollout cannot see it by
  construction.

Rule: before believing an oracle, name (a) who plays the other seat and (b) what continuation plays our seat. If the answer is "us" and "us", the oracle
can only confirm us. The audit now takes {@code -Dares.agent.search.judgeOpponent=SMART} so the other seat is the benchmark; the continuation question
stays open for plan decisions, and any claim there must say so.

## 9. The result comes from the engine, not from the player's own trajectory

Found while measuring the shape of the NETWORK loss (21/11). The first version of the channel table read `RANKING.*.jsonl` as `breakdown[0]` = us. The corpus
records only the agent's seat, and the agent plays seat 0 in 46 of 100 games. Mixing the two seats flattened every channel (TR +1.0, resources -1.3) and
reported a 49% win rate against a true 44% - a plausible-looking table that contradicted the scorecard and would have supported the wrong conclusion.

Rule: a per-seat quantity must be oriented by the recorded seat, and the winner must be the engine's own result (`WinPointsService.ScoreBreakdown`), never
the sign of the last recorded score. A trajectory tells you how a game was going; only the engine tells you how it ended.

## 10. A critic's calibration is not its strength

Measured (21/11). The champion's critics predict a mean margin of **+24.2** in positions whose true mean is **-6.74** (their "even" point is an actual -25). Three
critics retrained on the champion's own balanced corpus fixed half of that (+9.7) and played **31.85%** against NETWORK over 1 000 games, against the old critics'
41.7% - because their ranking was worse (AUC 0.885 against 0.925).

Rule: the search compares candidates inside ONE state, where a state-wide bias cancels; what drives play is the ranking, not the level. Fix calibration where the
level is used - a displayed probability, a gate, a cross-state plan decision - and never trade ranking quality for it. The 26% the owner saw is a sigmoid of a
margin, not a probability: a display issue at least, and never evidence that the moves were wrong.

## 11. A first failure is a diagnosis, not a verdict (owner, 24/11)

The owner's instruction, and it is a rule: when something does not work on the first try, do not throw it away as "does not work".
Ask what exactly failed - the setup, the scale, the labels, the code path, a wrong unit - and what change would make it work. A
theoretical argument that it should work is a reason to look for the mistake, not to abandon the line.

Measured examples on both sides. The first policy-only throughput was 2.0 games/s, which looked like a closed door; the diagnosis
found the row log (a 4x term) and the encoder (0.6 s of CPU per game), and the same path gives 10 games/s = ~864k games/day
(rows 135/136). In contrast, "train against NETWORK" failed for a real reason - the label skew when we win ~7% of those games
(rows 86/132) - which a different row selection or a curriculum can address; the idea is not wrong in principle, the data slice
was. The difference matters: a real mechanism points at the fix, a first bad number usually does not.

## 12. Close the estimator, not the family (owner's correction, 25/11)

The mistake: the policy-gradient arm was REINFORCE with a value baseline (one epoch, no GAE, no ratio clipping) and it was
recorded as "policy gradients are neutral". The owner caught it: PPO+GAE was never built, so the family was closed by an
experiment that did not implement it. The rule that prevents the repeat: a negative result closes **exactly the algorithm that
ran**, with its objective, estimator, epochs and clipping named in the row; any untested variant of the family stays explicitly
open in the plan with its own experiment. "Policy gradient" is a family, not a measurement.

Corollary: name the variant in the same sentence as the result - "REINFORCE with a baseline, one epoch, no clip: neutral" is a
fact; "PG does not work" is a claim that silently deletes the rest of the family.

## 13. No decision is too small to measure (owner, 25/11)

The owner's correction, and it is the most expensive mistake of the project so far: I deprioritised decision types by intuition -
BUILD_PAYMENT as "no choice" (top1 0.9985), BUILD_INPUT as "unstable", discards/sells/mulligans as "small". The coverage matrix
(row 145) measured the opposite: the search changes **90% of discards, 70% of last-round sells, 61% of mulligans, 52% of build
inputs and 25% of payments**. Each ignored type is a loss on every decision of every cycle, and those losses compound into the gap
between a mediocre player and a first-class one.

The rule: a decision type may be excluded only by a **measured** result on that type (like PICK_PHASE at -8 and -22), never by a
judgement of importance. The scheduler for coverage is the matrix: frequency x teacher disagreement x measured delta. "This action
does not matter" is a hypothesis, and the ledger must show the experiment that tested it.

## 14. The default hypothesis for a negative result is my pipeline (owner, 25/11)

The repeated failure: a mechanism produces a bad number and the row closes the **mechanism** ("the phase search does not work",
"PG is neutral", "coverage does not pay"), when the implementation was the thing that was wrong. The owner's correction: reach
for the pipeline first, not for the verdict.

Before a row may say "negative", it must list these checks and their results:
1. **Teacher signal**: is the label better than noise on this type? Held-out AUC with the split by game (the 0.975 mulligan AUC was
   train-row leakage; the honest number was 0.51).
2. **Evaluation state**: is V read on the distribution it was trained on? A mid-turn afterstate is not a decision state - use
   `playout`/`horizon`/`projectBuilds` before judging the search.
3. **Inputs**: does the observation carry the information the decision needs? The card critics are trained with the hand-identity
   block masked, so hand-dependent menus are undecidable for them by construction.
4. **Objective**: is the estimator the one that was intended (REINFORCE vs PPO+GAE; behaviour ratio vs exploration share)?
5. **Control**: is there a same-corpus control separating data volume from the change (the ablation's core arm ruled volume out)?
6. **Code path**: does the flag actually cover the type (search support, per-type critic, phase playout)?

A row that fails any check is `OPEN (implementation)`, not `CLOSED`. The card teacher is the model of a result that passed all six:
in-distribution states, a signal above noise, a same-budget control, and a replicated head-to-head gain.

## 15. Every bundle passes a behavioral sanity before it is judged (owner, 25/11)

What happened: the junkGate loop produced three bundles that played **68% vs RANDOM** while the base played 95.5%, and it kept
running because the only gate was the relative `kept=False` on the head-to-head. The owner saw the abnormal win rate before I did.
A weight diff would not have caught it (relL2 0.02-0.09, untrained heads byte-identical): the breakage is **behavioral**, and small
weight moves flip many decisions.

The rule, implemented in the loop and in `ml/bundle_diff.py`:
1. after every training, play **200 games vs RANDOM** (10 s). The candidate must be within 5 points of the base's own sanity;
   otherwise `ALERT` and **stop the loop** - a broken step is not a "rollback", it is a bug to inspect;
2. print the per-head `relL2` against the parent and require **untrained heads to be byte-identical**; a large move in a
   noisy-label head is the usual suspect;
3. never let a loop run unattended past an abnormal step: an alert stops it and the next wake reads the log.

This is the cheap complement to the METHOD-14 triage: the triage decides whether a *mechanism* is closed; the sanity gate decides
whether a *bundle* may be evaluated at all.

## 16. The evaluation config is the deployment config (owner, 25/11)

The failure of the day: the whole junk1 line was evaluated with `search.types=BUILD_CARD,DRAFT_CARDS`, while the champion is
deployed with **13 types** (`PICK_PHASE`, pairs, phasePlayout, playout, junkGate). The 43.18% was therefore a policy-only number
compared against a search-everywhere champion, and the empty phase 3 came from that: with no PICK_PHASE in the search, the phase
was the policy's argmax - a habit cemented by the distillation corpus - instead of the value projection the champion uses (the
owner's test: phase 3 leaves V unchanged, phase 5 with two cards raises it, so V picks 5).

Three configurations exist and every number must carry its label:
1. **generation** - the narrow search used to produce a teacher corpus (cost-saving, never a product number);
2. **deployment** - the full search of the champion, the ONLY source of product numbers and head-to-head claims;
3. **ablation** - search off on the measured types, used ONLY to attribute the policy's contribution.

The rule: never compare a number from one configuration with a number from another, and state the configuration in the same
sentence as the result. A policy that looks good under (1) or (3) is not a player until it is measured under (2).

## 17. A corpus generated by the search is not a teacher for the critic (26/11, measured)

The whole point of §16 is to generate *policies* on the deployment distribution. Applying the same rule to the *critic*
broke it: a 20 000-game corpus recorded with the full 13-type search, fed to the champion's own training recipe, gave a
critic that played **29.65% [26.9, 32.6]** against NETWORK, while a three-seed critic trained the same way on search-free
policy play played **45.8% [43.6, 48.0]** on the current build (the "51.6" originally quoted for that arm did not
reproduce — §20). Two critics, nearly the same held-out AUC (0.909 vs 0.923) and a normal phase profile.

The reason is structural: in a search corpus every recorded action is the argmax of the very critic that generated it, so
the rows encode *that critic's ranking*, not what wins. A policy corpus contains the player's own heterogeneous choices
and their real outcomes, which is the only thing that teaches "this action was worse". The self-training trap AGENTS.md
warns about (coverage decays silently) is one level up from where it was recorded.

Rule: before training any evaluator, read the generator's flags. If the corpus was produced by the thing the evaluator
will judge (a search corpus for a search critic, a distilled policy for a policy), the data is a fixed point, not a
teacher. Exploration (`ares.agent.explore`, `.explore.guided`) is what restores the counterfactuals.

## 18. An evaluation tool without a split silently reports the training score (26/11)

`ml/value_auc.py` reads whatever corpus it is pointed at and ranks all rows: pointed at the corpus the critic was trained
on, it reports **in-sample** AUC. That produced a confident, wrong claim ("0.960 vs 0.923, the new critic is much better
calibrated") which cost a night, when the trainer's own held-out number for the same model was **0.9087** — *below* the
thing it was said to beat. Every offline metric must state whether its rows were in training. The trainer's val split is
the honest number; a second corpus is the honest transfer number.

## 19. The critic ensemble is a random variable, not a configuration (26/11, measured)

Four trios of nets trained by the same command on the same corpus, in the same player against NETWORK, scored **51.6,
46.75, 43.3 and 43.3** — 8.3 points between the best and the worst, about five standard errors, with identical held-out
metrics (R² 0.643-0.652, AUC 0.928-0.930). One net alone is worse again (40.6). So the seed is a lever of the same size
as the mechanisms we spend nights on, and nothing we print at training time predicts it.

Two rules follow. **Report a critic's number as a distribution over at least two or three trios**, never as one trio's
measurement: on the current build the trios span 42.2-50.9 with the shipped trio at 45.8 (§20 explains why the older
"51.6" cannot be used as the level), and quoting one trio is the same error as quoting a training AUC as a test AUC. And
**compare critics by changing one member of a fixed pair** (paired design), because a whole-trio swap carries ±6-8 points
of composition noise and will "discover" mechanisms that are only the draw.

## 20. A number without its command is not a measurement (26/11, measured)

The 25/11 rows recorded "51.1% and 51.6% against NETWORK" for the product bundle. On 26/11 the very commit whose message
contains "51.6% at 1000" (`7fad786`) was rebuilt in a separate worktree and re-measured: **42.9% [38.6, 47.3] at 500**,
with the same policy, the same ensemble and the same triple; the current build gives **45.8% [43.6, 48.0] at 2000**, and
two other bundles give 46.6 and 46.9. Nothing in the engine moved the level down — the earlier number simply cannot be
reproduced, and because the commands were never stored, nobody can say what differed.

So every recorded result must carry the exact configuration that produced it. `SelfPlayMain` now prints all `-Dares.*`
properties and the arguments as `[CONFIG]` lines before any work starts, and a ledger row must copy that block (or a hash
of it) next to the number. A result whose configuration is unknown is a memory, not a measurement, and it will sooner or
later be quoted against a build it never ran on — which is exactly what happened to the product's 51%.

## 21. Before a long corpus, run the smallest corpus that exercises the new thing (27/11)

A 20 000-game league corpus (4.9 h) was spent to discover two facts that were available in forty minutes:

- **(a) Dead heads.** `PICK_PHASE` and `MULLIGAN` are decided at deployment by dedicated critics, so the policy's heads for
  them never steer the player — yet they dominated the weighted metric (`MULLIGAN` alone moved −0.146; the "all heads"
  delta was −0.0168 against −0.0062 on the live heads).
- **(b) The instrument and the objective must match.** Agreement with the teacher is a *distillation* metric (CE). A PPO
  step optimises the outcome and may legitimately move *against* the teacher where the teacher lost, so a falling agreement
  is not a failed PPO step; the critic-free head-to-head (`ml/agree.py` is a diagnostic there, not a verdict) is.

Rules to run before any corpus bigger than ~2 000 games:

1. **List the live heads from the code**, not from intuition: which decision types does the *deployed* player actually ask
   the policy about? Anything overridden by a dedicated critic (`valueModel.phase`, `valueModel.mulligan`) or by the
   search's own ranking is dead weight for a policy objective, in training and in the metric alike.
2. **Compute the metric's composition** on the small corpus: which types contribute how many rows to the weighted average.
   A metric dominated by rows of menus the player never asks about is not a metric.
3. **Match the instrument to the objective**: CE → agreement; PPO → head-to-head; both → the noise floor first (2 000-game
   measurement SD is 1.28, so a 2 000-game difference is ±3.5).
4. Only then scale.

## 21a. Corpus parameters come from a one-minute probe, not from habit (27/11)

The 100k random run was launched with `--max-rows-per-game-type 8` because "a game is ~1.8 MB", without decomposing
that number. The decomposition, measured afterwards: **the state is 2.5 KB of a row and the candidate block is 14-34 KB**
(65 candidates x 270 features for `SELL_CARDS`), so the cap was a consequence of the format, not a statistical choice —
and a value-only record would have carried **8x more states for the same disk**.

The rule is METHOD 21 applied to the corpus itself: before any run longer than a few minutes, run ~40 games with
`--max-rows-per-game-type 0`, read the per-type record sizes and counts, and derive the cap from that. Thirty-five
seconds would have answered it. A parameter that determines what the corpus contains is an experiment of its own.


## 22. The lever is behavioural variation, not volume (owner, 27/11)

The loop `V -> play -> V` has a fixed point that has nothing to do with how much data it sees. Once every player in the
corpus is the same V-greedy player, the corpus stops containing the counterfactual "what if we had played differently
here", and no number of extra games adds it: more games only add more points on the same manifold. That is what the
20k/80k comparison (48.9 vs 43.3) and the flat league/PPO steps measured, and it is the owner's point in his own words:
*"all players use the same price of a resource, the same knowledge of a card, so they play the same way and V cannot grow."*

So the lever is **variation of our own behaviour**, injected on purpose. Two rules follow from the measurements:

1. **The unit of exploration must be a style, not a decision.** A per-decision exploration changes a 1-2 point difference
   that sits inside a 24-point outcome noise, so it is invisible (and 25% uniform exploration measured *worse*, 43.7).
   A style is a systematic bias over a whole game, so its effect aggregates over ~25 decisions and is measurable at game
   level: 4 000 games give ±1.6, enough for a 3-5 point style effect. The owner's "make it behave in a new way in
   different places" is exactly this, and it must be at the level of a player, not a move.
2. **A style is a probe, not a rule.** Its gain counts only if it *survives with the style removed*: retrain V on the
   style's corpus, then play the unbiased player again. If the gain survives, V learned a price; if it does not, we
   learned a rule about how to play, which is not allowed into the product. This is the honesty gate that lets us use
   biased probes without smuggling hand rules in.

This also retires the "find a stronger teacher" idea for good (owner, 27/11): a human's games are just another sample of
one behaviour, and imitation of them has the same weakness as imitation of NETWORK. A behaviour is useful only when it is
*different from the current player and measurably better*, and that is a property to be measured, not a person to be found.
The first probes should be aimed at a measured bias, not at intuition: the shipped critic prices cards at +0.093 against
their printed points (L208), so "points over income" is the first style to run against the champion.

## 23. Generalisation is the mechanism; test it by holding a card out (owner, 27/11)

No model sees all combinations and none needs to — a credit score never sees all customer profiles. The mechanism is
interpolation from shared features, so the real question is not "how many combinations were covered" but **"does the
representation make similar things similar"**. Two rules follow.

1. **Coverage of combinations is not a goal.** In one state a 10-card hand and a 40-card table hold 1 225 pairs and
   19 600 triples (L210); the catalogue holds 3.2M triples. Enumerating them is impossible and unnecessary. What matters
   is whether the interactions are expressible in the basis — and in this game most are *count-based* ("income per tag =
   k x tag count"), which collapses into a product of counts rather than a pair of identities.
2. **Test generalisation the way a credit model is tested: out of sample by card.** Hold a card's bits out of training
   and predict its value from its mechanics. If it predicts, generalisation works and volume is not the issue. If it does
   not, the basis is identity-based (268 one-hot bits, no printed points in the critic's input, L208) and no number of
   games will fix it.

This is also why "the corpus has 88 observations for the median card pair" (L210) is not by itself an indictment: a
credit model does not need 600 examples of every profile either. It is an indictment **only if** the basis cannot share
across the family — and that is exactly what the leave-one-card-out check measures.

## 24. Measure a component with its value switched off before building on it (owner, 27/11)

The clean-room line was built on the product's decision pipeline (`AgentDecisionService` + one-ply search) on the
assumption that a component carrying a 48.9% champion was validated. It was not: **nobody had measured what it does when
the value only breaks ties.** With every choice uniform random it scored **50.5 points against the legacy RANDOM's 70.8
and won 10.5%** — the pipeline, not the data, was the thing that could not play.

The trained critic, the policy and the search had been masking three defects: the random fallback stopped whenever the
menu offered a stop, the mulligan discarded cards the reference seat keeps, and the simulated build resolved its
placement/payment with "the first menu entry". The very first experiment on top of it then measured those defects and
was read as "random play cannot bootstrap a value" — a statement about the data that was really a statement about the
component.

Rule: **before an experiment is designed on a component, run it with its learned part disabled and compare the null
behaviour to the reference.** If the null is not comparable (a factor, not a few points), the component is not a
foundation; fix and re-measure the null first. This is METHOD 21 applied to the player rather than to the corpus.

## 25. Never infer "this action does not pay" from the critic's prices — force it and measure (27/11)

Half a session went into the conclusion "cards do not pay", inferred from the critic's own price list (money +0.30
points per MC, a card on the table +0.38 — so a 10 MC card is a loss). The owner's test was one flag and five minutes:
forcing the build raised the same player from **18.8 % to 57.5 %** against RANDOM, and with the gate open the critic's
card choice was worth **+33.6 points** over a random one. The prices were the thing under test, not the evidence.

1. **If a decision can be forced, force it and measure the outcome.** A behavioural A/B is the only evidence about
   whether an action pays; a critic's derivative is a hypothesis about it.
2. **An inconsistency in the price list is a defect of the estimator, not a fact about the action.** "Money is worth
   0.30 and the card it buys 0.38" said the critic was mis-calibrated at that boundary. The owner said so first, and
   the measurement agreed with him.
3. **Use the flags that already exist as arms before building a corpus.** `mustBuild`, `buildChoice`, `inputs`,
   `noStandard` were all written and none of them was run as a causal arm until the very end.
4. **A delayed-return action needs its gate open by default.** The payment is immediate and the return arrives later,
   so any one-step comparison systematically says stop. The value's job there is *which* action, not *whether*.

## 26. The deck shifts: a counterfactual must share the WORLD and average over draws (28/11)

A snapshot is a full copy of the game, including the current deck order, the opponent's hand and the unrevealed
rewards. A decision changes **when and how many** cards are drawn, so the subsequent draw sequence shifts. **That shift
is not noise: it is part of the causal effect of the action** - the action changes which cards you will see. Never
"fix" it by forcing the same cards to appear at the same positions; that is an intervention the rules do not allow, and
it measures a different game.

What must be held fixed is the **world**, not the draw:

1. Both counterfactual arms are played in the same determinised world (same deck order, opponent hand, unrevealed
   rewards): common random numbers, one seed per world shared by the arms.
2. One fork per state is a single sample of the order, and the order dominates the margin. Average over K worlds
   (K >= 2, 4 preferred) and over many states; the target is `E[outcome | s]`.
3. The paired difference **within a world** is the action's effect; the average over worlds is what the value learns.

Measured (L258): an unpaired comparison (the greedy arm reshuffled, the original played the actual deck) gave +6.35 at
20 states and +1.51 at 700; the paired K=2 at 100 states gave **-4.52**. The sign flipped: the earlier positive was
the world, not the action. `--mode relabel --worlds K` now shares the seeds between the arms.

Consequence for the loop: never compare an arm that plays the real deck with an arm that plays a re-sampled one. And
when the current policy's action is not better than a random one, `V(s)` of that policy cannot teach the search to
prefer the better action - use per-action `Q(s,a)` labels over the candidates, in the same worlds.

**Corollary (owner's question, 29/11): a common seed is not a paired test of two whole games.** Two arms that make a
different decision consume the deck differently from that point on; the futures are different worlds, and forcing the
same cards to appear would be the illegal intervention above. A seed is a **block**: it makes the opening world common,
so the deck/corporation luck cancels when several opponents or arms are compared *within* it, and it makes the game
replayable. The interval is over distinct worlds (cluster bootstrap), not over games. Pairing belongs to the single
decision (one fork, K worlds, one continuation); a whole-game claim is a difference of means, stratified by block.






## 27. Every change of the plan gets an independent critic (owner, 29/11)

Any conclusion that changes the plan is followed by a review from an independent agent **before** the next experiment.
The review is adversarial by instruction ("find the holes, do not approve"), it checks the owner's rules (no NETWORK as
source or daily ruler; the corpus audit; the degeneracy profile; one variable at a time; a component measured with its
value off), and its findings are recorded with the accepted/rejected points. A plan that has not been reviewed is a
proposal, not the plan. If the review says the plan is not executable (a flag that does not exist, a confound, a
missing controller), the instrument is fixed first: a long run on an unexecutable plan is the most expensive mistake we
can make. This rule was paid for on 29/11: the first "the product beats the line" plan named a per-seat `rank` flag
that did not exist and a C1 arm the ledger had already measured as worse.

## 28. A direction is closed only by the critic's verdict (owner, 29/11)

The agent measures and reports; the critic closes. A closure - "no mechanism", "does not add", "the line is dead" - is a
plan change of the same weight as a new experiment, and METHOD 14 says the default hypothesis for a negative is the
pipeline. So the agent prepares a **closure dossier** and an independent, adversarial reviewer rules on it.

The dossier must contain:
1. the exact config and flags, the players and models, the sample, and the seed/block policy;
2. the estimate with its interval (clustered where the design requires it) and the controls: the same-action control,
   the value/prior-off arm, and the instrument's own noise floor;
3. what was varied and what was held fixed - the one-variable statement;
4. the alternative explanations, and the six METHOD-14 checks (teacher signal, evaluation state, inputs, objective,
   control, code path) with their results;
5. the power: what effect the design could have detected (MDE) and whether the predicted effect was inside it.

The verdict is one of: **CLOSED** (the measurement is valid and the effect is absent), **OPEN (implementation)** (the
instrument or the pipeline is suspect, fix it first), **REPEAT** (a different design is required). A silent "we move on"
is not a verdict. The ledger may not say "closed" before it. A positive result that changes the plan is still governed
by METHOD 27; this law covers the negative, the retirement and the "dead" claim.

## 29. A correction carries its own uncertainty; prefer the design that cancels the bias (01/12)

Two cells the same day taught the same lesson from both sides. On 30/11 a **borrowed** seat bias flipped three verdicts,
so the rule became "measure the mirror for the exact pair". On 01/12 the measured mirror was 500 games: its point
estimate was -3.1 points with a standard error of 2.2, and subtracting it turned 49.7 % [47.5, 51.9] into
"52.8 % [50.6, 55.0] ACCEPT". The correction's own error (4.9 points, once propagated) was larger than the effect.

So:
1. **Subtracting an estimate adds its variance.** A corrected interval is `estimate - correction +- 1.96 * sqrt(se_est^2
   + se_corr^2)`, never `estimate - correction` with the estimate's interval. If the correction is noisier than the
   effect, the cell cannot see the effect and must say so.
2. **Prefer the design that cancels the bias to the one that estimates it.** The A/B swap (the candidate plays both
   seats, the two readings are averaged) removes the seat effect by construction, costs the same games as a duel plus a
   mirror of comparable size, and halves the interval. The measured mirror survives only as a diagnostic.
3. **The same arithmetic is imported, never copied.** `bundle_accept.swapped` is used by `bundle_accept.py` and by
   `night_loop.py`; a second copy is how the defect returns (a test asserts the identity).

## 30. A waiter is an instrument: no timeout, no verdict (owner, 05/12)

A chain waited on `C:/ares/tmp/engine_vs_exploiter/verdict.json`, whose producer had been killed an hour before. It would
have slept until morning: the pipeline looked alive and the log was quiet. A second chain that same night waited on a run
that had been stopped too. The error is the same class as a flag that cannot do anything - **a wait that cannot fail is a
silent no-op of the queue**, and it costs the night rather than a cell.

The check is `ml/wait_for.py` (tests: `ml/tests/test_wait_for.py`): a marker is accepted only when it parses and carries
the expected keys; a producer log untouched for `stale_minutes` fails the wait immediately; a deadline fails it instead of
sleeping. Chained waiters pass no producer (a waiting chain writes nothing by design) and rely on the deadline.

    from wait_for import wait
    verdict = wait("C:/ares/tmp/x/verdict.json", minutes=240, producer="C:/ares/tmp/x.log", keys=("verdict",))

## 31. A probe says what a weight IS; only a causal arm says which DIRECTION is right (10/12)

The Austellar item ran the whole ladder in one day and the last rung reversed the first three. A natural experiment read
**+8.25** for taking the corporation (95 offers, +-14.91, L629). A probe read the deployed aggregate pricing the commitment at
**-0.28 points** where the rules say an option "can only pay" non-negatively (L630/L633). A data intervention - repeating each
cue row without the cue, the same label - moved that price to **+0.52** with val AUC/R2 unchanged (L631/L632). Then the paired
arm, the same 1 200 seeded deals played twice with the pick forced on every offer, said forcing costs **-11.71 points on the
offers** (95 % CI [-20.50, -2.91], L634). The weight was right and the rule-shaped inference was wrong.

1. **An action's entailment carries the action's opportunity cost.** The token marks "I took Austellar", so its price includes
   the corporation slot it replaced. "The option can only pay" is a statement about the payoff, not about the choice.
2. **Selection is what a natural corpus measures.** The games that chose the corporation were the better games; the paired arm
   removes the selection by construction (the same deals, the same offers), which is why it is the only rung that decides.
3. **The instrument order, for any cue or lever: paired arm first, probe second.** `ml/austellar_paired.py` joins two runs by
   the DEAL (the mulligan hand), because the logged `game` id is a creation-order counter and a uid join finds nothing; it
   requires the offer sets to be identical and prints the take rates, the discordant table and the paired margins.
   `ml/critic_probe.py` then explains a weight, per member and on the aggregate the search actually reads (a median of weights
   is not the weight of the median - L633).
4. **The twin augmentation is for cues the player does NOT choose** (the opponent's state, a card's delay). For a cue that is
   the entailment of a chosen action it deletes exactly the part that matters, and a candidate built on it is refused before its
   cells (L634, `D:/ares/bundles/2026-12-10_twins/NOTES.md`).
5. **A direction that a probe suggests is a hypothesis until the arm signs it.** The check that keeps this executable: a cue
   change is accepted on the paired arm - take rate AND margin - and the probe's reading is recorded as an explanation, never as
   a licence.

## 32. The SHAPE of a comparison is a variable (11/12)

The owner's question after the layout block was blunt: "you are struggling - launch the critic". The critic's review found that most of
what I had reported for two days was not a property of the bricks but of the COMPARISON'S SHAPE, and every gap it found has an
executable check now:

1. **The number of ensemble members is part of the treatment.** Twenty cells compared a TWO-member candidate with a THREE-member base
   and read the difference as brick quality - and a mean of N members is a different estimator for every N. The check: `cell_design`
   refuses a pair whose value ensembles have different member counts unless the declaration says `member_count_differs`, and the test
   is `ml/tests/test_cell_design_shape.py` (three cases).
2. **A mirror at parity is transductive; a level is not.** `2026-12-11_abl_T12` read **50.00 %** against the base and **62.65 %**
   against NETWORK (L658) - one shape says "no worse", the other says "four points worse". The check: `curriculum_accept` prints a
   TWO-TIER verdict - `candidate` (the mirror cells) and `deployable` (only with `--anchor-games`, the level cell against NETWORK and
   the champion's 66.6).
3. **A critic's quality is only comparable on the same FOREIGN pack.** AUCs from different corpora were used as a quality claim while
   the ledger said they are not a comparison, and a model on its own training corpus reads its leakage (curr8sp's own member 0.789 R2
   against the base's 0.641). The check: `ml/common_pack_score.py --pack P --models ...` scores every model on one pack's rows; on the
   foreign `curr11cond` the base reads 0.663/0.624/0.603 and the fresh 0.604/0.586/0.581.
4. **A corpus's recipe is recorded, not remembered.** `curr11cond` was written down as "the champion's conditional plan world" while it
   was that world ALONE at 7.5k games, and `planmix` was the world MERGED with 20k own-play games. The check: `gen_corpus` writes
   `recipe.json` into the corpus (every generator flag), and `pack_dataset` copies it into the pack's manifest; a pack without one
   warns loudly.
5. **One writer per output directory.** Two JVMs were alive on one corpus dir, which is the chunk-rename race the record already paid
   for. The check: `gen_corpus` takes a pid lock (`.run.lock`) BEFORE the resume decision, refuses a live owner and clears a stale one -
   both behaviours tested.
6. **Where a brick came from is a hash, not a name.** The claim "the base's trio is three eras, accumulated over a chain" was false:
   `2026-12-09_j117/models/value_1..3` is byte-identical to `2026-12-04_planmix/models/value_1..3` (L656). The check:
   `ml/brick_lineage.py` prints every member's `weightsSha256` across bundles and the groups that share content.

The lesson is METHOD 14's, applied to shapes rather than to flags: a comparison that differs from its control in an undeclared way is
not a comparison, and the fix is a guard that REFUSES the cell, not a sentence in a review.

## 33. The ESTIMATOR's shape is part of the treatment (11/12)

Three times in two days, a difference in the *shape of the estimator* was read as a difference in its inputs:

1. **The ensemble's member count**: a two-member candidate against a three-member base (METHOD 32.1).
2. **The ensemble's actual members**: a helper truncated every ensemble to its first three, so a four-member bundle played the
   base against itself (L659) - the cells read exactly 50.00 % three times and nobody looked.
3. **The network's WIDTH**: every 1260 value member in the record was trained at `hidden [256,128]` (the trainer's default) while
   the champion's trio is `[512,256]`, so "a fresh trio costs ~14.6 points of R2" was measured across a quarter-size net (L665).
   Measured properly the width explains **nothing** (L666) - which is the point: the claim could not be settled until the shape
   was held fixed, and the answer changed the next step from "the brick is weak" to "the corpus is small".

What this law costs and what it fixes:

- **A default must be the deployed shape.** `train_value` now defaults to `[512,256]`, the champion's width; a member trained
  without the flag is no longer silently quarter-size (L665).
- **Every shape difference is DECLARED or REFUSED, in the tool.** `cell_design` refuses a cell whose two sides differ in member
  count or network width unless the declaration says so (`member_count_differs`, `capacity_differs`), with six cases in
  `ml/tests/test_cell_design_shape.py`; `common_pack_score` refuses a comparison of different widths unless `--capacity-differs`.
- **A gain is not a gain until the shape is held.** The same rule as METHOD 14 for flags: if two runs differ in the number of
  members, the width, the mask or the row cap, the difference is a property of the comparison, not of the idea.
- **The other shapes to name before a cell**: the training mask (`--drop-prefix`), the row cap, the scale of the target `clip`, the
  epoch count and best-epoch (a big net on small data peaks at epoch 1 and then decays - L666), and the corpus' own recipe
  (`recipe.json`, METHOD 32.4).
- **A merge writes as much as its inputs.** `pack_merge` filled a 47 GiB disk to 0.1 GiB and died mid-type, leaving a half-written
  pack that had to be deleted by hand; it now refuses before writing when the inputs do not fit with a 10 % margin and deletes a
  partial output. A runner that fills the disk destroys the evidence of its own failure.

The lesson in one line: **before asking what a brick learned, ask what was held fixed** - and if the answer is not in the tool, the
tool is the work.

## 34. The disk is never the constraint until it has been audited (owner, 11/12)

C: held **~200 GiB free** before this work. It held 38 GiB tonight, and `C:/ares/pack` + `D:/ares/pack` hold **186 GiB of packs**
between them (`C:` 169.6, `D:` 16.6 after tonight's deletions). The owner's rule, and it is a rule about HOW to react, not only
about space:

- **When a run refuses for space, the FIRST action is `py -3 ml/disk_audit.py` and a deletion per its classes** - never a smaller
  experiment. Tonight a 12 000-game corpus was cut to 8 000 "because of the disk" while **12.7 GiB of EXPERIMENT packs sat
  undeleted on D:**, and the audit had *printed them as deleted*.
- **A deletion must PROVE it happened.** `--delete-packs` printed "deleted experiment policy_it7" while the 5.8 GiB stayed on D: -
  the helper that resolves the pack's root existed but the call still used the hard-coded `C:` root, and `rmtree(ignore_errors=True)`
  swallowed the failure. `delete_pack` now resolves the pack's OWN root, removes it without `ignore_errors`, and **fails if the
  directory is still there**; five tests pin it, including "the deletion actually removes a pack from the second root".
- **The audit scans every root** (`C:/ares/pack` and `D:/ares/pack`) and reports where things are; a pack written to another
  volume is not outside the rule.
- **D: is cold storage, not a workspace (owner, 10/12, repeated 11/12)**: its throughput is too low, so every NEW corpus, pack,
  training run and cell writes to **C:** (the SSD). Existing bundles on D: stay; deletions there are allowed; nothing new is
  created there, and D: having 400 GiB free is never a reason to write to it - when C: is short, delete per the classes.
- **The classes stay**: a pack is PROVENANCE (a brick of a frozen bundle was trained on it), PINNED (a ruler), or EXPERIMENT (its
  finding lives in the ledger; it goes). A MIX dies the moment the member it trained exists.
- **The number is recorded**: a failed 48 GiB merge filled C: to **0.1 GiB** and killed the tool that was diagnosing it. Every
  runner that writes more than a gigabyte must check free space BEFORE writing (`pack_merge` does; `gen_corpus` does).

The lesson in one line: **a full disk is a claim about the filesystem, and a claim is checked before it is believed** - especially
when printed by a tool I wrote.
