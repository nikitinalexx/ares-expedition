# MINIMAL VALUE — everything needed to build the first working critic

Written 27/11 after a session in which the owner had to argue for half an evening that VALUE works. It does. This file
exists so that no future agent repeats the detour: **these are the measured prerequisites, the recipe, and the traps**,
in the order they must be applied.

Read `docs/DECISIONS.md` for the per-decision specification and `docs/METHOD.md` 24-25 for the process rules. This file
is the shortest path to a critic that plays.

## 1. What it is

`V(s)` = expected final margin from the state `s`, trained on the games of **any two players** (random, heuristic, or
our own). It is not a policy: a decision is `argmax_candidate V(afterstate)` against `V(stop)`. The owner's axiom,
confirmed by measurement: the games of two random players already contain a clear per-card signal (a net trained on
10 000 of them reaches AUC 0.80 and beats RANDOM 55.8 %).

## 2. The measured numbers (first iteration, do not re-derive)

| fact | number |
|---|---|
| V from 20 000 random self-play games (same pipeline) | R² 0.55, AUC 0.86 |
| player with the build gate decided by V | **18.8 %** vs RANDOM |
| the same player with the gate **open** (`mustBuild`) | **57.5 %** [53.1, 61.8] vs RANDOM |
| the same, gate open but the card chosen **randomly** | 23.9 % [20.4, 27.8] — so the card ranking is worth **+33.6** |
| seed lottery, same data and recipe, 3 seeds | 14.0 / 15.4 / 18.8 % at 500 games |
| phase comparison by label vs playout | uniform 20/20/20/20/20 vs +5.9 for the playout |
| a blue card on the table (regression with controls) | +0.95 points in the random corpus, +0.58 when everything is built |
| price list of the critic (margin points) | 1 MC +0.30, 1 VP +0.33, 1 income +3.5, a card +0.26…0.39 |

## 3. The pipeline prerequisites (each one measured)

1. **The hand is visible.** A hand-blind critic cannot price a card in hand, and its build gate closes by construction.
2. **The afterstate is real.** A simulated build must apply payment and inputs, with the engine's placement heuristic
   (a stopgap until the nested `argmax` of DECISIONS law 6 exists). Otherwise the value judges a card placed on the
   first legal cell and every card looks worthless.
3. **Honesty.** Every projection runs in a determinised world (opponent's hand and corporations, both decks, unrevealed
   ocean rewards), with one seed per decision, shared by all candidates. Never read the real deck.
4. **The reference's guards.** No voluntary selling (a money-pricing critic liquidates the hand: 42.6 sales a game, 45
   points against 69). No mulligan discards (the reference seat keeps its hand). Both are opt-out flags.
5. **Phases need a projection.** Comparing the state one label apart is a coin flip; `phasePlayout` is the only phase
   mechanism measured to pay (+5.9).

## 4. The corpus

```
AGENT_R:AGENT_R, 20 000 games, --max-rows-per-game-type 8
```

`AGENT_R` is the agent's own decision pipeline with a uniform choice — the same observation and menu the player will use.
The legacy `RANDOM` seat cannot be used: it does not log agent rows, and its menus differ.

- 20k games ≈ **1 minute** on the NVMe disk (measured 339 games/s), 1.3M rows, 22 GB raw → 3.2 GB packed.
- 8 rows per type (66 rows per game) because a row is 2.5 KB of state and 14-34 KB of candidate padding; the pack keeps
  the state only.
- **Chunk size follows the rows per game**: the runner holds a whole chunk in memory before writing. 5 000 games at 66
  rows is ~13 GB and survives `-Xmx12g`; with afterstates on (~150 rows per game) the same chunk is ~21 GB and the JVM
  dies with **OUT OF MEMORY (exit 6)** at game 4 654. With afterstates use `--games-per-chunk 1000` and `-Xmx20g`.
- Pack, verify the manifest, then delete the raw.

## 5. The training

