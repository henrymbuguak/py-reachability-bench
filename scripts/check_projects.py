# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Check projects.yaml: schema, unique names, full commits, and roles.

    uv run scripts/check_projects.py                 # the file alone, offline
    uv run scripts/check_projects.py --clones DIR    # also: each pin exists in DIR/<owner>__<repo>,
                                                     # with the stated commit date and files

Exits non-zero and lists every problem it finds.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"^[0-9a-f]{40}$")
# also_installs.packages: a pip requirement without spaces, or a package at a pinned GitHub commit
PACKAGE = re.compile(r"[A-Za-z0-9][\w.\-\[\],]*(?:[=<>!~]=?[\w.*+!\-]+)?")
ARCHIVE = re.compile(r"[A-Za-z0-9][\w.\-]*@https://github\.com/[\w.-]+/[\w.-]+/archive/[0-9a-f]{40}\.zip")
REPO = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)$")
FRAMEWORKS = {"django", "flask", "fastapi", "none"}
ROLES = {"tuning", "held-out"}
REQUIRED = {"name", "repo", "commit", "commit_date", "framework", "licence", "role", "python",
            "requirements", "settings", "selection"}
MIN_PROJECTS = 10


def check(data: dict[str, Any], clones: Path | None) -> list[str]:
    problems: list[str] = []
    if data.get("schema") != 1:
        problems.append("schema must be 1")
    projects = data.get("projects") or []
    names: set[str] = set()
    repos: set[str] = set()
    ids: set[int] = set()
    for p in projects:
        label = p.get("name", "?")
        missing = REQUIRED - p.keys()
        if missing:
            problems.append(f"{label}: missing {sorted(missing)}")
            continue
        if label in names:
            problems.append(f"{label}: duplicate name")
        names.add(label)
        if p["repo"] in repos:
            problems.append(f"{label}: repository pinned twice")
        repos.add(p["repo"])
        # Selection leaves pinned projects out by repository id, so each one must have it.
        if not isinstance(p.get("github_id"), int):
            problems.append(f"{label}: github_id must be the GitHub repository id")
        elif p["github_id"] in ids:
            problems.append(f"{label}: github_id pinned twice")
        ids.add(p.get("github_id"))
        if not REPO.match(p["repo"]):
            problems.append(f"{label}: repo is not a GitHub URL")
        if not SHA.match(str(p["commit"])):
            problems.append(f"{label}: commit is not a full 40-character SHA")
        if p["framework"] not in FRAMEWORKS:
            problems.append(f"{label}: framework {p['framework']!r} not in {sorted(FRAMEWORKS)}")
        if p["selection"] != "hand" and not re.fullmatch(r"rule-v\d+", str(p["selection"])):
            problems.append(f"{label}: selection must be hand or rule-v<version>")
        if p["role"] not in ROLES:
            problems.append(f"{label}: role {p['role']!r} not in {sorted(ROLES)}")
        if p["role"] == "tuning" and not p.get("why_tuning"):
            problems.append(f"{label}: a tuning project needs why_tuning")
        if p["role"] == "held-out" and p["licence"] is None:
            problems.append(f"{label}: a held-out project needs a licence")
        if p["framework"] != "django" and p["settings"] is not None:
            problems.append(f"{label}: settings is only for Django projects")
        py = p["python"]
        if py is not None and not (isinstance(py, dict) and {"version", "source"} <= py.keys()):
            problems.append(f"{label}: python is null or {{version, source}}")
        run = p.get("run")
        if run is not None:
            if not isinstance(run, dict) or not set(run) <= {"python", "env", "files", "root", "services", "server", "resolver"}:
                problems.append(f"{label}: run takes only python, env, files, root, services, "
                                "server and resolver")
            else:
                if "resolver" in run and run["resolver"] != "legacy":
                    problems.append(f"{label}: run.resolver is legacy, or left out")
                if "python" in run and not re.fullmatch(r"3\.\d+(\.\d+)?", str(run["python"])):
                    problems.append(f"{label}: run.python must be a version such as 3.8 or 3.8.18")
                for key in ("env", "files"):
                    if key in run and not (isinstance(run[key], dict) and all(
                            isinstance(v, str) for v in run[key].values())):
                        problems.append(f"{label}: run.{key} must map names to strings")
        for s in ((run or {}).get("services") or []) if isinstance(run, dict) else []:
            if not (isinstance(s, dict) and {"name", "image", "ready"} <= s.keys()
                    and re.fullmatch(r"[\w.-]+/?[\w.-]*:[\w.-]+", str(s["image"]))):
                problems.append(f"{label}: each service needs name, a tagged image, and ready")
        server = (run or {}).get("server") if isinstance(run, dict) else None
        if server is not None and not (
                isinstance(server, dict) and isinstance(server.get("port"), int)
                and server.get("source")
                and isinstance(server.get("command"), list)
                and all(isinstance(a, str) for a in server["command"])):
            problems.append(f"{label}: run.server needs command (strings), port and source")
        if isinstance(server, dict) and "stop" in server and not (
                isinstance(server["stop"], list) and server["stop"]
                and all(isinstance(a, str) for a in server["stop"])):
            problems.append(f"{label}: run.server.stop is a command (a list of strings)")
        timeout = server.get("request_timeout") if isinstance(server, dict) else None
        if timeout is not None and not (
                isinstance(timeout, int) and not isinstance(timeout, bool) and 0 < timeout <= 3600):
            problems.append(f"{label}: run.server.request_timeout is whole seconds, 1 to 3600")
        if not p["requirements"]:
            problems.append(f"{label}: no requirements files")
        also = p.get("also_installs")
        if also is not None and not (
                isinstance(also, dict) and "source" in also
                and set(also) <= {"packages", "os", "source"} and also["source"]
                and (also.get("packages") or also.get("os"))
                and isinstance(also.get("packages", []), list)
                and all(isinstance(r, str) and (PACKAGE.fullmatch(r) or ARCHIVE.fullmatch(r))
                        for r in also.get("packages", []))
                and isinstance(also.get("os", []), list)
                and all(isinstance(r, str) and re.fullmatch(r"[a-z0-9][a-z0-9+.\-]+", r)
                        for r in also.get("os", []))):
            problems.append(f"{label}: also_installs needs source and packages (pip requirements "
                            "such as name or name==1.2, no spaces, or name@ and the .zip of a "
                            "full GitHub commit), os (Debian package names), or both")
        if clones is not None and REPO.match(p["repo"]) and SHA.match(str(p["commit"])):
            problems += check_clone(p, clones)
    held_out = sum(p.get("role") == "held-out" for p in projects)
    if len(projects) < MIN_PROJECTS:
        problems.append(f"{len(projects)} projects; the benchmark needs at least {MIN_PROJECTS}")
    # None is left between a release that published their results and the next selection (HELD-OUT.md).
    if held_out == 0 and not any(
            str(p.get("why_tuning")).startswith("results published in ") for p in projects):
        problems.append("no held-out project")
    for e in data.get("excluded") or []:
        if not e.get("repo") or not e.get("reason"):
            problems.append(f"excluded entry needs repo and reason: {e}")
        if e.get("repo") in repos:
            problems.append(f"{e['repo']}: both pinned and excluded")
    return problems


