"""Acceptance tests, M3.5 Lab 5b. Checks the structure of data-access-policy.md, not its judgment."""
import os
import re

from conftest import LAB_DIR

PATH = os.path.join(LAB_DIR, "data-access-policy.md")
COLS = ["tier", "examples", "who may read", "retention", "sent to claude?", "control"]


def table():
    lines = [l for l in open(PATH).read().splitlines() if l.startswith("|")]
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
    header = [r for r in rows if r and r[0].lower() == "tier"]
    assert header, "no header row starting with | Tier"
    body = [r for r in rows if r[0].lower() != "tier" and not set("".join(r)) <= set("-: ")]
    return [c.lower() for c in header[0]], body


def test_file_exists():
    assert os.path.exists(PATH)


def test_header_has_the_six_columns():
    header, _ = table()
    assert header == COLS


def test_at_least_three_tiers_each_row_filled_and_unique():
    _, body = table()
    assert len(body) >= 3
    for r in body:
        assert len(r) == 6 and all(r), r
    names = [r[0].lower() for r in body]
    assert len(names) == len(set(names))


def test_sent_to_claude_uses_the_vocabulary():
    _, body = table()
    for r in body:
        assert r[4].lower() in ("yes", "no", "conditional"), r


def test_retention_states_a_period_or_a_rule():
    _, body = table()
    for r in body:
        assert re.search(r"\d+\s*(day|days|month|months|year|years)|until|none", r[3].lower()), r


MOST_RESTRICTED = re.compile(r"restricted|secret|highly|regulated|special|sensitive")


def test_most_restricted_tier_is_not_open_and_never_sent():
    # Found by name, not by position: a policy that lists its restricted tier first is as correct as one that
    # lists it last. If no tier is named like that, the tiers marked "no" must at least not be open to all.
    _, body = table()
    named = [r for r in body if MOST_RESTRICTED.search(r[0].lower())]
    assert named or any(r[4].lower() == "no" for r in body), "no tier is restricted: name one 'restricted'"
    for r in named or [r for r in body if r[4].lower() == "no"]:
        assert not re.search(r"\b(anyone|everyone|all staff|any)\b", r[2].lower()), r
        assert r[4].lower() == "no", r


def test_conditional_rows_say_what_the_condition_is():
    _, body = table()
    for r in body:
        if r[4].lower() == "conditional":
            assert len(r[5]) >= 25, r


def test_tier_order_does_not_matter_for_the_restricted_check(tmp_path):
    """A correct policy with the restricted tier listed first still passes the check's logic."""
    rows = [["restricted", "cards", "Finance only", "7 days", "no", "vault"],
            ["public", "pages", "Anyone", "none", "yes", "None"]]
    named = [r for r in rows if MOST_RESTRICTED.search(r[0].lower())]
    assert named and all(r[4] == "no" and "anyone" not in r[2].lower() for r in named)
