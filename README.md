# py-reachability-bench

A benchmark for tools that decide whether a vulnerable dependency's code is actually reached by
a Python web application. It holds pinned open-source projects, advisory labels that are each
confirmed by a second method, and the workloads used to observe each project running.

It contains no project code. Each project is a repository URL and a full commit, and tools clone
it themselves.

## Contents

| Path | What it is |
| --- | --- |
| `projects.yaml` | The pinned projects, their roles (tuning or held-out), and the candidates left out, with reasons |
| `SELECTION.md` | The rule for choosing new projects, fixed before any of them is looked at |
| `HELD-OUT.md` | Who may see held-out material, and how it is sealed before each release |
| `scripts/select_projects.py` | Runs the selection rule: saves the search snapshot, applies criteria 1 to 6 in order, writes `selection/log.yaml` |
| `scripts/classify_application.py` | The mechanical application test, criterion 2 of the selection rule |
| `scripts/test_select_projects.py`, `scripts/test_classify_application.py` | Offline tests of the selection scripts, and of their agreement with `SELECTION.md` |
| `scripts/audit_sample.py` | Draws the criterion-2 audit sample from `selection/log.yaml` |
| `selection/used.yaml` | Repositories outside `projects.yaml` that were already used or looked at, which selection leaves out |
| `labels/README.md` | The format for advisory labels: per project, reachable, not-reachable or unknown, with evidence and a second method |
| `labels/<project>.yaml` | The labels for the six original tuning projects; those for the 36 projects of seal 1 are in the [`seal-1` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-1), and those for 23 of the 25 of seal 2 in the [`seal-3` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-3) |
| `labels/osv-snapshot.yaml` | The pinned OSV snapshot the labels and tool runs read advisories from, for the six original projects and the 36 of seal 1 |
| `labels/osv-snapshot-2026-12-30.yaml` | The pinned OSV snapshot for the 25 projects chosen under `SELECTION.md` version 4 |
| `labels/osv-snapshot-2026-12-31.yaml` | The pinned OSV snapshot for the 25 projects chosen under `SELECTION.md` version 5 |
| `scripts/label_targets.py` | Lists the advisories a project needs a label for, and writes a skeleton label file |
| `scripts/check_projects.py` | Checks `projects.yaml`, and with `--clones` checks each pin against local clones |
| `harness/` | The tracing harness: runs each project in Docker and records what loads and executes (`harness/README.md`) |
| `workloads/` | Scripted production-shaped sessions for the six original tuning projects, and the probes behind their run checks (`workloads/probes/`); those for the other 61 are in the `seal-1`, `seal-2` and `seal-3` releases |
| `observations/` | The harness's output for the six original tuning projects; for the other 61 it is in the `seal-1`, `seal-2` and `seal-3` releases |
| `SEALED.md` | Each sealed held-out set: its commit, its SHA-256 and the projects it covers |

## Status (31 December 2026)

92 projects are pinned: 67 are `tuning` and 25 are held-out.

- **The six original tuning projects: complete, in this repository.** 812 labels: 242 reachable, 447
  not-reachable and 123 unknown. Each is confirmed by a second method. 421 also have a run check (a
  request sent to the running project), among them every reachable label; one of those runs could not be
  made and two disagreed (`CHANGELOG.md`). The latest release, `v0.2.0`, has them all; `v0.1.0` has the
  first 357.
- **The 36 projects of seal 1: complete, in the
  [`seal-1` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-1), not in
  this repository.** Its archive holds their workloads, observations and 5,474 labels. They were held out
  until the results of the evaluation of vexproof v1.0.0-rc.1 were published, so they can't give a
  held-out figure again. `selection` in `projects.yaml` still tells the 25 chosen by rule (`rule-v3`) from the 11 picked by hand.
- **The 25 projects of seal 2 (`selection: rule-v4`): complete, in two releases, not in this repository.**
  The [`seal-2` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-2) has their
  workloads and observations, sealed before the evaluation of vexproof v1.0.0-rc.2 ran. The
  [`seal-3` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-3) has 422 labels and
  121 run checks for 23 of them, and holds the content of `seal-2` too. The labels cover the alerts on
  that evaluation's list, not every advisory that affects these projects; `filecodebox` and `tinypilot`
  had no alert on it. The [results](https://github.com/henrymbuguak/vexproof/pull/163) are published, so
  these projects can't give a held-out figure again.
- **The 25 held-out projects: chosen, with nothing made for them yet.** `SELECTION.md` version 5 chose them on
  31 December 2026 (`selection/README.md`). Their workloads, observations and labels don't exist yet, and will
  be made and sealed in the order that `HELD-OUT.md` sets.

A command that takes every tuning project by default (`harness/trace.py all`, `scripts/label_targets.py`)
now takes all 67 of them, but the files of 61 are not here. Name the projects you want. For any of the 61,
unpack the archive that has it (`seal-1` for the 36, `seal-3` for the 25) into an empty folder and point the
command at it (`--workloads` and `--out`, or `--observations` and `--labels`). Before running photonix,
openagents or swirl-search, run `workloads/data/fetch.py` in that folder: it downloads the files that the
archive leaves out. `scripts/label_targets.py` reads `labels/osv-snapshot.yaml` only, so its targets for the
25 are not those of their own snapshot.

Every label records its evidence, so anyone can check it. Three of the 6,708 labels, all `unknown`, have
no evidence to cite and say so.

### How separate the labelling was from the tools

Labels are written by AI agent sessions kept apart from the tools' development, and never from a tool's
output (`HELD-OUT.md`). One tool, vexproof, has been evaluated so far. The dataset and vexproof have the
same maintainer, and the separation was not complete:

- **Its plugin was switched on while most of seal 1 was labelled.** From 26 to 30 December 2026, when 27 of
  the 36 projects got their labels, vexproof's tool names and short instructions were visible to the
  labelling session and its second readers. The sessions' records show no call to any of its tools.
- **Its developers also work on the harness.** The first workloads for shop and justdjango came from
  vexproof's repository, and its development session wrote some of the harness fixes. The two sides
  exchanged messages about harness problems.
- **Details of held-out workloads reached vexproof's development session.** Between 3 and 12
  December 2026, the maintainer pasted at least 10 updates from the labelling side that held such details,
  which the session should not have seen: two on 3 December, two on 5 December, two on 8 December and four on
  12 December. One of the 8 December updates also said how a held-out project's packaging advisories had been
  labelled.
- **vexproof's development session influenced one held-out workload.** On 16 and 17 December 2026, the two
  sides messaged each other directly about requests that stalled in that workload. Its final server settings
  follow the development session's advice. In the labelling side's comparison of the observations before and
  after, the executed functions and loaded modules did not change.

## Tuning and held-out

A tool's rules and prompts may be tuned on `tuning` projects only. Held-out workloads and labels
are written apart from the tools' development, kept sealed until a release evaluation, and published
once its results are, which are published unchanged, failures included. `HELD-OUT.md` has the rules, and
"How separate the labelling was from the tools" says where practice fell short of them.

## Checking

```sh
uv run scripts/check_projects.py
uv run scripts/check_projects.py --clones path/to/clones   # folders named <owner>__<repo>
```

## Licence

- Data (`projects.yaml`, labels, results, documentation): [CC BY 4.0](LICENSE-DATA).
- Scripts and workloads: [MIT](LICENSE).
- The pinned projects keep their own licences, recorded per project in `projects.yaml` (shop has no licence
  file).
- The `seal-1`, `seal-2` and `seal-3` archives also hold third-party files under their own licences, listed
  in the `THIRD-PARTY-NOTICES.md` of each.
