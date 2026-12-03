# NOW - the live line, the queue, and what blocks what

Updated 02/12, 15:35. Older day-notes are in `docs/archive/`.

## The line

**Can a plan be learned and is it stronger?** A plan is a phase distribution. Testing it means training a player IN a
world that plays it (L418), not nudging the current player. The loop and its rules are in `DESIGN.md` §3.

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

**The night of 02/12, in order** (each step gates itself):

| # | what | why | state |
|---|---|---|---|
| 1 | `it1` vs NETWORK, 4 000 games, **two independent samples** (the opponent cannot be swapped) | the champion's absolute level | **done: 51.4 % (interval contains 50) and 51.7 % -> pooled 51.5 % [50.5, 52.6]** (L448, corrected L453) |
| 2 | `it2`: a fresh 20 000-game corpus by `it1` -> member -> gate -> cell vs `it1` | it REMOVES the strongest member (`fresh20k_ctrl_s1`, 0.6662) and adds the new one, so a WIN is evidence for diversity (quality went DOWN) while a loss is ambiguous - the asymmetry is deliberate after review 3 | running (corpus ~21:20) |
| 3 | phase **treatments** vs NETWORK, three arms: `4:0.1` (income 6.1 -> 12.5 %), `4:-0.05` (income -> 3.1 %) and `2:0.05` (phase 2 36.2 -> 48.3 %) | L445/L457: the association is endogenous, so the direction needs a treatment; a global property can only be measured against a fixed anchor. The DOWN arm matters most: if suppressing income gains points, the champion is over-using it today | queued after (4) |
| 4 | paired corpus `it1` vs `five_it1`, **1 000 games** | 5x the sample of L440/L443/L445 with both seats recorded | queued after (3) |
| 5 | **the quality-matched swap** (`2026-12-03_qmatch`) | a member trained on the it1 corpus with 2 epochs (R2 0.6196 vs the replaced 0.6071) | **done: 53.6 % [52.2, 55.0] over `diverse` -> ACCEPT** (L465) |
| 6 | **the fair saturation test** (`2026-12-03_four`): a FOURTH member of average quality from a fourth corpus | the 02/12 fourth-member cell was dilution (L452); this one is not | **deferred** behind the champion's NETWORK level; the chain's own command was refused by `make_bundle` because it predated `--members` - a silent 4-of-3 bundle never got built (L454 paying off) |
| 7 | `determinizeSamples=2` vs NETWORK | is the search's COMPUTE the next lever (it is worth +14.9 over the policy)? | deferred behind (5)/(6) |
| 8 | **hand-blind discards** (L461): `policyChoice=DISCARD_CARDS` (the policy sees card identities, the critic does not) and an UNMASKED per-type critic for the hand menus, each against the NETWORK anchor with two samples | the owner's anecdote: an exchange engine ("discard 5 bad, draw 5 good") is valued by a critic that cannot see WHICH cards it holds - the hand-identity block is dropped by design | queued after (7) |
| 9 | **the hand-aware PIMC leaf** (`-Dares.agent.valueModel.leaf`, L468): the playout leaf becomes `V(my full obs) - V(their full obs)` on the DETERMINISED hands, instead of `symmetricScore` with both hands zeroed | the exchange "discard three bad, draw three average" is invisible to a leaf that cannot see hands - and the determiniser already samples theirs | **implemented, smoke 3 games: phase 3 halves (35 -> 16 %), income rises (3 -> 5 %)**; cell vs NETWORK queued after (3) |
| 10 | **hand-blind discards** (L461): `policyChoice=DISCARD_CARDS` (the policy sees card identities, the critic does not) and an UNMASKED per-type critic for the hand menus | the owner's anecdote: an exchange engine is valued by a critic that cannot see WHICH cards it holds | queued after (9) |
| 11 | **the build playout** (`horizon=1` on `BUILD_CARD`, `horizonStop`): a build candidate is played to the end of the round instead of `V(afterstate)`, which puts the opponent's phase 3 inside the comparison | the ocean race (L464): closing the last oceans denies their phase 3, and today that denial never enters the build decision. Measured cost: **8.0 s/game at 2 threads vs ~4.5**, i.e. ~1.8x -> a 4 000-game cell is ~80 min | queued after (9) |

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
