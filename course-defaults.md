# Course Tech Defaults and Conventions
### Claude toolbelt, v0.2 (Claude Code edition)

**Version:** 0.2 draft · **Last updated:** 2026-12-09

This file lists the tools, model choices, caps and conventions the course assumes. It replaces the v0.1 version, which described a provider-neutral `llm.py` seam on `litellm`. The course dropped vendor neutrality (DECISIONS D3), so the seam is gone. Where this file and the lessons or project READMEs disagree, the lesson or README for that artifact wins, and the disagreement is a bug to report.

Model IDs, prices and library versions below come from the course lessons and the research note (`docs/_research/anthropic-claude-code-research.md`), read on 2026-12-08 and 2026-12-09. They are snapshots. Check the models overview and pricing pages before a live run (items still unconfirmed are tracked in `docs/SMOKE-TEST.md`).

---

## 1. How you work: Claude Code is the method and the runtime (D2)

You do not write the course's Python. You direct Claude Code: a short spec, an acceptance-test pack, a `CLAUDE.md`, plan mode before edits, and a review of what it generates, with a named human (you) accountable for the result (D12). The reference solutions in the repo show what a passing build looks like; they are not starter code you fill in.

The same tools then run as the agent. The Customer Operations Copilot (COC) is built from Claude Code parts (subagents, skills, hooks, MCP servers) and, for headless and containerized runs, the Agent SDK or a service on the Anthropic SDK (D24b, D25).

What you need installed before Module M0.2:

- Claude Code, installed and signed in. Follow Anthropic's current setup page; the course does not pin an install method.
- A Claude Code login, for example through a company Enterprise seat. An Anthropic API key with billing and a spend limit is optional: it is needed only for a few homework steps and for live runs on the key route (see the README, Access paths; D18). If you want one, create it in the Console with its own limit.
- Git, a shell, and Docker for the deploy step in each project (D19).
- Python 3.9 or newer with `pytest`, to run the acceptance tests and the reference solutions (D13). You review Python; you do not have to author it (D10).

---

## 2. The Anthropic SDK wrapper pattern the references use

Every reference solution that calls a model does it through one small wrapper, so a single file holds the SDK. The real files are `lessons/m1_2/reference/coc_tools/loop.py` (the loop takes a client as an argument), `projects/pp1-coc-knowledge-assistant/reference/coc_assistant/llm.py`, `projects/pp2-multi-agent-coc/reference/app/llm.py` and `projects/pp3-autonomous-platform/reference/coc_platform/llm.py`. They share these rules:

1. **Lazy import.** `import anthropic` happens inside the method that first needs it. Tests and the offline demo run without the package or a key.
2. **Injected client.** The wrapper takes any object with `.messages.create(...)`. Tests pass a fake; production passes nothing and the wrapper builds `anthropic.Anthropic()`, which reads `ANTHROPIC_API_KEY` from the environment.
3. **Key from the environment only.** Never a literal, never a file in the repo. `.env` is untracked and kept out of images; `.env.example` is committed with the key blank.
4. **No sampling parameters.** The wrappers do not pass `temperature`, `top_p` or `top_k`. Some current models return an error for them (D22). Steer behavior with the prompt, structured output and `max_tokens`.
5. **No prefill.** Prefilling the assistant turn is rejected on current models (D22). Use structured output or a tool schema instead.
6. **Text and usage out.** The wrapper joins the `text` blocks of the reply and returns the text with `usage.input_tokens` and `usage.output_tokens`, which feed the spend cap.
7. **Roles pick the tier.** The caller names a role (route, plan, answer, judge) and the wrapper or a small routing function maps it to a model ID.
8. **Retryable errors are separated.** PP-3 maps rate-limit, timeout, connection and overload errors to one `ModelError` so the reliability layer can retry them. Other errors propagate.

The shape, taken from PP-2:

```python
class AnthropicLLM:
    def __init__(self, client=None, model=None, small_model=None):
        self._client = client            # tests inject a fake here
        self.model = model or os.environ.get("COC_MODEL", "claude-sonnet-5-5")
        self.small_model = small_model or os.environ.get("COC_MODEL_SMALL", "claude-haiku-5-5")

    def _get_client(self):
        if self._client is None:
            import anthropic             # lazy
            self._client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY
        return self._client
```

Two things the references do not do. They do not use the Agent SDK for the COC itself; PP-2 and PP-3 run on the Messages API for the reasons in their runtime ADRs, and the Agent SDK appears in those ADRs as an option you must weigh and as a stretch (D24b, D25). They also do not call Managed Agents, which is in beta and has one small lab in M3.8.

---

## 3. Model tier defaults by role

The lessons use four tiers. Pin the ID in an environment variable; do not hard-code it in a new file.

