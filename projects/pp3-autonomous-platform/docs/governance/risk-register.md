# Risk Register: Customer Operations Platform (PP-3)

*MLO-7, MLO-8. Stub. You write the content; the acceptance pack checks its structure.*

List the risks the platform introduces, score them, name the control and the owner, and state the residual risk you accept.

## What you must cover

- **Scale.** Define your likelihood and impact scale and say why. Score each risk before and after the control.
- **Risk table.** At least eight rows with IDs `R1`, `R2` and so on. Columns: ID, Risk, OWASP LLM Top 10 category (or "transparency"), Likelihood, Impact, Controls, Owner (the subsystem), Residual. Cover at least LLM01 (prompt injection, direct and indirect), LLM02 (sensitive information disclosure), LLM06 (excessive agency), a duplicate-side-effect risk, runaway consumption, and a risk from model version change. Check the category names against the current OWASP list.
- **Accepted residual risk.** Name the residual risks you explicitly accept and who signs for them.
- **Failure-mode taxonomy** (folded in here). A table with at least six rows: failure mode, trigger, recovery, residual. Cover transient and persistent tool failure, permanent refusal, model outage on each role, a process killed mid-task, and cost or turn caps. Use the words retry, circuit breaker, fallback, checkpoint, escalation and cap where they apply.

Each control must name the module that owns it.
