# ADR-007: Run the Tenant Services Assistant on the Claude API with the Agent SDK in our own container

Status: Proposed
Owner: Head of Platform

## Context
Legal requires zero data retention for tenant contact details. The assistant also needs a long-running maintenance workflow.

## Stakeholder constraints
- Legal: tenant personal data must not be retained by a vendor beyond the request.
- IT security: every approval is auditable; no tenant data in logs.
- Operations: coverage outside business hours.

## Options considered
- Option A: Claude Managed Agents. Least infrastructure for us. Not eligible for zero data retention, so it conflicts with the Legal constraint.
- Option B: Agent SDK in our container, Claude API with a zero-data-retention arrangement. More operations work for us; meets the Legal constraint.
- Option C: Messages API loop we write ourselves. Most control; most code to maintain.

## Decision
We choose Option B. Owner: Head of Platform.

## Consequences
We operate hosting, scaling and isolation. We must arrange zero data retention with the vendor before launch and must not use features that are not eligible for it, such as Message Batches.

## Residual risk
Model behavior can change between versions, so answer quality may drift. We measure it weekly on a fixed reviewed set and treat a drop of more than 2 points as an incident. Prompt injection through tenant messages cannot be fully ruled out; money-moving actions keep a human approver.

## Revisit trigger
Revisit by 2027-06-30, or earlier if weekly quality falls below 90 percent two weeks running, or if the vendor changes eligibility for zero data retention.
