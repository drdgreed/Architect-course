# Self-assessment rubrics: Agentic Architecture course (spec v0.2)

Rubrics for the four summative gates (SA-M0 to SA-M3) and the three production projects (PP-1 to PP-3). You score your own work with them. The AI reviewer (MP-6, `judge/judge.py`) scores the same artifacts against the same rows. If a facilitator is present, the rubrics double as human-review rubrics (spec 0.5 and 10); see `rubrics/facilitator-guide.md`.

Companion files:
- `rubrics/review-log-rubric.md`: grades the review log. Used in every lab and project.
- `rubrics/adr-rubric.md`: grades the quality of the reasoning in any ADR.
- `rubrics/facilitator-guide.md`: how scenario-item scores feed the gates, and how to run a human review.

Source of truth: spec sections 5 (PP-1), 7 (PP-2), 9.4 (PP-3), 10 (assessment architecture) and the SA lines under modules M0.2, M1.4, M2.6 and M3.9. The project READMEs carry the same rubric tables. Where the spec is silent, this file says so and marks the rule as a working rule.

## How to use this document

1. Finish and submit the work first. Score afterward.
2. Score each row 0 to 5. The spec fixes three bands per row: 0 to 2 (inadequate), 3 (competent), 4 to 5 (production-grade). Inside a band pick the number with the guide below.
3. Write one sentence of evidence per score: a file and line, a test name, a command and its output, a measured number. No evidence means drop the score to 3 or lower.
4. Compute the project score and compare with the gate.
5. If you have an API key, run the AI reviewer on the same evidence and compare row by row; without one, skip this step: it is optional, and self-scoring against the rubric is enough for a gate. A gap of more than one point means reread your work.
6. For any row at 2 or below, the "0 to 2" cell tells you what to build next.

### Scale inside a band

| Score | Meaning |
|---|---|
| 5 | Everything in the 4 to 5 cell is present, shown by evidence, and survives a hostile read. |
| 4 | The 4 to 5 cell is met with one acknowledged gap. |
| 3 | The competent cell is met exactly. |
| 2 | Part of the competent cell is met. |
| 1 | Attempted; the competent cell is not met. |
| 0 | Missing, or fundamentally wrong (for example a write path with no guard). |

### Computing a score

Project score as a percent is (weighted sum of row scores) divided by 5, times 100. A row scored 3 across the board is 60 percent; a project passes at 70 percent (an average of 3.5), so passing needs 4s in some rows. This is how the spec's bands and thresholds fit together.

### Evidence rules

- The acceptance-test packs prove a project is not below 3 on the rows they cover. They cannot prove 4 or 5 (PP-3 README: "a person grades the 4 to 5 band"). Reasoning, trade-offs and review quality are scored by you, the AI reviewer or a facilitator.
- Say "not tested" rather than leave a blank. A blank is scored 0.
- Never score a row from intent. Score what is in the repository, the logs and the documents.

---

## SA-M0: Foundations gate

**Spec (M0.2).** A 20-item auto-graded quiz (M0.1 and M0.2 content) plus the `HW-0.2` artifacts passing the provided acceptance tests. Passing at 80 percent or more unlocks M1. Stretch learners who pass at once may skip M0 content. Scenario set: `SI-0.2`.

Auto-graded parts need no rubric. Check them off.

| # | Requirement | Pass condition | Done? | Evidence |
|---|---|---|---|---|
| 1 | Quiz | 16 of 20 or more (80 percent). Run `python3 assessments/autograde.py answers.json`. | | |
| 2 | HW-0.2 acceptance tests | `extract_contact` suite is green. Paste the run. | | |
| 3 | HW-0.2 spec | The spec you gave Claude Code is submitted. | | |
| 4 | Plan-mode transcript | Submitted. | | |
| 5 | Review log | At least 3 findings (spec, HW-0.2). | | |
| 6 | `SI-0.2` | 70 percent or more on the set (spec 10). | | |

