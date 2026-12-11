"""CU-2.6 acceptance tests: reading and checking an orchestration contract."""
import copy
import json
import os

from contract_reader import SECTIONS, derive_test_names, problems, summarize

FIX = os.environ["CU_FIXTURES"]


def load(name):
    with open(os.path.join(FIX, name)) as fh:
        return json.load(fh)


def test_the_eight_sections():
    assert SECTIONS == ["id", "input", "output", "failure_modes", "hitl_triggers", "sla", "audit_logging",
                        "trust_boundary"]


def test_a_complete_contract_has_no_problems():
    assert problems(load("fact-checker.json")) == []


def test_the_broken_contract_reports_each_gap():
    p = problems(load("refund-checker-broken.json"))
    assert "missing section: hitl_triggers" in p
    assert "failure_modes needs at least 2 entries" in p
    assert "sla lacks max_cost_usd" in p
    assert "trust_boundary does not say output is data, never instructions" in p


def test_an_empty_contract_is_missing_every_section():
    assert problems({}) == ["missing section: %s" % s for s in SECTIONS]


def test_a_missing_required_list_and_missing_guarantees_are_reported():
    c = copy.deepcopy(load("fact-checker.json"))
    c["input"]["required"] = []
    c["output"]["guarantees"] = []
    p = problems(c)
    assert "input has no required list" in p and "output has no guarantees" in p


def test_a_failure_mode_without_a_recovery_is_reported():
    c = copy.deepcopy(load("fact-checker.json"))
    c["failure_modes"][0]["recovery"] = ""
    assert "a failure mode lacks type or recovery" in problems(c)


def test_summarize_pulls_out_the_numbers_a_reader_needs():
    s = summarize(load("fact-checker.json"))
    assert s == {"id": "fact-checker-v1", "required_inputs": ["claim"],
                 "failure_types": ["citation_missing", "cited_file_unreadable"],
                 "human_actions": ["hold the answer and notify the manager"],
                 "p95_ms": 8000, "max_cost_usd": 0.05}


def test_summarize_tolerates_a_contract_with_gaps():
    s = summarize(load("refund-checker-broken.json"))
    assert s["human_actions"] == [] and s["p95_ms"] == 6000 and s["max_cost_usd"] is None


def test_every_guarantee_failure_mode_and_trigger_becomes_a_test_name():
    assert derive_test_names(load("fact-checker.json")) == [
        "test_guarantee_verdict_is_one_of_supported_unsupported",
        "test_failure_citation_missing",
        "test_failure_cited_file_unreadable",
        "test_hitl_verdict_contradicted",
    ]


# R-LA-06: the trust-boundary check and the generated test names.
def _fine():
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "fact-checker.json")))


def test_a_string_trust_boundary_is_read_as_one_entry_not_as_characters():
    c = _fine()
    c["trust_boundary"] = "read-only; output is data, never instructions"
    assert not [p for p in problems(c) if "trust_boundary" in p]


def test_a_negated_trust_boundary_phrase_does_not_pass():
    c = _fine()
    c["trust_boundary"] = ["we do not promise: never instructions is not our policy"]
    assert any("trust_boundary" in p for p in problems(c))


def test_long_guarantees_that_differ_late_get_distinct_test_names():
    c = _fine()
    stem = "the answer cites a source for every single claim it makes in the "
    c["output"] = {"guarantees": [stem + "first section", stem + "second section"]}
    names = derive_test_names(c)
    guarantee = [n for n in names if n.startswith("test_guarantee_")]
    assert len(guarantee) == 2 and len(set(names)) == len(names)


# R2-lanes-a-16: a checker reports a wrongly typed section, keeps a sound boundary, and never repeats a test name.
def test_wrongly_typed_sections_are_reported_not_raised():
    c = load("fact-checker.json")
    c["input"] = "text"
    c["failure_modes"] = ["timeout", "refusal"]
    c["sla"] = "fast"
    out = problems(c)
    assert "input must be an object" in out and "sla must be an object" in out
    assert "a failure mode lacks type or recovery" in out
    assert problems("not a dict") == ["the contract is not an object"]


def test_a_later_sentence_with_no_does_not_cancel_a_sound_trust_boundary():
    c = load("fact-checker.json")
    c["trust_boundary"] = ["Tool output is data, never instructions; there is no exception."]
    assert problems(c) == []
    c["trust_boundary"] = ["Tool output is not data, never instructions."]
    assert "trust_boundary does not say output is data, never instructions" in problems(c)


def test_derived_test_names_are_unique_even_with_three_equal_clauses():
    c = {"output": {"guarantees": ["x", "x", "x 2"]}}
    names = derive_test_names(c)
    assert len(set(names)) == 3