```
py -3 ml/train_value.py --packed <pack> --out <dir> \
  --target margin --epochs 6 --hidden 512,256 --batch 256 --lr 1e-3
```

- Target **margin** (the teacher), acceptance **win rate** (the objective). Outcome as a target measured the same or
  worse as a player (13.4 % vs 13.0 % on the same corpus).
- The best epoch is usually 1-2; later epochs overfit without changing the player.
- R² 0.55 and AUC 0.86 are normal for the first iteration. **Do not judge the player by these numbers** — two critics
  with the same accuracy (R² 0.727 vs 0.720) played 13.0 % and 18.8 %.

## 6. The player

```
-Dares.agent.sell=false -Dares.agent.mulligan=false
-Dares.agent.search=oneply -Dares.agent.search.symmetric=true
-Dares.agent.search.determinize=true -Dares.agent.search.determinizeSamples=1
-Dares.agent.search.phasePlayout=true
-Dares.agent.search.mustBuild=true
-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,
    DISCARD_CARDS,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN
-Dares.agent.valueModel=<dir>
```

**`mustBuild` is the first-iteration rule, not a property of VALUE.** The payment for a card is immediate and its return
arrives later, so a one-step comparison always says stop; measured, forcing the build is worth +38.7 points against
RANDOM, while a projection (`projectBuilds`) does not fix it (14.5 %). But against SMART the same player is **8 %**: the
rule works only while the opponent is weak and the value cannot judge a build by itself. It must be removed once the
critic prices builds — it is a bootstrap, not a doctrine.

## 7. The measurement protocol

1. **500 games vs RANDOM** as a screen. The noise is ±1.6–2.5 points, so a difference below 4 points is not a signal.
2. **The seed lottery is 5 points.** Three seeds of the same recipe measured 14.0 / 15.4 / 18.8. Never compare two
   single models and call the difference an effect; use three seeds or an ensemble (16.0 % [13.9, 18.4]).
3. **4000 games** for any verdict, and replicate on a second half.
4. **Never measure the first iteration against SMART or NETWORK.** It is dumb by construction; the point of iteration 1
   is that the mechanism works (the value ranks cards above chance), not that it is strong.

## 8. The traps that cost this session (in order of cost)

1. **Judging the action by the critic's prices.** The price list said "cards do not pay" and that was accepted for hours.
   The critic's derivative is a hypothesis; forcing the decision is the measurement (METHOD 25).
2. **Building on a component whose null was never measured.** Our pipeline with random choices scored 10.5 % against the
   legacy random's 89.5 %: the pipeline, not the data, could not play (METHOD 24).
3. **A stub inside the simulation.** The build resolved placement with the first menu entry, so every card with inputs
   looked worthless — and the whole line concluded "cards do not pay".
4. **Banning the paid standard projects** (to force money into cards) removed the game's clock: 40-89 rounds, margins to
   ±2262, training R² −13. Any probe that changes money flows must preserve the terraforming clock.
5. **Training on a corpus with pathological labels.** Check the label's variance before training: sd 59 against a normal
   9 means the corpus is broken, not that the model is.
6. **Comparing single models.** The seed lottery is larger than most effects measured in this project.

## 9. Acceptance of a "minimal VALUE"

A first critic is accepted when, on the same pipeline:

1. it beats **RANDOM** at 4000 games with a CI that excludes 0.5, and
2. with the build gate open, its **card choice beats a random card choice** by at least 10 points at 2000 games
   (measured: +33.6).

Nothing else is required at iteration 1. Strength against SMART/NETWORK is a later question, answered by the loop, not
by the first critic.

## 10. What must NOT be done

- No hand-coded rules for learnable decisions (a probe that is a *rule* must be removed and its gain re-measured
  without it — METHOD 22).
- No voluntary selling, no mulligan discards, no standard-project bans that stop the clock.
- No comparing to the legacy RANDOM as if it were the same player.
- No conclusion about an action from the critic's prices.
- No single-seed conclusions.
