# Authority Table: Customer Operations Platform (PP-3)

*MLO-8, M3.5. Stub. You write the content; the acceptance pack checks its structure.*

Define who or what may take each consequential action the platform can take, and under what condition. The **default is deny**: an action not in the table is blocked. Reason the table out for your design; do not copy it.

**Working-tier caution (lesson M3.5).** Give every action a working tier and the basis for it, and flag each write for a named human (the DPO or counsel) to confirm. Whether an action is high-risk under the EU AI Act depends on use and jurisdiction. Do not state a tier as settled fact.

## Definitions

A table of the authority levels you use (for example none, agent_logged, human_csr, human_manager, human_finance, blocked) and what each means in operation.

## Authority matrix

Columns: Action, Authority, Threshold or condition, Working tier, Basis for the tier, Confirm with counsel (yes or no).

Cover at least `search_kb`, `get_order`, `draft_reply`, `issue_refund` (more than one row: the approver depends on the amount), `cancel_order` and `bulk_export`.

## Questions your table must answer

- Which actions are reads and which are writes?
- Where exactly does the human gate sit, and what triggers it (amount, action type, confidence)?
- What is checked before a human is asked, so no one approves an action the tool would refuse?
- How does each decision reach the audit log (see `audit-log-spec.md`)?
- Which risk framework does this map to, and what are its limits?