| Role | Tier | Model ID the lessons use | List price per million tokens, input / output |
|---|---|---|---|
| Building with Claude Code (your sessions) | Mid | `claude-sonnet-5-5` | $2 / $10 |
| Answering, planning, drafting in a reference app | Mid | `claude-sonnet-5-5` | $2 / $10 |
| Routing, triage, bulk evals, LLM-judge, critique | Small | `claude-haiku-5-5` | $0.10 / $0.50 (higher above 100,000 prompt tokens) |
| Hard cases, long-running agentic coding, model-tier comparison in M3.7 | Large | `claude-opus-5-5` | $4 / $20 |
| Hardest reasoning and long-horizon agentic work; named for tier selection, not used as a default | Top | `claude-fable-5-2` | $8 / $40 |

Prices are the list prices in the research note and the M3.7 price table, dated 2026-12-09 and UNVERIFIED against the live pricing page. Treat the course's client-side cost figures as estimates, never as billing data.

How each project applies the table:

- **PP-1:** `CLAUDE_MODEL` defaults to `claude-sonnet-5-5`. `CLAUDE_JUDGE_MODEL` defaults to the same model; the README advises pointing it at the smallest tier for a model judge.
- **PP-2:** `COC_MODEL` (`claude-sonnet-5-5`) answers and plans; `COC_MODEL_SMALL` (`claude-haiku-5-5`) routes.
- **PP-3:** the small tier plans, critiques and judges. The mid tier is used only to word the outcome of a write action.

Two lifecycle notes from M3.8. Models are deprecated and then retired on dated schedules, so a pinned ID can stop working; re-check IDs before each run. The minimum notice period for retirement is not stated in the pages read (UNVERIFIED).

---

## 4. Spend caps (D18)

Each project states a suggested cap, and each reference service enforces its own limits. Set a limit on the API key or Console workspace as well; the in-code cap is a client-side estimate.

| Where | Suggested cap | In-code limit |
|---|---|---|
| PP-1, building with Claude Code | $30 for the project (key or workspace limit) | n/a |
| PP-1, the running service | Default $5 per process | `SPEND_CAP_USD`; `MAX_MODEL_CALLS_PER_QUESTION` (default 2) |
| PP-2, building with Claude Code | $60 for the project | n/a |
| PP-2, one live smoke run (10 requests) | $2 | 8 turns and $0.25 per request, $5 per process |
| PP-3, building with Claude Code | $20 for the project | n/a |
| PP-3, a live platform run | $0.50 per run | `COC_MAX_BUDGET_USD`, `COC_MAX_TURNS` |
| `synthetic-data` with `--llm` (optional stretch) | $0.25 | none; the offline default needs no key |
| Acceptance tests, offline demos, CI gate | $0 | n/a |

The building figures rest on Anthropic's published average of about $13 per developer per active day and are estimates for a project of that size, not pilot measurements. Use `/usage` in Claude Code to see your own.

---

## 5. Environment variables

| Variable | Used by | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | live runs on the key route | The key. Export it in your shell or keep it in an untracked `.env`. Not needed on a seat for `claude -p`; a key set in your shell overrides the seat login in `-p` runs. |
| `COURSE_LLM_ROUTE` | PP-1 live runs | `seat` calls Claude through your Claude Code login (`support/seat_client.py`); unset or `api` uses the key. Only PP-1 reads it today. |
| `CLAUDE_MODEL`, `CLAUDE_JUDGE_MODEL` | PP-1 | Answer model and optional cheaper judge model. |
| `SPEND_CAP_USD`, `MAX_MODEL_CALLS_PER_QUESTION`, `MAX_OUTPUT_TOKENS` | PP-1 | Spend, turn and output caps. |
| `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK` | PP-1 | Prices the cap uses. Update when the model changes. |
| `SERVICE_API_KEY` | PP-1 | Optional bearer key callers of `/ask` must present. Empty means local use only. |
| `TOP_K`, `MIN_RELEVANCE`, `MAX_QUESTION_CHARS` | PP-1 | Retrieval and refusal gate. |
| `EVAL_*_MIN` thresholds | PP-1 | Eval gate in CI (faithfulness, citation accuracy, answer correctness, refusal accuracy). |
| `COC_MODEL`, `COC_MODEL_SMALL` | PP-2 | Main and small tier IDs. |
| `COC_MAX_TURNS`, `COC_MAX_BUDGET_USD`, `COC_PROCESS_BUDGET_USD` | PP-2, PP-3 | Per-request turn and spend caps, and the process cap (PP-2). PP-2 defaults: 8, $0.25, $5. PP-3 defaults: 20 and $1.00. |
| `COC_APPROVER_TOKEN`, `COC_REFUND_AUTO_LIMIT` | PP-2 | Human-approval token (approval stays closed while empty) and the refund amount handled without approval. |
| `COC_OFFLINE`, `COC_WORKDIR` | PP-3 | `1` runs the deterministic offline stand-in model with no key and no cost; `0` calls the API. |

Rules that apply to all of them: defaults are safe, invalid values fail at start-up, `.env.example` is committed, `.env` never is, and a key is never baked into an image.

