# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2", "markdown-it-py==3.0.0", "docutils==0.21.2"]
# ///
"""Observe a pinned project running: what loads, what executes, and how much of it ran.

    uv run harness/trace.py sweep NAME              # import every production module
    uv run harness/trace.py workload NAME           # run workloads/NAME.py
    uv run harness/trace.py all [NAME]              # both, for NAME or every tuning project
    uv run harness/trace.py probe NAME --probe ID   # run workloads/probes/NAME/ID.py alone
      [--clones DIR] [--workloads DIR] [--out DIR] [--rebuild]

The project's code runs only in Docker, never on this machine:

1. Install. The project's tree at its pinned commit (git archive, so nothing but the commit) is
   copied into python:<minor>-<debian> on linux/amd64, chosen as the selection
   version that picked the project chooses it (version 3 for projects picked before it), and its requirements are installed with the network on. The result is kept as an image,
   prb/<name>:<commit12>-py<minor>, so later runs skip this step.
2. Observe. harness/observe.py runs the sweep or the workload in that image with the network
   off, all capabilities dropped and memory capped. It writes OUT/<name>/<kind>.json, or
   OUT/<name>/probes/<ID>.json for a probe.

A probe sends one input, or runs one regression test, so that every function it records is
attributable to that input (labels/README.md, "Run check"). It starts the app with the project's
workload's startup() and setup() unless it defines its own, with the same services and server.

The Python minor is `run.python` in projects.yaml if set, else `python.version`. `run.python` may name
a patch version (3.12.2) where the app needs that one: its image is then used. `run.env` sets
environment variables, `run.files` writes files into the tree before installing (a settings
file the app needs to start, for example), `run.root` names the folder holding manage.py, `run.services` lists
containers a workload needs (a database, a cache), started on an internal network with no
route out, and `run.server` is the documented production server command, which a workload
starts (workloads/bench_server.py) so the server's own code is observed too.
Values in env and files are placeholders for a test run, never secrets.

Held-out projects: Curation passes --workloads and --out folders in the sealed repository. A
projects.yaml in the --workloads folder gives `settings`, `run` and `also_installs` for the
projects whose workloads are there, in place of those fields in the public projects.yaml, so what
a held-out workload needs to install and start stays sealed with it.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import json
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness"
sys.path.insert(0, str(ROOT / "scripts"))
import select_projects  # noqa: E402
import selection_v3  # noqa: E402
from select_projects import NETWORK_ERRORS, PLATFORM  # noqa: E402
from check_projects import check  # noqa: E402

HARNESS_VERSION = 1
LOCKFILES = {"Pipfile.lock", "poetry.lock", "pdm.lock"}


# also_installs too: a held-out deployment's extra packages would otherwise be public.
OVERRIDABLE = {"settings", "run", "also_installs"}


def projects(overrides: Path | None = None) -> dict[str, dict[str, Any]]:
    """projects.yaml, with `settings`, `run` and `also_installs` replaced from `overrides` if
    that file exists.

    The overrides file is {projects: [{name, settings?, run?}, ...]}. A field it gives replaces
    the public one whole; nothing else may be given there. The result is checked as
    projects.yaml is (scripts/check_projects.py).
    """
    data = yaml.safe_load((ROOT / "projects.yaml").read_text())
    known = {p["name"]: p for p in data["projects"]}
    if overrides is None or not overrides.is_file():
        return known
    extra = yaml.safe_load(overrides.read_text()) or {}
    problems = []
    if set(extra) - {"projects"}:
        problems.append(f"only a projects list is allowed, not {sorted(set(extra) - {'projects'})}")
    for entry in extra.get("projects") or []:
        name = entry.get("name") if isinstance(entry, dict) else None
        if name not in known:
            problems.append(f"{name!r} is not in projects.yaml")
            continue
        if set(entry) - {"name"} - OVERRIDABLE:
            problems.append(f"{name}: only settings, run and also_installs may be given here, "
                            f"not {sorted(set(entry) - {'name'} - OVERRIDABLE)}")
            continue
        known[name] = {**known[name], **{k: v for k, v in entry.items() if k != "name"},
                       "overrides": entry_sha256(entry)}
    problems += check({**data, "projects": list(known.values())}, None)
    if problems:
        raise SystemExit(f"{overrides}:\n  " + "\n  ".join(problems))
    return known


def entry_sha256(entry: dict[str, Any]) -> str:
    """The SHA-256 of one project's override entry, as canonical JSON (sorted keys, no spaces).

    Only the project's own entry, so adding or changing another project's entry in the same
    file leaves the hash an observation recorded unchanged, and YAML layout or comments do not
    count.
    """
    text = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)  # a YAML date, for one
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def owner_repo(p: dict[str, Any]) -> tuple[str, str]:
    owner, name = p["repo"].removeprefix("https://github.com/").split("/")
    return owner, name


def ensure_clone(p: dict[str, Any], clones: Path) -> Path:
    owner, name = owner_repo(p)
    clone = clones / f"{owner}__{name}"
    if not clone.is_dir():
        clones.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--no-checkout", p["repo"], str(clone)], check=True)
    have = subprocess.run(["git", "-C", str(clone), "cat-file", "-t", p["commit"]],
                          capture_output=True, text=True)
    if have.stdout.strip() != "commit":
        subprocess.run(["git", "-C", str(clone), "fetch", "-q", "origin", p["commit"]],
                       check=True)
    return clone


def selection_version(p: dict[str, Any]) -> int:
    """The SELECTION.md version whose install procedure applies; 3 for projects picked by hand."""
    selection = str(p.get("selection", "hand"))
    return max(3, int(selection.removeprefix("rule-v"))) if selection != "hand" else 3


def base_image(p: dict[str, Any]) -> str | None:
    """The image the project's selection version installs in.

    Both versions take their first Debian release that published the Python minor. An image of
    the first release that is already here was published, so Docker Hub, which limits how often it
    may be asked, is asked only when it isn't here.
    """
    v3 = selection_version(p) == 3
    first = selection_v3.DEBIAN_AT_CUTOFF if v3 else select_projects.DEBIAN[0]
    tag = f"python:{python_release(p)}-{first}"
    if image_is_here(tag):
        return tag
    return (selection_v3 if v3 else select_projects).image_for(python_release(p))


def image_is_here(tag: str) -> bool:
    return subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode == 0


def lockfile_pins(p: dict[str, Any], tree: Path, name: str) -> dict[str, str]:
    if selection_version(p) == 3:
        return selection_v3.lockfile_pins(tree, name) or {}
    return select_projects.lockfile_pins(tree, name, python_minor(p))


def python_minor(p: dict[str, Any]) -> str:
    stated = (p.get("run") or {}).get("python") or (p["python"] or {}).get("version")
    if not stated:
        raise SystemExit(f"{p['name']}: no Python version; set run.python in projects.yaml")
    return ".".join(str(stated).split(".")[:2])


def python_release(p: dict[str, Any]) -> str:
    """The Python the image has: the patch version if run.python names one, else the minor."""
    stated = str((p.get("run") or {}).get("python") or "")
    return stated if stated.count(".") == 2 else python_minor(p)


def tag_for(p: dict[str, Any]) -> str:
    """One image per commit, Python version and run.files (which are baked in at install)."""
    tag = f"prb/{p['name']}:{p['commit'][:12]}-py{python_release(p)}"
    files = (p.get("run") or {}).get("files")
    if files:
        tag += "-f" + hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:8]
    return tag


def export_tree(p: dict[str, Any], clone: Path, dest: Path) -> None:
    """The commit's files, plus run.files, with no .git and nothing from the working copy."""
    archive = dest.parent / "tree.tar"
    subprocess.run(["git", "-C", str(clone), "archive", "--format=tar", "-o", str(archive),
                    p["commit"]], check=True)
    dest.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter="data")
    archive.unlink()
    for rel, content in ((p.get("run") or {}).get("files") or {}).items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)


