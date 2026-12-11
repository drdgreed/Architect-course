# Acceptance tests for CU-0.4: the review checker, and your own review.md. Offline.
import os

import pytest
from review_check import check_review

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.environ.get("CU_LAB_DIR", HERE)
DIFF = open(os.path.join(HERE, "seeded.diff")).read()

GOOD = """## What the change does
- Adds a function that works out the shipping fee for an order.
- Charges a flat fee on small orders and waives it above a threshold.

## What it does not test
- Nothing checks the extra charge for heavy parcels at all.
"""


def test_a_plain_good_review_is_accepted():
    assert check_review(GOOD, DIFF) == []


def test_a_differently_worded_review_is_accepted():
    text = """# What the change does
1. Introduces shipping_fee(order_total, weight_kg, express) returning dollars.
2. Orders at or above the free threshold pay nothing, others pay the standard rate.
3. Heavy parcels cost more, and express doubles the total.

# What it does not test
* Express and heavy cases have no test, so a wrong multiplier would go unnoticed.
"""
    assert check_review(text, DIFF) == []


@pytest.mark.parametrize("text", ["", "   \n\n", None])
def test_empty_review_is_rejected(text):
    assert check_review(text, DIFF)


def test_missing_untested_section_is_rejected():
    assert any("does not test" in p for p in check_review(GOOD.split("## What it does not test")[0], DIFF))


def test_too_few_does_items_is_rejected():
    text = GOOD.replace("- Charges a flat fee on small orders and waives it above a threshold.\n", "")
    assert check_review(text, DIFF)


def test_one_word_bullets_are_rejected():
    text = "## What the change does\n- Shipping\n- Fees\n\n## What it does not test\n- Stuff\n"
    assert check_review(text, DIFF)


def test_placeholder_text_is_rejected():
    text = GOOD.replace("Nothing checks the extra charge for heavy parcels at all.", "TODO write what is untested here")
    assert any("placeholder" in p for p in check_review(text, DIFF))


def test_lines_copied_from_the_diff_are_rejected():
    text = """## What the change does
- fee = 0.0 if order_total >= FREE_SHIPPING_OVER else STANDARD_FEE
- if weight_kg > HEAVY_KG: fee += HEAVY_SURCHARGE

## What it does not test
- assert shipping_fee(20.00, 1.0) == 4.99 and so on
"""
    problems = check_review(text, DIFF)
    assert any("copied" in p for p in problems)


def test_a_whole_diff_pasted_as_bullets_is_rejected():
    body = [ln[1:].strip() for ln in DIFF.splitlines() if ln.startswith("+") and not ln.startswith("+++") and len(ln) > 30]
    text = "## What the change does\n" + "\n".join("- " + b for b in body[:3]) + "\n\n## What it does not test\n- " + body[3] + "\n"
    assert check_review(text, DIFF)


def test_duplicate_bullets_are_rejected():
    text = GOOD.replace("Nothing checks the extra charge for heavy parcels at all.",
                        "Adds a function that works out the shipping fee for an order.")
    assert any("duplicate" in p for p in check_review(text, DIFF))


def test_a_review_about_something_else_is_rejected():
    text = """## What the change does
- Gives the team a pleasant way to greet visitors on the front page.
- Colours the banner in a calm shade of green for every visitor.

## What it does not test
- Nobody has checked how the banner looks on very narrow phone screens.
"""
    assert any("refers to anything" in p for p in check_review(text, DIFF))


def test_my_review_file_passes():
    path = os.path.join(LAB_DIR, "review.md")
    assert os.path.exists(path), "write review.md first"
    problems = check_review(open(path).read(), DIFF)
    assert problems == [], problems


# R-LA-03/04/05: a table of reasonable reviews that must be accepted and bad ones that must be rejected.
# The checker is a floor. It does not judge truth, and a careful paraphrase of the code can still pass.
def _review(does, notest, h1="## What the change does", h2="## What it does not test"):
    return h1 + "\n" + "\n".join("- " + d for d in does) + "\n\n" + h2 + "\n" + "\n".join("- " + n for n in notest) + "\n"


_D2 = ["Adds a function that works out the shipping fee for an order.",
       "Charges a flat fee on small orders and waives it above a threshold."]
_N1 = ["Nothing checks the extra charge for heavy parcels at all."]

