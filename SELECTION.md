# How new projects are chosen

**Status: draft, not yet approved.** Nothing below has been run. Once it's approved it is
frozen. Any later change gets a dated entry under "Changes", and projects chosen under an earlier
version keep the version they were chosen under.

## Why there is a rule

Only projects nobody tuned on count toward the headline false-clear bound. With no clear
contradicted, the 95% upper bound for *n* independent groups is `1 - 0.05^(1/n)`: 5 groups give
45.1%, 60 give 4.9%, 150 give 2.0%. More held-out groups can only come from new projects. If
candidates are picked after looking at how a tool scores on them, the bound means nothing. So the
rule is written down first and applied mechanically, and every candidate it turns up is
recorded, included or not.

## Candidate source

1. Run one GitHub repository search, once, and save the raw result list in
   `selection/search-<date>.json`:
   `language:Python topic:<framework> stars:>=100 archived:false fork:false`
   for each of `django`, `flask` and `fastapi`, sorted by stars, first 300 results each.
2. Go through the list in that order. Don't add projects from memory or from elsewhere.

## Inclusion criteria

A candidate is included when all of these hold, checked in this order. The first one that fails
is recorded as the reason in `projects.yaml` under `excluded`:

1. **An application**, not a library, framework, plugin, template, tutorial or deliberately
   vulnerable demo. Judged from the README alone.
2. **An OSI-approved licence** file at the chosen commit.
3. **A chosen commit**: the last commit on the default branch before the cutoff (below).
4. **At least 10 exact pins** (`==`) in a production requirements file or lockfile at that
   commit, since exact pins are what scanners read.
5. **Installs in a container** from those pins, on the Python version the project states (or
   the oldest still installable). There are two attempts, and network faults are retried.
6. **Not already pinned**, at any commit, unless the second-cutoff rule below applies.

None of the criteria may look at a tool's output: no scan, alert count or clear count. Those are
measured only after a project is in.

## Cutoffs

Package versions matter more than project count, because groups are counted per package
version. Each included project is pinned at **2021-06-01** (the existing set's cutoff) or
**2023-06-01**, whichever comes first in its search order. Up to 20 projects may also be pinned
at the second cutoff, chosen in the same order, and both pins then count as one project for the
"3 whole projects held out" rule.

*Open choice: whether to use the second cutoff, and which date.*

## Stopping

Stop at **30 new included projects**, or when the search list is used up. Record the stopping
point.

## Keeping them held out

- Nobody reads a held-out project's code or import sweep to write a rule, prompt or tool
  description. Running tools on it and reading their reports is allowed.
- If that happens anyway, the project moves to `role: tuning` with `why_tuning`, for good,
  together with its groups. It never moves back.

## Changes

(none yet)
