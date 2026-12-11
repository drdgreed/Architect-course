# ADR rubric

Used for the SA-M1 and SA-M2 architecture ADRs, the PP-3 architecture and surface-and-runtime ADRs, the `HW-3.9` ADR and every ADR a project template asks for. The spec ties this to mLO-3.9b: write ADRs that make the trade-off and its residual risk explicit, without overstating certainty about model behavior. Spec 3.9 names two common failures: a missing stakeholder constraint and false certainty.

This rubric scores the quality of the reasoning in any ADR. The topic criteria for each milestone ADR (chunking and retrieval for SA-M1; topology, framework or runtime, memory and protocol for SA-M2) are in `rubrics-self-assessment.md`. Score both: the topic rubric says whether the right decisions were covered, this one says whether each decision is argued well.

## Four criteria, scored 0 to 5, equal weight

Score the ADR as a whole after reading every decision in it. If the ADR holds several decisions, score each criterion on the weakest decision that matters, not the average.

### 1. Trade-off explicit

| Score | Anchor |
|---|---|
| 0 | Decision stated with no alternative. |
| 1 | Alternatives listed by name only. |
| 2 | At least one alternative, with a reason that is a preference ("simpler", "more modern"). |
| 3 | At least two real alternatives. Each has a strength and a reason it lost. |
| 4 | The reason each alternative lost is checked against a number, a test or a stated requirement (latency, cost per request, faithfulness, failure rate), and the cost of the chosen option is stated. |
| 5 | As 4, and the ADR says what the learner gave up in plain words, which option would win under a changed constraint, and what measurement would flip the decision. |

### 2. Residual risk stated

| Score | Anchor |
|---|---|
| 0 | No consequences or risk section. |
| 1 | "Some risk remains." |
| 2 | Risks named without a likelihood, impact or owner. |
| 3 | At least two specific residual risks that the chosen option leaves open, for example what the offline judge misses, what a pattern list cannot catch, or a model retirement. |
| 4 | Each risk has a control or a monitor, and an owner or a role. The ADR separates risks mitigated from risks accepted. |
| 5 | As 4, and the ADR gives a trigger that reopens the decision (a threshold, a date, an event) and a review date. |

### 3. No false certainty about model behavior

Claims about what a model will do are probabilistic. Claims about what a system guarantees come from code, tests, and platform settings, not from the model.

| Score | Anchor |
|---|---|
| 0 | Absolute claims about the model ("will never hallucinate", "always refuses", "guarantees 99.9 percent accuracy"), or a guarantee that depends on the model following a prompt. |
| 1 | Mostly absolute claims, with one hedge. |
| 2 | Some claims are measured, others stated as fact. A guarantee rests on the prompt alone. |
| 3 | Claims about model behavior are phrased as observed rates or expectations, with the test set named. No guarantee depends only on a prompt. |
| 4 | Hard guarantees are placed in code or configuration (validation, caps, permission rules, gates) and soft behavior is labelled as soft. Sample size and the date or model version of the measurement are given. |
| 5 | As 4, and the ADR states what was not measured, notes that results may change with a model or version change, and treats unconfirmed facts (a price, a flag name, a model ID) as unverified until checked against the live source. |

Red-flag words to check: "guarantee", "ensures", "will never", "always", "eliminates". Each needs a mechanism that is not the model, or it counts against this criterion.

### 4. Stakeholder constraint addressed

| Score | Anchor |
|---|---|
| 0 | No stakeholder, requirement or constraint named. |
| 1 | A generic one ("the business wants quality"). |
| 2 | A real constraint named (cost ceiling, SLA clause, data residency, approval rule) and not connected to the decision. |
| 3 | The decision is linked to at least one named constraint, and the ADR says whether the choice meets it. |
| 4 | The ADR finds where a constraint cannot be met as written (an unsupportable commitment, per mLO-3.9a) and proposes a clarification or architectural change. Names who decided or must approve. |
| 5 | As 4, and the ADR is readable by the stakeholder it names: a security, legal or operations reader can see what is promised, what is not, and what they must watch, without reading code. |

## Score sheet

| Criterion | Score 0 to 5 | Evidence (quote a line) |
|---|---|---|
| 1. Trade-off explicit | | |
| 2. Residual risk stated | | |
| 3. No false certainty | | |
| 4. Stakeholder constraint | | |
| **Average** | | |

Pass for a stand-alone ADR (for example `HW-3.9`) is an average of 3.0 or more with no criterion below 2. Where an ADR is a row in a project rubric, use the average as the row score: 0 to 2 is the low band, 3 is the competent band, 4 to 5 the production-grade band. The pass threshold of 3.0 for a stand-alone ADR is this file's working rule; the spec sets no number for it.

## Common failures to look for

- A decision with one option and a justification that restates the decision.
- A risk section that lists only what the design does well.
- A threshold given without why that number (faithfulness 0.8 is a choice, not a fact).
- A claim that a prompt instruction enforces a business rule. Authority belongs in code or settings.
- A stakeholder named in the context and absent from the decision.
- A learner's own ADR that never says who is accountable.

## Using it as the AI reviewer

Give the reviewer the ADR and the numbers or documents it cites. For every score of 4 or 5 it must quote the sentence that earns it. Ask it to list each absolute claim about model behavior and say what mechanism, if any, backs it. A reviewer that agrees with every claim in the ADR has not done the job; calibrate it against a deliberately weak ADR first (see the calibration guide in `assessments/judge/calibration.md`).

## Using it with a facilitator

Ask the learner one question per criterion. What would make you reverse this? What did you give up? What does this decision not guarantee? Who has to accept it? Four clear answers usually match a score of 4 or more on the page.
