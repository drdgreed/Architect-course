# Review-log rubric

Used by every lab and every production project. The review log is the learner's proof that a person read what Claude Code produced and answers for it (MLO-13, mLO-0.2d, mLO-3.9d). It is graded as part of each project's "Direction and review (Claude Code)" row (PP-1 and PP-2 spec rows; PP-3 spec 9.4, weight 5%) and as part of the HW-0.2 artifacts in SA-M0.

Anyone can apply it: you on your own log, the AI reviewer (MP-6) given the log plus the diff it describes, or a facilitator. Score the log, not the code. A log can score 5 on a project whose code has bugs, as long as the log found them.

## What the log must contain

The project templates (`projects/*/templates/review-log.md`, copied to `review-log.md` at the project root) fix the layout. Whatever the layout, a graded log answers three questions:

1. **What did the model get wrong, or what could it get wrong?** Findings from reading the diff, the tests and the generated prompts.
2. **What was left untested or unread?** The gaps the acceptance tests do not cover and the files nobody read.
3. **Who answers for it?** A named person with a role.

Minimum counts come from the project, not from this rubric. HW-0.2 and PP-1: at least 3 findings (spec 5 and M0.2). PP-2: at least 3 findings, and the template asks for at least one "changed" or "rejected". PP-3: the template asks for at least 8 findings, 3 plan-mode changes and 5 test gaps because it is the capstone and the review covers a much larger system (the PP-3 README and SPEC give the same reason); the spec says only "logged findings". A log under the minimum cannot score above 2 on criterion A.

## The four criteria

Score each 0 to 5. The log score is the plain average of the four (equal weight; the spec gives no weights inside this row). Map the average to the project row: 0 to 2 is the "accepted unread" band, 3 is "spec and tests; diff skimmed", 4 to 5 is the production-grade band. Round the average to the nearest whole number for the project row, and round down on a half.

### A. Findings: what the model got wrong

A finding is something wrong, missing, risky or unexplained that you caught by reading, with a place, evidence and a decision.

| Score | Anchor |
|---|---|
| 0 | No findings, or only "looks fine". |
| 1 | Findings named but vague ("some error handling is weak"). No file, no evidence, no decision. |
| 2 | Fewer findings than the project minimum, or the minimum met with every finding cosmetic (naming, style) or copied from a test failure the learner did not investigate. |
| 3 | Minimum met. Each finding has a location and a decision (fixed, accepted, deferred, rejected). Evidence is a sentence, not a command or diff. Mostly low severity. |
| 4 | Minimum met. Each finding cites evidence a reader can rerun or open (test name, command and output, diff lines, trace). At least one finding is a behavior defect, a safety gap or a spec ambiguity, and at least one ended in "changed" or "rejected". |
| 5 | As 4, and the findings cover the risky parts of this project (PP-1: citations, refusal, prompt-injection in documents, secrets; PP-2: write gate, planner validation, memory policy, HTTP handler; PP-3: gates, caps, checkpointing, output gating, tool scope). At least one finding came from a failure mode the learner predicted before running anything. Severity is stated and defensible. |

Evidence check for a 4 or 5: pick one finding and try to reproduce it. If you cannot, cap A at 3.

### B. Gaps: what was left untested or unread

| Score | Anchor |
|---|---|
| 0 | No section on gaps, or "everything was reviewed". |
| 1 | Generic caveat ("tests may not catch everything"). |
| 2 | One or two gaps named without saying what risk each leaves. |
| 3 | Lists files or behaviors not read and behaviors the acceptance tests do not check. Risk accepted is named for some. |
| 4 | Each gap names the risk accepted and why. The learner uses the project's own list of what its tests do not check (for example PP-3: thresholds against a real policy, whether the container really starts, patterns that miss a new phrasing) and adds at least one gap of their own. States whether Docker or a live-model run was actually done. |
| 5 | As 4, and each gap has a next step: how it would be closed, by whom, and what would reopen the decision. No gap is hidden by an unverified claim of success (HRN-05 style: "not tested" is acceptable, a blank is not). |

### C. Accountability: a named owner

| Score | Anchor |
|---|---|
| 0 | No owner. |
| 1 | A team, a role without a person, or "the AI". |
| 2 | A name with no role, or the owner field present but the sign-off statement missing. |
| 3 | A named person and role. A sign-off line. |
| 4 | Named person and role, and the log states which decisions that person owns (for example approving writes, accepting a deferred finding) and that they read the final diff. |
| 5 | As 4, and the log shows the owner's accountability being used: a deferred or accepted finding carries the owner's name and a revisit date, and a finding that needs someone else's decision (security, legal, DPO) names that person or role. In a solo exercise the learner may be the owner and says so, and still names who would approve in production. |

A model or tool is never an accountable owner. Cap C at 1.

### D. Direction: plan review and spec feedback

| Score | Anchor |
|---|---|
| 0 | No plan-mode transcript or reference. |
| 1 | Transcript linked, nothing said about it. |
| 2 | States that the plan was read. No change recorded. |
| 3 | Records what was changed or rejected in the plan, or which spec line was tightened, at least once. |
| 4 | Records changes at several stages, each with a reason, and records each time the output was wrong because the spec or `CLAUDE.md` was unclear, with the line changed. States the permission mode used and why. |
| 5 | As 4, and the learner shows the loop closed: after a spec or `CLAUDE.md` change the same mistake did not recur, with evidence. Permission rules match the work (for example no `bypassPermissions` outside an isolation boundary). |

## Score sheet (copy per log)

| Criterion | Score 0 to 5 | One-line evidence |
|---|---|---|
| A. Findings | | |
| B. Gaps | | |
| C. Accountability | | |
| D. Direction | | |
| **Average** | | |

## Using it as the AI reviewer

Give the reviewer the log, the diff or commit range, and the test output. Ask it to quote the evidence for each score and to attempt to reproduce one finding from the diff. Treat any score above 3 that lacks a quote as 3. Compare with the learner's own score. A gap of more than one point on any criterion is a prompt to reread the log, not a verdict.

## Using it with a facilitator

Spend ten minutes. Pick two findings and ask the learner to walk you through them live. Ask who would be called at 2 a.m. if the change misbehaved. Learners who read the code answer quickly. See `facilitator-guide.md`.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
