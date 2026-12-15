<!--
  MASTER COURSE — working document "for further development."
  Build order & conventions are documented in §0.4. This v0.2 draft is complete
  through §15 — extend by appending new sections at the end.
-->

# Agentic Architecture: From Foundations to Production
### A self-paced master course in building, evaluating, securing, and operating production AI agents

**Version:** 0.2 (Claude Code edition, draft for review) · **Compiled:** June 2026 · **Revised:** December 2026
**Companion research:** _research/agentic-curriculum-landscape.md (instructor edition) — the six-provider competitive analysis and gap map that this curriculum is designed against.
**v0.2 sources:** DECISIONS.md (instructor edition) (the 21 settled refactor decisions) · _research/anthropic-claude-code-research.md (instructor edition) (official-source facts the objectives cite) · change log in §16. The certification alignment is given to enrolled learners.

---

## §0 — How to read this document

### 0.1 What this is
A complete, **backward-designed** master course. Following *Understanding by Design* (Wiggins & McTighe), it is built in the order **objectives → evidence (assessments) → learning experiences (content)** — never topics first. Everything carries an ID so it can be traced: every piece of content, every assessment, and every project maps back to a stated learning objective (see the traceability matrices in §9).

### 0.2 Who it serves (mixed cohort, self-paced)
Designed for a **single self-paced learner** taking the course individually, with **layered differentiation** so it fits a range of starting points:

| Lane | For whom | How it shows up |
|---|---|---|
| 🟢 **Core** | Everyone — the required spine | All modules, all three production projects |
| 🔵 **Stretch** | Strong / senior engineers | Harder project variants, papers, optimization & scale challenges. Files `lessons/lanes/stretch/ST-M0.md` to `ST-M3.md` and `ST-PP3.md`; about 49 h in all (see 0.6) |
| 🟡 **Catch-up** | Newer engineers | Milestone 0 on-ramp + "Catch-up" call-outs with extra scaffolding. Files `lessons/lanes/catch-up/CU-M0.md` to `CU-M3.md`; 24.5 h for M0 and M1, 39.25 h with M2 and M3 (see 0.6) |

**Prerequisites (Core):** professional engineering experience: you can read and review code, use the command line and Git, and understand basic HTTP/JSON. No Python authoring is required, because Claude Code writes the code you direct and you review it. No prior ML/LLM experience is required; Milestone 0 builds the mental model and the Claude Code working method. **Access and cost:** learners need Claude Code access and an Anthropic API key with billing for the headless, Agent SDK and Managed Agents work. Labs default to a mid-tier model for building and the smallest tier for bulk evals, and every project carries a suggested spend cap (M3.7). **Catch-up** learners should budget extra time on M0; **Stretch** learners may test out of M0 via the M0 challenge set.

### 0.3 Pedagogical commitments (harvested from the research — see landscape §5)
1. **Concept → lab pairs.** Every abstract idea is immediately verified by the learner in code (Arize/Udacity pattern).
2. **One evolving reference system.** A single product — the **"Customer Operations Copilot" (COC)** — grows across all three production projects: a RAG assistant (P1) → a multi-agent operations system (P2) → a fully autonomous, observable, self-recovering platform (P3). Continuity beats a new toy example per module (DeepLearning.AI memory-course pattern). *Instructors may re-theme COC to another domain (fintech, healthcare, dev-tooling); the architecture is domain-portable.*
3. **Pattern-first spine, comparative judgment.** Concepts are taught via Ng's four patterns (Reflection, Tool Use, Planning, Multi-Agent) and Anthropic's workflow patterns, then built on Claude Code. Learners build judgment about *which pattern, runtime, topology and deployment surface when* through ADRs and decision exercises, not by re-implementing the same task in a second vendor's framework (landscape G5, kept as MLO-12; see DECISIONS D3).
4. **Production-grade by default.** The topics short-form courses skip — cost economics, agent security, failure recovery, observability, synthetic data, TDD-for-agents (landscape G1–G9) — are **first-class modules**, not footnotes.
5. **Governance from public standards only.** NIST AI RMF, ISO/IEC 42001, EU AI Act, OWASP LLM Top 10, MITRE ATLAS — woven at every architectural tier (Microsoft pattern), never bolted on at the end.
6. **Objective gates.** Advancement between milestones is gated by **rubric-graded projects** (Udacity model) and a **held-out COC eval set plus scenario-based judgment items**, not by seat time.
7. **Claude Code is the method *and* the runtime.** Learners direct Claude Code with specs, acceptance tests, `CLAUDE.md` and review; the COC itself runs on Claude Code parts (subagents, skills, hooks, MCP) plus the Agent SDK for headless runs. Python remains the language of the reference solutions and acceptance tests, but learners review it rather than type it. Review of generated code is graded, because accountability for AI-generated code stays with the human.
8. **Judgment is assessed, not just building.** Selection, diagnosis and evaluation under constraints matter as much as building. Each module therefore carries original scenario-based items (`SI-*`) and ADRs alongside labs.

### 0.4 ID conventions (used everywhere for traceability)
| Prefix | Meaning | Example |
|---|---|---|
| `MLO-n` | **Major** (terminal) learning objective | `MLO-5` |
| `mLO-x.y` | **Minor** (enabling) objective inside module *x* | `mLO-2.3` |
| `FA-…` | **Formative** assessment (low-stakes, frequent) | `FA-1.2` |
| `SA-…` | **Summative** assessment (graded, proves mastery) | `SA-M1` |
| `HW-…` | Homework assignment | `HW-3.4` |
| `IE-…` | Industry example illustrating a concept | `IE-RAG-Perplexity` |
| `MP-…` | Milestone **mini-project** (skill-builder) | `MP-2` |
| `PP-n` | **Production Project** (the three escalating builds) | `PP-3` |
| `SI-x.y` | **Scenario item set** for module *x.y*: original scenario-based judgment items (select, diagnose, evaluate, rank) | `SI-3.4` |
| `ADR-…` | **Architecture Decision Record**: a standing deliverable; the trade-off and residual risk stated explicitly | `ADR-PP2` |

Bloom's level is tagged on each objective in **[brackets]**: `[Remember] [Understand] [Apply] [Analyze] [Evaluate] [Create]`.

### 0.5 Self-paced assessment model (no cohort)
Because the course is taken individually, traditional peer/instructor grading is replaced by four objective or semi-objective mechanisms:
- **Auto-graded checks** — quizzes and unit tests that pass/fail deterministically.
- **Rubric self-assessment** — learner scores their own work against an explicit rubric (rubrics provided for every SA and PP).
- **AI reviewer** — an LLM-as-judge harness (the learner *builds* this in M3.1) scores project artifacts against the rubric; learners experience evaluation from both sides.
- **Objective gates** — a held-out COC eval set, the provided acceptance-test packs, and scenario-based judgment items (`SI-*`) that don't depend on self-grading.

> **Optional facilitated mode.** If an instructor or cohort *is* available, every SA/PP rubric doubles as a human review rubric and the mini-projects support peer review. The course works either way.

### 0.6 Lane files, hours and Distinction
Lane content lives under `lessons/lanes/`, with a guide at `lessons/lanes/README.md`.

| Lane file | Stated hours |
|---|---|
| `catch-up/CU-M0.md` · `CU-M1.md` · `CU-M2.md` · `CU-M3.md` | 13 · about 11.5 · about 7.5 · about 7.25 (total 39.25; M0 and M1 alone 24.5) |
| `stretch/ST-M0.md` (M0 test-out) · `ST-M1.md` · `ST-M2.md` · `ST-M3.md` · `ST-PP3.md` | about 2 · 11 · 14 · 12 · 10 (total about 49) |

The hours are priors, not measurements (`effort-calibration.md`). Lanes never replace a Core gate: Catch-up earns no credit and Stretch cannot stand in for a Core pass. Stretch work is evidence offered for the PP-3 Distinction (≥90%, §9.4), and each Stretch file maps its challenges to the rubric rows they support. **This specification defines no conversion from Stretch challenges to Distinction points.** Thresholds inside the Stretch files are proposals; the pilot settles them (D15), and until then the instructor decides.

---

## §1 — Program map

**Total learner effort:** ~150–170 hours Core (bootcamp-equivalent, self-paced). Stretch adds ~40–60 h (the lane files total about 49 h); Catch-up adds ~20–30 h on M0–M1 (the lane files total 24.5 h there, and 39.25 h if the optional M2 and M3 files are also used). Lane hours are on top of Core and change no Core figure.
**Structure:** 4 milestones, 21 modules, 6 mini-projects, 3 production projects. Hour figures are estimates; directing and reviewing replaces much typing time, and the three added modules are offset by trims elsewhere. Re-baseline after a pilot (`effort-calibration.md`). Each milestone **ends in a production project that gates the next milestone.**

```mermaid
graph TD
    M0["🟡 MILESTONE 0 — Foundations On-Ramp<br/>LLM mental model · Directing Claude Code · CLAUDE.md · plan mode · permissions · reviewing generated code<br/>(~15h · test-out available)"]
    subgraph MS1["MILESTONE 1 — Retrieval & Grounding (~35h)"]
        M11["M1.1 Prompting & Structured Output"]
        M12["M1.2 Tool Use / Function Calling"]
        M13["M1.3 Retrieval Fundamentals & Architecture Choice"]
        M14["M1.4 Advanced & Agentic RAG + RAG Eval"]
        M11-->M12-->M13-->M14
    end
    subgraph MS2["MILESTONE 2 — Agentic Orchestration (~48h)"]
        M21["M2.1 The Agent Loop: Reflection · ReAct · Plan-Execute"]
        M22["M2.2 Memory & State"]
        M23["M2.3 Workflow Patterns (the 5 patterns)"]
        M24["M2.4 Multi-Agent Systems & Topologies"]
        M25["M2.5 Interoperability: MCP · A2A · Orchestration Contracts · HITL"]
        M26["M2.6 Claude Code Extension Surface: Skills · Subagents · Hooks · Plugins · CI"]
        M21-->M22-->M23-->M24-->M25-->M26
    end
    subgraph MS3["MILESTONE 3 — Production Engineering (~66h)"]
        M31["M3.1 Evaluation & TDD for Agents"]
        M32["M3.2 Observability & Monitoring"]
        M33["M3.3 Reliability & Failure Recovery"]
        M34["M3.4 Security & Guardrails (OWASP LLM)"]
        M35["M3.5 Governance & Responsible AI (NIST/ISO/EU)"]
        M36["M3.6 Synthetic Data Generation"]
        M37["M3.7 Cost & Performance Optimization"]
        M38["M3.8 Deployment Surfaces · Agent Runtimes · Model Lifecycle"]
        M39["M3.9 Stakeholder Communication · SLAs · ADRs · Handoff"]
        M31-->M32-->M33-->M34-->M35-->M36-->M37-->M38-->M39
    end
    M0 --> MS1
    MS1 -->|"🚀 PP-1: RAG Assistant<br/>(gate)"| MS2
    MS2 -->|"🚀 PP-2: Multi-Agent COC<br/>(gate)"| MS3
    MS3 -->|"🚀 PP-3: Autonomous Platform<br/>+ Capstone Demo"| DONE["🎓 Completion<br/>(rubric + eval gates passed)"]
```

**Mini-projects (skill-builders, between the big three):**
`MP-1` prompt-eval harness (M1.1) · `MP-2` typed multi-tool agent (M1.2) · `MP-3` ReAct loop from scratch on the Messages API, no SDK-managed loop (M2.1) · `MP-4` memory-augmented agent (M2.2) · `MP-5` MCP server + client (M2.5) · `MP-6` LLM-as-judge rig (M3.1).

---

## §2 — Major (terminal) Learning Objectives

By course completion, the learner can:

