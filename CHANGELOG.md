# Changelog

## Unreleased

### Changed

- The version 4 audit sample is judged (`selection/README.md`): the application test was wrong, or the judge
  unsure, on 9 of 40. No decision changed.
- `SELECTION.md` version 5, proposed for the next held-out set. It adds 43 repositories to
  `selection/used.yaml` that Development named on issue 82. It also narrows the application test, because of the version 4
  audit: a marker word in the repository's name counts, and entry points in demo, example, notebook, test or
  template files don't. The other criteria are version 4's. Results will
  also report the groups on package versions that an earlier set installs, and the figures without them. It
  takes effect once it is merged and tagged `selection-v5`, and no search is run before that.
- **The 25 `rule-v4` projects are now `role: tuning`**, because their
  [results](https://github.com/henrymbuguak/vexproof/pull/163) were published in v1.0.0-rc.2
  (`HELD-OUT.md`, "After a release"). All 67 projects are tuning and none is held-out. Their pins and
  `selection` are unchanged.
- Their workloads and observations are in the
  [`seal-2` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-2), and
  their labels and run checks in the
  [`seal-3` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-3), not
  in this repository.
- **A tool that scans every tuning project will now scan 67, not 42.** Commit
  `b671da2013a18b929ba88eb1015633a4c3ad6952` is the last version with 42. `harness/trace.py all` and
  `scripts/label_targets.py` without a project name also take all 67, but 61 need the files of a seal
  release, so name the projects you want (`README.md`, "Status").

### Added

- `SEALED.md`, seal 4: the workloads and observations of the 25 held-out projects chosen under
  `SELECTION.md` version 5, without labels.
- `labels/osv-snapshot-2026-12-31.yaml`: the OSV snapshot for the 25 held-out projects of version 5, OSV's PyPI
  export of 31 December 2026 (27,537 records), with a permanent copy in the release `osv-pypi-2026-12-31`.
  It is fixed before their first seal. The earlier snapshots are unchanged.
- Selection run on search snapshot 2026-12-31 under `SELECTION.md` version 5: 25 held-out projects added
  (`selection: rule-v5`), 92 pinned in all. The run stopped at 25, after 1,863 of 2,704 candidates. The
  funnel, one stop during the run and known errors are in `selection/README.md`. The audit sample is drawn,
  not judged yet.
- `SEALED.md`, seal 3: the labels of the 422 alerts on the list for the vexproof `v1.0.0-rc.2` run.
- `SEALED.md`, seal 2: the workloads and observations of the 25 held-out projects chosen under
  `SELECTION.md` version 4, without labels.
- `also_installs.packages` accepts a package at a full GitHub commit, for lockfiles that take one from a
  git repository. The harness reads only PyPI pins from lockfiles, so such a package was silently missing.
- `labels/osv-snapshot-2026-12-30.yaml`: the OSV snapshot for the 25 held-out projects, OSV's PyPI export
  of 30 December 2026 (27,506 records), with a permanent copy in the release `osv-pypi-2026-12-30`. It is
  fixed before their first seal. `labels/osv-snapshot.yaml` is unchanged.
- Selection run on search snapshot 2026-12-30 under `SELECTION.md` version 4: 25 held-out projects added
  (`selection: rule-v4`), 67 pinned in all. The run stopped at 25, after 1,018 of 2,703 candidates. The
  funnel and known errors are in `selection/README.md`. The audit sample is drawn, not judged yet.
- `SELECTION.md` version 4, for a new held-out set of exactly 25 projects: cutoff 2024-06-01, up to
  1,000 search results per framework, a narrower application test, and a stated outcome if the
  candidates run out. It takes effect when it is tagged `selection-v4`; the runner refuses to start
  before that. `selection/used.yaml` lists the 181 repositories left out because they were already used or read.
- `HELD-OUT.md`: a new order for the next set. Workloads and observations are sealed first, the tool
  runs once and the hash of its output is published, Curation labels a mixed list without knowing which
  alerts are scored, and only then is the result scored. The OSV snapshot is fixed and published, with its
  SHA-256, no later than the first seal, and the run and the labels both use it.
- `projects.yaml`: `github_id` for the 17 projects that had none. `scripts/check_projects.py` now
  requires it.
- `scripts/test_select_projects.py` and `scripts/test_classify_application.py`: offline tests.
- `harness/selection_v3.py`: version 3's install image and lockfile reading, unchanged. The harness keeps
  using them for the 42 projects pinned before version 4, so their observations can still be reproduced.
- HELD-OUT.md: two rules for the next held-out set. No plugin, skill or MCP server of a tool under test may
  be available where labels are written, and Development and Curation exchange messages only through public
  issues and pull requests in this repository.
- README: between 3 and 12 December 2026, at least 10 updates with details of held-out workloads were pasted
  into vexproof's development session. One also said how a held-out project's packaging advisories had been
  labelled. On 16 and 17 December, that session's advice shaped one held-out workload's server settings; the
  executed functions and loaded modules did not change.

### Fixed

- README: it said that the labelling sessions never see the tools under test. That was not exact: it now
  says how separate they were, including that vexproof's plugin was switched on, but never called, while
  most of seal 1 was labelled. It also says that three `unknown` labels have no evidence to cite, that shop
  has no licence file, and what to run before photonix's workload. No label changes.

## 0.2.0 - 2026-12-30

The six original tuning projects are fully labelled, and the 36 held-out projects have been used and
published:

- **812 advisory labels** on six projects (v0.1.0 had 357 on three), each confirmed by a second method:
  242 reachable, 447 not-reachable and 123 unknown.
- **421 run checks** on those labels, among them every reachable one. One could not be made and two
  disagreed (see "Run checks to know about").
- **All 42 projects are now `role: tuning`**, and none is held-out.

### Coming from v0.1.0: what can break

- **A tool that scans every tuning project will now scan 42, not 6.** Commit
  `98d691fc3c8bc2bbec007f931e30c1f51b47c0fe` is the last version with only the six original ones.
- **The files of 36 of the 42 are not in this repository.** Their workloads, observations and labels are
  only in the [`seal-1` release](https://github.com/henrymbuguak/py-reachability-bench/releases/tag/seal-1).
  `harness/trace.py all` and `scripts/label_targets.py` without a project name also take all 42, so name
  the projects you want (`README.md`, "Status").
- **Nothing is held-out**, so code that selects `role: held-out` finds no project.

### Run checks to know about

Every label that needs a run check has a record of one: 256 are `poc-request` and 165 `negative-request`.
405 agree with their label, and 13 are on labels that were already `unknown`, which a run does not change.
The other three:

- djangogirls, Pillow, GHSA-332p-7hrc-92wf and GHSA-xcvg-w56q-r89m: the runs disagreed with `reachable`,
  so both labels are `unknown`.
- djangogirls, Pillow, GHSA-57h3-9rgr-c24m: no run could be made, because the installed version does not
  have the function. The label is `not-reachable` (`not-installed`).

### Changed

- **The 36 held-out projects are now `role: tuning`**, because their results were published in
  v1.0.0-rc.1 (`HELD-OUT.md`, "After a release"). All 42 projects are tuning and none is held-out. Their
  pins and `selection` are unchanged: 25 `rule-v3` and 11 `hand`, beside the six original ones.
- The sweeps and workloads of the six original projects were run again with the present harness, and
  their observations replaced.
- djangogirls' workload also adds coach and sponsor pictures in every image format, and healthchecks'
  step names no longer hold random codes.
- `projects.yaml`: `also_installs` for kitsune, djangoproject.com, flaskbb, pinry, alerta, tubesync,
  indico and photonix (what their deployments install beside the requirements files), and PostgreSQL
  ready checks over TCP for healthchecks and netbox.
- `labels/README.md`: when an advisory names no function, `code` names the library alone, and the label is
  `unknown` unless the package has no copy of it. One healthchecks label was rewritten this way; no label
  that was in v0.1.0 changed its value.
- `scripts/check_projects.py` accepts a file with no held-out project when a project's `why_tuning` says
  that its results were published. Otherwise it is still a problem.

### Added

- `SEALED.md`, with seal 1: the held-out set used by the v1.0.0-rc.1 evaluation.
- Labels for the other three tuning projects: babybuddy (140), djangogirls (161) and netbox (154).
  With shop, justdjango and healthchecks that makes 812 labels on all six: 242 reachable, 447
  not-reachable and 123 unknown.
- Run checks for 421 of those labels, among them every reachable one, with the probes that make them
  (`workloads/probes/`) and their observations.
- `run.server.request_timeout` (whole seconds, default 60) gives a project's server more time
  per request. A failed request through the server now records `elapsed_s`, `server_processes`
  and the end of the server's log (`detail`), so a slow request can be told from a hung server
  (Curation's bug 13). Steps that succeed are unchanged.
- Probes (`harness/trace.py probe NAME --probe ID`, `workloads/probes/<name>/<ID>.py`): a
  workload that sends one input or runs one regression test, after the app starts as the
  project's workload starts it (`observe.py --base`), so every recorded function is attributable
  to that input. Results go to `observations/<name>/probes/<ID>.json`.
- `labels/README.md`, "Run check": the `run_check` field, beside `second_method`, for the run
  every reachable and native-code label (and a seeded sample of the rest) needs before a
  release: `poc-request`, `negative-request` (native code labelled not-reachable) or
  `fix-test-trace`.
- `run.resolver: legacy` installs a project with pip's pre-2020 resolver
  (`--use-deprecated=legacy-resolver`, in every base image's pip), for pins the backtracking
  resolver rejects. It is part of the image's install key and recorded as `bench.resolver`.
- The sealed overrides file may give `also_installs`, so a held-out deployment's extra packages
  stay sealed with its workload.

### Fixed

- Calls into Cython-compiled modules are recorded where the interpreter reports them (functions
  and methods of the builtin kind, as in PyYAML's `_yaml`), named `module.Class.function` by the
  class that defines them. Before, no function of a compiled module ever appeared in
  `executed_functions`. Cython's own function type (`cython_function_or_method`, in lxml for
  one) gets no profiler event on the interpreters the harness runs, so observations now list
  those modules in `untraced_modules`: a function of one of them that is missing from
  `executed_functions` may still have run.
- Observations leave out the project's own distribution (an `.egg-info` in the checkout, a
  develop install, or a pip install of the checkout) from `packages` and `module_distributions`.
  It is the application, not a package it installs, and whether it was found depended on
  `sys.path`, so a sweep and a workload could list different packages and `label_targets.py`
  refused the project. The six tuning observations are unchanged.
- Coverage and the import sweep count only the `.py` files in the project's folder when the run
  starts (`bench_production.freeze`). Files the app writes into its own folder while it runs
  were counted as its code, which inflated the totals for apps that keep data there.
- A service container that fails to start stops the run with Docker's own error message, not
  only its exit status, and the services already started and the project's network are removed,
  as they are when a service never becomes ready, so nothing is left to collide with the next run.
- OS packages (`also_installs.os`) whose `-dev` package needs its runtime library at the
  snapshot's exact version, older than the security-updated one in today's base image, failed to
  install. The install now retries once with the snapshot pinned above the image, which takes
  only those libraries back to the cutoff, and records each changed version (`bench.os_changed`).
  apt's unmet-dependency lines are printed when the plain install fails. Packages that install
  plainly are unchanged.
- The import sweep records a failed `django.setup()` as its first step (`django.setup`, with the
  error) and still imports every module, instead of failing with no observation. Settings that
  need what only the project's own `manage.py` or `wsgi.py` sets up, or that make a request
  while loading, failed this way. A start-up that does not finish in 300 s is stopped and
  recorded the same way. Sweeps whose start-up works are unchanged.

## 0.1.0 - 2026-12-09

The first release. It holds:

- **42 pinned projects**: 6 tuning and 36 held-out. Of the held-out, 25 were chosen by
  `SELECTION.md` version 3 and 11 were picked by hand, which are reported as a separate tier.
- **The tracing harness**, with an import sweep and a production-shaped workload, each with its
  observations, for all 6 tuning projects. Projects whose deployment documents a server
  (gunicorn, uWSGI) also take real requests on it.
- **357 advisory labels** for three tuning projects (shop, justdjango and healthchecks), each
  confirmed by a second method: 78 reachable, 219 not-reachable and 60 unknown.
- **The OSV snapshot** of 2 December 2026, pinned by SHA-256, with a permanent copy.
- **The held-out protocol** (`HELD-OUT.md`). The held-out workloads and labels stay sealed until
  the first release evaluation.


### Added

- `labels/healthchecks.yaml`: labels for all 93 advisory targets of the tuning project
  healthchecks (Django 3.2, cryptography, sqlparse, requests, urllib3, certifi, idna, future,
  uWSGI, and the base image's pip, setuptools and wheel), each with a second method (an
  independent second reader). 26 reachable, 45 not-reachable, 22 unknown; nine labels are
  unknown because the two methods disagree.
- `projects.yaml` and `workloads/healthchecks.py`: healthchecks runs on PostgreSQL, as its
  Docker deployment does (`docker/.env` sets `DB=postgres`; docker-compose starts `postgres:12`),
  with a `postgres:12.7` service; the workload used to override the database to SQLite. The
  workload observation is rerun.
- `projects.yaml`, healthchecks: uWSGI in `also_installs` (its Dockerfile installs it with its
  own `pip install`, unpinned) and `run.server` from `docker/uwsgi.ini`, stopped with `q` on a
  master FIFO. The workload ends with `bench_server.serve()`, and both observations are rerun on
  the new image.
- `labels/justdjango.yaml`: labels for all 154 advisory targets of the tuning project
  justdjango (Django 2.2, Pillow 6.2.2, sqlparse, requests, urllib3, certifi, idna, oauthlib,
  django-allauth, django-debug-toolbar, and the base image's pip, setuptools and wheel), each with
  a second method (an independent second reader). 36 reachable, 96 not-reachable, 22 unknown;
  six labels are unknown because the two methods disagree.
- `labels/README.md`, "Data a package ships": an advisory about data, such as a CA certificate in
  certifi's bundle, names the file and entry in `code` (`certifi/cacert.pem:<name>`) and is
  `reachable` only when a production path verifies TLS against that file.
- `labels/README.md`, "Documented settings": when a project ships production settings that no
  documented command uses, the run uses the documented settings, and every label that depends on
  a difference between the two carries a `config:` note for each setting it depends on.
- `workloads/justdjango.py`: the Stripe payment (through requests and urllib3, failing at
  connect with the network off), the debug toolbar's SQL select view, a refund with an IP-literal
  e-mail domain, and an uploaded media file served by the DEBUG urlconf. Observation rerun.
- `labels/shop.yaml`: labels for all 110 advisory targets of the tuning project shop (Django
  2.0, Pillow 4.3.0, and the base image's pip, setuptools and wheel), each with a second method
  (an independent second reader). 16 reachable, 78 not-reachable, 16 unknown; two labels are
  unknown because the two methods disagree.
- `labels/README.md`, "Operating-system libraries": an advisory about a native library the
  package's wheels bundle is `not-installed` when the installed package bundles no copy and links
  the OS library instead; `note` names it as `system-library: <package> <version> (Debian)`.
- `labels/README.md`: base-image packages (pip, setuptools, wheel when unpinned) get scope `none`
  for packaging advisories, noted `base-image`, and the build-step rule says installing packages
  is not a build step; a `none` label is `unknown` with evidence `none`. `not-installed` covers
  code introduced after the installed version, cited, once no equivalent is found under another
  name. Configuration-dependent labels say `config: <setting>=<value>` in `note`.
- `labels/README.md`, "Native code": a bug in compiled code is named `path.c:function` (or
  `<library>:function` for a bundled library), its Python entry points go in `note`, and its
  evidence is `code-path` or `poc-request`, never `observed`, since the trace sees Python only.
  A native-code `poc-request` or `fix-test-trace` runs alone in its own observation.
- Workloads may define `startup()`, the app's documented start-up, run before `setup()`; its
  calls are recorded in `startup_functions`. `setup()` is left with test data, whose calls stay
  in `setup_functions` and are never cited by a label, so the two no longer depend on the
  labeller's judgement. The import sweep and the six tuning workloads are split this way, and
  their observations rerun.
- `harness/observe.py`: `setup_functions`, every function called during a workload's `setup()`.
  The profile used to start only with `run()`, so the app's start-up (settings,
  `django.setup()`, `AppConfig.ready()`, the WSGI import, `migrate`) and the import-time calls
  of the modules it loads were never recorded. `executed_functions` is unchanged.
  `harness/test_observe.py` tests both phases on a synthetic project. Files that no longer
  exist when names are resolved (a workload's scratch folder) are skipped, as Python 3.5's strict
  `Path.resolve()` raised on them. The six tuning projects' observations are rerun: identical
  modules, functions, coverage, processes and packages, with `setup_functions` added.
- `labels/README.md`: build and release steps the documented deployment runs are production
  paths (noted `build-time`); a function that ran is `reachable` even if the fix's branch did
  not run (noted); start-up calls are cited from `startup_functions` (they were cited from
  `setup_functions` until workloads gained `startup()`).
- `scripts/label_targets.py`: the advisories each project needs a label for (labels/README.md),
  from the pinned OSV snapshot (checked by SHA-256; `archive` when OSV's export has changed) and
  the packages in the project's observations. Writes a skeleton label file per project and never
  overwrites one. `scripts/test_label_targets.py` tests the alias grouping, ids and matching.
- `also_installs.os` in `projects.yaml`: Debian packages a deployment installs with the OS
  package manager, installed in the install step from snapshot.debian.org at the commit's cutoff
  for the image's Debian release. The snapshot, release, suites and installed versions are in the
  image labels and each observation's `bench`; the list is part of the install key.
- `projects.yaml`: 42 pinned projects, 6 tuning and 36 held-out (25 chosen by `SELECTION.md`
  version 3, 11 picked by hand), plus the candidates left out, with reasons. The first 17 were
  picked by hand, 4 of them tuning; djangogirls and netbox moved to tuning later (see Changed).
- `scripts/check_projects.py`: schema and pin checks, optionally against local clones.
- `SELECTION.md`: the rule for choosing new held-out projects. Version 1 was approved and frozen
  on 30 November 2026 (tag `selection-v1`). Version 2, the same day and before any search, writes
  in the selection runner's mechanical readings (tag `selection-v2`). Version 3 installs
  dependencies on `linux/amd64` in the Debian image stable at the cutoff (tag `selection-v3`).
- `scripts/classify_application.py`: the mechanical application test (criterion 2 of
  `SELECTION.md`). On known cases it includes 17 of 17 applications and excludes 5 of 5
  non-applications and 19 of 20 web libraries.
- `HELD-OUT.md`: roles, sealing and hash commitments for held-out material.
- `scripts/select_projects.py`: runs `SELECTION.md` version 3 end to end, resumable, with
  dependency installs in the official `python:<minor>` Docker images.
- `harness/`: the tracing harness. `trace.py` installs a project's pins in Docker (the same
  images as selection version 3) and runs `observe.py` there with the network off, for an import
  sweep of every production module or a scripted workload. Observations record loaded modules,
  executed functions, and module and line coverage.
- `workloads/`: all six tuning projects. shop and justdjango moved from vexproof's
  `eval/dynamic`; healthchecks, babybuddy, djangogirls and netbox are new.
- `observations/`: a sweep and a workload run for each tuning project.
- harness: every Python process in the container records what it loaded
  (`harness/site/sitecustomize.py`), and `run.server` runs a project's documented production
  server for real requests (`workloads/bench_server.py`): gunicorn for babybuddy and netbox.
  Observations add `processes` and `module_distributions` (which distribution installed each
  loaded module).
- `harness/trace.py`: `run.services` (database and cache containers on an internal network),
  `PYTHONHASHSEED=0` for deterministic runs, image tags that change with `run.files`.
- `projects.yaml`: an optional `run` field (`python`, `env`, `files`) for what the harness
  needs to start a project; babybuddy's settings module is filled in.
- `scripts/audit_sample.py` and `selection/audit-2026-11-30.yaml`: the criterion-2 audit sample,
  judged by Curation. The application test disagreed on 5 of 40 (exact 95% interval 4.2% to
  26.8%), about 5.7% weighted by stratum size, all of them inclusions; no decision changed.
- `labels/README.md`: the format for advisory labels, one file per project: each advisory and
  installed package version labelled reachable, not-reachable or unknown, with its evidence and
  the second method that confirmed it.
- `harness/trace.py`: `all NAME` runs both the sweep and the workload for one project. A
  `projects.yaml` in the `--workloads` folder replaces `settings` and `run` for its projects, so
  held-out start-up config stays in the sealed repository; observations record the settings
  used and that file's hash. An image is reused only if it was installed from the same
  `requirements` (an image label); before, a changed `requirements` field kept the old install.
  `harness/test_trace.py` tests all three.
- harness: the shared workload helpers (`bench_server.py`, `bench_images.py`) can be imported
  by a workload kept outside `workloads/`; they are mounted read-only in every run and left out
  of observations.
- `run.server.stop`: the command that stops a server gracefully, for servers whose graceful
  stop isn't SIGTERM. `bench_server.py` reports and kills any server process left running after
  the server exits, since those processes never record what they loaded.
- `also_installs` in `projects.yaml`: packages a project's documented deployment installs
  outside its requirements files (a server from the OS package manager, a separate `pip install`
  in its Dockerfile). The harness installs them in the same pip run and records them in the
  image label, so a change reinstalls.

### Fixed

- `workloads/healthchecks.py`: the admin pages failed with `NoReverseMatch` in some runs and not
  others. Offline `compress`, run in the workload's own process, edits the cached templates it
  walks (a shallow copy of an `{% if %}` node, then an assignment into its shared conditions
  list), and which ones depends on the walk order. The Dockerfile runs it in a build step, so the
  server starts with a fresh cache; the workload now empties the template cache after it.
- `harness/test_pypi_asof.py` runs with `uv run`, like the other harness tests: it had no
  script header and no main, so `uv run` gave `ModuleNotFoundError: pytest` and ran no test.
- `harness/site/sitecustomize.py`: a process that ends with `os._exit` records what it loaded.
  multiprocessing's forked children and Celery's prefork pool workers (billiard) end that way,
  so they recorded nothing, and the tasks run there. Test: `harness/test_sitecustomize.py`.
- `harness/trace.py`: image labels are read as JSON. Docker's template `index` gives "" for a
  label an image does not have, so images built before `os_from_image` were not reinstalled and
  their observations said no OS package came with the image.
- `harness/import_sweep.py`: an import that does not finish in 300 s is stopped and recorded as
  an error, and the processes it started are killed. A script that runs its server at module
  level made the sweep hang. Test: `harness/test_import_sweep.py`.
- `harness/trace.py`: `bench.os_from_image` names the `also_installs.os` packages the base image
  already had, which keep the image's version rather than the snapshot's; a listed name that is
  not installed under that name (a virtual package) stops the install, as its version would go
  unrecorded. An image from before this is reinstalled.
- `harness/site/sitecustomize.py`: uWSGI workers in async mode (gevent) record what they loaded,
  through `uwsgi.atexit`; Python's `atexit` never runs there, so they recorded nothing. Test:
  `harness/test_sitecustomize.py`.
- `workloads/bench_server.py`: redirects are no longer followed. Each 3xx is a step with its
  `location`; a Location on the app's own host is requested next, by its path. Before, urllib
  followed them, and an absolute redirect to the Host the requests named failed to connect.
- `harness/pypi_asof.py`: an upstream failure (network, timeout, a PyPI error other than 404) is
  retried and logged to the install log as `pypi_asof: upstream error`, and trace.py retries the
  install on it. Before, it was silent and pip reported the project as having no versions.
- `harness/trace.py`: `bench.overrides_sha256` is the SHA-256 of the project's own override
  entry (canonical JSON, sorted keys), not of the whole overrides file. Before, adding any
  project to the file changed the hash every earlier observation had recorded.
- `harness/trace.py`: `run.services` containers run on the app's platform (`linux/amd64`), as the
  app does. Before, Docker picked the host's, and an image published only for amd64 failed to
  start on an arm64 host.

### Changed

- greaterwms is held-out again: excluding it (#27) broke `SELECTION.md` ("After inclusion"),
  which keeps a project the harness can't run and reports it as having no run-time check, so
  the set isn't biased toward projects that are easy to run. Its incomplete source at the chosen
  commit is noted on its entry.
- `labels/README.md`: one label per alias group (records joined through their aliases,
  transitively, for the same package), under the GHSA id, else the PYSEC id, else the record's
  own; the other ids in `aliases`; disagreements within a group noted.
- `labels/osv-snapshot.yaml`: the OSV snapshot, OSV's PyPI export of 2 December 2026 (27,143
  records, by SHA-256). Labels and tool runs read advisories from it, so results can be rerun to
  the same alerts. `archive` points to the permanent copy, the zip attached to release
  `osv-pypi-2026-12-02`.
- `workloads/babybuddy.py` runs on a fixed clock (`timezone.now` from noon UTC on the pinned
  commit's day, one second per call). Its line coverage had changed with the time of day of the
  run; two runs now give the same observation. Published `observations/babybuddy/workload.json`
  regenerated: loaded modules, executed functions and step statuses are unchanged, production
  lines executed go from 2238 to 2219.
- linkding's `requirements` adds `requirements.prod.txt`, which its Dockerfile installs for
  production (`prod-deps` stage, copied into the final image) and which pins uWSGI, the server
  `uwsgi.ini` and `bootstrap.sh` start. Selection's rule reads only the final stage, which runs
  no `pip install`, so it fell back to `requirements.txt`. The selection log is unchanged.
- djangogirls and netbox move to tuning: rules were written because they were blocked (both
  dropped before publication). 11 projects remain held out.
- Each project records `selection` (`hand` or `rule-v<version>`); hand-picked projects are a separate
  tier and never make the headline held-out figure.
- Selection run on search snapshot 2026-11-30 under `SELECTION.md` version 3: 25 held-out
  projects added (`selection: rule-v3`), 42 pinned in all. The funnel, the corrections and the
  known errors are in `selection/README.md`.
- `select_projects.py`: installs from a writable copy, retries clones, reads the Python version
  only from a tag that starts with it, and appends correction entries (`--redo`).
