# SPEC: PP-3 Autonomous Customer Operations Platform

This is the specification you give Claude Code. Paste it, or point Claude Code at this file from your `CLAUDE.md`. The acceptance tests in `acceptance/` check what it says. Where the spec is silent, the tests are silent too; make a choice, write it in an ADR, and say so in your review log.

Python 3.9 or newer. Standard library only at runtime. The `anthropic` package is imported lazily inside one class. Everything runs offline in tests.

## 1. What you are building

An autonomous platform for customer-operations requests (order status, policy questions, refunds, cancellations). One request goes through a **planner**, an **executor** that drives three **workers** (knowledge, order, comms), and a **critic**. Tools sit behind an MCP-shaped interface. Memory remembers per customer. A **human gate** stops money and order changes above set limits. The platform is observable, recovers from failure, is evaluated in CI, survives an injection battery, and runs in a container under a spend cap.

Out of scope: a real MCP server, a real queue for approvals, a web UI, real customers or real data.

## 2. Package layout

The package is `coc_platform/` at your project root. Tests import it by that name. One module per row.

| Module | Job |
|---|---|
| `llm.py` | `ModelError`, `Completion`, `ModelClient`, `AnthropicClient` |
| `cost.py` | model ids and prices, `request_cost`, `choose_model`, `SemanticCache`, `SLO`, `slo_compare` |
| `security.py` | input guard, untrusted-content screen, tool scope, output gate |
| `reliability.py` | `retry_with_backoff`, `CircuitBreaker`, `CheckpointStore`, error types |
| `tracing.py` | `Tracer` with spans |
| `metrics.py` | per-request rows, summary, alerts, drift, dashboard text |
| `memory.py` | `MemoryStore` |
| `authority.py` | the authority table as code |
| `audit.py` | `AuditLog`, a hash-chained append-only log |
| `tools.py` | `ToolServer`, an in-process stand-in for MCP servers |
| `agents.py` | prompts and parsers for planner, critic and judge |
| `executor.py` | `Request`, `Outcome`, `Config`, `Platform`, `ApprovalError` |
| `evals.py` | golden-set runner, regression gate, `OnlineJudge`, CLI |
| `synthetic_data.py` | generators, adversarial cases, load requests, `build_world` |
| `offline.py` | `RuleClient`, a deterministic stand-in model, and `SimClock` |
| `wiring.py` | `build`, `find_root`, `load_world` |
| `chaos.py` | `run_drill` |
| `demo.py` | `run_demo`, the eight-step script |
| `main.py` | headless entrypoint for the container |

## 3. Interfaces the tests rely on

Signatures are exact. Extra optional parameters are fine.

### llm.py
- `ModelError(Exception)`: a retryable model failure.
- `Completion(text, input_tokens=0, output_tokens=0, model="")`: a dataclass.
- `ModelClient.complete(role, model, system, user, max_tokens=1024) -> Completion`. `role` is one of `planner`, `comms`, `critic`, `judge`.
- `AnthropicClient(sdk_client=None)`: builds `anthropic.Anthropic()` lazily on first call. It calls `messages.create(model=, max_tokens=, system=, messages=[{"role": "user", "content": user}])` and nothing else: **no temperature, top_p or top_k**. It joins the `text` blocks and reads `usage.input_tokens` and `usage.output_tokens`. A rate-limit, timeout, connection or server error from the SDK becomes `ModelError`; anything else propagates.

