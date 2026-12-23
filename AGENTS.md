# AGENTS.md - ares-expedition

Online port of *Terraforming Mars: Expedition Ares* (Spring Boot 3 + PostgreSQL, Angular in `frontend/`), with computer
players of different strength. Production is Heroku (auto-deploy from `main`).

**Where to go first**: `docs/REVIEW_PLAN.md` (binding Grand Review Plan + anti-loop rules, owner mandate 23/12) ->
`docs/WHAT_IS_TRUE.md` (current state, every claim with its ledger row) ->
`docs/LEDGER.md` (compact evidence; new rows from L824; full pre-compaction L1-L823 at
`C:/ares/tmp/LEDGER_full_97199609.md` and recover with `git show 97199609:docs/LEDGER.md`). Everything else was removed from `docs/` to
keep the live documentation tiny (except the owner-ordered `docs/REVIEW_PLAN.md`). Removed historical docs are in
`C:/ares/tmp/docs_removed_5a69381c.zip` (entries are `docs/<name>`) and git `5a69381c` (`git show 5a69381c:docs/<path>`); recover one only if its exact path is needed, never
browse them.

## GRAND REVIEW / ANTI-LOOP (binding, owner mandate 23/12)

The owner's diagnosis: hundreds of rows re-tested the same decision abstraction with flags, bricks and
statistical screens instead of challenging the abstraction itself (example: multi-phase round sequence where an
opponent-triggered phase, optional actions, card discounts/synergy and hand identity change what the optimal move
is; the old decision model never represented that). Read `docs/REVIEW_PLAN.md` before choosing any action.

Persistent rules:
1. **Model audit before lever tuning.** Before any experiment, name the decision/model gap it changes (or state it
   is only a brick refresh with a named mechanism); Workstream A (rules <-> decision-model audit, gap matrix) is
   priority 0 until its queue is complete.
2. **Family rotation.** Tag every experiment/ledger row `FAMILY:<name>`. Do not run two consecutive experiments in
   the same family unless the first gave a live positive intermediate; after two nulls in a family, close it until a
   named new causal mechanism exists. Never reopen a closed line by seed/scale/flag/threshold; a reopen needs a
   written `reopen_mechanism` with file:line mechanics and a different decision-level intermediate.
3. **No idle micro-pilots.** If no structural mechanism/backlog item is ready, advance the highest-priority review
   audit (rules/decision sequence/card effects/information-set/opponent model) or write an honest gate refusal; do
   not substitute another flag or tiny brick tweak to satisfy the loop.
4. **Portfolio requirement.** Work one multi-day structural/model/learning/engineering bet alongside cheap screens
   (e.g. round-sequence planner, outcome/policy-gradient objective, native search throughput only if a named
   mechanism needs it). Cheap screens test mechanism liveness/decision-level intermediate, not 4k cell fishing.
5. **Prompt discipline.** Automation prompts must instruct: read `docs/REVIEW_PLAN.md` + current backlog, state the
   family and gap, refuse same-family repeats, and advance the backlog instead of launching another micro-lever.
6. **Mechanism ≠ implementation (owner correction 23/12, after roundPlayout L1544 misuse).** A null/negative cell
   closes only the exact reduced treatment that was run, NEVER the mechanism abstraction. Before calling a structural
   mechanism closed/refuted, write a completeness audit against its core spec; if any core feature was missing,
   reduced, or approximated away (for round phase-sequence: triggered phase set from own+opponent+dummy, ascending
   order, every seat acts in every triggered phase, optional actions/skip/chosen-phase abandonment, cross-phase
   legality/cost/discount/draw/tag state expansion, full round through income/draft/hand-limit to next `PICK_PHASE`
   or `GAME_END`, opponent modeled with a real continuation, end-of-round or terminal leaf), label the row
   `REDUCED-PROTOTYPE` and keep the mechanism OPEN. The next action is to implement/debug the missing features and
   re-run the decision-level intermediate, not to close the family or substitute another audit/card fix.
   Stopping a structural mechanism requires a rigorous causal impossibility proof A/B/C with file:line and
   decision-level evidence for the TRUE mechanism; a pilot/4k null of a reduced flag is not such a proof.
7. **Structural bet lock.** The current multi-day structural bet named in `docs/REVIEW_PLAN.md` (owner priority) is
   locked: every research turn must advance its implementation, diagnostic, or proof until it works or an A/B/C
   impossibility proof exists. Cheap audits, card fixes, fixture/test-green work and other backlog items are allowed
   only as side tasks and may not replace the structural bet for more than one intervening turn. Do not present
   "reduced prototype null" as closure; report it honestly as an implementation gap and continue.
8. Fixed owner constraints unchanged: own-lineage self-play only; no copying/using SMART/NETWORK/champion/external
   as data/style/targets (champion ruler/diagnostic only); C:-only/no D:; no main/served edits; no model/bundle
   deletion; no subagents unless owner explicitly asks. Everything else (methods, portfolio, docs, tooling, gate
   design, budget) is ours to redesign.

## Build and run

