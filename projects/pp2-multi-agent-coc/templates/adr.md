# ADR: Topology and runtime for <sub-capability>

Save this as `adr.md` at the project root. Claude Code may draft it, because `adr.md` is editable by Claude, but a draft is not your ADR: you revise it, you check every UNVERIFIED mark, and you name the accountable owner. The decision is yours.

**Sub-capability:** <the one piece of the COC this decision covers, for example "policy research" or "refund-eligibility review">
**Accountable owner:** <a named person>
**Date:** <YYYY-MM-DD>

## Status
<Proposed | Accepted | Superseded by ...>

## Context
What the sub-capability does, how often it runs, what data it touches, who is waiting on it, and the constraints that matter here (latency the customer will tolerate, spend cap, data custody, who operates the service).

## Options
Weigh at least these three. For each, give cost, latency and risk in one or two plain sentences, with a number where you have one. Mark any fact you did not check against an official page as UNVERIFIED.

### Option 1: Claude Code subagent
### Option 2: Claude Agent SDK, run headless in your own container
### Option 3: Claude Managed Agents
### (Optional) Option 4: what the project does today

## Topology
How the whole copilot is arranged, not just one worker. Weigh at least two alternatives (for example a single agent with all the tools, a router in front of a manager over workers, and decentralized handoff between peers) on cost, latency and risk, one heading per alternative, with a number where you have one. Say why a single agent was not enough (Gate 1: start with the simplest pattern that works, and show where it fails).

### Alternative A: <name>
- Cost:
- Latency:
- Risk:

### Alternative B: <name>
- Cost:
- Latency:
- Risk:

### Why a single agent was not enough

## Residual risks
What can still go wrong after the decision, and what you are not claiming to know.

## Stakeholder constraint
Who has a constraint that shaped the decision (an operations lead, a data owner, a budget holder), and what it ruled out.

## Decision
Which option, for which sub-capability, and why it beats the others on the constraints above.

## Consequences
What gets easier, what gets harder, what you now own.

## Revisit when
The measurable trigger that would change this decision (a latency figure, a spend figure, a data-custody rule, a feature leaving beta).
