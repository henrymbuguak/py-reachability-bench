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
uv run harness/trace.py all shop               # both, for one project
uv run harness/trace.py all                    # both, for every tuning project (61 need the files of a seal release)
uv run harness/trace.py probe shop --probe ID  # run workloads/probes/shop/ID.py alone
uv run harness/test_trace.py                   # tests of the config and command line (no Docker)
```

Results go to `observations/<name>/<sweep|workload>.json`, and a probe's to
`observations/<name>/probes/<ID>.json`.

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
   copied into `python:<minor>-<debian>` on `linux/amd64`, the image the project's selection version uses
   (version 3 for those picked before it),
   and the requirements in `projects.yaml` are installed. The result is kept as the image
   `prb/<name>:<commit12>-py<minor>`, labelled with the requirements files it was installed from,
   and is reinstalled when they change; `--rebuild` replaces it.
2. **Observe, network off.** `observe.py` runs in that image with `--network none`, all
   capabilities dropped, no privilege escalation, 4 GB of memory and 512 processes. The harness
   folder and the workloads are mounted read-only, and only the output folder is writable.

The Python minor is `run.python` in `projects.yaml` if set, otherwise the version the project
states. `run.python` may name a patch version (`3.12.2`) where the app needs that one, as when the
minor's present image can't import a pinned package: the image of that version is then used. `run.env` and `run.files` hold what an app needs to start (placeholder keys, a config
file); they are test values, never secrets. `run.root` names the folder that holds `manage.py`
when it is not the repository root.

`also_installs` lists what the documented deployment installs beside those files, such as a
server from the OS package manager or a tool its Dockerfile installs with its own `pip install`.
Those packages go into the same pip run; the image label records them with the requirements
files, so changing either reinstalls.

A package that a lockfile takes from a git repository instead of PyPI is not among the pins read from
that lockfile, so it is not installed by itself. List it here at the commit the lockfile resolved, as
`name@https://github.com/<owner>/<repository>/archive/<full commit>.zip`; no other address is accepted.