| ID | Major Learning Objective | Bloom | Milestone | Proven by |
|---|---|---|---|---|
| **MLO-1** | **Architect retrieval-augmented systems** that ground LLM outputs in external knowledge with measurable faithfulness and citations. | [Create] | M1 | PP-1, SA-M1 |
| **MLO-2** | **Design and implement single-agent loops** that apply reflection, tool use, and planning to accomplish multi-step tasks. | [Create] | M2 | MP-3, SA-M2 |
| **MLO-3** | **Engineer memory and state architectures** (short-term, long-term; episodic/semantic/procedural) for stateful agents. | [Create] | M2 | MP-4, PP-2 |
| **MLO-4** | **Orchestrate multi-agent systems**, selecting topologies (single-loop / manager / decentralized) and interoperability protocols (MCP, A2A) appropriate to a workload. | [Evaluate]→[Create] | M2 | PP-2, SA-M2 |
| **MLO-5** | **Construct evaluation harnesses** (offline & online, LLM-as-judge, trajectory, end-state) that quantify agent quality and catch regressions; **practice TDD for agents.** | [Create] | M3 | MP-6, PP-3 |
| **MLO-6** | **Instrument agents for observability** (distributed tracing, metrics, cost/latency) and **monitor them in production.** | [Apply]→[Analyze] | M3 | PP-3, SA-M3 |
| **MLO-7** | **Engineer reliability & failure recovery** (retries, fallbacks, circuit breakers, checkpointing/durable execution, human escalation) against an explicit **failure-mode taxonomy.** | [Create] | M3 | PP-3 |
| **MLO-8** | **Secure and govern agents** — defend against the OWASP LLM Top 10 (esp. direct & indirect prompt injection, tool misuse) and produce governance artifacts mapped to NIST AI RMF / ISO 42001 / EU AI Act. | [Evaluate] | M3 | SA-M3, PP-3 |
| **MLO-9** | **Generate synthetic data** for evaluation sets, edge-case stress testing, and demonstration without exposing real data. | [Create] | M3 | PP-3 |
| **MLO-10** | **Optimize agent cost and performance** (semantic caching, batching, model routing, token budgeting) against explicit SLOs. | [Evaluate] | M3 | PP-3 |
| **MLO-11** | **Deliver a production-grade autonomous agentic platform** integrating all of the above with a reliable, synthetic-data-driven demo — and **defend the architecture's trade-offs.** | [Create] | Capstone | PP-3 + defense |
| **MLO-12** | **Exercise comparative judgment** — justify runtime, topology, model-tier, deployment-surface, and protocol choices against requirements, cost, and risk. | [Evaluate] | M2–M3 | recurring ADRs |
| **MLO-13** | **Direct Claude Code as an engineering method and as an agent runtime**: write specs and acceptance tests, configure `CLAUDE.md`, permissions, skills, subagents, hooks, MCP and headless/CI runs, and review the generated code with human accountability. | [Apply]→[Evaluate] | M0, M2 | PP-1, PP-2, SA-M0 |
| **MLO-14** | **Select and operate deployment surfaces and agent runtimes** (Anthropic API, Bedrock, Google Cloud, Foundry; Messages API loop, Agent SDK, headless Claude Code, Managed Agents) under residency, compliance and feature constraints, and manage the model lifecycle (tiers, pinning, migration). | [Evaluate] | M3 | SA-M3, PP-3 |
| **MLO-15** | **Communicate architecture to stakeholders**: surface unsupportable commitments in requirements and SLAs, write honest ADRs, and hand a system over to operations. | [Apply]→[Create] | M3 | SA-M3, PP-3 defense |

> The certification alignment is given to enrolled learners.

---

## §3 — MILESTONE 0 · Foundations On-Ramp 🟡
*~15h · Catch-up lane primarily · Stretch learners may test out via the M0 challenge set (`SA-M0`).*

> **Goal:** establish a correct mental model and a working toolchain so no one is debugging `pip` while trying to learn agent loops. The single most common reason beginners stall in agent courses is environment + LLM-API friction; M0 removes it.

### Module M0.1 — How LLMs actually behave (the mental model)
**Effort:** 7h
**Enabling objectives**
- `mLO-0.1a` **[Understand]** Explain tokens, context windows, sampling (temperature/top-p), and why LLM output is *probabilistic*, not rule-based.
- `mLO-0.1b` **[Understand]** Describe what a model can/can't know (training cutoff, no native tool access, hallucination as a failure mode).
- `mLO-0.1c` **[Apply]** Call a Claude model via the Messages API (direct a Claude Code-built script), observe and constrain output variation (schema-constrained output, `max_tokens`, `stop_reason`), and read usage.

**Curricular content** (→ objective)
- Tokenization & context windows; cost is per-token (→ 0.1a) · Sampling and why the same prompt varies (→ 0.1a) · The model as a "next-token predictor with no memory between calls" (→ 0.1b) · Hallucination, knowledge cutoff, and why grounding (RAG) and tools exist (→ 0.1b) · First API call: messages, system prompt, temperature, streaming, token counting (→ 0.1c).

**Industry example** — `IE-MENTALMODEL-Klarna`: Klarna's assistant handling ⅔ of customer-service chats illustrates *why* probabilistic systems need guardrails and escalation — set up here, paid off in M3.4/M3.5.

**Formative** — `FA-0.1` "predict the behavior" check (does constraining the output format guarantee identical output? why not?): ten true-or-false items with a printed key in the lesson for self-checking, plus five auto-graded scenario items in `assessments/quiz_bank.json`. → 0.1a/0.1b
**Homework** — `HW-0.1` Write three prompts, run each 5× as free text and 5× schema-constrained, tabulate variance; one-paragraph explanation. → 0.1a/0.1c
**Catch-up** call-out: linked primer on HTTP/JSON and async/await.

### Module M0.2 — Directing Claude Code
**Effort:** 8h
**Enabling objectives**
- `mLO-0.2a` **[Apply]** Install and authenticate Claude Code, set a project up (`/init`, `CLAUDE.md` under ~200 lines, `.claude/rules/` for path-scoped rules), and keep secrets out of the repo.
- `mLO-0.2b` **[Apply]** Direct a task end to end: write a short spec and acceptance tests, use **plan mode** to review the approach before edits, then let Claude Code implement against the tests.
- `mLO-0.2c` **[Analyze]** Choose a **permission mode** (`default`, `acceptEdits`, `plan`, `auto`, `dontAsk`, `bypassPermissions`) and write allow/ask/deny rules for a task; explain why `bypassPermissions` needs an isolation boundary.
- `mLO-0.2d` **[Evaluate]** **Review generated code**: read a diff, run the tests, find what the model got wrong or left untested, and record who is accountable for it.

**Curricular content** (→ objective)
- Setup, authentication, API-key hygiene, `/model` and `/effort`, `/usage` and `/context` to see what a session costs (→ 0.2a) · `CLAUDE.md` hierarchy (managed, user, project, local), `@path` imports, auto memory; concatenation not override (→ 0.2a) · Spec-and-tests-first prompting; plan mode (Shift+Tab or `--permission-mode plan`); iterative refinement; `/clear` between tasks (→ 0.2b) · Permission rules evaluate deny, then ask, then allow, first match wins; sandboxing basics (→ 0.2c) · The review loop: diff reading, test execution, mutation-style checks, a review log (→ 0.2d).

**Industry example** — `IE-CODEGEN-ClaudeCodeSDLC`: AI-assisted development in a team SDLC, where the speed gain is real and the review burden moves to humans. *(Example to be sourced in the lesson pass; see research §1.)*

**Formative** — `FA-0.2` given a `CLAUDE.md`, a permission config and a diff, find the two problems (an over-broad allow rule, an untested branch). → 0.2c/0.2d
**Homework** — `HW-0.2` Direct Claude Code to build `extract_contact(text) -> Contact` from your spec and the provided acceptance tests; submit the spec, the plan-mode transcript, a review log with ≥3 findings, and a green test run. → 0.2b/0.2d
**Scenario items** — `SI-0.2` (original items on mode and rule selection, and on review accountability).
**Summative (milestone)** — `SA-M0` **Foundations gate / test-out:** a 20-item auto-graded quiz (M0.1 + M0.2 content) + the `HW-0.2` artifacts passing the provided acceptance tests. Passing (≥80%) unlocks M1; Stretch learners who pass immediately may skip M0 content. → MLO-13 (seed), prerequisites

---

## §4 — MILESTONE 1 · Retrieval & Grounding 🟢
*~35h · Terminal objective: **MLO-1**. Gate: **PP-1**.*

> **Why retrieval first** (IBM/Coursera pedagogical order, landscape §5): grounding is the foundation every later agent capability rests on. An agent that can't retrieve reliable context can't plan or act reliably.

### Module M1.1 — Prompting & Structured Output for reliability
**Effort:** 9h · builds `MP-1`
**Enabling objectives**
- `mLO-1.1a` **[Apply]** Apply prompt structure (role, clear instructions, delimited data, examples, step-by-step) to raise output reliability.
- `mLO-1.1b` **[Analyze]** Diagnose prompt failures via error analysis and iterate systematically.
- `mLO-1.1c` **[Create]** Direct Claude Code to build a **prompt-evaluation harness** that scores prompt variants on a labeled set.
- `mLO-1.1d` **[Apply]** Produce **schema-valid structured output** (strict tool schemas / JSON-schema outputs; forced tool choice only on models that accept it, which Haiku 5.5 does and Sonnet 5.5 and Opus 5.5 do not), validate it, and add a validation-and-retry loop.
- `mLO-1.1e` **[Understand]** Distinguish the **Messages API loop** (you own it), the **Agent SDK** (a library you operate), **headless Claude Code** and **Claude Managed Agents** (Anthropic runs the loop); the distinction the rest of the course builds on.

**Curricular content** (→ objective)
- Anthropic's prompt-engineering ladder (clear & direct → roles → separate data from instructions → examples → chain-of-thought → avoid hallucination) (→ 1.1a) · Structured output as a reliability tool; why prefill is rejected on current models (Claude 4.6 and later) and what replaces it: explicit format instructions and structured outputs (→ 1.1a) · Systematic prompt iteration: build a dataset, define a metric, A/B prompts (→ 1.1b/1.1c) · Prompt versioning & regression (foreshadows M3.1) (→ 1.1c) · Structured output three ways, runtime validation and retry; Message Batches for bulk work (→ 1.1d) · Runtime landscape: Messages API, Agent SDK, headless Claude Code, Managed Agents (→ 1.1e).

**Industry example** — `IE-PROMPT-GitHubCopilot`: how Copilot's system prompt + repository context shapes completion quality; small prompt changes, large behavioral deltas.

**Formative** — `FA-1.1` "fix this prompt" exercises (5 broken prompts → improve + explain). → 1.1a/1.1b
**Homework** — `HW-1.1` Take a provided 30-example task; write 3 prompt variants; report win-rates with a confusion matrix. → 1.1b
**Mini-project** — `MP-1` **Prompt-eval harness:** direct Claude Code to build, from your spec and acceptance tests, a harness that takes a JSONL dataset and ≥3 prompt variants and outputs a scored comparison table (exact-match + a simple LLM-judge). Reused and upgraded in M3.1. → 1.1c / MLO-5(seed)
**Stretch** — add a structured "LLM-as-judge" grader with rubric; compare to exact-match.
**Scenario items** — `SI-1.1` (system prompt diagnosis and revision; prompting technique selection).

### Module M1.2 — Tool Use / Function Calling
**Effort:** 8h · builds `MP-2`
**Enabling objectives**
- `mLO-1.2a` **[Understand]** Explain the tool-use loop: model emits a tool call → your code executes → result returned → model continues.
- `mLO-1.2b` **[Apply]** Define typed tools with good schemas/docstrings and handle tool errors.
- `mLO-1.2c` **[Create]** Compose a multi-tool agent that selects among tools to satisfy a goal.
- `mLO-1.2d` **[Evaluate]** Critique tool design for agent ergonomics (naming, granularity, error messages) — *"writing tools for agents."*

**Curricular content** (→ objective)
- The loop mechanics; `tool_choice` `auto` / `any` / forced `tool` / `none`, and where forced use is unsupported (→ 1.2a) · Schema design, validation, and returning *useful* errors the model can recover from (→ 1.2b/1.2d) · Parallel tool calls; when to stop (→ 1.2a) · Tool-design heuristics: few well-named tools beat many overlapping ones; descriptions are prompts (→ 1.2d).

**Industry example** — `IE-TOOLS-Cursor`: how a coding agent's tool surface (read file, edit, run, search) is deliberately small and composable — a case study in tool granularity.

**Formative** — `FA-1.2` schema-design critique: given 4 tool definitions, identify the two that will cause agent confusion and why. → 1.2d
**Homework** — `HW-1.2` Implement `get_weather` + `search_flights` + `book_flight` with typed schemas and graceful error returns; force a failure and show recovery. → 1.2b
**Mini-project** — `MP-2` **Typed multi-tool agent:** a CLI agent with ≥3 tools (one read, one compute, one write-with-confirmation) that completes a goal; **built once as a Messages API tool-use loop and once as Agent SDK custom tools** to feel the difference (MLO-12 seed). → 1.2c
**Catch-up** — guided walkthrough of the bare loop before the SDK.
**Scenario items** — `SI-1.2` (least-privilege tool configuration; tool description and boundary diagnosis). Anthropic's *Writing effective tools for AI agents* supplies the build-evaluate-iterate method.

### Module M1.3 — Retrieval Fundamentals & Architecture Choice
**Effort:** 8h
**Enabling objectives**
- `mLO-1.3a` **[Understand]** Explain embeddings, vector similarity, and why semantic search beats keyword for grounding.
- `mLO-1.3b` **[Apply]** Build an ingest → chunk → embed → store → retrieve → generate pipeline.
- `mLO-1.3c` **[Analyze]** Choose chunking strategy and `k` by inspecting retrieval quality.
- `mLO-1.3d` **[Evaluate]** Select among a **pre-built RAG pipeline, agentic search with tools, and full-corpus context** for a stated corpus, query pattern, and latency/cost limit, and justify the rejected options.

**Curricular content** (→ objective)
- Embeddings & vector stores (an example stack such as FAISS/Chroma/pgvector; any equivalent works) (→ 1.3a) · Chunking strategies (fixed, recursive, semantic, structure-aware) and their trade-offs (→ 1.3c) · The naive-RAG pipeline end-to-end; prompt assembly with retrieved context; **citations** (→ 1.3b) · Failure modes: lost-in-the-middle, irrelevant retrieval, stale index (→ 1.3c) · **Architecture choice:** the three options by corpus size and shape, query pattern, latency and cost; agentic search with Grep/Glob/Read-style tools (as in Claude Code) is the course default, the embedding pipeline is one option (→ 1.3d).

**Industry example** — `IE-RAG-Perplexity` & `IE-RAG-Glean`: Perplexity (consumer answer-engine with citations) and Glean (enterprise search/RAG over corporate knowledge) as the two canonical RAG shapes — open-web vs permissioned-corpus (the latter foreshadows access control in M3.5).

