# ST-M0 — Foundations Challenge Set (Stretch test-out)

**Lane:** Stretch | **Milestone:** 0 | **Challenges:** ST-0.1 to ST-0.3 plus a short review
**Effort:** about 2h in total (ST-0.1 0.5h, ST-0.2 0.5h, ST-0.3 0.6h, review 0.4h) | **Supports:** the `SA-M0` foundations gate
**Spec version:** 0.2 | **Pack:** `lessons/lanes/stretch/packs/st_m0/` (83 offline tests)

---

## Who this is for and what it does

You have shipped software and used LLM APIs. Milestone 0 (about 15 hours) may repeat what you know. This set is a two-hour way to find out. You direct Claude Code through three small builds, you review what it wrote, and the provided tests say whether you have the Foundations skills the rest of the course assumes.

**What it does not do.** The Foundations gate is `SA-M0`, and the spec defines it as a 20-item auto-graded quiz (M0.1 and M0.2 content) at 80 percent or more, plus the `HW-0.2` artifacts passing their acceptance tests. Nothing in this file replaces either half. The challenge set is a readiness check: it tells you whether to sit `SA-M0` now. It does not use items from the quiz bank and it does not preview them.

**The route.**

1. Do ST-0.1 to ST-0.3 and the review below (about 2 hours).
2. If the pack is green and your review log meets the bar, sit the quiz: `python3 assessments/autograde.py --draw SA-M0 --out draw.json`, answer, then grade with `--draw-file draw.json` (see `assessments/README.md`, section 2).
3. Do `HW-0.2` (`extract_contact`, your spec, your plan, a review log with at least 3 findings, a green test run). It is part of the gate and is not optional.
4. Pass the quiz at 80 percent (16 of 20) and `HW-0.2` is green: you may skip the M0 content and start M1. If the quiz comes back under 80 percent, the `review` lines name the lesson sections to reread. Do those sections, not all of M0.

If the challenge set goes badly, that is information, not failure. Take the Core M0 lessons, and use the Catch-up lane if the gaps are about Git, HTTP or JSON.

## Objectives

| ID | Objective | Core objective it checks |
|----|-----------|--------------------------|
| `sLO-0.1` | Read Messages API results correctly: classify every `stop_reason`, total the usage and cost without assuming a price, and model what a stateless conversation costs. | `mLO-0.1a`, `mLO-0.1c` |
| `sLO-0.2` | Audit a Claude Code permission policy: find over-broad allows, dead rules, missing secret denies and unsafe modes, using the deny, ask, allow order. | `mLO-0.2c` |
| `sLO-0.3` | Judge a test suite by what it can catch: write checks that pass the real code and kill planted faults, without failing on harmless changes. | `mLO-0.2b`, `mLO-0.2d` |
| `sLO-0.4` | Review generated code with evidence and name who answers for it. | `mLO-0.2d` |

## Prerequisites

