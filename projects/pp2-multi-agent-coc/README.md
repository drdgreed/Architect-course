# PP-2: Multi-Agent Customer Operations Copilot

**Milestone 2 gate · about 45 hours of core effort**

In PP-1 the COC answered questions. Here it gets work done: it routes a customer's message, answers policy questions, looks up orders, asks a human before it moves money, and opens a ticket when it should not act alone. This is the shape of the action-taking support agents that Sierra, Decagon and Intercom describe: they act, and a person approves the consequential moves.

You do not write this code by hand. You direct Claude Code to build it from `SPEC.md`, you make it pass the provided acceptance tests, and you review what it wrote. The review is graded as much as the result.

## What is in this folder

| Path | What it is |
|---|---|
| `SPEC.md` | The specification you give Claude Code. Module interfaces, data shapes, constraints, what not to do. |
| `CLAUDE.md.template` | A starter project `CLAUDE.md`. Copy it to `CLAUDE.md` and adapt it. |
| `.claude/settings.json.template` | Starter permission rules. Copy it to `.claude/settings.json`. |
| `acceptance/` | The provided offline test pack (390 tests; see `acceptance/README.md`). Do not edit it. |
| `data/policies/` | Synthetic policy documents (the PP-1 knowledge base). |
| `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `requirements.txt` | Starter deploy files. Read them, and change what your build needs. |
| `templates/adr.md`, `templates/review-log.md` | Templates for the two documents you hand in. Copy them to `adr.md` and `review-log.md` at the project root. |
| `reference/` | The instructor solution. Kept private when this course is hosted. If you can see it, do not read it before you submit. |

You create `app/`, `contracts/`, `adr.md` and `review-log.md`.

## Requirements

| Requirement | Maps to | Tests |
|---|---|---|
| Topology chosen and justified: the `## Topology` section of `adr.md` weighs at least two alternatives on cost, latency and risk (manager over workers with a router in front is the one the tests exercise) | mLO-2.4a/c, MLO-12 | `test_07`, `test_11`, `test_13` |
| At least three specialized workers, each with an orchestration contract | mLO-2.5c, MLO-4 | `test_06`, `test_08` |
| Read tools, and write tools where a refund or cancel needs human approval | mLO-2.5d, mLO-1.2b | `test_03`, `test_06`, `test_09` |
| PP-1 retrieval exposed as a tool through an MCP server | mLO-2.5b | `test_05` |
| Long-term memory (customer history) with read, write and forget | mLO-2.2c | `test_04` |
| Workflow patterns used where they fit (at least routing plus orchestrator-workers) | mLO-2.3b | `test_02`, `test_07` |
| Turn and cost caps, plus basic tracing | mLO-2.1d (seed MLO-6) | `test_01`, `test_07` |
| ADR (`adr.md`) weighing Claude Code subagents, the Agent SDK and Managed Agents as the runtime for at least one sub-capability | MLO-12, MLO-14 | `test_11` |
| Containerized deploy, headless, with turn and spend caps | MLO-14, mLO-3.7a | `test_09`, `test_10` |
| Acceptance pack passes; spec, `CLAUDE.md` and review log submitted | MLO-13 | `test_11`, `test_13` |

## How to work

1. **Set up.** Copy `CLAUDE.md.template` to `CLAUDE.md` and `.claude/settings.json.template` to `.claude/settings.json`. Read both. Edit them for your own build.
2. **Plan first.** Start Claude Code in plan mode (`claude --permission-mode plan`). Give it `SPEC.md` and ask for a plan and a module order. Read the plan before you approve it. Tighten `SPEC.md` where the plan shows a gap, and write down what you changed.
3. **Build in slices.** The test files are numbered in a sensible build order: `test_01` (model wrapper, caps, tracing) through `test_11` (documents). Have Claude Code make one file pass at a time, then read the diff.
4. **Review.** Read the generated code for the risky parts: the write gate, the planner's validation, the memory policy, the HTTP handler. Write what you find in `review-log.md` at the project root, using `templates/review-log.md`. You write the log, not Claude Code: it is the record of what you caught by reading, so the settings template denies Claude edits to it.
5. **Decide.** Write the ADR in `adr.md` at the project root, from `templates/adr.md`. It covers the runtime for one sub-capability and the topology of the whole copilot. Claude Code may draft it (the settings template lets it edit `adr.md`), but a draft is not a deliverable: you revise it, check every UNVERIFIED mark, and own the decision.
6. **Deploy.** Follow the deploy steps below.

Use a mid-tier model for building and the smallest tier for any bulk checks. The review log is yours to write and the ADR is yours to decide; Claude Code may draft the ADR and may not edit the log. Never use `bypassPermissions` outside a container or VM you are prepared to throw away.

