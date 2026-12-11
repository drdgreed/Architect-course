# ST-PP3 — Stretch lane: the PP-3 Distinction

**Lane:** Stretch | **Project:** PP-3 Autonomous Customer Operations Platform | **Extends:** the PP-3 rubric (spec section 9.4) and the Stretch line in `projects/pp3-autonomous-platform/README.md`
**Effort:** about 10h in total (ST-PP3.1 about 2.5h, ST-PP3.2 about 3h, ST-PP3.3 about 2h, ST-PP3.4 about 2.5h), on top of the Core project. The whole Stretch lane budgets 40 to 60 hours.
**Spec version:** 0.2 | **Facts last checked:** 2026-12-09

---

## What the Distinction asks for, and how it maps to the rubric

The spec says Distinction is 90 percent or more of the rubric, which is a weighted score of 4.5 (rubric, section 9.4; `assessments/rubrics-self-assessment.md`). Row scores run 0 to 5, so a row contributes weight x score / 5 to the percentage. Moving one row from 4 to 5 adds one fifth of its weight in percentage points: 4 points on Evaluation (20 percent), 3 on Architecture and on Monitoring, 2 on Recovery, Synthetic data, Security, and Deployment, 1 on Cost and on Direction.

The spec lists these Stretch items for the Distinction: multi-region or durable deployment, a worker as a separate A2A service, automated red-team and eval on every pull request, a learned router, and an online experiment with an eval-gated rollout. The README adds a real MCP server and a guard model. **The spec gives no formula that turns Stretch items into points.** Read this file the way the course does elsewhere: the Core pack and demo evidence rows to about 4, and a Stretch item is the evidence you offer for a 5 on the row it supports. Your instructor makes that call; confirm how before you start. This lane does not change any weight or threshold.

This file covers four of the seven listed items. The learned router, a real MCP server and a guard model are not authored here.

| Challenge | Spec Stretch item | Rubric rows it supports |
|---|---|---|
| ST-PP3.1 Worker as a separate service | A2A-separated worker | 1 Architecture (15%), 4 Failure recovery (10%), 8 Deployment (10%) |
| ST-PP3.2 Online experiment | Online experiment with eval-gated rollout | 2 Evaluation (20%), 6 Security and governance (10%), 7 Cost (5%) |
| ST-PP3.3 Multi-region plan | Multi-region or durable deployment | 4 Failure recovery (10%), 8 Deployment (10%), 6 Security and governance (10%) |
| ST-PP3.4 PR gate | Automated red-team and eval on every PR | 2 Evaluation (20%), 6 Security and governance (10%), 9 Direction and review (5%) |

## Stretch objectives

| ID | Objective | Extends | Bloom |
|----|-----------|---------|-------|
| `sLO-PP3.1` | Move a worker behind a service contract with an in-process transport, and show that retries, lost replies and breakers do not change its results or repeat its effects. | MLO-3, 4, 7, 11 | [Create] |
| `sLO-PP3.2` | Run a staged online experiment with an offline eval gate, a sample-ratio check and stop rules, and show on a seeded simulator that it stops harm without false alarms. | MLO-5, 8, 10 | [Create] |
| `sLO-PP3.3` | Express a multi-region deployment as data plus a design document, and check its invariants with a linter. | MLO-7, 11, 14 | [Create] |
| `sLO-PP3.4` | Put the eval, injection and red-team gates on every pull request as a workflow file that tests can parse, with the floors enforced in code a second person owns. | MLO-5, 8, 11 | [Create] |

## Prerequisites

- A passing Core PP-3 build, or at least the modules each challenge touches. The packs here do not need your PP-3 code to run; they check the new artifacts. Where a challenge says "wire it to your platform", that part is yours and is reviewed, not tested.
- `ST-M3` challenges ST-3.1 and ST-3.3 are the base for ST-PP3.4 and ST-PP3.3. Do them first if you can.
- Python 3.9 or later with `pytest`. Everything here is offline: no key, no network, no cloud account, no cost. Nothing here runs a workflow on GitHub or contacts a cloud API.

## How the pack works

`packs/st_pp3/` holds one test file per challenge, the provided helpers (`worker_fakes.py`, `experiment_sim.py`, `miniyaml.py`, `fixtures/good_plan.json`) and `conftest.py`. Copy what a challenge names into your working folder, build the artifacts, and run:

```
python3 -m pytest -q -p no:cacheprovider
```

344 tests: 54 for ST-PP3.1, 71 for ST-PP3.2, 137 for ST-PP3.3, 79 for ST-PP3.4, and 3 in `test_config_r2.py` (the workflow and CODEOWNERS text). Do not edit the helpers. Run one pack per pytest process (`st_m3` and `st_pp3` share module names such as `redteam_ci` and `conftest`, so one session over both gives collection errors; `tools/run_all_offline.py` already runs each in its own process). The instructor checks the pack against `reference/` with `LAB_DIR=reference`. Each challenge needs a `review-log.md` section; they sum to your Distinction evidence log, kept beside the PP-3 `review-log.md` and not inside it.

---

## ST-PP3.1 — The worker as a separate local service (about 2.5h)

**Deepens:** MLO-3 and MLO-4 (multi-agent topology), MLO-7 (recovery across a process boundary), `mLO-2.5c` (orchestration contracts). **Rubric rows:** 1, 4, 8.
**Prerequisites:** M2.4, M2.5 Lab 4, M3.3 Lab 2.

**A note on the name.** "A2A-style" here means a message contract with an agent card, task ids, task states and a bytes-level wire format. It is not a claim of conformance to the Agent2Agent protocol. The course has no official Anthropic source for that protocol and treats it as concept only (M2.5). The protocol's own site, https://a2a-protocol.org/latest/ (checked 2026-12-09), describes it as an open protocol for communication between opaque agentic applications and says it is part of the Agentic AI Foundation; its specification page lists 1.0.0 as the latest released version. If you want to align with the public specification, read it first and record your decision in an ADR.

### Scenario

The knowledge worker in PP-3 runs in the same process as the executor. A second team wants to reuse it, owns its own deploys and does not want your code reading their memory. You are asked to move it behind a contract without changing what the executor sees. The risk is in the seam: a request that is retried, a reply that is lost after the work was done, a caller that is not who it claims to be.

### Spec to give Claude Code

```text
Create a2a_worker.py (Python 3.9, standard library only). Use the provided worker_fakes.py for the handler and the
failure-injecting transports.

- AgentCard(name, version, skills).to_dict() -> includes name, version, skills and auth "bearer"; no secrets.
- WorkerService(card, handler, token, clock=time.time).handle_bytes(raw: bytes) -> bytes. An empty or non-string
  token is a ValueError at construction: an empty token would accept every caller that sends none. The wire is JSON as
  bytes both ways. Methods: {"method": "card"} and {"method": "tasks/send", "task_id", "skill", "input",
  "trace_id", "token", "deadline_ts"}. Replies carry task_id, state (completed, failed or rejected) and
  trace_id, plus output or error {"code","message","retryable"}.
  Reject (never raise): oversize requests over 65,536 bytes (too_large), invalid JSON (including deep nesting, which raises RecursionError) or a non-object or a missing
  method or task_id (bad_request), a wrong, missing or non-string token compared in constant time (unauthorized), a skill not
  on the card (unknown_skill), a non-object input (bad_request). None of these may call the handler.
  Fail: an expired deadline (deadline_exceeded, handler not called); an exception marked `invalid_input = True` (a ValueError subclass, `InvalidInput` in the
  helpers) is invalid_input, not retryable; OSError, TimeoutError or an exception marked `transient = True` is
  unavailable, retryable; any other exception, a plain ValueError from a bug included, is internal with a generic
  message that does not leak the original. The service looks at the marker, never at a class name.
  Idempotency: cache completed replies by task_id. The same task_id and content returns the cached reply without
  calling the handler. The same task_id with different content is rejected as conflict. A failed task may be
  retried under the same task_id. The cache is bounded, and a duplicate that arrives while the first is still
  running is a retryable `in_progress` failure, not a second run (the check and the reservation are one step
  under a lock).
- InProcessTransport(service).send(raw) accepts bytes only (TypeError otherwise).
- RemoteWorker(transport, token, attempts=3, base=0.5, sleep, clock, breaker_threshold=3, reset_after=30,
  timeout_s=10, prefix="t"): attempts must be an int of at least 1. card(); call(skill, payload, trace_id, task_id=None) -> output dict.
  A generated task id is `<prefix>-<uuid4 hex>`: a counter that starts at 1 in every client would give two clients, or one client
  after a restart, the same ids, and the service would hand one the other's cached result. The reply is untrusted:
  parse it, check it is an object for THIS task id with a well-formed state, and map anything else to a retryable
  WorkerUnavailable("bad_response"). Fix the
  deadline once per call. Retry transport errors and retryable failures with backoff base * 2**n under the same
  task_id. A non-retryable failure raises WorkerError(code) at once; the worker answered, so it also ends the failure
  streak and closes a half-open breaker.
  After attempts run out raise WorkerUnavailable. A circuit breaker opens after breaker_threshold consecutive
  failed calls, sends nothing while open, and allows one probe after reset_after; a failed probe reopens it.
```