**Formative** — `FA-1.3` retrieval-inspection lab: given a query that returns junk, identify whether the fault is chunking, embedding, or `k`. → 1.3c
**Homework** — `HW-1.3` Ingest a provided 50-doc corpus; build the pipeline; answer 10 questions with citations; note 2 retrieval failures and hypothesize causes. → 1.3b/1.3c
**Scenario items** — `SI-1.3` (retrieval architecture selection; contextual-retrieval and fallback configuration).

### Module M1.4 — Advanced & Agentic RAG + RAG Evaluation
**Effort:** 10h · feeds `PP-1`
**Enabling objectives**
- `mLO-1.4a` **[Apply]** Improve retrieval with re-ranking, hybrid (keyword+vector) search, query rewriting, and HyDE.
- `mLO-1.4b` **[Create]** Build **agentic RAG** — an agent that decides *whether/what* to retrieve, can query multiple sources, and self-checks.
- `mLO-1.4c` **[Evaluate]** Measure RAG quality with the **RAGAS** metric family (context precision/recall, faithfulness, answer relevancy) and act on the numbers.

**Curricular content** (→ objective)
- Re-rankers, hybrid search, query transformation, HyDE, parent-document & contextual retrieval (→ 1.4a) · Agentic RAG: retrieval-as-a-tool, multi-source routing, self-query, answer verification (→ 1.4b) · **RAG evaluation**: the RAGAS dimensions, building a golden eval set, faithfulness/grounding checks; evaluation as the thing that tells you an improvement *actually improved* (→ 1.4c) · Brief: knowledge-graph RAG as an alternative grounding (→ 1.4a, Stretch).

**Industry example** — `IE-AGRAG-Harvey`: Harvey (legal) needs *faithful, cited* answers over case law — a domain where an unfaithful RAG answer is a malpractice risk; motivates faithfulness metrics.

**Formative** — `FA-1.4` Given RAGAS scores (low context-recall, high faithfulness), prescribe the fix (retrieve more/better vs constrain generation). → 1.4c
**Homework** — `HW-1.4` Add a re-ranker to `HW-1.3`'s pipeline; report RAGAS before/after on a 25-question golden set. → 1.4a/1.4c
**Scenario items** — `SI-1.4` (reading RAGAS and trace evidence to prescribe a retrieval fix).
**Summative (milestone)** — `SA-M1` **Written architecture brief + the PP-1 build.** A 1–2 page ADR (Architecture Decision Record) justifying chunking, retrieval, and eval choices, scored against the SA-M1 rubric, **plus** passing PP-1. → MLO-1, MLO-12

---

## §5 — 🚀 Production Project 1 (`PP-1`): The COC Knowledge Assistant
*Milestone-1 gate. The first stage of the evolving Customer Operations Copilot.*

**Brief.** Direct Claude Code, against the provided spec and acceptance-test pack, to build and **deploy** a production-grade RAG assistant that answers customer + internal-policy questions over a knowledge base (product docs, returns/refund policy, FAQ), **with citations**, an eval suite, and basic guardrails.

**Required capabilities → objectives**
| Requirement | Maps to |
|---|---|
| Ingest pipeline (chunk/embed/store) over a provided multi-format corpus | mLO-1.3b |
| Retrieval with re-ranking + hybrid search; citations on every answer | mLO-1.4a, mLO-1.3b |
| Agentic retrieval: refuses/escalates when context is insufficient (no hallucinated policy) | mLO-1.4b |
| **RAGAS eval suite** with a ≥30-item golden set; CI check fails build if faithfulness < threshold | mLO-1.4c, MLO-5(seed) |
| Structured, validated answers (answer + citations + confidence) | mLO-1.1d |
| **Deployed in a container** (Dockerfile + compose) behind an API (FastAPI) with a minimal UI; secrets via environment, never in the image; README | MLO-1, MLO-14 (gap G1) |
| Provided acceptance-test pack passes; spec, `CLAUDE.md`, plan-mode transcript and review log submitted | MLO-13, mLO-0.2b/0.2d |
| ADR documenting trade-offs | MLO-12 |

**Stretch 🔵** — add knowledge-graph retrieval for multi-hop questions; add a semantic cache (foreshadows M3.7) and measure latency/cost delta.
**Catch-up 🟡** — provided spec, `CLAUDE.md` template and acceptance-test pack, with the FastAPI shell.

**Rubric (self-assessed + AI-reviewer; pass = ≥70%, gate to Milestone 2)**
| Dimension | 0–2 (Inadequate) | 3 (Competent) | 4–5 (Production-grade) |
|---|---|---|---|
| Grounding & citations | hallucinates policy; no citations | cites sources; mostly faithful | every claim cited; **refuses when unsupported** |
| Retrieval quality | naive top-k only | re-ranking added | hybrid + re-rank + query rewrite, measured |
| **Evaluation** | none | RAGAS run once | RAGAS in **CI gate** with golden set + thresholds |
| Reliability/validation | crashes on bad input | validates output | typed output + retry/repair + graceful degradation |
| Deployment & docs | runs only locally, no docs | containerized and deployed, thin README | container + README + ADR + reproducible env + stated spend cap |
| Direction & review (Claude Code) | no spec; generated output accepted unread | spec + tests; diff skimmed | spec, plan-mode review, ≥3 logged review findings, accountable owner named |

> **Seat-only track (D39).** A learner with a Claude Code seat and no API key meets the PP-1 definition of done as follows: the acceptance pack passes; `make eval` runs through the seat route (`COURSE_LLM_ROUTE=seat`; the default `SPEND_CAP_USD` of $5 covers a full run); the container check uses the fake client (image build, `/health`, `test_gateway.py`), because the container image has no Claude Code login. A live container answer is optional and needs an API key. The pass mark (≥70%) and the rubric do not change.

> **Industry framing:** PP-1 is the shape of Intercom **Fin**, Glean Assistant, and Notion Q&A — grounded answers over a permissioned corpus. You are building the production skeleton those products share.

---

## §6 — MILESTONE 2 · Agentic Orchestration 🟢
*~48h · Terminal objectives: **MLO-2, MLO-3, MLO-4** (+ MLO-12). Gate: **PP-2**.*

> **The spine of this milestone is Ng's four patterns** (Reflection, Tool Use, Planning, Multi-Agent) and Anthropic's workflow patterns, built on Claude Code parts and the Agent SDK. The learner separates *architectural concept* from *runtime API* by building the loop first on the raw Messages API (MP-3), then on the Agent SDK, and by weighing runtimes in ADRs (landscape G5, MLO-12, MLO-14).

### Module M2.1 — The Agent Loop: Reflection, ReAct, Plan-Execute
**Effort:** 8h · builds `MP-3`
**Enabling objectives**
- `mLO-2.1a` **[Understand]** Explain the perceive→reason→act→observe loop and how it differs from a single LLM call or a fixed pipeline.
- `mLO-2.1b` **[Apply]** Implement **ReAct** (reason+act interleaved) and a **plan-then-execute** agent.
- `mLO-2.1c` **[Apply]** Add **reflection** (self-critique / evaluator feedback) and measure its effect.
- `mLO-2.1d` **[Analyze]** Identify when an agent loop is the wrong tool (a deterministic workflow would be cheaper/safer).

**Curricular content** (→ objective)
- Anatomy of the loop; `stop_reason`-driven control; termination conditions; the danger of unbounded loops (→ 2.1a/2.1d) · ReAct vs plan-execute vs reflexion; trade-offs (→ 2.1b) · Reflection patterns: self-critique, external-tool feedback, evaluator-optimizer (→ 2.1c) · "Agent vs workflow" decision: probabilistic autonomy only where rules can't reach (OpenAI's framing) (→ 2.1d).

**Industry example** — `IE-LOOP-ClaudeCode` & `IE-PLAN-Devin`: Claude Code's tool-use loop (read→edit→run→observe) and Cognition's **Devin** (explicit planning over long-horizon software tasks) contrast a tight reactive loop with a plan-first long-horizon agent.

**Formative** — `FA-2.1` trace-reading: given an agent transcript stuck in a loop, identify the missing termination/observation step. → 2.1a/2.1d
**Homework** — `HW-2.1` Implement reflection on `MP-1`'s task; report quality delta with/without reflection on a 20-item set. → 2.1c
**Mini-project** — `MP-3` **ReAct loop on the Messages API — no SDK-managed loop.** Direct Claude Code to build the loop from your spec (model call → parse action → execute → feed observation → repeat, with a turn cap) and read every line. Then rebuild it with the Agent SDK and write 5 sentences on what the SDK hid. → 2.1b / MLO-2 / MLO-12
**Scenario items** — `SI-2.1` (loop-failure diagnosis from a transcript; agent-versus-workflow selection).
**Stretch** — implement Tree-of-Thoughts or LATS-style search; compare cost vs quality.

### Module M2.2 — Memory & State
**Effort:** 8h · builds `MP-4`
**Enabling objectives**
- `mLO-2.2a` **[Understand]** Distinguish short-term (context) from long-term memory, and **episodic / semantic / procedural** memory types.
- `mLO-2.2b` **[Apply]** Implement long-term memory with a vector/store backend and a write/read/forget policy.
- `mLO-2.2c` **[Create]** Add memory to the reference agent so it personalizes and improves across sessions.
- `mLO-2.2d` **[Analyze]** Reason about context-budget management (compaction, context editing, the memory tool, summarization, retrieval-into-context) and choose a **context lifecycle** for a stated session length.

**Curricular content** (→ objective)
- Memory taxonomy; the "LLM-as-OS / context budget" framing (→ 2.2a/2.2d) · Long-term memory stores; what to remember, when to forget (→ 2.2b) · Context compaction & summarization; progressive disclosure (Anthropic Skills pattern); context editing (beta), the client-side memory tool (`/memories`), server-side compaction, Claude Code `CLAUDE.md` plus auto memory and `/compact`; prompt-cache-friendly ordering (stable content before dynamic) (→ 2.2d) · Memory write policies and their failure modes (memory poisoning → foreshadows M3.4) (→ 2.2b).

**Industry example** — `IE-MEM-ChatGPTMemory`: ChatGPT's cross-session memory — the UX and risk of an agent that "remembers you" (helpful personalization vs stale/incorrect recall).

**Formative** — `FA-2.2` classify 8 "things to remember" into episodic/semantic/procedural and pick a store for each. → 2.2a
**Homework** — `HW-2.2` Add long-term memory to `MP-3`; demonstrate session-2 using a fact learned in session-1; add a "forget" command. → 2.2b/2.2c
**Scenario items** — `SI-2.2` (context lifecycle and cache-breakpoint selection for a stated call pattern).
**Mini-project** — `MP-4` **Memory-augmented agent:** the reference agent gains a memory layer with explicit read/write/forget and a context-budget cap; include a test proving it doesn't leak unbounded context. → 2.2c/2.2d

### Module M2.3 — Workflow Patterns (the five patterns)
**Effort:** 8h
**Enabling objectives**
- `mLO-2.3a` **[Understand]** Describe the five workflow patterns (**prompt chaining, routing, parallelization, evaluator-optimizer, orchestrator-workers**) and how they differ from the augmented-LLM building block, an autonomous agent, and a **Skills-based** (progressive-disclosure) architecture.
- `mLO-2.3b` **[Apply]** Implement each pattern by directing Claude Code against provided acceptance tests.
- `mLO-2.3c` **[Evaluate]** Select the right pattern (or a deterministic workflow) for a given task on cost/latency/reliability grounds.

**Curricular content** (→ objective)
- Each pattern with a worked example (Udacity/Anthropic "Building Effective Agents" taxonomy) (→ 2.3a/2.3b) · Composing patterns; when chaining beats a single agent; parallel fan-out/fan-in (→ 2.3b) · Pattern-selection decision table (→ 2.3c).

**Industry example** — `IE-WORKFLOW-Routing`: a customer-support triage router (billing vs technical vs refund) — routing as the highest-ROI, lowest-risk agentic pattern in production.

**Formative** — `FA-2.3` match 7 task descriptions to the cheapest sufficient pattern (the lesson table), plus five auto-graded items in `assessments/quiz_bank.json`. → 2.3c
**Homework** — `HW-2.3` Implement evaluator-optimizer for a drafting task; show the optimizer improves the eval score across 2 rounds. → 2.3b
**Scenario items** — `SI-2.3` (architectural pattern selection under reuse, governance and risk constraints; task delegation between Claude and humans).
**Stretch** — build a router that *learns* its routes from labeled traffic; measure routing accuracy.

### Module M2.4 — Multi-Agent Systems & Topologies
**Effort:** 9h
**Enabling objectives**
- `mLO-2.4a` **[Understand]** Compare topologies: single-agent-with-tools, **manager/orchestrator-workers**, and **decentralized/handoff** (OpenAI taxonomy) + the metacognition lens (Microsoft).
- `mLO-2.4b` **[Apply]** Implement a manager pattern (agents-as-tools) and a handoff pattern; manage shared state.
- `mLO-2.4c` **[Evaluate]** Decide when multi-agent is justified vs a single agent (added cost/latency/failure surface).
- `mLO-2.4d` **[Analyze]** Trace error propagation and trust across an agent tree.

**Curricular content** (→ objective)
- Topologies & when each fits; "don't add an agent you can't justify" (→ 2.4a/2.4c) · Manager vs decentralized handoffs; shared vs isolated context (→ 2.4b) · Multi-agent failure modes: cascading errors, infinite handoff loops, trust chains (→ 2.4d, → M3.3/M3.4) · Role/goal/contract design per agent (→ 2.4b) · Token economics, from Anthropic's multi-agent research post: agents use about 4x the tokens of chat and multi-agent about 15x, so multi-agent needs tasks of high enough value (→ 2.4c) · Claude Code subagents (own context, tool allowlist, model) vs Agent SDK subagents vs agent teams (→ 2.4b).