# The index as of the commit date (pypi_asof.py) runs beside pip in the install container, so
# unpinned sub-dependencies and build tools resolve as they did then, the same on every run.
INSTALL = r"""
set -e
cutoff=$1; shift
python /harness/pypi_asof.py "$cutoff" 8765 &
python -c "
import time, urllib.request
for _ in range(100):
    try:
        urllib.request.urlopen('http://127.0.0.1:8765/simple/pip/', timeout=30); break
    except Exception: time.sleep(0.2)
"
if [ -n "$PRB_OS_PACKAGES" ]; then
    # also_installs.os: Debian packages from snapshot.debian.org as it stood at the cutoff, for
    # the image's own release; the image's own sources are replaced, not added to.
    . /etc/os-release
    case "$VERSION_CODENAME" in
        stretch|buster) security="$VERSION_CODENAME/updates" ;;
        *) security="$VERSION_CODENAME-security" ;;
    esac
    snap="$PRB_OS_SNAPSHOT"
    secsnap=$(echo "$snap" | sed 's|/archive/debian/|/archive/debian-security/|')
    rm -f /etc/apt/sources.list.d/*
    apt="apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5 -qq"
    # Each suite is kept only if its index can be fetched and verified at the snapshot: a
    # release that was still testing at the cutoff has no updates or security suite yet.
    : > /etc/apt/sources.list
    for line in "$snap $VERSION_CODENAME" "$snap $VERSION_CODENAME-updates" "$secsnap $security"; do
        echo "deb $line main" > /etc/apt/sources.list.d/try.list
        if $apt -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/try.list \
                -o Dir::Etc::sourceparts=- update -o APT::Update::Error-Mode=any >/dev/null 2>&1
        then
            echo "deb $line main" >> /etc/apt/sources.list
            echo "prb_os: suite ${line##* }"
        fi
        rm -f /etc/apt/sources.list.d/try.list
    done
    if ! grep -q " $VERSION_CODENAME main$" /etc/apt/sources.list; then
        echo "prb_os: error: $VERSION_CODENAME at $snap cannot be fetched or verified with the"
        echo "prb_os: error: image's keys (was it the stable release at the cutoff?)"
        exit 1
    fi
    echo "prb_os: release $VERSION_CODENAME"
    $apt update
    # A listed package the image already has keeps the image's version (apt does not reinstall
    # it), which may be later than the snapshot: recorded, so it is not taken for the cutoff's.
    # (If the pinned retry below runs, it may take it back to the snapshot's: `changed` says.)
    for pkg in $PRB_OS_PACKAGES; do
        if dpkg-query -W -f '${db:Status-Abbrev}' "$pkg" 2>/dev/null | grep -q '^ii'; then
            echo "prb_os: in image $pkg"
        fi
    done
    # The image is today's build of its tag, so its runtime libraries may carry security updates
    # newer than the snapshot; a snapshot -dev package needs its library at exactly its own
    # version, which apt will not downgrade to by itself. So: install as is first, and only if
    # that fails, retry with the snapshot pinned above the image, which lets apt take just the
    # libraries those packages need back to the cutoff. Every version that changes is recorded.
    tab=$(printf '\t')
    dpkg-query -W -f '${Package}\t${Version}\n' | sort > /tmp/prb-os-before
    install="apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5 -q install -y"
    install="$install --no-install-recommends"
    if ! DEBIAN_FRONTEND=noninteractive $install $PRB_OS_PACKAGES > /tmp/prb-apt 2>&1; then
        grep -E "Depends:|^E: | : " /tmp/prb-apt | sed 's/^/prb_os: apt: /' || true
        echo "prb_os: retrying with the snapshot pinned above the image"
        printf 'Package: *\nPin: origin "snapshot.debian.org"\nPin-Priority: 1001\n' \
            > /etc/apt/preferences.d/prb-snapshot
        if ! DEBIAN_FRONTEND=noninteractive $install --allow-downgrades $PRB_OS_PACKAGES \
                > /tmp/prb-apt 2>&1; then
            tail -n 40 /tmp/prb-apt | sed 's/^/prb_os: apt: /'
            echo "prb_os: error: the OS packages do not install, even with the snapshot pinned"
            exit 1
        fi
        rm -f /etc/apt/preferences.d/prb-snapshot
    fi
    dpkg-query -W -f '${Package}\t${Version}\n' | sort > /tmp/prb-os-after
    join -t "$tab" /tmp/prb-os-before /tmp/prb-os-after \
        | awk -F "$tab" '$2 != $3 { print "prb_os: changed " $1 "=" $2 ">" $3 }'
    for pkg in $PRB_OS_PACKAGES; do
        if [ -z "$(dpkg-query -W -f '${Version}' "$pkg" 2>/dev/null)" ]; then
            echo "prb_os: error: $pkg is not installed under that name: a virtual package?"
            echo "prb_os: error: list the package that provides it, so its version is recorded"
            exit 1
        fi
    done
    dpkg-query -W -f 'prb_os: version ${Package}=${Version}\n' $PRB_OS_PACKAGES
    rm -rf /var/lib/apt/lists/*
fi
cp -a /ro/. /src && cd /src
pip install --no-input --disable-pip-version-check --no-cache-dir \
    --index-url http://127.0.0.1:8765/simple/ "$@"
"""