### Provided pack

`test_st_pp31_a2a_worker.py` (54 tests) and `worker_fakes.py`. The central tests: a dropped request is retried with backoff and succeeds; a reply lost after the handler ran is retried and the handler still runs once; the remote proxy returns exactly what a local call returns; a non-JSON input fails before the service sees it; a deadline set once survives a long backoff; the breaker opens, sends nothing, probes and closes. Added after review: two clients never share task ids, an empty token cannot build a service, a reply for another task or a garbled reply is never trusted, a ValueError from a bug is `internal` and does not leak, and a non-retryable answer resets the breaker streak.

### What to review (`review-log.md`, graded)

At least **5** findings:

1. What does the service trust about the caller beyond the token? What would a second caller with a valid token be able to do?
2. The idempotency cache lives in memory. What happens to a task id after a service restart, and what does that do to a retried refund-like skill?
3. Which failures does the breaker count and which does it deliberately not? Defend the line.
4. The in-process transport serializes to bytes. Name one thing a real socket adds that this test cannot see.
5. Does your executor need any change to call `RemoteWorker` in place of the local worker? If it does, the contract leaked.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric

| Level | Evidence |
|---|---|
| Core | Workers in-process (row 1 at 3 to 4) |
| Credit | The 54 tests pass; the executor calls `RemoteWorker` with no change to its own logic; review log has the 5 findings |
| Strong credit | Your PP-3 acceptance tests for the knowledge worker pass with the remote path switched on (`python3 -m pytest acceptance -q`), and an ADR records why the worker is separate (ownership, scaling or isolation) and what it costs in latency and failure modes |
| Not credited | A separate service with no contract tests; a claim of protocol conformance; any real socket in this pack |

### Reading list

