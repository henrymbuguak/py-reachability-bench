# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2", "markdown-it-py==3.0.0", "docutils==0.21.2"]
# ///
"""Run SELECTION.md (version 5): save the searches, then apply criteria 1 to 6 in search order.

    uv run scripts/select_projects.py search                 # saves selection/search-<today>/
    uv run scripts/select_projects.py run --snapshot DATE --work DIR [--no-install]

`run` appends one entry per candidate to selection/log.yaml and resumes where the log stops, so
it can be interrupted. Included projects are logged with selection: rule-v5. It stops at 25
included projects or when the lists run out. Candidates are cloned into DIR. Their code never
runs on this machine: the classifier only reads files, and dependencies are installed inside the
official python:<minor> Docker image.

Neither command runs until the approved rule is tagged selection-v5, or while the rule, the
scripts or selection/used.yaml differ from that tag (or from a later selection-v5-fix<n>).

--no-install stops each candidate after criterion 5 and logs it as "pending install". That's for
dry runs only; a pending entry is never counted as included.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import yaml
from packaging.markers import InvalidMarker, Marker
from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

sys.path.insert(0, str(Path(__file__).parent))
import classify_application  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RULE_VERSION = 5
FRAMEWORKS = ["django", "flask", "fastapi"]
QUERY = ("{fw} in:name,description,topics,readme language:Python stars:>=100 archived:false"
         " fork:false")
PER_LIST = 1000  # the most the search API returns for one query
CUTOFF = dt.datetime(2024, 6, 1, tzinfo=dt.UTC)
MAX_AGE_DAYS = 365
MIN_PINS = 10
STOP_AT = 25
FROZEN = ["SELECTION.md", "scripts/select_projects.py", "scripts/classify_application.py",
          "scripts/audit_sample.py", "selection/used.yaml"]
# CPython end-of-life dates, for "the oldest minor still supported on the cutoff date".
EOL = {"3.5": "2020-09-13", "3.6": "2021-12-23", "3.7": "2023-06-27", "3.8": "2024-10-07",
       "3.9": "2025-10-31", "3.10": "2026-10-31", "3.11": "2027-10-31", "3.12": "2028-10-31",
       "3.13": "2029-10-31", "3.14": "2030-10-31"}
MINORS = list(EOL)
PLATFORM = "linux/amd64"
# The Debian release stable on the cutoff date comes first. For a Python minor never published on
# it: the newest earlier release that has one, then the next later release.
DEBIAN = ["bookworm", "bullseye", "buster", "stretch", "trixie"]
INSTALL_TIMEOUT = 3600  # seconds; an install still running then counts as failed
REASONS = {
    1: ("repository or branch unavailable", "no commit before cutoff", "inactive at cutoff"),
    2: ("not an application", "ambiguous application status"),
    3: ("already pinned or duplicate", "already used"),
    4: ("no OSI licence",),
    5: ("no production dependency file", "fewer than 10 exact pins"),
    6: ("dependencies do not install",),
}
NETWORK_ERRORS = re.compile(
    r"ReadTimeout|ConnectTimeout|ConnectionError|Connection reset|Connection aborted|"
    r"Temporary failure in name resolution|Max retries exceeded|HTTP error 5\d\d|"
    r"status code 5\d\d|IncompleteRead", re.I)
# What git says when the repository, or the branch the search reported, is gone or private.
GONE = re.compile(r"repository .*not found|could not read username|remote branch .* not found|"
                  r"access to this repository has been disabled", re.I)
NO_IMAGE = re.compile(r"no such manifest|manifest unknown", re.I)


class Unavailable(Exception):
    """The repository or its default branch can no longer be cloned."""


def frozen_problem() -> str | None:
    """Why the rule isn't frozen, or None. The newest selection-v5 tag must match the files here."""
    name = f"selection-v{RULE_VERSION}"
    tags = git(ROOT, "tag", "--list", name, f"{name}-fix*", "--sort=version:refname").splitlines()
    if name not in tags:
        return f"tag {name} does not exist: the rule is not approved and frozen yet"
    changed = git(ROOT, "diff", "--name-only", tags[-1], "--", *FROZEN).splitlines()
    return f"changed since {tags[-1]}: {', '.join(changed)}" if changed else None


