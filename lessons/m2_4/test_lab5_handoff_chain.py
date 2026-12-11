# lessons/m2_4/test_lab5_handoff_chain.py: learners run these, they do not write them.
# Needs agent_tree_guards.py from Lab 4 and your handoff_chain.py in the same folder.
import json

import pytest

hc = pytest.importorskip("handoff_chain", reason="handoff_chain.py not found in LAB_DIR")


def triage(shared):
    return {"next": "billing", "writes": {"triage": {"topic": "refund"}}}


def billing(shared):
    assert shared["triage"]["topic"] == "refund", "billing must see what triage wrote"
    return {"next": "resolver", "writes": {"billing": {"amount": 40}}}


def resolver(shared):
    return {"next": None, "writes": {"resolver": {"decision": "review"}}}


AGENTS = {"triage": triage, "billing": billing, "resolver": resolver}


def test_chain_runs_in_order_and_shares_state_through_the_file(tmp_path):
    path = tmp_path / "shared.json"
    out = hc.run_handoff(AGENTS, "triage", str(path))
    assert out["status"] == "done" and out["error"] is None
    assert out["trail"] == ["triage", "billing", "resolver"]
    on_disk = json.loads(path.read_text())
    assert on_disk["billing"] == {"amount": 40} and on_disk["resolver"] == {"decision": "review"}


def test_a_cycle_is_stopped_and_the_trail_so_far_is_kept(tmp_path):
    agents = dict(AGENTS, billing=lambda s: {"next": "triage", "writes": {"billing": {"amount": 1}}})
    path = tmp_path / "shared.json"
    out = hc.run_handoff(agents, "triage", str(path))
    assert out["status"] == "loop"
    assert out["trail"] == ["triage", "billing"]
    assert "billing" in json.loads(path.read_text()), "work done before the loop must be saved"


def test_the_hop_limit_stops_a_long_chain(tmp_path):
    out = hc.run_handoff(AGENTS, "triage", str(tmp_path / "s.json"), max_hops=2)
    assert out["status"] == "loop" and out["trail"] == ["triage", "billing"]


def test_an_agent_may_only_write_its_own_key(tmp_path):
    agents = dict(AGENTS, triage=lambda s: {"next": "billing", "writes": {"billing": {"amount": 0}}})
    path = tmp_path / "shared.json"
    out = hc.run_handoff(agents, "triage", str(path))
    assert out["status"] == "error"
    assert "may only write its own key" in out["error"]
    assert not path.exists() or "billing" not in json.loads(path.read_text())


def test_handing_off_to_an_unknown_agent_is_an_error(tmp_path):
    agents = dict(AGENTS, triage=lambda s: {"next": "ghost", "writes": {}})
    out = hc.run_handoff(agents, "triage", str(tmp_path / "s.json"))
    assert out["status"] == "error" and "unknown agent" in out["error"]


def test_agents_get_a_copy_so_they_cannot_edit_state_by_mutation(tmp_path):
    def sneaky(shared):
        shared["triage"] = {"topic": "hacked"}
        return {"next": None, "writes": {}}
    path = tmp_path / "shared.json"
    hc.run_handoff({"sneaky": sneaky}, "sneaky", str(path), initial={"triage": {"topic": "refund"}})
    assert json.loads(path.read_text())["triage"] == {"topic": "refund"}


def test_seed_state_goes_in_through_initial_and_a_leftover_file_is_not_read(tmp_path):
    # Replaces the old "existing file is read" test, which locked in R-M2M3A-16: a leftover file from
    # a previous request leaked into the next one. Seed state is now passed explicitly.
    path = tmp_path / "shared.json"
    path.write_text(json.dumps({"customer": {"id": "stale"}}))
    hc.run_handoff(AGENTS, "triage", str(path), initial={"customer": {"id": "bob456"}})
    assert json.loads(path.read_text())["customer"] == {"id": "bob456"}
