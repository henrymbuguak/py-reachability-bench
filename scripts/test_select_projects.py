# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2", "markdown-it-py==3.0.0", "docutils==0.21.2", "pytest==8.3.4"]
# ///
"""Tests for select_projects.py and audit_sample.py, and for their agreement with SELECTION.md.

    uv run scripts/test_select_projects.py

Offline: the search API, clones and Docker are stubbed, and any other network use fails the test.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent))
import audit_sample
import classify_application
import select_projects as sp

ROOT = Path(__file__).resolve().parents[1]
RULE = (ROOT / "SELECTION.md").read_text()
FLAT = " ".join(RULE.replace("\n> ", "\n").split())


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a test reached for the network")
    monkeypatch.setattr(sp.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(sp.time, "sleep", lambda _: None)


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


# --- the text and the scripts say the same thing -----------------------------------------------

def test_text_states_the_scripts_numbers():
    assert RULE.startswith(f"# How new projects are chosen\n\n**Version {sp.RULE_VERSION}, ")
    assert f"`selection-v{sp.RULE_VERSION}`" in FLAT
    assert f"**Stop at exactly {sp.STOP_AT} included projects.**" in FLAT
    assert f"first {sp.PER_LIST:,} results" in FLAT
    assert f"strictly before **{sp.CUTOFF:%Y-%m-%d %H:%M} UTC**" in FLAT
    assert f"no more than {sp.MAX_AGE_DAYS} days before the cutoff" in FLAT
    assert f"**At least {sp.MIN_PINS} exact pins**" in FLAT
    assert f"still running after {sp.INSTALL_TIMEOUT // 60} minutes counts as failed" in FLAT
    assert f"for `{sp.PLATFORM}`" in FLAT.replace("**", "")


def test_text_states_the_searches():
    assert f"`{sp.QUERY.format(fw='django')}`" in FLAT
    assert sp.FRAMEWORKS == ["django", "flask", "fastapi"]
    for fw in sp.FRAMEWORKS[1:]:
        assert f"the same with `{fw}`" in FLAT


def test_text_states_the_python_and_debian_defaults():
    date = sp.CUTOFF.date()
    oldest = next(m for m in sp.MINORS if dt.date.fromisoformat(sp.EOL[m]) >= date)
    assert f"({oldest} for {date})" in FLAT
    assert f"(`{sp.DEBIAN[0]}` for {date})" in FLAT
    earlier = ", ".join(f"`{d}`" for d in sp.DEBIAN[1:-1])
    assert f"({earlier}), then `{sp.DEBIAN[-1]}`" in FLAT


def test_text_lists_every_reason_file_and_licence():
    reasons = FLAT[FLAT.index("one of a fixed list of short reasons"):]
    reasons = reasons[:reasons.index("default branch as observed")]
    assert set(re.findall(r'"([^"]+)"', reasons)) == {r for v in sp.REASONS.values() for r in v}
    for name in [*sp.LOCKFILES, *sp.FALLBACKS, *classify_application.DEPLOY_FILES - {"procfile"}]:
        assert f"`{name}`" in FLAT, name
    for spdx in {name for name, _ in sp.LICENCES}:
        assert spdx in FLAT, spdx
    for path in sp.FROZEN[1:]:
        assert Path(path).name in FLAT[FLAT.index("**What is frozen.**"):][:900], path


def test_text_lists_the_application_test_words():
    step = FLAT[FLAT.index("non-application marker:"):FLAT.index("The script's output (decision")]
    for word in classify_application.NOT_APPLICATION:
        assert re.search(rf"\b{word}\b", step), word
    for phrase in classify_application.NOT_APPLICATION_PHRASES:
        assert f'"{" ".join(phrase)}"' in step
    for word in [*classify_application.SKIP_PREFIXES[:-1], *classify_application.SKIP_WORDS]:
        assert re.search(rf"\b{word}\b", step), word


# --- frozen before the search ------------------------------------------------------------------

@pytest.fixture
def repo(tmp_path, monkeypatch):
    write(tmp_path, dict.fromkeys(sp.FROZEN, "x\n"))

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                       check=True, capture_output=True)
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "x")
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    return SimpleNamespace(path=tmp_path, git=git)


def test_not_frozen_without_the_tag(repo):
    repo.git("tag", "selection-v3")
    repo.git("tag", "selection-v5-fix1")
    assert "tag selection-v5 does not exist" in sp.frozen_problem()


@pytest.mark.parametrize("path", sp.FROZEN)
def test_not_frozen_when_a_file_differs(repo, path):
    repo.git("tag", "selection-v5")
    assert sp.frozen_problem() is None
    (repo.path / path).write_text("changed\n")
    assert path in sp.frozen_problem()


def test_a_tagged_fix_is_accepted_and_the_newest_counts(repo):
    repo.git("tag", "selection-v5")
    for n in range(1, 11):
        (repo.path / sp.FROZEN[1]).write_text(f"fix {n}\n")
        repo.git("commit", "-qam", f"fix {n}")
        repo.git("tag", f"selection-v5-fix{n}")
    assert sp.frozen_problem() is None  # fix10 is newer than fix9


@pytest.mark.parametrize("argv", [["search"], ["run", "--snapshot", "2027-01-01", "--work", "w"]])
def test_nothing_runs_until_frozen(repo, monkeypatch, argv, capsys):
    def never(_):
        raise AssertionError("ran before the rule was frozen")
    monkeypatch.setattr(sp, "cmd_search", never)
    monkeypatch.setattr(sp, "cmd_run", never)
    monkeypatch.setattr(sys, "argv", ["select_projects.py", *argv])
    assert sp.main() == 2
    assert "not run" in capsys.readouterr().err


# --- search ------------------------------------------------------------------------------------

def item(n: int, name: str | None = None) -> dict:
    name = name or f"o/r{n}"
    return {"id": n, "full_name": name, "html_url": f"https://github.com/{name}",
            "clone_url": "unused", "default_branch": "main", "description": ""}


def test_search_saves_all_pages_and_stops_at_a_short_one(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    urls = []

    def github(url):
        urls.append(url)
        page = int(url.rsplit("page=", 1)[1])
        size = 100 if "django" in url or page < 3 else 7
        return {"incomplete_results": False, "items": [item(i) for i in range(size)]}
    monkeypatch.setattr(sp, "github", github)
    assert sp.cmd_search(argparse.Namespace()) == 0
    assert len(urls) == 10 + 3 + 3
    [folder] = (tmp_path / "selection").iterdir()
    assert sorted(p.name for p in folder.iterdir()) == ["django.json", "fastapi.json", "flask.json"]
    assert sp.cmd_search(argparse.Namespace()) == 1  # a snapshot is never re-run


def test_incomplete_results_are_asked_for_again_and_never_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    answers = iter([True, True, False])
    monkeypatch.setattr(sp, "github", lambda _: {"incomplete_results": next(answers), "items": []})
    assert sp.search_page("q", 1)["incomplete_results"] is False
    monkeypatch.setattr(sp, "github", lambda _: {"incomplete_results": True, "items": []})
    with pytest.raises(RuntimeError, match="incomplete"):
        sp.cmd_search(argparse.Namespace())
    assert not (tmp_path / "selection").exists()


def snapshot(root: Path, lists: dict[str, list[dict]], date: str = "2027-01-01") -> Path:
    folder = root / "selection" / f"search-{date}"
    folder.mkdir(parents=True)
    for fw in sp.FRAMEWORKS:
        (folder / f"{fw}.json").write_text(json.dumps({"pages": [{"items": lists.get(fw, [])}]}))
    return folder


def test_lists_are_interleaved_and_repeats_skipped(tmp_path):
    folder = snapshot(tmp_path, {"django": [item(1), item(2), item(5)], "flask": [item(3), item(1)],
                                 "fastapi": [item(4)]})
    order = [(fw, rank, i["id"]) for fw, rank, i in sp.interleaved(folder)]
    assert order == [("django", 1, 1), ("flask", 1, 3), ("fastapi", 1, 4), ("django", 2, 2),
                     ("django", 3, 5)]


# --- run: stopping, corrections, the log --------------------------------------------------------

@pytest.fixture
def bench(tmp_path, monkeypatch):
    """A run over made-up candidates 1, 2, 3...; those in `bad` fail criterion 4."""
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    bad: set[int] = set()

    def decide(i, fw, rank, position, snap, work, do_install, included):
        ok = i["id"] not in bad
        return {"search_snapshot": snap, "rule_version": sp.RULE_VERSION, "position": position,
                "full_name": i["full_name"], "github_id": i["id"], "commit": f"c{i['id']}",
                "decision": "included" if ok else "excluded",
                "reason": None if ok else "no OSI licence", "decided_at": f"t{len(calls)}"}
    calls: list[int] = []

    def counted(i, *a):
        calls.append(i["id"])
        return decide(i, *a)
    monkeypatch.setattr(sp, "decide", counted)

    def run(redo=(), reason=""):
        calls.clear()
        assert sp.cmd_run(argparse.Namespace(snapshot="2027-01-01", work=tmp_path / "w",
                                             no_install=False, redo=list(redo), reason=reason)) == 0
        entries = yaml.safe_load((tmp_path / "selection/log.yaml").read_text())["entries"]
        latest = {e["github_id"]: e for e in entries}
        return entries, [e["github_id"] for e in sp.chosen(latest.values())]
    return SimpleNamespace(run=run, bad=bad, calls=calls, root=tmp_path)


def test_stops_at_exactly_25_and_resumes_without_adding(bench):
    snapshot(bench.root, {"django": [item(n) for n in range(1, 60)]})
    bench.bad.update({1, 2})
    entries, chosen = bench.run()
    assert chosen == list(range(3, 28)) and len(entries) == 27
    entries, chosen = bench.run()
    assert bench.calls == [] and len(chosen) == 25


def test_lists_that_run_out_give_fewer(bench):
    snapshot(bench.root, {"django": [item(n) for n in range(1, 11)]})
    assert bench.run()[1] == list(range(1, 11))


def test_a_correction_keeps_the_first_25_in_search_order(bench):
    snapshot(bench.root, {"django": [item(n) for n in range(1, 60)]})
    bench.bad.add(4)
    assert bench.run()[1] == [1, 2, 3, *range(5, 27)]
    bench.bad.clear()
    entries, chosen = bench.run(redo=["o/r4"], reason="runner bug")
    assert chosen == list(range(1, 26))
    assert entries[-1]["correction_reason"] == "runner bug" and entries[-1]["outcome_changed"]
    bench.bad.add(7)  # and the other way: a removed project is replaced by the next in order
    assert bench.run(redo=["o/r7"], reason="runner bug")[1] == [*range(1, 7), *range(8, 27)]


def test_earlier_snapshots_stay_in_the_log_and_do_not_decide(bench):
    snapshot(bench.root, {"django": [item(1)]})
    old = {"search_snapshot": "2026-11-30", "rule_version": 3, "github_id": 1, "full_name": "o/r1",
           "position": 9, "decision": "excluded", "reason": "no commit before cutoff"}
    (bench.root / "selection/log.yaml").write_text(yaml.safe_dump({"entries": [old]}))
    entries, chosen = bench.run()
    assert entries[0] == old and chosen == [1]
    assert entries[1]["earlier_decision"] == {
        "search_snapshot": "2026-11-30", "rule_version": 3, "decision": "excluded",
        "reason": "no commit before cutoff"}


# --- criteria 1 and 3 ---------------------------------------------------------------------------

def test_commit_is_the_last_before_the_cutoff(monkeypatch):
    log = "a 2024-06-01T00:00:00+00:00\nb 2024-06-01T01:30:00+02:00\nc 2024-05-01T00:00:00+00:00"
    monkeypatch.setattr(sp, "git", lambda *a, **k: log)
    assert sp.choose_commit(Path("x"), "main") == ("b", "2024-06-01T01:30:00+02:00")


@pytest.mark.parametrize("message,gone", [
    ("remote: Repository not found.\nfatal: repository 'https://github.com/o/r/' not found", True),
    ("fatal: could not read Username for 'https://github.com': terminal prompts disabled", True),
    ("fatal: Remote branch main not found in upstream origin", True),
    ("fatal: unable to access: Could not resolve host: github.com", False),
])
def test_a_vanished_repository_is_decided_and_a_network_fault_is_not(
        tmp_path, monkeypatch, message, gone):
    monkeypatch.setattr(sp.subprocess, "run",
                        lambda *a, **k: SimpleNamespace(returncode=128, stderr=message, stdout=""))
    if gone:
        e = sp.decide(item(1), "django", 1, 1, "2027-01-01", tmp_path, True, [])
        assert (e["failed_at_criterion"], e["reason"]) == (1, "repository or branch unavailable")
    else:
        with pytest.raises(RuntimeError):
            sp.decide(item(1), "django", 1, 1, "2027-01-01", tmp_path, True, [])


def test_every_pinned_project_is_left_out_by_id_and_by_commit():
    pinned = sp.pinned()
    assert len(pinned) >= 42
    for p in pinned:
        assert sp.duplicate(item(p["github_id"], "new/name"), "0" * 40, "", "", []), p["name"]
        assert sp.duplicate(item(-1, "new/name"), p["commit"], "", "", []), p["name"]
    assert sp.duplicate(item(-1, "new/name"), "0" * 40, "", "", []) is None


def test_duplicates_within_the_run_and_declared_copies():
    first = {"commit": "c1", "full_name": "o/first"}
    assert "o/first" in sp.duplicate(item(-1, "n/n"), "c1", "", "", [first])
    assert sp.duplicate(item(-1, "n/n"), "c2", "A fork of thing", "", []) == "fork of"
    assert sp.duplicate(item(-1, "n/n"), "c2", "Based on thing", "", []) is None


def test_used_repositories_are_left_out_by_id_or_address():
    used = sp.used()
    assert len(used) == 224 and len({u["repo"].lower() for u in used}) == 224
    assert all({"repo", "github_id", "why"} == u.keys() for u in used)
    assert all(type(u["github_id"]) is int for u in used)  # an address alone misses renames
    assert not {u["github_id"] for u in used} & {p["github_id"] for p in sp.pinned()}
    for u in used:
        name = u["repo"].removeprefix("https://github.com/")
        assert sp.already_used(item(-1, name.upper()))
        assert sp.already_used(item(u["github_id"], "renamed/repo"))
    assert sp.already_used(item(-1, "someone/else")) is None


# --- criterion 5: lockfiles for one environment -------------------------------------------------

POETRY_PROJECT = """
[tool.poetry.dependencies]
python = "^3.8"
Django = "^4.2"
uvicorn = {version = "*", extras = ["standard"]}
winonly = {version = "*", markers = "sys_platform == 'win32'"}
My_Fork = {git = "https://example.com/fork.git"}
mysql = {version = "*", optional = true}
[tool.poetry.group.dev.dependencies]
pytest = "*"
"""
POETRY_LOCK = """
[[package]]
name = "django"
version = "4.2.1"
python-versions = ">=3.8"
[package.dependencies]
numpy = [{version = ">=1.20,<1.25", markers = "python_version < \\"3.9\\""}, {version = ">=1.26", markers = "python_version >= \\"3.9\\""}]
[[package]]
name = "numpy"
version = "1.24.4"
python-versions = ">=3.8"
[[package]]
name = "numpy"
version = "1.26.4"
python-versions = ">=3.9"
[[package]]
name = "uvicorn"
version = "0.29.0"
python-versions = ">=3.8"
[package.dependencies]
httptools = {version = "*", optional = true, markers = "extra == \\"standard\\""}
colorama = {version = "*", markers = "sys_platform == \\"win32\\""}
h2extra = {version = "*", optional = true, markers = "extra == \\"http2\\""}
[[package]]
name = "httptools"
version = "0.6.1"
python-versions = "*"
[[package]]
name = "h2extra"
version = "1.0"
python-versions = "*"
[[package]]
name = "colorama"
version = "0.4.6"
python-versions = "*"
[[package]]
name = "winonly"
version = "1.0"
python-versions = "*"
[[package]]
name = "my-fork"
version = "1.0"
python-versions = "*"
[package.dependencies]
forkdep = "*"
[package.source]
type = "git"
url = "https://example.com/fork.git"
[[package]]
name = "forkdep"
version = "2.0"
python-versions = "*"
[[package]]
name = "mysql"
version = "1.0"
python-versions = "*"
[[package]]
name = "pytest"
version = "8.0.0"
python-versions = "*"
"""


@pytest.mark.parametrize("minor,numpy", [("3.8", "1.24.4"), ("3.11", "1.26.4")])
def test_poetry_main_group(tmp_path, minor, numpy):
    write(tmp_path, {"pyproject.toml": POETRY_PROJECT, "poetry.lock": POETRY_LOCK})
    assert sp.lockfile_pins(tmp_path, "poetry.lock", minor) == {
        "django": "4.2.1", "numpy": numpy, "uvicorn": "0.29.0", "httptools": "0.6.1",
        "forkdep": "2.0"}


def test_pipfile_and_pdm_locks(tmp_path):
    pipfile = {"default": {"Django": {"version": "==4.2.1"},
                           "pywin32": {"version": "==306", "markers": "sys_platform == 'win32'"},
                           "fork": {"git": "https://example.com/x.git", "ref": "abc"}},
               "develop": {"pytest": {"version": "==8.0.0"}}}
    pdm = """