`also_installs.os` lists the Debian packages the deployment installs with the OS package manager
(the binaries its code runs: OCR, image and PDF tools, a database client), named explicitly in
`projects.yaml` with their `source`; the harness does not read Dockerfiles. A Dockerfile on
another distribution (Alpine's apk) is mapped to the Debian names, and `source` says so. **Why:**
a missing binary makes a code path fail early, so modules production would load never load, and
a wrong clear could go uncontradicted. They are installed in the install step only (network on),
before pip, from [snapshot.debian.org](https://snapshot.debian.org) as it stood at the commit's
cutoff, for the image's own Debian release (its main, updates and security suites, each kept only
if its index verifies with the image's keys at that date). If the release's main archive cannot
be verified at the snapshot (a release that was not yet stable at the cutoff), the install fails
and says so rather than use another date. The image labels and each observation's `bench` record
the snapshot URL, the release, the suites used and the installed versions (`os_snapshot`,
`os_release`, `os_suites`, `os_packages`); the list is part of the install key, so changing it
reinstalls. A listed package the base image already has keeps the image's version, as apt does
not reinstall it, and the image may be newer than the cutoff: `os_from_image` names those, so
only the others are taken as the snapshot's. Each listed name must be installed under that name;
a virtual package (one another package provides) stops the install, as its version would go
unrecorded, and the providing package is listed instead.

The base image is today's build of its tag, so its runtime libraries can carry security updates
released after the cutoff. A snapshot `-dev` package depends on its runtime library at exactly
its own version, and apt will not downgrade an installed package by itself, so the install fails
with unmet dependencies. When the plain install fails, apt's reasons are printed and it is
retried once with the snapshot pinned above the image (`Pin-Priority: 1001`,
`--allow-downgrades`), which takes only the libraries those packages need back to the cutoff.
`os_changed` records every installed package whose version the OS install changed, with the
image's version and the one installed. Projects whose packages install plainly are unchanged.

Packages are installed from PyPI **as it stood at the end of the commit's day**
(`pypi_asof.py`, a small index that runs beside pip in the install container and hides later
uploads). Requirements files often pin only direct dependencies; without the cutoff, their
sub-dependencies and pip's build tools would resolve to today's releases, which is neither what
the project ran nor the same from one month to the next.
When PyPI cannot be reached or answers with an error (other than 404, no such project), the
index retries, logs `pypi_asof: upstream error <project> ...` to the install log, and answers
pip with a 502; trace.py retries the install on that line. Without it, pip reports the page it
could not get as "from versions: none", which reads like a project with no release yet.

**Every process counts.** `harness/site/sitecustomize.py` is on every interpreter's
`PYTHONPATH` in the container, so each Python process (a server's master and workers, a job
worker, a management command started as a subprocess) writes what it loaded when it exits, and
the observation includes it (`processes` lists them). Helper processes of the harness itself
set `PRB_NO_RECORD`. uWSGI in async mode (`--loop gevent`, for one) never runs Python's `atexit` in its
workers, so the recorder also sets `uwsgi.atexit`, which uWSGI calls as each worker stops;
without it those workers record nothing and a gevent-served app looks as if no request had
loaded anything beyond the test client. The master does not record in that mode; the workers
fork from it after the app loads, so what it loaded is in theirs. A process that ends with `os._exit` (the
children of a multiprocessing pool, and Celery's prefork pool workers, which billiard ends that
way from inside the worker) also skips `atexit`; the recorder wraps `os._exit` so it records
first.

**The production server runs too.** The test client never loads the server a project deploys
with, yet that server's code handles every production request: a server bug cleared as
unreachable is a false clear the test client cannot see. So a project with a documented server
in its pins gets `run.server` (command, port, and where it is documented), and its workload calls
`workloads/bench_server.py` near the end: the server starts with the workload's settings and
data, takes real HTTP requests on loopback, and stops gracefully. This found a real false clear
on its first run: a gunicorn request-smuggling advisory cleared for babybuddy, which its
Procfile serves with gunicorn.

Stopping matters as much as starting: a worker records what it loaded only when it exits
normally. The server gets SIGTERM, which is gunicorn's graceful stop. A server that stops
gracefully some other way names a command in `run.server.stop` (uWSGI 2.0, for example, reloads
on SIGTERM and abandons its workers on SIGINT; its graceful stop is `q` on a `--master-fifo`).
If any of the server's processes is still running after it exits, the workload gets a
`server stop` error step saying how many were left, and they are killed: what they loaded is
missing from the observation. `harness/test_bench_server.py` tests this.

Each request has `run.server.request_timeout` seconds to answer, 60 if not given. A request that
times out or fails another way is a step whose status says why, with `elapsed_s`,
`server_processes` (the server's processes alive at that moment) and the end of the server's
log as `detail`. A longer timeout and those fields tell a slow request from a hung server.

Redirects are recorded, not followed: each 3xx is a step with its `location`. If the Location
is on the app's own host (a relative one, the Host the requests name, or loopback on the
server's port), its path is requested as the next step; a Location elsewhere, or a path
already requested in the chain, ends it. Following them blindly made an app that redirects to
its own absolute URL (`http://testserver/...`) fail to connect, so such pages were left out.

**Services.** A workload that needs a real database or cache (netbox: PostgreSQL and Redis)
lists them under `run.services`. They start on an internal Docker network with no route out,
are reached by name, and are removed after the run. Sweeps never use them. Versions are those
current at the commit.

**Determinism.** Observations run with `PYTHONHASHSEED=0`, so set and dict order, and with it
which code paths run, is the same on every run. Three runs of the healthchecks workload gave
identical functions, modules and line counts.

## Observation files

| Field | Meaning |
| --- | --- |
| `loaded_modules` | Every module in `sys.modules` at the end, setup included, minus the harness's own |
| `executed_functions` | Every function called during `run()`, as `module.Class.function` |
| `startup_functions` | Every function called during the workload's `startup()`, named the same way: the app's documented start-up (settings, `django.setup()`, `AppConfig.ready()`, `migrate`, `collectstatic`, the WSGI import) and the import-time calls of the modules it loads. Empty if the workload has no `startup()` |
| `setup_functions` | Every function called during `setup()`: test data, made through the ORM or the project's fixtures. Never a production path, so kept apart from both |
| `processes` | The other Python processes the run started, with their arguments and module counts. Per-worker counts vary between runs with which worker the kernel hands each request to; `loaded_modules`, their union, does not |
| `module_distributions` | For each installed distribution, the loaded modules whose files it installed (RECORD or `installed-files.txt`) |
| `steps` | Each workload step and its result (status code, or the import error) |
| `coverage` | Production modules loaded, and production lines executed during `run()`, out of all of them; per loaded file, `[executed, executable]` |
| `packages`, `python` | What was actually installed and run |
| `bench` | Project, commit, run kind, harness version, platform, image and image ID, and the workload's SHA-256 |

Line coverage counts lines executed during `run()` only, so for a sweep it leaves out modules
that `django.setup()` loaded before the sweep began. Module coverage counts everything loaded.
The production files are those in the project's folder when the run starts: a `.py` file the
app writes into its own folder while it runs (data, caches) is neither counted nor swept.

`run.resolver: legacy` installs with pip's pre-2020 resolver, for pins that installed when the
commit was made but that the backtracking resolver rejects. It is part of what an image is
installed from, and observations record it (`bench.resolver`).

If the sweep's `django.setup()` fails, the error is its first step (`django.setup`) and every
module is still imported. The imports that need the app registry then record their own errors,
so such a sweep loads less than production would: read its loaded modules as a lower bound.

An import in the sweep that does not finish in 300 s is stopped, recorded as an error step, and
any process it started is killed. A script that runs its server at module level (`app.run()`
with no `__main__` guard) serves forever when imported; before, the sweep never ended.

## Writing a workload

A workload is a Python file with these functions, all called with keywords, in this order:

```python
def startup(project, settings, scratch):  # optional: the documented start-up; startup_functions
    ...                                    # settings, django.setup(), migrate, the WSGI import

def setup(project, settings, scratch):   # test data: users, fixtures; setup_functions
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

Conventions the tuning workloads follow, so a run looks like production:

- **Deploy as documented.** Use the settings, start-up commands and daemons the project's own
  Dockerfile, Procfile, compose file or install docs use (`migrate`, `createcachetable`,
  `collectstatic`/`compress`, background workers), with DEBUG off where production has it off.
  Import the WSGI module the server would load. All of this goes in `startup()`, and only this:
  what `startup()` calls is cited as production start-up (`labels/README.md`), while test data
  goes in `setup()`. A step that is both (a fixture the deployment's docs load) goes in `setup()`.
- **Setup imports only what production would.** observe.py counts modules setup loads, so make
  fixtures through the ORM or the project's own fixtures, not with test-only libraries.
- **Fakes only at the edge.** Mail goes to the project's real backend or Django's outbox; calls
  to third parties fail offline, as in an outage, and the step records the error. Use a
  library's own documented test switch only when nothing else lets a core flow complete (the
  djangogirls application form's reCAPTCHA), and say so in the workload's docstring.
- **Record, don't stop.** Each step records its status, or the exception with its innermost
  frames; an app's own bugs are data.
- **Run the real server** when the project documents one that its pins install
  (`run.server`, then `bench_server.serve()` at the end of the workload).
- **Broad and systematic** where an app is large: netbox's workload also visits every
  argument-free route of the project's apps, every object's pages and every API endpoint.

Held-out workloads are written by Curation and kept in the sealed repository; pass its folders
with `--workloads` and `--out`. What a held-out workload needs to install and start stays sealed
with it: a `projects.yaml` in the `--workloads` folder gives `settings`, `run` and
`also_installs` for its projects, and each field it gives replaces the public one whole:

```yaml
projects:
  - name: <project>
    settings: <module>        # optional
    run: {server: ..., env: ...}   # optional; the same fields as in the public projects.yaml
    also_installs: {packages: [...], os: [...], source: ...}   # optional, as there too
```

Nothing else may be set there, and the result is checked as the public file is. Observations
record the settings module used and the SHA-256 of the project's own entry in that file, as
canonical JSON with sorted keys (`bench.settings`, `bench.overrides_sha256`; `entry_sha256` in
trace.py). Entries for other projects, and the file's layout and comments, do not change it.

The shared helpers in this repository's `workloads/`
(`bench_server.py`, `bench_images.py`) are importable from a workload in any folder: every run
mounts that folder read-only after the workload's own, and its modules, like the workload's, are
left out of observations.

## Probes

A probe is a workload that does one thing: sends one input, or runs one regression test. It is
how a label's run check is made (`labels/README.md`, "Run check"). It lives at
`workloads/probes/<name>/<ID>.py` (in the sealed repository for held-out projects), where the ID
is lower case and names the advisory and method, such as `ghsa-xxxx-xxxx-xxxx-poc`.

```python
"""What this sends and why. For fix-test-trace: the test's repository, commit and name."""

def run(project, settings, scratch, state):    # the one input; every call is recorded
    from django.test import Client
    response = Client().post("/upload/", {"file": ...})
    return [{"step": "upload pcx", "status": response.status_code}]
```

`trace.py probe` passes the project's workload as the probe's base: the app starts with the
workload's `startup()` and `setup()`, and `state` is what that `setup()` returned, unless the
probe defines either function itself. The run has the workload's services and server. The
workload's own `run()` never runs, so `executed_functions` holds only what the probe's input
reached. The observation records the probe's ID, its SHA-256 and the base workload's
(`bench.probe`, `bench.workload_sha256`, `bench.base_sha256`).

Files a probe needs (an input image, a test's data) go beside it in
`workloads/probes/<name>/`, and are read from there; the run has no network.
