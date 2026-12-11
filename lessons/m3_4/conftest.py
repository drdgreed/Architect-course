"""Import the implementation under test from LAB_DIR (default: the current directory).

Learners run:   pytest -q                       (tests copied next to their own code)
Reference run:  not available here (the reference solution is held back in the learner edition).
"""
import os
import sys

_impl = os.path.abspath(os.environ.get("LAB_DIR", os.getcwd()))
if _impl not in sys.path:
    sys.path.insert(0, _impl)
