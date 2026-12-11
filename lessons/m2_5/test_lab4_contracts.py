# lessons/m2_5/test_lab4_contracts.py: learners run these, they do not write them.
# Copy with contract_lint.py and fixtures/. Your contracts go in contracts/*.json (CONTRACTS_DIR).
import glob
import json
import os

import pytest

from contract_lint import derive_test_names, lint_contract, missing_sections

CONTRACTS_DIR = os.environ.get("CONTRACTS_DIR", "contracts")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "order_lookup_incomplete.json")


def test_fa_2_5_the_fixture_is_missing_exactly_two_sections():
    c = json.load(open(FIXTURE))
    assert missing_sections(c) == ["failure_modes", "hitl_triggers"]


def test_checker_explains_every_gap():
    problems = lint_contract(json.load(open(FIXTURE)))
    assert "missing section: failure_modes" in problems
    assert "missing section: hitl_triggers" in problems


def test_a_contract_can_generate_its_own_test_names():
    c = {"output": {"guarantees": ["status is always set"]},
         "failure_modes": [{"type": "order_not_found", "recovery": "return denied"}],
         "hitl_triggers": [{"condition": "amount over 50", "action": "pause"}]}
    names = derive_test_names(c)
    assert "test_failure_order_not_found" in names
    assert len(names) == 3


@pytest.fixture(scope="module")
def mine():
    paths = sorted(glob.glob(os.path.join(CONTRACTS_DIR, "*.json")))
    if not paths:
        pytest.fail("no contracts in %s" % CONTRACTS_DIR)
    return {p: json.load(open(p)) for p in paths}


def test_three_contracts_exist_one_per_agent(mine):
    assert len(mine) == 3


def test_every_contract_passes_the_checker(mine):
    failing = {p: lint_contract(c) for p, c in mine.items() if lint_contract(c)}
    assert not failing, failing


def test_every_hitl_trigger_is_testable(mine):
    for p, c in mine.items():
        assert len(derive_test_names(c)) >= 4, p
