# Lanes: Catch-up and Stretch

**Lane:** Catch-up and Stretch (guide to both) | **Milestone:** 0 to 3, and Project PP-3
**Effort:** about 88 hours if every file were done (Catch-up 39.25, Stretch 49); no learner does both in full | **Spec version:** 0.2

Core is the spine of the course and everyone does it. The two lanes sit beside it. Catch-up gives newer engineers an on-ramp to the Core labs. Stretch gives strong engineers harder variants and Distinction evidence. Neither lane replaces a Core lesson, lab, gate or project.

## Objectives

This page lets you pick a lane, budget the hours, and run a lane pack. Each lane file carries its own objectives (`cLO-` and `sLO-` ids).

## Diagnostic and test-out: how to choose a lane

Start with the lane that matches where you are today. You can switch at any milestone.

1. **Unsure about Git, a terminal, HTTP or JSON?** Open `catch-up/CU-M0.md` and take its 10-item diagnostic (0.5h). It sends you to the primers for the items you missed. A score of 9 or 10 means skip the lane.
2. **Confident and want to skip Milestone 0?** Do the test-out in `stretch/ST-M0.md` (about 2h: three small builds and a review). If the pack is green and your review log meets its bar, sit the `SA-M0` quiz and do `HW-0.2`. Pass both and you may start M1. The challenge set is a readiness check, not a replacement for `SA-M0`.
3. **Starting each later milestone**, take the diagnostic in `CU-M1.md`, `CU-M2.md` or `CU-M3.md` if the milestone's topics are new to you. Each is 0.5h and ends in a table that names the primers to do.
4. **Finished a Core module or project and want more?** Pick a challenge from `ST-M1.md`, `ST-M2.md`, `ST-M3.md` or `ST-PP3.md`. Each names the Core objectives it deepens and its prerequisites.

You can use Catch-up for one milestone and Stretch for another.

## Hours

All figures are estimates taken from the lane files. Nothing has been timed with a learner yet (see `effort-calibration.md`). Lane time is on top of Core, and no Core hour figure changes.

| File | What it holds | Stated hours |
|---|---|---|
| `catch-up/CU-M0.md` | Diagnostic, primers CU-0.1 to CU-0.6, hint ladder, ready check | 13 |
| `catch-up/CU-M1.md` | Diagnostic, primers CU-1.1 to CU-1.6, hint ladder | about 11.5 |
| `catch-up/CU-M2.md` | Diagnostic, primers CU-2.1 to CU-2.6, hint ladder | about 7.5 |
| `catch-up/CU-M3.md` | Diagnostic, primers CU-3.1 to CU-3.5, hint ladder | about 7.25 |
| **Catch-up total** | M0 and M1 alone: 24.5 (the spec budgets about 20 to 30); all four: 39.25 | |
| `stretch/ST-M0.md` | Test-out: ST-0.1 to ST-0.3 and a review | about 2 |
| `stretch/ST-M1.md` | ST-1.1 to ST-1.4 | about 11 |
| `stretch/ST-M2.md` | ST-2.1 to ST-2.4 | about 14 |
| `stretch/ST-M3.md` | ST-3.1 to ST-3.3 | about 12 |
| `stretch/ST-PP3.md` | ST-PP3.1 to ST-PP3.4 (the PP-3 Distinction) | about 10 |
| **Stretch total** | all five files: 49 (the spec budgets about 40 to 60) | |

The hint ladders and glossaries carry no hours. A learner is not expected to do every primer: the diagnostic tells you which to skip. The Catch-up allowance in the spec covers M0 and M1; the M2 and M3 files add about 14.75 hours beyond it, and the spec section on lanes says so.

## How lanes relate to the gates

- **Lanes never replace a Core gate.** `SA-M0` to `SA-M3`, the mini-projects, the three production projects and their rubrics apply to every lane. Catch-up work is not graded and earns no credit.
- **Stretch credit is evidence for Distinction.** PP-3 Distinction is 90 percent or more of the rubric (spec section 9.4). Each Stretch challenge has a Distinction rubric of its own, and each file maps its challenges to the rubric rows they support.
- **The spec defines no conversion from Stretch challenges to Distinction points.** It lists Stretch items for Distinction and gives no formula that turns them into rubric score. The thresholds inside the Stretch files (for example, credit at 8 of 12 per challenge in `ST-M2.md`) are proposals. The pilot will settle how Stretch evidence counts, and until then your instructor decides. Ask before you start.
- Stretch work never lowers the pass bar for Core, and a Stretch result cannot offset a failed Core gate.

## Layout and how to run a pack

```
lessons/lanes/
  README.md                this page
  catch-up/
    CU-M0.md ... CU-M3.md  one lane file per milestone
    packs/cu_m0 ... cu_m3/
  stretch/
    ST-M0.md ... ST-M3.md, ST-PP3.md
    packs/st_m0, st_m1, st_m2 (one folder per challenge), st_m3, st_pp3/
```

Each pack folder holds `conftest.py`, offline `test_*.py` files and a `reference/` folder with the instructor solution. Do not open `reference/` before you have tried the work. Packs need Python 3.9 or later and `pytest`, with no network and no key.

Copy the pack folder without `reference/` into a working folder, put your own file beside the tests, and run:

```bash
LAB_DIR=. python3 -m pytest -q -p no:cacheprovider
```

Maintainers check a pack against the solution with `LAB_DIR=reference` instead. In `st_m2/` each challenge has its own sub-folder, so run from the challenge folder named in `ST-M2.md`.

## What is in each file

- **Catch-up files:** who should use it, a 10-item diagnostic with an answer key in a collapsed block and a table that sends you to primers, four to six primers (plain-words concept, worked example, one or two micro-exercises with acceptance tests), a hint ladder per Core lab (nudge, pointer, near-answer), a short glossary and Sources. IDs are `CU-<n>.<k>` and `cLO-<n>.<k>`.
- **Stretch files:** for each challenge the Core objectives it deepens, effort, prerequisites, a scenario, the spec to give Claude Code, an acceptance-test pack, what to review in a graded `review-log.md`, a Distinction rubric, a reading list and Sources. IDs are `ST-<n>.<k>`, `ST-PP3.<k>` and `sLO-<n>.<k>`.
- Core lessons and project READMEs carry one-line pointers into these files. They do not repeat lane content.

## Status and honesty

Nothing in the lanes has been run against a live model or a live Claude Code session. Packs use fakes and scripted clients, and any optional live step names a suggested spend cap and is untested. The reference packs pass offline on Python 3.9 (CU-M0 98, CU-M1 112, CU-M2 73, CU-M3 78, ST-M0 35, ST-M1 111, ST-M2 213 with 3 skipped loopback tests, ST-M3 229, ST-PP3 344); the hours are priors, not measurements. Several reading-list entries are marked UNVERIFIED in their files because the source could not be checked, and Claude facts come from the Core lessons' Sources tables. An independent human review of the lane content has not happened. `docs/SMOKE-TEST.md` is the list of what is still unproven.

## Sources

The spec (`docs/Agentic-Architecture-Master-Course.md`, sections 0.2, 0.6, 1 and 9.4), the lane files named above, `effort-calibration.md` and `docs/DECISIONS.md` (D15). This page states no Claude fact of its own.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*