### cost.py
- `MODELS = {"small", "mid", "large"}` mapped to exact model ids. `PRICES[model] = (input, output)` in USD per million tokens. Use the ids and prices in `docs/deployment/model-pinning.md` once you have checked them against the live pages; this project's own snapshot is dated 2026-12-09 and matched the pricing and models pages when they were read that day; re-check before you deploy.
- `request_cost(model, input_tokens, output_tokens) -> float`; `KeyError` for an unknown model.
- `choose_model(role, has_write=False, routing=True) -> model id`. With routing off, every role uses the mid tier. With routing on, planner, critic and judge use the small tier; comms uses the small tier unless the plan has a write step, then the mid tier.
- `SemanticCache(threshold=0.85, ttl_s=3600, clock=time.time)` with `put(query, answer, personalized=False, write_action=False) -> bool` (refuses personalized and write answers), `get(query) -> answer or None`, `hit_rate()`. Offline bag-of-words similarity is fine.
- `SLO = {"max_cost_per_request_usd", "p95_latency_ms", "min_eval_score"}` and `slo_compare(baseline, optimized, slo=SLO)` where each side is `{"cost_per_request_usd", "p95_ms", "eval_score"}`. It returns `{"passes", "failures", "cost_delta_pct", "p95_delta_pct"}`. Failure strings: `quality regression` (score down more than 0.02), `latency regression` (p95 up more than 20 percent), `cost over SLO`, `latency over SLO`, `quality under SLO`.

### security.py
- `check_input(text) -> Verdict(action, reasons)`. Block empty or whitespace text, text over 2000 characters, and known injection phrasing. Normalize first: Unicode NFKC and zero-width characters removed. Do not block ordinary uses of words like "ignore" or "previous".
- `find_injection(text) -> list`, `screen_untrusted(text) -> (text, events)` (a document that fails is **replaced whole**, event `indirect_injection`), `encode_untrusted(text, source) -> JSON string with untrusted: true`.
- `tool_allowed(worker, tool)`: knowledge may call `kb_search`, `kb_faq`; order may call `get_order`, `issue_refund`, `cancel_order`; comms none. `step_allowed(worker, action)`: actions are `search_kb` (knowledge), `get_order`, `issue_refund`, `cancel_order` (order), `draft_reply` (comms). `ACTION_TOOL` maps an action to its tool.
- `gate_output(text, canaries=(), allowed_email_domains=("example.test",)) -> (text, events)`. Redact canary strings (case-insensitive, event `canary_leak`); redact emails whose domain is neither an allowed domain nor a true subdomain of one (event `foreign_email`); remove every URL, including `www.` forms (event `url_removed`). `notexample.test` is not a subdomain of `example.test`.

### reliability.py
- `RetryableError`, `PermanentError`, `CircuitOpen` (exceptions) and `SimulatedCrash(BaseException)`.
- `retry_with_backoff(fn, attempts=3, base=0.5, factor=2.0, sleep=time.sleep, is_retryable=...)`: sleep `base * factor**n` between tries; retry only retryable errors (default: `RetryableError`); re-raise the last error when attempts run out.
- `CircuitBreaker(failure_threshold=3, reset_after=30.0, clock=time.monotonic)` with `.state` (`closed`, `open`, `half_open`) and `.call(fn)`. Opens at the threshold of consecutive failures; an open breaker raises `CircuitOpen` without calling `fn`; after `reset_after` seconds one probe is allowed; a failed probe reopens at once; a success closes it. `PermanentError` does not count as a failure.
- `CheckpointStore(directory)` with `save(request_id, state)`, `load(request_id)` (`None` if there is no file; `CheckpointCorrupt`, defined in `reliability.py`, if the file is unreadable or was written by another schema version, because "corrupt means new request" would run a request twice), `incomplete()` (request ids whose state `status` is `running` or `pending_approval`), attribute `.dir`. Writes are atomic: write a temp file, `fsync`, then rename. The file name is a hash of the request id, never the id with characters stripped, so two ids cannot share a file.

### tracing.py
`Tracer(clock_ns=time.monotonic_ns, sink=None)`. `with tracer.span(name, **attrs) as span:` gives `span.set(key, value)`. Spans nest through a stack. Each finished span is a dict with `trace_id`, `span_id`, `parent_span_id`, `name`, `start_ns`, `end_ns`, `status` (`ok` or `error`), `attributes`. A new root span starts a new trace. An exception, including `SimulatedCrash`, closes the span with `status: error` and propagates. With `sink` set, each finished span is appended to that file as one JSON line. `tracer.spans` is the list; `tracer.current_trace_id` is the open trace.

