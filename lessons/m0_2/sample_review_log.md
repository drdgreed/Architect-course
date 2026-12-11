# Review log: a different small artifact (SAMPLE, illustrative; not a graded answer)

The sample reviews an invented `slugify.py`, a helper that turns a page title into a URL slug. It is not the HW-0.2 file. Your log is about the code you were given, and the findings here do not apply to it.

## Finding 1
- Category: wrong
- Where: slugify, the whitespace step
- Evidence: the input "Q3  Report" (two spaces) gave "q3--report" with a double hyphen. The function replaces each space with a hyphen instead of collapsing runs.
- Action: fix. Collapse runs of separators and strip leading and trailing hyphens.

## Finding 2
- Category: untested
- Where: slugify, the length cap
- Evidence: the tests use short titles only. Ran a one-line mutation that changed the cap from 60 to 600; every test still passed, so the cap is not covered.
- Action: fix. Add a 100-character title and assert the length and that no word is cut mid-way.

## Finding 3
- Category: risk
- Where: save_slug, the file write
- Evidence: the slug is joined to a base folder path without checking it, so a title containing "../" could write outside that folder.
- Action: escalate. Ask the owner of the docs site whether titles ever come from outside users.

## Accountability
- Owner: A. Learner (author of the spec; approves the merge)
- Tests run: pytest -q test_slugify.py gave 5 passed
- Diff read: yes