# --- search -----------------------------------------------------------------------------------

def github(url: str) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "py-reachability-bench"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < 4:
                reset = int(e.headers.get("X-RateLimit-Reset", time.time() + 60))
                time.sleep(max(5, reset - time.time() + 2))
                continue
            raise
    raise RuntimeError("unreachable")


def cmd_search(_: argparse.Namespace) -> int:
    date = dt.datetime.now(dt.UTC).date().isoformat()
    folder = ROOT / "selection" / f"search-{date}"
    if folder.exists():
        print(f"{folder} exists; a snapshot is never re-run", file=sys.stderr)
        return 1
    # Nothing is saved until all three lists are complete, so a failed search leaves no snapshot.
    results = {}
    for fw in FRAMEWORKS:
        pages = []
        for page in range(1, PER_LIST // 100 + 1):
            pages.append(search_page(QUERY.format(fw=fw), page))
            if len(pages[-1]["items"]) < 100:
                break
        results[fw] = {"query": QUERY.format(fw=fw),
                       "searched_at": dt.datetime.now(dt.UTC).isoformat(), "pages": pages}
    folder.mkdir(parents=True)
    for fw, out in results.items():
        (folder / f"{fw}.json").write_text(json.dumps(out, indent=1))
        print(f"{fw}: {sum(len(p['items']) for p in out['pages'])} results")
    return 0


def search_page(query: str, page: int) -> Any:
    q = urllib.parse.quote(query)
    for _ in range(5):
        data = github(f"https://api.github.com/search/repositories?q={q}"
                      f"&sort=stars&order=desc&per_page=100&page={page}")
        time.sleep(7)  # unauthenticated search allows 10 requests a minute
        if not data.get("incomplete_results"):  # GitHub sets this when its own search timed out
            return data
    raise RuntimeError(f"GitHub returned incomplete results 5 times for page {page} of: {query}")


def chosen(entries: Any) -> list[dict[str, Any]]:
    """The included projects: the first STOP_AT in search order."""
    return sorted((e for e in entries if e["decision"] == "included"),
                  key=lambda e: e["position"])[:STOP_AT]


def interleaved(snapshot: Path) -> list[tuple[str, int, dict[str, Any]]]:
    lists = {}
    for fw in FRAMEWORKS:
        data = json.loads((snapshot / f"{fw}.json").read_text())
        lists[fw] = [item for page in data["pages"] for item in page["items"]][:PER_LIST]
    order, seen = [], set()
    for rank in range(PER_LIST):
        for fw in FRAMEWORKS:
            if rank < len(lists[fw]):
                item = lists[fw][rank]
                if item["id"] not in seen:
                    seen.add(item["id"])
                    order.append((fw, rank + 1, item))
    return order


# --- criterion 1: commit ----------------------------------------------------------------------

def git(repo: Path, *args: str, check: bool = True) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                         env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1",
                              "GIT_TERMINAL_PROMPT": "0"})
    if check and out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {out.stderr.strip()[-300:]}")
    return out.stdout.strip()


def clone(item: dict[str, Any], work: Path) -> Path:
    dest = work / item["full_name"].replace("/", "__")
    if dest.exists():
        return dest
    # Network faults are retried; a clone that still fails stops the run without a decision.
    for attempt in range(4):
        out = subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout",
                              "--single-branch", "--branch", item["default_branch"],
                              item["clone_url"], str(dest)], capture_output=True, text=True,
                             env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1",
                                  "GIT_TERMINAL_PROMPT": "0"})
        if out.returncode == 0:
            return dest
        subprocess.run(["rm", "-rf", str(dest)], check=False)
        if GONE.search(out.stderr):
            raise Unavailable(out.stderr.strip()[-300:])
        if attempt < 3:
            time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"clone failed 4 times: {out.stderr.strip()[-300:]}")


def choose_commit(repo: Path, branch: str) -> tuple[str | None, str | None]:
    """First commit on the branch's first-parent history with committer date before the cutoff."""
    log = git(repo, "log", "--first-parent", "--format=%H %cI", f"origin/{branch}")
    for line in log.splitlines():
        sha, date = line.split(" ", 1)
        if dt.datetime.fromisoformat(date) < CUTOFF:
            return sha, date
    return None, None


