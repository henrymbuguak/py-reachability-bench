# How new projects are chosen

**Version 5, proposed on 31 December 2026.** It counts as approved and frozen only once the
maintainer has merged it and tagged it `selection-v5`. No search is run and no candidate is looked
up before that, and the script refuses to run. Each approved text is tagged in this repository
(`selection-v1` to `selection-v4` so far). Any later change becomes a new version with a dated
entry under "Changes", and projects keep the version they were chosen under. No project was chosen
under version 1 or 2; versions 3 and 4 chose 25 each (`selection/README.md`).

`scripts/select_projects.py` runs this rule, and `scripts/classify_application.py` is criterion
2. The text and the scripts are meant to say the same thing; where they differ, the scripts
win, and the difference is fixed in the next version. `scripts/test_select_projects.py` and
`scripts/test_classify_application.py` test the scripts, and check that the numbers, searches,
file lists and reasons written here are the ones the scripts use.

**What is frozen.** The tag covers this text, the scripts `select_projects.py`,
`classify_application.py` and `audit_sample.py`, and `selection/used.yaml`. The runner compares them
with the tag every time it starts, and stops if anything differs. If a fault in the runner shows
up during the run, the run stops. The fix is a public pull request that may not change a
criterion; the maintainer merges it and tags it `selection-v5-fix<n>`. Candidates it affects are
decided again, as corrections in the log.

## Why there is a rule

Only projects nobody has used count toward the headline false-clear bound. With no clear
contradicted, the approximate 95% upper bound for *n* groups, assuming independent groups (see
below), is `1 - 0.05^(1/n)`: 5 groups give 45.1%, 60 give 4.9%, 150 give 2.0%. More held-out groups
can only come from new projects. If candidates are picked after seeing how a tool scores on them, the bound means nothing. So the rule is written
down first and applied mechanically, and every candidate it turns up is recorded, included or
not.

### What the bound assumes

**The bound is an approximate upper bound under an independence assumption, not a formal
confidence guarantee.** The formula treats groups as independent. They aren't fully independent,
and how much they depend on each other isn't measured, so the figure is probably optimistic: the
real uncertainty may be substantially wider. Wherever the bound is quoted, it is called "an
approximate 95% upper bound, assuming independent groups", never just "the 95% bound".

- **Handled by the grouping.** Clears that share a deciding module within one package version
  are one group, joined transitively and across projects. Two projects that pin the same version
  of a package and clear the same module add one group, not two.
- **Not handled.** Projects can share code or authors without a GitHub fork link. Many follow
  the same framework conventions, tutorial structures, examples or deployment patterns, and
  common infrastructure. Different package versions can share most of their code. Any of these
  can make one tool error recur across many groups, and then the true bound is wider than the
  stated one.
- **Partly handled by the rule.** Forks are left out of the search, and renames, mirrors and
  declared copies are excluded (criterion 3).

This set has the same cutoff as version 4's, so its projects may pin the same package versions as
those 25, which a tool may since have been tuned on. Groups that repeat one of theirs are then not
new evidence. How many do hasn't been measured.

After scoring, the results also report how many checked groups are on a package version that a project
in an earlier set installs, and give the figures without those groups. The headline stays the figure
with all groups.

## Population

The population the rule can actually reach is narrower than "Python web applications", and the
results describe only it:

> Public GitHub repositories with at least 100 stars, mainly written in Python, that **name
> Django, Flask or FastAPI in their name, description, topics or README**, have an application
> entry point or a platform deployment manifest, were active in the year before the cutoff,
> **declare their production dependencies with at least 10 exact pins or a lockfile**, and whose
> dependencies still install. Projects already used by this benchmark or in building a tool under
> test are left out.

Each clause narrows it in a known direction:

- **Naming the framework.** A project that never names its framework is unreachable, however
  popular. Measured on the 17 hand-picked applications already pinned: a topic-only search
  reaches 9 of them; this search reaches 14. Redash, dispatch and readthedocs.org never name
  their framework and would be missed. Topics were read in November 2026 and READMEs at the
  pinned commits, so the figures are approximate.
- **Stars.** Star-ranked selection favours mature, popular, well-documented projects. The search
  also returns at most 1,000 results per framework, so if more repositories than that have 100
  stars, the least starred of them can't be reached.