[[package]]
name = "flask"
version = "3.0.0"
requires_python = ">=3.8"
groups = ["default"]
[[package]]
name = "pytest"
version = "8.0.0"
groups = ["test"]
[[package]]
name = "tomli"
version = "2.0.1"
groups = ["default", "test"]
marker = "python_version < \\"3.11\\""
"""
    write(tmp_path, {"Pipfile.lock": json.dumps(pipfile), "pdm.lock": pdm})
    assert sp.lockfile_pins(tmp_path, "Pipfile.lock", "3.11") == {"django": "4.2.1"}
    assert sp.lockfile_pins(tmp_path, "pdm.lock", "3.11") == {"flask": "3.0.0"}
    assert set(sp.lockfile_pins(tmp_path, "pdm.lock", "3.8")) == {"flask", "tomli"}


@pytest.mark.parametrize("name,text", [("poetry.lock", "not = = toml"), ("poetry.lock", ""),
                                       ("Pipfile.lock", "{"), ("Pipfile.lock", "[]"),
                                       ("pdm.lock", "[[package]]\nname = 'x'\n")])
def test_an_unreadable_lockfile_has_no_pins(tmp_path, name, text):
    write(tmp_path, {name: text})
    assert sp.dependency_file(tmp_path, "3.11") == ([name], "lockfile", {})


def test_uv_lock_falls_through_and_file_order(tmp_path):
    write(tmp_path, {"uv.lock": "", "requirements/base.txt": "a==1\n"})
    assert sp.dependency_file(tmp_path, "3.11")[0] == ["requirements/base.txt"]
    write(tmp_path, {"requirements.txt": "a==1\nb>=2\nc==1.*\n"})
    assert sp.dependency_file(tmp_path, "3.11")[::2] == (["requirements.txt"], {"a": "1"})
    write(tmp_path, {"Dockerfile": "FROM x AS b\nRUN pip install -r dev.txt\nFROM python:3.11\n"
                                   "RUN uv pip install -r requirements/base.txt\n"})
    assert sp.dependency_file(tmp_path, "3.11")[1] == "Dockerfile"


# --- criterion 6: Python version, image and attempts --------------------------------------------

@pytest.mark.parametrize("files,expected", [
    ({"runtime.txt": "python-3.11.4"}, "3.11"),
    ({"Dockerfile": "FROM python:3.10-slim\n"}, "3.10"),
    ({"Dockerfile": "FROM python:3-alpine3.12\n"}, None),
    ({"pyproject.toml": '[tool.poetry.dependencies]\npython = "^3.9"\n'}, "3.9"),
    ({"pyproject.toml": '[project]\nrequires-python = ">=3.10"\n'}, "3.10"),
    ({".github/workflows/ci.yml": 'python-version: ["3.9", "3.10"]\n'}, "3.9"),
    ({}, None),
])
def test_stated_python(tmp_path, files, expected):
    assert sp.stated_python(write(tmp_path, files))[0] == expected


def docker(monkeypatch, published: set[str], installs):
    """Stub docker: `manifest inspect` knows `published`; `run` returns installs(image)."""
    ran = []

    def run(cmd, **_):
        if cmd[1] == "manifest":
            ok = cmd[3] in published
            return SimpleNamespace(returncode=0 if ok else 1, stdout="",
                                   stderr="" if ok else "no such manifest: x")
        if cmd[1] == "kill":
            ran.append("kill")
            return None
        image = next(a for a in cmd if a.startswith("python:"))
        ran.append(image)
        code, text = installs(image)
        return SimpleNamespace(returncode=code, stdout=text, stderr="")
    monkeypatch.setattr(sp.subprocess, "run", run)
    monkeypatch.setattr(sp, "_images", {})
    return ran


def test_debian_release_order(monkeypatch):
    docker(monkeypatch, {"python:3.8-bookworm", "python:3.8-buster", "python:3.6-buster",
                         "python:3.6-stretch", "python:3.14-trixie"}, None)
    assert [sp.image_for(m) for m in ("3.8", "3.6", "3.14", "3.5")] == [
        "python:3.8-bookworm", "python:3.6-buster", "python:3.14-trixie", None]


def test_an_unclear_registry_answer_stops_the_run(monkeypatch):
    monkeypatch.setattr(sp.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=1, stderr="toomanyrequests: rate limit", stdout=""))
    with pytest.raises(RuntimeError, match="can't tell"):
        sp.published("python:3.8-bookworm")


ALL = {f"python:{m}-bookworm" for m in sp.MINORS}


def test_three_versions_at_most_and_network_faults_do_not_count(tmp_path, monkeypatch):
    ran = docker(monkeypatch, ALL, lambda _: (1, "ERROR: broken pin"))
    used, tried = sp.install(tmp_path, ["requirements.txt"], "Dockerfile", "3.9")
    assert used is None and [t["python"] for t in tried] == ["3.9", "3.10", "3.11"]
    answers = iter([(1, "ReadTimeout"), (1, "ReadTimeout"), (0, "")])
    ran = docker(monkeypatch, ALL, lambda _: next(answers))
    assert sp.install(tmp_path, ["requirements.txt"], "Dockerfile", "3.9")[0] == "3.9"
    assert len(ran) == 3


def test_an_endless_install_is_killed_and_counts_as_failed(tmp_path, monkeypatch):
    def endless(image):
        if "3.9" in image:
            raise subprocess.TimeoutExpired("docker", 1)
        return 0, ""
    ran = docker(monkeypatch, ALL, endless)
    used, tried = sp.install(tmp_path, ["requirements.txt"], "Dockerfile", "3.9")
    assert used == "3.10" and "still running" in tried[0]["last_error"] and "kill" in ran


def test_a_lockfile_that_is_nearly_empty_for_a_version_does_not_pass(tmp_path, monkeypatch):
    ran = docker(monkeypatch, ALL, lambda _: (0, ""))
    lock = "".join(f'[[package]]\nname = "p{n}"\nversion = "1"\nrequires_python = ">=3.10"\n'
                   'groups = ["default"]\n' for n in range(10))
    write(tmp_path, {"pdm.lock": lock})
    used, tried = sp.install(tmp_path, ["pdm.lock"], "lockfile", "3.9")
    assert used == "3.10" and tried[0]["last_error"].startswith("0 pins")
    assert ran == ["python:3.10-bookworm"]


# --- audit sample -------------------------------------------------------------------------------

def test_audit_reproduces_the_first_sample_and_leaves_it_out_of_later_ones(tmp_path, monkeypatch):
    first = yaml.safe_load((ROOT / "selection/audit-2026-11-30.yaml").read_text())["sample"]
    drawn = audit_sample.draw("2026-11-30")["sample"]
    assert [s["github_id"] for s in drawn] == [s["github_id"] for s in first]

    monkeypatch.setattr(audit_sample, "ROOT", tmp_path)
    ids = [s["github_id"] for s in first]
    entries = [{"search_snapshot": "2027-01-01", "rule_version": 4, "github_id": i, "position": n,
                "full_name": f"o/{i}", "commit": "c",
                "classifier": {"decision": "included" if n % 2 else "excluded", "step": "2.3",
                               "reason": None, "matched": []}}
               for n, i in enumerate([*ids, *range(1, 31)])]
    write(tmp_path, {"selection/log.yaml": yaml.safe_dump({"entries": entries}),
                     "selection/audit-2026-11-30.yaml": yaml.safe_dump({"sample": first})})
    later = audit_sample.draw("2027-01-01")
    assert later["population"] == {"included": 15, "excluded": 15} and len(later["sample"]) == 30
    assert not set(ids) & {s["github_id"] for s in later["sample"]}


if __name__ == "__main__":
    sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", __file__]))
