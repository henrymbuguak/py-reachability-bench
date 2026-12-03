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
import json
import subprocess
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


def test_overrides_hash_covers_only_the_projects_own_entry(tmp_path: Path) -> None:
    shop = {"name": "shop", "settings": "myshop.settings_prod", "run": {"python": "3.9"}}
    alone = trace.projects(write(tmp_path, {"projects": [shop]}))["shop"]["overrides"]
    other = {"name": "healthchecks", "run": {"env": {"SECRET_KEY": "placeholder"}}}
    beside = trace.projects(write(tmp_path, {"projects": [other, shop]}))["shop"]["overrides"]
    assert alone == beside  # another project's entry does not change it
    reordered = {"run": {"python": "3.9"}, "settings": "myshop.settings_prod", "name": "shop"}
    assert trace.projects(write(tmp_path, {"projects": [reordered]}))["shop"]["overrides"] == alone
    changed = {**shop, "run": {"python": "3.8"}}
    assert trace.projects(write(tmp_path, {"projects": [changed]}))["shop"]["overrides"] != alone
    assert alone == trace.entry_sha256(shop)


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


@pytest.mark.parametrize("label, rebuild, expected", [
    (None, False, True),                       # no image yet
    ("", False, True),                         # built before requirements were recorded
    ("requirements.txt,other.txt", False, True),   # requirements changed since
    ("requirements.txt", False, False),        # up to date
    ("requirements.txt", True, True),          # --rebuild
])
def test_an_image_is_reused_only_if_installed_from_the_same_requirements(
        monkeypatch, label, rebuild, expected) -> None:
    monkeypatch.setattr(trace, "installed_from", lambda tag: label)
    shop = trace.projects()["shop"]
    assert shop["requirements"] == ["requirements.txt"]
    assert trace.needs_install(shop, trace.tag_for(shop), rebuild) is expected


def test_services_run_on_the_apps_platform(monkeypatch) -> None:
    netbox = trace.projects()["netbox"]
    started = []

    def fake_run(cmd, **kwargs):
        if cmd[:3] == ["docker", "run", "-d"]:
            started.append(cmd)
        return trace.subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(trace.subprocess, "run", fake_run)
    trace.start_services(netbox, netbox["run"]["services"])
    assert len(started) == 2
    for cmd in started:
        assert cmd[cmd.index("--platform") + 1] == trace.PLATFORM


def test_also_installs_are_part_of_what_an_image_is_installed_from(monkeypatch) -> None:
    shop = {**trace.projects()["shop"],
            "also_installs": {"packages": ["gunicorn==19.9.0", "supervisor"], "source": "test"}}
    assert trace.install_key(shop) == "requirements.txt+gunicorn==19.9.0,supervisor"
    assert trace.install_key(trace.projects()["shop"]) == "requirements.txt"  # unchanged
    monkeypatch.setattr(trace, "installed_from", lambda tag: "requirements.txt")
    assert trace.needs_install(shop, trace.tag_for(shop), False) is True
    monkeypatch.setattr(trace, "installed_from", lambda tag: trace.install_key(shop))
    assert trace.needs_install(shop, trace.tag_for(shop), False) is False


@pytest.mark.parametrize("also", [
    {"packages": ["gunicorn==19.9.0"]},                       # no source
    {"packages": [], "source": "Dockerfile"},                  # nothing to install
    {"packages": ["gunicorn 19.9.0"], "source": "Dockerfile"},  # not a requirement
    {"packages": ["-r other.txt"], "source": "Dockerfile"},     # an option, not a package
    {"os": [], "source": "Dockerfile"},                        # nothing to install
    {"os": ["optipng"]},                                       # no source
    {"os": ["optipng=0.7.7-1"], "source": "Dockerfile"},       # a version: the snapshot pins it
    {"os": ["Tesseract OCR"], "source": "Dockerfile"},         # not a Debian package name
    {"os": ["optipng"], "apk": ["optipng"], "source": "x"},    # an unknown field
])
def test_bad_also_installs_are_refused(also: dict) -> None:
    data = yaml.safe_load((trace.ROOT / "projects.yaml").read_text())
    shop = next(p for p in data["projects"] if p["name"] == "shop")
    shop["also_installs"] = also
    assert any("also_installs" in m for m in trace.check(data, None))


