# Advisory labels

**Format only.** A label says whether a pinned project reaches the vulnerable code of one
advisory against a package it installs, how that was shown, and the second, independent
method that confirmed it. This file defines the format. It contains no labels.

Labels for the six original tuning projects are kept here, in `labels/<project>.yaml`; those for the
36 projects that were held out until v1.0.0-rc.1 are in the `seal-1` release, and those for the 25 that
were held out until v1.0.0-rc.2 (23 of them have labels) in the `seal-3` release. Labels for held-out
projects are written by Curation and kept in the sealed repository, at the same path and in the
same format, until the release that uses them (`HELD-OUT.md`). No label is ever made from, or
checked against, a tool's output.

## Which advisories are labelled

For each project, every advisory in the OSV snapshot whose affected versions include a version
in the `packages` field of that project's observations (what was actually installed, not what a
requirements file says). Withdrawn records are left out. One label per (advisory, package),
where an advisory is an alias group:

- **Alias group.** OSV's PyPI export holds the same advisory more than once (a GHSA record and a
  PYSEC record naming each other in `aliases`). Records joined through their `id` and
  `aliases`, transitively, that affect the same package form one group, and get one label.
- **Its id.** `advisory` is the group's GHSA id if it has one, else its PYSEC id, else the
  record's own id (the lowest, if several qualify). `aliases` lists every other id of the
  group's records and their aliases (CVE ids included), sorted.
- **Disagreement.** If the group's records disagree on whether the installed version is
  affected, the group is still labelled, and `note` says which ids matched.

The snapshot is one fixed download of OSV's PyPI export, recorded in `labels/osv-snapshot.yaml`
(`date`, `url`, `sha256` of the zip, `advisories`: the count of records, and `archive`: a
permanent copy of the same zip, since OSV replaces its export daily). A new snapshot is a new
file, never an edit (`labels/osv-snapshot-2026-12-30.yaml` is the one for the set chosen under
`SELECTION.md` version 4, and `labels/osv-snapshot-2026-12-31.yaml` for version 5's); only `archive` may be filled in later, as the hash fixes the content.

## One file per project

`labels/<project>.yaml`, where `<project>` is its `name` in `projects.yaml`. Every value below
is a placeholder:

```yaml
project: example-app               # name in projects.yaml
commit: 0000000000000000000000000000000000000000   # the pinned commit
osv_snapshot: 2026-12-01           # labels/osv-snapshot.yaml
observations:                      # the observation files the evidence was read from
  sweep: {image_id: "sha256:...", workload_sha256: "..."}
  workload: {image_id: "sha256:...", workload_sha256: "..."}
labels:
  - advisory: GHSA-xxxx-xxxx-xxxx  # the OSV id
    aliases: [CVE-0000-00000, PYSEC-0000-000]
    package: examplepkg            # PEP 503 name
    version: 1.2.3                 # as installed (observations' packages)
    vulnerable:                    # where the bug lives in the package, project-independent
      scope: function              # function | module | none
      code: [examplepkg.parser.Parser.parse]   # module.Class.function, as observations name them;
                                               # native code: path.c:function (see "Native code")
      source: fix-diff https://example.invalid/commit/<sha>
    label: reachable               # reachable | not-reachable | unknown
    evidence:
      method: observed             # see "Evidence"
      detail: one or two sentences a reader can check
      refs: [workload.json executed_functions]
    second_method:
      method: poc-request          # see "Second method"; never the same as evidence.method
      by: Curation (a session that did not write evidence)
      result: what was seen, and that it agrees
    run_check:                     # see "Run check": a run, besides second_method
      method: poc-request          # poc-request | negative-request | fix-test-trace
      by: Curation
      observation: {path: observations/<project>/probes/<id>.json, image_id: "sha256:...",
                    workload_sha256: "..."}
      result: what the run recorded, and that it agrees
    note: optional free text
```

## Label values

| Label | Means | Requires |
| --- | --- | --- |
| `reachable` | The project's production paths run the vulnerable code | Evidence that it ran, confirmed by a second method |
| `not-reachable` | No production path of the project can run it | A positive argument for absence, confirmed by a second method. Not having been observed is never enough: a function that did not run is unknown (`harness/README.md`) |
| `unknown` | Neither has been shown, or the two methods disagree | The reason in `evidence.detail` |

**Production paths** are everything the project's documented deployment runs: its request
handlers, commands and background workers, and the documented start command itself, i.e. the
server in `run.server` (gunicorn, uWSGI and the like) and its own code. That server handles
every production request, so a vulnerability in it is reachable even though the framework's
test client never loads it. Code that only tests, docs or development settings use is not on a
production path.

**Build and release steps** the documented deployment runs are production paths too: a
Dockerfile `RUN` step (`collectstatic`, `compress`), a release phase, an entrypoint's `migrate`.
That code runs as part of every deployment. A label that rests on such a step says so in `note`
(`build-time: <step>`), so results can be reported with and without them. Installing the
project's packages is not such a step: the build-step rule covers the project's own commands
and the code they run, not the installer that puts packages in place (next paragraph).

**Base-image packages.** pip, setuptools and wheel come with the base image (and other
installer tooling with the install step) whether or not the project names them. When a project
does not pin such a package in its requirements, an advisory about installing or building
packages with it (a downloaded archive, an index URL, a VCS checkout, sdist or wheel handling)
gets scope `none`, with `note: base-image`. If the project pins the package, or a production
module imports the vulnerable module (an app that imports `pkg_resources` at run time, say), the
advisory is labelled like any other.

**Configuration.** A label that holds only under the project's documented configuration (`DEBUG`,
an optional setting, a feature flag, the database backend) says so in `note`, as
`config: <setting>=<value>` (for example `config: DEBUG=True`), so it can be revisited if the
configuration changes.