def check_clone(p: dict[str, Any], clones: Path) -> list[str]:
    owner, name = REPO.match(p["repo"]).groups()  # type: ignore[union-attr]
    clone = clones / f"{owner}__{name}"
    label = p["name"]
    if not clone.is_dir():
        return [f"{label}: no clone at {clone}"]

    def git(*args: str) -> str:
        out = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True)
        return out.stdout.strip() if out.returncode == 0 else ""

    if git("cat-file", "-t", p["commit"]) != "commit":
        return [f"{label}: commit not in the clone"]
    problems = []
    date = git("log", "-1", "--format=%cs", p["commit"])
    if date != str(p["commit_date"]):
        problems.append(f"{label}: commit date is {date}, not {p['commit_date']}")
    for f in p["requirements"]:
        if git("cat-file", "-t", f"{p['commit']}:{f}") != "blob":
            problems.append(f"{label}: {f} not in the commit")
    py = p["python"]
    if isinstance(py, dict) and not str(py["source"]).startswith("selection/"):
        source = str(py["source"]).split(" ")[0]
        if git("cat-file", "-t", f"{p['commit']}:{source}") not in {"blob", "tree"}:
            problems.append(f"{label}: python source {source} not in the commit")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", type=Path, default=ROOT / "projects.yaml")
    parser.add_argument("--clones", type=Path, help="folder of clones named <owner>__<repo>")
    args = parser.parse_args()
    data = yaml.safe_load(args.file.read_text())
    problems = check(data, args.clones)
    for line in problems:
        print(line, file=sys.stderr)
    roles = [p.get("role") for p in data.get("projects") or []]
    print(f"{len(roles)} projects ({roles.count('held-out')} held-out, "
          f"{roles.count('tuning')} tuning), {len(data.get('excluded') or [])} excluded: "
          f"{'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