def checkout(repo: Path, sha: str) -> None:
    git(repo, "-c", "core.symlinks=false", "-c", "advice.detachedHead=false",
        "checkout", "--quiet", "--force", sha)


# --- criterion 3: duplicates ------------------------------------------------------------------

def pinned() -> list[dict[str, Any]]:
    return yaml.safe_load((ROOT / "projects.yaml").read_text())["projects"]


def used() -> list[dict[str, Any]]:
    """Repositories outside projects.yaml that someone has already used or looked at."""
    return yaml.safe_load((ROOT / "selection" / "used.yaml").read_text())["repositories"] or []


def already_used(item: dict[str, Any]) -> str | None:
    url = item["html_url"].lower().rstrip("/")
    for u in used():
        if u.get("github_id") == item["id"] or u["repo"].lower().rstrip("/") == url:
            return u["why"]
    return None


def duplicate(item: dict[str, Any], sha: str, lead: str, description: str,
              included: list[dict[str, Any]]) -> str | None:
    for p in pinned():
        if p.get("github_id") == item["id"]:
            return f"repository id of {p['name']}"
        if p["repo"].lower().rstrip("/") == item["html_url"].lower().rstrip("/"):
            return f"repository of {p['name']}"
        if p["commit"] == sha:
            return f"commit of {p['name']}"
    for e in included:
        if e["commit"] == sha:
            return f"commit of {e['full_name']}, included earlier in this run"
    words = classify_application.tokens(description) + classify_application.tokens(lead)
    for phrase in [("fork", "of"), ("mirror", "of"), ("copy", "of")]:
        if classify_application.contains(words, phrase):
            return " ".join(phrase)
    return None


# --- criterion 4: licence ---------------------------------------------------------------------

# Each OSI licence is recognised by phrases from its own text, all of which must appear.
LICENCES = [
    ("AGPL-3.0", ["gnu affero general public license", "version 3"]),
    ("LGPL-3.0", ["gnu lesser general public license", "version 3"]),
    ("LGPL-2.1", ["gnu lesser general public license", "version 2.1"]),
    ("GPL-3.0", ["gnu general public license", "version 3"]),
    ("GPL-2.0", ["gnu general public license", "version 2"]),
    ("Apache-2.0", ["apache license", "version 2.0"]),
    ("MPL-2.0", ["mozilla public license", "2.0"]),
    ("EUPL-1.2", ["european union public licence", "1.2"]),
    ("BSD-3-Clause", ["redistribution and use in source and binary forms",
                      "neither the name"]),
    ("BSD-3-Clause", ["redistribution and use in source and binary forms",
                      "names of its contributors may not be used"]),
    ("BSD-3-Clause", ["redistribution and use in source and binary forms",
                      "names of the contributors may not be used"]),
    ("BSD-2-Clause", ["redistribution and use in source and binary forms",
                      "this list of conditions and the following disclaimer"]),
    ("MIT", ["permission is hereby granted, free of charge",
             "the above copyright notice and this permission notice shall be included"]),
    ("ISC", ["permission to use, copy, modify, and/or distribute this software for any purpose"]),
    ("Zlib", ["this software is provided 'as-is'",
              "altered source versions must be plainly marked"]),
    ("Unlicense", ["this is free and unencumbered software released into the public domain"]),
]
LICENCE_FILE = re.compile(r"^(licen[cs]e|copying)(\.(md|txt|rst))?$", re.I)


def licence(root: Path) -> tuple[str | None, str | None]:
    for p in sorted(root.iterdir()):
        if p.is_file() and not p.is_symlink() and LICENCE_FILE.match(p.name):
            text = " ".join(p.read_text(encoding="utf-8", errors="replace").lower().split())
            # A licence's text can name another (GPL-3.0 mentions the Affero licence), so of the
            # licences whose phrases all appear, the one whose first phrase comes first wins.
            # Ties (BSD-3 and BSD-2 open the same way) go to list order: more specific first.
            hits = [(text.index(phrases[0]), order, spdx)
                    for order, (spdx, phrases) in enumerate(LICENCES)
                    if all(ph in text for ph in phrases)]
            if hits:
                return min(hits)[2], p.name
    return None, None


