# ADR-001: Architecture (stub)

*MLO-11, MLO-12. Copy `templates/adr.md` over this file and fill it in. The acceptance pack checks the structure.*

This ADR is the graded architecture defense. It must carry:

- **Status, Date and a named Owner** (a person and role who is accountable).
- **Context** with your stated cost and latency SLO (for example a cost per request, a p95 latency and a minimum task-success score), in numbers.
- **Decision**: the planner, executor and critic loop, the three workers, the MCP-shaped tool layer, memory and the human gate.
- **Alternatives**: at least two real options with the reason each lost. One must be a single augmented agent. Gate 1 asks for the simplest pattern that works, so show what the single agent could not do (the injection battery is your evidence).
- **Consequences**: what is easy, what is hard, what you deferred, and what would reopen the decision.
- **HITL placement**: where the gate sits and what is checked before a human is asked.

The surface-and-runtime ADR and the model-pinning note go in `docs/deployment/`.