REASONABLE = {
    "summary_and_gaps_headings": _review(_D2, _N1, "## Summary", "## Gaps in test coverage"),
    "not_covered_by_tests": _review(_D2, ["Heavy parcels and express orders have no test, so regressions there would pass."],
                                    "## What changed", "## Not covered by tests"),
    "test_gaps_heading": _review(_D2, _N1, "## What the change does", "## Test gaps"),
    "risks_heading": _review(_D2, _N1, "## Overview", "## Risks and untested paths"),
    "bold_headings": "**What the change does**\n" + "\n".join("- " + d for d in _D2) + "\n\n**What it does not test**\n- " + _N1[0] + "\n",
    "bold_with_colon": "**What it does:**\n" + "\n".join("- " + d for d in _D2) + "\n\n**Not tested:**\n- " + _N1[0] + "\n",
    "word_describe_in_text": _review(_D2, ["The docstring does not describe what happens when weight is negative or missing."]),
    "login_admin_slash": _review(_D2, ["Nothing checks the login/admin override for staff who ship parcels for free."]),
    "ends_in_ellipsis": _review([_D2[0], "Charges a flat fee on small orders and waives it above a threshold..."], _N1),
    "mastodon_is_not_todo": _review(_D2, ["No test covers the express fee, and the mastodon style doubling is a guess."]),
    "numbered_lists": "# Summary\n1. " + _D2[0] + "\n2. " + _D2[1] + "\n\n# Untested\n1. " + _N1[0] + "\n",
    "star_bullets_two_gaps": "## What the change does\n* " + _D2[0] + "\n* " + _D2[1] + "\n\n## What it does not test\n* "
                             + _N1[0] + "\n* The exact 50 dollar boundary for free shipping has no test either.\n",
    "boundary_and_rounding": _review(["Adds shipping_fee, free from 50 dollars up and a flat 4.99 below that.",
                                      "Rounds the fee to cents before it is returned to the caller."],
                                     ["Nothing tests an order of exactly 50 dollars, the boundary of the free rule."]),
    "indented_sub_bullet": "## What the change does\n- " + _D2[0] + "\n  - It also applies the fee rules to every order.\n- " + _D2[1]
                           + "\n\n## What it does not test\n- " + _N1[0] + "\n",
}

BAD = {
    "empty": "",
    "placeholder_todo": _review(_D2, ["TODO write what is untested here"]),
    "placeholder_na_whole_bullet": _review(_D2, ["n/a"]),
    "placeholder_dots": _review(_D2, ["..."]),
    "placeholder_fill_in": _review(["fill in what the change does here for the reader", _D2[1]], _N1),
    "weather_nonsense": _review(["The weather today is pleasant and the garden looks wonderful this morning.",
                                 "Birds are singing loudly while children play outside near the shipping office."],
                                ["Whether the neighbour will bring cake to the party on Saturday afternoon later."]),
    "one_diff_word_per_bullet": _review(["Shipping the garden gnome across the country takes many pleasant weeks.",
                                         "Pleasant weather makes every delivery person smile while walking outside."],
                                        ["Nobody asked whether the picnic basket will arrive before lunch on Sunday."]),
    "one_word_bullets": "## What the change does\n- Shipping\n- Fees\n\n## What it does not test\n- Stuff\n",
    "missing_untested_section": _review(_D2, []).split("## What it does not test")[0],
    "only_one_does_item": _review(_D2[:1], _N1),
    "duplicate_bullet": _review(_D2, [_D2[0]]),
    "copied_code_lines": _review(["fee = 0.0 if order_total >= FREE_SHIPPING_OVER else STANDARD_FEE",
                                  "if weight_kg > HEAVY_KG: fee += HEAVY_SURCHARGE"],
                                 ["assert shipping_fee(20.00, 1.0) == 4.99 and so on"]),
    "untested_item_names_nothing": _review(_D2, ["Whether the neighbour will bring cake to the party on Saturday."]),
    "untested_item_is_not_about_testing": _review(_D2, ["The shipping fee for heavy parcels looks quite expensive to me."]),
    "headings_but_no_bullets": "## What the change does\nIt adds shipping.\n\n## What it does not test\nHeavy parcels.\n",
    "off_topic_review": _review(["Gives the team a pleasant way to greet visitors on the front page.",
                                 "Colours the banner in a calm shade of green for every visitor."],
                                ["Nobody has checked how the banner looks on very narrow phone screens."]),
}


@pytest.mark.parametrize("name", sorted(REASONABLE))
def test_reasonable_reviews_are_accepted(name):
    assert check_review(REASONABLE[name], DIFF) == []


@pytest.mark.parametrize("name", sorted(BAD))
def test_bad_reviews_are_rejected(name):
    assert check_review(BAD[name], DIFF), name


def test_the_table_has_at_least_twelve_of_each():
    assert len(REASONABLE) >= 12 and len(BAD) >= 12