# --- criterion 5: dependency file and pins ----------------------------------------------------

EXCLUDED_NAME = re.compile(r"dev|test|lint|doc|ci", re.I)
FALLBACKS = ["requirements/production.txt", "requirements/prod.txt", "requirements/deploy.txt",
             "requirements/base.txt", "requirements/common.txt", "requirements/default.txt"]


def requirement_pins(root: Path, rel: str, seen: set[str] | None = None) -> dict[str, str]:
    """Exact pins in a requirements file, following -r includes inside the repository."""
    seen = seen if seen is not None else set()
    path = (root / rel).resolve()
    if rel in seen or not path.is_file() or root.resolve() not in path.parents:
        return {}
    seen.add(rel)
    pins: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split(" #")[0].strip()
        if line.startswith(("-r ", "--requirement ", "-r")) and not line.startswith("-r--"):
            inc = line.split(None, 1)[1] if " " in line else line[2:]
            inc_rel = os.path.normpath(os.path.join(os.path.dirname(rel), inc.strip()))
            pins |= requirement_pins(root, inc_rel, seen)
            continue
        if not line or line.startswith(("#", "-")):
            continue
        line = line.split(";")[0].split("--hash")[0].strip().rstrip("\\").strip()
        try:
            req = Requirement(line)
        except InvalidRequirement:
            continue
        specs = list(req.specifier)
        if len(specs) == 1 and specs[0].operator in ("==", "===") and "*" not in specs[0].version:
            pins[canonicalize_name(req.name)] = specs[0].version
    return pins


LOCKFILES = ["poetry.lock", "Pipfile.lock", "pdm.lock"]


def marker_applies(marker: str | None, minor: str, extras: frozenset[str] = frozenset()) -> bool:
    """Does an environment marker hold on CPython <minor> on linux/amd64, with these extras?"""
    if not marker:
        return True
    env = {"python_version": minor, "python_full_version": f"{minor}.99", "os_name": "posix",
           "sys_platform": "linux", "platform_system": "Linux", "platform_machine": "x86_64",
           "platform_python_implementation": "CPython", "implementation_name": "cpython"}
    try:
        return any(Marker(marker).evaluate({**env, "extra": x}) for x in (extras or {""}))
    except InvalidMarker:
        return True


def python_allows(spec: str | None, minor: str) -> bool:
    """Does a lockfile's Python range, such as '>=3.8,<4.0' or '*', include this minor?"""
    if not spec or spec == "*":
        return True
    try:
        return any(SpecifierSet(part.strip()).contains(f"{minor}.99") for part in spec.split("||"))
    except InvalidSpecifier:
        return True


def version_fits(version: str, spec: str) -> bool:
    try:
        return SpecifierSet("" if spec == "*" else spec).contains(version, prereleases=True)
    except InvalidSpecifier:  # Poetry's own forms, such as ^1.2
        return True


def poetry_pins(root: Path, minor: str) -> dict[str, str]:
    """The closure of pyproject's main dependencies through the lockfile, for one environment."""
    packages: dict[str, list[dict[str, Any]]] = {}
    for p in tomllib.loads((root / "poetry.lock").read_text()).get("package", []):
        packages.setdefault(canonicalize_name(p["name"]), []).append(p)
    pyproject = tomllib.loads((root / "pyproject.toml").read_text())
    main = pyproject.get("tool", {}).get("poetry", {}).get("dependencies", {})

    def wanted(deps: dict[str, Any], extras: frozenset[str]) -> list[tuple[str, str, frozenset]]:
        out = []
        for name, value in deps.items():
            for d in value if isinstance(value, list) else [value]:
                d = {"version": d} if isinstance(d, str) else d
                marker = d.get("markers")
                # An optional dependency counts only when an extra that was asked for brings it in.
                if d.get("optional") and not (extras and marker and "extra" in marker):
                    continue
                if (marker_applies(marker, minor, extras) and python_allows(d.get("python"), minor)
                        and d.get("platform", "linux") == "linux"):
                    out.append((canonicalize_name(name), d.get("version", "*"),
                                frozenset(d.get("extras", []))))
        return out

    todo = wanted({k: v for k, v in main.items() if k.lower() != "python"}, frozenset())
    seen: set[tuple[str, str, frozenset]] = set()
    pins: dict[str, str] = {}
    while todo:
        name, spec, extras = todo.pop()
        if (name, spec, extras) in seen or name not in packages:
            continue
        seen.add((name, spec, extras))
        # A lockfile can hold several versions of a package, for different Python versions.
        options = [p for p in packages[name] if python_allows(p.get("python-versions"), minor)
                   and marker_applies(p.get("marker"), minor)]
        options = [p for p in options if version_fits(p["version"], spec)] or options
        if not options:
            continue
        p = max(options, key=lambda p: Version(p["version"]))
        # A package from git, a URL or a folder isn't a pinned release; the ones it needs are.
        if p.get("source", {}).get("type") not in ("git", "url", "file", "directory"):
            pins[name] = p["version"]
        todo += wanted(p.get("dependencies", {}), extras)
    return pins