**Industry example** — `IE-MULTI-Sierra` & `IE-MULTI-DeepResearch`: Sierra's customer-experience agents (specialized, supervised) and "deep research" multi-agent report-writers (planner + parallel researchers + synthesizer) as the two dominant production multi-agent shapes.

**Formative** — `FA-2.4` given a spec, argue single-agent vs multi-agent with a cost/latency/risk table. → 2.4c
**Homework** — `HW-2.4` Build a 3-agent manager system (planner + 2 workers) for a research-and-summarize task as Claude Code subagents (or Agent SDK subagents); add `maxTurns` and a budget cap. → 2.4b
**Scenario items** — `SI-2.4` (evaluating an orchestrator/subagent decomposition for failure points and observability).
**Summative (partial)** — contributes to `SA-M2` (the multi-agent ADR).

### Module M2.5 — Interoperability: MCP, A2A, Orchestration Contracts & HITL
**Effort:** 9h · builds `MP-5`
**Enabling objectives**
- `mLO-2.5a` **[Understand]** Explain **MCP** (tool/resource/prompt server-client standard) and **A2A** (agent-to-agent) and what problem each solves.
- `mLO-2.5b` **[Create]** Build an **MCP server** (tools + resources) and consume it from an agent client.
- `mLO-2.5c` **[Apply]** Write an **orchestration contract** per sub-agent (input/output schema, failure modes, HITL triggers, latency/cost SLA, audit logging).
- `mLO-2.5d` **[Apply]** Implement **human-in-the-loop** approval for high-risk actions.

**Curricular content** (→ objective)
- MCP architecture (hosts/clients/servers; tools/resources/prompts; transports) — an open standard (governance and spec version to be re-verified, research §6); Claude Code scopes (project `.mcp.json`, `${VAR}` expansion) and HTTP transport, with SSE deprecated (→ 2.5a/2.5b) · A2A for cross-agent discovery & comms (→ 2.5a) · **Connection-mechanism selection:** MCP vs direct API/CLI vs agent-to-agent handoff by latency, security and statefulness; progressive discovery vs loading everything into context (→ 2.5a) · The orchestration contract as a spec that is *simultaneously* an implementation spec, a test spec, and an audit artifact (→ 2.5c) · HITL: approval gates, confidence thresholds, the "ask the human" tool (→ 2.5d).

**Industry example** — `IE-MCP-Ecosystem`: the 10k+ public MCP servers as a real interoperability ecosystem; an agent that plugs into GitHub/Slack/DB MCP servers without bespoke integrations.

**Formative** — `FA-2.5` review an orchestration contract and flag the two missing fields (e.g., no failure mode, no HITL trigger). → 2.5c
**Homework** — `HW-2.5` Write orchestration contracts for the 3 agents in `HW-2.4`. → 2.5c
**Scenario items** — `SI-2.5` (connection-mechanism selection; placing human-in-the-loop checkpoints by reversibility and stakes).
**Mini-project** — `MP-5` **MCP server + client:** build an MCP server exposing 2 tools + 1 resource over the COC knowledge base; consume it from your agent; add a HITL approval on any write tool. → 2.5b/2.5d
**Summative (milestone)** — `SA-M2` **Multi-agent architecture ADR + the PP-2 build.** ADR justifies topology, runtime, memory, and protocol choices vs alternatives (MLO-4, MLO-12), **plus** passing PP-2.

### Module M2.6 — Claude Code Extension Surface: Skills, Subagents, Hooks, Plugins & CI
**Effort:** 6h · feeds `PP-2` · **MLO-13**
**Enabling objectives**
- `mLO-2.6a` **[Apply]** Write a **skill** (`SKILL.md` with frontmatter, `allowed-tools`, `context: fork`) and a **subagent** definition, and place each at the right scope (user, project, plugin).
- `mLO-2.6b` **[Apply]** Use **hooks** as deterministic controls (`PreToolUse`, `PostToolUse`, `Stop`; exit 2 blocks; `permissionDecision`) and explain why a hook cannot override a deny rule.
- `mLO-2.6c` **[Apply]** Run Claude Code **headless** in CI (`-p`, `--output-format json`, `--json-schema`, `--allowedTools`, `--max-budget-usd`, `--bare`) with GitHub Actions.
- `mLO-2.6d` **[Evaluate]** Decide what belongs in `CLAUDE.md` vs a skill vs a subagent vs a hook vs MCP vs a plugin, and which controls are enforced centrally (managed settings) vs left to teams.

**Curricular content** (→ objective)
- Skills: progressive disclosure, invocation by `/name` or description match, dynamic context (→ 2.6a) · Subagents: own context window, tool allowlist, model, `isolation: worktree` (→ 2.6a) · Hooks: events, handler types, `onFailure: "block"`, `allowManagedHooksOnly` (→ 2.6b) · Headless and CI: output formats, JSON schema output, budget caps, the `-p` caveat that no trust or `.mcp.json` approval prompt appears (→ 2.6c) · Plugins and marketplaces, managed settings, what runs unattended (→ 2.6d) · Choosing the extension point (→ 2.6d).

**Industry example** — `IE-CI-ClaudeCodeAction`: automated pull-request review and issue triage with the Claude Code GitHub Action, with turn limits, timeouts and concurrency caps as the cost controls. *(Sourced in research §1; example narrative to be written in the lesson pass.)*

**Formative** — `FA-2.6` given a team workflow, place each requirement in `CLAUDE.md`, a skill, a subagent, a hook or MCP, and justify. → 2.6d
**Homework** — `HW-2.6` Package one COC workflow as a plugin (a skill, a subagent and a `PreToolUse` hook that blocks a destructive command), then run it headless in CI with a spend cap. → 2.6a/2.6b/2.6c
**Scenario items** — `SI-2.6` (packaging and distributing a workflow across an organization; configuring permission modes, hooks and headless operation within stated guardrails).
**Summative (partial)** — contributes to `SA-M2`.

---

## §7 — 🚀 Production Project 2 (`PP-2`): The Multi-Agent Customer Operations Copilot
*Milestone-2 gate. COC evolves from "answers questions" to "gets work done."*

**Brief.** Extend PP-1 into a **multi-agent system** that resolves customer operations end-to-end: classify intent → retrieve policy (PP-1 as a tool) → take actions via tools (look up order, issue refund *with HITL approval*, update ticket) → escalate when uncertain. Wire at least one capability through an **MCP server**, give the system **memory**, and govern every write with an **orchestration contract**.

**Required capabilities → objectives**
| Requirement | Maps to |
|---|---|
| Topology chosen + justified (manager or decentralized) | mLO-2.4a/c, MLO-12 |
| ≥3 specialized agents/roles with orchestration contracts | mLO-2.5c, MLO-4 |
| Tools for read + **write-with-HITL** (refund/cancel requires human approval) | mLO-2.5d, mLO-1.2b |
| PP-1 RAG exposed as a tool **via an MCP server** | mLO-2.5b |
| Long-term memory (customer history) with read/write/forget | mLO-2.2c |
| The five workflow patterns used where appropriate (≥ routing + orchestrator-workers) | mLO-2.3b |
| Turn/cost caps + basic tracing (stdout spans ok; full obs in M3) | mLO-2.1d (seed MLO-6) |
| ADR weighing Claude Code subagents, the Agent SDK and Managed Agents as the runtime for ≥1 sub-capability | MLO-12, MLO-14 |
| Containerized deploy as a headless service on the Anthropic SDK or the Agent SDK, with turn and spend caps | MLO-14, mLO-3.7a |
| Provided acceptance-test pack passes; spec, `CLAUDE.md` and review log submitted | MLO-13 |

**Stretch 🔵** — add A2A so a sub-agent can be hosted as a separate service; add an evaluator-optimizer loop that improves draft replies before sending.
**Catch-up 🟡** — provided contracts template + a reference manager-pattern skeleton.

**Rubric (pass = ≥70%, gate to Milestone 3).** The eight rows are scored 0–5 with equal weight, so pass is 28 of 40.

| Dimension | 0–2 | 3 | 4–5 |
|---|---|---|---|
| Orchestration design | ad-hoc; unclear roles | roles + contracts exist | contracts complete (schemas, failure modes, HITL, SLA, audit) |
| Topology justification | none | stated | **ADR weighs ≥2 alternatives** on cost/latency/risk |
| HITL & safe writes | writes unguarded | approval on writes | approval + confidence thresholds + audit trail |
| Interoperability | bespoke glue | MCP used once | MCP server + client clean; tools reusable |
| Memory | none/leaky | persists | typed memory + forget + context-budget cap |
| Comparative judgment | one runtime, no alternatives weighed | alternatives named | reasoned runtime/topology trade-off write-up (MLO-12, MLO-14) |
| Deployment | runs only locally | containerized | containerized, headless, caps enforced |
| Direction & review (Claude Code) | generated output accepted unread | spec + tests; diff skimmed | spec, plan-mode review, logged findings, accountable owner named |

> **Industry framing:** PP-2 is the shape of **Sierra**, **Decagon**, and Intercom's action-taking agents — systems that don't just answer but *act*, with human approval on consequential moves.

---

## §8 — MILESTONE 3 · Production Engineering 🟢
*~66h · Terminal objectives: **MLO-5 … MLO-10** (+ MLO-8, MLO-12). Gate + finale: **PP-3**.*

> **This milestone is the differentiator.** The six-provider research (landscape §4) shows every competitor under-teaches exactly these seven topics. They are taught here as **first-class modules**, each immediately exercised against the evolving COC system from PP-2.

### Module M3.1 — Evaluation & Test-Driven Development for Agents
**Effort:** 10h · upgrades `MP-1`→`MP-6` · **MLO-5**
**Enabling objectives**
- `mLO-3.1a` **[Understand]** Distinguish offline vs online eval, and component vs trajectory vs end-to-end (task-success) eval.
- `mLO-3.1b` **[Create]** Design **LLM-as-judge** graders with explicit rubrics; calibrate against human labels; know their failure modes (position, verbosity and self-preference bias, and judge drift).
- `mLO-3.1c` **[Apply]** Build a regression eval suite and run it in **CI**; practice **TDD for agents** (write the eval/test before the change).
- `mLO-3.1d` **[Evaluate]** Design an **experiment comparing two prompt or model configurations** within a sample and cost budget (trials per case needed to separate the configuration effect from run-to-run variance), diagnose **evaluation coverage gaps** after a production failure, and read agent benchmarks' limits.

**Curricular content** (→ objective)
- Eval taxonomy; tool-selection accuracy, handoff correctness, task completion, trajectory quality (→ 3.1a) · Grader design: exact-match, semantic, **LLM-judge with rubric**, pairwise; calibration & bias mitigation (→ 3.1b) · Golden sets, regression suites, eval-in-CI; **the trace→dataset loop** (Anthropic, *Demystifying evals for AI agents*) (→ 3.1c) · Experimental design for configuration comparison; coverage gaps across accuracy, groundedness, latency, cost, safety and security; end-state vs turn-by-turn evaluation for multi-agent systems; deriving an eval from a business process; benchmarks and what they do/don't tell you (→ 3.1d) · TDD-for-agents: red (failing eval) → green (prompt/architecture change) → refactor (→ 3.1c).

**Industry example** — `IE-EVAL-MultiAgentResearch`: Anthropic's multi-agent research system (June 2025), evaluated on end state rather than turn by turn, as the reference for evaluating non-deterministic multi-step agents.

**Formative** — `FA-3.1` critique a naive LLM-judge prompt; identify its position/verbosity bias and fix it. → 3.1b
**Homework** — `HW-3.1` Write a failing eval for a known COC weakness, fix the agent, show the eval go green (TDD). → 3.1c
**Scenario items** — `SI-3.1` (coverage gaps, judge bias correction, experimental design, deriving evaluations from business processes).
**Mini-project** — `MP-6` **LLM-as-judge rig:** a reusable grader that scores agent transcripts against a rubric, calibrated against ≥20 human labels, with a reported agreement rate. Powers PP-3's eval harness. → 3.1b / MLO-5
**Stretch** — run your agent on a GAIA subset; report score + 3 failure categories.

### Module M3.2 — Observability & Monitoring
**Effort:** 8h · **MLO-6**
**Enabling objectives**
- `mLO-3.2a` **[Understand]** Explain distributed tracing for agents: traces, spans, the **OpenTelemetry GenAI** semantic conventions.
- `mLO-3.2b` **[Apply]** Instrument the agent so every LLM call, tool call, and handoff is a span with token/cost/latency attributes.
- `mLO-3.2c` **[Analyze]** Build dashboards/alerts for cost, latency, error rate, and quality drift; debug a production incident from traces.

**Curricular content** (→ objective)
- Tracing model & OTel GenAI conventions; OpenTelemetry export from Claude Code and the Agent SDK (`CLAUDE_CODE_ENABLE_TELEMETRY=1`, `OTEL_*_EXPORTER`; traces are beta) into any backend (Langfuse, Arize Phoenix, an OTel collector); client-side cost figures are estimates, not billing (→ 3.2a/3.2b) · What to measure: token & dollar cost per request, p50/p95 latency, tool error rate, escalation rate, eval-score-over-time (drift) (→ 3.2c) · Reading traces to localize failures (which span failed, why), isolating root cause among prompt, retrieval, hallucination, tool/subagent and model-mismatch failures, and finding the instrumentation gap that let a failure go undetected (→ 3.2c).

