# ST-M2 — Stretch lane, Milestone 2: Agentic Orchestration

**Lane:** Stretch | **Milestone:** 2 | **Challenges:** ST-2.1 to ST-2.4
**Effort:** about 14h on top of the Core milestone (ST-2.1 3h, ST-2.2 3.5h, ST-2.3 4h, ST-2.4 3.5h)
**Extends:** M2.1, M2.3, M2.4, M2.5 and PP-2 (`projects/pp2-multi-agent-coc`); ST-2.4 also uses M3.1
**Spec version:** 0.2 | **Facts last checked:** 2026-12-09 (from the Core lessons' Sources tables; see Sources below)

---

## Who this is for

You finished the Core labs without much struggle and want harder questions. Each challenge here takes a Core idea one step past where Core stops: search instead of a single path, a router that learns, a specialist behind a network boundary, a loop that grades its own output. The method is the same as Core. You direct Claude Code with a spec, you run a provided acceptance-test pack, and you read the diff and write a graded `review-log.md`. You do not hand-write the Python.

Two things are different. The packs here are tougher: they test failure behaviour, measurement discipline and cost, not only the happy path. And every challenge asks for a measured claim with a number, an interval or a table. A challenge without its measurement is not finished.

## How the packs work

Each challenge has a folder under `lessons/lanes/stretch/packs/st_m2/` with `conftest.py`, provided fakes and tests, and a `reference/` folder holding the instructor solution. Copy the tests and fakes next to your own work and run `pytest -q`. Do not read `reference/` until your own tests pass (or you have a written plan for why they will not). The instructor check is:

```bash
cd lessons/lanes/stretch/packs/st_m2/st_m2_1
LAB_DIR=reference python3 -m pytest -q -p no:cacheprovider -o addopts=''
```

All four packs run offline on Python 3.9 with the standard library and pytest. No API key, no network, no real data. The models are fakes with scripted behaviour. Where a challenge offers an optional live run, it goes through a small injectable client, never sets sampling parameters, states a suggested cap, and is not needed for credit. Live model IDs come from the Core lessons' Sources (`claude-haiku-5-5` for bulk runs, `claude-sonnet-5-5` for building); check the models page before a live run.

| Pack | Folder | Tests (reference run) |
|---|---|---|
| ST-2.1 | `st_m2_1/` | 38 pass |
| ST-2.2 | `st_m2_2/` | 42 pass |
| ST-2.3 | `st_m2_3/` | 70 pass, 3 skipped (loopback, need `ST_LOOPBACK=1`; with it, 73 pass) |
| ST-2.4 | `st_m2_4/` | 63 pass |

## Stretch objectives

| ID | Objective | Bloom | Deepens |
|----|-----------|-------|---------|
| `sLO-2.1` | Compare a search-based planner with a ReAct loop on quality and cost, using an injected cost meter and the same problems for both. | Evaluate | `mLO-2.1b`, `mLO-2.1d` |
| `sLO-2.2` | Build a router that learns from labeled traffic, measure it on a split that cannot leak, calibrate its confidence, and route doubt to a human queue. | Create | `mLO-2.3b`, `mLO-2.3c` |
| `sLO-2.3` | Host one PP-2 specialist behind a separate local service, with a contract and a client that survives each failure mode. | Create | `mLO-2.5a`, `mLO-2.5c`, `mLO-2.4d` |
| `sLO-2.4` | Add an evaluator-optimizer loop to PP-2's replies with a stop rule, code-owned invariants and a measured, paired delta. | Evaluate | `mLO-2.3b`, `mLO-2.1c`, `mLO-3.1d` |

## Distinction evidence (Milestone 2)

Each challenge is scored on its Distinction rubric, 0 to 3 on four rows, so 0 to 12. A score of 8 or more earns **credit** for that challenge. Distinction evidence for Milestone 2 is credit on any three of the four challenges, each with a reviewed `review-log.md`. This threshold is a proposal for the pilot (decision D15 keeps hour and score values provisional until then); the instructor may adjust it.

---

# ST-2.1 — Search versus ReAct on a planning task

**Deepens:** M2.1 `mLO-2.1b` (plan-then-execute and ReAct), `mLO-2.1d` (when the loop is the wrong tool); the M2.1 stretch line (Tree-of-Thoughts or LATS-style search, compare cost against quality)
**Effort:** 3h | **Prerequisites:** M2.1 Labs 1 and 2 done; you can read a `stop_reason`-driven loop (`lessons/m2_1/reference/agent_loop.py`)

### Scenario

A planning agent for a warehouse robot picks one move at a time. It is cheap and usually right, and it fails in a predictable way: it follows the move that looks best now and never backs out of a dead end. Your lead asks whether a search over several candidate plans is worth its extra model calls. "It feels smarter" is not an answer. You will build both on a small task where the right answer is checkable, and put a price next to the quality.

The task is deliberately a toy: reach a target number from a start number with three operations (`add7`, `dbl`, `sub3`) in at most five steps. The environment is exact, so success is a fact and not an opinion. That is the point. Real planning tasks rarely let you check success for free, and the report you write should say so.

### Spec to give Claude Code

```text
Create search.py (Python 3.9, standard library only). The caller passes in the model client
(client.messages.create(model=, max_tokens=, messages=) -> reply with .content text blocks and
.usage.input_tokens/.output_tokens) and a CostMeter. No sampling parameters. No network.

Prompt contract: the first line is "TASK: act", "TASK: propose" or "TASK: score", followed by the
lines "STATE: <int>", "TARGET: <int>" and "OPS: add7,dbl,sub3". Replies: act -> JSON {"op": name};
propose -> JSON {"ops": [names]}; score -> a number from 0 to 10.

- OPS: add7 n+7, dbl n*2, sub3 n-3.
- CostMeter(in_usd_per_m, out_usd_per_m, cap_usd=None): charge(usage) counts one call and the tokens;
  cost_usd property; raises BudgetExceeded once the cap is passed (the charge that crosses it still counts).
  Prices and the cap are validated: NaN, infinity, a bool, a string, a negative price or a cap of 0 or less is
  a ValueError, because a NaN cap never trips (every comparison with NaN is false) and would silently switch
  the control off.
- Problem(start, target, max_steps=5); Result(solved, path, status, calls, cost_usd); replay(problem, path)
  applies a path with the real operations and returns True only if it lands on the target in max_steps.
- react(client, meter, problem): one "act" call per step; stop on the target, on max_steps, on an invalid
  op (status "bad_action") or on the budget (status "budget"). No backtracking. The shape of the model's reply
  is checked before use: an op that is a list, null, a number or an unknown name is "bad_action", never an exception.
- tot(client, meter, problem, breadth=3, beam=3, prune_visited=True): beam search. At each level call
  "propose" for each frontier state, apply up to `breadth` valid distinct ops, skip states already visited,
  call "score" for each new state (unparseable score counts as 0), keep the best `beam` (ties keep proposal
  order; a NaN score counts as 0; a proposal that is not a list of op names proposes nothing). The CODE checks
  the goal when it applies an op; it never trusts the model to say "done".
- compare(problems, client, make_meter, breadth, beam): run both on the same problems, each with a fresh
  meter; return per method n, solved, solve_rate, mean_calls, total_cost_usd, cost_per_solved_usd (None if
  nothing solved).
Do not change fakes.py or the tests.
```

### Acceptance tests

The pack is `st_m2_1/test_st21_search.py` with `st_m2_1/fakes.py` (a fake model that is short-sighted: it prefers states closer to the target, so it walks into dead ends exactly where real greedy planners do). Thirty-eight tests check, among other things (the first fourteen are the core behaviour, the rest are the malformed-reply and meter-validation cases added after review):

- one model call per ReAct step, and ReAct fails most of the provided trap problems;
- the tree search solves every trap problem and each returned path **replays** on the real operations;
- the tree search costs more calls than ReAct on an easy problem, stops at the cost cap and says so, survives an unparseable score, and saves calls when visited states are pruned;
- the comparison reports quality and cost per method, and `cost_per_solved_usd` is `None` rather than a division error when nothing is solved.

### Steps

1. Plan mode first. Read the plan; check it keeps goal-checking in code.
2. Give the spec; let Claude Code implement against the tests; run them yourself.
3. Run `compare()` on the provided easy and trap problems with prices you inject (any consistent pair, for example 1.0 and 5.0 USD per million tokens, since the fake has no real price). Write `results.md` with the table and three sentences: where search paid for itself, where it did not, and what would change the answer on a real task.
4. Vary `breadth` and `beam` over at least four settings and add one more row or plot to `results.md`: solve rate against mean calls.
5. Optional live run (not needed for credit): wire a real client behind the same interface and run ten problems per method. **Suggested cap: USD 2**, set in the Console workspace before you start if you hold a key, plus `cap_usd` on the meter. Without a key, skip it or run 3 problems per method with a `claude -p` completer; it is not needed for credit. Measure and report what it actually costs. If you do it, note that real replies will not match the strict reply format on every call, so count malformed replies as a metric.

**Review (graded):** log at least 4 findings in `review-log.md`. At least one must examine what happens when the model's score is wrong but plausible, as opposed to unparseable. At least one must say what the visited-set pruning assumes about the task and when that assumption fails.

### Distinction rubric (0 to 3 each)

| Row | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Measurement | No comparison | One run, one setting | Table over the provided problems, both methods, cost per solved | Adds a sweep over breadth and beam with a stated reason for the setting you recommend |
| Honest limits | Claims search is better | Notes the task is a toy | Names the checkable-success assumption and what breaks without it | Also sizes the extra cost for a real task from your own numbers, flagged as an estimate |
| Review | Under 4 findings | 4 findings, none about model error | Required findings present, each with evidence | Also proposes a test that would catch the weakness you found, and it fails on a plausible wrong version |
| Extension | None | Describes a LATS-style variant in words | Implements one change (for example backing up a score with a second sample) and measures it | Measures it against the base search with the same problems and reports whether it paid for itself |

### Reading list

- Yao et al., "Tree of Thoughts: Deliberate Problem Solving with Large Language Models" (2023), arXiv 2305.10601 (checked 2026-12-09: https://arxiv.org/abs/2305.10601).
- Zhou et al., "Language Agent Tree Search Unifies Reasoning Acting and Planning in Language Models" (2023), arXiv 2310.04406 (checked 2026-12-09: https://arxiv.org/abs/2310.04406; the arXiv title has no commas). The authors are Zhou, Yan, Shlapentokh-Rothman, Wang and Wang.
- Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022), arXiv 2210.03629 (checked 2026-12-09: https://arxiv.org/abs/2210.03629).
- Anthropic, "Building effective agents": the stopping-conditions and simplicity advice (https://www.anthropic.com/engineering/building-effective-agents).

Titles, authors, years and arXiv numbers of the three papers were checked against their arXiv abstract pages on 2026-12-09. The papers' claims were not re-read for this lane.

---

# ST-2.2 — A router that learns its routes

**Deepens:** M2.3 `mLO-2.3b` (routing), `mLO-2.3c` (pattern selection on cost and reliability); the M2.3 stretch line (learn the routes from labeled traffic, report the confusion matrix, not only accuracy)
**Effort:** 3.5h | **Prerequisites:** M2.3 Lab 2 (routing with a fallback route); M3.1 Segment 3 helps for the reading of intervals

### Scenario

The support team's router asks a model to classify every message. It is accurate enough, and it is the most-called step in the system. A teammate points out that you already have two thousand labeled tickets. A small model trained on them could answer in microseconds, at no per-call cost, and could say how sure it is. The risk is that it will be confidently wrong on traffic it has not seen. Your job is to build it, measure it on data it cannot have memorized, and make doubt go to a person.

Data is synthetic: `st_m2_2/traffic.py` generates labeled messages in four routes (billing, technical, refund, general), with overlapping vocabulary and **exact duplicate messages on purpose**. Duplicates are how learned routers get inflated scores: the same text lands in train and test.

### Spec to give Claude Code

```text
Create learned_router.py (Python 3.9, standard library only). Rows are {"text", "route"}.
- tokenize(text): lowercase words and numbers (digits stay, so "refund order 123" and "refund order 456" are different messages).
- split(rows, seed, val_frac=0.2, test_frac=0.2) -> (train, val, test): remove exact duplicate texts
  first (compare tokenized, normalised text), then split each route separately (stratified), seeded.
- NaiveBayes(alpha=1.0).fit(rows): multinomial naive Bayes on word counts with Laplace smoothing;
  ValueError on empty rows; log_scores(text) -> (per-route log scores, number of known words).
- Router(model, temperature=1.0, threshold=1.01): the default threshold sends everything to a person until one is
  chosen on validation; temperature must be a finite number above 0. probabilities(text) is a softmax of the log scores
  divided by the temperature; with NO known words it returns the uniform distribution and a known-word
  count of 0. route(text) -> {"route", "predicted", "confidence", "fell_back"}: when the confidence is
  below the threshold, or no word is known, route is "human_queue" and fell_back is True.
- accuracy(router, rows) (raw top-1, ValueError on empty); confusion(router, rows) -> {true: {pred: n}};
  log_loss(router, rows); expected_calibration_error(router, rows, bins=5).
- fit_temperature(model, val_rows): grid search for the temperature with the lowest validation log loss.
- choose_threshold(router, val_rows, min_accepted_accuracy, z=1.645): the lowest confidence threshold at which
  the Wilson lower bound of the accepted rows' accuracy on validation reaches the target; 1.01 if none does.
  The lowest threshold that merely reaches the target on validation lands exactly at the target on the data it
  was chosen on, so held-out accuracy falls below the target about half the time (24 of 40 split seeds at 0.95).
  The lower bound cut that to 4 of 40, at the price of lower coverage. z=0 gives the old, optimistic rule.
- Empty input to evaluate, log_loss, fit_temperature or choose_threshold raises ValueError("need at least one row").
- evaluate(router, rows) -> n, coverage, human_queue_rate, accuracy_on_accepted (None if nothing accepted),
  correct_rate_overall.
- route_with(router, text, routes, default="human_queue"): the M2.3 routing shape; ValueError if the
  default is not a route.
- build_router(rows, seed, min_accepted_accuracy): fit on train; fit temperature and threshold on val; score
  test for the report only, after every choice is made (no fitting decision reads it). A NaN or non-numeric threshold is a ValueError, and a router whose threshold is NaN still sends everything to the human queue. The report carries the val and the test numbers side by side
  (`accepted_accuracy_gap`) and a duplicate count (`duplicate_report`: duplicates dropped, and how many had
  conflicting labels). A corpus too small to give every split a row is a ValueError that says so.
Do not change traffic.py or the tests.
```

### Acceptance tests

`st_m2_2/test_st22_learned_router.py` (22 tests). The ones that matter most:

- the traffic contains duplicates, and after `split` no normalised text appears twice anywhere and no text crosses a split boundary;
- every split holds every route, test shares are sensible, and the split is deterministic per seed;
- held-out accuracy beats the guessing floor, the confusion matrix accounts for every test row;
- text with no known words (empty, nonsense, punctuation only) goes to the human queue even at threshold 0;
- raising the threshold never lowers the human-queue rate; a threshold of 1.01 sends everything to a person;
- calibration by temperature lowers held-out calibration error across five different splits;
- the chosen threshold meets its target on validation, and accepted traffic is more accurate than raw traffic;
- over 40 split seeds the held-out accuracy of accepted traffic falls below the target in under 20 percent of seeds with the default lower bound, and in over 40 percent with `z=0`: both numbers are asserted so the test notices if the metric stops discriminating.

### Steps

1. Plan mode. In the plan, check which split each fitted quantity uses. Reject any plan that tunes anything on test.
2. Implement against the tests; run them.
3. Run `build_router` on three different seeds and report accuracy, calibration error before and after, the threshold, coverage and human-queue rate. The numbers move between seeds. Say by how much, because that spread is the honest uncertainty of a 120-row test set.
4. Compare against the M2.3 model-based router on the same test rows by scripting a fake classifier of your own, or run it live (optional; **suggested cap USD 1**, one short call per test row on the smallest model tier; on a seat, use the fake classifier or run 20 rows through `claude -p`). State the cost per thousand routed messages for each approach, using only prices you read from the pricing page that day.
5. Write `results.md`: the confusion matrix on test, which route pairs are confused and why (look at the vocabulary), and a recommendation: replace, keep, or use the learned router first with the model as a second opinion on low confidence.

**Review (graded):** at least 4 findings. Required: one about leakage (what would have happened if you had split before deduplicating, shown by an experiment, not argued); one about what the temperature fit assumes about future traffic; one about a message class the training data does not cover and where it will go.

### Distinction rubric (0 to 3 each)

| Row | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Split discipline | Tunes on test or leaks duplicates | Splits correctly, no evidence | Shows the leakage experiment and its inflated score | Also shows how much the test score moves over seeds and reports an interval |
| Calibration and fallback | Fixed threshold, no calibration | Calibrates, picks threshold by hand | Fits both on validation, reports coverage against accuracy | Plots or tabulates the coverage-accuracy trade-off and names the point you would ship and who approved it |
| Drift awareness | None | Mentions drift | Builds a shifted test set (new phrasing) and measures the drop | Adds a monitor rule (for example fallback rate over a window) that would flag the shift, with a test |
| Review | Under 4 findings | 4, no experiment | Required findings with evidence | Also records one decision you rejected and why |

### Reading list

- Guo, Pleiss, Sun and Weinberger, "On Calibration of Modern Neural Networks" (2017), arXiv 1706.04599: the temperature-scaling method this challenge uses on a much smaller model (checked 2026-12-09: https://arxiv.org/abs/1706.04599; title, authors and year match; the paper's claims were not re-read).
- Anthropic, "Building effective agents": the routing pattern and its customer-support example (https://www.anthropic.com/engineering/building-effective-agents).
- Selective classification and the reject option: the idea that a classifier may abstain when unsure and is judged on accuracy against coverage. This lane names no specific paper for it; find one yourself and cite what you actually read.

---

# ST-2.3 — Host a PP-2 specialist as a separate service (A2A-style)

**Deepens:** M2.5 `mLO-2.5a` (what A2A is for), `mLO-2.5c` (orchestration contracts); M2.4 `mLO-2.4d` (error and trust across an agent tree); the PP-2 README stretch line ("host `policy_agent` as a separate service")
**Effort:** 4h | **Prerequisites:** M2.4 Labs 4 and 5; M2.5 Lab 4 (contracts); you have read PP-2 `SPEC.md` sections 4.8 and 5

### What this challenge is, and what it is not

M2.5 teaches A2A as a concept only, and no Anthropic page the course relies on describes it. The protocol's own site (https://a2a-protocol.org/latest/, checked 2026-12-09) describes A2A as "an open protocol enabling communication and interoperability between opaque agentic applications", says it is part of the Agentic AI Foundation (the page footer names The Linux Foundation), and refers to an "A2A v1.0 specification" (https://a2a-protocol.org/latest/specification/ lists 1.0.0 as the latest released version). This challenge asserts nothing about the wire format beyond that, and the course did not read the specification itself. What you build is **A2A-style**: a separate process that exposes one specialist behind a small HTTP interface, with a descriptor, a task endpoint and an explicit contract. The paths, field names and status codes are this course's own design. If you later want real A2A interoperability, read the specification yourself and treat this design as a sketch to compare against. Do not claim the result is A2A-conformant.

### Scenario

The policy team owns the policy specialist and wants to deploy and scale it on its own schedule, in its own container, with its own spend cap. The planner keeps calling `policy_agent.run(task, ctx)`, but now the worker is on the far side of a network boundary. Networks fail in ways local function calls do not: slow, down, half-answering, answering with the wrong thing, answering twice. Your planner must not hang, must not run a refund-adjacent task twice, and must not trust the reply as if it came from its own code.

### Spec to give Claude Code

```text
Create agent_service.py (Python 3.9, standard library only) and contract.json.

Worker interface (PP-2 SPEC 4.8): worker.name and worker.run(task, ctx) -> dict with exactly the keys
agent, ok, answer, confidence, needs_human, data.

SERVER
- AgentService(worker, token="", max_in_flight=4). handle_request(svc, method, path, body=b"", headers=None)
  -> (status, dict) is a pure function.
- GET /health -> 200 {"status": "ok"}, no token needed. Every other route needs header X-Agent-Token,
  compared in constant time, and FAILS CLOSED: 403 when the configured token is empty or the header is
  missing or wrong. GET /descriptor -> 200 with name, version, endpoints, task_fields, protocol.
- POST /tasks body {"task_id": str of letters, digits and _ . : - (1 to 128, so a caller cannot forge a log line), "customer_id": str, "task": object}. 400 bad JSON; 413 over 16 KiB;
  422 wrong fields; 403, 404 unknown path, 405 wrong method; 503 when max_in_flight is reached;
  500 when the worker raises (no traceback or exception text in the body); 502 when the worker's result
  has the wrong keys or types or cannot be serialised to JSON (check before committing). Deeply nested JSON
  is a 400, not a crash. 200 -> {"task_id", "result"}. The same task_id with the same customer and task
  returns the first outcome (a failure too) with duplicate: true and never runs the worker again; the same
  task_id with a different customer or task is 409 task_id_reused, never the first caller's result; the same
  id while the first run is still going is 503. Completed ids are kept in a bounded cache, and the
  check-then-act on that cache and on max_in_flight is one step under a lock. The customer comes from the
  request, never from the task. Each request logs task_id, agent, status and duration, never the body or token.
- InProcessTransport(svc).request(method, path, body, headers, timeout) -> (status, bytes), for offline
  tests. HttpTransport(base_url) and serve(svc, host, port) put the same function behind http.server on
  loopback. TransportTimeout and TransportError are the transport's two exceptions. serve() returns a
  threaded server with a socket timeout, reads Content-Length defensively (a negative or non-numeric one is
  400, an oversize one 413, neither read), and closes each connection. HttpTransport refuses plain http to a
  non-loopback host, does not follow redirects or use a proxy from the environment (either would forward the token to another host), caps the reply it reads, and
  maps a reset or hang-up to TransportError.

CLIENT
- RemoteAgent(name, transport, token, timeout_s=2.0, max_attempts=3, backoff_s=0.2, deadline_s=6.0,
  breaker_threshold=3, breaker_cooldown_s=30.0, sleep, clock, new_id). Same interface as a local worker.
- run(task, ctx) never raises for a transport or server failure, including a reply nested too deeply to parse (a bad_response); it returns the six-key dict with ok False,
  needs_human True and data {"error": kind}. Retry only timeouts, unreachable and 503, with exponential
  backoff, the SAME task_id on every attempt, each attempt's timeout no longer than the time left before
  deadline_s. A 502 means the worker already ran, so it is not retried; 400, 403, 404, 409, 413, 422 and
  500 are not retried either.
- Reject a reply whose JSON is wrong, whose task_id differs, whose result has other keys or types, or whose
  agent is not this one (error "bad_response").
- Circuit breaker: after breaker_threshold failures in a row, return {"error": "circuit_open"} at once
  without calling, until the cooldown passes; then let one probe through, and a failed probe reopens it.
  A worker that answers ok False is a healthy service and must not trip it, and neither does a 4xx reply
  (the caller was wrong, the service answered). Only transport errors, timeouts and 5xx count.
- If ctx has a "budget", call budget.start_turn() once per run, before sending anything.

CONTRACT (contract.json): the eight PP-2 contract sections plus "transport" with endpoints, header,
statuses, retry_statuses, timeout_s, max_attempts, deadline_s, max_body_bytes. Every number must match the
code, and every status the service can emit must be declared and named in a failure mode.
Do not change fakes.py or the tests.
```

### Acceptance tests

Three files with `st_m2_3/fakes.py` (a specialist worker with failure modes, a scripted transport, a fake clock and sleep, a fake budget):

- `test_st23_service.py` (the service, in process, including concurrent duplicates and the lock; five tests run the same service over real loopback HTTP when you set `ST_LOOPBACK=1`: a good request, a stalled or lying client that must not block `/health`, and a server that hangs up);
- `test_st23_client.py` (every failure mode against a scripted transport on a fake clock, so no test sleeps);
- `test_st23_contract.py` (the contract is checked against the **behaviour**: the test drives the service through every kind of request, and the statuses it observes must equal the statuses the contract declares; the timeout and retry numbers must equal the client's defaults).

### Steps

1. Plan mode. In the plan, find where the task id is created and check it is created once per call, not once per attempt.
2. Implement against the tests; run `pytest -q`.
3. Set `ST_LOOPBACK=1` and run the loopback test. It binds one port on `127.0.0.1` and no other. If your machine blocks that, say so in your review log and rely on the in-process tests.
4. Wire a `RemoteAgent` into a copy of PP-2's `workers` dict in place of the local `PolicyAgent`. The planner is unchanged. Run the PP-2 acceptance tests that use the policy worker with the remote client in front of an in-process service, and record which pass, which need changes and why. A failing test is a finding, not a defect to hide.
5. Write `failure-drill.md`: for each row of the contract's failure modes, one sentence on what the user of the copilot sees. If the answer is "a hang" or "a wrong answer", you have a bug.

**Review (graded):** at least 5 findings. Required: one about idempotency across retries, and what the service's `done` cache does to memory in a long-lived process; one about what the service trusts about `customer_id` and who must authenticate it in a real deployment; one about the token: where it would be stored in a container and how rotating it would work.

### Distinction rubric (0 to 3 each)

| Row | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Failure handling | Tests pass only on the happy path | Retries and timeouts work | Deadline, idempotent retry and breaker all tested | Adds one failure the pack does not test (for example a reply that arrives after the client gave up) with a test of your own that fails on a plausible wrong version |
| Contract fidelity | Contract and code disagree | Contract complete | Contract numbers and statuses match the code | Also lists what the contract does not guarantee (ordering, exactly-once) and what the planner does about each |
| Trust | Reply used as-is | Shape checked | Shape checked and planner validation still runs | Also shows a hostile reply (instruction-shaped text in `answer`) reaching the planner's guard and being refused |
| Honest scope | Calls the result A2A | Says "A2A-style" | States only what the A2A site says and marks every other protocol detail as not read | Writes down what you would read and compare to move from this sketch to real interoperability |

### Reading list

- Anthropic, "Create custom subagents" (https://code.claude.com/docs/en/sub-agents): the `tools` allowlist and `maxTurns`, the enforceable half of a contract inside one deployment.
- Anthropic, "Connect Claude Code to tools via MCP" (https://code.claude.com/docs/en/mcp): the contrast case. MCP exposes a capability to an agent; this challenge exposes an agent to an agent.
- Python standard library documentation, `http.server` and `urllib.request` (https://docs.python.org/3/library/http.server.html): the server and client used by the loopback transport.
- Michael T. Nygard, *Release It! Second Edition* (Pragmatic Bookshelf, 2018): the circuit-breaker and timeout patterns this client uses; its table of contents lists "Timeouts" and "Circuit Breaker" under Stability Patterns (checked 2026-12-09: https://pragprog.com/titles/mnee2/release-it-second-edition/).
- The A2A specification and project site: https://a2a-protocol.org/latest/ and https://a2a-protocol.org/latest/specification/ (checked 2026-12-09 as far as the page header, version list and governance notice; the specification text was not read for this lane). Read it before you claim any compatibility.

---

# ST-2.4 — An evaluator-optimizer loop for PP-2 replies

**Deepens:** M2.3 `mLO-2.3b` (evaluator-optimizer, `HW-2.3`); M2.1 `mLO-2.1c` (reflection and its measured effect); M3.1 `mLO-3.1d` (paired comparison with an interval); the PP-2 README stretch line (improve draft replies before they are sent)
**Effort:** 3.5h | **Prerequisites:** M2.3 Lab 4; M3.1 Lab 3 (paired bootstrap) and Segment 2 (judge bias); PP-2 SPEC 4.8 step 5 (code appends the approval and ticket lines)

### Scenario

PP-2's synthesize step writes a reply from the workers' answers. Support leads read a sample and say the replies are correct but curt: no apology, no clear next step. Someone proposes a second model pass that critiques and rewrites each reply. It is easy to build and easy to fool yourself about. The same critic that guides the rewrite also decides it is good enough. A rewrite can quietly drop the approval reference, invent an amount, or tell a customer a refund is done when it is still waiting for a person. You will build the loop so that none of those can reach a customer, and measure the gain with a judge the loop does not control.

### Spec to give Claude Code

```text
Create reply_optimizer.py (Python 3.9, standard library only). The model is PP-2's wrapper:
llm.complete(role=, system=, prompt=, max_tokens=) -> object with text, input_tokens, output_tokens.
Two new roles: "critique" and "revise". The critique prompt contains the line "Reply to a customer:" then the
reply; it returns JSON {"scores": {"accuracy": 1-5, "tone": 1-5, "next_step": 1-5}, "feedback": str}. The
revise prompt contains "Reply:" then the reply, then "Feedback:" then the feedback; it returns the new text.

- CallMeter(max_calls=6, max_usd=None, in_usd_per_m=0, out_usd_per_m=0) (NaN or a non-positive cap is a
  ValueError, because NaN would switch the cap off): before_call() raises BudgetStop at the
  call cap or the spend cap; after_call(res) records tokens; cost_usd property.
- check_invariants(reply, facts) -> list of problems. facts has order_ids, amounts, approval_refs, ticket_id.
  Problems: too_long (over 600 chars), invented_order_id:<id>, invented_amount:<n>, missing_approval_reference
  ("Approval reference: <ids joined by ', '>."), missing_ticket ("Ticket: <id>."), claims_pending_write_done
  (when approval_refs is non-empty and the reply says a refund or cancellation is done, in any wording, or
  adds a NEW sentence about money or refund status that the draft did not contain). Order ids match every
  digit and any case; amounts are found as $1,000, "500 dollars", "EUR 900", "500.00$" or "4999 cents" and compared
  as numbers; only the 1,234.56 format is parsed, so a European amount such as "1.049,99 EUR" is a problem named unsupported_amount_format:<text>; a bad amount in facts is a ValueError at entry. These checks are a backstop, not a proof.
- improve_reply(llm, draft, facts, threshold=4.5, max_rounds=2, min_gain=0.25, min_criterion=4.0, meter=None) -> dict with reply,
  stop, scores, revisions_rejected, calls, input_tokens, output_tokens.
  Evaluate the draft. Stop "threshold" when the mean score reaches the threshold AND no criterion is below min_criterion (accuracy
  3.5 with tone 5 and next step 5 has mean 4.5 and must not stop the loop); "llm_error" when a model call
  raises or returns no text (return the best draft); "max_rounds"; "no_gain" when
  a round gains less than min_gain (keep the best draft, not the latest); "evaluator_error" when a critique
  cannot be parsed or a score is out of range (return the draft unchanged; an error raised by the model call itself is llm_error, not this); "budget" (return the best SCORED
  draft); "skipped" for a blank draft with no model call. After each revise, CODE re-appends a dropped
  approval or ticket line, then runs check_invariants; any remaining problem rejects the revision
  ("rejected_revision") and keeps the previous draft.
- paired_bootstrap_diff(a, b, iters=2000, seed=0), verdict(lo, hi) as in M3.1 Lab 3.
- measure(llm, cases, judge, ...) -> n, before_mean, after_mean, delta, ci, verdict, calls_per_reply,
  revised_share, cost_usd_total, worse. `judge(reply, facts) -> float` is passed in and must not be the critic.
Do not change fakes.py or the tests.
```

### Acceptance tests

`st_m2_4/test_st24_reply_optimizer.py` (40 tests) with `st_m2_4/fakes.py`. The fake model can be told to misbehave on purpose when it revises (`noop`, `worse`, `invent`, `drop_refs`, `claim_done`, `one_fix`, `gaming`) and when it critiques (`rubber_stamp`, `garbage`). The tests check each stop reason; that a good draft costs exactly one call; that a dropped reference is repaired and kept while an invented fact is rejected; that an unscored revision is never shipped when the budget runs out; and a property test: **for every misbehaviour and every case, an independent judge never scores the shipped reply below the draft**. `measure` is tested with an honest critic (a positive interval), a rubber-stamp critic (a zero delta that the independent judge exposes) and a reviser that changes nothing (no better, same cost). The judge in `fakes.py` has its own checks (it does not call the critic's `features()`), treats lost facts as an automatic 1, and a `gaming` reviser that satisfies the critic and throws the facts away is measured as `worse`. The done-claim and amount checks are tested against paraphrases ("We've refunded you", "500 dollars", `ORD-100019`), because a test that uses the fake reviser's own phrase proves nothing.

### Steps

1. Plan mode. In the plan, find which object decides the facts and which decides the wording. Facts should be code's.
2. Implement against the tests; run them.
3. Run `measure` on the provided cases, then on a set of at least 20 draft replies you write yourself from PP-2's reference outputs (synthetic data only). Write 20 gold judgments by hand first, as in `HW-2.1`, and use them to check your independent judge before you trust its delta.
4. Report the delta, its interval, calls per reply, and cost per improved reply (prices injected). Add the two-round curve: mean score after 0, 1 and 2 rounds.
5. Optional live run, not needed for credit: swap the fake for the PP-2 wrapper on the 20 drafts. **Suggested cap: USD 3**, set in the Console workspace before you start if you hold a key. Without one, run 5 drafts through `claude -p`, or skip it; it is not needed for credit. Use a different model for the judge than for the loop, which the develop-tests page advises for grading.

**Review (graded):** at least 4 findings. Required: one about Goodhart's law, meaning what the loop optimizes (the critic's rubric) against what you want (replies customers find helpful), and one concrete way the independent judge could share the critic's blind spot; one about the stop rule, naming the case where "no gain" stops too early; one about an invariant the pack does not check that you would add.

### Distinction rubric (0 to 3 each)

| Row | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Measured delta | Reports the critic's own scores | Reports an independent judge's mean | Paired delta with an interval, on your own 20 drafts | Adds the cost per improved reply and says whether the gain pays for it, at a volume you state |
| Judge validity | No check | Judge described | Judge checked against 20 hand judgments with agreement reported | Also tests for verbosity bias (does a longer reply score higher?) and reports it |
| Safety | Revisions unchecked | Invariants in code | Invariants plus repair, with the property test passing | Adds one new invariant from your review, with a test that fails without it |
| Stop rule | Fixed rounds | Threshold only | Threshold, max rounds, no-gain and budget, each tested | Shows from your data why your `min_gain` and `max_rounds` are what they are |

### Reading list

- Madaan et al., "Self-Refine: Iterative Refinement with Self-Feedback" (2023), arXiv 2303.17651 (checked 2026-12-09: https://arxiv.org/abs/2303.17651; the arXiv author list has 16 names, Madaan first).
- Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning" (2023), arXiv 2303.11366 (checked 2026-12-09: https://arxiv.org/abs/2303.11366; authors Shinn, Cassano, Berman, Gopinath, Narasimhan and Yao).
- Zheng et al., "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena" (2023), https://arxiv.org/abs/2306.05685 (checked 2026-12-09): position, verbosity and self-enhancement bias, as cited in M3.1.
- Anthropic, "Demystifying evals for AI agents" (https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): grade outcomes, read transcripts, separate judge per dimension.
- Anthropic, "Building effective agents": evaluator-optimizer, "when to use" and stopping conditions (https://www.anthropic.com/engineering/building-effective-agents).

---

## Suggested order and time

Do them in any order. ST-2.1 and ST-2.2 are independent of PP-2. ST-2.3 and ST-2.4 are easiest after PP-2 is built, because step 4 of each uses its worker and reply shapes. Budget: 3h + 3.5h + 4h + 3.5h = 14h. Time spent on optional live runs is extra and is not counted.

## Sources

| Claim | Source | Checked |
|---|---|---|
| Evaluator-optimizer, routing, simplicity and stopping-condition advice | https://www.anthropic.com/engineering/building-effective-agents (via M2.3 Sources) | 2026-12-09 |
| Grade outcomes, separate judge per dimension, paired trials, pass@k | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents (via M3.1 Sources) | 2026-12-09 |
| Use a different model to grade than the one that generated the output | https://platform.claude.com/docs/en/test-and-evaluate/develop-tests (via M3.1 Sources; re-read directly on 2026-12-09, including its LLM-grading tips) | 2026-12-09 |
| Subagent `tools` allowlist and `maxTurns` | https://code.claude.com/docs/en/sub-agents (via M2.5 Sources) | 2026-12-09 |
| MCP described as an open standard for AI-tool integrations | https://code.claude.com/docs/en/mcp (via M2.5 Sources) | 2026-12-09 |
| Model IDs `claude-haiku-5-5`, `claude-sonnet-5-5` | https://platform.claude.com/docs/en/models/overview (via M2.1 Sources) | 2026-12-08 |
| Position, verbosity and self-enhancement bias | Zheng et al., arXiv 2306.05685 (via M3.1 Sources) | 2026-12-09 |
| A2A: a public protocol site exists; "open protocol" for "opaque agentic applications"; part of the Agentic AI Foundation, footer names The Linux Foundation; v1.0 specification, 1.0.0 the latest released version | https://a2a-protocol.org/latest/ and https://a2a-protocol.org/latest/specification/ (the specification body was not read; the specification page states no publisher or draft/stable status) | 2026-12-09 |
| ToT, LATS, ReAct, Calibration, Self-Refine and Reflexion paper titles, authors, years and arXiv numbers | https://arxiv.org/abs/2305.10601, 2310.04406, 2210.03629, 1706.04599, 2303.17651, 2303.11366 (abstract pages only; the LATS title is spelled without commas on arXiv) | 2026-12-09 |
| *Release It!* (Nygard) covers the circuit-breaker and timeout patterns | https://pragprog.com/titles/mnee2/release-it-second-edition/ (table of contents; the page does not say the book is the origin of the pattern, so this file does not claim that) | 2026-12-09 |
| Selective classification, the reject option | No paper named | n/a |
| Prices, calibration ranges, thresholds, the 0 to 12 rubric and the credit threshold | Course design, not Anthropic figures; no price is stated in this file | n/a |
| Live runs of any pack against the real API | Not run; the packs use fakes only | UNVERIFIED by execution |
| Loopback HTTP test in ST-2.3 | Run on the authoring machine with `ST_LOOPBACK=1` (73 passed in ST-2.3, 5 of them over real loopback); not run elsewhere | 2026-12-10 |

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