def lockfile_pins(root: Path, name: str, minor: str) -> dict[str, str]:
    """The releases a lockfile's main group installs on CPython <minor>; {} if it can't be read."""
    try:
        if name == "poetry.lock":
            return poetry_pins(root, minor)
        if name == "Pipfile.lock":
            default = json.loads((root / name).read_text()).get("default", {})
            return {canonicalize_name(k): v["version"].lstrip("=") for k, v in default.items()
                    if str(v.get("version", "")).startswith("==")
                    and marker_applies(v.get("markers"), minor)}
        lock = tomllib.loads((root / name).read_text())
        return {canonicalize_name(p["name"]): p["version"] for p in lock.get("package", [])
                if "default" in p.get("groups", ["default"])
                and not {"git", "url", "path"} & p.keys()
                and python_allows(p.get("requires_python"), minor)
                and marker_applies(p.get("marker"), minor)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"{root.name}/{name} can't be read: {e!r}", file=sys.stderr)
        return {}


def dockerfile_requirements(root: Path) -> list[str]:
    """Every requirements file the final stage installs with -r, in order, skipping dev names."""
    path = root / "Dockerfile"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace").replace("\\\n", " ")
    stages = re.split(r"^\s*FROM\s", text, flags=re.M | re.I)
    final = stages[-1]
    found: list[str] = []
    for m in re.finditer(r"pip3?\s+install\b[^\n&;|]*?(?:-r|--requirement)\s+([^\s;&|]+)",
                         final):
        candidate = m.group(1).strip("'\"").removeprefix("./")
        for rel in (candidate, os.path.basename(candidate)):
            if (root / rel).is_file():
                if not EXCLUDED_NAME.search(os.path.basename(rel)) and rel not in found:
                    found.append(rel)
                break
    return found


def dependency_file(root: Path, minor: str) -> tuple[list[str], str | None, dict[str, str]]:
    """The production dependency file(s), the rule that chose them, and their exact pins."""
    for name in LOCKFILES:
        if (root / name).is_file():
            return [name], "lockfile", lockfile_pins(root, name, minor)
    files = dockerfile_requirements(root)
    if files:
        pins: dict[str, str] = {}
        for rel in files:
            pins |= requirement_pins(root, rel)
        return files, "Dockerfile", pins
    if (root / "requirements.txt").is_file():
        return (["requirements.txt"], "root requirements.txt",
                requirement_pins(root, "requirements.txt"))
    for rel in FALLBACKS:
        if (root / rel).is_file():
            return [rel], "requirements folder", requirement_pins(root, rel)
    return [], None, {}


# --- criterion 6: install ---------------------------------------------------------------------