**Industry example** — `IE-OBS-Phoenix`: tracing a multi-agent run in Phoenix/Langfuse to find the sub-agent burning 80% of tokens — observability as the difference between "it's slow/expensive" and "*this span* is slow/expensive."

**Formative** — `FA-3.2` from a provided trace, identify the most expensive span and the failing tool call. → 3.2c
**Homework** — `HW-3.2` Instrument PP-2 with OTel spans; produce a cost-per-request and p95-latency chart over 50 runs. → 3.2b/3.2c
**Scenario items** — `SI-3.2` (instrumentation and monitoring gaps; root-cause isolation from logs and traces).

### Module M3.3 — Reliability & Failure Recovery
**Effort:** 8h · **MLO-7**
**Enabling objectives**
- `mLO-3.3a` **[Analyze]** Enumerate an agent **failure-mode taxonomy** (stuck/oscillating loops, tool failure/timeout, hallucinated tool args, cascading multi-agent errors, partial failure, non-determinism).
- `mLO-3.3b` **[Apply]** Implement recovery: retries w/ backoff, fallback models/tools, **circuit breakers**, timeouts, turn/cost caps, idempotent writes.
- `mLO-3.3c` **[Create]** Add **checkpointing / durable execution** so a long-running agent survives a crash and resumes; add human-escalation paths.
- `mLO-3.3d` **[Evaluate]** Run **chaos drills** (inject tool failures, latency, bad outputs) and verify graceful degradation.

**Curricular content** (→ objective)
- Failure taxonomy & detection signals (→ 3.3a) · Recovery patterns (rate-limit handling, retry with backoff, fallback routing); idempotency & exactly-once for writes; saga/compensation for multi-step actions (→ 3.3b) · Durable execution and checkpointing: Agent SDK sessions (continue, resume, fork), Claude Code `--resume`, Managed Agents sessions, or a workflow engine; resumable agents (→ 3.3c) · Chaos/fault injection for agents; the escalation contract (→ 3.3d).

**Industry example** — `IE-RECOVER-DurableAgents`: long-horizon coding/ops agents that checkpoint and resume across hours — why durable execution matters once tasks exceed a single request.

**Formative** — `FA-3.3` map 6 observed incidents to the failure taxonomy and prescribe a recovery mechanism for each. → 3.3a/3.3b
**Homework** — `HW-3.3` Add circuit breaker + retry-with-backoff + a turn cap to PP-2; prove with a chaos test that a flaky tool no longer takes down a request. → 3.3b/3.3d
**Scenario items** — `SI-3.3` (choosing the reliability control for an error trace without duplicate side effects).

### Module M3.4 — Security & Guardrails (OWASP LLM Top 10)
**Effort:** 9h · **MLO-8 (security)**
**Enabling objectives**
- `mLO-3.4a` **[Understand]** Map the **OWASP Top 10 for LLM Applications (2025)** and agent-specific threats to the COC system.
- `mLO-3.4b` **[Analyze]** Exploit and then defend **direct and indirect/2nd-order prompt injection** (malicious content arriving via retrieved docs or tool outputs).
- `mLO-3.4c` **[Apply]** Implement layered guardrails: input/output filters, tool-permission scoping, sandboxing, output gating, the confused-deputy defense, allow-listing.
- `mLO-3.4d` **[Evaluate]** Red-team the agent and document residual risk.

**Curricular content** (→ objective)
- OWASP LLM Top 10 + MITRE ATLAS; the agentic attack surface (tools, memory, retrieved content, multi-agent trust) (→ 3.4a) · Indirect prompt injection: the defining agent vulnerability — untrusted content becomes instructions (→ 3.4b) · Defenses: least-privilege tools, human approval on dangerous actions, output gating, content provenance, dual-LLM / quarantine patterns, sandboxed execution (→ 3.4c) · Claude Code controls: permission rules (deny → ask → allow), OS-level sandboxing, hooks as deterministic guardrails, and the fact that `-p` runs skip trust prompts; untrusted content belongs only in `tool_result` blocks under a stated untrusted-content policy (→ 3.4c) · Supply chain: MCP servers, third-party skills and plugins run with your privileges, so read bundled scripts before deploying; risk ranking includes token and quota exhaustion (→ 3.4a/3.4d) · Red-teaming methodology; coverage-based (not count-based) adversarial testing (→ 3.4d).

**Industry example** — `IE-SEC-IndirectInjection`: documented indirect-injection classes (data-exfiltration via a poisoned web page or email an agent reads) — why "the agent read something malicious" is the new SQL injection.

**Formative** — `FA-3.4` given an architecture, identify the indirect-injection path and the missing privilege boundary. → 3.4a/3.4b
**Homework** — `HW-3.4` Plant a prompt-injection payload in PP-1's corpus; show the exploit; implement a defense (output gating + tool-scope); show it blocked. → 3.4b/3.4c
**Scenario items** — `SI-3.4` (guardrail placement; injection surface and controls; least-privilege and authorization posture; risk ranking).
**Stretch** — build an automated red-team eval that runs an injection battery in CI.

### Module M3.5 — Governance & Responsible AI (public standards)
**Effort:** 7h · **MLO-8 (governance)**
**Enabling objectives**
- `mLO-3.5a` **[Understand]** Summarize **NIST AI RMF** (Govern/Map/Measure/Manage), **ISO/IEC 42001**, and **EU AI Act** risk tiers/obligations.
- `mLO-3.5b` **[Apply]** Produce governance artifacts: a risk register, a delegation/authority table (which actions need which approval), an audit-log spec, a data-tier/access policy.
- `mLO-3.5c` **[Evaluate]** Assess the COC system against the standards and write a gap remediation plan.

**Curricular content** (→ objective)
- The standards landscape and how they relate (RMF = what controls achieve; ISO 42001 = management system; EU AI Act = legal consequence) (→ 3.5a) · Turning principles into artifacts: authority scoping, audit specs, access governance, model/prompt change-control (→ 3.5b) · Responsible-AI woven at each tier (model, agent, workflow, deployment — Microsoft pattern) (→ 3.5b/3.5c) · Auditability & provenance; approval workflows (→ 3.5b) · Architectural controls for compliance obligations: data residency (`inference_geo`, workspace geo, regional cloud endpoints), retention and zero data retention (Managed Agents is not ZDR-eligible), PII detection and redaction, audit logging (the Compliance API is unavailable on Bedrock and Foundry), tenant isolation (→ 3.5b) · Bias-source identification: data bias vs prompt-framing bias vs evaluation-design bias (→ 3.5c).

**Industry example** — `IE-GOV-EUAIAct`: classifying COC actions under EU AI Act risk tiers and the obligations that attach (transparency, human oversight, logging) — governance as a design input, not paperwork.

**Formative** — `FA-3.5` classify 6 agent actions by required approval level and justify against the risk. → 3.5b
**Homework** — `HW-3.5` Write a 1-page delegation-authority table + audit-log spec for PP-2's write actions. → 3.5b
**Scenario items** — `SI-3.5` (mapping a compliance obligation to architectural controls; human-in-the-loop checkpoint placement; bias source).
**Summative (partial)** — feeds `SA-M3` governance artifact set.

### Module M3.6 — Synthetic Data Generation
**Effort:** 7h · **MLO-9**
**Enabling objectives**
- `mLO-3.6a` **[Understand]** Explain why synthetic data matters for agents: eval sets, **edge-case stress tests**, privacy-safe demos, cold-start.
- `mLO-3.6b` **[Create]** Generate realistic synthetic users, queries, documents, and **adversarial edge cases** with an LLM; control diversity and difficulty.
- `mLO-3.6c` **[Evaluate]** Validate synthetic-data quality (coverage, realism, label correctness) and avoid distribution leakage/contamination.

**Curricular content** (→ objective)
- Use cases: golden eval sets, regression corpora, red-team batteries, demo data without real PII (→ 3.6a) · Generation techniques: persona-driven, schema-constrained, difficulty-laddered, adversarial; self-instruct/evolve patterns (→ 3.6b) · Quality control: diversity metrics, human spot-check, dedup vs real data, contamination checks (→ 3.6c) · Synthetic data as the engine of the **robust demo** in PP-3 and of evals derived from business processes; bulk generation through Message Batches (→ 3.6a).

**Industry example** — `IE-SYNTH-EvalSets`: teams generating thousands of synthetic support tickets to stress-test a support agent before launch — covering the long tail real logs miss.

**Formative** — `FA-3.6` critique a synthetic dataset for low diversity/realism; prescribe fixes. → 3.6c
**Homework** — `HW-3.6` Generate 100 synthetic COC customer scenarios (incl. 20 adversarial); report a diversity/coverage analysis. → 3.6b/3.6c
**Scenario items** — `SI-3.6` (deriving evaluations from a business process; dataset bias evidence).

### Module M3.7 — Cost & Performance Optimization
**Effort:** 7h · **MLO-10**
**Enabling objectives**
- `mLO-3.7a` **[Understand]** Model agent cost (tokens × calls × model tier) and latency budget.
- `mLO-3.7b` **[Apply]** Apply **prompt caching, batching, semantic caching, model routing/cascades, reasoning-effort settings, and context trimming** against SLOs.
- `mLO-3.7c` **[Evaluate]** Make cost/latency/quality trade-offs explicitly and measure the delta.

**Curricular content** (→ objective)
- Cost & latency modeling; where the money goes in a multi-agent run (→ 3.7a) · Prompt caching (`cache_control`; 5-minute and 1-hour TTLs; cache writes cost 1.25x or 2x base input and reads 0.1x on most models; stable content before dynamic), Message Batches (50% discount; not available on Bedrock or Foundry), semantic cache for repeated queries, model-tier routing (Haiku, Sonnet, Opus, Fable) with escalation, `effort` levels, context compaction; Claude Code spend controls (`/usage`, `--max-budget-usd`, Sonnet by default, Haiku subagents); reading cost and latency telemetry, including cache-hit rates, to find where spend concentrates (→ 3.7b/3.7c) · The quality/cost/latency triangle; SLO-driven optimization (→ 3.7c).

**Industry example** — `IE-COST-Caching`: prompt caching + a small-model-first cascade cutting a support agent's per-resolution cost by an order of magnitude while holding quality — the economics that decide whether an agent ships.

**Formative** — `FA-3.7` given a cost trace, choose the optimization with the best ROI (cache vs route vs trim). → 3.7c
**Homework** — `HW-3.7` Add a semantic cache + small-model router to PP-2; report cost/latency/quality before-after on a fixed eval set. The graded part is the cost model and the offline cache simulation; the live cache-hit-rate arm (`cache_read_input_tokens`) is optional for a learner without a key (D39). → 3.7b/3.7c
**Scenario items** — `SI-3.7` (model tier selection; context composition and cache breakpoints; relieving the binding constraint; value-based decisions under a cost or SLA ceiling).
**Summative (partial)** — feeds `SA-M3`, which is completed in M3.9.

### Module M3.8 — Deployment Surfaces, Agent Runtimes & Model Lifecycle
**Effort:** 6h · feeds `PP-1`, `PP-2`, `PP-3` · **MLO-14**
**Enabling objectives**
- `mLO-3.8a` **[Evaluate]** Select a **deployment surface** (Anthropic API, Amazon Bedrock, Claude Platform on AWS, Claude Models on Google Cloud, Microsoft Foundry) under data-residency, compliance, model-availability and operational-ownership constraints, and state the trade-off accepted.
- `mLO-3.8b` **[Evaluate]** Select an **agent runtime** (Messages API loop, self-hosted Agent SDK or headless Claude Code, Claude Managed Agents) and justify the trade-offs in latency, feature availability, hosting, session state, sandboxing and data custody.
- `mLO-3.8c` **[Apply]** Containerize the COC: Dockerfile and compose, non-root user, secrets from the environment, an isolation boundary appropriate to the risk (sandbox runtime, container, gVisor or a microVM), and turn and spend caps.
- `mLO-3.8d` **[Apply]** Run a small **Managed Agents** session (agent, environment, session, events) under a spend cap, noting its beta status and that it is not ZDR-eligible. (Seat-only track, D39: graded on the Lab 4 fake-client output and a statement that no live session was run; the maximum is one band lower than with a live session.)
- `mLO-3.8e` **[Evaluate]** Manage the **model lifecycle**: pin versions, read deprecation states, regression-test a candidate version, and choose among pin, re-tune prompts, re-baseline evals or defer.

**Curricular content** (→ objective)
- Surface differences: Bedrock lacks Message Batches, the Compliance API, Agent Skills and the MCP connector; Foundry lacks the Admin API, Managed Agents, Message Batches and the Compliance API; residency is controlled by `inference_geo` on the Claude API and by regional endpoints on cloud platforms (→ 3.8a) *(from research §4; verify against live docs at lesson time, because availability changes)* · Runtime comparison: you own the loop (Messages API), you operate the loop (Agent SDK), Anthropic runs the loop (Managed Agents) (→ 3.8b) · Hosting patterns and isolation levels from the Agent SDK secure-deployment guidance (→ 3.8c) · Managed Agents: beta header, $0.08 per running session-hour plus tokens, rate limits, no ZDR, self-hosted sandbox option (→ 3.8d) · Deprecation states (active, deprecated, retired), testing replacements before the retirement date, behavioral drift (→ 3.8e).

