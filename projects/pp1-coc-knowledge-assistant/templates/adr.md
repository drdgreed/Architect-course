# ADR-001: <decision title>

Status: proposed | accepted | superseded by ADR-00N
Date:
Decider (named person):

## Context
What forces the decision: the requirement, the data, the constraints, the budget.

## Options considered
For each option, one line on what it is and one on its main cost.

1. Option A:
2. Option B:
3. Option C:

## Decision
The option chosen, in one sentence, and the measured result that supports it (paste the numbers: faithfulness, citation accuracy, latency, cost per question).

## Consequences
What gets easier, what gets harder, what you would watch.

## What would change this
The result or event that should reopen the decision, for example a faithfulness drop, a corpus ten times larger, or a model retirement.

## Required topics for PP-1 (cover each in this ADR or in ADR-002 to ADR-004)
- Chunking: what you tried, what you measured.
- Retrieval: dense only, hybrid, or re-ranked, and the quality and latency you accepted.
- Eval gate: the thresholds, why those numbers, what the offline lexical judge misses.
- Refusal and escalation: how the gate works and which edge cases you tested.
- Deployment: surface, caps, model pinning, and what changes at ten times the traffic.
- Embeddings: why the offline embedder, and what a hosted embedding provider would add.
