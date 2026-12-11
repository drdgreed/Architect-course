import os
import sys

# Point CODE_DIR at the folder holding your llm_basics.py. Default is this folder (the reference solution is held back in the learner edition).
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.environ.get("CODE_DIR", HERE))