**Documented settings.** When a project ships production settings that no documented command
uses (a `production.py` that neither `manage.py`, `wsgi.py` nor the project's instructions
select), the run uses the documented settings, `settings` in `projects.yaml`. Every label that
depends on a difference between the two carries a config note for each differing setting it
depends on (`config: DEBUG=True`, `config: AUTH_PASSWORD_VALIDATORS=[]`,
`config: INSTALLED_APPS+=debug_toolbar`), so the label can be read under either settings.

**Function level.** A label says whether `vulnerable.code` runs, not whether the bug can be
exploited. If a function in `code` ran, the label is `reachable` even when the branch the fix
changed did not run (a default argument, an unused option); `note` then says which branch was
not observed (`vulnerable branch not observed: <what>`), so a stricter reading stays possible.
Whether the branch can be reached is a different question, and the label does not answer it.

`vulnerable.scope` is `module` when the bug runs at import time (then `code` lists modules,
read against `loaded_modules`), and `none` when the advisory is not about code a running
application executes (packaging, a build script); `none` labels are reported separately and
count neither way. A `none` label has `label: unknown` and `evidence.method: none`, with `detail`
saying why the advisory is not about code the running application executes; its second method
confirms the scope.

**Native code.** When the bug is in compiled code (a C extension's source, or a native library a
wheel bundles), the trace cannot see it: observations name Python functions only. Then:

- `code` names the native function as `<path in the package repository>:<function>` (for
  example `src/libImaging/PcxDecode.c:ImagingPcxDecode`), or `<library>:<function>` for a
  bundled library (`libwebp:BuildHuffmanTable`), as the fix changes it.