- **Already used.** Versions 3 and 4 took the best-known projects that passed. This set is what comes
  after them, so it leans toward less starred projects than theirs did.
- **The application test.** It's mechanical, so it misclassifies some projects (see criterion 2
  for how often, on known cases).
- **Exact pins.** Projects with lockfiles or pinned, reproducible deployments are much more
  likely to pass. Projects from the same era that used loose version ranges are
  disproportionately excluded.
- **Installing.** Projects whose dependencies no longer install are excluded, and they skew
  older and less maintained.

Results say nothing, on their own, about private or in-house applications, less popular ones,
ones that never name their framework, or ones with loose dependency specifications. The funnel
(below) is published so readers can see how much each clause removed.

## Candidate source

1. Run each of these GitHub repository searches once, through the REST search API
   (`sort=stars`, `order=desc`, first 1,000 results, the most the API returns), and save the
   raw responses in `selection/search-<YYYY-MM-DD>/<framework>.json`. The folder's date is the **search
   snapshot** id, and every log entry names it.
   - `django in:name,description,topics,readme language:Python stars:>=100 archived:false fork:false`
   - the same with `flask`
   - the same with `fastapi`

   If GitHub marks a page as incomplete, that page is requested again, up to five times in all.
   Nothing is saved until all three lists are complete, so a failed search leaves no snapshot and
   is started again from the beginning.
2. **Search order** is fixed by those saved files and nothing else. Each list is in the order the
   API returned it (descending stars at search time). The three lists are interleaved by rank:
   django #1, flask #1, fastapi #1, django #2, and so on. A list that runs out is skipped. A
   repository that appears in more than one list is handled at its first position and skipped
   after that. GitHub's ranking can be unstable near ties. The saved files settle the order, and
   the search is never re-run for the same snapshot.
3. Candidates are handled strictly in that order. Nothing is added from memory or elsewhere,
   and nothing is skipped ahead of the stopping point.
4. **Candidates that an earlier version decided are eligible again**, and go through every criterion like
   any other. Their new log entry also records the earlier decision. The exceptions are the
   projects in `projects.yaml` and `selection/used.yaml` (criterion 3).

## Inclusion criteria

A candidate is included when all of these hold. They are checked in this order, and the first
one that fails is recorded as `failed_at_criterion` with its reason.

1. **A chosen commit, active at the cutoff.** The default branch is the one GitHub reports in
   the saved search response, as observed at selection time, and it is recorded in the log.
   Walking that branch's first-parent history back from its tip, the chosen commit is the first
   one whose committer date is strictly before **2024-06-01 00:00 UTC**. It must be no more than
   365 days before the cutoff, so that projects abandoned years earlier aren't pinned at their
   last breath. Otherwise the reason is "no commit before cutoff" or "inactive at cutoff". If the
   repository, or the branch named in the search response, no longer exists or is private, the
   reason is "repository or branch unavailable".
   From then on the full SHA is the pin. The branch is only recorded so an auditor can retrace
   the choice, even after a later branch rename or history rewrite. Every later criterion reads
   the tree at this commit.
