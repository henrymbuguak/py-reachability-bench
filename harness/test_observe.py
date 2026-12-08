# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest==8.3.4"]
# ///
"""Tests for harness/observe.py's call recording, on a synthetic project. No Docker needed.

    uv run harness/test_observe.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

OBSERVE = Path(__file__).with_name("observe.py")

# A library whose import calls a function at module level, as `CA_BUNDLE = where()` does.
LIBRARY = textwrap.dedent("""
    def where():
        return "/bundle"

    BUNDLE = where()

    def used_at_request():
        return BUNDLE
""")
# Imported for the first time during run(): its module-level call belongs to run().
LATE = textwrap.dedent("""
    def at_late_import():
        return 1

    VALUE = at_late_import()
""")
WORKLOAD = textwrap.dedent("""
    import sys
    import threading

    def setup(project, settings, scratch):
        import startlib  # start-up: its import-time call
        # a module setup writes to scratch and runs; scratch is gone before names are resolved
        (scratch / "scratchmod.py").write_text("def made_in_scratch():\\n    return 1\\n")
        sys.path.insert(0, str(scratch))
        import scratchmod
        scratchmod.made_in_scratch()
        sys.path.remove(str(scratch))
        started = threading.Event()
        go = threading.Event()

        def worker():
            started.set()
            go.wait()
            import startlib
            startlib.used_at_request()  # called while run() runs, from a setup thread

        t = threading.Thread(target=worker)
        t.start()
        started.wait()
        return {"go": go, "thread": t}

    def run(project, settings, scratch, state):
        import startlib, latelib
        startlib.used_at_request()
        state["go"].set()
        state["thread"].join()
        return [{"step": "ran", "status": "ok"}]
""")


@pytest.fixture
def observed(tmp_path: Path) -> dict:
    project = tmp_path / "app"
    project.mkdir()
    (project / "startlib.py").write_text(LIBRARY)
    (project / "latelib.py").write_text(LATE)
    workloads = tmp_path / "workloads"
    workloads.mkdir()
    (workloads / "synthetic.py").write_text(WORKLOAD)
    out = tmp_path / "out" / "workload.json"
    out.parent.mkdir()
    subprocess.run([sys.executable, str(OBSERVE), "--project", str(project), "--settings", "-",
                    "--workload", str(workloads / "synthetic.py"), "--out", str(out)],
                   check=True, capture_output=True, timeout=120)
    return json.loads(out.read_text())


def test_calls_made_during_setup_are_recorded_as_setup_functions(observed: dict) -> None:
    # an import-time call during start-up: not in run(), so only in setup_functions
    assert "startlib.where" in observed["setup_functions"]
    assert "startlib.where" not in observed["executed_functions"]


def test_run_keeps_its_own_calls(observed: dict) -> None:
    assert "startlib.used_at_request" in observed["executed_functions"]
    # an import-time call of a module first imported during run() belongs to run()
    assert "latelib.at_late_import" in observed["executed_functions"]
    assert "latelib.at_late_import" not in observed["setup_functions"]


def test_files_deleted_before_the_end_are_left_out(observed: dict) -> None:
    assert not any("made_in_scratch" in f for f in observed["setup_functions"])


def test_a_thread_from_setup_records_into_the_current_phase(observed: dict) -> None:
    assert "startlib.used_at_request" not in observed["setup_functions"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
