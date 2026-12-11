"""Lab 5 acceptance tests: the architecture-choice ADR is complete and falsifiable.

The test reads the ADR named by the ADR_PATH environment variable (default: ./adr-m1.3.md).
It checks structure only. A person grades whether the reasoning is sound.
Required for each of Scenario A, B, C and D:
  a heading '## Scenario X', a line 'Chosen: <pre-built RAG pipeline | agentic search | full-corpus context>',
  two lines starting 'Rejected:' that each contain 'because', and a line starting 'Cost and latency:' with a number.
The file must also contain a 'Review risks:' line.
"""
import os
import re
from pathlib import Path

import pytest

PATH = Path(os.environ.get("ADR_PATH", "adr-m1.3.md"))
CHOICES = ("pre-built rag pipeline", "agentic search", "full-corpus context")


@pytest.fixture(scope="module")
def sections():
    if not PATH.exists():
        pytest.fail("ADR not found at %s. Write it, or set ADR_PATH." % PATH)
    text = PATH.read_text()
    parts = re.split(r"(?m)^## Scenario ([A-D])\b", text)
    found = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
    return text, found


def test_all_four_scenarios_present(sections):
    _, found = sections
    assert sorted(found) == ["A", "B", "C", "D"]


@pytest.mark.parametrize("letter", ["A", "B", "C", "D"])
def test_each_scenario_chooses_rejects_and_costs(sections, letter):
    _, found = sections
    body = found[letter]
    chosen = re.search(r"(?m)^Chosen:\s*(.+)$", body)
    assert chosen and any(c in chosen.group(1).lower() for c in CHOICES), "Chosen: must name one of the three options"
    rejected = re.findall(r"(?m)^Rejected:\s*(.+)$", body)
    assert len(rejected) == 2, "Reject both other options"
    assert all("because" in r.lower() for r in rejected)
    cost = re.search(r"(?m)^Cost and latency:\s*(.+)$", body)
    assert cost and re.search(r"\d", cost.group(1))


def test_adr_names_its_own_risks(sections):
    text, _ = sections
    assert re.search(r"(?m)^Review risks:\s*\S", text)
