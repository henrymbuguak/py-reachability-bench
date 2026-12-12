# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest==8.3.4", "django==3.2.25"]
# ///
"""Tests for harness/import_sweep.py. No Docker needed.

    uv run harness/test_import_sweep.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import import_sweep  # noqa: E402

# A script that runs its server at module level, as `app.run()` without a __main__ guard does.
SERVES_FOREVER = "import time\nwhile True:\n    time.sleep(0.1)\n"
# The same with a development server's reloader: the parent waits on a child that serves.
RELOADER = """import subprocess, sys
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
open({pidfile!r}, "w").write(str(child.pid))
child.wait()
"""


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "app"
    root.mkdir()
    (root / "fine.py").write_text("VALUE = 1\n")
    (root / "serves.py").write_text(SERVES_FOREVER)
    (root / "reloads.py").write_text(RELOADER.format(pidfile=str(tmp_path / "child.pid")))
    monkeypatch.syspath_prepend(str(root))
    monkeypatch.setattr(import_sweep, "IMPORT_SECONDS", 1)
    yield root
    for name in ("fine", "serves", "reloads"):
        sys.modules.pop(name, None)


def test_an_import_that_never_finishes_is_stopped_and_recorded(project):
    started = time.monotonic()
    steps = {s["step"]: s for s in import_sweep.run(project, "-", None, None)}
    assert time.monotonic() - started < 30
    assert steps["import fine"]["status"] == "ok"
    for name in ("serves", "reloads"):
        assert steps["import " + name]["status"] == "error"
        assert "did not finish in 1 s" in steps["import " + name]["error"]


def test_a_child_the_import_started_does_not_outlive_it(project, tmp_path):
    import_sweep.run(project, "-", None, None)
    pid = int((tmp_path / "child.pid").read_text())
    # Popen.wait does not kill its child when interrupted; the sweep must
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            done, _ = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            done = pid  # already reaped
        if done == pid:
            break
        time.sleep(0.1)
    else:
        os.kill(pid, 9)
        pytest.fail("the child of a stopped import was left running")


# Settings that fail to load in the sweep, as when they name a backend that only the project's
# manage.py makes importable, or make a request while loading with no network.
BROKEN_SETTINGS = "import no_such_backend_installed_by_manage_py\n"


@pytest.fixture
def broken_django(tmp_path, monkeypatch):
    pytest.importorskip("django")
    root = tmp_path / "site"
    root.mkdir()
    (root / "broken_settings.py").write_text(BROKEN_SETTINGS)
    (root / "plain.py").write_text("VALUE = 1\n")
    monkeypatch.syspath_prepend(str(root))
    monkeypatch.delenv("DJANGO_SETTINGS_MODULE", raising=False)
    yield root
    for name in ("broken_settings", "plain"):
        sys.modules.pop(name, None)


def test_a_failed_django_setup_is_recorded_and_the_sweep_goes_on(broken_django):
    import_sweep.startup(broken_django, "broken_settings", None)  # does not raise
    steps = import_sweep.run(broken_django, "broken_settings", None, None)
    assert steps[0]["step"] == "django.setup" and steps[0]["status"] == "error"
    assert "no_such_backend_installed_by_manage_py" in steps[0]["error"]
    assert {"step": "import plain", "status": "ok"} in steps


def test_a_start_up_that_never_finishes_is_stopped_and_recorded(broken_django, monkeypatch):
    (broken_django / "broken_settings.py").write_text(SERVES_FOREVER)  # a request that hangs
    monkeypatch.setattr(import_sweep, "IMPORT_SECONDS", 1)
    started = time.monotonic()
    import_sweep.startup(broken_django, "broken_settings", None)
    assert time.monotonic() - started < 30
    steps = import_sweep.run(broken_django, "broken_settings", None, None)
    assert "did not finish in 1 s" in steps[0]["error"]


def test_a_sweep_without_django_has_no_start_up_step(project):
    import_sweep.startup(project, "-", None)
    assert import_sweep.run(project, "-", None, None)[0]["step"] != "django.setup"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