def stated_python(root: Path) -> tuple[str | None, str | None]:
    def minor(text: str) -> str | None:
        m = re.search(r"(3)\.(\d+)", text)
        return f"{m.group(1)}.{m.group(2)}" if m else None

    for name in ("runtime.txt", ".python-version"):
        if (root / name).is_file():
            v = minor((root / name).read_text())
            if v:
                return v, name
    if (root / "Dockerfile").is_file():
        stages = re.findall(r"^\s*FROM\s+(\S+)", (root / "Dockerfile").read_text(), re.M | re.I)
        if stages and stages[-1].lower().startswith("python:"):
            # Only a tag that starts with the version states one: "3.8-slim" does, while
            # "3-alpine3.12" names a major only (3.12 is the Alpine release).
            m = re.match(r"(3\.\d+)(?:\D|$)", stages[-1].split(":", 1)[1])
            if m:
                return m.group(1), "Dockerfile"
    for name in ("setup.py", "setup.cfg"):
        if (root / name).is_file():
            text = (root / name).read_text()
            m = re.search(r"python_requires\s*=\s*['\"]?\s*>=?\s*(3\.\d+)", text)
            if m:
                return minor(m.group(1)), name
    if (root / "pyproject.toml").is_file():
        text = (root / "pyproject.toml").read_text()
        m = re.search(r"^python\s*=\s*['\"][\^~>=]*\s*(3\.\d+)", text, re.M)
        if m:
            return minor(m.group(1)), "pyproject.toml"
        m = re.search(r"^requires-python\s*=\s*['\"]\s*>=\s*(3\.\d+)", text, re.M)
        if m:
            return minor(m.group(1)), "pyproject.toml"
    ci = []
    for path in [root / ".travis.yml", *sorted((root / ".github" / "workflows").glob("*.y*ml"))]:
        if path.is_file():
            ci += [(minor(v), path.relative_to(root).as_posix())
                   for v in re.findall(r"python(?:-version)?\s*:\s*\[?([^\]\n]*)",
                                       path.read_text(errors="replace"))
                   for v in re.findall(r"3\.\d+", v)]
    ci = [c for c in ci if c[0] in MINORS]
    if ci:
        return min(ci, key=lambda c: MINORS.index(c[0]))
    return None, None


_images: dict[str, str | None] = {}


def published(tag: str) -> bool:
    """Only a clear "no such manifest" means no. Any other error stops the run, undecided."""
    for attempt in range(4):
        found = subprocess.run(["docker", "manifest", "inspect", tag], capture_output=True,
                               text=True)
        if found.returncode == 0:
            return True
        if NO_IMAGE.search(found.stderr):
            return False
        time.sleep(15 * (attempt + 1))
    raise RuntimeError(f"can't tell whether {tag} exists: {found.stderr.strip()[-300:]}")


def image_for(minor: str) -> str | None:
    """python:<minor>-<debian>, for the first release in DEBIAN that it was published on."""
    if minor not in _images:
        tags = (f"python:{minor}-{codename}" for codename in DEBIAN)
        _images[minor] = next((tag for tag in tags if published(tag)), None)
    return _images[minor]


def install(root: Path, dep_files: list[str], kind: str,
            start: str) -> tuple[str | None, list[dict[str, str]]]:
    tried: list[dict[str, str]] = []
    first = MINORS.index(start) if start in MINORS else 0
    with tempfile.TemporaryDirectory() as tmp:
        targets = (["/req/requirements.txt"] if kind == "lockfile"
                   else [f"/src/{f}" for f in dep_files])
        req_args = [a for t in targets for a in ("-r", t)]
        for minor in MINORS[first:first + 3]:
            image = image_for(minor)
            if image is None:
                tried.append({"python": minor, "result": "failed", "last_error": "no image"})
                continue
            if kind == "lockfile":  # what the lockfile installs can differ by Python version
                pins = lockfile_pins(root, dep_files[0], minor)
                if len(pins) < MIN_PINS:  # an almost empty install would prove nothing
                    tried.append({"python": minor, "result": "failed",
                                  "last_error": f"{len(pins)} pins for this Python version"})
                    continue
                (Path(tmp) / "requirements.txt").write_text(
                    "".join(f"{n}=={v}\n" for n, v in sorted(pins.items())))
            for attempt in range(3):
                # The checkout is mounted read-only and copied inside the container, so pip
                # can write where it normally would (editable VCS installs in ./src, build
                # files in the project) without touching the host.
                name = f"select-{os.getpid()}-{minor}-{attempt}"
                try:
                    out = subprocess.run(
                        ["docker", "run", "--rm", "--name", name, "--platform", PLATFORM,
                         "-v", f"{root.resolve()}:/ro:ro", "-v", f"{tmp}:/req:ro", image,
                         "sh", "-c", 'cp -a /ro/. /src && cd /src && exec pip install --no-input'
                         ' --disable-pip-version-check --no-cache-dir "$@"', "pip", *req_args],
                        capture_output=True, text=True, timeout=INSTALL_TIMEOUT)
                except subprocess.TimeoutExpired:
                    subprocess.run(["docker", "kill", name], capture_output=True)
                    tried.append({"python": minor, "image": image, "platform": PLATFORM,
                                  "result": "failed",
                                  "last_error": f"still running after {INSTALL_TIMEOUT} s"})
                    break
                log = (out.stdout + out.stderr).strip()
                if out.returncode == 0:
                    tried.append({"python": minor, "image": image, "platform": PLATFORM,
                                  "result": "installed"})
                    return minor, tried
                if NETWORK_ERRORS.search(log) and attempt < 2:
                    continue
                last = log.splitlines()[-1] if log else f"exit {out.returncode}"
                tried.append({"python": minor, "image": image, "platform": PLATFORM,
                              "result": "failed", "last_error": last[:300]})
                break
    return None, tried


