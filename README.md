# Agentic Architecture with Claude Code

**Version 0.2 (draft).** A self-paced course in building, evaluating, securing and operating production AI agents by directing Claude Code.

You do not type the code. You write the specification, the `CLAUDE.md` and the permission rules, you direct Claude Code to build against a provided test pack, and you review what it wrote. The review is graded as much as the result, because accountability for generated code stays with you.

The course teaches on one evolving product, the Customer Operations Copilot (COC), over three production projects. Everything runs on the Anthropic API and Claude Code. Cloud platforms such as Bedrock, Vertex and Foundry appear as decision exercises only, so you need no cloud account.

Read this first: [what is and is not verified](#status-and-honesty). Nothing in this course has been run against a live model or a live Claude Code session yet. The container builds have been run (see the table).

## Who it is for

A professional engineer, new to LLM systems or well past them. There are three lanes: Core (everyone), Stretch (harder variants for senior engineers) and Catch-up (extra scaffolding for newer ones).

**Prerequisites (D10, D18).**

- Professional engineering experience: you can read and review code, use the command line and Git, and understand basic HTTP and JSON. You do not need to write Python.
- No prior machine-learning or LLM experience. Milestone 0 builds the mental model and the working method.
- A Claude Code login, for example through a company Claude Enterprise seat. An Anthropic API key from the Console is optional: the labs and acceptance packs run offline, and [Access paths](#access-paths) says what a login alone covers and which homework steps need a key. Labs build on a mid-tier model and run bulk evals on the smallest tier. Each project carries a suggested spend cap.
- To run the offline packs yourself: Python 3.9 or later and `pytest`.

## Access paths

You need a Claude Code login. You do not need an Anthropic API key to start, because every acceptance pack runs offline against scripted fakes and the Claude Code labs use your login. The two routes below cover the rest.

| What you do | Claude Code login only (for example an Enterprise seat) | Login plus a capped API key (Console) |
|---|---|---|
| Labs and acceptance packs for all 21 modules and the three projects | Yes, offline | Yes |
| Labs that direct Claude Code (plan mode, hooks, skills, subagents, headless `claude -p`) | Yes | Yes |
| PP-1 live evaluation (`make eval`) | Yes, through the seat route: `export COURSE_LLM_ROUTE=seat`. `make eval` uses the model judge: about $1 to $3.30 at list price (measured 2026-12-12; the higher figure is a cold start). `make eval-lexical` is about $0.45. The default `SPEND_CAP_USD` of $5 covers either. See [`support/README.md`](support/README.md) | Yes, directly, with `SPEND_CAP_USD` |
| Homework that grades a live call to the Messages API, Managed Agents or a GitHub secret | No: these need a key or a credential. The lesson names each one and says who provides it | Yes |

An audit of the 171 labs, homework items and projects found that 126 need nothing beyond the login, 31 need a key only for an optional or secondary step, and 14 grade a live API step. Today the seat route covers PP-1; for the other live steps the lesson says what to do, either an offline pack, an optional step, or a step run with a key.

Three facts to know before you start:

- `claude -p` runs on your login. `claude --bare -p` does not: bare mode ignores the login and needs `ANTHROPIC_API_KEY`.
- A stray `ANTHROPIC_API_KEY` in your shell overrides the login in `-p` runs and bills the key. Unset it unless you mean to use it.
- A call through `SeatClient` costs about $0.004 when Claude Code's short prompt is cached (it stays cached for about five minutes) and up to about $0.03 after a pause. Measured on 2026-12-12, a full PP-1 eval of 66 calls cost about $0.43 at list price. A plain `claude -p` call without `SeatClient`'s settings carries Claude Code's full prompt, about 32,000 tokens, and costs about $0.08 to $0.10. All of these are estimates, not your bill.

## Lanes

Core is for everyone. Catch-up (an on-ramp: diagnostics, primers and hint ladders) and Stretch (harder challenges and Distinction evidence) are optional and never replace a Core gate. Start at [`lessons/lanes/README.md`](lessons/lanes/README.md), which says how to choose, the hours, and how to run a pack. The files are [`CU-M0`](lessons/lanes/catch-up/CU-M0.md) to [`CU-M3`](lessons/lanes/catch-up/CU-M3.md) and [`ST-M0`](lessons/lanes/stretch/ST-M0.md) to [`ST-M3`](lessons/lanes/stretch/ST-M3.md) plus [`ST-PP3`](lessons/lanes/stretch/ST-PP3.md). Nothing in them has been run live.

## Milestones and modules

Core effort is about 150 to 170 hours. These are estimates, not measured figures; `effort-calibration.md` explains how to re-baseline after a pilot. Each milestone ends in a production project that gates the next.

| Milestone | Modules (effort) | Gate |
|---|---|---|
| **0. Foundations on-ramp** (~15 h, test-out available) | M0.1 How LLMs actually behave (7 h) · M0.2 Directing Claude Code (8 h) | Foundations test-out (`SA-M0`) |
| **1. Retrieval and grounding** (~35 h) | M1.1 Prompting and structured output (9 h) · M1.2 Tool use (8 h) · M1.3 Retrieval fundamentals and architecture choice (8 h) · M1.4 Advanced and agentic RAG, RAG evaluation (10 h) | PP-1 |
| **2. Agentic orchestration** (~48 h) | M2.1 The agent loop (8 h) · M2.2 Memory and state (8 h) · M2.3 Workflow patterns (8 h) · M2.4 Multi-agent systems and topologies (9 h) · M2.5 MCP, A2A, contracts and human-in-the-loop (9 h) · M2.6 Claude Code extension surface (6 h) | PP-2 |
| **3. Production engineering** (~66 h) | M3.1 Evaluation and TDD for agents (10 h) · M3.2 Observability (8 h) · M3.3 Reliability and recovery (8 h) · M3.4 Security and guardrails, OWASP LLM Top 10 (9 h) · M3.5 Governance and responsible AI (7 h) · M3.6 Synthetic data (7 h) · M3.7 Cost and performance (7 h) · M3.8 Deployment surfaces, runtimes and model lifecycle (6 h) · M3.9 Stakeholder communication, SLAs, ADRs and handoff (4 h) | PP-3 and the held-out eval gate |

That is 21 modules, six mini-projects (`MP-1` to `MP-6`) and three production projects. Lesson files are in `lessons/`, named `M<x>.<y>-<topic>.md`.

## The three projects

All three share one fictional company and one product. Each folder holds a `SPEC.md` you give Claude Code, a `CLAUDE.md.template`, an offline acceptance pack, deploy starter files, and templates for the ADR and the review log.

| Project | What you direct Claude Code to build | Pass mark |
|---|---|---|
| **PP-1** [`projects/pp1-coc-knowledge-assistant`](projects/pp1-coc-knowledge-assistant) | A grounded RAG assistant: hybrid retrieval, citations, refusal and escalation, a faithfulness gate, a container behind FastAPI | 70 percent |
| **PP-2** [`projects/pp2-multi-agent-coc`](projects/pp2-multi-agent-coc) (about 45 h) | A router and specialist workers with orchestration contracts, a human approval gate for money-moving actions, and a headless deploy | 28 of 40 |
| **PP-3** [`projects/pp3-autonomous-platform`](projects/pp3-autonomous-platform) | The capstone: planner, executor and critic, observability, guardrails, a governance pack, cost caps and an eight-step demo | 75 percent; Distinction 90 percent |

## The learner's journey

One path through the course, from first session to the capstone gate. Each stop names the assets you use there.

```mermaid
flowchart TD
    A[Start: read this page, run the Quickstart] --> B{SA-M0 test-out<br/>43-item bank, 80%}
    B -- pass --> M1
    B -- not yet --> CU[Catch-up lane<br/>diagnostic, primers, hint ladders]
    CU --> M0[M0 Foundations: M0.1, M0.2]
    M0 --> M1[M1 Retrieval and grounding<br/>M1.1 to M1.4]
    M1 --> P1[PP-1 Knowledge assistant<br/>acceptance pack + review log + ADR]
    P1 --> M2[M2 Agentic orchestration<br/>M2.1 to M2.6]
    M2 --> P2[PP-2 Multi-agent COC<br/>approval gate, contracts, ADR]
    P2 --> M3[M3 Production engineering<br/>M3.1 to M3.9]
    M3 --> P3[PP-3 Autonomous platform<br/>evals, guardrails, governance, cost caps]
    P3 --> G{Held-out COC gate<br/>0.90 task success,<br/>all adversarial items pass}
    G -- pass --> D[Done. Optional: Stretch Distinction evidence]
    G -- fail --> P3
```

Inside every module the loop is the same:

1. **Read** the lesson (`lessons/M<x>.<y>-*.md`): the concept, then the lab.
2. **Specify.** In your own copy, write the spec and `CLAUDE.md`, and set permission rules. Work in plan mode first.
3. **Direct Claude Code** to build against the lab's provided tests. You do not edit the tests.
4. **Review** every diff it produces and write your findings, with evidence, in `review-log.md`.
5. **Check yourself** with the module's quiz and its scenario set (`SI-*`, pass at 70 percent).
6. **Milestone gate.** The project rubric, its acceptance pack, and an ADR that states the trade-off and the residual risk.

What you work with at each milestone:

| Milestone | Lessons and packs | Project assets | Assessment assets |
|---|---|---|---|
| 0 Foundations | `M0.1`, `M0.2`; packs `m0_1`, `m0_2` | none (working method and tooling) | `SA-M0` bank; formative quizzes |
| 1 Retrieval | `M1.1` to `M1.4`; packs `m1_1` to `m1_4` | PP-1: `SPEC.md`, `CLAUDE.md.template`, acceptance pack, `data/`, Dockerfile, compose, templates | scenario sets, `MP-1`, `MP-2`, rubric |
| 2 Orchestration | `M2.1` to `M2.6`; packs `m2_1` to `m2_6` | PP-2: contracts, approval gate, acceptance pack, deploy files | scenario sets, `MP-3` to `MP-5`, rubric |
| 3 Production | `M3.1` to `M3.9`; packs `m3_1` to `m3_9` | PP-3: planner, executor and critic starter, eval gate, governance pack, CI starter | scenario sets, `MP-6` judge, held-out gate, `eval/` |

Lanes sit beside the Core path and never replace a gate. **Catch-up** (`lessons/lanes/catch-up`, four files `CU-M0` to `CU-M3`, about 39 hours in total) gives a diagnostic, primers with small exercises, and a three-level hint ladder for each Core lab. **Stretch** (`lessons/lanes/stretch`, `ST-M0` to `ST-M3` and `ST-PP3`, about 49 hours) gives harder variants, scale challenges, reading lists and a Distinction rubric.

### Asset inventory

| Asset | Count | Where |
|---|---|---|
| Lessons (concept plus lab) | 21 | `lessons/` |
| Offline lab packs with reference solutions | 21, plus 12 lane packs | `lessons/m*_*`, `lessons/lanes/*/packs` |
| Production projects | 3 | `projects/` |
| Scenario items (`SI-*`) | 278 in 20 sets, given to enrolled learners | not in this edition |
| Quiz items | 148 (105 formative, 43 `SA-M0` bank), given to enrolled learners | not in this edition |
| Rubrics, autograder, AI judge and reviewer | 1 each (the autograder is given to enrolled learners) | `assessments/` |
| Held-out gate and golden sets | 1 gate | `eval/` |
| Seeded synthetic COC data generator | 1 | `synthetic-data/` |
| Decisions and smoke-test checklist | D1 to D34; sections A to H | `docs/` |
| Offline tooling (linters, runner, instructor split) | 48 suites | `tools/`, `smoke/` |

## How learning and assessment work

There is no cohort, so assessment is objective or checkable. Spec section 10 has the full design.

- **Acceptance packs.** Each project ships a provided test pack that you never edit. Claude Code builds until it passes. The packs run offline with no key.
- **Review log.** You log findings from reading every diff Claude Code produces, with evidence. `templates/review-log.md` in each project is the form.
- **ADRs.** Every project requires an architecture decision record that states the trade-off and the residual risk. `templates/adr.md` is the form.
- **Scenario items (`SI-*`).** 278 original scenario-based judgment items in 20 sets, one set for each of 20 of the 21 modules (all except M0.1). Pass is 70 percent per set. None are copied from a third-party source.
- **Quizzes.** 148 items: 105 formative checks for all 21 modules and a 43-item bank for the `SA-M0` test-out (pass at 80 percent).
- **Rubrics and the AI reviewer.** Rubrics for each summative assessment and project are in `assessments/rubrics-self-assessment.md`. In M3.1 you build an LLM-as-judge rig (`MP-6`); `assessments/judge/` holds the reference and its calibration notes.
- **Gates.** Between milestones, the project rubric and its acceptance pack. At the end, a held-out COC eval set that must score at least 0.90 task success, with every adversarial and edge item passing. The set learners hold (30 items, in PP-3's `eval/`) is a practice set; the capstone gate uses a private set the instructor supplies.

## Where everything lives

```
README.md                     this page
course-defaults.md            models, tools and conventions the labs assume
effort-calibration.md         how to re-baseline the hour estimates after a pilot
docs/
  Agentic-Architecture-Master-Course.md   the spec: objectives, content, rubrics, traceability
  DECISIONS.md                            settled decisions D1 to D34
  SMOKE-TEST.md                           everything not yet verified against the real thing
  _research/                              sourced Claude facts and the curriculum landscape study
lessons/
  M0.1-... to M3.9-...md      the 21 lessons (concept, then lab)
  m0_1/ ... m3_9/             the offline test packs and reference solutions for each lab
  _TEMPLATE.md                the lesson template
  lanes/                      Catch-up and Stretch lane files and packs (start at lanes/README.md)
projects/pp1-..., pp2-..., pp3-...   the three production projects
assessments/                  rubrics, judge (quiz bank, scenario items and autograder: enrolled learners)
eval/                         golden sets, metrics, the held-out gate runner
synthetic-data/               seeded, offline generator for COC data
demo/capstone-demo-runbook.md the capstone demo script
```

Each project and lesson pack has a `reference/` folder holding the instructor solution. Do not read it before you submit. If you host the course, keep it private.

## Quickstart

Every command below is taken from the README of the folder it belongs to. Python 3.9 or later and `pytest` are all the offline path needs.

```bash
# 1. Generate the synthetic COC data (offline, seeded)
cd synthetic-data
python3 generate.py --seed 42 --out out
python3 diversity_report.py --dir out

# 2. Quizzes and scenario items are given to enrolled learners (not in this edition)
cd ..
```

For a lesson lab, read the lesson, then follow its "how to run a test pack" note. The usual method is to copy the lab's `tests/` folder into your own project and run `python3 -m pytest tests -q --tb=short`. Some packs (M0.1, for one) default to the reference solution; set `CODE_DIR` to point them at yours.

For a project:

```bash
cd projects/pp1-coc-knowledge-assistant     # or pp2-..., pp3-...
cp CLAUDE.md.template CLAUDE.md             # adapt it; do this in your own copy, without reference/
python3 -m pytest acceptance                # red until Claude Code builds your code
LAB_DIR=reference python3 -m pytest acceptance   # checks the pack against the instructor solution
```

Work in plan mode first. Give Claude Code `SPEC.md`, read its plan, save the transcript, then build one module at a time and run that module's tests. PP-1 adds `make eval` (needs a key) and `APP_DIR=. docker compose up --build`. PP-2 and PP-3 describe their compose and demo steps in their own READMEs. Read those before you run anything that spends.

## Spend and safety

- **Set a cap before any live call.** Suggested caps are in each project README: PP-1 stops at `SPEND_CAP_USD` (default $5); PP-3 suggests about $20 for the whole build on a mid-tier model and $0.50 per live platform run (`COC_MAX_BUDGET_USD`). Price figures in the course are a snapshot dated 2026-12-09 and are UNVERIFIED against the live pricing page.
- **Keys stay in your shell.** Export `ANTHROPIC_API_KEY` in the environment. Never put it in a file, an image or a prompt. A seat login does not authenticate the Messages API, the Batches API, `count_tokens` or Managed Agents.
- **Offline by default.** The acceptance packs, the eval harness, the generators and the AI-judge tests use scripted fake clients. Nothing spends money until you set a key (or switch on the seat route) and ask for a live run.
- **Permissions.** Use plan mode, then `acceptEdits` with the allow, ask and deny rules in each `.claude/settings.json.template`. Do not use `bypassPermissions` outside a container or VM with no access to your files or credentials.
- **Synthetic data only.** Every person, company and order in this repository is invented. Do not add real customer data.

## Alignment

The certification alignment is given to enrolled learners.

## Status and honesty

The v0.2 refactor is a draft awaiting owner sign-off. Re-run on 2026-12-10, after a second independent code review (11 reviewers, 187 findings, all fixed or logged as deferred in `docs/_research/review/FIXES-code-review-r2-*.md`), the owner's D35 decisions, and a review of all 278 scenario items (`docs/_research/review/item-review-*.md`).

| Check | Result |
|---|---|
| `python3 tools/run_all_offline.py` (48 suites, Python 3.9) | 7,037 passed, 24 skipped, 4 failures expected by design (the HW-1.4 learner-submission tests in `m1_4`), 0 errors |
| PP-1, PP-2, PP-3 acceptance packs against `reference/` | 304, 488 and 492 passed |
| Mutation checks on the PP-2 and PP-3 packs | PP-2: 518 mutants, 496 killed, 22 equivalent, 0 real survivors. PP-3: 248 mutants, 236 genuine, all killed; 6 spec-silent and 6 equivalent |
| `tools/code_check.py` (37 static checks) and `tools/check_course.py` | 0 errors, 0 warnings; clean |
| Scenario items | 278 in 20 sets, 0 validation problems; length-bias limit enforced |
| Build smoke test on a real machine (Docker 29.8.2, Python 3.12, macOS) | Passed: fresh-venv installs, acceptance packs on 3.12 with the real dependencies, all 21 lesson packs, three image builds (non-root), PP-1, PP-2 and PP-3 `compose up` health, no key in any image, the PP-3 injection battery in a no-network read-only container, and the local replay of the CI gate |

The first build smoke run found three defects the offline suites could not (PP-1 `/ask` returned 422 with the real FastAPI, PP-1 crashed at start without a key, and the PP-3 image build used the wrong context). They are fixed and re-verified. Run the checks yourself with `python3 tools/run_all_offline.py` and `python3 smoke/build/run_build_smoke.py` (a dry run until you add `--run`).

**Verified:** the offline tests above, with scripted fakes standing in for the model; the build and container behaviour listed in the table; and the facts cited in `docs/_research/`, as read from official pages.

**Not yet verified:** any live API call (structured-output spelling, usage fields, caching, batch behaviour), any behaviour in a live Claude Code session, Python 3.9 and 3.11 installs, the real GitHub Actions run, vulnerability and secret scans with `trivy`, `pip-audit` and `gitleaks`, base-image digests and dependency pins, price and model-ID snapshots, the hour estimates (no pilot yet), and an independent human review of the domain content and the 278 scenario items. `docs/SMOKE-TEST.md` (instructor edition) lists each open item and how to check it. The course is not production-ready until that list is closed.

## Read next

- [`docs/Agentic-Architecture-Master-Course.md`](docs/Agentic-Architecture-Master-Course.md): the full spec, with objectives, rubrics and traceability matrices.
- `docs/DECISIONS.md` (instructor edition): the decisions already settled (D1 to D34) and why.
- `docs/SMOKE-TEST.md` (instructor edition): what is still unproven.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
