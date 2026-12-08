# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3", "packaging==24.2", "pytest==8.3.4"]
# ///
"""Tests for label_targets.py on synthetic OSV records. No network.

    uv run scripts/test_label_targets.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

spec = importlib.util.spec_from_file_location(
    "label_targets", Path(__file__).with_name("label_targets.py"))
lt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lt)


def rec(id_: str, aliases=(), package="examplepkg", events=None, versions=(), **extra) -> dict:
    events = events if events is not None else [{"introduced": "0"}, {"fixed": "2.0"}]
    return {"id": id_, "aliases": list(aliases), **extra, "affected": [{
        "package": {"ecosystem": "PyPI", "name": package},
        "ranges": [{"type": "ECOSYSTEM", "events": events}],
        "versions": list(versions)}]}


def ids(groups: list[list[dict]]) -> list[list[str]]:
    return sorted(sorted(r["id"] for r in g) for g in groups)


# --- alias groups -----------------------------------------------------------------------------


def test_records_naming_each_other_are_one_group() -> None:
    records = [rec("GHSA-aaaa-aaaa-aaaa", ["PYSEC-2020-1", "CVE-2020-1"]),
               rec("PYSEC-2020-1", ["GHSA-aaaa-aaaa-aaaa", "CVE-2020-1"])]
    assert ids(lt.alias_groups(records, "examplepkg")) == [
        ["GHSA-aaaa-aaaa-aaaa", "PYSEC-2020-1"]]


def test_groups_join_transitively_through_a_shared_alias() -> None:
    # A and C never name each other; both name the same CVE, and B names C
    records = [rec("GHSA-aaaa-aaaa-aaaa", ["CVE-2020-1"]),
               rec("PYSEC-2020-1", ["CVE-2020-1"]),
               rec("BIT-examplepkg-1", ["PYSEC-2020-1"]),
               rec("GHSA-zzzz-zzzz-zzzz", ["CVE-2020-2"])]
    assert ids(lt.alias_groups(records, "examplepkg")) == [
        ["BIT-examplepkg-1", "GHSA-aaaa-aaaa-aaaa", "PYSEC-2020-1"], ["GHSA-zzzz-zzzz-zzzz"]]


def test_groups_are_per_package() -> None:
    # one CVE filed against two packages: each package gets its own group, without the other's
    records = [rec("GHSA-aaaa-aaaa-aaaa", ["CVE-2020-1"], package="examplepkg"),
               rec("GHSA-bbbb-bbbb-bbbb", ["CVE-2020-1"], package="otherpkg")]
    assert ids(lt.alias_groups(records, "examplepkg")) == [["GHSA-aaaa-aaaa-aaaa"]]
    assert ids(lt.alias_groups(records, "otherpkg")) == [["GHSA-bbbb-bbbb-bbbb"]]


def test_package_names_are_pep503_normalized() -> None:
    records = [rec("GHSA-aaaa-aaaa-aaaa", package="Example_Pkg")]
    assert ids(lt.alias_groups(records, "example-pkg")) == [["GHSA-aaaa-aaaa-aaaa"]]


# --- the group's id ---------------------------------------------------------------------------


def test_id_prefers_ghsa_then_pysec_then_the_lowest_own_id() -> None:
    assert lt.group_id([rec("PYSEC-2020-1", ["CVE-2020-1", "GHSA-bbbb-bbbb-bbbb"]),
                        rec("GHSA-aaaa-aaaa-aaaa", ["PYSEC-2020-1"])]) == (
        "GHSA-aaaa-aaaa-aaaa", ["CVE-2020-1", "GHSA-bbbb-bbbb-bbbb", "PYSEC-2020-1"])
    assert lt.group_id([rec("PYSEC-2020-9", ["CVE-2020-1", "PYSEC-2020-10"])]) == (
        "PYSEC-2020-10", ["CVE-2020-1", "PYSEC-2020-9"])  # lowest by string, as sorted
    assert lt.group_id([rec("OSV-2", ["CVE-2"]), rec("OSV-1", ["OSV-2"])]) == (
        "OSV-1", ["CVE-2", "OSV-2"])


# --- affected versions ------------------------------------------------------------------------


@pytest.mark.parametrize("version, expected", [
    ("0.9", True), ("1.5", True), ("2.0", False), ("2.5", False),
    ("3.0", True), ("3.1", True), ("3.2", False)])
def test_ranges_follow_osv_event_order(version: str, expected: bool) -> None:
    r = rec("X", events=[{"introduced": "3.0"}, {"last_affected": "3.1"},
                         {"introduced": "0"}, {"fixed": "2.0"}])
    assert lt.affects(r, "examplepkg", version) is expected


def test_listed_versions_match_by_pep440_equality() -> None:
    r = rec("X", events=[{"introduced": "5.0"}, {"fixed": "6.0"}], versions=["2019.06.16"])
    assert lt.affects(r, "examplepkg", "2019.6.16")
    assert not lt.affects(r, "examplepkg", "2019.6.17")


def test_an_unparseable_range_version_is_warned_about(capsys) -> None:
    r = rec("GHSA-aaaa-aaaa-aaaa", events=[{"introduced": "not a version"}, {"fixed": "2.0"}])
    assert not lt.affects(r, "examplepkg", "1.0")
    assert "GHSA-aaaa-aaaa-aaaa: range event introduced: 'not a version'" in capsys.readouterr().err
    assert not lt.affects(rec("GHSA-bbbb-bbbb-bbbb"), "examplepkg", "not.a.version")
    assert "installed examplepkg not.a.version" in capsys.readouterr().err


def test_one_target_per_group_with_a_note_when_records_disagree() -> None:
    records = [rec("GHSA-aaaa-aaaa-aaaa", ["PYSEC-2020-1"]),
               rec("PYSEC-2020-1", ["GHSA-aaaa-aaaa-aaaa"],
                   events=[{"introduced": "1.5"}, {"fixed": "2.0"}]),
               rec("GHSA-cccc-cccc-cccc", events=[{"introduced": "3.0"}])]
    found = lt.targets(records, {"examplepkg": "1.0", "unrelated": "1.0"})
    assert [(t["advisory"], t["aliases"]) for t in found] == [
        ("GHSA-aaaa-aaaa-aaaa", ["PYSEC-2020-1"])]
    assert "GHSA-aaaa-aaaa-aaaa include 1.0; PYSEC-2020-1 do not" in found[0]["note"]
    assert "note" not in lt.targets(records, {"examplepkg": "1.7"})[0]


# --- the snapshot and the files ---------------------------------------------------------------


def make_zip(path: Path, records: list[dict]) -> str:
    with zipfile.ZipFile(path, "w") as zf:
        for r in records:
            zf.writestr(f"{r['id']}.json", json.dumps(r))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_withdrawn_records_are_left_out(tmp_path: Path) -> None:
    path = tmp_path / "all.zip"
    make_zip(path, [rec("GHSA-aaaa-aaaa-aaaa"),
                    rec("GHSA-bbbb-bbbb-bbbb", withdrawn="2024-01-01T00:00:00Z")])
    assert [r["id"] for r in lt.load_records(path)] == ["GHSA-aaaa-aaaa-aaaa"]


def test_a_zip_with_another_hash_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "all.zip"
    make_zip(path, [rec("GHSA-aaaa-aaaa-aaaa")])
    with pytest.raises(SystemExit):
        lt.snapshot_zip({"date": "2026-01-01", "sha256": "0" * 64}, path)


def test_skeleton_files_are_written_once(tmp_path: Path, monkeypatch, capsys) -> None:
    records = [rec("GHSA-aaaa-aaaa-aaaa", ["CVE-2020-1"])]
    sha = make_zip(tmp_path / "all.zip", records)
    (tmp_path / "osv.yaml").write_text(yaml.safe_dump({"date": "2026-01-01", "sha256": sha}))
    monkeypatch.setattr(lt, "SNAPSHOT", tmp_path / "osv.yaml")
    obs = tmp_path / "obs/shop"
    obs.mkdir(parents=True)
    for kind in ("sweep", "workload"):
        (obs / f"{kind}.json").write_text(json.dumps({
            "packages": {"ExamplePkg": "1.0"},
            "bench": {"image_id": "sha256:i", "workload_sha256": kind}}))
    argv = ["--zip", str(tmp_path / "all.zip"), "--observations", str(tmp_path / "obs"),
            "--labels", str(tmp_path), "shop"]
    assert lt.main(argv) == 0
    doc = yaml.safe_load((tmp_path / "shop.yaml").read_text())
    assert doc["project"] == "shop" and doc["osv_snapshot"] == "2026-01-01"
    assert doc["observations"]["workload"] == {"image_id": "sha256:i",
                                               "workload_sha256": "workload"}
    [label] = doc["labels"]
    assert (label["advisory"], label["aliases"], label["package"], label["version"]) == (
        "GHSA-aaaa-aaaa-aaaa", ["CVE-2020-1"], "examplepkg", "1.0")
    assert label["label"] is None and label["second_method"]["method"] is None
    # a second run keeps the file, and reports a target it lacks
    label["advisory"] = "GHSA-old0-old0-old0"
    (tmp_path / "shop.yaml").write_text(yaml.safe_dump(doc))
    assert lt.main(argv) == 1
    out = capsys.readouterr().out
    assert "missing GHSA-aaaa-aaaa-aaaa" in out and "not a target GHSA-old0-old0-old0" in out


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