# --- run --------------------------------------------------------------------------------------

def decide(item: dict[str, Any], fw: str, rank: int, position: int, snapshot: str, work: Path,
           do_install: bool, included: list[dict[str, Any]]) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "search_snapshot": snapshot, "rule_version": RULE_VERSION,
        "repo": item["html_url"], "full_name": item["full_name"], "github_id": item["id"],
        "framework_list": fw, "rank": rank, "position": position,
        "default_branch": item["default_branch"], "cutoff": CUTOFF.date().isoformat(),
    }

    def done(decision: str, criterion: int | None, reason: str | None, **extra: Any):
        if reason is not None:
            assert reason in REASONS[criterion], reason  # type: ignore[index]
        entry.update(decision=decision, failed_at_criterion=criterion, reason=reason, **extra,
                     decided_at=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                     decided_by=f"scripts/select_projects.py (rule v{RULE_VERSION})")
        return entry

    try:
        repo = clone(item, work)
    except Unavailable as e:
        return done("excluded", 1, "repository or branch unavailable", last_error=str(e))
    sha, date = choose_commit(repo, item["default_branch"])
    if sha is None:
        return done("excluded", 1, "no commit before cutoff")
    entry.update(commit=sha, commit_date=date)
    if (CUTOFF - dt.datetime.fromisoformat(date)).days > MAX_AGE_DAYS:
        return done("excluded", 1, "inactive at cutoff")
    checkout(repo, sha)

    description = item.get("description") or ""
    c = classify_application.classify(item["full_name"], description, repo)
    entry["classifier"] = c
    if c["decision"] == "excluded":
        return done("excluded", 2, c["reason"])

    why = already_used(item)
    if why:
        return done("excluded", 3, "already used", used_as=why)
    dup = duplicate(item, sha, str(c["lead"]), description, included)
    if dup:
        return done("excluded", 3, "already pinned or duplicate", duplicate_of=dup)

    spdx, lic_file = licence(repo)
    if spdx is None:
        return done("excluded", 4, "no OSI licence")
    entry.update(licence=spdx, licence_file=lic_file)

    stated, source = stated_python(repo)
    start = stated if stated in MINORS else next(
        m for m in MINORS if dt.date.fromisoformat(EOL[m]) >= CUTOFF.date())
    entry.update(python_stated=stated, python_source=source, python_start=start)
    dep_files, rule, pins = dependency_file(repo, start)
    if not dep_files:
        return done("excluded", 5, "no production dependency file")
    entry.update(dependency_files=dep_files, dependency_rule=rule, exact_pins=len(pins))
    if len(pins) < MIN_PINS:
        return done("excluded", 5, "fewer than 10 exact pins")

    if not do_install:
        return done("pending install", None, None)
    used, tried = install(repo, dep_files, rule or "", start)
    entry["python_tried"] = tried
    if used is None:
        return done("excluded", 6, "dependencies do not install")
    return done("included", None, None, python=used, selection=f"rule-v{RULE_VERSION}")


