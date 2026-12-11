# Review log: PP-3

Save this as `review-log.md` at the project root. You write this log, not Claude Code: it records what you caught by reading, so the settings template denies Claude edits to it.

Graded under "Direction & review (Claude Code)". Record what you found when you read what Claude Code produced, not what you hoped it did.

**Accountable owner (a named person and role):**
**Date range of the work:**
**Commit or diff reviewed (hash or range):**
**Claude Code permission mode used for each stage (plan, acceptEdits, other) and why:**

**Why the minimums are higher than in PP-1 and PP-2.** PP-1 and PP-2 ask for at least 3 findings. This is the capstone: it has eleven subsystems and about twenty modules, and a reviewer who reads that much finds more, so the log asks for at least 8 findings, 3 plan-mode entries and 5 test gaps. A short log here means a part of the build went unread.

## Plan-mode review

Before approving each plan, what did you change or reject? At least three entries over the project.

| # | Stage | What the plan proposed | What you changed or rejected | Why |
|---|---|---|---|---|
| 1 | | | | |

## Diff review findings

At least eight findings across the project. A finding is something wrong, missing, risky or unexplained that you caught by reading the diff or the tests. "Looks fine" is not a finding. At least one should end in a change or a rejection. If every finding is "accepted", say under "What I did not review" how you know the review was real.

| # | File and area | Finding | Severity (blocker, should fix, note) | Evidence (test, diff line, trace) | Decision (accepted, changed, rejected) | Action taken |
|---|---|---|---|---|---|---|
| 1 | | | | | | |

## What the acceptance tests do not check

Name at least five gaps (for example, whether the thresholds match your real policy, whether the container really runs, whether the pattern lists catch a new phrasing), and for each the risk you accepted.

1.

## What I did not review

Files, paths or behaviours you did not read, and why. Say whether Docker or a live-model run was actually done.

## Spec and CLAUDE.md changes

Each time the output was wrong because the spec or CLAUDE.md was unclear, record the line you changed.

| Date | What went wrong | Change made |
|---|---|---|
| | | |

## Cost record

Model tier used for building, tokens or dollars spent, and whether you stayed under your spend cap.

## Sign-off

I read the final diff and I accept accountability for what ships.

Name and role:
Date:
