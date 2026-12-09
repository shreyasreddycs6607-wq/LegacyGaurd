"""Minimal gen_harness stub for the module registry.

Provides build(module_id, source, copy_dir) which the module registry
(engine/modules.py) calls for uploaded programs.

For the pre-loaded CardDemo programs the actual compilation is handled by
runner/build_all.py which the runner imports on first use.
"""
from pathlib import Path

SUPPORTED = {
    "CBACT02C", "CBACT03C", "CBCUS01C",
    "CBTRN01C", "CBTRN02C", "CBTRN03C", "CBACT01C",
}


class CompileError(Exception):
    pass


def build(module_id: str, source: Path, copy_dir: Path) -> None:
    """Compile module_id into the build directory.

    For pre-loaded CardDemo programs this is a no-op because build_all.py
    handles compilation. For unknown modules it raises CompileError.
    """
    if module_id in SUPPORTED:
        # Pre-loaded: compilation handled by runner.build_all
        return
    raise CompileError(
        f"No harness template for {module_id}. "
        "Only the pre-loaded CardDemo batch programs are supported."
    )