- **JDK 21+** (`pom.xml`: `release 21`). On JDK 25+ Lombok needs `<proc>full</proc>`; JDK 21 is the safe choice.
- If `~/.m2/settings.xml` points at a private repo: `mvn -s .mvn/settings.xml compile`.
- DB: PostgreSQL (see `README.md`), Spring profile `local`; prod uses `application-prod.properties` (out of scope).
- Frontend: `cd frontend && ng serve`. Heroku Java version: `system.properties` (21).
- `mvn test` - engine tests without a DB. Known issues: `GameInvariantsTest.KNOWN_ISSUES` (old `BUGS.md` only in the archived docs backup).

## Code map (`src/main/java/com/terraforming/ares`)

`cards`, `model`/`mars`, `processors`/`states`/`services`, `validation`, `controllers/GameController`,
`entity`/`repositories`. Computer players: `model/PlayerDifficulty` + `services/ai`; the learned agent is
`services/agent` (`AgentDecisionService`, `OnePlySearch`, `NeuralPolicy`, `PickPhaseDecisions`, `PlanCodes`).

| difficulty | what |
|---|---|
| `RANDOM`, `SMART` | heuristics (`AiService`, ...) |
| `NETWORK` | old feed-forward net (`DeepNetwork`); historical baseline, not the current served champion |
| `AGENT` / `AGENT_V2` | learned agent; `AGENT_V2` uses the **second model set** (`models2`, `valueModel2`, `phase2`). Current served champion is the `2026-12-12_ach1282` bundle shipped in repo `models/` via `Procfile`; `champion_nosell_l5` is its no-sell diagnostic control, not the served bundle. |
| `AGENT_R` | the same agent, uniform random decisions |

Do not put ND4J/DL4J/CUDA back into `pom.xml` (inference is pure Java: `NNService` -> `PureJavaValueNetwork`). Do not push
to `main` or change `system.properties`/pom without an explicit ask.

## LAUNCH GATE / PRE-REGISTRATION (agent-instituted research hygiene, NOT an owner restriction; owner audit 19/12)

**This gate is self-imposed process, not an owner restriction**; the owner has explicitly said we may loosen or change it. The owner constraints that stay fixed: self-play-only training data/worlds/opponents grown from the own random-start lineage (no imitating/copying SMART, NETWORK, champion or external players; champion/baselines are rulers/diagnostics only, no champion training); C:-only / no D: writes; no main/served edits; no model/bundle deletion; no subagents unless the owner explicitly asks. SMART/NETWORK are old dumb heuristics — the owner sees no point in touching them (21/12).

A heavy job — `gen_corpus.py` with >200 games, any `train_*.py`, `make_bundle.py`, `league_run.py` with >200 games/direction, or any cell — pre-registers a plan in
`C:/ares/tmp/gates/<id>.json` checked by `ml/plan_gate.py`:

    py -3 ml/plan_gate.py --gate C:/ares/tmp/gates/<id>.json --command "<full heavy command>"

Wrappers (`gen_corpus.py >200 games`, `train_value.py`, `train_policy_ce.py`, `make_bundle.py`, `league_run.py >200 games/direction`) read `ARES_PLAN_GATE=<gate file>` and refuse loudly (exit 2) without a valid gate. `--template` prints the skeleton. The seven fields are mandatory and checked mechanically where possible:

1. **`causal_hypothesis`** — mechanism X -> decision Y -> final VP Z (cite `file:line` of the rule), NOT a correlation; `prediction` names an intermediate metric, direction and threshold in the <=200-game / <=15-min pilot; `falsifier` names the observation that kills it; `expected_effect` vs baseline.
2. **`history`** — query keywords and copy every matching row from `docs/LEDGER.md` and `docs/WHAT_IS_TRUE.md`. A NULL/HARM/closed line may be reopened only with a named `reopen_mechanism` (new causal mechanism, not a new seed/scale/parameter/another simulation). The closed-lines checklist in `WHAT_IS_TRUE.md` §2 is binding.
3. **`mechanics`** — list each game rule the lever uses with real `file:line` citations and what happens to BOTH seats. Phase picks are a shared simultaneous round call (a caller triggers the phase for both seats and gets the bonus; the previous phase is illegal; viability depends on hand/income/opponent engine/endgame: `StateTransitionService.java`, `PickPhaseDecisions.java`, `DraftCardsService.java`, `CollectIncomeTurnProcessor.java`, `AgentDecisionService.java`). Never design a phase/plan rule before reading the phase code.
4. **`numbers`** — every weight/profile/threshold names its source (pack row, state table, or predeclared one-dimensional pilot grid); no invented constants; if the job tunes no constant, `numbers: []` plus `numbers_note`. A round/time schedule that reads no state is a fixed schedule, never called "adaptive".
5. **`style_boundary`** — training data, worlds, opponent scripts, rewards and policy/value targets are own self-play only. Champion/non-self statistics may diagnose our loss or serve as ruler measurement only; they never define a behavior target, opponent script or world condition. No champion training. (L842, L864-L866)
6. **`cheap_test`** — for scaling a behavior treatment to a new corpus/play cell/promotion, attach the cheap pre-screen (<=200 games / <=15 min) or existing evidence: liveness/dose, intended intermediate direction, predeclared threshold. For **offline diagnostic training or `make_bundle` on existing own-lineage packs**, set top-level `"diagnostic_only": true` and document available diagnostics in `cheap_test`; no prior passed pilot is required (this removes the old training-vs-cheap-test deadlock). Promotion still requires a separate matched play test. A treatment that cannot show a live intermediate should not be scaled to a powered adoption cell (L829/L832 had the veto data; it was ignored).
7. **`adversarial_review`** — list >=2 alternatives and why they lose; write the strongest skeptic objection (arbitrary / already closed / copies champion / confounded / pack metric not play evidence), answer it with raw code/data, and record `reviewer_verdict: PASS` (a fresh-context critic subagent only if the owner has explicitly allowed one for that gate; otherwise a written self-red-team is allowed, but the mechanical fields and honest history/mechanics citations are still mandatory). "Pre-registered" is not a review; pack/calibration metrics are not play evidence (rule 9). If the objection stands, verdict is REJECT and nothing launches.

