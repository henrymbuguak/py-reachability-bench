# py-reachability-bench

A benchmark for tools that decide whether a vulnerable dependency's code is actually reached by
a Python web application. It holds pinned open-source projects and, as it grows, hand-checked
advisory labels and the workloads used to observe each project running.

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
| `labels/<project>.yaml` | The labels for a tuning project: shop, justdjango and healthchecks so far |
| `labels/osv-snapshot.yaml` | The pinned OSV snapshot the labels and tool runs read advisories from |
| `scripts/label_targets.py` | Lists the advisories a project needs a label for, and writes a skeleton label file |
| `scripts/check_projects.py` | Checks `projects.yaml`, and with `--clones` checks each pin against local clones |
| `harness/` | The tracing harness: runs each project in Docker and records what loads and executes (`harness/README.md`) |
| `workloads/` | Scripted production-shaped sessions for the six tuning projects; held-out workloads are sealed |
| `observations/` | The harness's output for the tuning projects |

Still to come: labels for the other three tuning projects, second methods that run something
(a request, or the fix's own test) for every reachable and native-code label, and the sealed
held-out set, published with the first release evaluation.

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
