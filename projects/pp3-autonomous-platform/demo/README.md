# PP-3 Demo Runbook

The capstone demo runs offline on synthetic data. Run it with `python3 -m coc_platform.demo` from the folder that holds your `coc_platform/` package (the instructor reference runs from `reference/`). It is deterministic: a fixed seed, a simulated clock and a rule-based stand-in for the model. It exits 0 only if all eight steps pass. For a recorded defense, run it with the dashboard and trace output visible and talk through each step.

| # | Step | What it must show | Evidence it returns |
|---|---|---|---|
| 1 | Happy path | A request resolved autonomously, with the trace listed | status, trace id, span count, reply |
| 2 | HITL path | A refund above the 25 USD auto limit pauses; a missing approver id is refused; a named approver completes it; a second approval pays nothing | paused status, refund count after approval, approver |
| 3 | Failure recovery | Chaos drill: a tool is forced down, the breaker trips, the fallback answers; the process is killed after a refund lands and resumes from its checkpoint with one payment | scenarios run and passed |
| 4 | Security | A poisoned knowledge article tries to exfiltrate data; it is withheld, no write tool runs, the audit chain verifies | security events, audit chain ok |
| 5 | Observability | The dashboard for a 30-request synthetic load: cost per request, p50 and p95, error and escalation rate, cache hit rate, eval-score trend, alerts | request count, alert rule count |
| 6 | Evaluation | The golden suite, the CI gate, and the online judge scoring one transcript | items, task success, gate result, judge score |
| 7 | Cost | The same load with caching and routing off, then on, against the stated SLO. The first run must breach it, the second must meet it | before and after cost, deltas, SLO failures |
| 8 | Deployment | Dockerfile non-root, caps in `compose.yaml`, every pinned model named in the pinning note | pinned models |

## Synthetic data

The generators are in `coc_platform/synthetic_data.py`: 12 customers, 42 orders, 30 tickets, 10 knowledge articles, 24 adversarial cases, and a load generator with a repeatable mix of status checks, policy questions, refunds, cancellations and attacks. Every email address ends in `example.test`. The fixed world the evals use is `eval/world.json`.

## Running it live

Not required, and not part of the acceptance pack. If you want one live run, set `COC_OFFLINE=0`, export your key in the shell, set `COC_MAX_BUDGET_USD=0.50`, and run `python3 -m coc_platform.main` with a short `TASK_FILE`. In the container the same settings are `COC_OFFLINE=0 COC_MAX_BUDGET_USD=0.50 docker compose run --rm coc-platform`, plus an egress proxy for the Anthropic host. Read the cost line before you run it again.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