- When the advisory names no function (for example: a wheel bundles a library version that an
  advisory of that library's project covers, and that advisory cannot be read), `code` names the
  library alone (`[libcrypto]`), with `note: the advisory names no function`. The label is
  `unknown` unless the installed package has no copy of that library (`not-installed`).
- `note` lists the Python entry points that reach it on this path (`entry: <module.Class.function>,
  ...`), as specifically as the package allows: the format's plugin or the method that selects
  the native code, and the generic function that calls into it (for example
  `PIL.PcxImagePlugin.PcxImageFile._open` and `PIL.ImageFile.ImageFile.load`).
- Evidence is never `observed`. The entry points having run somewhere in an observation does
  not show they ran on the same input: a generic function such as `ImageFile.load` runs for every
  format. `reachable` needs `code-path` (the project's code at the commit sends that input to the
  entry points, e.g. a plugin whose own `_open` calls `load()`) or `poc-request`; `not-reachable`
  needs `code-path` showing no production path calls the entry points on that input (for
  example: uploads are opened and verified but never decoded).
- `poc-request` and `fix-test-trace` for native code run in their own observation whose `run()`
  sends only the one input (or runs only the one test), so every entry point recorded is
  attributable to it; `result` names the entry points seen.
- Prefer a second method that shows the vulnerable behaviour itself over entry points seen: a
  `fix-test-trace` whose regression test fails on the installed version (the crash, overread or
  hang the fix prevents), with `result` giving the failure. Entry points seen show the path, not
  the bug.

**Operating-system libraries.** An advisory about a native library that the package's wheels
bundle is about that bundled copy. When the installed package bundles no copy (built from the
sdist, or a wheel without it) and links the operating system's library instead, the label is
`not-reachable` with evidence `not-installed`: the vulnerable copy is not installed, and the
system library belongs to the OS package, which has its own advisories. `note` says
`system-library: <package> <version> (Debian)`, the OS package and version the extension links,
so the library's own advisories can be checked against it.

**Data a package ships.** When an advisory is about data rather than code (a CA certificate in
certifi's bundle), `code` names the file and the entry (`certifi/cacert.pem:<certificate name>`),
with scope `function`. The label is `reachable` when a production path verifies TLS against that
file, `not-reachable` with `code-path` when no production path does (the HTTPS clients pass
their own bundle), and `not-reachable` with `not-installed` when the installed file lacks the
entry.

## Evidence

`evidence.method` is one of:

- `observed`: a `vulnerable.code` entry is in a production-shaped observation's
  `executed_functions` (or `loaded_modules` for scope `module`). Only for `reachable`. A call
  made while the app starts (settings, `django.setup()`, `AppConfig.ready()`, `migrate`, the
  WSGI import, and import-time calls of what they load) is in `startup_functions`, as the
  workload's `startup()` runs the documented start-up; it is cited like `executed_functions`.
  `setup_functions` holds the calls that build test data and is never cited. Scope stays
  `function` for start-up calls: scope `module` is for a bug whose own module-level code is the
  vulnerable code.
  Processes other than the workload's own, such as the `run.server` server, are recorded by the
  modules they loaded (`processes`, `module_distributions`), not by function. So a
  function-scope label in server code needs `code-path` or `poc-request` evidence.
- `not-installed`: the vulnerable code is not in the installed distribution: an optional extra,
  another platform's file, or code introduced after the installed version. For the last,
  `detail` cites where it was introduced (the commit or release that added it). A fixed
  function's name missing from the installed version is not enough on its own: first look for
  the installed version's equivalent (code that did the same job under another name or in
  another place, before a refactor), and if there is one, label against it, naming it in
  `code` and saying so in `note`. Only for `not-reachable`.
- `not-importable`: nothing in the project's production modules, nor any package they import,
  can import the vulnerable module; `detail` gives the search. Only for `not-reachable`.
- `code-path`: reading the project's code at the commit shows a path from an entry point to the
  vulnerable code (for `reachable`), or shows that its only callers need a condition the
  project's documented production configuration never meets (for `not-reachable`).
- `none`: for `unknown`.

## Second method

`second_method.method` must differ from `evidence.method`, and `by` must not be the author of
the evidence. One of:

- `poc-request`: an input reaching the vulnerable code, sent to the project in the harness
  (test client or `run.server`), runs `vulnerable.code` under the trace.
- `fix-test-trace`: the package's own regression test for the fix, run on the installed
  version, runs `vulnerable.code`, which confirms `vulnerable` itself.
- `code-path`: as in Evidence, when the evidence was `observed`.
- `second-reader`: a second Curation reader, not shown the first label, reaches the same label
  from the project's code and observations.

`result` says what was seen. If the second method disagrees, the label is `unknown` and the
note says why. A label without a second method is not used.

## Run check

A second reader can share the first reader's mistake, so before a release some labels are also
confirmed by running something. `run_check` records that run, beside `second_method`, which
stays as it is. These labels need one:

- every `reachable` label;
- every native-code label (`code` names a native function), whatever its value;
- a random sample of the other `reachable`/`not-reachable` labels, at least 10% of each project's,
  drawn with a recorded seed before any of them is run.

The run is a probe (`harness/README.md`, "Probes"): it starts the app as the project's workload
does and then does one thing, so every function it records is attributable to that one input.
`run_check.method` is one of:

- `poc-request`: an input that reaches the vulnerable code, sent to the project the way a user or
  attacker would (test client, or `run.server` for server code). For `reachable`: the
  observation's `executed_functions` hold a `vulnerable.code` entry. Server processes are
  recorded by module only, so for code that runs in the server `result` names the module loaded
  and the response that shows the vulnerable behaviour.
- `negative-request`: for a native-code `not-reachable` label. The input that would reach the
  native code if anything decoded it (a PCX file for a PCX decoder) is sent to every production
  endpoint that accepts that kind of input; `result` names each endpoint. It agrees when none of
  the entry points in `note` is in `executed_functions`. It supports the label's argument and
  does not prove absence: the code-path evidence still carries the label.
- `fix-test-trace`: the package's own regression test for the fix, ported into the probe's
  `run()` with its source (repository, commit, test name) in the probe's docstring, run on the
  installed version. It agrees when the test runs `vulnerable.code`, or for native code when it
  fails the way the fix prevents (the crash, overread or hang), which `result` gives. It shows
  the vulnerable code is the installed code; on its own it says nothing about the project's paths,
  so for `reachable` it goes with `observed` or `code-path` evidence that does.

If the run disagrees, the label becomes `unknown` and `note` says why; it is never flipped to the
other value on a run alone. A run that could not be made (the input cannot be built offline, the
test needs a network) is recorded with `result` saying why and does not count as agreeing.
Labels that need a run check and have none, or whose run did not agree, are listed in the
release notes; they are not dropped from the labels file.