**Enforcement:** a heavy job launched without a gate file is killed immediately, its partial raw data is deleted, no evidence row is credited, and the ledger records `GATE_SKIPPED` with the command. A `diagnostic_only: true` gate is valid for offline `train_*.py`/`make_bundle.py` on existing own packs without a prior cheap-test pass; it is refused for corpus generation/play cells. Subagents remain default-off unless the owner explicitly asks (as on 19/12 diagnosis); the owner is not the reviewer of first resort. After a plan is exhausted, write a fresh plan from current facts instead of continuing on an empty queue.

## RULE ZERO: THE SEARCH NEVER ENDS (owner, 13/12)

**This project is a machine for finding a better player, and that search is the permanent task - not a phase, not a campaign
with an end.** "Stopping" is not a thing this project does. A closed axis is a FINDING that moves the search to the next
question; it is never a reason to stop, and "we are strong enough" is never an answer. Modern AI did not stop when a benchmark
was beaten; it kept searching, and that is why newer models exist.

What this means for every reply that contains a closure:
1. **A closure must name the next attempt.** A row that closes an axis without a named next experiment is an unfinished
   record. If the critic refuses a plan, the reply names the smallest thing it WOULD sign, or the constraint that would make
   a plan signable - never "closed, therefore done".
2. **A refutation must name what would make it pass.** "Measured null" is a statement about this design, not about the goal.
3. **The stop rules of a plan stop a LINE, not the search.** Pre-declared stop conditions exist so a line is not
   run forever; they hand the search to the next line, they do not end it.
4. **If every lever inside the constraints is closed, the next move is to name and change a constraint** (a data source, a
   ruler, an architecture, a compute budget) - explicitly, as a proposal, with its cost, not as a verdict of impossibility.
5. **Never present "closed" to the owner as an endpoint.** He does not accept it and he is right: the record's closures are
   facts about designs, not about the possibility of a stronger player.

## The rules that cost nights (old full `METHOD.md` is in the archived docs backup)

1. **A treatment that changes BEHAVIOUR without changing the TRAINING DATA is a statement about the current player.**
   A plan is tested by training a player in a world that plays it, not by nudging the current one (L418).
2. **Every change of plan gets an independent, adversarial critic; a direction closes only by its verdict.**
   Dossiers: old `CRITIQUES.md` is in the archived docs backup.
3. **A correction carries its own uncertainty; prefer the design that cancels a bias to the one that estimates it**
   (e.g. the A/B swap, not a borrowed mirror).
4. **A lesson that is not an executable check will be repeated.** Silent no-ops cost three nights (L410, L412, L416):
   every flag that can do nothing must fail, every cell runner deletes its stale output and fails on a non-zero exit, and
   `ml/comparable.py` refuses a comparison until the candidate's bricks are its own and at the champion's level.