- Python 3.9 or later and `pytest`. No API key and no network are needed for any task.
- Claude Code installed and signed in, as in M0.1 and M0.2. If you cannot do that yet, you are in the wrong lane.
- Cost: Claude Code use only. Three small builds are about one session; the published average is about $13 per active day, so plan for under $5 ([costs](https://code.claude.com/docs/en/costs)). If you pay through a Console account, set a Console limit of $10 for this set; on a company seat there is no Console limit to set, so watch `/usage`.

## How to run the pack

Copy `packs/st_m0/` (without `reference/`) into a working folder next to your own files. Your files go beside the tests:

```bash
LAB_DIR=. python3 -m pytest -q -p no:cacheprovider
```

The reference solution in `reference/` is for instructors. Do not open it before you submit.

Work method for all three tasks: plan mode first (`claude --permission-mode plan` or Shift+Tab), read the plan, approve it, then let Claude Code implement against the tests. Do not use `bypassPermissions`. The task specs below are what you paste or adapt.

---

## ST-0.1 — A run ledger and a conversation cost model (0.5h)

**Deepens:** `mLO-0.1a`, `mLO-0.1c`. **Scenario.** A teammate's script makes 40 Messages API calls overnight and prints one number, the cost. Some calls were cut off, one was refused, and nobody knows what the number leaves out. You need a ledger that says what happened to every call, and a model of why a long chat costs more than people expect.

**Spec to give Claude Code**

```text
Create run_ledger.py (standard library only, no network).

summarize_run(responses, price_in_per_mtok, price_out_per_mtok, price_cache_read_per_mtok=None,
              price_cache_write_per_mtok=None) -> dict
  Each response has .stop_reason and .usage (with .input_tokens and .output_tokens), or usage may be None.
  Return: calls, input_tokens, output_tokens, cost_usd, and lists of response indexes under
  ok (end_turn, stop_sequence), truncated (max_tokens, model_context_window_exceeded), refused (refusal),
  unfinished (tool_use, pause_turn), unknown (anything else, including None) and missing_usage.
  A response with no usage counts as zero tokens and is listed under missing_usage; so does a usage count that
  is negative, NaN, a bool or not a number. The prices are arguments; do not hard-code a price, and refuse a price
  that is negative, NaN, infinite or a bool (ValueError). Cache tokens (usage.cache_read_input_tokens and
  usage.cache_creation_input_tokens) are returned as cache_read_tokens and cache_creation_tokens, priced only when
  the cache price is given; otherwise cache_tokens_unpriced says how many were left out and cost_is_floor is True
  (it is also True when any usage is missing). max_turns_within_budget refuses a NaN, negative or infinite budget.

conversation_cost(user_tokens, reply_tokens, turns, system_tokens, price_in_per_mtok, price_out_per_mtok)
  The API keeps no state, so every turn resends the system prompt and the whole history. Turn n sends
  system + n user messages + (n-1) replies and receives one reply. Return input_tokens, output_tokens, cost_usd.
  Raise ValueError on a negative count. Zero turns cost nothing.

max_turns_within_budget(budget_usd, user_tokens, reply_tokens, system_tokens, price_in_per_mtok, price_out_per_mtok)
  The largest number of turns whose total cost is at or under the budget; 0 if even one turn is too dear.

Definition of done: test_t1_run_ledger.py passes (21 tests counting parameters).
```

**Acceptance tests (provided):** `test_t1_run_ledger.py`. The stop-reason values are the documented ones ([handling stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)).

**Review (graded, goes in the review log):** does the generated code compute the history cost as a loop, as a formula or as `turns * (s + u + r)`? Does a truncated reply still count its output tokens? What does it do with a stop reason that did not exist when it was written?

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

---

## ST-0.2 — A permission-policy audit (0.5h)

**Deepens:** `mLO-0.2c`. **Scenario.** A new team member sends you a `.claude/settings.json` and asks whether it is safe to merge. You want a function that says what is wrong, so the answer does not depend on who reads it that day.

**Spec to give Claude Code**

```text
Create policy_audit.py (standard library only).

audit_settings(settings, isolated=False) -> list of findings, each {"code", "rule", "message"}, sorted by (code, rule).
settings is a dict shaped like Claude Code settings: permissions.allow, permissions.deny, permissions.defaultMode.
Missing keys mean empty. Codes:
  BROAD_ALLOW        an allow rule that is a bare tool name (Bash, Edit) or has a pattern that matches everything ("*", ":*", "**", "**/*", "./**")
  ALLOW_SHADOWED     an allow rule of the same tool that a deny rule already covers: the deny is identical, or it ends in
                     " *" or ":*" and the allow's literal command is that prefix or starts with it followed by a space.
                     A deny that is a bare tool name or a match-everything pattern covers every allow of that tool.
                     Deny rules are checked first, so the allow never applies.
  SECRET_NOT_DENIED  no deny rule of the form Read(<something containing .env>)
  BYPASS_MODE        defaultMode is bypassPermissions and isolated is False
  UNKNOWN_MODE       defaultMode is set to something that is not default, acceptEdits, plan, auto, dontAsk or bypassPermissions
  INVALID_RULE       an allow or deny entry that is not a string, or does not read as Tool or Tool(pattern); or settings or permissions that are not an object, or allow or deny that is not a list; report it, do not crash. A deny of bare `Read`, or of a pattern that matches everything, covers `.env`; `Read(./.environment-notes.md)` does not
A clean policy returns []. Document in the module docstring that this is a teaching model, not the real matcher.

Definition of done: test_t2_policy_audit.py passes (38 tests counting parameters).
```

**Acceptance tests (provided):** `test_t2_policy_audit.py`. Rule order and modes come from the [permissions](https://code.claude.com/docs/en/permissions) and [permission modes](https://code.claude.com/docs/en/permission-modes) pages, as taught in M0.2 Segment 3.

**Review (graded):** find one case the audit misses that the real matcher would treat differently. Argument-matching on shell commands is fragile; the permissions page says so. Name a command shape the model does not handle, and say what you would add (a sandbox, a hook, a deny on the tool) rather than another pattern.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

---

## ST-0.3 — Kill the mutants (0.6h)

**Deepens:** `mLO-0.2b`, `mLO-0.2d`. **Scenario.** Claude Code gave you a late-fee function and a green test run. Generated tests pass the code they came with, so a green run proves little. Your job is to write checks that would fail if someone broke the function, and to say which breakages no check can catch.

The target is `late_fee_target.py` (provided; read the rule at the top). The pack holds the real function, nine planted faults (mutants) and two changes that do not alter behaviour.

**Spec to give Claude Code**

```text
Create my_late_fee_checks.py. It holds functions named check_<what>, each taking one argument, the function under
test, and asserting on it. Rule for late_fee(balance_cents, days_late) is in late_fee_target.py.
Your checks must: pass on the real function; fail (any exception, including pytest.raises misses) on every real mutant
listed in late_fee_target.MUTANTS; and not fail on the changes listed in late_fee_target.EQUIVALENT.
Write at least 6 small checks. One boundary or rule per check. Do not import the mutants.
Definition of done: test_t3_mutants.py passes.
```

**Acceptance tests (provided):** `test_t3_mutants.py` (7 tests). Three of them check the harness itself, so a weak check set cannot slip through by accident.

**Steps**

1. Before you ask Claude Code, read the rule and write down in two lines which boundaries you expect to matter.
2. Plan mode, then implement. Run the pack.
3. For each mutant that survived on the first run, write one line in your review log: which check was missing.
4. For each of the two behaviour-preserving changes, explain in one sentence why no check can or should fail it.

**Review (graded):** log at least 3 findings about what Claude Code produced, such as checks that assert on the wrong boundary, checks that duplicate each other, a check that passes for the wrong reason (for example `pytest.raises(Exception)` that would also catch a typo), or a check that only passes because it uses the same arithmetic as the code it checks.

*The answer key for this block is held back in the learner edition. Do the task first. Your instructor can share the key, and the item banks are graded with `assessments/autograde.py`.*

---

## Review and proficiency check (0.4h)

Keep one `review-log.md` for the three tasks, in the format from M0.2 Segment 4 and the sample in `lessons/m0_2/sample_review_log.md`: `## Finding N` blocks with `Category`, `Where`, `Evidence`, `Action`, and an `## Accountability` block with a human owner, `Tests run`, and `Diff read: yes`.

**Bar for the review.** At least 5 findings across the three tasks, with at least one in each task; at least two of category `wrong` or `untested`; every finding with evidence you ran, not an opinion; a named human owner. Score it with `assessments/rubrics/review-log-rubric.md`. A reviewer, or you with the rubric, should reach at least a 3 on each row.

**Proficiency check (pass if all hold).**

| Check | How it is graded |
|-------|------------------|
| ST-0.1 pack green | `LAB_DIR=. python3 -m pytest -q test_t1_run_ledger.py` shows 10 passed |
| ST-0.2 pack green | 17 passed |
| ST-0.3 pack green | 8 passed, and your one-line notes name the missing check for each first-run survivor |
| Review log | the bar above, scored with the review-log rubric |
| Direction | you used plan mode and read the plan before approving it (state one thing you changed in the plan, or why you changed nothing) |

When all five hold, go to the route at the top of this file: sit the `SA-M0` quiz, then `HW-0.2`.

## Distinction evidence (optional)

Credit beyond the Core gate. Ask a reviewer to score each line; the lane keeps no numeric mark for M0, so this is a record, not a gate.

| Evidence | What earns it |
|----------|---------------|
| Fault you found that the pack did not plant | A real defect in a generated file, shown with a failing input, that no provided test covers. |
| A tighter policy audit | A new finding code with tests you wrote, and a stated false-positive case. |
| A mutant of your own | One more mutant in `late_fee_target.py`'s style that your checks kill and the reference checks miss, with the check that kills it. |
| Cost honesty | Your ledger run against a real 10-call script, with the cost compared to `/usage` or whatever usage page you have access to, and the gap explained. |

## Sources

| Claim | Official source | Checked |
|---|---|---|
| `stop_reason` values and handling (`end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal`, `model_context_window_exceeded`) | https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons (as sourced in `lessons/M0.1-llm-mental-model.md`) | 2026-12-09 |
| Rule order deny, ask, allow; first match; argument-matching fragility; `Read(./.env)` | https://code.claude.com/docs/en/permissions (as sourced in `lessons/M0.2-directing-claude-code.md`) | 2026-12-09 |
| The six permission modes; `bypassPermissions` warnings | https://code.claude.com/docs/en/permission-modes (as sourced in `lessons/M0.2-directing-claude-code.md`) | 2026-12-09 |
| About $13 per developer per active day; `/usage` is a client-side estimate | https://code.claude.com/docs/en/costs (as sourced in `lessons/M0.2-directing-claude-code.md`) | 2026-12-09 |
| The `SA-M0` gate: 20-item quiz at 80 percent plus `HW-0.2` artifacts | `assessments/README.md` section 2 and the course spec section 3 (repo documents, not an Anthropic page) | n/a |
| The late-fee rule, the mutants and the policy-audit finding codes | Written for this pack; no vendor behaviour is claimed | n/a |

Not re-read live in this pass: the Anthropic pages above are cited through the lessons' own Sources tables. Treat them as the lessons' claims until the next documentary check.

---

*Public edition: this document points at reference solutions, facilitator material or maintainer tooling. Those are held back from this repository. Build from the spec and the acceptance tests, and read PUBLIC-EDITION.md at the repository root for what is missing and what to do instead.*

---

*Public edition: the quiz and scenario items, and the autograder that grades them, are given to enrolled learners. They are not in this repository.*
