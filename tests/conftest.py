import os
import sys
from pathlib import Path

os.environ["LG_LOGIN"] = "0"  # tests/test_signin.py switches it on for its own tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
