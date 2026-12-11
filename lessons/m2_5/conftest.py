"""Import the implementation under test from LAB_DIR (default: the current directory).

Learners run:   pytest -q                       (tests and provided checkers copied next to their own work)
Reference run:  not available here (the reference solution is held back in the learner edition).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", "."))
for p in (LAB_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

# Where the tests look for the learner's artifacts, relative to LAB_DIR unless the variable is already set.
for var, rel in {"MCP_JSON": ".mcp.json", "CONTRACTS_DIR": "contracts"}.items():
    os.environ.setdefault(var, os.path.join(LAB_DIR, rel))
