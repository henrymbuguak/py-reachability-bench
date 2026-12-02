# Tracing harness

Ground truth for the benchmark comes from watching each project run: which modules load, which
functions execute, and how much of the project's own code the run reached. A tool's clear is
contradicted when a module it cleared shows up as loaded here.

The harness needs only Docker, git and [uv](https://docs.astral.sh/uv/). It does not use any
tool under test, so the people who write held-out workloads never need to see one
(`HELD-OUT.md`).

```sh
uv run harness/trace.py sweep healthchecks     # import every production module
uv run harness/trace.py workload shop          # run workloads/shop.py
uv run harness/trace.py all                    # both, for every tuning project
```

Results go to `observations/<name>/<sweep|workload>.json`.

## Two runs per project

| Run | What it does | What it is for |
| --- | --- | --- |
| `sweep` | Starts the app (`django.setup()` for Django), then imports every production module of the project | Module loading. Loading depends far less on what users do than execution does, so this is the strongest cheap check that a module-level clear is right |
| `workload` | `workloads/<name>.py`: what users and admins do, through the framework's test client | Executed functions, for reachable paths and function picks, and the loaded modules of a production-shaped run |

Only these two production-shaped runs may contradict a clear. A project's own test suite imports
modules production never loads, so it is never used for that.

Production modules are every `.py` file outside test, docs and build folders
(`bench_production.py`). A function that ran is reachable. A function that did not run is
unknown, not unreachable.

## Where the code runs

Never on the host. For each project:

1. **Install, network on.** `git archive` of the pinned commit (nothing from a working copy) is
   copied into `python:<minor>-<debian>` on `linux/amd64`, the image selection version 3 uses,
   and the requirements in `projects.yaml` are installed. The result is kept as the image
   `prb/<name>:<commit12>-py<minor>`; `--rebuild` replaces it.
2. **Observe, network off.** `observe.py` runs in that image with `--network none`, all
   capabilities dropped, no privilege escalation, 4 GB of memory and 512 processes. The harness
   folder and the workloads are mounted read-only, and only the output folder is writable.

The Python minor is `run.python` in `projects.yaml` if set, otherwise the version the project
states. `run.env` and `run.files` hold what an app needs to start (placeholder keys, a config
file); they are test values, never secrets. `run.root` names the folder that holds `manage.py`
when it is not the repository root.

Packages are installed from PyPI **as it stood at the end of the commit's day**
(`pypi_asof.py`, a small index that runs beside pip in the install container and hides later
uploads). Requirements files often pin only direct dependencies; without the cutoff, their
sub-dependencies and pip's build tools would resolve to today's releases, which is neither what
the project ran nor the same from one month to the next.

## Observation files

| Field | Meaning |
| --- | --- |
| `loaded_modules` | Every module in `sys.modules` at the end, setup included, minus the harness's own |
| `executed_functions` | Every function called during `run()`, as `module.Class.function` |
| `steps` | Each workload step and its result (status code, or the import error) |
| `coverage` | Production modules loaded, and production lines executed during `run()`, out of all of them; per loaded file, `[executed, executable]` |
| `packages`, `python` | What was actually installed and run |
| `bench` | Project, commit, run kind, harness version, platform, image and image ID, and the workload's SHA-256 |

Line coverage counts lines executed during `run()` only, so for a sweep it leaves out modules
that `django.setup()` loaded before the sweep began. Module coverage counts everything loaded.

## Writing a workload

A workload is a Python file with two functions, both called with keywords:

```python
def setup(project, settings, scratch):   # database, users, fixtures; not observed
    ...
    return state

def run(project, settings, scratch, state):   # what users do; every call is recorded
    return [{"step": "home", "status": 200}, ...]
```

It runs on the project's own interpreter (3.5 and later), with no network: use the framework's
test client, a SQLite database in `scratch`, and local fakes for mail and payment. Exercise
every feature a user or an admin can reach, especially uploads, parsers, templates and auth,
since that is where vulnerable library code lives. `workloads/bench_images.py` makes test images in every
format Pillow reads.

Held-out workloads are written by Curation and kept in the sealed repository; pass its folders
with `--workloads` and `--out`.
