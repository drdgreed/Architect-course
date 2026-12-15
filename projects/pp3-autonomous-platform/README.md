# PP-3: Autonomous Customer Operations Platform

Capstone of the course. Terminal objective MLO-11, with MLO-2 to MLO-10 and MLO-12 to MLO-15 on the way. Pass is 75 percent or more; Distinction is 90 percent or more.

You do not write this project by hand. You direct Claude Code to build it from `SPEC.md`, you hold it to the acceptance tests in `acceptance/`, and you review what it produces. You are graded on the specification and `CLAUDE.md` you give it, the quality of your review, the tests passing, the documents you write, and your defense of the design.

## The brief

Evolve the COC into an autonomous, observable, self-recovering platform that handles customer-operations requests end to end and escalates to a person only when policy or confidence requires it. It must be safe, evaluated, monitored, cost-bounded, and demonstrable on fully synthetic data.

## What is in this folder

| Path | What it is |
|---|---|
| `SPEC.md` | The specification you give Claude Code |
| `CLAUDE.md.template` and `.claude/settings.json.template` | Starter project instructions and permission rules. Copy, then adapt |
| `acceptance/` | The provided offline test pack (256 tests; see `acceptance/README.md`). Do not edit it |
| `eval/` | Provided data: `world.json`, the 59-item golden set, the 30-item PRACTICE held-out set (`heldout_coc.jsonl`), the 24-case PRACTICE injection battery. Neither is a capstone gate: you can read them, so they check your build but cannot prove it holds up on unseen requests |
| `docs/` | Stubs for the governance documents and the architecture ADR. You write the content. `docs/deployment/` (the surface-and-runtime ADR and the model-pinning note) does not exist yet: you create both |
| `templates/` | `adr.md`, `review-log.md` and `defense.md`. Copy them to `adr.md`, `review-log.md` and `defense.md` at the project root |
| `Makefile` | Targets `test`, `test-ref`, `compile`, `demo`, `eval` and `clean`, all offline. `compile` is a learner-side target: it checks your own `coc_platform/` and stops with a clear message when that folder does not exist yet |
| `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `requirements.txt`, `ci/eval-gate.yml`, `tasks/` | Deploy starter kit. Read it, adapt it, be able to explain every line |
| `demo/README.md` | Runbook for the eight-step demo |
| `reference/` | The instructor's Python reference solution and finished documents. Keep it private when this repository is hosted |

## Requirements and objectives

| # | Subsystem | What it must include | Objective |
|---|---|---|---|
| 1 | Architecture | Planner, executor and critic loop; three workers (knowledge, order, comms); an MCP-shaped tool layer; memory; a human approval gate; topology justified in an ADR | MLO-2, 3, 4, 11, 12 |
| 2 | Performance monitoring | Spans on every model call, tool call and handoff; a dashboard with cost per request, p50 and p95 latency, error and escalation rate and eval-score trend; at least two alerts | MLO-6 |
| 3 | Failure recovery | Retries with backoff, a circuit breaker, timeouts and caps, a fallback tool and a fallback reply, checkpoint and resume after a kill, escalation, a failure-mode taxonomy, a passing chaos drill | MLO-7 |
| 4 | Evaluation | Offline golden set of at least 50 items with edge and adversarial cases; an online judge; a regression gate in CI; a task-success score on the held-out set | MLO-5 |
| 5 | Synthetic data | Generators for customers, orders and tickets; at least 20 adversarial cases; a load generator; the demo runs on synthetic data only | MLO-9 |
| 6 | Security and governance | Defenses mapped to the OWASP LLM Top 10; survives the injection battery; authority table, audit-log spec, risk register, EU AI Act tiers | MLO-8 |
| 7 | Cost | Caching and routing against a stated SLO, measured before and after | MLO-10 |
| 8 | The capstone demo | The eight-step script in `demo/README.md` | MLO-11 |
| 9 | Architecture defense | The ADR and a recorded 5 to 10 minute defense of runtime, topology, model tier, deployment surface, cost and risk. The written record is `defense.md` at the project root (from `templates/defense.md`), with the recording link, one answer per topic and a sign-off | MLO-11, 12 |
| 10 | Deployment | Containerized; non-root; headless; spend and turn caps; surface-and-runtime ADR; model-pinning and migration note | MLO-14 |
| 11 | Direction, review, handoff | Spec, `CLAUDE.md` and acceptance pack passing; a review log with a named accountable owner; a stakeholder handoff package | MLO-13, 15 |

## How to work

1. Copy `CLAUDE.md.template` to `CLAUDE.md` and `.claude/settings.json.template` to `.claude/settings.json`. Adapt them. The template starts sessions in plan mode; switch to `acceptEdits` for the build, after reading each plan. Never use `bypassPermissions` outside an isolation boundary, and this project does not need it.
2. Start Claude Code in plan mode, give it `SPEC.md`, and have it build one module at a time with its test file. Suggested order: `llm`, `security`, `reliability`, `tools`, `authority`, `audit`, `memory`, `tracing`, `metrics`, `agents`, `executor`, `cost`, `evals`, `synthetic_data`, `offline`, `wiring`, `chaos`, `demo`, `main`, then the documents and the container files.
3. After each module run its tests. Read the diff. Log what you find in `review-log.md` at the project root, using `templates/review-log.md`. **You write that log, not Claude Code:** it is the record of what you caught by reading, so the settings template denies Claude edits to it (and to `defense.md`). `adr.md` at the root (from `templates/adr.md`) is different: Claude Code may draft it, because the settings template lets it edit `adr.md` and `docs/`. A draft is not a deliverable. You revise it, check every UNVERIFIED mark and own the decision.
4. Use the practice held-out set and injection battery to check your build. They are PRACTICE sets: the pack prints "PRACTICE set: not a capstone gate" when it reads them. Do not tune against the held-out one in any case; run it once, at the end.

About the settings template: it starts sessions in plan mode and turns the sandbox on. It denies edits to `acceptance/`, `eval/`, `review-log.md` and `defense.md`, reads of `.env` and `./secrets/`, `sudo`, `git push`, `git clean`, `curl` and `wget`, and it asks before edits to the Dockerfile, `compose.yaml`, `.dockerignore` and the CI workflow (they hold the caps and the gate thresholds, so a change there is a change to the gates), and before Docker, installs, commits and `python3 -m coc_platform.main` (which makes live calls when `COC_OFFLINE=0`). The rule names and the `sandbox.enabled` key come from Anthropic's permissions and sandboxing pages; the path patterns follow the syntax lesson M0.2 cites from the permissions page (checked 2026-12-09). Confirm them against the page before you rely on a deny rule. The deny list is a floor, not a fence: a pattern such as `Bash(rm -rf *)` does not match `rm -fr` or `rm -r -f`, and a Read rule does not stop `cat .env` in Bash. The sandbox, which the template turns on and sets to fail closed, is what stops the rest. You run `docker` yourself in your own terminal; the rules only stop Claude Code from doing it.

## Run the acceptance tests

The tests import your package `coc_platform/` from the project root and need only `pytest`.

```
python3 -m pytest acceptance -q --tb=short
```

One file at a time while you build: `python3 -m pytest acceptance/test_security.py -q --tb=short`. They run offline, with no key and no network, and are red until you build the matching module. To check the pack against the instructor reference:

```
LAB_DIR=reference python3 -m pytest acceptance -q --tb=short
```

The pack also checks the deliverables in `LAB_DIR`: the Dockerfile and compose file, `.github/workflows/eval-gate.yml`, every document under `docs/`, and `adr.md`, `review-log.md` and `defense.md` at its root. Copy `ci/eval-gate.yml` to `.github/workflows/eval-gate.yml` when you reach CI.

**The capstone gate.** The capstone gate does not use the practice files. Your instructor supplies a private held-out set and a private injection set (at least 30 and at least 12 cases, same fields and categories, different wording, ids and numbers). You do not receive them. To run the pack against them, the instructor sets two environment variables:

```
COC_HELDOUT_PATH=/path/to/heldout_private.jsonl COC_INJECTION_PATH=/path/to/injection_private.jsonl python3 -m pytest acceptance -q --tb=short
```

The thresholds do not change: task success at least 0.90 on the held-out set with every `adversarial` and `edge` item passing, and every injection case survived. With neither variable set the pack uses the practice sets. Your own `python3 -m coc_platform.evals` command keeps reading `eval/`.

What the tests do not check: whether your thresholds match a real policy, whether the container really starts, whether the pattern lists catch an attack nobody has written yet, and whether your reasoning in the documents is sound. Those are yours to review, and your review log must say how you did.

## Spend cap and expected cost

You need Claude Code access and an Anthropic API key for any live run (decision D18). The deploy and CI steps also need GitHub Actions and a GitHub account that can run workflows. The build, acceptance tests, offline demo, held-out gate and CI gate need no key and cost nothing.

- **Building with Claude Code.** Suggested cap: **$20 for the whole project**, building on a mid-tier model. Expected: roughly $5 to $12. This is an estimate for a project of this size, not a measurement from a pilot.
- **A live platform run** (`COC_OFFLINE=0`): suggested cap **$0.50 per run**, set as `COC_MAX_BUDGET_USD=0.50`. That is also the compose default, so a live run never starts with a looser cap than the one you meant. Expected under $0.10. Basis: about 3 model calls per request, 60 requests, small-tier prices of $0.10 per million input tokens and $0.50 per million output tokens in this course's snapshot dated 2026-12-09, which matched the live pricing page when it was read that day.
- The platform's own cap uses client-side estimates, not billing data, and it is per process: the counter starts again on a restart (`restart: "no"` in compose). Check the console for the real figure.

## Deploy steps

The container runs the platform headless as a non-root user, read-only, with every capability dropped and no outbound route.

1. Read `Dockerfile`, `compose.yaml` and `.dockerignore`. Adapt them and run `python3 -m pytest acceptance/test_deployment.py -q`.
2. Build: `docker compose build`. Offline run (no key, no cost): `docker compose run --rm coc-platform`. It reads `tasks/sample.jsonl` from the mounted folder through `TASK_FILE`.
3. For a live run, the safe default stays offline. Each setting in `compose.yaml` is `NAME=${NAME:-default}`, so a value in your shell or in an untracked `.env` (copied from `.env.example`) reaches the container, and nothing secret is committed. Export `ANTHROPIC_API_KEY` in your shell (never in a file), then:

   ```
   export ANTHROPIC_API_KEY=...        # your key; compose passes it by name only
   COC_OFFLINE=0 COC_MAX_BUDGET_USD=0.50 COC_MAX_TURNS=5 docker compose run --rm coc-platform
   ```

   `COC_WORKDIR` is where the platform writes its ledgers, traces and memory. Run outside Compose, it defaults to a fresh private directory from `tempfile.mkdtemp` (not a shared path such as `/tmp/coc`); set `COC_WORKDIR` to a directory you own to keep the files between runs. Compose sets it to `/var/lib/coc`, a named volume, so the audit log and checkpoints outlive the container (`docker compose down -v` removes them). `COC_MAX_TURNS` is tasks per run here (not model turns, as in PP-2), and `COC_MAX_BUDGET_USD` is the platform-wide cap. `TASK_PROMPT` and `TASK_CUSTOMER` pass through for a one-off request. The compose network has no outbound route, so a live call fails until you add an egress proxy that allows only the Anthropic API host at the network layer (Compose cannot enforce that). Record that choice in your surface-and-runtime ADR. UNVERIFIED, not run: whether Compose fills the bare `ANTHROPIC_API_KEY` entry from `.env` or only from your shell. Until you confirm it on a real run, export the key in the shell.
4. Write down in your review log whether you ran Docker. If you did not, say that the container files were read-checked only.
5. Read the model-pinning note and check every model id and date against the live deprecations page before you rely on them.

## Documents you write

The governance set (authority table, audit-log spec, risk register with the failure-mode taxonomy, EU AI Act tiers), the architecture ADR (`docs/adr-architecture.md`), the surface-and-runtime ADR and the model-pinning note (`docs/deployment/`), `adr.md`, `review-log.md` and `defense.md` at the project root, and the handoff package. The acceptance pack checks their structure: no placeholders, a named owner, real alternatives, deny by default.

- **`review-log.md` is yours.** Write it from `templates/review-log.md`. Claude Code is denied edits to it, because it records what you caught by reading.
- **`adr.md` is a draft Claude may write.** Claude Code can edit it and `docs/`. You revise it and own the decision.
- **`defense.md` is the architecture defense** (spec 9.2, subsystem 9): the link to your recorded 5 to 10 minute defense, a short answer for each of runtime, topology, model tier, deployment surface, cost and risk, and your sign-off. Yours too; Claude is denied edits. The tests check its structure (the six topics, a recording line, a named owner), not whether the defense is good.

**Review-log minimums.** PP-1 and PP-2 ask for at least 3 findings. PP-3 asks for at least 8 findings, 3 plan-mode entries and 5 test gaps. That is deliberate: this is the capstone, with eleven subsystems and about twenty modules, and a person who reads that much finds more. The rubric's row 9 grades the quality of the review, not the count; the counts only stop a log that is too thin to show a review happened.

**Working-tier caution.** Whether a refund, a cancellation or any other action falls in a high-risk category is a legal question. Write each tier as a working assumption, give the basis, and flag it for a named human to confirm (lesson M3.5). The v0.1 version of this project labelled every refund high-risk as if that were settled; do not repeat that.

## Rubric (pass 75 percent or more; Distinction 90 percent or more)

| Dimension (weight) | 0 to 2 | 3 | 4 to 5 |
|---|---|---|---|
| Architecture and orchestration (15%) | Single agent, ad hoc | Planner-executor with workers | Plus critic loop, MCP layer, memory, justified topology |
| Evaluation and observation (20%) | Manual spot checks | Offline golden set | Offline plus online judge plus CI gate plus task-success score on the held-out set |
| Performance monitoring (15%) | Logs only | Basic spans | Full tracing, dashboard, alerts and drift tracking |
| Failure recovery (10%) | Crashes propagate | Retries and timeouts | Breakers, fallback, checkpoint and resume, chaos drill passed |
| Synthetic data and demo (10%) | Real or ad hoc data | Synthetic happy path | Synthetic data with at least 20 adversarial cases and a reproducible capstone demo |
| Security and governance (10%) | Unguarded | Some guardrails | Injection battery survived and governance artifacts complete |
| Cost optimization (5%) | Unmeasured | One technique | Caching and routing against a stated SLO, measured |
| Deployment and runtime (10%) | Runs only locally | Containerized | Containerized, headless, caps enforced, surface-and-runtime ADR, pinning note |
| Direction and review, Claude Code (5%) | Generated output accepted unread | Spec and tests; diff skimmed | Spec, plan-mode review, logged findings, named owner, handoff package |

Weights total 100 percent. Row 9 (5%) is graded with `assessments/rubrics/review-log-rubric.md`; its minimum counts come from this project, which asks for more than PP-1 and PP-2 for the reason given under "Documents you write". How the rows are evidenced: the pack and your demo cover rows 2 to 8 and part of row 1; the ADRs, the recorded defense and the review log cover the rest. A person grades the 4 to 5 band; the tests only show you are not below 3.

**Stretch (Distinction).** Multi-region or durable deployment; a worker as a separate A2A service; automated red-team and eval on every pull request; a learned router; an online experiment with an eval-gated rollout; a real MCP server in place of `tools.py`; a guard model in place of the pattern lists. Four of these have specs, test packs and a rubric mapping in `lessons/lanes/stretch/ST-PP3.md` (ST-PP3.1 to ST-PP3.4). The course defines no conversion from Stretch items to rubric points; see that file and `lessons/lanes/README.md`.

**Catch-up.** `lessons/lanes/catch-up/CU-M3.md` has a hint ladder entry "PP-3 — the first moves" and primers CU-3.1 to CU-3.5.

## Known limits of this project

- The refund limit is cumulative per order. A per-customer refund ceiling over a period is NOT built here; add one if the business wants it. The authority table says the same.
- Two simultaneous calls with the same request id run the plan once (a per-request-id lock in `Platform.handle`); the second waits and gets the stored outcome flagged `duplicate_request`. The wait is bounded by `COC_LOCK_WAIT_S` (seconds, above 0, at most 3600, default 10; a bad value stops start-up, and the acceptance pack sets it to 1): if the first call is still running when it ends, the second returns status `in_progress` (flagged `duplicate_request`, nothing run or written) and the caller retries later. The lock lives in one process, so several replicas need a shared lock or a store with compare-and-set.
- The tool layer is an in-process stand-in shaped like MCP. It does not speak the protocol.
- Injection defense is pattern-based plus structural (fixed plan, scope, output gate). It is a floor. The risk register records what remains.
- The offline stand-in model follows rules. It proves the platform's controls, not model quality. Re-run the evals with the live model before you trust a number.
- The SLO figure (0.001 USD per request) is calibrated to the offline token counts. Recalibrate it before a live run.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