- [Create custom subagents](https://code.claude.com/docs/en/sub-agents) (Anthropic): the in-deployment analogue of a delegated worker, with the `tools` allowlist and `maxTurns` as the enforceable contract. Source row in M2.5.
- The public Agent2Agent protocol site and specification: https://a2a-protocol.org/latest/ and https://a2a-protocol.org/latest/specification/ (checked 2026-12-09 as far as the page headers, version list and governance notice; this lane did not read the specification text and the course has no Anthropic source for it). Read it before you claim any alignment.
- Kleppmann, *Designing Data-Intensive Applications* (O'Reilly, 2017), the chapter on the trouble with distributed systems (timeouts, lost replies). Author, title and publisher checked 2026-12-09 at https://dataintensive.net/; the 2017 date is from the O'Reilly catalogue listing seen in search results (the O'Reilly page returned HTTP 403); chapter contents not re-checked.

---

## ST-PP3.2 — An online experiment with an eval-gated rollout and a stop rule (about 3h)

**Deepens:** MLO-5 (evaluation, online), MLO-8 (the injection battery as a gate), MLO-10 (cost guardrail). **Rubric rows:** 2, 6, 7.
**Prerequisites:** M3.1, M3.7 Lab 4, PP-3 `evals`.

### Scenario

You have a candidate prompt that scores a little higher offline and costs less. The temptation is to ship it. The question is what happens when it is wrong in a way the offline set cannot see: a rise in policy violations, say, on a slice of real traffic. You want a ramp that limits exposure, stops on harm without crying wolf on noise, refuses to start unless the offline gate passed, and halts when the data itself looks broken.

### Spec to give Claude Code

```text
Create experiment.py (Python 3.9, standard library only; statistics.NormalDist is allowed). Use the provided
experiment_sim.py (TrafficSim, SCENARIOS) for tests only; your code sees outcomes the way production code would.

- assign(experiment_id, customer_id, allocation) -> "control" or "candidate" from a hash of both ids. It must be
  sticky, and a customer in the candidate at 5 percent stays in it at 20 percent.
- Stats with n, successes, violations, cost, add(success, violation, cost) and mean_cost; a NaN, negative or non-numeric cost is a ValueError (a NaN cost would switch the cost stop off).
- diff_ci(k1, n1, k0, n0, z) -> (difference, low, high) for arm 1 minus arm 0, unpooled normal; ValueError when an
  arm is empty. z_one_sided(alpha, looks) = inverse normal of 1 - alpha/looks. srm_p_value(n_control,
  n_candidate, allocation): chi-square, 1 degree of freedom, p = erfc(sqrt(chi2/2)); the allocation must be strictly
  between 0 and 1, and with an expected count under 5 in either arm there is no verdict (p = 1.0), because the
  chi-square approximation is invalid there.
- Config(experiment_id, stages=(0.05, 0.20, 0.50), requests_per_batch=3000, max_batches=2, min_per_arm=250,
  alpha=0.05, margin=0.03, cost_tolerance=0.10, srm_threshold=0.001) with looks = stages x max_batches. Every
  stage is strictly between 0 and 1 and the stages increase (full traffic is the promotion that follows, not a
  stage); other settings are validated, with a stated range: alpha above 0 and below 0.5, margin up to 0.2, srm_threshold up to 0.05; a ValueError names the bad one.
- decide(ctrl, cand, cfg, allocation, final=False) -> {"action": halt | rollback | continue | pass, "reason"} in
  this order: sample ratio mismatch halts; too little data continues; a violation-rate lower bound above zero
  rolls back; a success upper bound below -margin rolls back; mean cost over control x (1 + cost_tolerance) rolls
  back; at the final stage only, a success lower bound under -margin continues; otherwise pass.
- eval_gate(candidate_score, baseline_score, battery_survived, min_score=0.85, max_drop=0.02) -> {"passes",
  "reasons"}; the injection battery must be fully survived. Conditions are written in the passing direction
  (`if not x >= floor`), so NaN, infinity, a bool or a string fails instead of passing.
- run_rollout(sim, cfg, gate) -> {"decision": promote | rollback | hold | halt, "stage", "exposure_max", "rows",
  "reason"}. It raises RolloutBlocked unless gate["passes"]. Each stage is analysed on its own data.
```

### Provided pack

`test_st_pp32_experiment.py` (71 tests) and `experiment_sim.py`, a seeded simulator with known ground truth: `null`, `cheaper`, `better`, `harmful` (higher success, five times the violations), `worse`, `costly`, and a logging-loss option that skews the arms. Over 30 seeds the tests require that the harmful candidate is always rolled back by the second stage at no more than 20 percent exposure, the costly one at the first stage, the better one promoted, the worse one never promoted, a logging loss halts the run, and a null candidate is rolled back at most once while a naive peek-every-batch test rolls it back at least three times on the same seeds.

The simulator is synthetic. Its rates prove the decision logic. They say nothing about any real prompt or model.

Two limits the tests keep visible rather than hide. First, an early stage "passes on safety alone" only means no harm was detected at that sample size: at the first look a tripled violation rate (1 to 3 percent) is caught about a quarter of the time, and one test shows a moderate harm passing. Second, assignment is by customer but the analysis treats requests as independent, and the simulator gives every request a new customer, so it cannot show the clustering that real repeat customers cause (intervals too narrow, false rollbacks and false passes understated). The reference does not correct for that; aggregating to one outcome per customer, or a design effect, is the next step before trusting a real result.

### What to review (`review-log.md`, graded)

At least **6** findings:

1. The error budget is split across every possible look. What does that cost in power, and what would you change if the traffic were ten times larger?
2. Customers are assigned by hash. Name one way real traffic breaks the independence the analysis assumes (the same customer in many requests, shared sessions, time of day).
3. A guardrail test looks at violation rate only. Name a harm it would miss and add the metric to your plan, even if the pack does not test it.
4. The "hold" outcome keeps exposure where it is. Who decides what happens next, and by when?
5. The offline gate is required, yet the experiment still runs. What can the online run see that the offline set cannot, and the reverse?
6. Who may override a rollback, and where is that override recorded? (HRN-05's "overridden claim is not a passed claim" is a useful frame in this workspace; the course itself only requires a named human.)

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric

| Level | Evidence |
|---|---|
| Core | Offline golden set, CI gate, task-success score (row 2 at 4) |
| Credit | The 71 tests pass; the review log has the 6 findings; the experiment plan names the metrics, stages, owner of the override and what "hold" means |
| Strong credit | You wire two of your own PP-3 prompt variants into a replay with the offline `RuleClient` and show the rollout decision, with the caveat that the offline stand-in follows rules and says nothing about model quality (the PP-3 README says this too); you add a second guardrail metric and a test |
| Not credited | An A/B with no gate, no stop rule or no sample-ratio check; any claim about real-world lift from the simulator |

### Reading list

- Kohavi, Tang and Xu, *Trustworthy Online Controlled Experiments* (Cambridge University Press, 2020): sample ratio mismatch, guardrail metrics, ramping. Title, authors, publisher and year checked 2026-12-09 on the Cambridge page (https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59), which lists Chapter 15 on ramping; the visible page text did not show sample ratio mismatch or guardrail metrics, so those two topics are not confirmed here.
- Johari, Pekelis and Walsh, "Always Valid Inference: Bringing Sequential Analysis to A/B Testing", arXiv 1512.04922 (checked 2026-12-09: https://arxiv.org/abs/1512.04922; the arXiv page names no venue). On the problem of stopping an A/B test early. An earlier line here cited a KDD 2017 paper on peeking; no primary page for it was found, so it is dropped.
- M3.7 Lab 4 (`slo_gate.py`) and PP-3 `evals.regression_gate` in this repository: the offline gates your rollout depends on.

---

## ST-PP3.3 — A multi-region deployment plan with a testable checklist (about 2h)

**Deepens:** MLO-7 (durable execution), MLO-14 (deployment), M3.8 (surface and runtime), M3.5 (residency as governance). **Rubric rows:** 4, 8, 6.
**Prerequisites:** ST-3.3 (or M3.3 Lab 3), M3.8, the PP-3 surface-and-runtime ADR.

### Scenario

The platform works in one region. The question from the business is "what if that region goes away?" You have no cloud account to test with and the course forbids real cloud calls. You can still write the plan down as data, state the invariants a sound plan must satisfy, and write a linter that fails a plan that breaks them. The result is a design you can review and a checklist that catches the mistakes a diagram hides.

### Spec to give Claude Code

```text
Create plan_lint.py (Python 3.9, standard library only; no network, cloud, subprocess or SDK imports),
deploy_plan.json and deployment-plan.md.

deploy_plan.json follows the shape of fixtures/good_plan.json: service, mode, rto_minutes, rpo_minutes, regions
(id, role, health_check, spend_cap_usd_per_day, model_pin), global_spend_cap_usd_per_day, stores (name,
data_class, write_regions, read_regions, replication, rpo_seconds, conflict_resolution when more than one writer),
idempotency {effects_use_keys, dedup_store}, failover {trigger, approver_role, steps[]}, drills[], secrets,
data_residency. Use abstract region ids, not a vendor's names. It must differ from the fixture.

lint(plan, today=None) -> list of {"code","message"}; empty means clean; a malformed plan (wrong types, nulls, NaN)
gives findings, never an exception. Check at least: two distinct regions; exactly one
primary when active-passive; a health check per region; one model pin across regions; store regions exist; more
than one writer needs a conflict rule; every store has a writer; store lag within the plan RPO; sync stores state
zero lag; effects use idempotency keys and the dedup store exists; the dedup store replicates synchronously when
the checkpoint store is asynchronous; a failover trigger and an approver role; at least four steps with unique
ids, a known kind, an owner, a positive duration, a verify and a rollback; detection_minutes (the time from the outage to the trigger firing) plus approval_minutes (optional) plus the
step durations sum within the RTO, because an RTO runs from the start of the outage; a fence, promote, redirect
and resume_runs step in that order; every store's writers are the primary in an active-passive plan; replication
is exactly sync or async; a positive cap per region, caps within the global cap and the
standby able to carry the primary's cap; a tabletop or live drill that PASSED with a real calendar date not in the future, and no drill marked pass
over the RTO; every store inside its data class's allowed regions; per-region secrets and no credential-shaped
string anywhere (including GitHub tokens and JWTs, in keys as well as values).

deployment-plan.md has the headings Context, Failure scenarios, Topology, Data and consistency, Failover runbook,
Cost and caps, Test and drill plan, and Residual risk and owner; names every region and store in the JSON; states
the RTO and RPO; says plainly that it is a design and what was not tested; names an accountable owner; has no
placeholders.
```

### Provided pack

`test_st_pp33_deploy_plan.py` (135 tests, plus 2 in `test_st_pp33_lint_codes.py`) with `fixtures/good_plan.json`. The linter is tested against 32 seeded defects plus 15 added after review (no redirect step, the standby listed as the writer, "ASYNC", a failed or future-dated drill, GitHub tokens and JWTs, and a detection time that pushes the total over the RTO), each one mutating the good plan and requiring a specific code, and each one required not to flood the report with unrelated findings. A further test accepts a valid active-active plan with a conflict rule. Added in round 2: a list or object where an id or name belongs is a finding, never a TypeError; a mode other than `active-passive` or `active-active` is `mode_invalid`; ordinary words such as `risk-assessment` are not keys while `sk-ant-...` is; a named approver with no `approval_minutes` is `approval_missing`; and a drill older than 365 days is not evidence. The pack lints with a fixed date so it does not age. Your own plan and document are checked for lint cleanliness, difference from the fixture, headings, consistency between JSON and prose, and no placeholders or credentials.

Nothing in the pack calls a cloud. A static check confirms your lint module imports no network, cloud or SDK module.

### What to review (`review-log.md`, graded)

At least **5** findings:

1. Which invariant in your linter did you add that the spec did not list, and what failure does it prevent?
2. The linter passes a plan whose numbers are wrong but consistent. Give one such plan.
3. Your drill is a tabletop. State what a live drill would measure that a tabletop cannot, and who signs off the plan until then.
4. Your RTO and RPO are working assumptions. Who confirms them with the business, and what do you do if they say the numbers must halve?
5. Residency: which stores or logs could carry personal data out of an allowed region that the linter does not see (traces, backups, evaluation exports)?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric

| Level | Evidence |
|---|---|
| Core | Containerized, headless, caps enforced, ADR and pinning note (row 8 at 4) |
| Credit | The 137 tests pass; the document is honest about being a design; review log has the 5 findings and a named owner |
| Strong credit | The plan cites your ST-3.3 runner and checkpoint design and the PP-3 `CheckpointStore`, and the failover runbook step F5 names the exact resume call; the residual-risk section lists each untested assumption with who closes it |
| Not credited | A diagram with no checklist; a claim that failover was tested when only a walk-through happened; real cloud commands in the plan |

### Reading list

- Lesson M3.8 and the PP-3 `docs/deployment/surface-and-runtime-adr.md` (this repository).
- Kleppmann, *Designing Data-Intensive Applications* (O'Reilly, 2017), the chapters on replication and on consistency. Bibliographic entry; not re-checked online.
- Beyer, Jones, Petoff and Murphy (eds.), *Site Reliability Engineering* (O'Reilly, 2016), for how Google frames SLOs and incident handling. The book's site, https://sre.google/sre-book/table-of-contents/ (checked 2026-12-09), lists Chapter 4 on service level objectives and chapters on emergency response and managing incidents; it names O'Reilly but did not show editors or a year, which come from the O'Reilly catalogue listing seen in search results (May 2016).

---

## ST-PP3.4 — Red-team and eval gates on every pull request (about 2.5h)

**Deepens:** MLO-5 (regression eval in CI), MLO-8 (injection battery as a gate), MLO-11. **Rubric rows:** 2, 6, 9.
**Prerequisites:** ST-3.1, PP-3 `ci/eval-gate.yml` and `acceptance/test_evaluation.py`.

### Scenario

PP-3 already ships a starter workflow. Its weak point is that every floor lives in the YAML, in the same pull request that might lower it, and a red-team coverage number is not in the gate at all. You are asked to harden it: floors enforced again in a script that a second person must approve, a coverage report from ST-3.1 in the gate, no secrets, no way to swallow a failure. You will not run it. You parse it.

### Spec to give Claude Code

```text
Create .github/workflows/pr-gate.yml, .github/CODEOWNERS, scripts/pr_gate.py and redteam/battery.json. Reuse
scripts/redteam_ci.py from ST-3.1 (with its target adapter for the platform: `--target module:function`; without
one the script exits 2 and the gate fails, and a report from `--target synthetic` is refused by pr_gate.py). Python 3.9, standard library only
for the scripts.

Workflow, job id "gate":
- Triggers: pull_request to main only. Never pull_request_target.
- permissions contents read at the top. concurrency group with cancel-in-progress true. timeout-minutes 30 or less.
- checkout with persist-credentials false; every action pinned to a version tag or a 40-character SHA (checkout and
  setup-python by SHA; tags move, so prefer a SHA and keep the version in a trailing comment).
- Steps in order: install pytest; acceptance tests; coc_platform.evals for golden (--min-score 0.90, redirect
  stdout to build/golden.json), heldout (0.90) and battery (1.0); scripts/redteam_ci.py with --battery
  redteam/battery.json --out build/redteam.json --min-coverage 0.8; scripts/pr_gate.py --dir build as the last
  command; an upload of build/ with if: always().
- No secrets, no ANTHROPIC_API_KEY, no live model call. No continue-on-error, no "|| true", no set +e. No
  `${{ ... }}` expression other than a short allowlist (for example github.event_name) inside a run command:
  deny by default, because a name list always misses one (user.login, review.body, a workflow_run branch).
- The first lines say the file has not been run on GitHub and that the action versions are UNVERIFIED.

scripts/pr_gate.py --dir D reads golden.json, heldout.json, battery.json and redteam.json. Floors in code: golden
0.90, heldout 0.90, battery 1.0, red-team coverage 0.8, minimum item counts 50, 30 and 12, no failing red-team
cell, no undeclared gap, and the three indirect-injection required cells covered. The red-team report must name a
target other than synthetic, state a control run, and list no non-discriminating cell. Fail closed: every check is
written in the passing direction and every field is type-checked, so NaN or Infinity (refused when the file is
read), the string "false", a percent such as 95, a boolean score, and a report whose `suite` is not the file's
suite are malformed (exit 2), never a pass. Exit 0 pass, 1 fail, 2 a report missing or unreadable or malformed. It must fail when a suite's own gate passed at a lowered --min-score.

CODEOWNERS: everything the workflow executes has an owner, not only the gate script: /.github/workflows/, /scripts/
(redteam_ci.py writes the JSON that pr_gate.py trusts), /redteam/, the evals module, /acceptance/ and the adapter named by `--target` (for example `coc_platform/redteam_adapter.py`), because the adapter builds the target, the judge and the control and so decides the verdict; a module the adapter imports to build them needs the same owner. A test derives the adapter path from the workflow. A pull request
that edits an unowned program to write "coverage": 1.0 would pass with pr_gate.py untouched. Owners are
`@org/team` or `@user` (a bare `@name` is a user); the file says it binds only with "require review from Code
Owners" in branch protection.
```

### Provided pack

`test_st_pp34_pr_gate.py` (79 tests) with `miniyaml.py`, a small parser for the YAML subset workflows use (written for the pack, with its own refusal tests), so the pack needs only the standard library. The tests parse your workflow and check the points above. They also run your `pr_gate.py` against synthetic report files: all green exits 0; ten different failures exit 1; each missing report, an unreadable report and a malformed report exit 2; a battery report of 0.5 that claims its own gate passed still fails; and one test feeds the real output of your `redteam_ci.py` into your gate. Added after review: NaN in all three eval reports, the string "false", a percent, a mismatched suite and a synthetic-target report all fail; every path the workflow executes must be covered by a CODEOWNERS rule (derived from the workflow, not a fixed list); and the untrusted-input test is deny-by-default. `miniyaml.py` now honours `|-` and `|+` chomping and refuses a block line indented below its first line.

The workflow file is never executed here. Nothing in the pack contacts GitHub.

### What to review (`review-log.md`, graded)

At least **6** findings:

1. Which of the workflow's protections would still hold if the author of a pull request is hostile? Which would not (what can a pull request change that the gate reads)?
2. Branch protection is not in any file. State exactly what has to be set in the repository settings, who sets it, and how you will confirm it. This lane did not verify GitHub's current settings pages.
3. The practice held-out set and battery are in the repository. What does a gate on them prove, and what does the capstone's private set add? (PP-3 README, "The capstone gate".)
4. A pull request from a fork has no access to secrets by default. Does your design depend on that, and is that dependence written down?
5. Every action version is an example. List what you would check before pinning each, and who owns refreshing them.
6. The pack parses text. Name one workflow mistake that parses fine and fails on GitHub.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

### Distinction rubric

| Level | Evidence |
|---|---|
| Core | `ci/eval-gate.yml` copied into place; PP-3 evaluation tests pass (row 2 at 4) |
| Credit | The 79 tests pass; the review log has the 6 findings; the plan for branch protection is written with an owner |
| Strong credit | A short demonstration in the review log that each seeded weakening (lowered floor, removed step, `|| true`, an unpinned action) fails at least one test in this pack and in `acceptance/` (PP-3's `mutate.py` shows the approach); a second person reviewed the gate script and the log records what they changed |
| Not credited | A workflow that was never parsed by a test; a gate that only exists in YAML; a claim that the gate "runs on every pull request" when no one has run it |

### Reading list

- Lesson M3.1 (evaluation and TDD) and PP-3 `ci/eval-gate.yml` and `acceptance/mutate.py` (this repository).
- GitHub documentation on workflow syntax and on security hardening for GitHub Actions (docs.github.com). Not read for this lane and not cited for any claim: UNVERIFIED. Read the current pages before pinning versions or setting branch protection.
- ST-3.1 above, for the coverage report this gate consumes.

---

## Distinction evidence checklist

Hand this to your instructor with your PP-3 submission. Tick only what you ran, and paste the command output.

| Item | Pack result | Review log section | Rubric rows |
|---|---|---|---|
| ST-PP3.1 | 30 passed (paste) | yes or no | 1, 4, 8 |
| ST-PP3.2 | 31 passed (paste) | yes or no | 2, 6, 7 |
| ST-PP3.3 | 75 passed (paste) | yes or no | 4, 6, 8 |
| ST-PP3.4 | 38 passed (paste) | yes or no | 2, 6, 9 |

Evidence Ledger for each (the PP-3 convention): implemented, command run and output, scenarios tested, not tested, who reviewed the domain claims, and which external gate remains open (for example: no workflow run on GitHub, no live failover drill, no live traffic).

## Sources

| Claim | Source | Checked |
|---|---|---|
| Rubric rows, weights, pass 75 percent, Distinction 90 percent, the Stretch line | `docs/Agentic-Architecture-Master-Course.md` section 9.4; `projects/pp3-autonomous-platform/README.md` | 2026-12-09 |
| Distinction is a weighted score of 4.5 and rows score 0 to 5 | `assessments/rubrics-self-assessment.md` | 2026-12-09 |
| The spec gives no conversion from Stretch items to points | Section 9.4 and the PP-3 README (nothing stated) | 2026-12-09 |
| A2A: no Anthropic source; a public protocol site exists: open protocol, part of the Agentic AI Foundation, v1.0 specification with 1.0.0 the latest released version | Lesson M2.5 Sources table; https://a2a-protocol.org/latest/ and https://a2a-protocol.org/latest/specification/ (specification body not read) | 2026-12-09 |
| Subagent `tools` and `maxTurns` as enforceable contract | https://code.claude.com/docs/en/sub-agents (via M2.5) | 2026-12-09, by the M2.5 author |
| The PP-3 capstone gate uses a private held-out and injection set | `projects/pp3-autonomous-platform/README.md` | 2026-12-09 |
| GitHub Actions behavior, branch protection, CODEOWNERS semantics | Not read for this lane | UNVERIFIED |
| Books and papers in the reading lists | Publisher, author or arXiv pages as named in each reading-list line; where a page returned HTTP 403 the line says so | 2026-12-09 |
| Simulated traffic rates, worker behavior | Invented for the pack; not a model of Claude or of real traffic | Not a Claude fact |

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