def cutoff(p: dict[str, Any]) -> str:
    """The end of the pinned commit's day, UTC: what PyPI held when the commit was made."""
    return f"{p['commit_date']}T23:59:59Z"


_built: set[str] = set()  # rebuilt in this run already


SNAPSHOT = "http://snapshot.debian.org/archive/debian/{}/"


def os_packages(p: dict[str, Any]) -> list[str]:
    return list((p.get("also_installs") or {}).get("os") or [])


def os_changed(label: str) -> dict[str, dict[str, str]]:
    """prb.os_changed, "pkg=image>installed,...": packages the image had whose version the OS
    install changed (taken back to the snapshot so a -dev package's exact dependency holds)."""
    changed = {}
    for item in filter(None, label.split(",")):
        name, _, versions = item.partition("=")
        image, _, installed = versions.partition(">")
        changed[name] = {"image": image, "installed": installed}
    return changed


def os_snapshot(p: dict[str, Any]) -> str | None:
    """The snapshot.debian.org archive at the commit's cutoff, if the project installs OS
    packages: 2021-05-31T23:59:59Z gives .../archive/debian/20210531T235959Z/."""
    if not os_packages(p):
        return None
    return SNAPSHOT.format(cutoff(p).replace("-", "").replace(":", ""))


def resolver(p: dict[str, Any]) -> str:
    """pip's resolver for the install: `run.resolver`, else pip's default (backtracking)."""
    return (p.get("run") or {}).get("resolver") or "default"


