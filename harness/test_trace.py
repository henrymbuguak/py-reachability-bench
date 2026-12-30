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
    ({"name": "shop", "commit": "0" * 40}, "only settings, run and also_installs"),
    ({"name": "shop", "run": {"resolver": "2020"}}, "run.resolver is legacy"),
    ({"name": "shop", "run": {"python": "three"}}, "run.python must be a version"),
    ({"name": "shop", "run": {"python": "3.12.2.1"}}, "run.python must be a version"),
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


def test_a_probe_runs_alone_for_its_project(monkeypatch, tmp_path) -> None:
    ran = jobs_for(monkeypatch, "probe", "shop", "--probe", "ghsa-xxxx-poc",
                   "--workloads", str(tmp_path))
    assert ran == [("shop", "probe", "myshop.settings")]


@pytest.mark.parametrize("argv", [
    ["probe", "shop"],                                   # no --probe
    ["workload", "shop", "--probe", "ghsa-xxxx-poc"],    # --probe on another kind
    ["probe", "shop", "--probe", "../workload"],         # not an ID: a path
    ["probe", "shop", "--probe", "GHSA-X"],              # IDs are lower case
])
def test_bad_probe_arguments_are_refused(monkeypatch, argv) -> None:
    monkeypatch.setattr(sys, "argv", ["trace.py", *argv])
    with pytest.raises(SystemExit) as exc:
        trace.main()
    assert exc.value.code == 2


def test_a_probe_runs_with_its_workloads_start_up_services_and_server(monkeypatch, tmp_path):
    netbox = trace.projects()["netbox"]
    (tmp_path / "probes" / "netbox").mkdir(parents=True)
    (tmp_path / "probes" / "netbox" / "one.py").write_text("def run(**kw):\n    return []\n")
    (tmp_path / "netbox.py").write_text("def setup(**kw):\n    return {}\n")
    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        if "/harness/observe.py" in cmd:
            out = tmp_path / "out" / "netbox" / "probes" / "one.json"
            out.write_text("{}")
        stdout = "sha256:abc|{}" if cmd[:3] == ["docker", "image", "inspect"] else ""
        return trace.subprocess.CompletedProcess(cmd, 0, stdout, "")

    monkeypatch.setattr(trace, "build", lambda p, clones, rebuild: "prb/netbox:test")
    monkeypatch.setattr(trace, "start_services", lambda p, s: "net")
    monkeypatch.setattr(trace, "stop_services", lambda p, s, n: None)
    monkeypatch.setattr(trace.subprocess, "run", fake_run)
    args = trace.argparse.Namespace(workloads=tmp_path, out=tmp_path / "out", clones=tmp_path,
                                    rebuild=False, probe="one")
    path = trace.observe(netbox, "probe", args)
    assert path == tmp_path / "out" / "netbox" / "probes" / "one.json"
    cmd = next(c for c in commands if "/harness/observe.py" in c)
    assert cmd[cmd.index("--workload") + 1] == "/workloads/probes/netbox/one.py"
    assert cmd[cmd.index("--base") + 1] == "/workloads/netbox.py"
    assert cmd[cmd.index("--out") + 1] == "/out/one.json"
    assert cmd[cmd.index("--network") + 1] == "net"
    assert any(a.startswith("PRB_SERVER=") for a in cmd) == bool(netbox["run"].get("server"))
    bench = json.loads(path.read_text())["bench"]
    assert bench["kind"] == "probe" and bench["probe"] == "one" and len(bench["base_sha256"]) == 64


def test_also_installs_can_be_given_in_the_overrides(tmp_path: Path) -> None:
    extra = {"packages": ["gunicorn==20.1.0"], "source": "Dockerfile"}
    shop = trace.projects(write(tmp_path, {"projects": [
        {"name": "shop", "also_installs": extra}]}))["shop"]
    assert shop["also_installs"] == extra
    assert trace.install_key(shop) == "requirements.txt+gunicorn==20.1.0"


def test_the_legacy_resolver_is_part_of_what_an_image_is_installed_from() -> None:
    shop = trace.projects()["shop"]
    assert trace.resolver(shop) == "default"
    assert "resolver" not in trace.install_key(shop)  # existing images stay valid
    legacy = {**shop, "run": {**(shop.get("run") or {}), "resolver": "legacy"}}
    assert trace.resolver(legacy) == "legacy"
    assert trace.install_key(legacy) == "requirements.txt+resolver:legacy"