**Industry example** — `IE-RUNTIME-ManagedAgents`: Anthropic's *Scaling Managed Agents with stable interfaces* (April 2026; its on-page heading reads "Decoupling the brain from the hands"), which argues that harnesses encode assumptions that go stale as models improve. A case study in why runtime choice is a lifecycle decision.

**Formative** — `FA-3.8` given a residency requirement and a feature list, name the deciding constraint and the trade-off. → 3.8a/3.8b
**Homework** — `HW-3.8` Containerize PP-2, run it headless as a non-root user with a spend cap, and run one Managed Agents session on the smallest model tier for under $1; write a one-page surface-and-runtime ADR. On the seat-only track (D39) the session is graded on the Lab 4 fake-client output plus a statement that no live session was run, with `mLO-3.8d` capped one band lower; a learner with a Console credential may submit the live output for the full mark. → 3.8b/3.8c/3.8d
**Scenario items** — `SI-3.8` (deployment-surface and runtime selection; model version migration readiness).

### Module M3.9 — Stakeholder Communication, SLAs, ADRs & Operational Handoff
**Effort:** 4h · **MLO-15**
**Enabling objectives**
- `mLO-3.9a` **[Analyze]** Identify a commitment in discovery notes or a draft SLA that the proposed Claude architecture cannot meet, and specify the requirement clarification or architectural change that resolves it.
- `mLO-3.9b` **[Create]** Write ADRs that make the trade-off and its residual risk explicit, without overstating certainty about model behavior.
- `mLO-3.9c` **[Create]** Assemble an **operational handoff package** (assumptions, dependencies, runbook, eval and monitoring plan, escalation path, rollback, model-migration plan).
- `mLO-3.9d` **[Evaluate]** Place human accountability for AI-generated code and agent actions, and explain attack surface and risk to security, legal and executive stakeholders.

**Curricular content** (→ objective)
- Reading requirements and SLAs against what a probabilistic system can promise (→ 3.9a) · ADR anatomy and common failures (a missing stakeholder constraint, false certainty) (→ 3.9b) · Handoff packages and runbooks (→ 3.9c) · Accountability models for AI-assisted development and agent actions (→ 3.9d).

**Industry example** — none sourced from a real system. The lesson uses a synthetic discovery-notes case (see backlog).

**Formative** — `FA-3.9` given a draft SLA, find the unsupportable commitment and rewrite it. → 3.9a
**Homework** — `HW-3.9` Write the ADR and the handoff package for your PP-3 design. → 3.9b/3.9c
**Scenario items** — `SI-3.9` (unsupportable commitments; ADR revision; handoff completeness; accountability).
**Summative (milestone)** — `SA-M3` **Production-readiness review + governance artifact set + stakeholder handoff package + scenario-item pass + the PP-3 build.** A production-readiness checklist (eval, obs, reliability, security, governance, cost, deployment) signed off against evidence, the governance artifacts from M3.5, the M3.9 handoff package, ≥70% on the `SI-3.*` sets, **plus** passing PP-3.

---

## §9 — 🚀 Production Project 3 / Capstone (`PP-3`): The Autonomous Customer Operations Platform
*Course finale. Integrates every module. Terminal objective **MLO-11** (+ MLO-5–10, MLO-12). This is the project that maps 1:1 to the stated final-project requirements: **state-of-the-art architecture, performance monitoring, failure recovery, evaluation & observation, and synthetic data for a robust demo.***

**Brief.** Evolve COC into an **autonomous, observable, self-recovering platform** that handles customer-operations workflows end-to-end with minimal human intervention, escalating only when policy or confidence requires. It must be safe, evaluated, monitored, cost-bounded, and **demonstrable on fully synthetic data**.

### 9.1 Reference architecture (state-of-the-art)

```mermaid
graph TD
    U["Customer / Synthetic Load Generator"] --> GW["API Gateway<br/>(auth · rate limit · input guardrails)"]
    GW --> PL["🧠 Planner<br/>(decomposes goal → plan)"]
    PL --> EX["⚙️ Executor / Orchestrator<br/>(routes to workers · turn+cost caps)"]
    EX --> W1["Worker: Knowledge<br/>(RAG via MCP)"]
    EX --> W2["Worker: Orders/Actions<br/>(tools · write-with-HITL)"]
    EX --> W3["Worker: Comms/Drafting"]
    EX --> CR["🔎 Critic / Evaluator<br/>(self-check · online LLM-judge)"]
    CR -->|revise| EX
    EX --> HITL{"High-risk?<br/>HITL gate"}
    HITL -->|approve| ACT["Action Layer<br/>(idempotent · audited)"]
    HITL -->|escalate| HUMAN["Human Queue"]
    MEM[("Memory Store<br/>episodic/semantic/procedural")] <--> EX
    MCP[["MCP Tool Servers"]] <--> W1 & W2
    subgraph CROSS["Cross-cutting (every span)"]
        OBS["OTel Tracing · cost/latency/quality metrics · dashboards · alerts"]
        REL["Reliability: retries · circuit breakers · checkpointing · fallbacks"]
        SEC["Guardrails: injection defense · output gating · least-privilege"]
        GOV["Governance: audit log · authority table · provenance"]
    end
    PL & EX & W1 & W2 & W3 & CR & ACT -.instrumented by.-> CROSS
```

*Runtime note (v0.2):* the Executor, workers and critic run as one headless service in a container, built on the Anthropic SDK or the Agent SDK. Claude Code subagents and skills are development-time tooling and an alternative runtime that the ADR weighs. Tool servers are MCP. See M3.8 for the surface and runtime decision.

### 9.2 Required subsystems → objectives

| # | Subsystem | Must include | Maps to |
|---|---|---|---|
| 1 | **SOTA architecture** | planner–executor–critic loop + ≥3 specialized workers + MCP tool layer + memory + HITL gate; topology justified in an ADR | MLO-2,3,4,11,12 |
| 2 | **Performance monitoring** | OTel tracing on every LLM/tool/handoff span; live dashboard for cost/$/req, p50/p95 latency, error & escalation rate, eval-score drift; ≥2 alerts | MLO-6 |
| 3 | **Failure recovery** | failure-mode taxonomy doc; retries+backoff, circuit breakers, timeouts, fallback model/tool, **checkpointing/durable execution** (resumes after a kill), human escalation; **passes a chaos drill** | MLO-7 |
| 4 | **Evaluation & observation** | offline golden set (≥50, incl. synthetic edge cases) + **online LLM-as-judge** (your MP-6 rig) + **regression eval in CI** (gates deploy) + a task-success score on a held-out COC eval set (learners practise on the shipped practice set; the capstone gate uses a private set the instructor supplies, D31 B); trace-based debugging | MLO-5 |
| 5 | **Synthetic data for a robust demo** | a generator producing synthetic customers/orders/tickets + ≥20 adversarial edge cases; the **demo runs entirely on synthetic data** (no real PII); a load generator for stress | MLO-9 |
| 6 | **Security & governance** | OWASP-mapped defenses; **survives an indirect-injection battery**; governance artifact set (authority table, audit log, risk register, EU AI Act tiers) | MLO-8 |
| 7 | **Cost optimization** | caching + model routing against a stated cost/latency **SLO**; before/after measured | MLO-10 |
| 8 | **The robust demo** | a scripted, reproducible demo (see 9.3) | MLO-11 |
| 9 | **Architecture defense** | written ADR + a recorded 5–10 min defense of trade-offs (runtime, topology, model tier, deployment surface, cost, risk) | MLO-11,12 |
| 10 | **Deployment & runtime** | containerized; a headless service on the Anthropic SDK or the Agent SDK, as a non-root user, with default-deny egress where the platform allows; spend cap; surface-and-runtime ADR; model-pinning and migration note | MLO-14 |
| 11 | **Direction, review & handoff** | spec, `CLAUDE.md` and acceptance-test pack passing; review log with a named accountable owner; stakeholder handoff package | MLO-13, MLO-15 |

### 9.3 The "robust demo" script (what a great capstone shows)
The synthetic-data demo must walk through, live, on instrumentation:
1. **Happy path** — a customer request resolved autonomously end-to-end, with the trace shown.
2. **HITL path** — a refund above threshold pauses for human approval, then completes idempotently.
3. **Failure recovery** — a tool is forced to fail (chaos toggle); circuit breaker trips, fallback runs, request still succeeds; then kill the process mid-task and show it **resume from checkpoint**.
4. **Security** — an indirect-injection payload in a retrieved doc attempts data exfiltration; output gating + tool-scope block it; the attempt is logged.
5. **Observability** — the live dashboard shows cost/$ per request, p95 latency, escalation rate, and the eval-score trend.
6. **Evaluation** — run the regression suite; show the CI gate; show the online judge scoring a live transcript.
7. **Cost** — toggle caching/routing off→on; show the measured cost/latency delta against the SLO.
8. **Deployment** — show the container running headless under its spend cap, and the model-pinning note.

### 9.4 Rubric (pass = ≥75%; Distinction ≥90%)
| Dimension (weight) | 0–2 | 3 | 4–5 |
|---|---|---|---|
| **Architecture & orchestration** (15%) | single agent / ad-hoc | planner-executor + workers | + critic loop, MCP layer, memory, justified topology |
| **Evaluation & observation** (20%) | manual spot-checks | offline golden set | offline + online judge + **CI gate** + task-success score |
| **Performance monitoring** (15%) | logs only | basic spans | full OTel + dashboard + alerts + drift tracking |
| **Failure recovery** (10%) | crashes propagate | retries/timeouts | breakers + fallback + **checkpoint-resume** + chaos-passed |
| **Synthetic data & demo** (10%) | real/ad-hoc data | synthetic happy-path | synthetic + adversarial edge cases + reproducible robust demo |
| **Security & governance** (10%) | unguarded | some guardrails | injection-battery survived + governance artifacts |
| **Cost optimization** (5%) | unmeasured | one technique | caching + routing vs **stated SLO**, measured |
| **Deployment & runtime** (10%) | runs only locally | containerized | containerized, headless, caps enforced, surface/runtime ADR, pinning note |
| **Direction & review** (5%) | generated output accepted unread | spec + tests; diff skimmed | spec, plan-mode review, logged findings, named owner, handoff package |

**Stretch 🔵 (Distinction)** — multi-region/durable deploy; A2A-separated worker service; automated red-team + eval in CI on every PR; a learned router; an online experiment (A/B two prompts/models in production with eval-gated rollout).

> **Industry framing:** PP-3 is the architecture behind production autonomous agents at **Sierra, Decagon, Cognition (Devin), and enterprise Azure AI Foundry / OpenAI AgentKit deployments** — the union of capability (it acts), trust (it's evaluated, secured, governed), and operability (it's observed, recovers, and stays within budget). Completing PP-3 is evidence the learner can ship one.

---

## §10 — Assessment architecture

**Philosophy.** Assessment is *evidence of mastery*, designed before content (backward design). Three layers:
- **Formative (`FA-*`)** — frequent, low-stakes, fast feedback. Concept checks, "predict-the-output," trace-reading, schema critiques, lab checkpoints. They tell the learner *and the system* whether to advance or revisit. Not counted toward the gate.
- **Summative (`SA-*`, `PP-*`)** — proves a terminal objective. Milestone ADRs/reviews + the three production projects + the capstone defense. **These are the gates.**
- **Judgment (`SI-*`, `ADR-*`)** — original scenario-based items written as judgment tasks (select, diagnose, evaluate, rank under stated constraints) plus ADRs reviewed against a rubric. Items are never copied from third-party sources. Each module's set is listed under the module.

**Self-paced mechanics (recap §0.5).** With no cohort, grading uses **auto-graded checks**, **rubric self-assessment**, the learner-built **AI reviewer (MP-6)**, and **objective gates** (a held-out eval set, passing acceptance-test and eval suites, scenario items). Every rubric in this document doubles as a human-review rubric if a facilitator is present.

**Gating rule.** A milestone unlocks the next only when its `SA` rubric is met **and** its production project passes (`PP-1` ≥70%, `PP-2` ≥70%, `PP-3` ≥75%) and its scenario-item sets are passed at ≥70%. The course completes when PP-3 passes and the capstone defense is recorded. The seat-only track (D39) changes how PP-1's definition of done and the `HW-3.7` and `HW-3.8` evidence are met, not any pass mark or gate; the held-out COC gate (0.90) is unchanged.

---

## §11 — Traceability matrices (the backward-design audit)

