"""Puts the implementation under test on sys.path.

Learners: set LAB_DIR to the directory Claude Code wrote into, for example
LAB_DIR=$PWD pytest -q --tb=short path/to/this/folder
With LAB_DIR unset, the tests run against this folder, where your own code goes.
The reference solution is held back in the learner edition.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", HERE))
for p in (LAB_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
