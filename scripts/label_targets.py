# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2"]
# ///
"""List the advisories each project needs a label for, and write skeleton label files.

    uv run scripts/label_targets.py                      # every tuning project, to labels/
    uv run scripts/label_targets.py shop justdjango      # named projects
    uv run scripts/label_targets.py --list shop          # print the targets, write nothing
    uv run scripts/label_targets.py --observations DIR --labels DIR NAME   # e.g. sealed folders

Targets follow labels/README.md, "Which advisories are labelled": every record of the pinned
OSV snapshot (labels/osv-snapshot.yaml) whose affected versions include a version in the
`packages` of the project's observations (sweep and workload, which must agree), withdrawn
records left out, one target per alias group and package. A record's listed `versions` match
the installed one by PEP 440 equality (`2019.06.16` is `2019.6.16`); its ECOSYSTEM ranges are
evaluated as OSV specifies. A group whose records disagree is a target, with a `note` naming
which records include the installed version.

The snapshot zip is read from --zip if given, else from the cache (.cache/osv/), else
downloaded: first from `url`, then from `archive` if `url` no longer serves the same bytes
(OSV replaces its export daily). It is used only if its SHA-256 is the one in the snapshot
file.

A skeleton is the README's format with every target and empty label fields. An existing label
file is never overwritten: the script reports which targets it lacks or has in excess.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import yaml
from packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "labels/osv-snapshot.yaml"
CACHE = ROOT / ".cache/osv"


def norm(name: str) -> str:
    """PEP 503 normalized name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _version(text: str) -> Version | None:
    try:
        return Version(text)
    except InvalidVersion:
        return None


_WARNED: set[str] = set()


def warn(message: str) -> None:
    """Say once, on stderr, that something could not be evaluated: a skipped range event can
    drop a target without any other sign."""
    if message not in _WARNED:
        _WARNED.add(message)
        print(f"warning: {message}", file=sys.stderr)


# --- the snapshot -----------------------------------------------------------------------------


def snapshot_zip(meta: dict, given: Path | None) -> Path:
    """The snapshot zip, checked against meta's sha256."""
    want = meta["sha256"]
    if given:
        if _sha256(given) != want:
            sys.exit(f"{given}: SHA-256 is not {want} (labels/osv-snapshot.yaml)")
        return given
    path = CACHE / f"osv-pypi-{meta['date']}.zip"
    if path.exists() and _sha256(path) == want:
        return path
    CACHE.mkdir(parents=True, exist_ok=True)
    for key in ("url", "archive"):
        url = meta.get(key)
        if not url:
            continue
        print(f"downloading {url}", file=sys.stderr)
        tmp = path.with_suffix(".part")
        try:
            with urllib.request.urlopen(url, timeout=300) as resp, open(tmp, "wb") as out:
                while chunk := resp.read(1 << 20):
                    out.write(chunk)
        except OSError as err:
            print(f"  failed: {err}", file=sys.stderr)
            continue
        if _sha256(tmp) == want:
            tmp.replace(path)
            return path
        print(f"  not the snapshot (SHA-256 differs); {key} has changed", file=sys.stderr)
        tmp.unlink()
    sys.exit(f"no copy of the {meta['date']} snapshot matches SHA-256 {want}")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def load_records(path: Path) -> list[dict]:
    """Every record in the zip, withdrawn ones left out."""
    with zipfile.ZipFile(path) as zf:
        records = [json.loads(zf.read(i)) for i in zf.infolist() if i.filename.endswith(".json")]
    return [r for r in records if not r.get("withdrawn")]


# --- matching ---------------------------------------------------------------------------------


def _entries(record: dict, name: str) -> list[dict]:
    return [a for a in record.get("affected", [])
            if a.get("package", {}).get("ecosystem") == "PyPI"
            and norm(a["package"].get("name", "")) == name]


def affects(record: dict, name: str, version: str) -> bool:
    """Whether the record's affected versions for package `name` include `version`: its
    `versions` list, or an ECOSYSTEM range (OSV's evaluation: events in version order)."""
    want = _version(version)
    for entry in _entries(record, name):
        listed = entry.get("versions", [])
        if version in listed or (want and any(_version(x) == want for x in listed)):
            return True
        ranges = [r for r in entry.get("ranges", []) if r.get("type") == "ECOSYSTEM"]
        if want is None:
            if ranges:
                warn(f"{record['id']}: installed {name} {version} is not a PEP 440 version; "
                     "its ranges were not evaluated")
            continue
        for rng in ranges:
            if _in_range(rng.get("events", []), want, record["id"]):
                return True
    return False


def _in_range(events: list[dict], want: Version, record_id: str) -> bool:
    timed = []
    for event in events:
        for kind, raw in event.items():
            at = _version(raw)
            if at is None:
                warn(f"{record_id}: range event {kind}: {raw!r} is not a PEP 440 version; "
                     "skipped")
            else:
                timed.append((kind, at))
    inside = False
    for kind, at in sorted(timed, key=lambda t: t[1]):
        if kind == "introduced" and want >= at:
            inside = True
        elif kind in ("fixed", "limit") and want >= at:
            inside = False
        elif kind == "last_affected" and want > at:
            inside = False
    return inside


def alias_groups(records: list[dict], name: str) -> list[list[dict]]:
    """Records that name package `name`, joined through their id and aliases, transitively
    (labels/README.md, "Alias group")."""
    named = [r for r in records if _entries(r, name)]
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in named:
        for alias in r.get("aliases", []):
            parent[find(alias)] = find(r["id"])
    groups: dict[str, list[dict]] = {}
    for r in named:
        groups.setdefault(find(r["id"]), []).append(r)
    return [sorted(g, key=lambda r: r["id"]) for g in groups.values()]


def group_id(members: list[dict]) -> tuple[str, list[str]]:
    """The group's id (its GHSA id, else its PYSEC id, else the lowest record id) and every
    other id of its records and their aliases, sorted."""
    ids = {m["id"] for m in members} | {a for m in members for a in m.get("aliases", [])}
    for prefix in ("GHSA-", "PYSEC-"):
        pick = sorted(i for i in ids if i.startswith(prefix))
        if pick:
            return pick[0], sorted(ids - {pick[0]})
    own = min(m["id"] for m in members)
    return own, sorted(ids - {own})


def targets(records: list[dict], packages: dict[str, str]) -> list[dict]:
    """One target per (alias group, installed package) the group affects."""
    out = []
    for name, version in sorted(packages.items()):
        for members in alias_groups(records, name):
            matched = [m["id"] for m in members if affects(m, name, version)]
            if not matched:
                continue
            advisory, aliases = group_id(members)
            target = {"advisory": advisory, "aliases": aliases, "package": name,
                      "version": version}
            if len(matched) < len(members):
                others = [m["id"] for m in members if m["id"] not in matched]
                target["note"] = (f"records disagree: {', '.join(matched)} include {version}; "
                                  f"{', '.join(others)} do not")
            out.append(target)
    return sorted(out, key=lambda t: (t["package"], t["advisory"]))


# --- projects and files -----------------------------------------------------------------------


def installed(obs_dir: Path) -> tuple[dict[str, str], dict[str, dict]]:
    """The packages of a project's observations (sweep and workload must agree), and each
    run's provenance for the label file's `observations`."""
    packages: dict[str, str] | None = None
    runs = {}
    for kind in ("sweep", "workload"):
        path = obs_dir / f"{kind}.json"
        if not path.exists():
            sys.exit(f"{path}: missing; targets need both runs")
        obs = json.loads(path.read_text())
        pkgs: dict[str, str] = {}
        for raw, version in obs["packages"].items():
            name = norm(raw)
            if pkgs.get(name, version) != version:
                sys.exit(f"{path}: {name} installed twice ({pkgs[name]}, {version})")
            pkgs[name] = version
        if packages is not None and pkgs != packages:
            sys.exit(f"{obs_dir}: sweep and workload installed different packages")
        packages = pkgs
        runs[kind] = {"image_id": obs["bench"]["image_id"],
                      "workload_sha256": obs["bench"]["workload_sha256"]}
    return packages or {}, runs


def skeleton(project: dict, snapshot_date: str, runs: dict, found: list[dict]) -> dict:
    labels = []
    for t in found:
        label = {
            "advisory": t["advisory"], "aliases": t["aliases"], "package": t["package"],
            "version": t["version"],
            "vulnerable": {"scope": None, "code": [], "source": None},
            "label": None,
            "evidence": {"method": None, "detail": None, "refs": []},
            "second_method": {"method": None, "by": None, "result": None},
        }
        if "note" in t:
            label["note"] = t["note"]
        labels.append(label)
    return {"project": project["name"], "commit": project["commit"],
            "osv_snapshot": snapshot_date, "observations": runs, "labels": labels}


def compare(path: Path, found: list[dict]) -> list[str]:
    """How an existing label file's targets differ from `found`."""
    have = {(x["advisory"], x["package"]) for x in yaml.safe_load(path.read_text())["labels"]}
    want = {(t["advisory"], t["package"]) for t in found}
    return ([f"  missing {a} ({p})" for a, p in sorted(want - have)] +
            [f"  not a target {a} ({p})" for a, p in sorted(have - want)])


class _Dumper(yaml.SafeDumper):
    pass


def _flow_short_lists(dumper: yaml.SafeDumper, data: list):
    flow = all(isinstance(x, str) for x in data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_Dumper.add_representer(list, _flow_short_lists)


def dump(doc: dict) -> str:
    return ("# Skeleton from scripts/label_targets.py; format in labels/README.md.\n" +
            yaml.dump(doc, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("names", nargs="*", help="projects (default: every tuning project)")
    parser.add_argument("--list", action="store_true", help="print targets, write nothing")
    parser.add_argument("--zip", type=Path, help="a local copy of the snapshot zip")
    parser.add_argument("--observations", type=Path, default=ROOT / "observations")
    parser.add_argument("--labels", type=Path, default=ROOT / "labels")
    args = parser.parse_args(argv)

    meta = yaml.safe_load(SNAPSHOT.read_text())
    projects = {p["name"]: p for p in yaml.safe_load((ROOT / "projects.yaml").read_text())
                ["projects"]}
    names = args.names or [n for n, p in projects.items() if p["role"] == "tuning"]
    unknown = [n for n in names if n not in projects]
    if unknown:
        parser.error(f"not in projects.yaml: {', '.join(unknown)}")

    records = load_records(snapshot_zip(meta, args.zip))
    status = 0
    for name in names:
        packages, runs = installed(args.observations / name)
        found = targets(records, packages)
        if args.list:
            for t in found:
                print(f"{name}\t{t['package']}=={t['version']}\t{t['advisory']}"
                      f"\t{','.join(t['aliases'])}" + (f"\t{t['note']}" if "note" in t else ""))
            continue
        path = args.labels / f"{name}.yaml"
        if path.exists():
            diff = compare(path, found)
            print(f"{path}: exists, not overwritten; " +
                  ("targets match" if not diff else f"{len(diff)} differences"))
            if diff:
                print("\n".join(diff))
                status = 1
            continue
        path.write_text(dump(skeleton(projects[name], str(meta["date"]), runs, found)))
        print(f"{path}: {len(found)} targets")
    return status


if __name__ == "__main__":
    sys.exit(main())