5. **The ruler is the league of past selves**, never one matchup. Current anchors: NETWORK and champion bricks (SMART legacy; old 48.8 % vs NETWORK is pre-agent historical context).
6. **No external-opponent corpora / no copying any opponent** (owner, 30/11; clarified 20/12: "Не нужно пытаться никого копировать - ни smart, ни network. У нас была стартовая точка - random. От неё отталкиваемся."): self-play only for training data, grown from the random-start zero lineage; do not imitate/copy/use as corpus NETWORK, SMART, champion or any other external player. Champion is ruler-only. C:-only/no D:, no main/served edits, no model/bundle deletion stay fixed.
7. **THE DISK IS NEVER THE CONSTRAINT UNTIL AUDITED.** Run `py -3 ml/disk_audit.py` before any disk-driven shrink; C: only for new work, never write D:, never delete models/bundles. Latest snapshot 2026-12-19: C: free ~47 GiB; always use the audit for current free/classification. Raw corpus is packed once and raw deleted immediately; PROVENANCE and PINNED packs stay; EXPERIMENT packs are deleted after their ledger row closes; a rejected candidate's mix goes with it; never delete a pack still backing an active lead/candidate (currently `zero_ownplay_r1` and `zero_world_ow1*` are held). Authoritative pack classification is `ml/disk_audit.py`; existing packs include `cycle8`, `world_ps0`, `seed_zero`, `zero_ownplay_r1`, `served_net1282`, `champ1282sp`, `champ12sp`. Owner-authorized cleanup 21/12 (L1379) deleted ~100 GiB of obsolete packs under C:/ares/pack after disk audit; current replay5 lineage packs (gen4best/gen3best/replay_parent/triple_parent/fixed_rules_ranker5) and PINNED packs were kept; bundles/models/runs are never deleted.
8. **Measure before you build:** standard cell is 4k swapped A/B (2k games/direction, SE ~0.79); 1k screens are noisy; fresh 8k confirm resolves ~1 pt. Historical 2k-cell ±2.5 / trio spread numbers are in archived ledger (L173/L204).
9. **Pack-row critic metrics are not play evidence (L833-L836):** VALUE is policy/opponent-dependent; a member can improve pack R2/calibration and still hurt afterstate ranking in search (2/3 VALUE refresh lost 2.3 pts, L836). Do not license a cell from snapshot-row calibration alone; test value changes as single-brick isolation or a coherent co-evolution, and train critics on the learner's own seat only (`--seats 0,1` for league corpora; mixed-seat labels can cost points).
10. **The ruler is never a behavior target.** Champion and other non-self opponents are win-rate rulers only; never derive training data, worlds, opponent scripts, plans/profiles or targets from their play style (L842, L864-L866). A trace may show which of OUR decisions convert to losses; the mechanism test must stand without the champion's profile.
11. **The launch gate is an agent-instituted executable pre-registration.** A heavy job needs `C:/ares/tmp/gates/<id>.json` passing `ml/plan_gate.py` and the matching `ARES_PLAN_GATE`; skipped gate = kill, delete partial raw, record `GATE_SKIPPED`, no evidence credit. A missing JSON field, empty history hit, invented number, missing `file:line`, or non-PASS review remains a refusal; `diagnostic_only: true` offline `train_*`/`make_bundle` jobs (existing own packs) need only documented diagnostics, not a prior passed pilot. Play adoption still requires a matched play evaluation.

## Research self-audit loop (mandatory, from the owner's research mandate)

Once per 24 hours of work, after two consecutive null/negative results, and at every major pivot, pause and
answer in writing (compact, evidence-based, no new doc):
1. **Why am I not getting results right now?** Diagnose the actual cause from recent evidence: wrong strategic
   question; wrong proxy/metric; treatment not live (bug/no-op); underpowered/confounded test; ruler mismatch;
   premature closure after one variant; noise-chasing; or drifting/bloated process.
2. **What exactly should change in my global research plan?** Name 1-3 concrete changes to questions, portfolio
   allocation, constraints, experiment design, or continuation/stop rules.
3. **What exactly should change in my research prompt / operating rules?** If the defect is systemic, persist the
   change in this file so later cycles inherit it; do not only patch the current plan.
4. **What am I avoiding or assuming without evidence?** What observation would falsify it?
5. **What is the single most informative next action?**

The audit is a control loop over the research process, not a substitute for experiments. Cite the actual recent
experiment/symptom, record the conclusion briefly (ledger row or current reply), fix what is broken, and
continue the search. It never ends in "closed" or "no idea left".

## Post-experiment causal post-mortem (owner rule, 19/12; main rule)

Every experiment (null, harm, or positive) is unfinished until the ledger row states **why theory said it should work and
why it actually worked or failed in practice**. Required in the row:
1. **Theory chain:** mechanism X -> intermediate Y -> final VP Z, with `file:line`, and what was actually verified live.
2. **Where the chain broke:** the exact link that failed, with raw evidence (feature shortcut, loss target, search
   activation path, ensemble/cancellation, gate/quality, state distribution, underpowered test, etc.), not just a number
   or the words "null", "noise", "dose-limited", "pack metric not play evidence".
3. **Why we did not see it earlier:** the missing diagnostic or wrong proxy that let the line proceed; name it.
4. **What would fix it / what the falsifier now is:** concrete next diagnostic or constraint change.
If the failed link is not yet known, run the cheapest diagnostic that distinguishes the competing causes before any new
heavy job; do not launch another dose/variant on top of an undiagnosed failure.

## Gate-deadlock protocol (self-audit L976; relaxed by owner 21/12)

The owner has clarified that the launch-gate/cheap-test restriction is self-imposed, not an owner
restriction; the agent may loosen it. When a training/model change has no prior cheap test, use a
`diagnostic_only: true` offline run on existing own-lineage packs (bounded, fail-loud, no promotion
without a separate play test) instead of deadlocking. If the self-play-only levers inside the owner
constraints are exhausted, name the next self-play-only mechanism (rule changes/card audits, new
white-box rules like the mulligan ranker, replay diversity/data engineering, architecture/objective
changes) and keep searching. Do **not** propose external-opponent/champion data as a loophole:
SMART/NETWORK are old dumb heuristics and the owner sees no point touching them (21/12); champion is
ruler-only and never a data/world/target source. If a genuine constraint change is ever needed, state
it explicitly to the owner with its cost and why it is not cheating, and do not apply it without approval.

## Continuous work loop (owner, 18/12; gate-corrected 19/12)

A turn never ends on a status summary alone, but **a launch is not the unit of progress**. End every turn with one of:
(a) a background job that passed the LAUNCH GATE (`ARES_PLAN_GATE` set);
(b) a concrete analysis/diagnostic that actually ran this turn, or a code/docs/ledger change; or
(c) a gate attempt that failed plus the smallest change that would make a plan pass the gate.

