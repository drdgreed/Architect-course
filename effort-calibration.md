# Effort Calibration Methodology (v0.2)

The hour figures in section 1 of the master course are expert priors. The total is 164 hours for the Core lane, the sum of 21 module estimates. They are not measurements. This file says how to replace them with measured time after a pilot: what to log, how to summarize it, and when a figure has earned a change. The pilot itself needs learners and has not run. What exists today is the method and the two scripts below.

## What the estimates assume

Section 1 gives one number per module. The milestone totals are the sums of those numbers.

| Milestone | Modules (hours) | Total |
|---|---|---|
| M0 Foundations | M0.1 7, M0.2 8 | 15 |
| M1 Retrieval and Grounding | M1.1 9, M1.2 8, M1.3 8, M1.4 10 | 35 |
| M2 Agentic Orchestration | M2.1 8, M2.2 8, M2.3 8, M2.4 9, M2.5 9, M2.6 6 | 48 |
| M3 Production Engineering | M3.1 10, M3.2 8, M3.3 8, M3.4 9, M3.5 7, M3.6 7, M3.7 7, M3.8 6, M3.9 4 | 66 |
| Core total | 21 modules | 164 |

Three things to keep in mind when reading a measurement against these numbers.

1. **Mini-projects and production projects are inside the module figures.** The milestone totals equal the sums of the module hours, so MP-1 to MP-6 and the PP work have no hours of their own. Log project time under its module, and tag it (see the log below) so it can also be reported on its own.
2. **Directing and reviewing replace much typing.** The course asks the learner to write specifications, plan with Claude Code, and review diffs. Time on task therefore splits differently from a course where the learner types the code. That is why the log records activity as well as module.
3. **Three lanes.** Core is the 164-hour spine. Stretch adds about 40 to 60 hours. Catch-up adds about 20 to 30 hours on M0 and M1. Stretch learners may test out of M0 through the M0 challenge set (`SA-M0`); a learner who tests out logs the test, not the M0 lessons, and is reported as "tested out" for M0.

## Pilot size and exit criteria

These come from item E1 of `docs/SMOKE-TEST.md`: a pilot with at least three learners completes M0 to PP-1.

**Size.** Three learners is the floor for E1. If you can recruit more, take more; eight or more allows quartiles. With three, aim for one learner per lane (Core, Stretch, Catch-up). If you cannot, say which lanes are missing.

**What "completes M0 to PP-1" means.** For each learner: M0 done or tested out through `SA-M0`; modules M1.1 to M1.4 done; the PP-1 acceptance pack passing; the PP-1 rubric scored by a person. The pilot covers 50 of the 164 hours (M0 15, M1 35). It says nothing measured about M2 or M3.

**Exit criteria.** The pilot is finished, and E1 can be ticked, when all of these hold.

