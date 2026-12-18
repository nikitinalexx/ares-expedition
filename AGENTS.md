# AGENTS.md - ares-expedition

Online port of *Terraforming Mars: Expedition Ares* (Spring Boot 3 + PostgreSQL, Angular in `frontend/`), with computer
players of different strength. Production is Heroku (auto-deploy from `main`).

**Where to go first**: `docs/WHAT_IS_TRUE.md` (current state, every claim with its ledger row) ->
`docs/LEDGER.md` (compact evidence; new rows from L824; full pre-compaction L1-L823 at
`C:/ares/tmp/LEDGER_full_97199609.md` and recover with `git show 97199609:docs/LEDGER.md`). Everything else was removed from `docs/` to
keep the live documentation tiny (only `docs/WHAT_IS_TRUE.md` and `docs/LEDGER.md`). Removed historical docs are in
`C:/ares/tmp/docs_removed_5a69381c.zip` (entries are `docs/<name>`) and git `5a69381c` (`git show 5a69381c:docs/<path>`); recover one only if its exact path is needed, never
browse them.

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

## HOW A PLAN IS MADE (subagents only when the owner explicitly asks)

**Default: no subagents unless the owner explicitly requests one** (e.g., the docs audit). When subagents are unavailable,
the same roles are done as an explicit adversarial self-review against raw code/data: write the FACTS and question first,
generate alternatives, then try to refute the plan before implementation. When subagents are allowed, use a fresh
co-planner to build/argue the plan and a separate adversarial critic to give the pre-run verdict; never just ask a
reviewer to agree with a finished conclusion. After a plan is exhausted, write a fresh plan from the current facts
instead of continuing on an empty queue.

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
6. **No external-opponent corpora** (owner, 30/11): self-play only for training data.
7. **THE DISK IS NEVER THE CONSTRAINT UNTIL AUDITED.** Run `py -3 ml/disk_audit.py` before any disk-driven shrink; C: only for new work, never write D:, never delete models/bundles. Latest snapshot 2026-12-18: C: free ~178 GiB; always use the audit for current free/classification. Raw corpus is packed once and raw deleted immediately; PROVENANCE and PINNED packs stay; EXPERIMENT packs are deleted after their ledger row closes; a rejected candidate's mix goes with it; never delete a pack still backing an active lead/candidate (currently `zero_ownplay_r1` and `zero_world_ow1*` are held). Authoritative pack classification is `ml/disk_audit.py`; existing packs include `cycle8`, `world_ps0`, `seed_zero`, `zero_ownplay_r1`, `served_net1282`, `champ1282sp`, `champ12sp`.
8. **Measure before you build:** standard cell is 4k swapped A/B (2k games/direction, SE ~0.79); 1k screens are noisy; fresh 8k confirm resolves ~1 pt. Historical 2k-cell ±2.5 / trio spread numbers are in archived ledger (L173/L204).
9. **Pack-row critic metrics are not play evidence (L833-L836):** VALUE is policy/opponent-dependent; a member can improve pack R2/calibration and still hurt afterstate ranking in search (2/3 VALUE refresh lost 2.3 pts, L836). Do not license a cell from snapshot-row calibration alone; test value changes as single-brick isolation or a coherent co-evolution, and train critics on the learner's own seat only (`--seats 0,1` for league corpora; mixed-seat labels can cost points).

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

## Continuous work loop (owner, 18/12)

A turn never ends on a status summary alone. Every reply either (a) leaves a background stage running while doing
useful non-overlapping work, or (b) immediately launches the next concrete analysis, implementation, candidate, or
cell. Never wait for the owner's confirmation for ordinary research. Auto-continuation `aut_289089fa4001RQvln51ZLp16Vg`
runs every 5 minutes through `C:/ares/tmp/auto_continue.ps1`, which checks for active non-watchdog `java`/`python`/`py` processes and an overlap lock and **skips the prompt entirely** while any research command is already running; otherwise it sends the continuation prompt. The 30-minute watchdog `aut_285e18713001hrl9NDCW0g1eDy` still handles reminder recharge, and the 24-hour self-audit `aut_288f3e9a8001Ji8jee6PIDe2IX` handles the mandatory meta-review.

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
