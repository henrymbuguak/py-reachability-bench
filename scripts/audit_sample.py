# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Draw the criterion-2 audit sample (SELECTION.md, "Audit sample for the application test").

    uv run scripts/audit_sample.py 2026-11-30        # prints the sample as YAML

Population: for the given search snapshot, the last entry per candidate (by GitHub id) under the
newest rule version in the log, keeping those with a `classifier` output, i.e. every candidate
whose criterion-2 decision was logged. It is split by the classifier's own decision (included or
excluded at criterion 2, whatever happened at later criteria). Each stratum is sorted by
interleaved position; then `random.Random(YYYYMMDD).sample` draws 20 from the included stratum
and, with the same generator, 20 from the excluded stratum (or the whole stratum, if smaller).
Candidates drawn for the audit of an earlier snapshot are left out of the population, judged or not:
an earlier audit can shape the present test, so they can't measure it.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PER_STRATUM = 20


def audited_before(snapshot: str) -> set[int]:
    ids: set[int] = set()
    for path in sorted((ROOT / "selection").glob("audit-*.yaml")):
        if path.stem.removeprefix("audit-") < snapshot:
            ids |= {e["github_id"] for e in yaml.safe_load(path.read_text())["sample"]}
    return ids


def draw(snapshot: str) -> dict:
    entries = yaml.safe_load((ROOT / "selection/log.yaml").read_text())["entries"]
    entries = [e for e in entries if e["search_snapshot"] == snapshot]
    rule = max(e["rule_version"] for e in entries)
    last: dict[int, dict] = {}
    for e in entries:
        if e["rule_version"] == rule:
            last[e["github_id"]] = e
    seen = audited_before(snapshot)
    population = [e for e in last.values() if e.get("classifier") and e["github_id"] not in seen]
    seed = int(snapshot.replace("-", ""))
    rng = random.Random(seed)
    sample = []
    sizes = {}
    for stratum in ("included", "excluded"):
        group = sorted((e for e in population if e["classifier"]["decision"] == stratum),
                       key=lambda e: e["position"])
        sizes[stratum] = len(group)
        for e in rng.sample(group, min(PER_STRATUM, len(group))):
            c = e["classifier"]
            sample.append({
                "full_name": e["full_name"], "github_id": e["github_id"],
                "position": e["position"], "commit": e["commit"],
                "classifier_decision": c["decision"], "classifier_step": c["step"],
                "classifier_reason": c["reason"], "classifier_matched": c["matched"],
            })
    return {"search_snapshot": snapshot, "rule_version": rule, "seed": seed,
            "population": sizes, "sample": sample}


if __name__ == "__main__":
    print(yaml.safe_dump(draw(sys.argv[1]), sort_keys=False, allow_unicode=True, width=100), end="")
