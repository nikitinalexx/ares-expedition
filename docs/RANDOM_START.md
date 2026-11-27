# RANDOM START — the clean-room line (owner, 27/11)

Purpose: start from a **random player**, not from NETWORK and not from the current champion, and build strength by the
cycle alone. The measure is not NETWORK. At first it is the win rate against RANDOM (expected to approach 100%); after
that it is **beating the previous self**.

This line exists because the old line kept inheriting the same prices: every corpus was produced by a V-greedy player,
so the data never contained a different way to play (METHOD 22). Here the first corpus contains no strategy at all.

## 1. The corpus

`AGENT_R:AGENT_R` — the same decision pipeline, menu and observation as the deployed agent, with a **uniform random
choice**. This matters: `RANDOM` uses the legacy `Ai*TurnProcessor` path, different menus and a different vector, so a
corpus from it cannot train the deployed player.

```
java -cp "target\classes;<cp>" com.terraforming.ares.selfplay.SelfPlayMain \
  --mode play --matchups AGENT_R:AGENT_R:1.0 \
  --games 100000 --threads 8 --games-per-chunk 10000 \
  --max-rows-per-game-type 8 --out D:/ares/data/rand100k
```

Measured throughput: **84 games/s** at 8 threads (300 games in 3.56 s), 66 rows per game. 100k games ≈ 20 minutes,
~150 GB raw, ~17 GB packed. Pack first, then delete the raw (corpora are evidence; the pack is the evidence).

```
py -3 ml/pack_dataset.py --data D:/ares/data/rand100k --out D:/ares/pack/rand100k
```

## 2. V1

Trained on the random corpus with the **hand identity included** — no `--drop-prefix cards:in_my_hand_`. The hand is
part of the player's information, and the state value must be able to express "the same card is worth more on the table
than in hand"; masking it removes the very difference the search needs (L211).

```
py -3 ml/train_value.py --packed D:/ares/pack/rand100k --out D:/ares/runs/value/v_rand1 \
  --target margin --epochs 6 --hidden 512,256 --batch 256 --lr 1e-3
```

Acceptance for V1 is not a win rate yet, it is two properties:

1. **`V(s_final)` against the actual final margin** on held-out games: the critic is a state evaluator, so at the
   terminal state it must read the real result.
2. **`dV(table) > dV(hand)`** for the same card: moving a card from hand to the table must raise V, and the sign must
   hold for most cards. If it does not, the "unrealised hand" mechanism the owner described is not in the data.

## 3. The cycle

```
V_k -> player (search over V_k) with quiet exploration
    -> corpus of games
    -> V_{k+1} trained on new + replay
    -> measure: V_{k+1}-player vs V_k-player at 4 000 games (noise ±1.6)
```

**No policy model in this line (owner, 27/11).** The player is `argmax` over V on the menu the engine builds, so a
trained policy has no role: the only live head in the old system was the build/stop gate, which is itself an `argmax`
over V, and the prior role exists only for the tree search that is not the default. Exploration does not need a network
either — `softmax` over the search scores *is* the exploration policy, and it is derived from V. So the cycle trains V
and nothing else.

Rules carried from the rest of the project:

- **Quiet exploration**: sample from `softmax(search score / T)`, T calibrated so the expected loss per decision is
  ≤0.5 points. Loud uniform exploration was measured worse (43.7 vs 48.9) because it destroys the competence of the
  sample.
- **Coverage**: a card that is never built, or built but never used, is a gap; record it and raise its sampling
  probability. Coverage is measured on `(card x decision type)`, not on decision types alone.
- **Replay**: keep the previous corpora with a decaying weight so prices do not drift.
- **Acceptance**: a step counts only if it beats the previous self with the CI excluding 0.5 at 4 000 games, and
  replicates on the second half of the games. At 2 000 games the noise is ±2.5, so 2 000 is a screen, not a verdict.

## 4. Diagnostics every iteration

Print and record, per iteration: cards never built; cards built but never used; decisions never taken; the win rate
against RANDOM and against the previous self. A card that is not played is a **coverage gap**, never a conclusion about
the card.

**Language rule (owner, 27/11).** When an action is not taken by the current player, the only valid statement is: *the
current value, as it currently evaluates, does not price it*. It is never "this action does not work": the same action
may pay for a different player with a different style, and something written off today must not be discarded forever.

## 5. Falsifiers, written before the runs

- If V1 with the hand visible does not satisfy `dV(table) > dV(hand)`, the "unrealised hand" mechanism is not learnable
  from random play, and the next step is to test it on competent play rather than to mask the hand again.
- If five consecutive cycle steps fail to beat the previous self beyond the noise band, the line is not "slow" — the
  mechanism is wrong, and the question changes (different exploration, different target, different representation),
  with the measurement that says so.

## 6. The label: the objective is winning, the teacher is the margin (owner, 27/11)

The objective is a **win**, so acceptance is always the win rate; a 1-point win and a 30-point win are the same result.
But the training label is a different question — it should carry the most information per game:

| label | per-game noise | games to resolve one unit |
|---|---|---|
| margin (points) | sd ≈ 24 | 576 for 1 point |
| outcome (0/1) | sd ≈ 0.5 | 2 500 for 1 percentage point |

So the margin is the better *teacher* (~4x more sample-efficient) and the outcome is the only honest *measure*. The
standard arrangement follows: train on the margin, accept on the win rate.

They are not identical objectives. Against a much weaker opponent they nearly coincide; against an equal one, maximising
the margin can prefer a higher-variance line (win by 30 rather than by 1), which the win probability does not. And the
margin's scale changes with the opponent while the objective does not.

Pre-registered check, once per line: one A/B on the same corpus and architecture, `--target margin` against
`--target outcome`, verdict by win rate at 4 000 games (never by validation loss). If the margin improves while the win
rate does not, the style has become risky and the target moves to the outcome.