2. **An application.** **`scripts/classify_application.py` is the definition.** The steps below
   describe it, and where they differ, the script wins. Its inputs are the GitHub
   `description` from the saved search response and the checkout at the chosen commit. It reads
   the README's *lead*: the first top-level paragraph with at least 20 letters after the first
   heading, parsed (never rendered) with markdown-it-py 3.0.0 in CommonMark mode, or with
   docutils 0.21.2 for `.rst`. Images, badges and raw HTML are dropped. Steps run in order, and
   the first that decides wins:
   1. **Excluded** if the repository's name, description or lead contains a non-application marker: template,
      boilerplate, starter, cookiecutter, skeleton, scaffold, tutorial, workshop, vulnerable,
      demo, demonstration, example (not in "for example"), sample, showcase, "companion code", or
      "this course".
   2. **Excluded** as a library or command-line tool if the README tells the reader to install the
      repository's own name as a package (`pip install`, `pipx install`, `uv tool install`,
      `uv add`, `poetry add` or `pdm add`), or mentions `INSTALLED_APPS`, which is how reusable Django apps are added.
   3. **Included** if the tree has evidence of a running service: a platform deployment manifest
      at the root (`Procfile`, `app.json`, `fly.toml`, `render.yaml`, `app.yaml`), or an entry
      point. An entry point is a Python file, at most three folders deep, with a module-level
      `app = <call>(` or `application = <call>(` that **builds a web application**. The call, or
      an argument of it, must be one of these: `get_wsgi_application()` or
      `get_asgi_application()`; a class whose name ends in `Flask`, `FastAPI` or `Starlette`
      (FastAPI's base); or a factory named `create_`, `make_`, `build_`, `get_` or `init_`,
      ending in `app` or `application`, such as `create_app()`. Libraries build these in functions
      instead. Command-line, task-queue and desktop objects (`typer.Typer()`, `Celery()`,
      `QApplication()`) don't count. Folders whose names start with test, example, sample, demo,
      doc, sandbox, bench, script, tutorial, node_modules, venv or a dot are skipped, and so are
      folders, and Python files, with one of these words in their name: template, templates, templated,
      cookiecutter, demo, demos, example, examples, sample, samples, tutorial, tutorials, notebook,
      notebooks, test or tests.
      Dockerfiles and compose files don't count, because libraries keep them for
      development.
   4. **Otherwise excluded** as "ambiguous application status". Exclusion is the tie-break, so the
      decision never has to be argued.

   The script's output (decision, step, what matched, the lead it read) is stored in the log.

   **How well it works on known cases.** The test was developed against these cases, so they are
   in-sample figures, not an error rate. Read at their pinned commits:
   - Of the 42 projects chosen before version 4, it includes 40 of the 41 web applications, and excludes
     the one that isn't a web application, openapi-python-client, which version 3 let in. The one it
     misses is fastapi-realworld-example-app, for the word "example" in its name.
   - Of the other four mistakes the version 3 audit found, two are fixed: a course whose README
     says "this course", and a CMS framework whose entry point was in its project template. Two
     remain: a course and a set of crawler exercises, each with a small Flask app in an ordinary
     folder. Excluding those would take words such as "course", which also describe real
     applications.

   The version 4 audit found the test wrong, or its judge unsure, on 7 of 20 inclusions and 2 of 20
   exclusions (`selection/README.md`). Version 5 narrows the test in two ways because of it: a marker in the
   repository's name counts, and an entry point in a folder or file named as a demo, example, sample,
   tutorial, notebook, test or template doesn't. Run again on the logged version 4 inclusions, this
   excludes 7 of 149, among them 2 of the 5 that the audit's judge called not an application, and
   qodo-cover. Three of those 5 stay included: a framework, a library and a terminal tool. Excluding every README
   that says "framework" or "library" would also exclude real applications such as CTFd. The two wrong
   exclusions aren't fixed either: exclusion is the tie-break.

   Version 5 only narrows version 4, which only narrowed version 3: given the same tree, everything an
   earlier version excluded is still excluded. Version 5's own error is estimated after selection (see
   "Auditability").
3. **Not already used, pinned or a duplicate.** Excluded, mechanically, if any of these holds:
   - the repository is listed in `selection/used.yaml`: public repositories outside
     `projects.yaml` that were considered by hand, or that Development says it scanned, read or
     used while building a tool, including those it only fetched fix commits from. Every entry has
     its GitHub repository id, so renames are caught. The reason is "already used";
   - the GitHub repository id matches a pinned project, which catches renames. Every project in
     `projects.yaml` has its id;
   - the chosen commit's SHA matches a pinned project's commit, which catches mirrors and
     imports with shared history, or that of a candidate included earlier in this run;
   - the description or lead contains the phrase "fork of", "mirror of" or "copy of".

   "Based on", "derived from" and "ported from" don't exclude: those projects have their own
   code.
4. **An OSI-approved licence** file at the root at the chosen commit, named `LICENSE`,
   `LICENCE` or `COPYING`, optionally with `.md`, `.txt` or `.rst`. The licence is identified by
   phrases from its own text: the script lists the phrases for each SPDX licence it knows (MIT,
   BSD-2-Clause, BSD-3-Clause, Apache-2.0, GPL-2.0, GPL-3.0, LGPL-2.1, LGPL-3.0, AGPL-3.0,
   MPL-2.0, EUPL-1.2, ISC, Zlib, Unlicense), and all of a licence's phrases must appear. A
   licence's text can name another one; GPL-3.0, for example, mentions the Affero licence. So if
   several match, the one whose first phrase comes earliest in the file wins, and a tie goes to
   the more specific licence (BSD-3-Clause before BSD-2-Clause). No match means "no OSI
   licence".