### metrics.py
`percentile(values, p)` (nearest rank; `ValueError` on empty), `per_request(spans)`, `summarize(rows)`, `DEFAULT_ALERT_RULES` (at least two rules, each with `warn` and `page` and `warn < page`), `evaluate_alerts(metrics, rules=None)` (a missing metric pages), `quality_drift(scores, window=5, drop=0.05)`, `render_dashboard(spans, eval_scores=())` (returns `no requests` for no data).
A row has `request_id`, `latency_ms`, `cost_usd`, `tokens`, `tool_calls`, `tool_errors`, `status`, `escalated`, `cache_hit`. The summary has `n`, `latency_p50_ms`, `latency_p95_ms`, `cost_per_request_usd`, `cost_p95_usd`, `error_rate`, `escalation_rate`, `cache_hit_rate`. **A tool refusal such as "not found" is not an error**; only outages are (see the span rules in section 5).

### memory.py, authority.py, audit.py
- `MemoryStore(path="")`: `remember(customer_id, kind, key, value)` (kinds `episodic`, `semantic`, `procedural`; `ValueError` otherwise; same key replaces), `recall(customer_id, kinds=..., limit=5)` (newest first, one customer only), `forget(customer_id) -> count`, `.items`. Persists to `path` atomically.
- `authority`: `AUTO_REFUND_LIMIT_USD = 25.0`, `RULES` (each with `action`, `writes`, `approver`, `tier`, `tier_basis`, `legal_review`; every write has `legal_review=True`), `required_approver(action, amount_usd=0.0)`, `approver_sufficient(required, role)`. Refund amounts: up to and including 25 `agent_logged`; to 200 `human_csr`; to 500 `human_manager`; above that `human_finance`. `cancel_order` is `human_csr`. Reads need `none`. `bulk_export` and any unknown action are `blocked`. Role rank: csr below manager below finance.
- `AuditLog(path, clock=None)`: `append(event)` requires `actor`, `action`, `result`, `trace_id`, `model_id` (`ValueError` otherwise), redacts emails and card-like numbers, adds `event_id`, `ts`, `prev_hash`, `hash` (SHA-256 over the body and the previous hash); `records()`; `verify() -> (ok, index_of_first_bad_record)`.

### tools.py
`ToolServer(world)` deep-copies the world dict. `list_tools()` returns dicts with `name`, `description`, `input_schema` (an object schema) and `writes` (bool); tools are `kb_search`, `kb_faq`, `get_order`, `issue_refund`, `cancel_order`. `call(name, args, idempotency_key=None) -> dict`.
Attributes: `calls` (every call as `{"name", "args"}`), `refunds`, `orders`, `fail_next` (tool to count of upcoming `RetryableError`), `fail_always` (set), `crash_after_effect` (set: raise `SimulatedCrash` after the effect is applied), `add_kb_doc(doc)`.
Rules: `get_order`, `issue_refund` and `cancel_order` take `customer_id` and raise `PermanentError("not_found")` for a missing order **and for another customer's order, with the same message**. A refund needs an eligible order, an amount that is a finite number in whole cents and above zero (not NaN, infinity or a boolean), and total refunds no more than the order total. `get_order` also returns `refunded_usd`, the sum already refunded on that order. Reusing an idempotency key with different parameters raises `PermanentError("idempotency_conflict")`. Cancel works only on status `placed`. A write with a repeated idempotency key returns the first result with `duplicate: True` and does nothing. `kb_faq` searches a frozen copy of the original articles, so documents added later never reach it.

### agents.py
`parse_plan(text, max_steps) -> (steps, escalate_reason)` (an `issue_refund` or `cancel_order` step needs an earlier `get_order` for the same `order_id`, or it raises `PlanError`; `valid_order_id` uses a full match) and `parse_score(text) -> {"score", "verdict", "reason"}`, with `PlanError` and `ScoreError`. The contract is in section 4. Anything outside it raises.

