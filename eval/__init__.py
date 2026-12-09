"""The eval/ directory holds external-benchmark tooling.

The repo root also has a module file named `eval.py` (the internal evaluation
script, imported as `import eval`). To keep that import working while this
package exists, `__init__` executes eval.py's body in the package namespace:
`from eval import discover_modules` continues to work, and
`from eval import external` reaches this directory.
"""
import runpy
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_py = _ROOT / "eval.py"
if _py.exists():
    _code = compile(_py.read_text(encoding="utf-8"), str(_py), "exec")
    exec(_code, globals())

# keep a hard reference so runpy/tooling sees the split clearly
_LEGACY_EVAL_PY = str(_py)