5. **At least 10 exact pins** in its production dependency file (defined below). Exact means
   `==` in a requirements file, or any locked version in a lockfile. Ten is a pragmatic minimum,
   chosen so a project has enough dependency surface to produce several alerts. It's arbitrary
   but fixed: it was set before selection and won't be changed because of results.
6. **Dependencies install** under the procedure below. This checks that the pinned dependencies
   still resolve and install. It does not check that the application itself starts.

None of the criteria may look at a tool's output: no scan, alert count or clear count. Those are
measured only after a project is in.

### The production dependency file

The first rule that matches, at the chosen commit:

1. A lockfile at the root: `poetry.lock`, `Pipfile.lock` or `pdm.lock`, taking only its main or
   default group, never dev, test or optional groups. If there are several, the first in this list
   wins. (`uv.lock` isn't on the list: uv's lockfile was released after the
   cutoff. A repository with only that falls through to the next rules.)
   - What counts is what the lockfile installs on `linux/amd64` for one Python version, so
     environment markers are applied. The pins are counted for the starting Python version below,
     and worked out again for each version tried.
   - For `poetry.lock`, the main group is the closure of `[tool.poetry.dependencies]` in
     `pyproject.toml` through the lockfile's dependency lists. An optional dependency counts only
     when a requested extra brings it in.
   - A package locked from git, a URL or a folder isn't an exact pin, and is left out.
   - A lockfile that can't be read has no pins, so the reason is "fewer than 10 exact pins".
2. The requirements files installed in the project's own production install step, which is the
   final stage of its root `Dockerfile`: **every** file passed to `pip install -r` there, in
   order, except names caught by the rule below. Includes they pull in with `-r` are followed,
   and the pins are pooled. Deployment documentation is not read, because it isn't
   machine-readable. A project whose final stage installs no requirements file (for example, it
   installs a built wheel) falls through to rule 3.
3. `requirements.txt` at the root.
4. The first that exists of `requirements/production.txt`, `requirements/prod.txt`,
   `requirements/deploy.txt`, `requirements/base.txt`, `requirements/common.txt` and
   `requirements/default.txt`.

A file whose name contains `dev`, `test`, `lint`, `doc` or `ci` never counts. If no rule
matches, the reason is "no production dependency file".

### Installing the dependencies

1. **Python version.** The first stated version found, in this order: `runtime.txt`,
   `.python-version`, the final-stage `FROM python:` in the root `Dockerfile`, the lower bound of
   `python_requires`, `[tool.poetry.dependencies] python` or `requires-python`, the lowest version in the CI matrix.
   Only the minor version is used. If none is stated, use the oldest CPython minor that was still
   in upstream support on the cutoff date (3.8 for 2024-06-01).
2. **Attempts.** Run `pip install` on the production dependency file, network on, in the
   official `python:<minor>-<debian>` Docker image **for `linux/amd64`**, the platform these
   projects were built and deployed for. `<debian>` is the Debian release that was stable on
   the cutoff date (`bookworm` for 2024-06-01). For a Python minor never published on that
   release, use the newest earlier Debian release it was published on (`bullseye`, `buster`,
   `stretch`), then `trixie`. Today's default image would
   bring a compiler and libraries years newer than the project's, and an arm64 host lacks
   wheels that existed for x86-64, so either would exclude projects for reasons that aren't
   theirs. If it fails, try the next minor up, then the one
   after: three versions at most, with no other changes (no edits to pins, no extra system
   packages beyond the image). A failure that is only a network error (timeout, connection
   reset, HTTP 5xx) is retried up to twice and doesn't use up a version. An install still
   running after 60 minutes counts as failed. So does a lockfile with fewer than 10 pins for the
   version being tried.
3. **Success** is `pip install` exiting 0: the dependencies installed. The version that
   succeeded is recorded and becomes the project's `python` in `projects.yaml`. If all three
   versions fail, the reason is "dependencies do not install", with the last error line.