def test_the_legacy_resolver_reaches_pip(monkeypatch, tmp_path) -> None:
    shop = trace.projects()["shop"]
    legacy = {**shop, "run": {**(shop.get("run") or {}), "resolver": "legacy"}}
    seen = []

    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["docker", "run"]:
            seen.append(cmd)
            raise SystemExit("stop after the install command")
        return trace.subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(trace, "needs_install", lambda p, tag, rebuild: True)
    monkeypatch.setattr(trace, "ensure_clone", lambda p, clones: tmp_path)
    monkeypatch.setattr(trace, "export_tree", lambda p, clone, tree: tree.mkdir())
    monkeypatch.setattr(trace.subprocess, "run", fake_run)
    with pytest.raises(SystemExit):
        trace.build(legacy, tmp_path, False)
    cmd = seen[0]
    pip_args = cmd[cmd.index(trace.cutoff(legacy)) + 1:]
    assert pip_args[0] == "--use-deprecated=legacy-resolver"
    assert pip_args[1:] == ["-r", "/src/requirements.txt"]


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


def test_os_changed_reads_the_image_label() -> None:
    assert trace.os_changed("") == {}
    assert trace.os_changed(
        "libldap-2.4-2=2.4.47+dfsg-3+deb10u7>2.4.47+dfsg-3+deb10u6,libsasl2-2=1:2.1>1:2.0") == {
        "libldap-2.4-2": {"image": "2.4.47+dfsg-3+deb10u7", "installed": "2.4.47+dfsg-3+deb10u6"},
        "libsasl2-2": {"image": "1:2.1", "installed": "1:2.0"},
    }


def test_the_install_retries_os_packages_with_the_snapshot_pinned_only_on_failure() -> None:
    script = trace.INSTALL
    plain = script.index("$install $PRB_OS_PACKAGES")
    pinned = script.index("Pin-Priority: 1001")
    assert plain < pinned < script.index("--allow-downgrades $PRB_OS_PACKAGES")
    assert "prb_os: changed " in script and "prb_os: apt: " in script


def fake_docker(failing: str):
    """A docker that fails on the command whose arguments contain `failing`, and logs all."""
    log = []

    def run(cmd, **kwargs):
        log.append(cmd)
        if failing in cmd:
            return trace.subprocess.CompletedProcess(
                cmd, 125, "", "docker: Error response from daemon: pull access denied.\n")
        return trace.subprocess.CompletedProcess(cmd, 0, "", "")
    return run, log


@pytest.mark.parametrize("failing", ["postgres:13.3", "redis:6.2.3"])
def test_a_service_that_fails_to_start_reports_docker_and_leaves_nothing(monkeypatch, failing):
    netbox = trace.projects()["netbox"]
    run, log = fake_docker(failing)
    monkeypatch.setattr(trace.subprocess, "run", run)
    with pytest.raises(SystemExit, match="pull access denied") as exc:
        trace.start_services(netbox, netbox["run"]["services"])
    assert "exit status 125" in str(exc.value)
    failed_at = next(i for i, c in enumerate(log) if failing in c)
    cleanup = [c for c in log[failed_at + 1:] if c[:3] in (["docker", "rm", "-f"],
                                                          ["docker", "network", "rm"])]
    assert ["docker", "rm", "-f", "prb-netbox-postgres"] in cleanup
    assert ["docker", "rm", "-f", "prb-netbox-redis"] in cleanup
    assert ["docker", "network", "rm", "prb-netbox"] in cleanup


def test_a_service_that_never_becomes_ready_leaves_nothing(monkeypatch):
    netbox = trace.projects()["netbox"]
    log = []

    def run(cmd, **kwargs):
        log.append(cmd)
        code = 1 if cmd[:2] == ["docker", "exec"] else 0
        return trace.subprocess.CompletedProcess(cmd, code, "", "")

    monkeypatch.setattr(trace.subprocess, "run", run)
    monkeypatch.setattr(trace.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit, match="never became ready"):
        trace.start_services(netbox, netbox["run"]["services"])
    assert log[-1] == ["docker", "network", "rm", "prb-netbox"]


