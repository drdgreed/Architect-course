"""Import the implementation under test from LAB_DIR.

Run:  pytest -q
With LAB_DIR unset, the tests look in this folder, where your own code goes. The reference solution is held back
in the learner edition. Point LAB_DIR at another folder to test code kept somewhere else.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", HERE))
for p in (HERE, LAB_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

DATA_DIR = os.path.join(HERE, "data")
os.environ.setdefault("CU_DATA_DIR", DATA_DIR)