def test_good_os_installs_are_accepted() -> None:
    data = yaml.safe_load((trace.ROOT / "projects.yaml").read_text())
    shop = next(p for p in data["projects"] if p["name"] == "shop")
    shop["also_installs"] = {"os": ["optipng", "libpq5", "g++"], "source": "Dockerfile apt-get"}
    assert trace.check(data, None) == []
    shop["also_installs"]["packages"] = ["gunicorn==19.9.0"]
    assert trace.check(data, None) == []


def test_os_packages_are_part_of_what_an_image_is_installed_from(monkeypatch) -> None:
    public = trace.projects()["shop"]
    shop = {**public, "also_installs": {"os": ["optipng", "ghostscript"], "source": "test"}}
    assert trace.install_key(shop) == "requirements.txt+os:optipng,ghostscript"
    both = {**public, "also_installs": {"packages": ["gunicorn==19.9.0"], "os": ["optipng"],
                                        "source": "test"}}
    assert trace.install_key(both) == "requirements.txt+gunicorn==19.9.0+os:optipng"
    monkeypatch.setattr(trace, "has_label", lambda tag, name: True)
    monkeypatch.setattr(trace, "installed_from", lambda tag: "requirements.txt+os:optipng")
    assert trace.needs_install(shop, trace.tag_for(shop), False) is True  # the list changed
    monkeypatch.setattr(trace, "installed_from", lambda tag: trace.install_key(shop))
    assert trace.needs_install(shop, trace.tag_for(shop), False) is False


def test_os_packages_the_image_already_has_are_recorded(monkeypatch) -> None:
    public = trace.projects()["shop"]
    shop = {**public, "also_installs": {"os": ["optipng"], "source": "test"}}
    monkeypatch.setattr(trace, "installed_from", lambda tag: trace.install_key(shop))
    # an image from before the origin was recorded is reinstalled; one that records it is not
    monkeypatch.setattr(trace, "has_label", lambda tag, name: False)
    assert trace.needs_install(shop, trace.tag_for(shop), False) is True
    monkeypatch.setattr(trace, "has_label", lambda tag, name: True)
    assert trace.needs_install(shop, trace.tag_for(shop), False) is False
    # without OS packages the label does not matter
    monkeypatch.setattr(trace, "installed_from", lambda tag: trace.install_key(public))
    monkeypatch.setattr(trace, "has_label", lambda tag, name: False)
    assert trace.needs_install(public, trace.tag_for(public), False) is False
    # the install step names what was there before apt ran, and refuses a name that installs
    # nothing under itself (a virtual package), whose version would go unrecorded
    script = trace.INSTALL
    assert script.index("prb_os: in image") < script.index("install -y --no-install-recommends")
    assert "is not installed under that name" in script


def test_a_missing_label_is_told_apart_from_an_empty_one(monkeypatch) -> None:
    # docker's `index .Config.Labels "x"` prints "" for both; the labels are read as JSON
    def inspect(labels):
        out = subprocess.CompletedProcess([], 0, stdout=json.dumps(labels) + "\n", stderr="")
        monkeypatch.setattr(trace.subprocess, "run", lambda *a, **k: out)

    inspect({"prb.requirements": "requirements.txt", "prb.os_from_image": ""})
    assert trace.has_label("t", "prb.os_from_image") is True
    assert trace.installed_from("t") == "requirements.txt"
    inspect({"prb.requirements": "requirements.txt"})
    assert trace.has_label("t", "prb.os_from_image") is False
    inspect(None)  # an image with no labels at all
    assert trace.installed_from("t") == "" and trace.has_label("t", "x") is False
    monkeypatch.setattr(trace.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        [], 1, stdout="", stderr="No such image"))
    assert trace.installed_from("t") is None


def test_os_packages_come_from_the_snapshot_at_the_cutoff() -> None:
    shop = trace.projects()["shop"]
    assert trace.os_snapshot(shop) is None  # nothing to install, no snapshot
    shop = {**shop, "also_installs": {"os": ["optipng"], "source": "test"}}
    stamp = str(shop["commit_date"]).replace("-", "") + "T235959Z"
    assert trace.os_snapshot(shop) == f"http://snapshot.debian.org/archive/debian/{stamp}/"
    assert "PRB_OS_PACKAGES" in trace.INSTALL and "Check-Valid-Until=false" in trace.INSTALL
    # the OS packages go in before pip, which may build against them
    assert trace.INSTALL.index("apt-get") < trace.INSTALL.index("pip install")


def test_a_single_kind_needs_a_name(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["trace.py", "sweep"])
    with pytest.raises(SystemExit):
        trace.main()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
