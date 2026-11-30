# How new projects are chosen

**Version 3, approved and frozen on 30 November 2026.** No project was chosen under version 1 or
2. Each approved text is tagged in this repository (`selection-v1`, `selection-v2`,
`selection-v3`). Any later change becomes a new version with a dated entry
under "Changes", and projects keep the version they were chosen under.

`scripts/select_projects.py` runs this rule, and `scripts/classify_application.py` is criterion
2. The text and the scripts are meant to say the same thing; where they differ, the scripts
win, and the difference is fixed in the next version.

## Why there is a rule

Only projects nobody tuned on count toward the headline false-clear bound. With no clear
contradicted, the approximate 95% upper bound for *n* groups, assuming independent groups (see
below), is `1 - 0.05^(1/n)`: 5 groups give 45.1%, 60
give 4.9%, 150 give 2.0%. More held-out groups can only come from new projects. If candidates are
picked after seeing how a tool scores on them, the bound means nothing. So the rule is written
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

## Population

The population the rule can actually reach is narrower than "Python web applications", and the
results describe only it:

> Public GitHub repositories with at least 100 stars, mainly written in Python, that **name
> Django, Flask or FastAPI in their name, description, topics or README**, have an application
> entry point or a platform deployment manifest, were active in the year before the cutoff,
> **declare their production dependencies with at least 10 exact pins or a lockfile**, and whose
> dependencies still install.

Each clause narrows it in a known direction:

- **Naming the framework.** A project that never names its framework is unreachable, however
  popular. Measured on the 17 hand-picked applications already pinned: a topic-only search
  reaches 9 of them; this search reaches 14. Redash, dispatch and readthedocs.org never name
  their framework and would be missed. Topics were read in November 2026 and READMEs at the
  pinned commits, so the figures are approximate.
- **Stars.** Star-ranked selection favours mature, popular, well-documented projects.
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
   (`sort=stars`, `order=desc`, first 300 results), and save the raw responses in
   `selection/search-<YYYY-MM-DD>/<framework>.json`. The folder's date is the **search
   snapshot** id, and every log entry names it.
   - `django in:name,description,topics,readme language:Python stars:>=100 archived:false fork:false`
   - the same with `flask`
   - the same with `fastapi`
2. **Search order** is fixed by those saved files and nothing else. Each list is in the order the
   API returned it (descending stars at search time). The three lists are interleaved by rank:
   django #1, flask #1, fastapi #1, django #2, and so on. A list that runs out is skipped. A
   repository that appears in more than one list is handled at its first position and skipped
   after that. GitHub's ranking can be unstable near ties. The saved files settle the order, and
   the search is never re-run for the same snapshot.
3. Candidates are handled strictly in that order. Nothing is added from memory or elsewhere,
   and nothing is skipped ahead of the stopping point.

## Inclusion criteria

A candidate is included when all of these hold. They are checked in this order, and the first
one that fails is recorded as `failed_at_criterion` with its reason.

1. **A chosen commit, active at the cutoff.** The default branch is the one GitHub reports in
   the saved search response, as observed at selection time, and it is recorded in the log.
   Walking that branch's first-parent history back from its tip, the chosen commit is the first
   one whose committer date is strictly before **2021-06-01 00:00 UTC**. It must be no more than
   365 days before the cutoff, so that projects abandoned years earlier aren't pinned at their
   last breath. Otherwise the reason is "no commit before cutoff" or "inactive at cutoff".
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
   1. **Excluded** if the description or lead contains a non-application marker: template,
      boilerplate, starter, cookiecutter, skeleton, scaffold, tutorial, workshop, vulnerable,
      demo, demonstration, example (not in "for example"), sample, showcase, or "companion code".
   2. **Excluded** as a library if the README tells the reader to `pip install` the repository's
      own name, or mentions `INSTALLED_APPS`, which is how reusable Django apps are added.
   3. **Included** if the tree has evidence of a running service: a platform deployment manifest
      at the root (`Procfile`, `app.json`, `fly.toml`, `render.yaml`, `app.yaml`), or an entry
      point. An entry point is a Python file, at most three folders deep, with a module-level
      `app = <call>(` or `application = <call>(`. That's how Django
      (`get_wsgi_application()`), Flask (`Flask(__name__)`, `create_app()`) and FastAPI
      (`FastAPI()`) apps start; libraries build these in functions instead. Folders whose names
      start with test, example, sample, demo, doc, sandbox, bench, script, tutorial or a dot are
      skipped. Dockerfiles and compose files don't count, because libraries keep them for
      development.
   4. **Otherwise excluded** as "ambiguous application status". Exclusion is the tie-break, so the
      decision never has to be argued.

   The script's output (decision, step, what matched, the lead it read) is stored in the log.

   **How well it works on known cases.** The rule was developed against these cases, so these
   are in-sample figures, not an error rate:
   - It includes all 17 hand-picked applications in `projects.yaml`.
   - It excludes all 5 known non-applications among the earlier candidates: a template, a book's
     companion code, a tutorial, a demo, and a deliberately vulnerable app.
   - It excludes 19 of 20 web libraries (Django, Flask, FastAPI, DRF, Celery, gunicorn, Werkzeug,
     Tornado, sentry-python and others). The one it includes is uWSGI, which is mainly C and so
     outside `language:Python`.

   An earlier keyword-only version of the test included 7 of the 17 applications. The real
   error rate is estimated after selection by the audit sample (see "Auditability").