def install_key(p: dict[str, Any]) -> str:
    """What an image is installed from: the requirements files, then also_installs' packages,
    then its OS packages, then the resolver if it is not pip's default."""
    key = ",".join(p["requirements"])
    extra = (p.get("also_installs") or {}).get("packages") or []
    key += "+" + ",".join(extra) if extra else ""
    key += "+os:" + ",".join(os_packages(p)) if os_packages(p) else ""
    return key + (f"+resolver:{resolver(p)}" if resolver(p) != "default" else "")


def image_labels(tag: str) -> dict[str, str] | None:
    """An image's labels, None if there is no image. Read as JSON: a Go template's
    `index .Config.Labels "name"` gives "" for a label the image does not have, the same as an
    empty one."""
    out = subprocess.run(["docker", "image", "inspect", "-f", "{{json .Config.Labels}}", tag],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return json.loads(out.stdout) or {}


def has_label(tag: str, name: str) -> bool:
    return name in (image_labels(tag) or {})


def installed_from(tag: str) -> str | None:
    """What an image was installed from (its label), "" if unrecorded, None if absent."""
    labels = image_labels(tag)
    return None if labels is None else labels.get("prb.requirements", "")


def needs_install(p: dict[str, Any], tag: str, rebuild: bool) -> bool:
    """The tag names commit, Python and run.files; the label must match install_key too."""
    have = installed_from(tag)
    if have is None:
        return True
    if have != install_key(p):
        print(f"{p['name']}: {tag} was installed from {have or 'unrecorded requirements'}, "
              f"not {install_key(p)}; reinstalling")
        return True
    if os_packages(p) and not has_label(tag, "prb.os_from_image"):
        print(f"{p['name']}: {tag} does not record which OS packages came with the image; "
              "reinstalling")
        return True
    return rebuild and tag not in _built


def build(p: dict[str, Any], clones: Path, rebuild: bool) -> str:
    tag = tag_for(p)
    if not needs_install(p, tag, rebuild):
        return tag
    version = python_release(p)
    base = base_image(p)
    if base is None:
        raise SystemExit(f"{p['name']}: no python:{version} image")
    clone = ensure_clone(p, clones)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "src"
        export_tree(p, clone, tree)
        req = Path(tmp) / "req"
        req.mkdir()
        lock = [f for f in p["requirements"] if Path(f).name in LOCKFILES]
        if lock:
            pins = lockfile_pins(p, tree, lock[0])
            (req / "requirements.txt").write_text(
                "".join(f"{n}=={v}\n" for n, v in sorted(pins.items())))
            targets = ["/req/requirements.txt"]
        else:
            targets = [f"/src/{f}" for f in p["requirements"]]
        # also_installs: what the documented deployment installs beside the requirements files
        # (a server from the OS package manager, a second pip command), in the same pip run.
        args = [a for t in targets for a in ("-r", t)]
        args += (p.get("also_installs") or {}).get("packages") or []
        if resolver(p) == "legacy":  # pins that only pip's pre-2020 resolver accepts
            args.insert(0, "--use-deprecated=legacy-resolver")
        container = f"prb-install-{p['name']}"
        os_env = ["-e", "PRB_OS_PACKAGES=" + " ".join(os_packages(p)),
                  "-e", f"PRB_OS_SNAPSHOT={os_snapshot(p) or ''}"]
        for attempt in range(3):
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
            print(f"{p['name']}: installing {len(targets)} file(s) into {base} ({PLATFORM})")
            out = subprocess.run(
                ["docker", "run", "--name", container, "--platform", PLATFORM, *os_env,
                 "-v", f"{tree}:/ro:ro", "-v", f"{req}:/req:ro", "-v", f"{HARNESS}:/harness:ro",
                 base, "sh", "-c", INSTALL, "install", cutoff(p), *args],
                capture_output=True, text=True, timeout=3600)
            log = (out.stdout + out.stderr).strip()
            if out.returncode == 0:
                fallbacks = sorted(set(re.findall(r"^pypi_asof: fallback (\S+):", log, re.M)))
                os_release = ",".join(re.findall(r"^prb_os: release (\S+)$", log, re.M))
                os_suites = ",".join(re.findall(r"^prb_os: suite (\S+)$", log, re.M))
                os_versions = ",".join(re.findall(r"^prb_os: version (\S+)$", log, re.M))
                os_from_image = ",".join(re.findall(r"^prb_os: in image (\S+)$", log, re.M))
                os_changed = ",".join(re.findall(r"^prb_os: changed (\S+)$", log, re.M))
                break
            network = NETWORK_ERRORS.search(log) or "pypi_asof: upstream error" in log
            if not (network and attempt < 2):
                subprocess.run(["docker", "rm", "-f", container], capture_output=True)
                raise SystemExit(f"{p['name']}: install failed:\n{log[-3000:]}")
        # The fallbacks travel with the image, so every observation made from it reports them.
        label = (f'prb.index_fallbacks="{",".join(fallbacks)}" '
                 f'prb.requirements="{install_key(p)}" '  # quoted: packages may hold "="
                 f'prb.os_snapshot="{os_snapshot(p) or ""}" prb.os_release="{os_release}" '
                 f'prb.os_suites="{os_suites}" '
                 f'prb.os_packages="{os_versions}" prb.os_from_image="{os_from_image}" '
                 f'prb.os_changed="{os_changed}"')
        subprocess.run(["docker", "commit", "-c", "WORKDIR /src", "-c", f"LABEL {label}",
                        container, tag], check=True, capture_output=True)
        subprocess.run(["docker", "rm", container], capture_output=True)
    _built.add(tag)
    return tag


def project_root(p: dict[str, Any]) -> str:
    root = (p.get("run") or {}).get("root")
    return f"/src/{root}" if root else "/src"


def settings_arg(p: dict[str, Any]) -> str:
    if p["framework"] != "django":
        return "-"
    if not p["settings"]:
        raise SystemExit(f"{p['name']}: a Django project needs settings in projects.yaml")
    return str(p["settings"])


def start_services(p: dict[str, Any], services: list[dict[str, Any]]) -> str:
    """Start run.services on an internal network (no route out) and wait until each is ready.

    Only workloads use them; a sweep imports modules and never connects to anything.
    """
    network = f"prb-{p['name']}"
    stop_services(p, services, network)
    try:
        docker(p, "creating network", ["network", "create", "--internal", network])
        for s in services:
            envs = [a for k, v in (s.get("env") or {}).items() for a in ("-e", f"{k}={v}")]
            # The app's platform: some images (MySQL 5.7, for one) are published for amd64 only.
            docker(p, f"starting service {s['name']}",
                   ["run", "-d", "--platform", PLATFORM, "--name", f"{network}-{s['name']}",
                    "--network", network, "--network-alias", s["name"], *envs, s["image"]])
        for s in services:
            for _ in range(120):
                ready = subprocess.run(["docker", "exec", f"{network}-{s['name']}", *s["ready"]],
                                       capture_output=True)
                if ready.returncode == 0:
                    break
                time.sleep(1)
            else:
                raise SystemExit(f"{p['name']}: service {s['name']} never became ready")
    except BaseException:
        # Nothing of a failed start is left running to collide with the next run.
        stop_services(p, services, network)
        raise
    return network


def docker(p: dict[str, Any], doing: str, args: list[str]) -> None:
    """Run a docker command; if it fails, stop with Docker's own error message."""
    out = subprocess.run(["docker", *args], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"{p['name']}: {doing} failed (docker exit status {out.returncode}): "
                         f"{(out.stderr or out.stdout).strip()}")


def stop_services(p: dict[str, Any], services: list[dict[str, Any]], network: str) -> None:
    for s in services:
        subprocess.run(["docker", "rm", "-f", f"{network}-{s['name']}"], capture_output=True)
    subprocess.run(["docker", "network", "rm", network], capture_output=True)


PROBE_ID = re.compile(r"[a-z0-9][a-z0-9._-]*")


def observe(p: dict[str, Any], kind: str, args: argparse.Namespace) -> Path:
    base: list[str] = []
    if kind == "sweep":
        workload_dir, workload = HARNESS, "import_sweep.py"
    elif kind == "probe":
        workload_dir = args.workloads.resolve()
        workload = f"probes/{p['name']}/{args.probe}.py"
        if not (workload_dir / workload).is_file():
            raise SystemExit(f"{p['name']}: no probe at {workload_dir / workload}")
        if (workload_dir / f"{p['name']}.py").is_file():
            base = ["--base", f"/workloads/{p['name']}.py"]
    else:
        workload_dir, workload = args.workloads.resolve(), f"{p['name']}.py"
        if not (workload_dir / workload).is_file():
            raise SystemExit(f"{p['name']}: no workload at {workload_dir / workload}")
    tag = build(p, args.clones, args.rebuild)
    out_dir = (args.out / p["name"] / ("probes" if kind == "probe" else "")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = args.probe if kind == "probe" else kind
    live = kind in ("workload", "probe")  # runs the app: its services and its server
    envs = [a for k, v in ((p.get("run") or {}).get("env") or {}).items()
            for a in ("-e", f"{k}={v}")]
    services = ((p.get("run") or {}).get("services") or []) if live else []
    command = (p.get("run") or {}).get("server")
    server = ["-e", "PRB_SERVER=" + json.dumps(command)] if command and live else []
    network = start_services(p, services) if services else "none"
    print(f"{p['name']}: {kind} in {tag}, "
          + (f"internal network {network} with {', '.join(s['name'] for s in services)}"
             if services else "network off"))
    try:
        subprocess.run(
            ["docker", "run", "--rm", "--platform", PLATFORM, "--network", network,
             "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--memory", "4g", "--pids-limit", "512",
             "-v", f"{HARNESS}:/harness:ro", "-v", f"{workload_dir}:/workloads:ro",
             "-v", f"{ROOT / 'workloads'}:/helpers:ro",
             "-v", f"{out_dir}:/out", "-e", "PYTHONDONTWRITEBYTECODE=1",
             "-e", "PYTHONHASHSEED=0", "-e", "PYTHONPATH=/harness/site",
             "-e", "PRB_PROC_DIR=/tmp/prb-procs", *server, *envs, tag,
             "python", "/harness/observe.py", "--project", project_root(p),
             "--settings", settings_arg(p),
             "--workload", f"/workloads/{workload}", *base, "--helpers", "/helpers",
             "--out", f"/out/{out_name}.json"],
            check=True, timeout=3600)
    finally:
        if services:
            stop_services(p, services, network)
    path = out_dir / f"{out_name}.json"
    result = json.loads(path.read_text())
    labels = subprocess.run(
        ["docker", "image", "inspect", "-f", "{{.Id}}|{{json .Config.Labels}}", tag],
        capture_output=True, text=True, check=True).stdout.strip()
    image_id, _, labels = labels.partition("|")
    labels = json.loads(labels) or {}
    fallbacks = labels.get("prb.index_fallbacks", "")
    os_versions = [v for v in labels.get("prb.os_packages", "").split(",") if v]
    result["bench"] = {
        "name": p["name"], "repo": p["repo"], "commit": p["commit"], "kind": kind,
        "harness_version": HARNESS_VERSION, "platform": PLATFORM, "image": tag,
        "base_image": base_image(p), "image_id": image_id,
        "index_as_of": cutoff(p),
        "index_fallbacks": [f for f in fallbacks.split(",") if f],
        "os_snapshot": labels.get("prb.os_snapshot") or None,
        "os_release": labels.get("prb.os_release") or None,
        "os_suites": [x for x in labels.get("prb.os_suites", "").split(",") if x],
        "os_packages": dict(v.split("=", 1) for v in os_versions),
        "os_from_image": [x for x in labels.get("prb.os_from_image", "").split(",") if x],
        "os_changed": os_changed(labels.get("prb.os_changed", "")),
        "workload_sha256": hashlib.sha256((workload_dir / workload).read_bytes()).hexdigest(),
        **({"probe": args.probe, "base_sha256": hashlib.sha256(
            (workload_dir / f"{p['name']}.py").read_bytes()).hexdigest() if base else None}
           if kind == "probe" else {}),
        "services": [s["image"] for s in services],
        "settings": settings_arg(p),
        "resolver": resolver(p),
        "overrides_sha256": p.get("overrides"),
    }
    path.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", choices=["sweep", "workload", "probe", "all"])
    parser.add_argument("name", nargs="?",
                        help="project name; required unless kind is all, which without one runs "
                             "every tuning project")
    parser.add_argument("--clones", type=Path, default=ROOT / ".cache" / "clones")
    parser.add_argument("--workloads", type=Path, default=ROOT / "workloads")
    parser.add_argument("--out", type=Path, default=ROOT / "observations")
    parser.add_argument("--probe", help="for kind probe: the probe's ID, the name of "
                                        "workloads/probes/NAME/ID.py without .py")
    parser.add_argument("--rebuild", action="store_true", help="reinstall even if the image exists")
    args = parser.parse_args()
    known = projects(args.workloads / "projects.yaml")
    if args.name is not None and args.name not in known:
        parser.error(f"unknown project {args.name!r}")
    if (args.kind == "probe") != (args.probe is not None):
        parser.error("--probe goes with kind probe, and kind probe needs --probe")
    if args.probe is not None and not PROBE_ID.fullmatch(args.probe):
        parser.error(f"a probe ID is lower-case letters, digits, '.', '_' and '-': {args.probe!r}")
    if args.kind == "all":
        chosen = [known[args.name]] if args.name else [
            p for p in known.values() if p["role"] == "tuning"]
        jobs = [(p, k) for p in chosen for k in ("sweep", "workload")]
    elif args.name is None:
        parser.error(f"{args.kind} needs a project name")
    else:
        jobs = [(known[args.name], args.kind)]
    failed = []
    for p, kind in jobs:
        try:
            print(observe(p, kind, args))
        except (SystemExit, subprocess.CalledProcessError) as exc:
            print(f"{p['name']} {kind}: FAILED: {exc}", file=sys.stderr)
            failed.append(f"{p['name']} {kind}")
    if failed:
        print(f"failed: {', '.join(failed)}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
