"""R2: an orchestration contract for the planner and each of the three specialists, as JSON in contracts/."""
import glob
import json
import os

import pytest

from contract_lint import lint_contract

NEEDED = {"planner", "policy_agent", "order_agent", "escalation_agent"}


@pytest.fixture
def contracts(lab_dir):
    found = {}
    for path in sorted(glob.glob(os.path.join(lab_dir, "contracts", "*.json"))):
        with open(path) as fh:
            c = json.load(fh)
        found[c.get("agent", os.path.basename(path))] = c
    return found


def test_there_is_a_contract_for_the_planner_and_each_specialist(contracts):
    assert NEEDED <= set(contracts), "missing contracts for %s" % sorted(NEEDED - set(contracts))


def test_every_contract_passes_the_provided_lint(contracts):
    for name, c in contracts.items():
        assert lint_contract(c) == [], name


def test_order_agent_contract_puts_refunds_and_cancels_behind_a_human(contracts):
    triggers = " ".join((h["condition"] + " " + h["action"]).lower() for h in contracts["order_agent"]["hitl_triggers"])
    assert "cancel" in triggers and "refund" in triggers and ("approv" in triggers or "human" in triggers)


def test_no_contract_promises_more_cost_than_the_default_request_cap(contracts):
    for name, c in contracts.items():
        assert 0 < c["sla"]["max_cost_usd"] <= 0.25, name
    assert sum(c["sla"]["max_cost_usd"] for n, c in contracts.items() if n != "planner") <= 0.25


def test_worker_contracts_say_untrusted_text_is_data(contracts):
    for name in ("policy_agent", "order_agent", "escalation_agent"):
        text = " ".join(contracts[name]["trust_boundary"]).lower()
        assert any(w in text for w in ("data", "untrusted", "read-only", "only the write gate", "no model call")), name


def test_the_lint_itself_rejects_an_incomplete_contract():
    problems = lint_contract({"id": "x", "input": {"schema": {"a": "string"}}})
    assert any("missing section" in p for p in problems) and any("input needs" in p for p in problems)