### 11.1 Major LO → where taught → where assessed
| Major LO | Taught in | Practiced (HW/MP) | Proven by (summative/project) |
|---|---|---|---|
| MLO-1 Retrieval/RAG | M1.1–M1.4 | HW-1.1…1.4, MP-1 | **PP-1**, SA-M1 |
| MLO-2 Agent loops | M2.1 | HW-2.1, **MP-3** | SA-M2, PP-2 |
| MLO-3 Memory/state | M2.2 | HW-2.2, **MP-4** | PP-2 |
| MLO-4 Multi-agent orchestration | M2.3, M2.4, M2.5, M2.6 | HW-2.3…2.5 | **PP-2**, SA-M2 |
| MLO-5 Evaluation & TDD | M3.1 | HW-3.1, **MP-6** | **PP-3** (eval subsystem) |
| MLO-6 Observability | M3.2 | HW-3.2 | **PP-3** (monitoring) |
| MLO-7 Reliability/recovery | M3.3 | HW-3.3 | **PP-3** (recovery) |
| MLO-8 Security & governance | M3.4, M3.5 | HW-3.4, HW-3.5 | **PP-3** (security+gov), SA-M3 |
| MLO-9 Synthetic data | M3.6 | HW-3.6 | **PP-3** (demo data) |
| MLO-10 Cost/perf | M3.7 | HW-3.7 | **PP-3** (cost) |
| MLO-11 Integrative delivery | Capstone | — | **PP-3** + defense |
| MLO-12 Comparative judgment | M1.2, M2.1–2.5, M3.* | MP-2, MP-3, ADRs | every ADR; PP-2/PP-3 defense |
| MLO-13 Directing Claude Code | M0.2, M2.6 | HW-0.2, HW-2.6 | **PP-1**, **PP-2**, SA-M0 |
| MLO-14 Surfaces, runtimes, model lifecycle | M1.1 (1.1e), M3.8 | HW-3.8 | **PP-3** (deployment), SA-M3 |
| MLO-15 Stakeholder communication | M3.9 | HW-3.9 | SA-M3, **PP-3** defense |

### 11.2 Homework → enabling LO(s)
| HW | → mLO | HW | → mLO |
|---|---|---|---|
| HW-0.1 | 0.1a/0.1c | HW-2.3 | 2.3b |
| HW-0.2 | 0.2b/0.2d | HW-2.4 | 2.4b |
| HW-1.1 | 1.1b | HW-2.5 | 2.5c |
| HW-1.2 | 1.2b | HW-3.1 | 3.1c |
| HW-1.3 | 1.3b/1.3c | HW-3.2 | 3.2b/3.2c |
| HW-1.4 | 1.4a/1.4c | HW-3.3 | 3.3b/3.3d |
| HW-2.1 | 2.1c | HW-3.4 | 3.4b/3.4c |
| HW-2.2 | 2.2b/2.2c | HW-3.5 | 3.5b |
| HW-2.6 | 2.6a/2.6b/2.6c | HW-3.6 | 3.6b/3.6c |
| | | HW-3.7 | 3.7b/3.7c |
| | | HW-3.8 | 3.8b/3.8c/3.8d |
| | | HW-3.9 | 3.9b/3.9c |

### 11.3 Formative & summative → LO(s)
| Assessment | Type | → LO |
|---|---|---|
| FA-0.1…FA-3.9 | Formative | the enabling mLO named in each module |
| SI-0.2…SI-3.9 | Judgment layer | the skills mapped in §11.5 |
| SA-M0 | Summative gate | M0 prerequisites, MLO-13 (seed) |
| SA-M1 | Summative gate | MLO-1, MLO-12 |
| SA-M2 | Summative gate | MLO-4, MLO-12, MLO-13 |
| SA-M3 | Summative gate | MLO-5–10, MLO-14, MLO-15 |
| PP-1 / PP-2 / PP-3 | Project gates | MLO-1, 13 / MLO-2-4, 13 / MLO-5-11, 14, 15 |

### 11.4 Mini-project → milestone project (skill → integration)
`MP-1` prompt-eval → matures into `MP-6` judge → **PP-3 eval**. `MP-2` typed tools → **PP-1/PP-2 tools**. `MP-3` ReAct loop → **PP-2 agents**. `MP-4` memory → **PP-2 memory**. `MP-5` MCP → **PP-2 interop**. Every skill-builder feeds a production project — nothing is throwaway.

### 11.5 Skill mapping

The certification alignment is given to enrolled learners.

### 11.6 Domain mapping

The certification alignment is given to enrolled learners.

---

## §12 — Industry-example index (concept ↔ real system)

| ID | Real system | Illustrates | Module | Source status (checked 2026-12-09) |
|---|---|---|---|---|
| IE-MENTALMODEL-Klarna | Klarna assistant | probabilistic systems need guardrails+escalation | M0.1 | Klarna press release, 27 Feb 2024: "The AI assistant has had 2.3 million conversations, two-thirds of Klarna's customer service chats". Klarna's own one-month claim; later statements not checked |
| IE-CODEGEN-ClaudeCodeSDLC | AI-assisted team SDLC | review burden shifts to humans | M0.2 | Not checked in this pass; UNVERIFIED |
| IE-STRUCTURED-Stripe | Invoice extraction (illustrative, synthetic) | LLM as a typed function | M1.1 | No Stripe source found; id kept, no vendor claim. The lesson shows the pattern with synthetic invoices |
| IE-PROMPT-GitHubCopilot | GitHub Copilot | prompt/context → behavior | M1.1 | GitHub docs: "Copilot gives extra weight to instructions at the beginning and end of a prompt." Large behavioral deltas from small changes: not stated |
| IE-TOOLS-Cursor | Cursor | tool granularity & ergonomics | M1.2 | Cursor blog lists "File editing, codebase search, terminal execution" and says it tunes tools per model. That the set is small: not stated |
| IE-RAG-Perplexity / -Glean | Perplexity / Glean | open-web vs permissioned RAG | M1.3 | Perplexity Help Center: "Each answer includes numbered citations linking to the original sources". Glean docs (vendor claim): "If a user can't open a document in the source system, that document can't be used as context, returned as a search result, or surfaced as a citation." |
| IE-AGRAG-Harvey | Harvey (legal) | faithfulness as a hard requirement | M1.4 | Harvey calls itself "AI software for legal and professional services". The faithfulness and malpractice point is this course's reasoning, not a Harvey statement |
| IE-LOOP-ClaudeCode / IE-PLAN-Devin | Claude Code / Devin | reactive loop vs long-horizon planning | M2.1 | Cognition, 12 Mar 2024 (its own claim): Devin can "plan and execute complex engineering tasks requiring thousands of decisions." Claude Code loop: Anthropic docs, not re-checked here |
| IE-MEM-ChatGPTMemory | ChatGPT memory | personalization vs stale recall | M2.2 | OpenAI: "memory now references all your past conversations to deliver responses that feel more relevant and tailored to you". Stale or wrong recall is this course's inference, not on the page |
| IE-WORKFLOW-Routing | Support triage | routing = highest-ROI pattern | M2.3 | Not checked in this pass; UNVERIFIED |
| IE-MULTI-Sierra / -DeepResearch | Sierra / deep-research agents | supervised specialists vs planner-researchers | M2.4 | Sierra blog, 13 Aug 2026: supervisors are "Separate models that audit the conversation in real time, blocking, rewriting, or nudging the agent". Specialised sub-agents: not stated on the page read |
| IE-MCP-Ecosystem | MCP server ecosystem | interoperability at scale | M2.5 | Anthropic's 9 Dec 2025 post on donating MCP states the 10,000-server figure |
| IE-CI-ClaudeCodeAction | Claude Code GitHub Action | unattended runs under cost caps | M2.6 | Action tags `anthropics/claude-code-action@v1` and `actions/checkout@v6` appear on the Claude Code GitHub Actions page; no further case claimed |
| IE-EVAL-MultiAgentResearch | Anthropic multi-agent research system | end-state evaluation of non-deterministic agents | M3.1 | Anthropic engineering post, 13 Jun 2025: agents use "about 4× more tokens than chat interactions" and multi-agent systems "about 15×" |
| IE-OBS-Phoenix | Phoenix/Langfuse tracing | localizing cost/failure to a span | M3.2 | Tool capability documented (Langfuse nested observations with token usage; Phoenix traces of model calls and tool use). The subagent-burns-tokens incident is a constructed fixture |
| IE-RECOVER-DurableAgents | durable long-horizon agents | checkpoint/resume | M3.3 | Documented mechanisms, no named case: Managed Agents sessions "resume cleanly after pauses"; LangGraph checkpointers "persist a thread's graph state as checkpoints" |
| IE-SEC-IndirectInjection | indirect-injection classes (web page, email) | untrusted content as instructions | M3.4 | OWASP LLM01 scenarios 2 (summarised webpage) and 5 (email assistant, CVE-2024-5184). Calendar exfiltration: not stated, dropped |
| IE-GOV-EUAIAct | EU AI Act tiering | governance as design input | M3.5 | Constructed exercise, not a real-system case; tiers per the European Commission AI Act page (last update 27 Nov 2026) |
| IE-SYNTH-EvalSets | synthetic test tickets (unnamed pattern) | covering the long tail | M3.6 | No named team case claimed. Anthropic's eval guidance: "Don't forget to factor in edge cases!" |
| IE-COST-Caching | caching + model cascade | the economics that decide launch | M3.7 | Documented cache-read rates (0.1x base input, less on some models) and FrugalGPT's "as much as 98%" in its own benchmarks. No support-agent figure claimed |
| IE-RUNTIME-ManagedAgents | Anthropic Managed Agents | runtime choice as a lifecycle decision | M3.8 | Anthropic engineering post, 8 Apr 2026 |

---

## §13 — Tooling, environment & standards crosswalk

**Claude toolbelt (v0.2).** Build method and runtime: **Claude Code** (CLAUDE.md, plan mode, permissions, skills, subagents, hooks, plugins, MCP, headless/CI, worktrees) and the **Claude Agent SDK** (Python reference solutions; TypeScript available). Models: current Claude tiers (Haiku, Sonnet, Opus, Fable); the lesson pass pins the model IDs. APIs: Messages API, tool use, structured outputs, prompt caching, Message Batches, context editing, memory tool, compaction. Managed runtime: **Claude Managed Agents** (beta). Protocols: **MCP** (A2A taught conceptually). Retrieval: agentic search with tools by default; an embedding stack (FAISS/Chroma/pgvector + a re-ranker) as one option. Eval: a custom harness + RAGAS + an LLM-judge (MP-6). Observability: **OpenTelemetry** from Claude Code and the Agent SDK + Langfuse/Arize Phoenix. Serving: FastAPI + Docker. CI: GitHub Actions with `anthropics/claude-code-action`, or any runner (eval-as-gate). Other vendors' frameworks are discussed conceptually in the MLO-12 lessons only (DECISIONS D3).

**Standards crosswalk** (taught in M3.4/M3.5): NIST AI RMF · ISO/IEC 42001 + 23894 · EU AI Act · OWASP Top 10 for LLM Apps (2025) · MITRE ATLAS. These are governance references only; the Microsoft AI-103 crosswalk is removed (DECISIONS D8). Benchmarks (GAIA, SWE-bench Verified, τ-bench, AgentBench, WebArena) are optional stretch material in M3.1.

**Environment baseline.** Claude Code installed and authenticated; an Anthropic API key with billing for headless, SDK and Managed Agents work; Python 3.9 or later for the reference solutions (the Agent SDK itself needs 3.10 or later), with `uv` or plain `pip`; Docker; `.env` secrets (never hard-coded or baked into an image); a Makefile for `setup / test / eval / run`; a per-project spend cap and a cost ceiling per learner key (M3.7).

---

## §14 — Glossary (selected)
**Agentic RAG** — retrieval driven by an agent that decides whether/what to retrieve. **A2A** — Agent-to-Agent protocol for cross-agent comms/discovery. **Circuit breaker** — stops calling a failing dependency after a threshold. **Durable execution** — checkpointed runtime that resumes after a crash. **HITL** — human-in-the-loop approval. **Indirect prompt injection** — malicious instructions arriving via retrieved/tool content. **LLM-as-judge** — using an LLM to score outputs against a rubric. **MCP** — Model Context Protocol; standard tool/resource/prompt server-client interface. **Orchestration contract** — per-agent spec (I/O schema, failure modes, HITL triggers, SLA, audit). **Trajectory eval** — scoring the *path* an agent took, not just the final answer. **ADR** — Architecture Decision Record. **Agent SDK** — Anthropic's library that provides Claude Code's tools, agent loop and context management to your own program. **CLAUDE.md** — instructions Claude Code loads at session start, in a hierarchy from managed policy to local. **Hook** — a deterministic handler on a Claude Code lifecycle event, outside the model's discretion. **Managed Agents** — Anthropic-hosted agent runtime (beta): agent, environment, session, events. **Plan mode** — a Claude Code permission mode where Claude proposes before editing. **Scenario item** (`SI`) — an original scenario-based judgment question. **Skill** — a `SKILL.md` folder loaded on demand (progressive disclosure). **Subagent** — a Claude Code or Agent SDK agent with its own context window, tool allowlist and model.

---