**Review log at this stage.** Score it with `rubrics/review-log-rubric.md`. At M0 the score is feedback only. The spec sets no numeric pass mark for the HW-0.2 review log beyond "at least 3 findings".

**Open point (spec).** The spec says passing is "(≥80%)" but does not say how the quiz and the artifacts combine. Reading used here: the quiz is scored at 80 percent and the artifacts are pass or fail, and both must pass. Flagged below.

---

## SA-M1: Architecture brief and PP-1

**Spec (M1.4 and section 10).** A 1 to 2 page ADR justifying chunking, retrieval and eval choices, plus passing PP-1 (70 percent or more), plus 70 percent or more on each of `SI-1.1`, `SI-1.2`, `SI-1.3`, `SI-1.4`. Objectives: MLO-1, MLO-12.

### SA-M1 ADR: topic criteria

Score each 0 to 5. Equal weight (the spec gives none). Then score the same ADR with `rubrics/adr-rubric.md` for trade-offs, residual risk, false certainty and stakeholder constraint.

| # | Criterion | 0 to 2 | 3 | 4 to 5 | Score | Evidence |
|---|---|---|---|---|---|---|
| 1 | **Chunking** | No reason given for size, overlap or strategy | States the choice and one reason | Tried at least two strategies and measured retrieval quality; the numbers support the choice | | |
| 2 | **Retrieval** | Names a pipeline, no comparison | Names hybrid, re-rank or rewrite and one alternative | Compares against a simpler approach with quality and latency numbers; says what is accepted | | |
| 3 | **Eval choices** | Thresholds given with no reason | Thresholds given with a reason | Each threshold says what it means for production safety, and what the judge used cannot see (for example the offline lexical judge) | | |

**ADR topic score:** average of the three. Working rule for the gate: 3.0 or more on the topic average and 3.0 or more on the ADR-rubric average, with no criterion below 2. The spec says only "scored against the SA-M1 rubric", so these numbers are this file's rule.

**SA-M1 passes when:** the ADR meets the working rule, PP-1 is 70 percent or more, and each of `SI-1.1`, `SI-1.2`, `SI-1.3`, `SI-1.4` is at 70 percent or more.

### PP-1 rubric (spec section 5)

Gate to Milestone 2. Pass: 70 percent or more. Seat-only track (decision D39): the acceptance pack passes, `make eval` runs through the seat route (`COURSE_LLM_ROUTE=seat`; the default `SPEND_CAP_USD` of $5 covers a full run), and the container check uses the fake client. The pass mark, the 30-point maximum and the rubric rows do not change.

**Weights.** The spec and the README show six rows and no weights. This file scores the six rows equally: pass is 21 of 30 (average 3.5). The previous version of this file used five weighted rows and no "Direction and review" row. That did not match the spec and has been removed. If the course owner sets weights, replace this paragraph.

| Dimension | 0 to 2 (inadequate) | 3 (competent) | 4 to 5 (production-grade) | Score | Evidence |
|---|---|---|---|---|---|
| **Grounding and citations** | Hallucinates policy; no citations | Cites sources; mostly faithful | Every claim cited; refuses when unsupported | | |
| **Retrieval quality** | Naive top-k only | Re-ranking added | Hybrid, re-rank and query rewrite, measured | | |
| **Evaluation** | None | RAGAS run once | RAGAS in CI gate with golden set and thresholds | | |
| **Reliability and validation** | Crashes on bad input | Validates output | Typed output, retry and repair, graceful degradation | | |
| **Deployment and docs** | Runs only locally, no docs | Containerized and deployed, thin README | Container, README, ADR, reproducible environment and a stated spend cap | | |
| **Direction and review (Claude Code)** | No spec; generated output accepted unread | Spec and tests; diff skimmed | Spec, plan-mode review, at least 3 logged review findings, accountable owner named | | |

**What to look for.**

