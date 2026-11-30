# How new projects are chosen

**Version 1, status: draft, not yet approved.** Nothing below has been run. Once approved it is
frozen before the search is run. Any later change becomes version 2 with a dated entry under
"Changes", and projects chosen under version 1 keep that version.

## Why there is a rule

Only projects nobody tuned on count toward the headline false-clear bound. With no clear
contradicted, the 95% upper bound for *n* groups is `1 - 0.05^(1/n)`: 5 groups give 45.1%, 60
give 4.9%, 150 give 2.0%. More held-out groups can only come from new projects. If candidates are
picked after seeing how a tool scores on them, the bound means nothing. So the rule is written
down first and applied mechanically, and every candidate it turns up is recorded, included or
not.

### What the bound assumes

The formula treats groups as independent. That's an approximation, and the results say so
wherever the bound is quoted.

- **Handled by the grouping.** Clears that share a deciding module within one package version
  are one group, joined transitively and across projects. Two projects that pin the same version
  of a package and clear the same module add one group, not two.
- **Not handled.** Projects can share code or authors without a GitHub fork link, or follow the
  same tutorial or framework conventions. Different package versions can share most of their
  code. Any of these can make one tool error recur across groups, and then the true bound is
  wider than the stated one.
- **Partly handled by the rule.** Exact duplicates and declared forks are excluded (criterion 2).

## Population

The rule samples **popular, maintained, open-source Python web applications on GitHub** that
use Django, Flask or FastAPI and declare it as a repository topic. Star-ranked selection favours
mature, well-documented projects. Results describe that population and say nothing on their own
about private, in-house or less popular applications. Projects without a framework topic aren't
reachable through the search, which is a known gap.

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

1. **An application.** Its README mainly tells the reader how to run, deploy or host the system
   (installation as a service, configuration, starting a server). A README that mainly tells the
   reader how to install it as a dependency and import it means a library, framework or plugin.
   Templates, cookiecutters, tutorials, course code and deliberately vulnerable demos are
   excluded whatever their README says. Platforms such as Sentry or Superset count as
   applications under this test. **If the README doesn't settle it, the candidate is excluded as
   "ambiguous application status".** Exclusion is the tie-break, so the decision never has to
   be argued.
2. **Not already pinned and not a duplicate.** Excluded if the repository, its declared fork
   parent, or a repository whose README says it is a copy or mirror is already in
   `projects.yaml`.
3. **An OSI-approved licence** file (SPDX-identifiable) at the chosen commit.
4. **A chosen commit, active at the cutoff.** The commit is the last one on the default branch
   strictly before **2021-06-01 00:00 UTC**, by committer date. It must be no more than 365 days
   before the cutoff, so that projects abandoned years earlier aren't pinned at their last
   breath. Otherwise the reason is "no commit before cutoff" or "inactive at cutoff".
5. **At least 10 exact pins** in its production dependency file (defined below). Exact means
   `==` in a requirements file, or any locked version in a lockfile. Ten is a pragmatic minimum,
   chosen so a project has enough dependency surface to produce several alerts. It's arbitrary
   but fixed: it was set before selection and won't be changed because of results.
6. **Installs** under the procedure below.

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

### Installing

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
3. **Success** is `pip install` exiting 0. The version that succeeded is recorded and becomes
   the project's `python` in `projects.yaml`. If all three versions fail, the reason is "does not
   install", with the last error line.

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
- decision (`included` or `excluded`) and the criterion that decided it, with the exclusion reason
- chosen commit and its committer date, and the cutoff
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