---

## 6. Conventions every project follows

1. **Secrets stay out of the repo.** See section 5.
2. **Every model call goes through the project's wrapper** (section 2). No direct SDK calls scattered through the code.
3. **Offline-first tests.** The acceptance packs and the reference unit tests run with no key and no network, using fakes. A live check is opt-in and capped.
4. **Caps on every run.** A turn cap and a spend cap terminate the run (M3.7).
5. **Spec, tests, `CLAUDE.md`, review log.** Each project ships a spec, an acceptance-test pack, a `CLAUDE.md.template` and a `.claude/settings.json.template`. Your submission includes the spec you wrote, your `CLAUDE.md` and a review of what Claude Code generated (D12). The permission-rule syntax in the settings templates is UNVERIFIED until a live run.
6. **Deploy step.** Each project containerizes the COC and runs it headless, taught in M3.8 (D19). The Dockerfiles were checked by reading; no `docker build` has been run (tracked in SMOKE-TEST).
7. **Synthetic data only.** No real customer data anywhere.

---

## 7. What is deliberately not supported

| Not supported | Why |
|---|---|
| Other model providers, `litellm`, the provider-neutral `llm.py` seam | The course dropped vendor neutrality (D3). Other vendors' frameworks appear only in the MLO-12 conceptual lessons and the ADRs. |
| Dual-framework labs (for example LangGraph plus a raw loop) | Removed with D3. Comparative judgment is taught as a lesson and an ADR. |
| `temperature`, `top_p`, `top_k` in lesson or project code | Some current models reject them (D22). |
| Assistant-turn prefill | Rejected on current models (D22). |
| Authoring Python as a prerequisite | Prerequisites are engineering experience, not Python fluency (D10). |
| Hands-on Bedrock, Vertex or Foundry labs | Labs run on the Anthropic API only; the cloud surfaces are decision exercises, so no cloud accounts are needed (D11). |
| A Managed Agents lab as a requirement | It is beta. One small optional lab exists in M3.8; its cost (about $0.015 by arithmetic from list prices) was not measured (D11). |
| An Anthropic embedding model | Anthropic offers none. The default is the offline toy embedder; Voyage is an optional stretch, recorded as an exception to D11 (D23, D24a). |
| Python below 3.9 | The references and tests use no newer syntax than 3.9, and nothing is promised below it. |
| The GAIA-subset benchmark gate | Replaced by the held-out COC eval set plus scenario assessments; GAIA stays an optional stretch (D17). |

---

## 8. Every default and the decision that set it

| Default | Value | Decision |
|---|---|---|
| Build method | Claude Code, directed with specs, tests, `CLAUDE.md` and review | D2, D12 |
| Agent runtime | Claude Code parts plus the Agent SDK for headless runs; PP-2 and PP-3 reference services on the Anthropic SDK, with the ADR weighing the alternatives | D2, D24b, D25 |
| Provider | Anthropic API only | D3, D11 |
| Provider-neutral seam | Removed | D3 |
| Reference solutions and acceptance tests | Python, written by the course, not the learner | D13 |
| Python version | 3.9 or newer for references and tests (project Dockerfiles use 3.11 or 3.12.8 images; the PP-1 tag floats, which is a known item to harden) | D13 |
| Prerequisites | Professional engineering experience; a Claude Code login; an API key is optional | D10, D18 |
| Build model | Mid tier, `claude-sonnet-5-5` | D18 |
| Bulk eval, judge, routing model | Smallest tier, `claude-haiku-5-5` | D18 |
| Spend caps | Per project (section 4) | D18 |
| Model IDs and prices | Snapshot from the lessons, to be re-checked | D20, SMOKE-TEST |
| Sampling parameters and prefill | Not used | D22 |
| Embeddings | Offline toy embedder; Voyage optional | D24a |
| Retrieval | Agentic search with tools by default | D16 |
| Eval gate | Held-out COC eval set plus scenario assessments | D17 |
| Deploy step | Containerized, headless, with turn and spend caps | D19 |
| Cloud surfaces | Decision exercises, not labs | D11 |
| Rubric | Eight equal 0 to 5 rows, pass at 28 of 40 (PP-2) | D24c |
| Effort estimate | 150 to 170 hours until a pilot | D15 |

---

## Known conflicts to resolve

- The spec, section 13, still says "Python 3.11+ with `uv`". The lessons, tests and this file say Python 3.9 or newer, and the projects document `pip`-style `requirements.txt` files, not `uv`. The spec text needs a decision from the owner.
- `anthropic>=0.40` in the project `requirements.txt` files is a floor not checked against PyPI.
- The Agent SDK install command (`pip install claude-agent-sdk`) comes from the research note and has not been run here. The SDK quickstart states "Node.js 18.14+ or Python 3.10+", so the SDK is the one place the Python 3.9 floor does not apply; tests that need the SDK skip on 3.9.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
