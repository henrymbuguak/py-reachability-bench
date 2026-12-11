"""Which files of a project are production code, and which lines of them can execute.

Shared by observe.py (coverage) and import_sweep.py (what to import), so both use one split.
Tests, docs and build output are left out, so a sweep loads what production can load, never
more. Runs inside the target's own interpreter: standard library only, Python 3.5+.
"""

import dis
from pathlib import Path

TEST_DIRS = {"tests", "test", "testing"}
SKIP_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", ".env", "node_modules", "build", "dist",
    "site-packages", "__pycache__", ".tox", ".nox", ".eggs", "docs", "doc",
}


def is_test(rel):
    name = rel.name
    return (
        any(part in TEST_DIRS for part in rel.parts[:-1])
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name in {"conftest.py", "tests.py", "test.py"}
    )


_FROZEN = {}  # project folder -> files(), as it stood when freeze() was called


def freeze(project):
    """Fix the production files to those in the folder now, before the app runs: files the app
    writes into its own folder later (data, caches, generated code) are not its source."""
    _FROZEN.pop(str(project), None)
    _FROZEN[str(project)] = files(project)


def files(project):
    """{path: dotted module name} for every production .py file of the project, as frozen by
    freeze() if it was called for this folder."""
    if str(project) in _FROZEN:
        return dict(_FROZEN[str(project)])
    found = {}
    for path in sorted(Path(project).rglob("*.py")):
        rel = path.relative_to(project)
        if any(p in SKIP_DIRS or p.startswith(".") for p in rel.parts[:-1]) or is_test(rel):
            continue
        parts = list(rel.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        # migrations (0001_initial) are not identifiers, but Django imports them by name
        if parts and all(p.isidentifier() or p[0].isdigit() for p in parts):
            found[path] = ".".join(parts)
    return found


def executable_lines(path):
    """Line numbers that start a bytecode instruction anywhere in the file, or None if the
    file does not compile on this interpreter."""
    try:
        code = compile(path.read_text(encoding="utf-8", errors="replace"), str(path), "exec")
    except (SyntaxError, ValueError):
        return None
    lines = set()
    stack = [code]
    while stack:
        current = stack.pop()
        lines.update(line for _, line in dis.findlinestarts(current) if line is not None)
        stack.extend(c for c in current.co_consts if hasattr(c, "co_code"))
    return lines