3. **Not already pinned and not a duplicate.** Excluded, mechanically, if any of these holds:
   - the GitHub repository id matches a pinned project, which catches renames;
   - the chosen commit's SHA matches a pinned project's commit, which catches mirrors and
     imports with shared history;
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

1. A lockfile at the root: `poetry.lock`, `Pipfile.lock`, `pdm.lock` or `uv.lock`, taking only its
   main or default group, never dev, test or optional groups. If there are several, the first in
   this list wins. A `poetry.lock` without per-package categories (Poetry 1.5 and later) gives
   its main group as the closure of the `[tool.poetry.dependencies]` in `pyproject.toml`
   through the lockfile's dependency lists.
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
   `python_requires` or `[tool.poetry.dependencies] python`, the lowest version in the CI matrix.
   Only the minor version is used. If none is stated, use the oldest CPython minor that was still
   in upstream support on the cutoff date (3.6 for 2021-06-01).
2. **Attempts.** Run `pip install` on the production dependency file, network on, in the
   official `python:<minor>-<debian>` Docker image **for `linux/amd64`**, the platform these
   projects were built and deployed for. `<debian>` is the Debian release that was stable on
   the cutoff date (`buster` for 2021-06-01). For a Python minor never published on that
   release, use the oldest Debian release it was published on. Today's default image would
   bring a compiler and libraries years newer than the project's, and an arm64 host lacks
   wheels that existed for x86-64, so either would exclude projects for reasons that aren't
   theirs. If it fails, try the next minor up, then the one
   after: three versions at most, with no other changes (no edits to pins, no extra system
   packages beyond the image). A failure that is only a network error (timeout, connection
   reset, HTTP 5xx) is retried up to twice and doesn't use up a version.
3. **Success** is `pip install` exiting 0: the dependencies installed. The version that
   succeeded is recorded and becomes the project's `python` in `projects.yaml`. If all three
   versions fail, the reason is "dependencies do not install", with the last error line.
4. **After inclusion.** Whether the application starts, and whether it can be observed running,
   is found out later, by the benchmark harness, and isn't a selection criterion. A project the
   harness can't run stays included and is reported as having no run-time check for its clears.
   It isn't dropped, because dropping it would bias the set toward projects that are easy to
   run.

## Stopping

Stop at **30 new included projects**, or when all three lists are used up. Record the stopping
point: the last rank handled in each list. Thirty is about what the harness and labelling work
can cover in Phase 1. It's fixed in advance, like the pin threshold.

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
- framework list and rank in it, and position in the interleaved order
- rule version
- `decision`: `included` or `excluded`
- `failed_at_criterion`: the number (1 to 6) of the first criterion that failed, or null when
  included, and for criterion 2 the script's step (2.1 to 2.4) and output
- `reason`: one of a fixed list of short reasons, matching the criterion: "no commit before
  cutoff", "inactive at cutoff", "not an application", "ambiguous application status",
  "already pinned or duplicate", "no OSI licence", "no production dependency file", "fewer than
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
interval. Under this version the audit **never changes a decision**. A high error rate can only
lead to a version 2 for a later snapshot.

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
held-out bound can be quoted without them.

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