Never wait for the owner's confirmation for ordinary research. Do not launch a heavy job to satisfy the loop: an honest gate failure, a cheap diagnostic, a killed dead line and a written rejection all count as work. Auto-continuation `aut_289089fa4001RQvln51ZLp16Vg` runs every 5 minutes through `C:/ares/tmp/auto_continue.ps1`, which checks for active non-watchdog `java`/`python`/`py` processes and an overlap lock and **skips the prompt entirely** while any research command is already running; otherwise it sends the continuation prompt (CLI invocation fixed 19/12: the prompt is positional, `--prompt` is invalid). The prompt says: process the finished job -> update ledger/WHAT_IS_TRUE -> pick the next action that passes the LAUNCH GATE; if none passes, run the cheapest diagnostic or write the gate failure. The 30-minute watchdog `aut_285e18713001hrl9NDCW0g1eDy` still handles reminder recharge, and the 24-hour self-audit `aut_288f3e9a8001Ji8jee6PIDe2IX` handles the mandatory meta-review.

## Audit-derived operating rules (self-audit 19/12, after L867-L873)

- **Prove liveness at the game/decision path, never at construction.** A generator or treatment flag must change an observable outcome (scores, seat win rate, decision/action diff) on a smoke where two nonzero parameter levels are compared; identical results at different nonzero levels are a silent no-op until explained (starting-MC handicap was overwritten by corporation `setMc`, while a constructor-state unit test passed: L873). Unit tests of "field was set at creation" are not liveness.
- **Do not re-measure known local ceilings.** One-step rollout under own continuation is near zero (old L50/L57, reconfirmed L871: pooled -2.51 pts, n=68, CI [-11.20,+6.17]); the next heavy bet must change opponent distribution/continuation/objective/scale, not run another local one-step probe. Pack calibration/R2 never licenses heavy work (rule 9); centered card-residual dR2 +0.001 is not a lever (L872).
- **Opponent-strength worlds: isolate the normal seat and size the world share for the question.** When the opponent is handicapped or treated, pin seats with `ares.selfplay.noSwap=true`, train the normal seat's decisions (or declare a two-sided perspective explicitly), and do not oversell a ~9% merged pilot: state expected effect and planned scale/iteration before any training/cell. A null single world means name the next larger/constraint change, not another micro-tweak.
- **Never let VALUE be both the explorer and the judge (owner question, 19/12).** Sampling alternatives from softmax of the same search/value scores, then training that value from the resulting states, stays inside value's own basin: it can only re-rank near-ties the value already accepts and cannot discover a strategy the value underprices. Random/off-value exploration does step outside, but labels from random continuation are the value of that bad policy, not of a winning plan. To discover a new strategy, proposal must be value-independent (new world/rules/initial state, an independent teacher/opponent, or policy-level exploration) and the decisive judgment must be an independent outcome (actual win/margin in games, a fresh cell), with value serving only as baseline/fit; value R2/AUC/holdout never judges whether a strategy is new or better.
- **The goal is WIN, not margin (owner question, 19/12).** Margin is only a dense surrogate for training/ranking a value critic; the cell verdict is win+half-draw score (`aScore`), never average points/margin. A clipped-margin critic estimates score difference, not P(win); it can prefer higher-variance/higher-margin lines with worse win probability, and the ±60 clip ignores blowout size. Reports may use margin/points diagnostically, but acceptance/claims must be on actual win-rate cells; when optimizing a policy/objective for winning, use outcome/win-aligned advantage (e.g. `--adv-target outcome`, win=1/draw=0.5/loss=0) and verify by fresh win-rate cell.
- **After two consecutive null behavior-only/correctness pilots, stop micro-flags (self-audit 20/12, after L951-L959).** The next action must be a cheap pre-screen for a training-data/objective/architecture/constraint change or a written gate failure naming the missing `cheap_test`; do not spend another cycle on a single-seat search flag unless a common-path hidden-information/rule bug has a predeclared >1-pt expected effect. Correctness fixes are recorded honestly with no strength claim.
- **Do not be a hostage of inherited postulates (owner, 19/12).** Every recipe, critic target, threshold, metric, search flag, gate and "always been that way" assumption is a hypothesis, not an axiom: re-check the pipeline from the actual objective and say explicitly what is target vs surrogate. The owner explicitly authorized launching a fresh-context **read-only audit subagent** for pipeline/postulate re-checks (other subagents remain default-off); findings must be verified in code/data before acting. Standing audit checklist: (1) does every loss/target/reward/search score/acceptance metric measure or provably preserve actual win probability, or is it a proxy (margin, points, R2, AUC, Brier)? (2) are units/scales consistent across critic ensemble, search, phase/mulligan critics, playout/terminal leaves, and mixing outcome vs margin logits? (3) which component actually decides each action (value vs policy vs stop/junk gate)? (4) are flags/labels/tests live, fail-loud, and free of silent no-ops? (5) which historical constants/recipes/corpora/scale limits are artifacts rather than owner constraints? Only explicit owner constraints stay fixed: self-play-only training data grown from random-start zero lineage, no copying/imitation/external-opponent corpora of SMART/NETWORK/champion/any external play, champion as ruler only (no champion data/style/targets), C:-only/no D: writes, no main/served edits, no model/bundle deletion.

