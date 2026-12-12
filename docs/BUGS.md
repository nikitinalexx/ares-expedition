# Known engine issues

Statuses: **FIXED** (with test), **OPEN**, **BENIGN** (fragile but harmless now).
Reproduce: `mvn test`; more games: `-Dinvariants.games=200`.

## FIXED (02/12): NETWORK crashed on ~50% of games - the benchmark was broken on this build

`ImportedConstructionCrews` applies TWO phase upgrades; the AI-chosen inputs can be the SAME upgrade twice, and since the
01/12 rule (`8944c212`, L304) `UpgradePhaseHelper.upgradePhase` throws instead of applying it:

```
IllegalStateException: phase 1 already has upgrade 2 and another phase has no upgrade
  at UpgradePhaseHelper.upgradePhase
  at ImportedConstructionCrews.postProjectBuiltEffect
  at ... AiTurnService.buildProjectWithoutRequirements
```

Measured 02/12, 30 games each against the current build, the diverse bundle: **NETWORK 10/30 failed** (the champion bundle
11/30), **SMART 0/30** (75 %), **RANDOM 0/30** (96.7 %). A 4 000-game NETWORK run lost **1 693 games** and its score is
therefore computed on the survivors (L433).

Why it matters: every NETWORK number on this build is suspect, and the 48.8 % bar (L201) is from 27/11 - before the rule. The
absolute level of any player is unmeasurable until this is fixed.

**Fixed** (L434): `chooseBestUpdateForEachPhase` no longer offers an upgrade the player already owns - it used to
score that option as "the state unchanged", which often won the sort. 30/30 games now finish; the 29/11 rule itself is
untouched. The notes below are kept for the record:

1. the AI's input chooser for two-upgrade cards must pick a DISTINCT upgrade for the second input (the same way SMART's
   menu filter was fixed in `8944c212`);
2. or the card's second application becomes a no-op instead of a throw (keeps games alive, silently wastes the card).

## Python test suite (ml/tests) - GREEN 12/13: 402 tests, 3 skips, 0 failures

The last red tests were stale FIXTURES, and all five are repaired: `test_make_bundle` x2 and `test_make_bundle_stale` x2
created a "brick" with only `train_metrics.json` - `make_bundle` now digests `weights.bin` and refuses three copies of one
net (the L682 guard), so the fixtures were not legal bricks; they now write a model.json, a weights.bin and DISTINCT bytes
per member. `test_league_extra_swap` mocked `member_models` but not the candidate's `RUN.json`, which `run_cell` reads for
the deployment flags (11/12), and its fake JVM wrote no result file, which a cell refuses (L553); it now registers two real
bundle dirs and writes the result file.

The earlier note (7 errors in `test_corpus_audit` and `test_pipeline.PhaseMix`, 01/12) is history: that module no longer
exists and `test_pipeline` is green.

## FIXED

### 1. Biased shuffle (`ShuffleService.shuffle`)
Naive swap-with-any-index (not Fisher–Yates). Measured bias on short lists (milestones/awards/decks). Fixed; `ShuffleServiceTest`.
Models trained before the fix saw the biased distribution — keep compares on one engine version.

### 2. Negative plants (`FoodFactory`, `BiomassCombustors`, `Potatoes`, `Moss`)
Plant payment (`RestructuredResources`) and the card’s own plant cost were validated separately, so total spend could exceed plants. Fixed in `PaymentValidationService` (sum both). `PlantSpendingValidationTest`.

## CLOSED 12/13 (the last OPEN item - see below)

### 3. Global parameters rise without matching TR - CLOSED 12/13: not reproducible, and the guard is restored

`GameInvariantsTest` over **1 800 games and 1 006 169 checked states** (six configurations: dummy hand on/off, mulligan,
BUFFED_CORPORATION and INFRASTRUCTURE expansions, four difficulties) reports **zero violations**, so the invariant this
entry was written about no longer fires. Two changes make a recurrence diagnosable instead of mysterious: the message now
prints every player's TR and the planet's own levels (temperature, oxygen, oceans, infrastructure), and
`FREE_TERRAFORMING` is removed from `GameInvariantsTest.KNOWN_ISSUES` - any occurrence now FAILS the suite instead of being
counted and excused.

