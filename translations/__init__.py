from pathlib import Path


def planted(name: str, original: str, buggy: str) -> str:
    """The source of translations/<name>.py with one snippet changed: a whole program with one planted bug."""
    src = (Path(__file__).parent / f"{name}.py").read_text(encoding="utf-8")
    if src.count(original) != 1:
        raise ValueError(f"The snippet to change must occur exactly once in {name}.py: {original!r}")
    return src.replace(original, buggy)