4. **After inclusion.** Whether the application starts, and whether it can be observed running,
   is found out later, by the benchmark harness, and isn't a selection criterion. A project the
   harness can't run stays included and is reported as having no run-time check for its clears.
   It isn't dropped, because dropping it would bias the set toward projects that are easy to
   run.

## Stopping

**Stop at exactly 25 included projects.** The set is the first 25 in search order, and it's closed
before any workload is written. Record the stopping point: the last rank handled in each list.
Nothing is added or replaced afterwards, whatever turns out about a project: that it can't be run,
that it has few advisories, or that the application test got it wrong.

**If the lists run out before 25**, the set is the projects found, however few:

- No criterion is loosened, no second search is run and nothing is added by hand.
- The number found and the funnel are published before any workload is written, and every result
  states the number of projects and groups it rests on.
- More projects could only come from a new version of this rule, with its own snapshot, as a
  separate later set. They are never added to this one.

## Keeping them held out

Leakage can come from reading a held-out project's code, or from reading tool results on it and
changing a tool in response. Both are closed off.

- **No reading code for rules.** Nobody reads a held-out project's code or its import sweep to
  write a rule, prompt or tool description.
- **Results are read only at release.** Tools are run on held-out projects only for a release
  evaluation, which is published unchanged. Between releases nobody looks at held-out results,
  per project or per package, including failures, misses and blockers.
- **Every tuning change names its source.** Each change to a tool's rules, prompts or tool
  descriptions records, in its pull request or changelog entry, the tuning project and
  advisories that motivated it. A change that can't name a tuning source isn't made.
- **Contamination is permanent.** If any of the above is broken, the project moves to
  `role: tuning` with `why_tuning` and the date, for good, together with its groups. It never
  moves back.

## Auditability

`selection/log.yaml` records one entry for every candidate handled, included or not:

- `search_snapshot`: the search folder's date, joining the entry to the saved responses
- repository URL, full name and GitHub repository id
- the decision, reason and rule version from an earlier snapshot, if there was one
- framework list and rank in it, and position in the interleaved order
- rule version
- `decision`: `included` or `excluded`
- `failed_at_criterion`: the number (1 to 6) of the first criterion that failed, or null when
  included, and for criterion 2 the script's step (2.1 to 2.4) and output
- `reason`: one of a fixed list of short reasons, matching the criterion: "repository or
  branch unavailable", "no commit before cutoff", "inactive at cutoff", "not an application", "ambiguous application status",
  "already pinned or duplicate", "already used", "no OSI licence", "no production dependency file", "fewer than
  10 exact pins", "dependencies do not install"
- default branch as observed at selection time, chosen commit and its committer date, and the
  cutoff
- production dependency file and pin count
- Python versions tried, the one that installed, and the last error if none did
- the date and time it was decided (UTC), and by whom

The log, the saved search responses and `projects.yaml` are kept permanently and are never
rewritten. Corrections are appended as new entries that reference the old one.

### Audit sample for the application test

After selection stops, 40 logged criterion-2 decisions are drawn at random, 20 included and 20
excluded, with the seed set to the search snapshot's date as an integer (`YYYYMMDD`). Someone
who didn't run the selection judges each one by hand as application or not, from the README and
the tree. The disagreement rate is published as the test's estimated error, with an exact 95%
interval. Candidates drawn for an earlier audit, 40 for version 3 and 40 for version 4, are left out,
because an audit can shape the test. Under this version the audit **never changes a decision**. A high
error rate can only lead to a new version for a later snapshot.

### The funnel

Results publish, per framework list and in total, how many candidates were handled and how many
failed at each criterion. Readers can then see how much each clause of the population
definition removed, for example how many applications the 10-pin rule or installing excluded.

## The projects pinned before this rule

The 17 projects in `projects.yaml` on 30 November 2026 were chosen before this rule existed, by
hand (13 held-out). Their history is stated here so readers can weigh it:

- Before this rule existed, all 13 were scanned in two feasibility passes, and their per-project
  blocker lists were read.
- Library rules for django-extensions and gunicorn were written because djangogirls and netbox
  were blocked by those libraries. Both rules were dropped before any result was published. The
  library code was read; the projects' own code was not.