1. At least three learners meet the completion test above, each with a time log that covers at least 90 percent of their working sessions (the learner's own count of sessions against sessions logged).
2. Every module from M0.1 to M1.4 has at least three logged completions, except M0 for a learner who tested out.
3. The results table (see "Computing and reporting") is filled in, with `n` shown beside every figure.
4. Each re-baseline decision from the rule below is recorded: re-baselined, kept, or held for a larger pilot, with the reason.
5. The estimates for M2 and M3 are marked "prior, not measured" in section 1. They stay that way until a pilot covers them.
6. Evidence is attached to E1: the log files, the results table, the date, and who ran it.

Do not tick E1 on a partial pilot. If a learner drops out, the drop-off point is itself a result; record the last active lesson and the reason in the learner's own words, then recruit a replacement.

## What to record

Record two kinds of data: a time log kept as the learner works, and a few facts per module captured at its end.

### Time-on-task log

One line per change of activity. The learner runs `track.py` (below) when they switch. There are six activities, chosen so that the course's central claim, that directing and reviewing replace typing, can be tested.

| Activity | What counts | Examples |
|---|---|---|
| `directing` | The learner is steering Claude Code or writing for it | Writing a spec, an acceptance test or a `CLAUDE.md` section; planning in plan mode; writing the next prompt; choosing a permission mode |
| `reviewing` | The learner is judging what was produced | Reading a diff; running the tests and reading the result; writing an entry in the review log; checking a claim against the documentation |
| `waiting` | The learner is idle because the machine is working | A long generation, a test or eval run, a container build. If the learner reads something useful meanwhile, log that as `reading` |
| `debugging` | The learner is finding out why something fails | Reading a trace; narrowing a failing test; deciding whether the fault is the spec, the generated code or the environment. Count time spent getting an unfamiliar tool or environment to work here too |
| `reading` | Lessons, labs' background text, linked documentation | The lesson text; the official page a lab points to |
| `other` | Course work that fits none of the above, including quizzes and the project write-ups | A formative quiz; the ADR; the stakeholder handoff |

Rules for the learner.

- Start a segment when you start work, switch when the activity changes, and stop when you leave.
- Judge `directing` against `reviewing` by what you are doing in the moment. Reading Claude Code's plan before approving it is `reviewing`. Rewriting the spec because of what the plan showed is `directing`.
- Do not log breaks, meals or unrelated work. A segment longer than 90 minutes is cut to 90 minutes by the summary script and flagged, because a forgotten stop is the commonest error.
- The clock runs only while you work on the module named. Gaps between sessions are not logged.

### Per-module facts

At the end of each module the learner adds one line to a sheet (a CSV is fine) with these columns. The sheet is the learner's own, identified only by a code such as `L01`; no names.

| Column | Meaning |
|---|---|
| `learner` | Code, for example `L01` |
| `lane` | `core`, `stretch` or `catch-up` |
| `module` | For example `M1.3`; for lane work, the lane unit, for example `CU-1.4` or `ST-2.2` (see "Logging lane time") |
| `project_hours` | Hours of the module's total spent on its mini-project or production project, if any |
| `attempts_to_pass` | Attempts at the module's graded item (`SA`, `MP` or `PP` acceptance pack) before it passed |
| `first_attempt_score` | The first-attempt score from `assessments/autograde.py`, if the module has a quiz |
| `usd_spent` | Spend for the module, read from the learner's usage view and the Anthropic console |
| `model_tier` | The tier the learner built with |
| `prior_experience` | One of `none`, `some`, `strong` for the module's topic, self-reported before starting |
| `stalled_on` | Free text: where the learner got stuck, or blank |

A learner's profile (years of engineering, Python experience, prior Claude Code use) is collected once and held under the same code.

### The log tool

Save this as `track.py` in a folder the learner keeps. It writes a JSON line per event to `effort-log-<LEARNER>.jsonl`. Python 3.9, standard library only. It was checked for argument handling and for the line format; it has not been used by a real learner.

```python
"""track.py: time-on-task log for the effort pilot. Python 3.9, standard library only.

  python3 track.py start M1.3 directing      begin an activity (closes the previous one)
  python3 track.py stop                      end the current activity
  python3 track.py note M1.3 "text"          free-text note, no time effect

Activities: directing, reviewing, waiting, debugging, reading, other.
The log is one JSON object per line in ./effort-log-<LEARNER>.jsonl (set LEARNER, for example L01).
"""
import json
import os
import sys
import time

ACTIVITIES = ("directing", "reviewing", "waiting", "debugging", "reading", "other")
LEARNER = os.environ.get("LEARNER", "")


def emit(path, record):
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")


def main(argv):
    if not LEARNER:
        print("Set LEARNER first, for example: export LEARNER=L01")
        return 2
    path = "effort-log-%s.jsonl" % LEARNER
    cmd = argv[1] if len(argv) > 1 else ""
    now = int(time.time())
    if cmd == "start" and len(argv) == 4 and argv[3] in ACTIVITIES:
        emit(path, {"ev": "start", "module": argv[2], "activity": argv[3], "ts": now})
    elif cmd == "stop" and len(argv) == 2:
        emit(path, {"ev": "stop", "ts": now})
    elif cmd == "note" and len(argv) == 4:
        emit(path, {"ev": "note", "module": argv[2], "text": argv[3], "ts": now})
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

## Computing and reporting

Run the summary script over every learner's log. The script pairs each segment with the next one, caps a long segment at 90 minutes and says so, and prints two tables: hours per module with minimum, median and maximum (plus p25 and p75 once there are eight learners), and the median hours per activity.

```python
"""summarize.py: turn effort-log-*.jsonl files into per-module hours. Python 3.9, standard library only.

  python3 summarize.py effort-log-L01.jsonl effort-log-L02.jsonl effort-log-L03.jsonl

A segment runs from a start to the next start or stop. A segment longer than IDLE_CAP_MIN
minutes is cut to that cap and counted as idle, so a forgotten stop does not inflate a module.
"""
import json
import statistics
import sys
from collections import defaultdict

IDLE_CAP_MIN = 90


def segments(path):
    """Yield (module, activity, minutes, capped) for one learner's log."""
    cur = None
    with open(path) as f:
        events = [json.loads(line) for line in f if line.strip()]
    events.sort(key=lambda e: e["ts"])
    for e in events + [{"ev": "end", "ts": None}]:
        if cur is not None and e["ev"] in ("start", "stop"):
            minutes = (e["ts"] - cur["ts"]) / 60.0
            capped = minutes > IDLE_CAP_MIN
            yield cur["module"], cur["activity"], min(minutes, IDLE_CAP_MIN), capped
            cur = None
        if e["ev"] == "start":
            cur = e


def spread(values):
    values = sorted(values)
    out = {"n": len(values), "min": values[0], "median": statistics.median(values), "max": values[-1]}
    if len(values) >= 8:  # quartiles mean little below eight learners
        q = statistics.quantiles(values, n=4, method="inclusive")
        out["p25"], out["p75"] = q[0], q[2]
    return out


def main(paths):
    per = defaultdict(lambda: defaultdict(float))       # (learner, module) -> activity -> hours
    capped = defaultdict(int)
    for p in paths:
        learner = p.replace("effort-log-", "").replace(".jsonl", "")
        for module, activity, minutes, was_capped in segments(p):
            per[(learner, module)][activity] += minutes / 60.0
            capped[learner] += int(was_capped)
    modules = sorted({m for (_, m) in per}, key=lambda m: [int(x) for x in m.replace("M", "").split(".") if x.isdigit()])
    print("module,n,min_h,median_h,max_h,directing_reviewing_share_median")
    for m in modules:
        totals = [sum(a.values()) for (l, mm), a in per.items() if mm == m]
        shares = [(a["directing"] + a["reviewing"]) / sum(a.values()) for (l, mm), a in per.items() if mm == m and sum(a.values())]
        s = spread(totals)
        extra = "  # p25 %.1f, p75 %.1f" % (s["p25"], s["p75"]) if "p25" in s else ""
        print("%s,%d,%.1f,%.1f,%.1f,%.2f%s" % (m, s["n"], s["min"], s["median"], s["max"], statistics.median(shares), extra))
    print("module,activity,median_h")
    for m in modules:
        for act in ("directing", "reviewing", "waiting", "debugging", "reading", "other"):
            hours = [a.get(act, 0.0) for (l, mm), a in per.items() if mm == m]
            print("%s,%s,%.1f" % (m, act, statistics.median(hours)))
    for learner, n in sorted(capped.items()):
        if n:
            print("# %s: %d segment(s) cut at %d minutes; check for a forgotten stop" % (learner, n, IDLE_CAP_MIN))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if len(sys.argv) > 1 else print(__doc__) or 2)
