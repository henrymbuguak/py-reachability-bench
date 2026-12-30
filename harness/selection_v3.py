"""How selection version 3 chose the install image and read lockfiles, kept word for word.

The projects chosen by hand or under version 3 were installed and observed this way, so trace.py
keeps using it for them. Projects chosen under version 4 or later use scripts/select_projects.py.
Don't change this file: published observations depend on it.
"""

from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path

# Debian releases in order; the one stable on the cutoff date comes first, then later releases
# for Python minors never published on it.
DEBIAN_AT_CUTOFF = "buster"
DEBIAN_LATER = ["bullseye", "bookworm", "trixie"]


def lockfile_pins(root: Path, name: str) -> dict[str, str] | None:
    path = root / name
    if name == "Pipfile.lock":
        data = json.loads(path.read_text())
        return {k.lower(): v["version"].lstrip("=") for k, v in data.get("default", {}).items()
                if isinstance(v, dict) and str(v.get("version", "")).startswith("==")}
    if name == "poetry.lock":
        lock = tomllib.loads(path.read_text())
        packages = lock.get("package", [])
        if all("category" in p for p in packages):
            return {p["name"].lower(): p["version"] for p in packages
                    if p.get("category") == "main"}
        # Newer lockfiles drop categories: take the closure of pyproject's main dependencies.
        pyproject = tomllib.loads((root / "pyproject.toml").read_text())
        main = set(pyproject.get("tool", {}).get("poetry", {}).get("dependencies", {}))
        main.discard("python")
        by_name = {p["name"].lower(): p for p in packages}
        todo, keep = [m.lower() for m in main], {}
        while todo:
            n = todo.pop()
            if n in keep or n not in by_name:
                continue
            keep[n] = by_name[n]["version"]
            todo += [d.lower() for d in by_name[n].get("dependencies", {})]
        return keep
    if name == "pdm.lock":
        lock = tomllib.loads(path.read_text())
        return {p["name"].lower(): p["version"] for p in lock.get("package", [])
                if "default" in p.get("groups", ["default"])}
    return None  # uv.lock: cannot exist before the 2021 cutoff; never reached under this rule


_images: dict[str, str | None] = {}


def image_for(minor: str) -> str | None:
    """python:<minor>-<debian> for the cutoff's Debian release, else the oldest one published."""
    if minor not in _images:
        _images[minor] = None
        for codename in [DEBIAN_AT_CUTOFF, *DEBIAN_LATER]:
            tag = f"python:{minor}-{codename}"
            found = subprocess.run(["docker", "manifest", "inspect", tag], capture_output=True)
            if found.returncode == 0:
                _images[minor] = tag
                break
    return _images[minor]