- **Verify a missing-information premise on the served model first (L1038/L1039).** Before proposing an unmasking/extra-input lever, check canonical feature-block weight norms in the served bundle and ablate that block on existing-pack rows; a duplicate-column mask does not make the model hand-blind (the served trio trains canonical `hand:*_hand`, masks only the duplicate `cards:in_my_hand_`, and its AUC drops ~0.8-1.3 pp when the canonical block is zeroed).
- **Archive-first; liveness/correctness is not quality (L1027-L1056).** Before designing any diagnostic, search the archived pre-compaction ledger plus current docs (closed families often predate L824). A correctness fix or decision-level behavior change proves only liveness; scale only with an independent pre-registered quality signal with stated power. Tiny subsample fits (e.g. 45k rows/2 epochs) are pre-screens, not candidate evidence.
- **Game-id splits keep integer dtype (L1027/L1029).** Pack game ids are `uint64` and can exceed 2**53/2**63; never round-trip them through Python lists/sets/floats into `np.isin`/`np.asarray` (it silently collapses distinct games and leaks validation rows). Keep `test_games` as a numpy array of `game.dtype` for splits/bootstrap and assert the exact held-out row count (`ml/tests/test_column_probe.py`).
- **League-pilot liveness is not VALUE data (self-audit 20/12, L1065-L1068).** A balanced league pilot with materially different action distributions between two own-lineage members proves liveness/diversity only; if the mixed states sit inside the existing critics' distribution (cross-trio prediction corr .9923, equal +1.4..+4.3 pt optimism, aggregate economy level) and prior league/past-self VALUE and co-evolution rows are NULL (L834-L861), do not train a brick on it or re-analyze the pilot. The next action must be a genuinely new self-play-only mechanism with a pre-registered independent positive <=200-game/<=15-min intermediate, or an explicit gate refusal naming the owner decision on a bounded offline training diagnostic exception (L1066/L982 Option C extension).
- **Anchor play claims to the confirmed baseline, not only a weak past self (self-audit 20/12, L1105-L1112).** Beating a weak past generation (`zero_cycle1`) is lineage/debug evidence only, never a "lead" or progress toward the ruler. Every fresh-lineage play pilot reports both the immediate peer and the confirmed baseline `zero_world_cond20k_vp` (or current confirmed baseline) with matched non-model flags, and states the absolute-baseline gap. Pack-metric superiority (L1107) never overrides a play-level deficit; use static per-type metrics only to explain where the model lacks information (L1112).
- **Verify flag equivalence and attribute by one component before scaling (L1105/L1106/L1111).** Before any head-to-head bundle pilot, mechanically diff both bundles' RUN.json non-model flags (e.g., `sell=false`); a behavior-relevant mismatch is a confounder unless declared as the treatment. When a full-generation bundle loses, isolate the harmful component with single-component diagnostic hybrids/pilots (values/phase/mulligan/policy) before launching the next generation's large corpus or another hybrid permutation; record the attribution result.
- **Generations pass a ladder rung; weak-parent self-play is a falsifiable assumption (L1113/L1114).** Corpus coverage/liveness licenses corpus scale only, not strength. Generation `k+1` must first show a held-out per-type/calibration improvement over generation `k` on its own-search distribution (diagnostic only) and a matched-flag play improvement vs the generation `k` peer (reporting absolute baseline level). If it fails to improve, record the falsification and name the next mechanism/constraint change; do not stack another generation on an unvalidated weak lineage.
- **A single <=200-game positive pilot is not enough to spend a 4k cell on a flag/parameter with no independent intermediate metric (self-audit 22/12, L1453/L1454).** The opponentWeight w=2 200-game pilot read .575/+10.84 margin but the 4k swapped cell read .507875 CI [.492,.523] NULL (w=0 harmed -9.47, so the flag is live). Before spending a 4k cell on a search/rule parameter, require either a predeclared monotone dose-response over >=2 nonzero levels separated beyond pilot SE, a decision-level mechanism intermediate, or independent prior evidence; otherwise treat the pilot as underpowered and do not escalate.
- **Small-effect candidates need powered play comparison (self-audit 20/12, L1206-L1209).** Fresh-lineage iterative candidates (value/phase/policy/exploration variants) typically produce 1-4 pp play shifts, while a single <=200-game pilot has SE ~3.5 pp and 400 pooled games SE ~2.5 pp. Use <=200-game pilots only for liveness/large-effect screens; do not accept or reject a near-neutral/high-value candidate on .48-.52 pilot splits. Where the candidate matters for the next parent/corpus, confirm with a gated standard 4k swapped cell (2k/direction, SE ~0.79 pp) or pooled >=1k games before adopting it, and treat unresolved pilots as unconfirmed rather than closure.
- **Two powered-cell nulls in a mechanism family force a world/data/objective change (self-audit 21/12, L1221-L1227).** A powered 4k swapped cell whose CI includes 0.50 or lies below ends that candidate line. After two such nulls in one mechanism family (e.g., value-critic variants trained on the same plain mirror self-play distribution), do not launch another seed/member/recipe variant on that distribution. The next action must change the training world/data distribution, objective, architecture or an owner constraint, and pass a fresh <=200-game/<=15-min cheap test before another heavy job or cell.
- **After consecutive null/negative micro-lever cells, stop sub-1pp 4k micro-cells (self-audit 23/12, L1510).** After L1502 blue fallback .4900, L1504 mixed, L1509 pairs parity .499625, L1489 ranker refit .5010 and L1495 scratch static fail, do not launch another 4k cell on a flag/constant/objective tweak whose predeclared mechanism effect is <1.5pp; require a structural mechanism change (new data/behavior world with a cheap positive intermediate) or a >1.5pp decision-level mechanism intermediate first. Correctness fixes that alter default behavior stay default-off until powered positive evidence.
- **Deployed static rules/constants need provenance and current-lineage recalibration (self-audit 22/12, L1488/L1490).** Any fitted rule weight, threshold or constant shipped in the player (e.g. MulliganRanker weights, junkMargin, policyTieMargin, phase gates) carries the pack/distribution it was fitted on; old-lineage constants drift silently. Check held-out calibration on the CURRENT player's self-play distribution, not only on the old fitting pack. Refit/recalibrate stale own-lineage rule components as first-class candidate levers: require held-out decision/calibration improvement plus live dose before a gated 4k cell (L1488 ranker refit: old AUC .6402/logloss .6847/+10.9pp bias -> .6519/.6537/+0.14pp; 200 pilot .5275/+2.07, live dose 4.26 vs 4.645 discards/seat). Prefer this over new neural-brick/architecture/sanity-only probes while neural static AUC is saturated.
- **Owner correction (22/12, L1482): the researcher is independent; do not gate ordinary self-play-only research on an owner decision.** L1478's owner-decision request is withdrawn; old-host pack transfer stays closed per the earlier owner ruling, and the agent chooses/executes own-lineage self-play-only mechanisms itself (mulligan cap dose was the next chosen step). Fixed constraints only: self-play-only own lineage, no copying/external/champion data, C:-only/no D:, no main/served edits, no model/bundle deletion, no subagents unless asked.
- **Within-menu ranking, not pointwise R2, is the intermediate for value refits (self-audit 22/12, L1477/L1479).** Search top1-top2 ensemble value gaps are sub-1pt (median 0.61pt, 68.7% <1pt, 95.7% <3pt) while critic MAE is ~13-18pts; trio members disagree on 50% of menus (leave-one-out flips 25.7%) but by <3pts. An anchored value refit needs held-out ranking/AUC gain >=+.003 on the new distribution with no per-pack regression, not only pointwise R2/calibration (replay8 gained R2 +.0030 but AUC +.0006 and regressed one pack, L1476); pointwise R2 alone never licenses a pilot/cell.
- **A fresh zero-origin gen0 branch must show positive play/static rung before a multi-generation ladder (self-audit 22/12, L1471/L1472).** Rich zero-origin seed gen0 bricks (L1468-L1471) were live and smoke-passed but read .020 aScore / -60.7 margin vs adopted L1444 in a 200-game pilot; old-host hybrid2 with baseline policy was .09. Do not launch a multi-generation self-play ladder from a gen0 that is far below the current peer without a declared strong bootstrap policy and a first positive rung; weak gen0 is not a value donor.
- **Freeze behavior/build identity before generation; running JVMs do not reload code (self-audit 21/12, L1336).** Before launching any >200-game generation or training, record `git rev-parse HEAD` plus the active rule/behavior flags and verify the compiled build includes every accepted fix. If code or a behavior rule lands while a job is running, label that output **pre-change** (e.g., L1332 fixed-rule corpus launched at 11:29 before L1334 mulligan ranker existed; its log has 0 `[MULLRANK]` lines, so it is fixed-rule **pre-ranker** data) and never credit it as coverage for the new behavior: use it only for the behavior it actually ran, and gate a separate corpus/cell for the new behavior.
- **A null or closure from a near-dead treatment is not evidence about the mechanism (self-audit 21/12, L1336).** Mulligan was closed on L824/L825 while the deployed path discarded only 68/36,000 seats (0.19%), policy MULLIGAN top1 .9975 was STOP, junkMargin 117 = +0.117 logit, and the critic was near-chance (AUC .5112/.5146); the null measured a near-no-op, not mulligan. After the own-lineage ranker was implemented, live pilot L1334 fired in 184/200 seats, 396 discards (1.98/hand), 0 with the STOP control, and read .5375 (95% CI [.4683,.6052], +5.225 pts; liveness passed, strength unconfirmed at n=200). Before closing a family, record live dose and inspect every gating component; if dose is ~0, fix liveness first, then demand a powered matched comparison rather than treating the old null as closure.
- **After a rule/feature fix, old-corpus and pre-fix measurements cannot license fixed-rule claims; verify the corrected quantity live (self-audit 21/12, L1330/L1331/L1336).** EosChasma `dMc` median 0 in the old 18k pack vs 2 in fixed-rule pilot; Aquifer added 32 MC in sampled old-rule uses; Martian Studies/GGH old labels are wrong for affected cards. A cheap fixed-rule pilot must show the corrected observable (not only unit tests) before scaling generation/training; keep old-rule data labeled as such.
- **External-ruler traces and two-private-player comparisons are measurements, never definitions of correct play (owner correction 21/12, L1335).** Champion midgame profile is one private player's outcome, not a target or proof of optimal allocation; own-lineage matched cells are primary, rulers only diagnose gaps. Never build a world/target/plan from champion statistics.
- **A single current-generation pack is not a replay substitute for VALUE refresh (self-audit 22/12, L1392/L1395).** On the new host only the current replay5 bundle and one 18k current-parent pack existed (old multi-generation packs absent). Next-gen value trios trained from scratch on that pack (static bias better, AUC slightly lower) and warm-started from replay5 both produced **large 200-game pilot harms** (.355 / .380, margins -12.5 / -12.7) with liveness/dose confirmed; the multi-pack replay diversity (five packs in replay5 L1368/L1373) is essential to preserve afterstate ranking. Do not train/replace value bricks on a single narrow current-generation pack; require multi-generation/multi-opponent own-lineage replay data or a different mechanism.
- **Static opening-hand card weights do not transfer to midgame hand menus (self-audit 22/12, L1397/L1401).** Applying the own-lineage 268-card mulligan-ranker weights to DISCARD_CARDS (200-game pilot HARM .425) and DRAFT_CARDS (powered 4k swapped cell pooled 1889W/2068L/43D = .477625 CI [.46215,.49310], margin -2.61) hurt despite live high dose; one-ply search/policy already optimizes contextual afterstates better than static card-quality weights. Do not replace search-governed midgame menus with static card-weight rules without a new contextual mechanism.