| Row | Evidence for 3 | Evidence for 4 to 5 |
|---|---|---|
| Grounding and citations | `test_answering.py` passes; sampled answers cite chunks they were shown | Run the golden set and count unsupported claims; confirm a question with no support is refused, and that a hidden instruction in a document is ignored |
| Retrieval quality | A re-ranker is present | Before-and-after retrieval scores for BM25 only, dense only, fused and re-ranked; the rewrite step measured |
| Evaluation | Golden set (56 items provided) scored once | The eval gate exits non-zero below threshold, wired into CI; scores recorded; thresholds explained |
| Reliability and validation | Output validated against the schema | Repair stops at the turn cap; a model outage degrades to a refusal or escalation |
| Deployment and docs | Container builds and answers one question. Seat-only track: it builds, `/health` answers and `test_gateway.py` passes with the fake client; a live answer is optional with a key | Non-root, read-only, secrets from environment, pinned model ID, spend cap stated, README lets a stranger rerun it. If Docker was not run, say so and cap at 3 |
| Direction and review | Spec, tests, CLAUDE.md present; a few findings | Score the log with `rubrics/review-log-rubric.md`; 4 or 5 needs the plan changes and the owner named |

**PP-1 score:** ______ / 30 · ______ percent · **Passed?** Y / N

---

## SA-M2: Multi-agent ADR and PP-2

**Spec (M2.6 and section 10).** A multi-agent ADR that justifies topology, framework, memory and protocol choices against alternatives (MLO-4, MLO-12), plus passing PP-2 (70 percent or more), plus 70 percent or more on each of `SI-2.1` to `SI-2.6`.

### SA-M2 ADR: topic criteria

Equal weight. Pair with `rubrics/adr-rubric.md`.

| # | Criterion | 0 to 2 | 3 | 4 to 5 | Score | Evidence |
|---|---|---|---|---|---|---|
| 1 | **Topology** | Chosen without alternatives | Manager or decentralized named with a reason | Compared with at least one alternative on cost, latency and failure risk; includes the single-loop option and says why it was not enough | | |
| 2 | **Framework and runtime** | One option named | Alternatives named | Weighs Claude Code subagents, the Agent SDK and Managed Agents (the PP-2 README requirement) or an SDK loop, with what each costs and what you would run in production | | |
| 3 | **Memory** | None or leaky | Memory persists | Typed memory (episodic, semantic, procedural), store, write and forget policy, context-budget cap | | |
| 4 | **Protocol** | Bespoke glue | MCP used for the RAG tool | Why MCP, and what you would use if it were unavailable; read-only tool boundary stated | | |

**Gate rule (working rule).** ADR topic average 3.0 or more, ADR-rubric average 3.0 or more, no criterion below 2. The spec gives no number for the SA-M2 ADR.

**SA-M2 passes when:** the ADR meets the working rule, PP-2 is 28 of 40 or more, and each `SI-2.*` set is at 70 percent or more.

### PP-2 rubric (spec section 7)

Gate to Milestone 3. Eight rows, equal weight, each 0 to 5. Pass is 28 of 40 (70 percent), per decision D24.

| Dimension | 0 to 2 | 3 | 4 to 5 | Score | Evidence |
|---|---|---|---|---|---|
| **Orchestration design** | Ad-hoc; unclear roles | Roles and contracts exist | Contracts complete (schemas, failure modes, HITL, SLA, audit) | | |
| **Topology justification** | None | Stated | ADR weighs at least two alternatives on cost, latency and risk | | |
| **HITL and safe writes** | Writes unguarded | Approval on writes | Approval, confidence thresholds and an audit trail | | |
| **Interoperability** | Bespoke glue | MCP used once | MCP server and client clean; tools reusable | | |
| **Memory** | None or leaky | Persists | Typed memory, forget, and a context-budget cap | | |
| **Comparative judgment** | One runtime, no alternatives weighed | Alternatives named | Reasoned runtime and topology trade-off write-up (MLO-12, MLO-14) | | |
| **Deployment** | Runs only locally | Containerized | Containerized, headless, caps enforced | | |
| **Direction and review (Claude Code)** | Generated output accepted unread | Spec and tests; diff skimmed | Spec, plan-mode review, logged findings, accountable owner named | | |

