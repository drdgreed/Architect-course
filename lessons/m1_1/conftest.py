import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.environ.get("CODE_DIR", HERE))
DATA = os.path.join(HERE, "data")
