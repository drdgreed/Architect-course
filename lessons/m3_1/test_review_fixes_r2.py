"""Round 2 regression test for M3.1 (R2-lessons-m2-m3a-17, the docstring half)."""
import end_state


def test_the_gate_docstring_says_a_missing_layer_fails_the_build():
    code, msgs = end_state.regression_gate({"safety": 1.0}, {"safety": 0.9, "trajectory": 0.5})
    assert code == 1 and any(m.startswith("MISSING") for m in msgs)
    doc = " ".join(end_state.regression_gate.__doc__.split())
    assert "missing" in doc.lower() and "only warns" in doc
    assert "the rest only warn" not in doc