**What to look for.**

| Row | Evidence for 3 | Evidence for 4 to 5 |
|---|---|---|
| Orchestration design | At least 3 workers with contracts; `contract_lint` passes | Every contract states schemas, failure modes, HITL rule, SLA and audit fields. A reviewer can say what happens when each worker fails |
| Topology justification | A topology is named | `adr.md` (its Topology section) and the topology reasoning weigh two or more alternatives with cost, latency and risk numbers or estimates |
| HITL and safe writes | Refund and cancel wait for approval | Confidence thresholds route to a person; approver identity and decision are logged; try to bypass the gate with a crafted message and record the result |
| Interoperability | One tool behind MCP | Server and client separate; read-only tools; tool errors for bad input; the tool is reusable by another client |
| Memory | History persists | Types are distinct; forget works and is tested; context budget is capped |
| Comparative judgment | Subagents, Agent SDK or Managed Agents named | The ADR says which fits which sub-capability and why, with the unverified facts marked |
| Deployment | Container builds | Headless, turn and spend caps from the environment, non-root, approvals over HTTP. If Docker was not run, say so and cap at 3 |
| Direction and review | Findings logged | Score the log with `rubrics/review-log-rubric.md` |

**PP-2 score:** ______ / 40 · **Passed (28 or more)?** Y / N

---

## SA-M3: Production-readiness review and PP-3

**Spec (M3.9 and section 10).** A production-readiness checklist signed against evidence (eval, observability, reliability, security, governance, cost, deployment), the governance artifacts from M3.5, the M3.9 stakeholder handoff package, 70 percent or more on each `SI-3.*` set, plus passing PP-3 (75 percent or more). Objectives: MLO-5 to MLO-10, MLO-14, MLO-15. The capstone defense must also be recorded for the course to complete (spec 10).

### Production-readiness checklist

Binary. A box is checked only when you attach the evidence (a file, a run, a number). "Not tested" is a valid entry; a blank is not (M3.9). The previous version listed some numeric minimums, such as at least 6 failure modes and 5 risks, that neither the spec nor the README states. They are dropped. Numbers kept below come from the spec, section 9.2.

| Area | Item | Checked | Evidence |
|---|---|---|---|
| **Eval** | Offline golden set of at least 50 items, including synthetic edge and adversarial cases | | |
| | Online LLM-as-judge (your MP-6 rig) scoring live transcripts | | |
| | Judge calibrated against human labels, agreement reported | | |
| | Regression eval in CI that gates deploy | | |
| | Task-success score on the held-out COC eval set, run once, not tuned against | | |
| **Observability** | Spans on every model call, tool call and handoff | | |
| | Dashboard: cost per request, p50 and p95 latency, error rate, escalation rate, eval-score trend | | |
| | At least 2 alerts configured | | |
| **Reliability** | Failure-mode taxonomy documented | | |
| | Retries with backoff, timeouts, turn and cost caps, tested | | |
| | Circuit breaker and fallback tested; chaos drill passed | | |
| | Checkpoint and resume after a kill demonstrated | | |
| | Human escalation path exists and was exercised | | |
| **Security** | Defenses mapped to the OWASP LLM Top 10 | | |
| | Indirect-injection battery run and survived; results documented | | |
| | Least-privilege tool scope and output gating in place | | |
| **Governance** | Authority (delegation) table | | |
| | Audit-log spec | | |
| | Risk register with severity and mitigation | | |
| | EU AI Act tiers, written as working assumptions with the basis and a named human to confirm (M3.5) | | |
| | Gap assessment and accountability table (M3.9) | | |
| **Cost** | Stated SLO | | |
| | Caching and model routing, measured before and after against the SLO | | |
| | Spend caps set | | |
| **Deployment** | Surface-and-runtime ADR | | |
| | Hardened container: non-root, headless, caps enforced; Docker actually run or marked "read-checked only" | | |
| | Model-pinning and migration note, with model IDs and dates checked against the live pages | | |

