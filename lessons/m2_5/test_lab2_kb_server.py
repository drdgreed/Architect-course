# lessons/m2_5/test_lab2_kb_server.py: learners run these, they do not write them.
# Run next to coc_kb.py and coc_kb_data.py (the data file is provided):  pytest -q --tb=short
import os
import py_compile

import pytest

from coc_kb import make_registry


def test_registry_without_a_gate_has_no_write_tool():
    reg = make_registry(gate=None)
    assert set(reg["tools"]) == {"search_policy"}


def test_every_tool_has_a_description_and_a_json_schema():
    for name, tool in make_registry(gate=None)["tools"].items():
        assert len(tool["description"]) >= 40, name
        assert tool["input_schema"]["type"] == "object", name
        assert tool["input_schema"]["required"], name


def test_search_policy_finds_a_match_and_returns_ids():
    out = make_registry(gate=None)["tools"]["search_policy"]["handler"]({"query": "refund"})
    assert out["is_error"] is False
    assert out["results"][0]["id"] == "refunds"


def test_search_policy_no_match_is_empty_not_an_error():
    out = make_registry(gate=None)["tools"]["search_policy"]["handler"]({"query": "zebra"})
    assert out == {"is_error": False, "results": []}


def test_search_policy_bad_input_is_a_structured_error():
    handler = make_registry(gate=None)["tools"]["search_policy"]["handler"]
    for bad in ({}, {"query": ""}, {"query": 5}):
        out = handler(bad)
        assert out["is_error"] is True and out["message"]


def test_one_resource_returns_every_policy():
    resources = make_registry(gate=None)["resources"]
    assert list(resources) == ["coc://policies/current"]
    text = resources["coc://policies/current"]["read"]()
    assert "refunds" in text and "shipping" in text


def test_optional_server_wrapper_compiles_if_present():
    if not os.path.exists("coc_kb_server.py"):
        pytest.skip("wrapper not written yet")
    py_compile.compile("coc_kb_server.py", doraise=True)
