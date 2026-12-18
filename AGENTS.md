# AGENTS.md - ares-expedition

Online port of *Terraforming Mars: Expedition Ares* (Spring Boot 3 + PostgreSQL, Angular in `frontend/`), with computer
players of different strength. Production is Heroku (auto-deploy from `main`).

**Where to go first**: `docs/WHAT_IS_TRUE.md` (current state, every claim with its ledger row) ->
`docs/LEDGER.md` (compact evidence; new rows from L824; full pre-compaction L1-L823 at
`C:/ares/tmp/LEDGER_full_97199609.md` and git `97199609:docs/LEDGER.md`). Everything else was removed from `docs/` to
keep the live documentation tiny (only `docs/WHAT_IS_TRUE.md` and `docs/LEDGER.md`). Removed historical docs are in
`C:/ares/tmp/docs_removed_5a69381c.zip` and git commit `5a69381c`; recover one only if its exact path is needed, never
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
| `NETWORK` | old feed-forward net (`DeepNetwork`), on prod `main` |
| `AGENT` / `AGENT_V2` | the learned agent; `AGENT_V2` is the **second model set** (`-Dares.agent.models2`, `valueModel2`, `phase2`) |
| `AGENT_R` | the same agent, uniform random decisions |

Do not put ND4J/DL4J/CUDA back into `pom.xml` (inference is pure Java: `NNService` -> `PureJavaValueNetwork`). Do not push
to `main` or change `system.properties`/pom without an explicit ask.

## HOW A PLAN IS MADE (owner, 13/12): build it JOINTLY

**A plan is not written alone and then handed to a critic.** Every plan is built **jointly with at least one subagent** that
works on the plan itself - not only judging it afterwards. The sequence is:

1. **CO-PLANNER** (a fresh subagent, given the FACTS - the game's rules, the architecture, the constraints - and the
   question): it proposes, argues and edits the plan *with* me. This is where the plan is formed.
2. **I implement** the signed plan alone: the cells, the code, the instruments, the record.
3. **ADVERSARIAL CRITIC** (METHOD 27/28): the verdict on the plan before it runs, as today. The co-planner and the critic are
   different roles and should not be the same session when the plan is large.
4. **When the plan is exhausted** (a line closes, a refutation lands, the queue empties), a **new co-planner** is launched for
   the next plan - fresh context, same facts. The search never continues on an empty queue.

Why (owner): a plan built alone inherits the author's blind spot, and the critic can only refuse what exists. A co-planner
adds a second generator of options; the critic keeps the teeth. The record has both kinds of miss: plans that were refused
because they were built alone around a defect, and directions that stalled because no new plan was generated after a closure.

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
3. **The stop rules of a plan stop a LINE, not the search.** Pre-declared stop conditions (plan v3/v4) exist so a line is not
   run forever; they hand the search to the next line, they do not end it.
4. **If every lever inside the constraints is closed, the next move is to name and change a constraint** (a data source, a
   ruler, an architecture, a compute budget) - explicitly, as a proposal, with its cost, not as a verdict of impossibility.
5. **Never present "closed" to the owner as an endpoint.** He does not accept it and he is right: the record's closures are
   facts about designs, not about the possibility of a stronger player.

## The rules that cost nights (old full `METHOD.md` is in the archived docs backup)

1. **A treatment that changes BEHAVIOUR without changing the TRAINING DATA is a statement about the current player**
   (METHOD 1). A plan is tested by training a player in a world that plays it, not by nudging the current one (L418).
2. **Every change of plan gets an independent, adversarial critic; a direction closes only by its verdict** (METHOD 27/28).
   Dossiers: old `CRITIQUES.md` is in the archived docs backup.
3. **A correction carries its own uncertainty; prefer the design that cancels a bias to the one that estimates it**
   (METHOD 29: the A/B swap, not a borrowed mirror).
4. **A lesson that is not an executable check will be repeated.** Silent no-ops cost three nights (L410, L412, L416):
   every flag that can do nothing must fail, every cell runner deletes its stale output and fails on a non-zero exit, and
   `ml/comparable.py` refuses a comparison until the candidate's bricks are its own and at the champion's level.
5. **The ruler is the league of past selves**, never one matchup. `NETWORK` and `SMART` are anchors (L201: the best
   honest player is 48.8 % [47.3, 50.4] vs NETWORK - a coin flip).