- **Planner evidence must declare completeness and use clustered uncertainty (self-audit 23/12, L1615).** Every planner diagnostic/gate/ledger row states the planner completeness config (`ares.fullround.maxActions`, opponent continuation model, leaf model/objective, K/determinization worlds) and is labeled **REDUCED** unless cap, opponent, and leaf completeness are audited with cap-hit/continuation counts; a fixture-green S7 suite only covers its fixtures, not the full mechanism. Store game/seed id in diagnostic JSON and report clustered game/seed CIs (row-level SE is exploratory only). After a positive-direction but underpowered result on a reduced config, fix the named binding reduced feature (e.g. default maxActions=2 truncating the round in 80/139 plans) instead of launching more fresh seeds of the same reduced config, and do not escalate to live pilot/4k on a reduced treatment as if it were the full mechanism.

## The instruments (what to run)

| need | command |
|---|---|
| generate a self-play corpus | `py -3 ml/gen_corpus.py --out DIR --games N` (champion flags by default; `--opponent-bundle DIR` = a LEAGUE corpus against a frozen past self, still self-play) |
| generate a PLAN world | `ml/plan_gen.py --tag w --arms 4 --phase-profile "5:0.35,1:0.25,2:0.2,4:0.1,3:0.1"` (a conditional world: `gen_corpus.py --phase-profile ... --phase-profile-when ... --phase-profile-condition opponentBlueAtLeast:2`; an opponent with its own plan: `--phase-profile2 ... --opponent-active-cards --opponent-bundle DIR`, which needs an `AGENT_V2` seat and is refused without one; the member is trained on world + own corpus, never world alone) |
| pack / merge corpora | `py -3 ml/pack_and_prune.py --data DIR --out PACK --candidates` (wraps `pack_dataset.py`, deletes raw on success), `ml/pack_merge.py` |
| train the card critics | `ml/train_value.py --packed P --out DIR --target margin --names ... --drop-prefix cards:in_my_hand_` |
| train the phase critic | `py -3 ml/train_value.py --packed P --out DIR --types PICK_PHASE --target margin --names C:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 6` (drop-prefix without names silently drops 0) |
| train the mulligan critic | `py -3 ml/train_value.py --packed P --out DIR --types MULLIGAN --target margin --epochs 4` (unmasked: champion mulligan drops 0, mask parity needed for brick gate) |
| train the policy | `ml/train_policy_ce.py --packed P --out DIR --prev PARENT` (a chain, never from scratch) |
| **is the candidate comparable?** | `py -3 ml/comparable.py --policy ... --value ... --phase ... --mulligan ... --lineage-cycle N --common-pack C:/ares/pack/served_net1282` (canonical pre-check; `league_run.py` also gates) |
| build bundle | `py -3 ml/make_bundle.py --out DIR --policy ... --value v1,v2,v3 --phase ... --mulligan ... --flags-from C:/ares/bundles/zero_world/RUN.json` |
| one cell | `ml/bundle_accept.py` (policy swap), `ml/league_run.py` (bundle/value matrix; `--games 2000 --swap` = 2k/direction = 4k pooled) |
| mulligan live count | `py -3 ml/mulligan_report.py --pack PACK` |
| a plan world | `ml/world_run.py` (brick gate -> guard -> A/B swap) |
| a night | `ml/night_loop.py` (ends in a verdict; `--prefer-phase` for a world) |
| a player profile | `ml/check_player.py --model DIR --games 60 --search --value-model ...` |
| the ledger | `docs/LEDGER.md` (append one row per question) |
