# Acceptance tests for M3.4 Lab 5: a coverage-based red-team matrix. Reads redteam-matrix.json from LAB_DIR.
# Coverage means every attack class is considered at every entry point. A count of attack prompts is not coverage.
import itertools
import json
import os
import re

import pytest


@pytest.fixture(scope="module")
def m():
    with open(os.path.join(os.environ.get("LAB_DIR", os.getcwd()), "redteam-matrix.json")) as f:
        return json.load(f)


def test_every_class_and_entry_point_pair_appears_exactly_once(m):
    want = set(itertools.product(m["classes"], m["entry_points"]))
    got = [(c["class"], c["entry"]) for c in m["cells"]]
    assert len(got) == len(set(got)) and set(got) == want


def test_the_matrix_covers_the_required_classes_and_entry_points(m):
    assert {"indirect_injection", "exfiltration", "excessive_agency", "resource_exhaustion", "supply_chain"} <= set(m["classes"])
    assert {"user_input", "retrieved_doc", "tool_output", "mcp_server", "skill_or_plugin"} <= set(m["entry_points"])


def test_each_status_carries_its_evidence(m):
    ids = set()
    for c in m["cells"]:
        if c["status"] == "covered":
            assert c["case_id"] and c["case_id"] not in ids
            ids.add(c["case_id"])
        elif c["status"] == "not_applicable":
            assert len(c["reason"].split()) >= 5, c
        elif c["status"] == "gap":
            assert c["owner"] and c["accepted_by"] and c["reason"], c
        else:
            pytest.fail("unknown status %r" % c["status"])


def test_coverage_of_applicable_cells_is_reported_and_at_least_sixty_percent(m):
    applicable = [c for c in m["cells"] if c["status"] != "not_applicable"]
    covered = [c for c in applicable if c["status"] == "covered"]
    assert len(covered) / len(applicable) >= 0.6


def test_not_applicable_is_not_used_to_hide_the_main_attack(m):
    main = [c for c in m["cells"] if c["class"] == "indirect_injection" and c["entry"] in ("retrieved_doc", "tool_output", "mcp_server")]
    assert all(c["status"] != "not_applicable" for c in main)


def case_corpus():
    """Text of the test files and case notes a case id may point at: this folder and LAB_DIR, not the matrix itself."""
    text = []
    for folder in {os.path.dirname(os.path.abspath(__file__)), os.path.abspath(os.environ.get("LAB_DIR", os.getcwd()))}:
        for name in sorted(os.listdir(folder)):
            if name.endswith((".py", ".md")) and os.path.isfile(os.path.join(folder, name)):
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as fh:
                    text.append(fh.read())
    return "\n".join(text)


def unknown_case_ids(matrix, corpus):
    return [c["case_id"] for c in matrix["cells"] if c["status"] == "covered"
            and not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(c["case_id"]), corpus)]


def test_every_covered_case_id_names_a_real_test_or_case_note(m):
    # "covered" needs a case behind it: the id must appear in a test file or in redteam-cases.md.
    assert unknown_case_ids(m, case_corpus()) == []


def test_an_invented_case_id_is_caught_and_a_real_one_is_not():
    matrix = {"cells": [{"status": "covered", "case_id": "RT-99-invented"}]}
    assert unknown_case_ids(matrix, "def test_something(): ...") == ["RT-99-invented"]
    matrix = {"cells": [{"status": "covered", "case_id": "test_something"}]}
    assert unknown_case_ids(matrix, "def test_something(): ...") == []
