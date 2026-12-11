import os
import sys

# CODE_DIR is the folder holding your modules. Default: this folder (the reference solutions are held back in the learner edition).
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.environ.get("CODE_DIR", HERE))
