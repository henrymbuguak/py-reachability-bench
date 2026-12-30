# Held-out projects: who makes their material, and how it is sealed

Held-out results are only worth something if nobody who builds a tool has seen the material
they're scored on. This file sets out who may see what, and how held-out material is fixed in
advance so it can't be adjusted after results are known.

## Roles

| Role | Does | May see | Never sees |
| --- | --- | --- | --- |
| **Development** | Builds and tunes tools: rules, prompts, tool descriptions | Everything for tuning projects; for held-out projects, only their pins in `projects.yaml` and published release results | Held-out workloads, sweeps, labels and code; tool output on held-out projects before release |
| **Curation** | Writes held-out workloads, import-sweep settings and advisory labels; confirms labels by a second method; judges the application-test audit sample | This repository, the sealed repository, the held-out projects' code | Any tool's source, rules or prompts; any tool's output on held-out projects |
| **Release evaluation** | Runs each tool on the sealed held-out set with one command, once per release, and publishes the results unchanged | The sealed commit named for the release | — |

Running the selection rule (`SELECTION.md`) is mechanical and reads no tool output, so either
Development or Curation may run it. The audit sample is always judged by Curation.

People in different roles may be different people, or separate AI agent sessions. A Curation
session is started in its own working folder with only this repository and the sealed
repository available, never the tool's repository. Its notes stay in the sealed repository.
A Development session never opens the sealed repository. Curation's own quality checks are
limited to whether the harness works: the workload runs, the application starts, and coverage.
Tool output is never one of those checks.

## Sealing

1. Held-out workloads, sweep settings and labels are kept in a private repository,
   `py-reachability-bench-sealed`, until the release that uses them.
2. Before a release evaluation, Curation **seals** the set by adding an entry to `SEALED.md` in
   this public repository, with:
   - the sealed repository's full commit SHA;
   - the SHA-256 of `git archive --format=tar <commit>`;
   - the date, and the held-out projects it covers.
3. The release evaluation uses exactly that commit. When its results are published, the sealed
   content at that commit is published too, so anyone can check it against the hash and rerun
   the evaluation.
4. A sealed entry is never edited. A correction makes a new seal, and results always name the
   seal they used.

Tuning projects' workloads and labels are public from the start, in this repository.

## After a release

Once a release's held-out results are published, Development may read them. From then on that
set has been seen, so its projects move to `role: tuning` (`why_tuning: results published in
<release>`). A later held-out figure comes from a new search snapshot under the same selection
rule, which leaves out every project already pinned. So a held-out evaluation should be spent
only on releases that need a held-out figure.

## Rules for the next held-out set

These two rules were added on 30 December 2026, after seal 1. `README.md`, "How separate the labelling
was from the tools", says what went wrong without them.

1. **No tool under test where labels are written.** Before any labelling, Curation checks that no
   plugin, skill or MCP server of a tool under test is available in its session or to its second
   readers, and records that check.
2. **Messages only in public.** Development and Curation exchange messages only through public issues
   and pull requests in this repository. A harness report describes the fault without naming a
   held-out project or its workload.

## Projects pinned before this file

The 13 held-out projects chosen by hand before `SELECTION.md` existed had their blocker lists
read in two feasibility passes. They're reported as a separate tier, never pooled with
rule-chosen projects. The headline held-out figure comes from rule-chosen projects only.
