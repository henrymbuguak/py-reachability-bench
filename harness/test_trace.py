# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2", "markdown-it-py==3.0.0", "docutils==0.21.2",
#                 "pytest==8.3.4"]
# ///
"""Tests for trace.py's project config and command line. No Docker needed.

    uv run harness/test_trace.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

# Loaded from its path: "trace" is also a standard-library module.
_spec = importlib.util.spec_from_file_location("prb_trace", Path(__file__).with_name("trace.py"))
trace = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trace)


def write(folder: Path, data: object) -> Path:
    path = folder / "projects.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def test_no_overrides_file_is_projects_yaml(tmp_path: Path) -> None:
    assert trace.projects(tmp_path / "projects.yaml") == trace.projects()


def test_overrides_replace_settings_and_run_only(tmp_path: Path) -> None:
    public = trace.projects()["shop"]
    run = {"python": "3.9", "env": {"SECRET_KEY": "placeholder"}}
    path = write(tmp_path, {"projects": [
        {"name": "shop", "settings": "myshop.settings_prod", "run": run}]})
    shop = trace.projects(path)["shop"]
    assert shop["settings"] == "myshop.settings_prod"
    assert shop["run"] == run  # replaced whole, not merged
    assert trace.python_minor(shop) == "3.9"
    assert shop["overrides"] and len(shop["overrides"]) == 64
    for key in public.keys() - {"settings", "run"}:
        assert shop[key] == public[key]
    assert "overrides" not in trace.projects(path)["healthchecks"]


@pytest.mark.parametrize("entry, message", [
    ({"name": "no-such-project", "run": {}}, "not in projects.yaml"),
    ({"name": "shop", "commit": "0" * 40}, "only settings and run"),
    ({"name": "shop", "run": {"python": "three"}}, "run.python must be a minor"),
    ({"name": "shop", "run": {"debug": True}}, "run takes only"),
])
def test_bad_overrides_are_refused(tmp_path: Path, entry: dict, message: str) -> None:
    with pytest.raises(SystemExit, match=message):
        trace.projects(write(tmp_path, {"projects": [entry]}))


def jobs_for(monkeypatch: pytest.MonkeyPatch, *argv: str) -> list[tuple[str, str, str]]:
    ran = []

    def fake_observe(p, kind, args):
        ran.append((p["name"], kind, p["settings"]))
        return Path("-")

    monkeypatch.setattr(trace, "observe", fake_observe)
    monkeypatch.setattr(sys, "argv", ["trace.py", *argv])
    assert trace.main() == 0
    return ran


def test_all_with_a_name_runs_both_for_that_project(monkeypatch, tmp_path) -> None:
    ran = jobs_for(monkeypatch, "all", "shop", "--workloads", str(tmp_path))
    assert ran == [("shop", "sweep", "myshop.settings"), ("shop", "workload", "myshop.settings")]


def test_all_without_a_name_runs_every_tuning_project(monkeypatch, tmp_path) -> None:
    ran = jobs_for(monkeypatch, "all", "--workloads", str(tmp_path))
    tuning = [p["name"] for p in trace.projects().values() if p["role"] == "tuning"]
    assert [name for name, _, _ in ran] == [n for n in tuning for _ in (0, 1)]


def test_overrides_come_from_the_workloads_folder(monkeypatch, tmp_path) -> None:
    write(tmp_path, {"projects": [{"name": "shop", "settings": "myshop.other"}]})
    ran = jobs_for(monkeypatch, "workload", "shop", "--workloads", str(tmp_path))
    assert ran == [("shop", "workload", "myshop.other")]


def test_a_single_kind_needs_a_name(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["trace.py", "sweep"])
    with pytest.raises(SystemExit):
        trace.main()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