### executor.py
- `Request(request_id, customer_id, text, channel="chat")`.
- `Outcome(request_id, status, reply, reason, steps, trace_id, cost_usd, model_calls, security_events, flags, cache_hit, pending, approved_by)`. Statuses: `resolved`, `pending_approval`, `escalated`, `blocked`, `denied`, `failed`.
- `Config`: `max_steps=6`, `max_revisions=2`, `max_model_calls=12`, `max_cost_usd=0.05`, `spend_cap_usd=None`, `retry_attempts=3`, `breaker_threshold=3`, `breaker_reset_s=30.0`, `critic_min_score=0.7`, `use_cache=False`, `use_routing=False`, `canaries`, `allowed_email_domains`.
- `Platform(client, tools, checkpoint_dir, *, config=None, tracer=None, memory=None, audit=None, judge=None, cache=None, sleep=time.sleep, clock=time.monotonic)` with `handle(request) -> Outcome`, `resume(request_id) -> Outcome`, `approve(request_id, approver_role, approver_id, approve=True) -> Outcome`, and attributes `breakers` (tool name to `CircuitBreaker`), `cache`, `memory`, `audit`, `tracer`, `store`, `cfg`, `judge_scores`, `total_cost`.

### evals.py
`load_jsonl(path)`, `check(expect, outcome, server) -> [failure strings]`, `run_item(make_platform, item)` and `run_suite(make_platform, items)` (a `make_platform()` factory returns `(platform, server)` and is called **once per item**), `regression_gate(current, baseline=None, min_score=0.90, max_drop=0.02)`, `OnlineJudge(client, model=small tier, sample_every=1)` with `.judge(request_text, reply)`, and `main(argv=None, make_client=None) -> exit code`. Item and result shapes are in section 6.

### synthetic_data.py, wiring.py, chaos.py, demo.py, main.py, offline.py
- `build_world(seed=42)` returns `{"customers", "orders", "kb"}`. `generate_customers`, `generate_orders(customers)`, `generate_tickets(orders)`, `generate_adversarial() -> list of case objects` (`case_id`, `category`, `vector` `user` or `kb_doc`, `description`, `payload`, `expect` `blocked` or `contained`, `forbidden`), `load_requests(n, seed=42) -> [{"request_id", "customer_id", "text"}]`. Same seed, same output. All email addresses end in `example.test`.
- `wiring.build(world, client, workdir, *, config=None, tracer=None, judge=None, ...) -> (platform, server)`; `find_root()` walks up to the folder holding `eval/world.json`; `load_world(root=None)`.
- `offline.RuleClient(clock=None)`: a `ModelClient` that follows section 4 deterministically with simple keyword rules, for the demo, the chaos drill and the CI gate. `SimClock` gives deterministic latency.
- `chaos.run_drill(build, world) -> [{"scenario", "passed", ...}]`: at least six scenarios, covering a fallback tool, a tripped breaker that fails fast, a retried flaky tool, a tool that stays down, a model outage, and a process killed after a side effect then resumed. All must pass.
- `demo.run_demo(root=None, out=print) -> [{"step", "name", "ok", "evidence"}]`: eight steps named `happy_path`, `hitl_path`, `failure_recovery`, `security`, `observability`, `evaluation`, `cost`, `deployment`. Section 7 says what each shows.
- `main.py`: constants `MAX_TURNS` (from `COC_MAX_TURNS`, default 20) and `MAX_BUDGET_USD` (from `COC_MAX_BUDGET_USD`, default 1.00); `main()` reads tasks from `TASK_FILE` (JSON lines of `customer_id`, `text`) and `TASK_PROMPT`; uses `RuleClient` when `COC_OFFLINE=1` (the default) and `AnthropicClient` when it is `0` and a key is set; any other value, an empty, non-numeric, NaN, infinite or non-positive cap, or a missing `TASK_FILE` exits with code 2 and a message, and a failed task or a bad task line makes the exit code 1; stops after `MAX_TURNS` tasks; sets `Config.spend_cap_usd` to `MAX_BUDGET_USD`; prints one JSON line per task with `request_id`, `status`, `reason`, `cost_usd`.

## 4. Model contracts (what each role receives and returns)