def test_also_installs_are_part_of_what_an_image_is_installed_from(monkeypatch) -> None:
    shop = {**trace.projects()["shop"],
            "also_installs": {"packages": ["gunicorn==19.9.0", "supervisor"], "source": "test"}}
    assert trace.install_key(shop) == "requirements.txt+gunicorn==19.9.0,supervisor"
    assert trace.install_key(trace.projects()["shop"]) == "requirements.txt"  # unchanged
    monkeypatch.setattr(trace, "installed_from", lambda tag: "requirements.txt")
    assert trace.needs_install(shop, trace.tag_for(shop), False) is True
    monkeypatch.setattr(trace, "installed_from", lambda tag: trace.install_key(shop))
    assert trace.needs_install(shop, trace.tag_for(shop), False) is False


def test_also_installs_take_a_package_at_a_full_commit_only() -> None:
    zipped = "lib@https://github.com/some-one/lib/archive/{}.zip"
    data = yaml.safe_load((trace.ROOT / "projects.yaml").read_text())
    shop = data["projects"][0]
    for package, accepted in ((zipped.format("a" * 40), True), (zipped.format("main"), False),
                              (zipped.format("a" * 40).replace("github.com", "example.org"), False),
                              (zipped.format("a" * 40).replace("@", " @ "), False)):
        shop["also_installs"] = {"packages": [package], "source": "test"}
        assert (not any("also_installs" in m for m in trace.check(data, None))) is accepted, package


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
    assert script.index("prb_os: in image") < script.index("$install $PRB_OS_PACKAGES")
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



@pytest.mark.parametrize("selection,image", [
    ("hand", "python:3.8-buster"), ("rule-v3", "python:3.8-buster"),
    ("rule-v4", "python:3.8-bookworm")])
def test_the_image_follows_the_selection_version(monkeypatch, selection, image):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(trace.selection_v3, "_images", {})
    monkeypatch.setattr(trace.select_projects, "_images", {})
    p = {"name": "x", "selection": selection, "python": {"version": "3.8", "source": "x"}}
    assert trace.base_image(p) == image


def test_a_stated_patch_version_picks_the_image_and_names_it(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(trace, "image_is_here", lambda tag: True)
    shop = trace.projects(write(tmp_path, {"projects": [{"name": "shop", "run": {"python": "3.9.18"}}]}))["shop"]
    assert trace.python_minor(shop) == "3.9"  # what lockfile markers are read with
    assert trace.base_image(shop).startswith("python:3.9.18-")
    assert trace.tag_for(shop).split("-fd")[0].endswith("-py3.9.18")
    # the project's own statement still gives a minor only
    stated = {**shop, "run": None, "python": {"version": "3.9.18", "source": "x"}}
    assert trace.base_image(stated).startswith("python:3.9-")
    assert trace.tag_for(stated).endswith("-py3.9")


@pytest.mark.parametrize("selection,first,later", [
    ("rule-v3", "python:3.8-buster", "python:3.8-bullseye"),
    ("rule-v4", "python:3.8-bookworm", "python:3.8-bullseye")])
@pytest.mark.parametrize("here", [True, False])
def test_docker_hub_is_asked_only_for_an_image_that_is_not_here(
        monkeypatch, selection, first, later, here):
    asked = []

    def fake_run(cmd, **kwargs):
        assert cmd[:3] in (["docker", "image", "inspect"], ["docker", "manifest", "inspect"])
        if cmd[1] == "image":
            return subprocess.CompletedProcess(cmd, 0 if here and cmd[3] == first else 1, "", "")
        asked.append(cmd[3])
        return subprocess.CompletedProcess(cmd, 0 if cmd[3] == later else 1, "",
                                           "" if cmd[3] == later else "no such manifest")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(trace.selection_v3, "_images", {})
    monkeypatch.setattr(trace.select_projects, "_images", {})
    p = {"name": "x", "selection": selection, "python": {"version": "3.8", "source": "x"}}
    assert trace.base_image(p) == (first if here else later)
    assert asked == ([] if here else [first, later])


@pytest.mark.parametrize("selection,pins", [
    ("hand", {"django": "3.2", "pywin32": "300"}), ("rule-v3", {"django": "3.2", "pywin32": "300"}),
    ("rule-v4", {"django": "3.2"})])
def test_the_lockfile_reading_follows_the_selection_version(tmp_path, selection, pins):
    write_lock = {"default": {"django": {"version": "==3.2"}, "pywin32": {
        "version": "==300", "markers": "sys_platform == 'win32'"}}}
    (tmp_path / "Pipfile.lock").write_text(json.dumps(write_lock))
    p = {"name": "x", "selection": selection, "python": {"version": "3.8", "source": "x"}}
    assert trace.lockfile_pins(p, tmp_path, "Pipfile.lock") == pins


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
