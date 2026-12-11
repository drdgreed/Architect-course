import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", "."))
for p in (LAB_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
