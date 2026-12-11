# Audit Log Specification: Customer Operations Platform (PP-3)

*MLO-8, M3.5. Stub. You write the content; the acceptance pack checks its structure.*

Specify what the platform records for every consequential decision and action, so a reviewer can reconstruct one request from plan to outcome.

## What you must cover

- **Events.** A table of at least six events (for example plan created, input blocked, document withheld, each tool action, approval requested, approval decision, escalation, request closed): when each is emitted and why it matters.
- **Record schema.** A table of fields with type, example and whether it is PII-safe. The schema must include `actor`, `action`, `result`, `trace_id` and `model_id`.
- **What is not stored.** State plainly that free-text customer messages and document bodies are not logged, and how emails and card-like numbers are redacted.
- **Integrity.** How tampering is made detectable (a hash chain, for example), and what that does not protect against.
- **Access and retention.** Who writes, who reads, and how long records are kept. Retention is a decision for the DPO; say who sets it.
- **Tracing an auditor's question.** How one request id leads to the log and then to the spans.

Link each approval record to the authority table row that required it.