def cmd_run(args: argparse.Namespace) -> int:
    snapshot = ROOT / "selection" / f"search-{args.snapshot}"
    log_path = ROOT / "selection" / "log.yaml"
    log = yaml.safe_load(log_path.read_text()) if log_path.exists() else None
    entries: list[dict[str, Any]] = (log or {}).get("entries", [])
    before = {e["github_id"]: e for e in entries if e["search_snapshot"] < args.snapshot}
    # Entries from earlier rule versions stay in the log; only this version's count here. A
    # correction is appended after the entry it corrects, so the last entry per id counts.
    latest: dict[int, dict[str, Any]] = {}
    for e in entries:
        if e["search_snapshot"] == args.snapshot and e["rule_version"] == RULE_VERSION:
            latest[e["github_id"]] = e
    if args.redo and not args.reason:
        print("--redo needs --reason", file=sys.stderr)
        return 2
    redo = {name.lower() for name in args.redo}
    for e in list(latest.values()):
        if e["full_name"].lower() in redo:
            del latest[e["github_id"]]
    args.work.mkdir(parents=True, exist_ok=True)
    for position, (fw, rank, item) in enumerate(interleaved(snapshot), start=1):
        # Counting only what comes before this position keeps the set the first 25 in search
        # order, even when a correction changes an earlier decision.
        if sum(e["position"] < position for e in chosen(latest.values())) >= STOP_AT:
            break
        if latest.get(item["id"], {}).get("decision", "pending install") != "pending install":
            continue
        try:
            entry = decide(item, fw, rank, position, args.snapshot, args.work,
                           not args.no_install, chosen(latest.values()))
        except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
            print(f"{position} {item['full_name']}: stopped on an error, not logged: {e}",
                  file=sys.stderr)
            return 1
        earlier = [e for e in entries if e["github_id"] == item["id"]
                   and e["search_snapshot"] == args.snapshot]
        # A dry run's pending entry for this version is replaced; anything else is kept.
        entries = [e for e in entries if not (e in earlier and e["rule_version"] == RULE_VERSION
                                              and e["decision"] == "pending install")]
        corrected = [e for e in earlier if e["rule_version"] == RULE_VERSION
                     and e["decision"] != "pending install"]
        if corrected:
            entry["corrects_entry_decided_at"] = corrected[-1]["decided_at"]
            entry["correction_reason"] = args.reason
            entry["outcome_changed"] = (corrected[-1]["decision"], corrected[-1]["reason"]) != (
                entry["decision"], entry["reason"])
        superseded = [e for e in earlier if e["rule_version"] < RULE_VERSION]
        if superseded and not corrected:
            entry["supersedes_rule_version"] = superseded[-1]["rule_version"]
            entry["outcome_changed"] = (superseded[-1]["decision"], superseded[-1]["reason"]) != (
                entry["decision"], entry["reason"])
        if item["id"] in before:
            old = before[item["id"]]
            entry["earlier_decision"] = {k: old[k] for k in ("search_snapshot", "rule_version",
                                                             "decision", "reason")}
        entries.append(entry)
        latest[item["id"]] = entry
        log_path.write_text(yaml.safe_dump({"entries": entries}, sort_keys=False,
                                           allow_unicode=True, width=100))
        count = len(chosen(latest.values()))
        print(f"{position:4} {fw:7} #{rank:<3} {item['full_name']}: {entry['decision']}"
              f" ({entry.get('reason') or entry.get('python') or ''}) [{count}/{STOP_AT}]")
    final = chosen(latest.values())
    print(f"{len(final)} included, of {STOP_AT}:")
    for e in final:
        print(f"{e['position']:4} {e['full_name']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("search", help="save the three searches as today's snapshot")
    run = sub.add_parser("run", help="apply the criteria in search order")
    run.add_argument("--snapshot", required=True, help="YYYY-MM-DD of the saved search")
    run.add_argument("--work", type=Path, required=True, help="folder for candidate clones")
    run.add_argument("--no-install", action="store_true", help="dry run: skip criterion 6")
    run.add_argument("--redo", action="append", default=[], metavar="OWNER/REPO",
                     help="decide this candidate again and append a correction entry")
    run.add_argument("--reason", default="", help="why the --redo candidates are corrected")
    args = parser.parse_args()
    problem = frozen_problem()
    if problem:
        print(f"not run: {problem}", file=sys.stderr)
        return 2
    return cmd_search(args) if args.cmd == "search" else cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