## §15 — Notes for further development (backlog)
This is a **v0.2 draft** for review. Everything not verified against the real thing is tracked in SMOKE-TEST.md (instructor edition), the production smoke test; the course is not production-ready until it is signed off. Stage 1 of the refactor (this specification) is complete when the owner approves it. Next stages, each needing sign-off (DECISIONS D4):
- [ ] **Lessons:** rewrite the 18 existing lessons and author M2.6, M3.8 and M3.9, citing `_research/anthropic-claude-code-research.md`. Re-verify every research fact against the live docs at authoring time.
- [ ] **Projects:** convert `TODO(student)` gaps (12, 130 and 174 across PP-1/2/3) into specs, `CLAUDE.md` templates and acceptance-test packs; add Dockerfiles and a deploy criterion; rebuild the three solution branches.
- [ ] **Assessments:** author the `SI-*` scenario sets (about 39 skills, original items only), rebuild the quiz bank, add the review-log and ADR rubrics, and keep the MP-6 judge library.
- [ ] **Evals:** replace the GAIA-subset gate with the held-out COC eval set; keep GAIA as optional stretch.
- [ ] **Replace the provider-neutral `llm.py` seam in `course-defaults.md`.
- [ ] **Hosting:** decide the platform; use the front-end design skill for the site; keep the solution branches private.
- [ ] **Verification:** confirm the Professional and Foundations guides against the Partner Academy; confirm the MCP specification version and governance status; confirm the Managed Agents lab cost; check partner-only eligibility for learners.
- [ ] **Capstone:** produce the demo reference recording; localize effort estimates after a pilot.
- [ ] **Industry examples:** source `IE-CODEGEN-ClaudeCodeSDLC` (M0.2) and `IE-CI-ClaudeCodeAction` (M2.6) from official Anthropic pages or mark them UNVERIFIED; write a synthetic discovery-notes case for M3.9, which has no real-system example.
- [x] **Scenario-set coverage (done 2026-12-10: `SI-1.2` has 11 items including six on tool description and boundary diagnosis; `SI-1.4` has nine):** confirm `SI-1.4` has enough items to cover the skills mapped to them outside their module's main topic (§11.5).
- [x] **Repo files still describing v0.1 (done, DECISIONS D29):** rewrite `README.md` (module count, Python quickstart, `llm.py`/litellm seam, test counts), `course-defaults.md`, `effort-calibration.md` and `demo/capstone-demo-runbook.md`; retire or rebuild `assessments/` and `eval/` pieces tied to the old quiz bank and GAIA gate.
- [ ] **Research gaps to close at lesson or verification time** (from `_research/anthropic-claude-code-research.md`): prompt-caching minimum cacheable length and breakpoint limits; context-editing strategy names and parameters; the minimum notice period for model retirement; per-feature gaps on the Google-managed offering and Claude Platform on AWS; the Agent SDK subagents, hooks, MCP and permissions pages (read in full); the full Claude Code command list; a dedicated Anthropic eval tool page (none found); an official page on MCP supply-chain risk (none found).
- [x] **Spec text amended (owner approved 2026-12-09, DECISIONS D22; evidence from the lesson pass, checked against official pages on 2026-12-09):** `mLO-0.1c` and `HW-0.1` assume temperature control, but Sonnet 5.5 returns an error for `temperature`, `top_p` and `top_k` and Haiku 5.5 tells you to omit them; M1.1's "speaking for the model / prefill" is obsolete (prefill returns a 400 on Claude 4.6 and later); `mLO-1.1d` "forced tool use" holds on Haiku 5.5 only (Sonnet 5.5 and Opus 5.5 return a 400); the M3.8 industry example's post title is "Scaling Managed Agents with stable interfaces" in the page title and "Scaling Managed Agents: Decoupling the brain from the hands" in its heading. The lessons already follow the evidence.
- [x] **Embeddings decided (owner accepted the recommendation 2026-12-09, DECISIONS D24):** Anthropic offers no embedding model, so the offline toy embedder is the default and Voyage is an optional stretch, recorded as an exception to D11.
- [ ] **Stage 3 findings to harden (added after PP-3):** PP-1's `Dockerfile` uses the floating tag `python:3.11-slim-bookworm` where the brief asked for a pinned tag; PP-3's model IDs, prices, SDK version floor, GitHub Action versions, OWASP category names and EU AI Act dates are UNVERIFIED (copied from lesson snapshots); build and live-run cost figures in the three READMEs are estimates, not measurements; `course-defaults.md` (repo root) once described litellm, LangGraph, Pydantic and Python 3.11 and conflicted with D3, and was rewritten under D29; PP-2's and PP-3's references run on the Anthropic SDK, and the Agent SDK appears only in the ADRs and as a stretch (spec wording amended, DECISIONS D24 and D25).
- [ ] **Stage 3 findings to harden:** PP-1's refusal gate was redesigned after the independent review (D33): the old lexical rules over-refused fresh questions, and the new evidence-floor gate answers 90 to 100 percent of answerable questions but refuses only 10 to 17 percent of unanswerable ones itself, so the rest rely on the model's own refusal (the 75 percent refusal target is a strict expected-failure test); the mutation checks for BM25, the dense stage, number grounding and the gate now all fail tests; `CORPUS.md` describes the 25-question `HW-1.4` subset only loosely; requirements lower bounds (`anthropic>=0.40`) and the base image tag (`python:3.12.8-slim-bookworm`) are unchecked; `.claude/settings.json.template` permission-rule syntax is UNVERIFIED in every project; the Dockerfiles and compose files were checked by reading only (no docker build was run); no live API call was made.
- [ ] **Projects-stage inputs the lessons assume:** the provided 50-document corpus and golden set (`data/hw13_corpus`) do not exist (the repo has 8 synthetic docs); `HW-2.2` overlaps `MP-4`; M0.1 needs Claude Code before M0.2 teaches it (a setup box was added); new Claude Code sessions default to auto mode (v2.1.283+), which M0.2's permission teaching should reflect.
- [ ] **Unsourced industry examples (marked UNVERIFIED in the lessons):** Klarna, Stripe, Copilot, Cursor, Perplexity, Glean, Harvey, Devin, ChatGPT memory, Sierra, `IE-OBS-Phoenix`, `IE-RECOVER-DurableAgents`, `IE-SEC-IndirectInjection`, `IE-GOV-EUAIAct`, `IE-SYNTH-EvalSets`, `IE-COST-Caching`. Source from public pages or replace.
- [ ] **Details to confirm in the live docs or by a live run:** Python spelling of `output_config=` and `maxTurns`; `--max-turns` as a CLI flag; whether the GitHub Action enforces `--max-budget-usd` in `claude_args`; `enabledPlugins` nesting in managed settings; `allow_package_managers: False`; OpenTelemetry attribute keys; `/permissions` and `/hooks` command names; RAGAS wiring to Claude; the Agent SDK reference files (syntax-checked only); live Skill-trigger behaviour; Managed Agents lab cost (about $0.015 by arithmetic from list prices, not run).
- [ ] **Lesson style pass:** four lessons (M1.1, M1.2, M1.4, M2.3) carry 13 to 15 em-dashes, mostly in headings; trim if the owner wants the stricter reading of the voice profile.
- [ ] **MCP packages:** no official MCP library is endorsed, so `coc_kb_server.py` has no reference wrapper; installing one is left as a learner decision.
- [ ] **Stage 4 (assessments) delivered 2026-12-09; owner confirmations needed:** the rubric working rules (PP-1 equal weights, the SA-M1/SA-M2 ADR pass rule, all-or-nothing multi-select, retake policy), the held-out gate threshold (0.90), and the judge thresholds (0.75 coverage, 0.10 bias rate, 0.60 artifact pass) are all working rules, not spec text; see SMOKE-TEST.md section G.
- [ ] **Spec and file fixes found in stage 4 (the `SA-M2` ADR wording "framework" now reads "runtime" and section 13 now says Python 3.9 or later, both fixed 2026-12-09):** spec 9.2 subsystem 9 (architecture defense) has no row in the 9.4 rubric; the spec lists `SI-2.1` but section 11.5 maps no skill to it; review-log minimums differ between PP-1/PP-2 and PP-3; the root `README.md` and `course-defaults.md` described litellm and the old course until the D29 rewrite; the lesson's `synth.py` case format (`SYN-<seed>`) differs from the PP-3 case format the generator writes.
- [ ] **Lesson and project data to reconcile (found in the polish wave):** M1.4 lessons expect HW-1.4 items with `kind` (happy, edge, adversarial, multi_hop; at least 3 each), chunk-level `relevant_ids` (`file#Section`), `expect_refusal` on adversarial items and the metrics `context_precision`, `context_recall`, `faithfulness`, `answer_relevancy`; PP-1's golden items use `category` and `supporting_doc_ids` and its eval reports faithfulness, citation accuracy, answer correctness and refusal accuracy. Pick one scheme and align the lessons, the m1_4 tests and PP-1. Also reconcile the Agent SDK's Python 3.10 floor with the repo's 3.9 floor, and spec section 13's "Python 3.11+ with `uv`" with the references.
- [ ] **Review wave 2026-12-09 (about 200 findings; fixes logged in `docs/_research/review/FIXES-*.md`; reports in `docs/_research/review/`):** open owner decisions: (a) lesson time. Reviewers estimate the honest total at about 175 to 183 hours once homework is counted, against 164 stated (D15). Lesson headers were set back to the spec values and each lesson keeps its per-segment table plus a reviewer estimate; decide whether to raise the spec after the pilot. (b) [done 2026-12-09, D31 B] PP-3 now has a private held-out set (39 items) and injection variants (16 cases) in `projects/pp3-autonomous-platform/instructor/`, instructor-only; the shipped set is the practice set. (c) resolved: `SI-1.2` was split, and `SI-1.1` now holds the ten M1.1 prompting items (section 11.5). (d) resolved: the spec now describes `FA-0.1` as ten lesson items plus five bank items, and `FA-2.3` as seven lesson rows plus five bank items. (e) The lessons' Formative Check sections do not match the quiz bank and do not point learners to it. (f) resolved: the lesson header now follows section 11.2 (`mLO-3.9b/3.9c`). (g) The instructor split writes trees, not history: build the learner repo with a fresh `git init` (D28).
- [ ] **Durability:** the working clone sits in scratch space. Decide when to push the `docs/add-design-docs`, `docs/spec-v0.2` and `lessons/v0.2` branches to the private repo (owner decision; no push until asked).

---

## §16 — Change log: v0.1 → v0.2 (Claude Code edition)

| Module / item | v0.1 | v0.2 action | What changed |
|---|---|---|---|
| M0.1 LLM mental model | 7h | Edit | Claude-specific API call; otherwise unchanged. |
| M0.2 | Python-for-AI, SDKs & structured output (8h) | **Rework** | Now "Directing Claude Code": CLAUDE.md, plan mode, permissions, reviewing generated code. SDK and structured-output content moved to M1.1. |
| M1.1 Prompting & structured output | 7h | Edit | 9h. Absorbs structured output and the runtime landscape (Messages API, Agent SDK, headless Claude Code, Managed Agents). MP-1 built by directing Claude Code. |
| M1.2 Tool use | 8h | Edit | MP-2 built as a Messages API loop and as Agent SDK custom tools (no second framework). Tool-design method from Anthropic's tools article. |
| M1.3 Embeddings & RAG | 9h | **Reframe** | 8h. "Retrieval Fundamentals & Architecture Choice": pre-built RAG vs agentic search vs full context, agentic search as default. |
| M1.4 Advanced & agentic RAG | 11h | Edit | 10h. Scenario items added. |
| M2.1 Agent loop | 9h | Edit | 8h. MP-3 on the raw Messages API, then rebuilt on the Agent SDK. |
| M2.2 Memory & state | 9h | Edit | 8h. Adds context editing, memory tool, compaction, CLAUDE.md and auto memory, cache-friendly ordering. |
| M2.3 Workflow patterns | 8h | Edit | Adds augmented-LLM, autonomous-agent and Skills-based architectures to the five patterns. |
| M2.4 Multi-agent | 10h | Edit | 9h. Claude Code and Agent SDK subagents; token economics from Anthropic's research post. |
| M2.5 Interoperability | 9h | Edit | Claude Code MCP scopes; connection-mechanism selection; MCP governance claim softened pending verification. |
| **M2.6** | none | **Add** | Claude Code extension surface: skills, subagents, hooks, plugins, headless/CI (6h). |
| M3.1 Evaluation & TDD | 11h | Edit | 10h. Benchmarks replaced by experimental design and coverage gaps (GAIA now optional stretch). OpenAI loop example replaced by Anthropic's multi-agent research eval. |
| M3.2 Observability | 8h | Edit | OTel from Claude Code and Agent SDK; root-cause isolation; instrumentation gaps. |
| M3.3 Reliability | 9h | Edit | 8h. Agent SDK sessions, `--resume`, Managed Agents sessions. |
| M3.4 Security | 9h | Edit | Claude Code permissions, sandboxing, hooks, `-p` caveat; supply chain for MCP, skills and plugins. |
| M3.5 Governance | 7h | Edit | Compliance controls (residency, ZDR, audit logging, tenant isolation); bias-source identification. |
| M3.6 Synthetic data | 7h | Edit | Reframed to support evals derived from business processes; Message Batches. |
| M3.7 Cost & performance | 7h | Edit | Caching multipliers, Batches, model tiers, effort levels, Claude Code spend controls. |
| **M3.8** | none | **Add** | Deployment surfaces, agent runtimes and model lifecycle (6h). |
| **M3.9** | none | **Add** | Stakeholder communication, SLAs, ADRs and operational handoff (4h). |
| PP-1 / PP-2 / PP-3 | Python gaps; FastAPI | **Keep, revise** | Same products and gates. Gaps become spec plus acceptance-test pack; containerized deploy added; "Direction & review" rubric row added; PP-3 weights rebalanced (still 100%). |
| Assessments | 41 quiz items; GAIA gate | **Revise** | Judgment layer added (`SI-*` sets, ADRs). Gate uses a held-out COC eval set. |
| MLOs | 12 | **Add 3** | MLO-13 (direct Claude Code), MLO-14 (surfaces, runtimes, lifecycle), MLO-15 (stakeholder communication). |
| Hours | ~150–170 | **Keep** | Recomputed 164 (15 + 35 + 48 + 66); estimates, re-baseline after a pilot. |

*End of master course v0.2. Decisions: DECISIONS.md (instructor edition). Research: _research/anthropic-claude-code-research.md (instructor edition). Competitive analysis: _research/agentic-curriculum-landscape.md (instructor edition).*

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