About the settings template: it lets Claude read inside the project folder only (there is no bare `Read` rule, which would match every file on the machine). It denies edits to `acceptance/`, `review-log.md`, `CLAUDE.md` and `.claude/` (you change Claude's rules, Claude does not), reads of `.env`, `.env.local`, `.env.production`, `.env.staging`, key files, `~/.ssh` and `~/.aws`, `sudo`, `git push`, `curl`, `wget` and web fetches, asks before Docker, `pip` in any spelling and edits to the deploy files, and turns the sandbox on with `failIfUnavailable` and no unsandboxed retries. The deny rules are not a boundary for shell commands (`git -C . push` and `/usr/bin/curl` do not match them); the sandbox is the boundary, and a deny list is defence in depth. Allowing `git diff *` would let `git diff --output=review-log.md` write a file, so the template allows only exact `git diff` forms and denies `--output`; the files it protects are really protected by the sandbox's write roots. The rule names (`Edit`, `Read`, `Bash(... *)`) and the `sandbox.enabled` key come from Anthropic's permissions and sandboxing pages; the path patterns such as `Edit(./app/**)` follow the syntax lesson M0.2 cites from the permissions page (checked 2026-12-09). Confirm them against the page before you rely on a deny rule. The template starts sessions in plan mode. You run `curl` and `docker` yourself in your own terminal for the deploy step; the deny rule only stops Claude Code from doing it.

## Run the acceptance tests

```bash
cd projects/pp2-multi-agent-coc
python3 -m pytest              # runs acceptance/ against your app/, contracts/, adr.md, review-log.md and deploy files
python3 -m pytest acceptance/test_03_orders_and_write_gate.py   # one file
```

Python 3.9 or newer. (The Agent SDK, which only the ADR discusses, needs Python 3.10 or newer; nothing in this project imports it.) The tests need only `pytest`. They use a fake model, so no key, no network and no cost. At the start, nearly everything fails with an import error; that is expected.

Instructors check the pack against the reference solution with `LAB_DIR=reference python3 -m pytest`. All 488 tests pass there; 390 of them are in your copy, and instructors keep the rest.

Passing the tests is necessary and not enough. The tests check the rules that matter most (who may spend money, what a person must approve, what a cap stops). They do not check that your reply text is good, that your prompts are sound, or that your ADR reasons well. People grade those.

## Spend cap and expected cost

| Phase | Suggested cap | Expected |
|---|---|---|
| Building with Claude Code (mid-tier model) | $60 for the whole project if you pay by API key: set it as a workspace spend limit in the Console. On a seat there is no per-token bill to cap; watch `/usage`. | $25 to $50. UNVERIFIED: an estimate from the average of about $13 per developer per active day that Anthropic's costs page gives for enterprise deployments, over a few active days. Your use will differ; check `/usage`. |
| One live smoke run of the finished service (10 requests) | $2 | About $0.30. UNVERIFIED: about three cents a request at the lesson price table (Sonnet-tier plan, answer and reply, Haiku-tier routing). Re-check the pricing page. |
| Acceptance tests | $0 | $0 |

The service enforces its own limits: 8 turns and $0.25 per request, $5 per process, all changeable by environment variable. Costs the service reports are client-side estimates, not billing data.

## Deploy steps

You do not need Docker for the tests. You need it for this step, which is not on the hand-in list (see "What to hand in"). Without an API key, read the deploy files and skip `docker compose up`; the acceptance tests check them. Check the files by reading them first; the acceptance pack does.

```bash
cp .env.example .env            # untracked; fill in ANTHROPIC_API_KEY and COC_APPROVER_TOKEN
# or export both in your shell; see "How .env values reach the container" below
# lower the caps for a first run, for example COC_MAX_BUDGET_USD=0.10 and COC_PROCESS_BUDGET_USD=1.00
docker compose build
docker compose up -d
docker compose ps               # wait for "healthy"
curl -s localhost:8000/health
curl -s localhost:8000/chat -d '{"customer_id":"C-100","message":"What is your refund window?"}'
curl -s localhost:8000/chat -H "Idempotency-Key: refund-ord-10001-1" \
  -d '{"customer_id":"C-100","message":"Please refund ORD-10001 in full"}'   # waits for approval; the reply gives the approval reference
curl -s -H "X-Approver-Token: $COC_APPROVER_TOKEN" localhost:8000/approvals
curl -s -H "X-Approver-Token: $COC_APPROVER_TOKEN" localhost:8000/approvals/<request_id> \
     -d '{"approved": true, "approver": "Your Name"}'
docker compose down
```

How `.env` values reach the container. Compose reads `.env` to fill the `${NAME:-default}` entries in `compose.yaml`, so the caps, `COC_REFUND_AUTO_LIMIT`, `COC_MODEL` and `COC_MODEL_SMALL` you set in `.env` (or export in your shell) reach the container, and nothing secret is committed. The two secrets are listed by name only (`- ANTHROPIC_API_KEY`, `- COC_APPROVER_TOKEN`) so no value ever sits in a tracked file. UNVERIFIED, not run: whether Compose fills a bare name from `.env` or only from your shell. Until you have confirmed it on a real run, `export ANTHROPIC_API_KEY=... COC_APPROVER_TOKEN=...` in the shell that runs `docker compose up`.

Idempotency keys and the reply. A refund or cancel needs the header `Idempotency-Key` on `POST /chat`: a retry with the same key and the same request moves nothing and says it was already handled, the same key with a different request is a 409, and no key is a 400 before anything runs. Keys are per customer. `/chat` answers with `reply` and `trace_id` only; the intent, stop reason, turns and cost are in the trace and in one log line per request (logger `coc.planner`), found by the trace id. The approval reference and ticket id are in the reply text.

What a restart loses: pending approvals, the audit log, tickets and the order store sit in process memory, and only customer memory persists on the volume. After a restart a customer's waiting refund is gone and nobody is told. A real service keeps the gate's state in a database. The gate, memory and ticket queue are guarded by locks because the HTTP server runs each request on its own thread; the tests in `test_14` run them from many threads at once.

Network egress: the service needs outbound access to the Anthropic API and nothing else. At the network layer, allow only the Anthropic host for this container. Compose cannot enforce that; your host or cloud firewall does.

What "headless" means here: no terminal, no prompts, all settings and caps from the environment, approvals over HTTP. Be aware that `/chat` trusts the customer id it is given; a real service takes it from an authenticated session. In the same way the approver name is an assertion by whoever holds the shared token, not an identity; a real service maps one token per reviewer to a name so the audit log's actor comes from the credential.

## Wiring a real MCP package

The MCP server and client in `app/mcp.py` are a small teaching core. They are framework-independent on purpose: this course does not install or endorse a particular MCP package. Anthropic says official MCP SDKs exist in all major languages, including Python, but the pages the course relies on name no Python package; the Agent SDK's own in-process route is `create_sdk_mcp_server` with `@tool`. The wire version in `app/mcp.py` is a teaching choice: Claude Code's MCP page names protocol revision 2026-07-28 as added by the TypeScript SDK 2.0, and Anthropic's December 2025 post mentions a November 2025 spec release, so check what your server library supports. Your handler function and its schema are what carry over. To use a real package:

1. Pick a package your team has reviewed. Read its current documentation; its API will not match this text exactly.
2. Keep `KnowledgeBase.search` and the `search_policy` handler and schema. Register that one tool with the package's server class, with the same name, description and input schema, and serve it over stdio or HTTP.
3. Replace `McpClient` with the package's client session behind one method, `call_tool(name, arguments) -> str`. `PolicyAgent` uses nothing else.
4. Keep the rules: read-only tools only, and a tool error for bad input rather than a protocol error.
5. To let Claude Code itself call the server, register it with `claude mcp add` or a project `.mcp.json`. Review that file: `claude -p` and SDK runs load project `.mcp.json` servers without asking.

## Rubric

Pass is 70% or more (28 of 40 if you score each row 0 to 5), and it is the gate to Milestone 3.

| Dimension | 0 to 2 | 3 | 4 to 5 |
|---|---|---|---|
| Orchestration design | ad-hoc; unclear roles | roles and contracts exist | contracts complete (schemas, failure modes, HITL, SLA, audit) |
| Topology justification | none | stated | ADR weighs at least two alternatives on cost, latency and risk |
| HITL and safe writes | writes unguarded | approval on writes | approval, confidence thresholds and an audit trail |
| Interoperability | bespoke glue | MCP used once | MCP server and client clean; tools reusable |
| Memory | none or leaky | persists | typed memory, forget, and a context-budget cap |
| Comparative judgment | one runtime, no alternatives weighed | alternatives named | reasoned runtime and topology trade-off write-up (MLO-12, MLO-14) |
| Deployment | runs only locally | containerized | containerized, headless, caps enforced |
| Direction and review (Claude Code) | generated output accepted unread | spec and tests; diff skimmed | spec, plan-mode review, logged findings, accountable owner named |

What to hand in: your `SPEC.md` with a list of what you changed, `CLAUDE.md`, `.claude/settings.json`, `app/`, `contracts/`, `adr.md` (runtime and topology), `review-log.md` (written by you), the deploy files, and the output of `python3 -m pytest`.

## Stretch and catch-up

- **Stretch:** host `policy_agent` as a separate service and call it over A2A. Add an evaluator-optimizer loop that improves draft replies before they are sent. Run the policy worker through the Claude Agent SDK, headless, with `max_turns` and `max_budget_usd` set, and write down what you measured. Challenge specs with test packs: ST-2.3 (separate service) and ST-2.4 (evaluator-optimizer) in `lessons/lanes/stretch/ST-M2.md`.
- **Catch-up:** the contract lint in `acceptance/contract_lint.py` shows what a complete contract needs. Build with two workers first (policy and order) and add the escalation worker once those pass. `test_01` (caps) and `test_04` (memory) are good first targets. More help: `lessons/lanes/catch-up/CU-M2.md` (hint ladder entry "PP-2 — the first moves", primers CU-2.1 to CU-2.6).

## Facts to check yourself

Model IDs and prices follow the course lessons and were read from Anthropic's pages on 2026-12-09. They change; check the models overview and pricing page before a live run. The container files were checked by reading, not by building: Docker was not run when this project was written.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