6. **No external-opponent corpora** (owner, 30/11): self-play only for training data.
7. **THE DISK IS NEVER THE CONSTRAINT UNTIL IT HAS BEEN AUDITED (owner, 11/12).** C: held **~200 GiB free** before this work and
   47 GiB today, and C:/ares/pack alone holds **216 GiB**: the ares tree ALWAYS contains a lot that can go. When a run refuses
   for space, the FIRST action is py -3 ml/disk_audit.py and a deletion per the classes below - never a smaller experiment. The
   failed 48 GiB merge filled C: to **0.1 GiB** and killed the tool that was diagnosing it; D: has ~400 GiB and a pack written
   there escapes nothing (the audit scans every root and deletes on the pack's OWN root). A shrinking experiment because of a
   full disk is the owner's least favourite failure: **look for what can be deleted first, every time, without being asked.**
   **D: IS NOT FOR NEW WORK (owner, 10/12 and again 11/12)**: its throughput is too low - every NEW corpus, pack, run and cell
   writes to **C:** (the SSD). D: keeps what already lives there (frozen bundles) and may be deleted from, but nothing new is
   created on it, and "D: has 400 GiB" is NEVER a reason to write there: when C: is short, delete per the classes above.
   **Never delete models or bundles.** Corpora: pack once, delete the raw the moment the pack exists; delete a **mix** as soon as
   the member it trained exists - mixes are the largest objects on disk and two nights filled it (L521). The free space still
   fell from 200 to 60 GiB because every experimental world pack was kept forever, so retention is now a RULE with an
   instrument, `ml/disk_audit.py` (L548): a pack is **PROVENANCE** (a brick of a frozen bundle was trained on it) or **PINNED**
   (the gate's `fresh20k`, the neutral `planflat`, the measured own-play `onpolicy3`, `it3`, and the world a champion's mix can be
   rebuilt from) and stays; every other pack is an **EXPERIMENT** whose finding lives in the ledger and is deleted once its row
   is closed; a rejected candidate's mix goes with it. `py -3 ml/disk_audit.py` prints the classes before anything is deleted. **CLOSED BRANCHES (owner, 12/12)**: a pack whose only dependants are bundles listed in `ml/closed_branches.json` is
an EXPERIMENT whose row is closed - the bundles stay frozen, the 65 GiB they were trained on does not. The audit names
the dependants next to the pack, pins the rulers (`curr7net` and `champ1282sp` are the GATE packs by width), and
`--apply --delete-packs` deletes the class with verification (12/12: 63.2 GiB, C: 42.4 -> 105.6 GiB).
8. **Measure before you build**: one 2 000-game cell carries +-2.5; four identical trios span 42.2-50.9 (L173, L204).

## Research self-audit loop (mandatory, from the owner's research mandate)

Once per 24 hours of work, after two consecutive null/negative results, and at every major pivot, pause and
answer in writing (compact, evidence-based, no new doc):
1. **Why am I not getting results right now?** Diagnose the actual cause from recent evidence: wrong strategic
   question; wrong proxy/metric; treatment not live (bug/no-op); underpowered/confounded test; ruler mismatch;
   premature closure after one variant; noise-chasing; or drifting/bloated process.
2. **What exactly should change in my global research plan?** Name 1-3 concrete changes to questions, portfolio
   allocation, constraints, experiment design, or continuation/stop rules.
3. **What exactly should change in my research prompt / operating rules?** If the defect is systemic, persist the
   change in this file or the active mandate so later cycles inherit it; do not only patch the current plan.
4. **What am I avoiding or assuming without evidence?** What observation would falsify it?
5. **What is the single most informative next action?**

The audit is a control loop over the research process, not a substitute for experiments. Cite the actual recent
experiment/symptom, record the conclusion briefly (ledger row or current cycle report), fix what is broken, and
continue the search. It never ends in "closed" or "no idea left".

## The instruments (what to run)

| need | command |
|---|---|
| generate a self-play corpus | `py -3 ml/gen_corpus.py --out DIR --games N` (champion flags by default; `--opponent-bundle DIR` = a LEAGUE corpus against a frozen past self, still self-play) |
| generate a PLAN world | `ml/plan_gen.py --tag w --arms 4 --phase-profile "5:0.35,1:0.25,2:0.2,4:0.1,3:0.1"` (a conditional world: `gen_corpus.py --phase-profile ... --phase-profile-when ... --phase-profile-condition opponentBlueAtLeast:2`; an opponent with its own plan: `--phase-profile2 ... --opponent-active-cards --opponent-bundle DIR`, which needs an `AGENT_V2` seat and is refused without one; the member is trained on world + own corpus, never world alone) |
| pack / merge corpora | `ml/pack_dataset.py --data DIR --out PACK [--candidates]`, `ml/pack_merge.py` |
| train the card critics | `ml/train_value.py --packed P --out DIR --target margin --names ... --drop-prefix cards:in_my_hand_` |
| train the phase critic | `ml/train_value.py --packed P --out DIR --types PICK_PHASE --target margin --names ... --drop-prefix ...` |
| train the policy | `ml/train_policy_ce.py --packed P --out DIR --prev PARENT` (a chain, never from scratch) |
| **is the candidate comparable?** | `ml/comparable.py --policy ... --value ... --phase ... --mulligan ... --laps N` |
| one cell | `ml/bundle_accept.py` (policy, A/B swap), `ml/league_run.py` (value/bundle matrix, `--swap`) |
| a plan world | `ml/world_run.py` (brick gate -> guard -> A/B swap) |
| a night | `ml/night_loop.py` (ends in a verdict; `--prefer-phase` for a world) |
| a player profile | `ml/check_player.py --model DIR --games 60 --search --value-model ...` |
| the ledger | `docs/LEDGER.md` (append one row per question) |
