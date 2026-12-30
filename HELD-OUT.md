# Held-out projects: who makes their material, and how it is sealed

Held-out results are only worth something if nobody who builds a tool has seen the material
they're scored on. This file sets out who may see what, and how held-out material is fixed in
advance so it can't be adjusted after results are known.

## Roles

| Role | Does | May see | Never sees |
| --- | --- | --- | --- |
| **Development** | Builds and tunes tools: rules, prompts, tool descriptions | Everything for tuning projects; for held-out projects, only their pins in `projects.yaml` and published release results | Held-out workloads, sweeps, labels and code; the alert list; tool output on held-out projects before release |
| **Curation** | Writes held-out workloads, import-sweep settings and advisory labels; confirms labels by a second method; judges the application-test audit sample | This repository, the sealed repository, the held-out projects' code, the alert list | Any tool's source, rules or prompts; any tool's output on held-out projects; before the results are published, which alerts on the list are scored |
| **Release evaluation** | Runs each tool on the held-out set with one command, once per release; publishes the hash of the output; draws the alert list; scores; publishes the results unchanged | The sealed commits named for the release | The labels, or any draft of them, before they are sealed |

Running the selection rule (`SELECTION.md`) is mechanical and reads no tool output, so either
Development or Curation may run it. The audit sample is always judged by Curation.

People in different roles may be different people, or separate AI agent sessions. A Curation
session is started in its own working folder with only this repository and the sealed
repository available, never the tool's repository. Its notes stay in the sealed repository.
A Development session never opens the sealed repository. Curation's own quality checks are
limited to whether the harness works: the workload runs, the application starts, and coverage.
Tool output is never one of those checks. A Release evaluation session is separate from both, and
tells neither of them anything about the output before the results are published.

## The order: seal, run, label, score

This order applies from the set chosen under `SELECTION.md` version 4. Seal 1 was made in the old
order: its labels were written and sealed before the tool ran.

**Why it changed.** A tool's output is now fixed before any label exists, so no label can reach it.
And Curation can't favour or avoid the alerts that decide the score, because it doesn't know which
they are.

1. **Curation writes and seals the workloads and observations, without labels.** The seal covers the
   workloads, the import-sweep settings and the recorded observations of every project in the set.
   No label, draft label or list of advisories to label exists yet.
   - **The OSV snapshot is fixed no later than this seal**, because its date decides which alerts
     exist. It is recorded in a file under `labels/` with its date and SHA-256, a permanent copy is
     published, and the seal's entry in `SEALED.md` names it. The evaluation run and the labels
     both use that snapshot, and it isn't changed afterwards.
2. **The evaluation runs once, and the hash of its unscored output is published.** Release evaluation
   runs each tool with one command and adds the run to `SEALED.md`: the date, the tool's version and
   commit, the command, the seal from step 1 and the SHA-256 of the complete output. The output
   itself stays with Release evaluation.
   - The tool is given nothing from the sealed commit. It reads the pins in `projects.yaml`, the
     projects' own code, public package files and the OSV snapshot named in the seal. Running and
     scoring are separate commands, and only scoring reads the observations.
   - If the run breaks because of the machine or the network, what it wrote is kept and its hash is
     published too, with the reason, before a second attempt. A fault in the tool isn't a reason to
     run again: the output stands as it is.
3. **Curation is given a list of alerts in random order.** Release evaluation makes the list from the
   alerts that will be scored and **as many others**, drawn at random from the remaining alerts on
   the same projects. Every alert comes from the OSV snapshot named in the first seal.
   - Each line holds only the project, the package, its version and the advisory. Nothing in the
     list, its order or the message that comes with it says that some alerts are scored, others not,
     or which tool said what about any of them.
   - The list is put in the sealed repository, never in a public issue or pull request.
   - A separate key says which alerts are scored, and holds the random seed. Release evaluation keeps
     it, and publishes the SHA-256 of the list and of the key in `SEALED.md` before labelling starts.
   - If there are fewer others than scored alerts, all of them are used. That is said when the
     results are published, not to Curation.
4. **Curation labels the whole list, then seals the labels.** It doesn't ask which alerts are scored
   and doesn't guess. Every alert on the list gets a label and a second method under the same rules
   (`labels/README.md`); `unknown` is allowed. The new seal contains step 1's workloads and
   observations unchanged. Observations made for a run check while labelling are added beside them.
5. **Only then is the result scored, and published unchanged.** Published together: the scored
   results, the tool's complete output, the alert list, its key, and the sealed content. Anyone can
   then check every hash and score it again. A label found to be wrong after this is corrected in a
   new seal, and the first result stays published beside the corrected one.

## Sealing

1. Held-out workloads, sweep settings, observations and labels are kept in a private repository,
   `py-reachability-bench-sealed`, until the release that uses them.
2. Curation **seals** by adding an entry to `SEALED.md` in this public repository, once for the
   workloads and observations (step 1) and once for the labels (step 4), with:
   - what the seal covers: workloads and observations, or labels;
   - the sealed repository's full commit SHA;
   - the SHA-256 of `git archive --format=tar <commit>`;
   - the OSV snapshot: its file under `labels/`, its date and its SHA-256, the same in both entries;
   - the date, and the held-out projects it covers.
3. Before each seal, the sealed content is checked for keys and other secrets, including inside
   recorded web addresses and error messages, and they are removed first.
4. The run and the scoring use exactly those commits. When the results are published, the sealed
   content is published too, so anyone can check it against the hashes and rerun the evaluation.
5. An entry is never edited. A correction makes a new seal, and results always name the seals they
   used. If workloads or observations have to be corrected after the run, the new seal says what
   changed and why, and the run isn't repeated.

Tuning projects' workloads and labels are public from the start, in this repository.

## After a release

Once a release's held-out results are published, Development may read them. From then on that
set has been seen, so its projects move to `role: tuning` (`why_tuning: results published in
<release>`). A later held-out figure comes from a new search snapshot under the current version
of the selection rule, which leaves out every project already pinned. So a held-out evaluation should be spent
only on releases that need a held-out figure.

## Rules for the next held-out set

These two rules were added on 30 December 2026, after seal 1. `README.md`, "How separate the labelling
was from the tools", says what went wrong without them.

1. **No tool under test where labels are written.** Before any labelling, Curation checks that no
   plugin, skill or MCP server of a tool under test is available in its session or to its second
   readers, and records that check.
2. **Messages only in public.** Development and Curation exchange messages only through public issues
   and pull requests in this repository. A harness report describes the fault without naming a
   held-out project or its workload. The alert list and its key pass between Release evaluation and
   Curation only as step 3 above says.

## Projects pinned before this file

The 13 held-out projects chosen by hand before `SELECTION.md` existed had their blocker lists
read in two feasibility passes. They're reported as a separate tier, never pooled with
rule-chosen projects. The headline held-out figure comes from rule-chosen projects only.
