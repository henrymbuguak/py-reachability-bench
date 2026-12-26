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
| `scripts/audit_sample.py` | Draws the criterion-2 audit sample from `selection/log.yaml` |
| `labels/README.md` | The format for advisory labels: per project, reachable, not-reachable or unknown, with evidence and a second method |
| `labels/<project>.yaml` | The labels for a tuning project; all six have them |
| `labels/osv-snapshot.yaml` | The pinned OSV snapshot the labels and tool runs read advisories from |
| `scripts/label_targets.py` | Lists the advisories a project needs a label for, and writes a skeleton label file |
| `scripts/check_projects.py` | Checks `projects.yaml`, and with `--clones` checks each pin against local clones |
| `harness/` | The tracing harness: runs each project in Docker and records what loads and executes (`harness/README.md`) |
| `workloads/` | Scripted production-shaped sessions for the six tuning projects, and the probes behind their run checks (`workloads/probes/`); held-out workloads are kept apart |
| `observations/` | The harness's output for the tuning projects |

## Status (26 December 2026)

- **Tuning projects: complete.** 812 labels on six projects: 242 reachable, 447 not-reachable and 123
  unknown. Each is confirmed by a second method. 421 are also checked by a run (a request, or the
  fix's own test), among them every reachable label. The latest release, `v0.1.0`, has the first 357;
  the rest are on `main`.
- **Held-out projects: in progress.** Their workloads and labels are kept private, will be sealed before
  the first release evaluation, and are published with its results.

Workloads and labels are written by separate AI agent sessions that never see the tools under test or
their output (`HELD-OUT.md`). Every label cites its evidence, so anyone can check it.

## Tuning and held-out

A tool's rules and prompts may be tuned on `tuning` projects only. Held-out workloads and labels
are written by people who never see the tools, kept sealed until a release, and published with
its results, which are published unchanged, failures included. See `HELD-OUT.md`.

## Checking

```sh
uv run scripts/check_projects.py
uv run scripts/check_projects.py --clones path/to/clones   # folders named <owner>__<repo>
```

## Licence

- Data (`projects.yaml`, labels, results, documentation): [CC BY 4.0](LICENSE-DATA).
- Scripts and workloads: [MIT](LICENSE).
- The pinned projects keep their own licences, recorded per project in `projects.yaml`.
