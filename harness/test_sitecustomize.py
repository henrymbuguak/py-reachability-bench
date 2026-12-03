# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest==8.3.4"]
# ///
"""Tests for harness/site/sitecustomize.py, the per-process recorder. No Docker needed.

    uv run harness/test_sitecustomize.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SITE = Path(__file__).parent / "site"

# A uWSGI worker in async mode, as far as the recorder can tell: the `uwsgi` module appears
# after start-up, the app is imported, uWSGI calls uwsgi.atexit, and the process ends without
# Python's atexit (os._exit stands in for uWSGI's exit path).
WORKER = """
import os, sys, types
sys.modules["uwsgi"] = types.ModuleType("uwsgi")
{before}
import colorsys  # loading the app: the first import after the module appears
sys.modules["uwsgi"].atexit()
os._exit(0)
"""


def run(tmp_path, code):
    env = dict(os.environ, PYTHONPATH=str(SITE), PRB_PROC_DIR=str(tmp_path))
    env.pop("PRB_NO_RECORD", None)
    subprocess.run([sys.executable, "-c", code], env=env, check=True)
    return [json.loads(p.read_text()) for p in tmp_path.glob("*.json")]


def test_a_process_that_exits_normally_records(tmp_path):
    [record] = run(tmp_path, "import colorsys")
    assert "colorsys" in record["modules"]


def test_a_uwsgi_worker_records_through_uwsgi_atexit(tmp_path):
    [record] = run(tmp_path, WORKER.format(before=""))
    assert "colorsys" in record["modules"]


def test_the_apps_own_uwsgi_atexit_still_runs(tmp_path):
    marker = tmp_path / "app-hook"
    before = "sys.modules['uwsgi'].atexit = lambda: open({!r}, 'w').close()".format(str(marker))
    records = run(tmp_path, WORKER.format(before=before))
    assert marker.exists() and len(records) == 1


def test_without_uwsgi_atexit_nothing_is_recorded_on_a_hard_exit(tmp_path):
    # the failure the hook is for: os._exit skips Python's atexit
    assert run(tmp_path, "import os, colorsys; os._exit(0)") == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
