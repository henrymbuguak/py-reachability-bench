# How new projects are chosen

**Version 1, status: draft, not yet approved.** Nothing below has been run. Once approved it is
frozen before the search is run. Any later change becomes version 2 with a dated entry under
"Changes", and projects chosen under version 1 keep that version.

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
- **Partly handled by the rule.** Exact duplicates and declared forks are excluded (criterion 2).

## Population

The population the rule can actually reach is narrower than "Python web applications", and the
results describe only it:

> Public GitHub repositories with at least 100 stars, written in Python, that **advertise
> Django, Flask or FastAPI as a repository topic**, describe themselves as an application, were
> active in the year before the cutoff, **declare their production dependencies with at least 10
> exact pins or a lockfile**, and whose dependencies still install.

Each clause narrows it in a known direction:

- **Topic advertising.** Many mature projects never set GitHub topics, or set them
  inconsistently. They aren't reachable at all, however popular they are.
- **Stars.** Star-ranked selection favours mature, popular, well-documented projects.
- **Exact pins.** Projects with lockfiles or pinned, reproducible deployments are much more
  likely to pass. Projects from the same era that used loose version ranges are
  disproportionately excluded.
- **Installing.** Projects whose dependencies no longer install are excluded, and they skew
  older and less maintained.

Results say nothing, on their own, about private or in-house applications, less popular ones, or
ones with loose dependency specifications.

## Candidate source

1. Run each of these GitHub repository searches once, through the REST search API
   (`sort=stars`, `order=desc`, first 300 results), and save the raw responses, with the date,
   in `selection/search-<date>/<framework>.json`:
   - `language:Python topic:django stars:>=100 archived:false fork:false`
   - the same with `topic:flask`
   - the same with `topic:fastapi`
2. **Search order** is fixed by those saved files and nothing else. Each list is in the order the
   API returned it (descending stars at search time). The three lists are interleaved by rank:
   django #1, flask #1, fastapi #1, django #2, and so on. A list that runs out is skipped. A
   repository that appears in more than one list is handled at its first position and skipped
   after that.
3. Candidates are handled strictly in that order. Nothing is added from memory or elsewhere,
   and nothing is skipped ahead of the stopping point.

## Inclusion criteria

A candidate is included when all of these hold. They are checked in this order, and the first
one that fails is recorded as the reason.

1. **An application**, decided mechanically from two texts: the repository's GitHub
   `description` (from the saved search response) and the README's *lead*, its first prose
   paragraph after the title, skipping badges, images and blank lines. Words are matched whole,
   ignoring case, singular or plural. The steps run in order, and the first that decides wins:
   1. **Excluded** if the description or lead contains any of: template, boilerplate, starter,
      cookiecutter, skeleton, scaffold, tutorial, course, book, workshop, example, sample, demo,
      vulnerable, library, package, SDK, extension, plugin, framework, toolkit. This is
      deliberately broad: a real application that calls itself "built on the Django framework"
      is lost, which costs sample size but never adds a wrong project.
   2. **Excluded** if the README's install instructions are `pip install <the repository's own
      name>` followed by an `import` of it, before any heading named below.
   3. **Included** if the description or lead contains any of: application, app, platform,
      service, server, system, software, site, website, portal, CMS, dashboard, tracker, *and*
      the README has a heading containing any of: install, installation, setup, getting started,
      quickstart, deploy, deployment, running, run, docker, self-host, hosting.
   4. **Otherwise excluded** as "ambiguous application status". Exclusion is the tie-break, so the
      decision never has to be argued.

   The words matched are recorded in the log for each decision.
2. **Not already pinned and not a duplicate.** Excluded if the repository, its declared fork
   parent, or a repository whose README says it is a copy or mirror is already in
   `projects.yaml`.
3. **An OSI-approved licence** file (SPDX-identifiable) at the chosen commit.
4. **A chosen commit, active at the cutoff.** The default branch is the one GitHub reports in
   the saved search response, as observed at selection time, and it is recorded in the log.
   Walking that branch's first-parent history back from its tip, the chosen commit is the first
   one whose committer date is strictly before **2021-06-01 00:00 UTC**. It must be no more than
   365 days before the cutoff, so that projects abandoned years earlier aren't pinned at their
   last breath. Otherwise the reason is "no commit before cutoff" or "inactive at cutoff".
   From then on the full SHA is the pin. The branch is only recorded so an auditor can retrace
   the choice, even after a later branch rename or history rewrite.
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
   this list wins.
2. The requirements file named in the project's own production install step: the `pip install
   -r` in its root `Dockerfile` (the final stage), or its deployment documentation linked from
   the README. Includes it pulls in with `-r` are followed.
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
2. **Attempts.** In the official `python:<minor>` Docker image, run `pip install` on the
   production dependency file, network on. If it fails, try the next minor up, then the one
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

- repository URL and full name
- framework list and rank in it, and position in the interleaved order
- rule version
- `decision`: `included` or `excluded`
- `failed_at_criterion`: the number (1 to 6) of the first criterion that failed, or null when
  included, and for criterion 1 the step (1.1 to 1.4) and the words matched
- `reason`: one of a fixed list of short reasons, matching the criterion: "ambiguous application
  status", "not an application", "already pinned or duplicate", "no OSI licence", "no commit before
  cutoff", "inactive at cutoff", "no production dependency file", "fewer than 10 exact pins",
  "dependencies do not install"
- default branch as observed at selection time, chosen commit and its committer date, and the
  cutoff
- production dependency file and pin count
- Python versions tried, the one that installed, and the last error if none did
- the date and time it was decided (UTC), and by whom

The log, the saved search responses and `projects.yaml` are kept permanently and are never
rewritten. Corrections are appended as new entries that reference the old one.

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

(none yet)