**Total checked:** ______ / 27

**Handoff package** (M3.9c): assumptions, dependencies, runbook, eval and monitoring plan, escalation path, rollback, model-migration plan. Each of the seven parts present? Y / N each.

**Gate rule (working rule).** Every checklist box is checked or carries a written "not tested" with a named owner and a date. A reviewer may reject any box that has no evidence. The spec sets no count for the checklist.

### SA-M3 passes when

1. Checklist signed against evidence, handoff package complete, governance artifacts complete.
2. Each `SI-3.1` to `SI-3.9` set is at 70 percent or more.
3. PP-3 is 75 percent or more.
4. The architecture ADR (`rubrics/adr-rubric.md`) averages 3.0 or more with no criterion below 2.

The course completes when PP-3 passes and the capstone defense is recorded.

### PP-3 rubric (spec section 9.4)

Pass: 75 percent or more (weighted average 3.75). Distinction: 90 percent or more (4.5). Weights total 100 percent.

Previous versions of this file used different weights (for example architecture at 20 percent and failure recovery at 15 percent) and left out deployment and direction. They did not match the spec. The table below does.

| Dimension (weight) | 0 to 2 | 3 | 4 to 5 | Score (0 to 5) | Weighted |
|---|---|---|---|---|---|
| **Architecture and orchestration** (15%) | Single agent, ad hoc | Planner-executor with workers | Plus critic loop, MCP layer, memory, justified topology | | |
| **Evaluation and observation** (20%) | Manual spot checks | Offline golden set | Offline plus online judge plus CI gate plus task-success score on the held-out set | | |
| **Performance monitoring** (15%) | Logs only | Basic spans | Full tracing, dashboard, alerts and drift tracking | | |
| **Failure recovery** (10%) | Crashes propagate | Retries and timeouts | Breakers, fallback, checkpoint and resume, chaos drill passed | | |
| **Synthetic data and demo** (10%) | Real or ad hoc data | Synthetic happy path | Synthetic data with at least 20 adversarial cases and a reproducible capstone demo | | |
| **Security and governance** (10%) | Unguarded | Some guardrails | Injection battery survived and governance artifacts complete | | |
| **Cost optimization** (5%) | Unmeasured | One technique | Caching and routing against a stated SLO, measured | | |
| **Deployment and runtime** (10%) | Runs only locally | Containerized | Containerized, headless, caps enforced, surface-and-runtime ADR, pinning note | | |
| **Direction and review, Claude Code** (5%) | Generated output accepted unread | Spec and tests; diff skimmed | Spec, plan-mode review, logged findings, named owner, handoff package | | |

**Weighted score** = sum of (row score x weight) = ______ / 5. Percent = score / 5 x 100. Passed (3.75 or more)? Y / N. Distinction (4.5 or more)? Y / N.

**Worked example.** Scores 4, 4, 3, 4, 4, 4, 3, 3, 4 give 0.15x4 + 0.20x4 + 0.15x3 + 0.10x4 + 0.10x4 + 0.10x4 + 0.05x3 + 0.10x3 + 0.05x4 = 0.60 + 0.80 + 0.45 + 0.40 + 0.40 + 0.40 + 0.15 + 0.30 + 0.20 = 3.70, which is 74 percent and a fail by a hair. Lifting Performance monitoring to 4 adds 0.15 and passes.

**How the rows are evidenced (README).** The acceptance pack and your demo cover rows 2 to 8 and part of row 1. The ADRs, the recorded defense and the review log cover the rest. Score the 4 to 5 band yourself or with the reviewer; tests only show you are not below 3.

