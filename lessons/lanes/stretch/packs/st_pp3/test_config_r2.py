"""Round 2 config review (R2-config-04, 10): CODEOWNERS owns the eval data the gate scores, the workflow header
tells the truth about its SHAs, and a failing gate step prints its report."""
import os
import re

LAB = os.environ["LAB_DIR"]


def _read(*parts):
    with open(os.path.join(LAB, *parts), encoding="utf-8") as f:
        return f.read()


def test_codeowners_owns_the_eval_data_the_gate_reads():
    lines = [x.split()[0] for x in _read(".github", "CODEOWNERS").splitlines() if x.strip() and not x.startswith("#")]
    assert "/eval/" in lines


def test_the_workflow_header_does_not_claim_a_pin_it_does_not_have():
    text = _read(".github", "workflows", "pr-gate.yml")
    upload = [x for x in text.splitlines() if "actions/upload-artifact@" in x]
    assert upload and re.search(r"@[0-9a-f]{40}\b", upload[0])
    assert "stays on a tag" not in text


def test_a_failing_gate_step_prints_its_report():
    text = _read(".github", "workflows", "pr-gate.yml")
    for name in ("golden", "heldout", "battery"):
        assert re.search(r"> build/%s\.json \|\| \{ cat build/%s\.json; exit 1; \}" % (name, name), text), name