Results report these 13 separately from projects chosen under this rule, so the rule-chosen
held-out bound can be quoted without them. Since release 0.2.0 all 42 projects chosen before
version 4 are `role: tuning`, and since the results of vexproof v1.0.0-rc.2 so are version 4's 25.

## Changes

- 2026-11-30: version 1 approved and frozen, after three rounds of external review.
- 2026-11-30: version 2, before the search was run, so no project was ever chosen under
  version 1. Writing the selection runner showed three places where version 1 left room for
  judgment; version 2 writes the runner's mechanical reading into the rule:
  - the production install step is read from the Dockerfile only; linked deployment
    documentation is dropped;
  - when the final stage installs several requirements files, all of them count;
  - licences are identified by fixed phrases, with an order for overlapping matches.

  It also states how a `poetry.lock` without categories gives its main group, and that the
  scripts are the reference.
- 2026-11-30: version 3, after the version 2 run was paused at 105 candidates (none included).
  All four candidates that reached criterion 6 had failed to install. A test of three of them
  (linkding, PostHog, paperless-ngx) showed the failures came from the install environment, not
  the projects: today's `python:<minor>` image compiles with GCC 14, which rejects 2019-era
  C++, and the arm64 host lacks wheels that were published for x86-64. All three install on
  `linux/amd64` with the `buster` image, and each fails if either part is missing. Version 3
  changes only the install image and platform (criterion 6). The version 2 log stays; every
  candidate is decided again under version 3, and the new entries are appended. No decision
  was influenced by any tool's output.
- 2026-12-30: version 4, proposed for a new set of 25, because version 3's three lists ran out. The
  choices about reach rest on the version 3 log and funnel only. The application test was checked
  against the pinned projects, which can't be candidates. No search was run and no candidate looked up.
  - **Cutoff: 2024-06-01 instead of 2021-06-01.** "No commit before cutoff" was version 3's biggest
    loss: 361 of 800 candidates, and 217 of 250 on the FastAPI list. Three years later still leaves
    two and a half years for advisories to be published against the pinned versions, and it's
    before uv's lockfile was released (August 2024).
  - **Search depth: 1,000 results per framework instead of 300.** Version 3 included 9, 10 and 6
    projects from ranks 1 to 100, 101 to 200 and 201 to 300, so the yield hadn't dried up at 300.
    The star minimum stays at 100.
  - **Candidates excluded by version 3 are eligible again.** They were excluded for what their 2021
    commit held, not for any result. Version 4 reads a different commit.
  - **The application test** counts only calls that build a web application, skips project-template
    folders, and recognises "this course" and more ways to install a package by its own name.
    `pip install -U <name>` now counts too; a letter-case slip made version 3 miss it.
  - **Stop at exactly 25**, with a stated outcome if the lists run out.
  - **`selection/used.yaml`** leaves out repositories used outside `projects.yaml`: 5 considered by
    hand, 5 that Development used and 171 it fetched fix commits from (issue 82). The 17 pinned
    projects that had no repository id now have one.
  - Lockfiles are read for one platform and Python version. Version 3 ignored environment markers,
    so a Windows-only package could make a project fail to install.
  - The runner refuses to start unless the frozen files match the tag. Vanished repositories,
    unreadable lockfiles, incomplete searches and endless installs now have a stated outcome.
- 2026-12-31: version 5, proposed for a new set of 25, because the results on version 4's set are
  published. No search was run and no candidate looked up, other than reading the listed repositories' ids.
  - **`selection/used.yaml`** gains the 43 repositories that Development named on 31 December 2026
    (issue 82), 224 in all: 8 it scanned on 26 December, which its first answer missed, 33 it fetched fix
    commits from, and 2 that a pinned project installs from outside PyPI. None of them is a pinned project.
  - **The application test** also reads the repository's name for non-application markers, and skips entry
    points in folders and files named as demos, examples, samples, tutorials, notebooks, tests or templates.
    The version 4 audit is the reason, and the change was checked on logged decisions and pinned
    projects only.
  - **Nothing else changes in what is chosen:** the cutoff, searches, other criteria, install procedure
    and stopping point are version 4's.
  - Candidates drawn for an earlier audit are left out of the audit sample whether or not they were
    judged. The script already did this; the text now says so.