| Row | Evidence for 4 to 5 |
|---|---|
| Architecture and orchestration | Critic loop shown revising an answer in a trace; the ADR weighs alternatives; the defense explains the topology |
| Evaluation and observation | CI workflow fails on a regression you introduced on purpose; online judge scores a live transcript; held-out score reported once |
| Performance monitoring | Screenshot or output of the dashboard with all required panels; two alerts and what triggers them; drift tracking shown |
| Failure recovery | Chaos toggle output: breaker trips, fallback runs, request succeeds; kill the process and show resume from checkpoint |
| Synthetic data and demo | Generator output, 20 or more adversarial cases, load generator, the eight-step demo run end to end |
| Security and governance | Battery result (24 cases provided); governance documents with named owner and real alternatives |
| Cost optimization | Before and after table against the stated SLO |
| Deployment and runtime | Container run, cap values, surface-and-runtime ADR, pinning note with checked dates |
| Direction and review | Review log scored with `rubrics/review-log-rubric.md`; handoff package attached |

---

## Mismatches and open points

Found while rewriting. None were fixed in the spec or the READMEs.

1. **Old PP-3 weights.** The previous version of this file used 20, 20, 15, 15, 15, 10, 5 over seven rows. Spec 9.4 and the PP-3 README use 15, 20, 15, 10, 10, 10, 5, 10, 5 over nine rows. This file now follows the spec. Both sources agree with each other and total 100 percent.
2. **PP-1 has no weights in the spec or the README.** The previous version invented 25, 25, 25, 15, 10 over five rows. This file uses six equal rows (pass 21 of 30). The owner should confirm or set weights.
3. **ADR topic criteria.** The spec names the topics for the SA-M1 ADR (chunking, retrieval, eval) and SA-M2 ADR (topology, framework, memory, protocol) but gives no dimensions, weights or pass mark. The previous version's weights (25 percent and 30/25/25/20) were invented. Equal weights and the 3.0 working rule here are this file's.
4. **"Framework" versus decision D3.** Spec M2.6 (SA-M2) says the ADR justifies a "framework" choice. D3 dropped dual-framework labs, and the PP-2 README asks the ADR to weigh Claude Code subagents, the Agent SDK and Managed Agents as the runtime. This file reads "framework" as "framework and runtime". The spec line should be reworded.
5. **No numeric pass mark for SA-M0 combination, the SA checklists or the ADRs.** Spec 10 says an SA rubric must be "met". Only the PP thresholds (70, 70, 75), the SA-M0 quiz (80) and the SI sets (70) are numeric.
6. **Review-log minimums differ by project.** Spec 5 and the PP-1 and PP-2 READMEs say at least 3 findings. The PP-3 template asks for at least 8 findings, 3 plan-mode entries and 5 test gaps; spec 9.4 says only "logged findings". The review-log rubric uses each project's own minimum.
7. **Spec 9.2 subsystem 9 (architecture defense)** has no row in the 9.4 rubric. The README spreads it over the ADRs and row 1. Left as is; the defense still gates course completion (spec 10).
8. **Judge rubrics.** `assessments/judge/rubrics/pp1_rag_faithfulness.json` uses weights 0.30, 0.25, 0.25, 0.10 and an ADR criterion, which differ from spec 5. Check the other two files against spec 7 and 9.4 as well. These files are outside this task and were not edited.
9. **Old checklist items dropped.** "Published task-success benchmark score" referred to the GAIA gate that D17 replaced with the held-out COC eval set. "At least 6 failure modes" and "at least 5 risks" appear in neither the spec nor the READMEs.
10. **Scenario sets.** `skills.json` lists no `SI-0.1` or `SI-2.x` beyond those named above; the gates use the sets that exist. The spec backlog already notes `SI-1.4` coverage.

---

## Self-assessment discipline

1. Point to a line, a result or a number for every 4 or 5.
2. Run the AI reviewer; a difference of more than one point on a row deserves a second look.
3. A 2 tells you exactly what to build next.
4. Do not score a claim the evidence does not support. "Not tested" is a respectable entry. A blank is not.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