```

Use of the output:

```
python3 summarize.py effort-log-L01.jsonl effort-log-L02.jsonl effort-log-L03.jsonl
```

The script was run on a small synthetic log of three learners to check that it parses, pairs segments and prints; the numbers it printed are not course data.

### How to compute

- **Unit of analysis.** The learner-module total: all segments for one learner on one module, in hours. A module's figure is then taken across learners.
- **Median and range, not the mean.** Self-paced time varies by a factor of two to four across learners, and one slow learner moves a mean a long way. Report the median and the minimum and maximum.
- **Below eight learners, no quartiles.** With three learners a 25th or 75th percentile is an interpolation between two points and says nothing. Show min, median, max. With eight or more learners the script adds p25 and p75 and you may report the middle half.
- **By lane.** Report each lane on its own. A lane with one learner gets a single value, labelled `n=1`, and is not called a median. Do not pool lanes to reach a larger `n`.
- **Directing and reviewing share.** For each module, compute `(directing + reviewing) / total` per learner and take the median. Report the median hours of each of the six activities beside it. Read the shares as describing this pilot only.
- **Waiting and debugging.** Report them as their own columns. A module with a high debugging share usually means a gap in the lesson, the environment or the spec; a high waiting share usually means a slow lab, which is a cost or design problem, not a learning one.
- **Outliers.** Never drop a learner's time. If one learner is far outside the others, show the figure with and without that learner and give the reason if the learner supplied one.

### How to report

Publish one table per milestone in this form, and keep the prior beside the measurement.

| Module | Prior (h) | Lane | n | Min | Median | Max | Directing + reviewing share | Waiting | Debugging | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| M1.3 | 8 | core | 3 | | | | | | | |

Add a header line: "Measured on N=__ learners, __ to __ (dates), lanes present: __, tier used: __." Also report, separately: attempts to pass for every `SA`, `MP` and `PP` (median and maximum), the drop-off points, and total spend per learner against the PP-1 suggested cap.

## When to re-baseline

These are working rules, set before any data exists and not derived from it. Revisit them after the first pilot; say so in the report.

**Module rule.** Re-baseline a module's figure when both hold:

1. The pilot median for the Core lane differs from the prior by more than 25 percent, and
2. With three or more Core learners, all of them sit on the same side of the prior; with fewer than three, hold the figure and record the single observation.

When both hold, replace the prior with the median and show the range: "9 h (7 to 12 h), N=4, pilot of 2026-12". Round to the nearest half hour.

**Milestone rule.** Re-baseline a milestone total when the sum of its modules' pilot medians differs from the prior total by more than 15 percent, even if no single module met the module rule. Small shifts in many modules add up.

**Course total.** The 164-hour figure changes only for milestones that have been measured. State it as a sum of measured and unmeasured parts: for example, "50 h measured (M0 and M1, N=3) plus 114 h prior (M2 and M3)". Do not scale the unmeasured modules by the measured ratio; M1 is not evidence for M3.

**Variance flag.** Flag a module "high-variance, needs scaffolding" when its maximum is more than twice its minimum across Core learners. Flag a graded item "difficulty spike, revisit content" when its median attempts to pass is above two.

**Lane add-ons.** The Stretch (40 to 60 h) and Catch-up (20 to 30 h) figures are re-baselined by the same rules, using the lane's own learners. With no learner in a lane the figure stays a prior.

**Logging lane time.** Log lane work separately from Core, never inside a Core module's hours, so the Core figures stay comparable (decision D15). Set `lane` to `catch-up` or `stretch` and `module` to the unit you worked on: a primer (`CU-1.4`), a diagnostic (`CU-M1-diag`), a hint-ladder session (`CU-M1-ladder`), a challenge (`ST-2.2`) or the M0 test-out (`ST-M0`). Use the same activity codes and segment rules as for Core. If a Stretch challenge replaces a Core module through the M0 test-out, log the test and report M0 as "tested out". Lane files are in `lessons/lanes/`; their stated hours are the priors to compare against (Catch-up 13, 11.5, 7.5 and 7.25 for M0 to M3; Stretch about 2, 11, 14, 12 and 10 for M0, M1, M2, M3 and PP-3). The pilot also settles how Stretch credit counts toward Distinction, which the spec does not define.

**Directing share.** The course claims that directing and reviewing replace much typing. If the pilot's median directing-plus-reviewing share is below 40 percent in M1, record that the claim is not supported by the pilot and say what the time went to instead; do not edit the claim away without the data.

**After any change.** Update section 1 of the master course and the milestone totals, record the change in the change log with the pilot's date and N, and update `docs/SMOKE-TEST.md` item E1 with the evidence.

## Evidence template for E1

| Field | Entry |
|---|---|
| Item | E1 |
| Command | `python3 summarize.py effort-log-L01.jsonl effort-log-L02.jsonl effort-log-L03.jsonl` |
| Output excerpt | the two tables, pasted |
| Learners (codes), lanes, dates | |
| Completion test met (yes or no, per learner) | |
| Log coverage per learner | |
| Re-baseline decisions | |
| Date and who ran it | |

## Scope

This file is the method. It becomes a result only when a real pilot supplies numbers. Until then every hour figure in section 1 remains an estimate, as section 1 says.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
