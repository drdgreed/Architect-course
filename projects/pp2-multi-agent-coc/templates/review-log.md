# Review log: PP-2

Save this as `review-log.md` at the project root. You write this log, not Claude Code: it records what you caught by reading, and the settings template denies Claude edits to it.

**Accountable owner:** <the named person who answers for this code>
**Reviewed:** <date> · **Commit or diff reviewed:** <hash or range>
**Permission mode used for each stage (plan, acceptEdits, other) and why:** <...>

Log what you found when you read the code Claude Code generated, not what you hoped to find. Record at least three findings. At least one should end in "changed" or "rejected": if every finding is "accepted", say under "What I did not review" how you know the review was real.

## Plan-mode review

Before approving each plan, what did you change or reject? At least three entries over the project.

| # | Stage | What the plan proposed | What you changed or rejected | Why |
|---|---|---|---|---|
| 1 | | | | |

## Findings

### F1 <short title>
**Where:** <file and function>
**Severity:** <high | medium | low>
**Evidence:** <what you saw or ran: a test, a diff line, a prompt, a trace>
**Decision:** <accepted | changed | rejected>
**Action:** <what you told Claude Code to do, or why you left it>

### F2 <short title>
**Where:**
**Severity:**
**Evidence:**
**Decision:**
**Action:**

### F3 <short title>
**Where:**
**Severity:**
**Evidence:**
**Decision:**
**Action:**

## What the acceptance tests do not check
Name at least five gaps, and for each the risk you accepted (for example: live model behaviour, whether the container really starts, whether the router misroutes a new phrasing, whether the approval token is handled safely by your reviewers, whether the memory policy catches a credential shape the tests do not use).

1.

## What I did not review
<files, paths or behaviours you did not read, and why>

## Spec and CLAUDE.md changes
Each time the output was wrong because `SPEC.md` or `CLAUDE.md` was unclear, record the line you changed.

| Date | What went wrong | Change made |
|---|---|---|
| | | |

## Sign-off
I read the diffs of the write gate, the planner and the HTTP handler, and I answer for what this log says: <name, role, date>