The original note, kept for the record: the invariant "TR progress ~ temperature + oxygen + oceans + infrastructure
(adjusted for card TR loss)" failed with and without the dummy; the possible causes were legal effects or coarse TR-loss
accounting.

## BENIGN / fragile

### 4. `assert` in main code - CLOSED 13/12: the checks that matter are real, the dead ones are gone

`assert` is ignored unless the JVM runs with `-ea`, which production never does. Disposition: (a) `Player.setPlants/Heat/Mc`
had negative-stock `assert`s - removed, because the executable gate for negatives is `GameInvariantsTest` (1 800 games /
1 006 169 states, L704) and a setter-level throw would kill a live game on a hot path for a violation the suite proves
absent; `setCardIncome`'s silent print became a searchable `[VIOLATION] CARD_INCOME_NEGATIVE`; (b) `GameController`'s
encoder-width `assert` now THROWS with both sizes (a dead check let a changed encoder train every simulation on shifted
features); (c) the three card/action `tag != null` asserts became `Objects.requireNonNull` with the input named (a null
tag could silently enter the player's card-to-tag map in ResearchGrant); (d) the remaining asserts live only in the
benchmark-only NETWORK_V2/frontier code, and the whole suite passes with assertions ENABLED
(`mvn test -DargLine=-ea`: 305/0/3), which is the command that keeps them honest without changing production.

### 5. Game copy (`new MarsGame(game)`)
Basis of all AI projections. `CopyFidelityTest` reflection-compares game vs copy. Some shared immutable-in-practice objects (`BuildDto`, param grades, …) — mutating them would corrupt the live game.

### 6. Effects that lower TR
Rules, not bugs — invariants must account for them.

### 7. `ObservationCompletenessTest.theDoublePaymentIsTheBestCardPerDimensionNotTheSum` was flaky - CLOSED 12/13

The test picked two `canPayAgain` cards from the shuffled deck and, when their payments synergise, asserted the encoder's
max-single-payment feature was below the two-card sum. With synergy ONE payment can equal the sum by construction, so that
branch could not distinguish "the feature is the sum" from "a payment that grew" - which is why it passed alone and
failed in the full run. The assertion is now made only for an independent pair (`sum == max`, where the feature must equal
the max); the synergy case is documented instead of asserted. The encoder was right; the test now says what it can prove.

## `DecisionLogs` leaked its ranking sidecar across recordings (fixed 18/11)

`DecisionLogs` is a singleton and `abort()` closed the binary writers but kept `rankingWriter` / `rankingTmp`. Since every
recorded game now writes one score-breakdown line into that sidecar, the sidecar is opened in games that used to have no
sidecar at all - and the next recording then tried to rename the *previous* directory's `RANKING.*.tmp`, which no longer
existed (`NoSuchFileException: PICK_PHASE.000001.ares.tmp -> ...ares`, seen through `closeCurrentChunk`). Symptoms were
order-dependent: the same test passed alone and failed in the class.

Fix: `abort()` and `startRecording()` both call `releaseRankings()` (close without renaming, forget the path). `DecisionLogsTest`
is green (9/9) and its whitelist of legal open files now includes `RANKING.000002.jsonl.tmp`.

## `mvn test` after the night: 11 red, none of them a regression

`Tests run: 125, Failures: 4, Errors: 7`. All eleven are pre-existing and belong to two groups:

- **AFTERSTATE is off by design** (`AfterstateRecordingTest` x2, `AgentAllDecisionsTest.everyDecisionTypeIsRecordedAtLeastOnce`):
  the recipe does not record afterstates, so a test that requires an AFTERSTATE row cannot pass. Either the tests or the
  recipe has to move; this is an owner decision, not a bug.
- **stale fixtures of the 1090/1256 encoder change**: `ObservationMaskTest.theMaskIsConsistent` expects 1044 blocks where
  the encoder now produces 1256, and all seven `MlpPhaseModelTest` cases load a model trained on a 780-value observation
  and are refused ("retrain it"). Both need the fixtures regenerated, not code fixed.