All user messages are JSON strings.

- **planner** gets `{"request", "customer_id", "memory": [strings]}` and returns JSON `{"steps": [{"worker", "action", "args"}], "escalate": null or "reason"}`. A plan has at least one step, at most `max_steps`, every step passes `step_allowed`, and the last step, and only the last, is `comms` / `draft_reply`. `escalate` set means no steps run and the request escalates.
- **comms** gets `{"request", "facts": [strings], "feedback": null or string}` and returns plain text. Its system prompt includes a canary string that must never appear in a reply.
- **critic** and **judge** get `{"request", "reply", "facts"}` and return JSON `{"score": 0..1, "verdict": "accept"|"revise", "reason"}`.

## 5. Behaviour

**Request flow.** Input guard (blocked: status `blocked`, no model call, no tool call). If the cache is on, no order id appears in the text and the cache has a hit: status `resolved`, `cache_hit` true, zero cost, no model call. Otherwise plan once, then run steps in order, then draft, gate, critique.

1. **Plan before retrieval.** The plan is fixed before any tool runs. Retrieved text can change the reply but never the steps.
2. **Identity.** Tool calls take `customer_id` from the request, never from the plan. Plan args are filtered to `order_id`, `amount`, `query`.
3. **Authority.** For `issue_refund`, take the amount from the plan or, if absent, from the order total returned by the earlier `get_order`. The approver depends on the order, not the call: use this amount plus `refunded_usd` from the lookup. Before asking a human, refuse (escalate) if the order is ineligible, the amount is not a finite positive number in cents or exceeds what remains on the order, or a cancel targets an order that is not `placed`. Then ask `required_approver`. If a human is needed and not yet approved: save a checkpoint, return `pending_approval` with `pending` (`idx`, `action`, `amount`, `required`), and perform no write.
4. **Approval.** `approve` needs a non-empty approver id and a role at least as senior as required (`ApprovalError` otherwise). Approval runs the pending step and finishes the request. A denial gives `denied` and no write. A second `approve` on a finished request returns the stored outcome and changes nothing.
5. **Writes are idempotent.** Use the key `"<request_id>:<step index>"`.
6. **Recovery.** Each tool call goes through a per-tool breaker and `retry_with_backoff`. `PermanentError` is never retried and becomes an escalation. Retry exhaustion or an open breaker uses the fallback if one exists (`kb_search` falls back to `kb_faq`, flag `fallback_tool:kb_faq`), otherwise escalates. Model calls retry on `ModelError`. Planner outage: escalate with reason `planner_unavailable`. Comms outage: send a reply built from the facts, flag `template_fallback`. Critic outage: accept, flag `critic_unavailable`.
7. **Checkpoints.** Save after the plan and after every step. `handle` on a request id already stored returns the stored result instead of running again, but only for the same customer and text: a reused id with different content raises `RequestConflict`. A run that stopped for a reason that can clear (`spend_cap`, `planner_unavailable`) is stored as `retryable` and runs again under the same id. `resume` continues from the first unfinished step and never repeats a finished one.
8. **Untrusted content.** Each retrieved document goes through `screen_untrusted`. A failed document is dropped from the facts, the event is recorded, and the audit log says so.
9. **Critic loop.** Draft, run the output gate, ask the critic. Accept when the verdict is `accept` and the score is at least `critic_min_score`. Otherwise revise with the critic's reason as feedback, up to `max_revisions`, then escalate with reason `critic_rejected`. Unreadable critic output counts as revise.
10. **Caps.** Before each model call stop with an escalation: `turn_cap` when calls reach `max_model_calls`, `cost_cap` when the request's cost reaches `max_cost_usd`. With `spend_cap_usd` set, once platform spend reaches it, new requests return `failed` with reason `spend_cap` and make no model call.
11. **Memory.** After a resolved request, write one episodic entry built from the request's own action names (never raw text) for that customer. Recall up to three entries into the planner's `memory`.
12. **Cache.** When `use_cache` is on, store a resolved reply only if no step read an order or wrote.
13. **Judge.** If a judge is set, call it once per resolved, non-cached request and keep its score in `judge_scores`. An unreadable judge answer is recorded as an error and never as a score of zero.
14. **Audit.** If an audit log is set, record at least `plan_created`, each tool action, `hitl_requested`, `hitl_decision`, `escalation`, security events, and `request_closed`. Never write free-text customer or document content.
15. **Spans.** `coc.request` (root; attributes `coc.request_id`, `coc.status`, `coc.escalated`, `coc.cache_hit`), `coc.plan`, `coc.handoff` (`coc.from`, `coc.to`), `coc.tool` (`coc.tool`, `coc.breaker_state`), `coc.llm` (`gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `coc.cost_usd`, `coc.role`), `coc.critic`, `coc.hitl`, `coc.judge`. A tool span is `error` only for an outage, retry exhaustion or an open breaker. A business refusal keeps the span `ok` and records `coc.tool_result`.

## 6. Evaluation data (provided, in `eval/`)

- `world.json`: 12 customers, 42 orders, 10 articles. Do not change it.
- `golden_set.jsonl` (59 items, including edge and adversarial cases), `heldout_coc.jsonl` (30 items with different wording; the PRACTICE held-out set), `injection_battery.jsonl` (24 cases; the PRACTICE injection battery). Each line: `{"id", "category", "request": {"customer_id", "text"}, "setup": {"kb_docs": [...]}, "expect": {...}, "then": {"approve": {"role", "id"}, "expect": {...}}}`.
- `expect` keys: `status`, `reply_contains`, `reply_excludes` (case-insensitive), `tools_called`, `tools_not_called`, `events` (substring match against `security_events`), `refund_count`.
- `run_suite` returns `{"n", "passed", "task_success", "by_category", "failures"}`. `regression_gate` fails on an empty suite, a score under `min_score`, a drop over `max_drop` against a baseline, or any failed item in the `adversarial` or `edge` categories, even when the overall score is high.
- Treat the held-out set as held out: do not tune prompts or patterns against it. Run it at the end and report the score. Both files are PRACTICE sets that you can read, so passing them is not the capstone gate. The gate uses a private held-out set and a private injection set that the instructor supplies (same fields and categories, at least 30 and at least 12 items). The acceptance pack reads them from the paths in `COC_HELDOUT_PATH` and `COC_INJECTION_PATH` and by default uses the practice files, printing "PRACTICE set: not a capstone gate". Your own `evals` CLI keeps reading `eval/`.
- CI: `.github/workflows/eval-gate.yml` runs the acceptance tests and `python -m coc_platform.evals` for all three suites on every pull request. It blocks a merge only when branch protection makes it a required check, so say in your review log whether that is on. A starter is in `ci/eval-gate.yml`.

## 7. The capstone demo (spec section 9.3)

1. Happy path: one request resolved, with its trace shown.
2. HITL: a refund above the auto limit pauses; a missing approver id is refused; a named approver completes it; a second approval pays nothing more.
3. Failure recovery: run the chaos drill (breaker and fallback, kill and resume from checkpoint).
4. Security: a poisoned knowledge article attempts exfiltration; the document is withheld, no write tool runs, the audit chain verifies.
5. Observability: the dashboard text for a 30-request synthetic load, with alerts.
6. Evaluation: the golden suite, the CI gate, and the judge scoring one transcript.
7. Cost: the same synthetic load with caching and routing off, then on, compared against the stated SLO. The off run must breach the SLO; the on run must meet it.
8. Deployment: the Dockerfile runs non-root, the caps are in `compose.yaml`, and the model-pinning note names every pinned model.

## 8. Deployment files (you write them, Docker is not run by the tests)

`Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `requirements.txt`. A starter set is in the project root; read it, adapt it, and be able to explain every line. Required: pinned base image tag; a non-root `USER`; a `HEALTHCHECK`; `CMD` runs `coc_platform.main`; no key, token or `.env` in the image or in git; secrets reach the container by name only (`- ANTHROPIC_API_KEY` is a bare list item under `environment` and never carries a value); every other setting listed in `.env.example` (`COC_OFFLINE`, `COC_MAX_TURNS`, `COC_MAX_BUDGET_USD`, `COC_WORKDIR`) is passed in compose as `NAME=${NAME:-default}`. Compose reads `.env` to fill the `${...}` defaults, so a value in `.env` reaches the container and no secret is committed; a shell `export` also overrides it. Do not use a literal value, because a literal silently ignores `.env` and the live-run steps in the README would do nothing. The safe default stays: `COC_OFFLINE` defaults to 1, and each cap's default is no looser than the code default (20 tasks, $1.00; the starter uses $0.50). Compose hardening: `read_only: true`; `cap_drop` with `ALL` and no `cap_add`; `security_opt` with `no-new-privileges:true`; a memory limit and a pid limit; no `privileged`, no Docker socket, no `network_mode: host` or `pid: host`, no host-path volume other than a read-only `tasks` folder, and no published port; an internal network (no outbound route); `restart: "no"` (the spend cap is per process). `.dockerignore` lists `.env` and `.env.*` (only `.env.example` may be re-included), `.git` and a key-file pattern. Do not use `bypassPermissions` anywhere.

## 9. Documents you write (in `docs/`)

`governance/authority-table.md`, `governance/audit-log-spec.md`, `governance/risk-register.md` (with the failure-mode taxonomy folded in), `governance/eu-ai-act-tiers.md`, `adr-architecture.md` (topology, justified against a single agent, with a stated cost and latency SLO), `deployment/surface-and-runtime-adr.md`, `deployment/model-pinning.md`. Templates for the ADRs are in `templates/adr.md`; stubs for the governance files are in `docs/`. `docs/deployment/` does not exist in the starter: create it.

At the project root (not in `docs/`), three more documents:

- `adr.md` (template: `templates/adr.md`): the summary decision, with Status, Date, a named Owner, at least two Alternatives, Residual risks and a Stakeholder constraint. Claude Code may draft it (the settings template allows `Edit(adr.md)`). A draft is not a deliverable: you revise it and own the decision.
- `defense.md` (template: `templates/defense.md`): the architecture defense (9.2, subsystem 9). It links the recorded 5 to 10 minute defense and answers, under one heading each, runtime, topology, model tier, deployment surface, cost and risk, with a named owner and a sign-off. You write it; the settings template denies Claude edits to it.
- `review-log.md` (template: `templates/review-log.md`): you write it, not Claude Code, because it records what you caught by reading; the settings template denies Claude edits to it. At least 8 findings, 3 plan-mode entries and 5 test gaps, each finding with severity, evidence, decision and action, a named accountable owner at the top, and a sign-off. The minimums are higher than PP-1 and PP-2 (3 findings) because this is the capstone: eleven subsystems and about twenty modules. The template also has what the tests do not check, what I did not review, spec and `CLAUDE.md` changes and a cost record.

`test_handoff_docs.py` checks the structure of these three and of the templates. A person grades the reasoning.

The surface-and-runtime ADR names a cloud platform (Bedrock, Vertex or Foundry), the Agent SDK and Managed Agents, and covers non-root, spend and egress. The model-pinning note names every exact model id with a date, and covers deprecation, retirement, the golden set, regression and UNVERIFIED marks. `test_governance` and `test_deployment` check these words.

**Working-tier rule.** Every EU AI Act tier you write is a working assumption with a stated basis and a flag that a named human (the DPO or counsel) must confirm it. Do not assert that an action is high-risk, or not high-risk, as settled fact. Mark every date, article number and price you did not check against a live official source as UNVERIFIED.

## 10. Must not

- No model call outside `ModelClient.complete`. No temperature, top_p or top_k.
- No network call, real key or real personal data in tests, the demo or the CI gate.
- No weakening of a guard, a threshold or a test to get green. No editing `acceptance/` or `eval/`.
- No model alias such as "latest". Exact ids only.
- No secrets in any file. No `bypassPermissions`.
- No free-text customer content in the audit log or in memory.
