# Selection runs

One section per search snapshot, newest first. Every decision is in `log.yaml`.

- [Search snapshot 2026-12-31](#search-snapshot-2026-12-31): rule version 5, 25 projects, held-out
- [Search snapshot 2026-12-30](#search-snapshot-2026-12-30): rule version 4, 25 projects, held-out until v1.0.0-rc.2, now tuning
- [Search snapshot 2026-11-30](#search-snapshot-2026-11-30): rule version 3, 25 projects, now tuning

# Search snapshot 2026-12-31

Rule: `SELECTION.md` version 5 (tag `selection-v5`). Search responses: `search-2026-12-31/`.

## Result

**25 projects included**, the fixed stopping point. The run stopped at interleaved position 1,863,
so the lists didn't run out: they hold 3,000 results and 2,704 different repositories. The last
rank handled was django 695, flask 695 and fastapi 694. The set is closed: nothing is added or
replaced, whatever turns out about a project.

The included projects are in `projects.yaml` with `selection: rule-v5` and `role: held-out`. In search order:

51bitquant/howtrader, kiwitcms/kiwitcms, TencentBlueKing/bk-sops, psincraian/pepy, ristekoss/susunjadwal-backend, Azure-Samples/chat-with-your-data-solution-accelerator, thinkany-ai/rag-search, nsupdate-info/nsupdate.info, logamee/lin-cms-flask, freelawproject/courtlistener, kreneskyp/ix, vas3k/vas3k.club, aledipa/Free-GPT4-WEB-API, adithya-s-k/marker-api, RansomLook/RansomLook, codefuse-ai/ModelCache, vulnerability-lookup/vulnerability-lookup, laike9m/Python-Type-Challenges, mimo-x/Code-Review-GPT-Gitlab, baoliay2008/lccn_predictor, felipeall/resumeio-to-pdf, wujunwei928/parse-video-py, TsinghuaDatabaseGroup/DB-GPT, SkyCascade/SkyLearn, video-db/StreamRAG.

## Funnel

1,863 candidates were decided. Each is counted at the first criterion it failed, under the list where it
came first.

| Criterion | Reason | django | flask | fastapi | Total |
| --- | --- | --- | --- | --- | --- |
| 1 | inactive at cutoff | 142 | 206 | 18 | 366 |
| 1 | no commit before cutoff | 38 | 138 | 383 | 559 |
| 2 | ambiguous application status | 134 | 118 | 57 | 309 |
| 2 | not an application | 181 | 131 | 72 | 384 |
| 3 | already pinned or duplicate | 34 | 14 | 5 | 53 |
| 3 | already used | 2 | 1 | 0 | 3 |
| 4 | no OSI licence | 7 | 21 | 11 | 39 |
| 5 | fewer than 10 exact pins | 10 | 28 | 11 | 49 |
| 5 | no production dependency file | 24 | 20 | 14 | 58 |
| 6 | dependencies do not install | 11 | 5 | 2 | 18 |
|  | **included** | 8 | 9 | 8 | 25 |
|  | **handled** | 591 | 691 | 581 | 1,863 |

Version 4 had decided 1,018 of these candidates the day before. None of the 25 is among them: the first
one included is at position 1,041.

## How the run went

- **Search.** Run once on 31 December 2026, 14:47 to 14:50 UTC. Each list returned the full 1,000 results. The
  least starred result has 430 (django), 315 (flask) and 436 (fastapi) stars. The snapshot was committed
  before any candidate was handled, and published with the results.
- **Run.** 14:51 to 18:43 UTC, with one stop and no correction entry. The rule, the scripts and `used.yaml`
  match the tag.
- **The stop.** At position 1,439, AnasAboreeda/Penetration-Testing-Study-Notes, the malware protection of
  the Mac that ran the selection removed a security testing script from the clone while the application test
  was reading it. The runner stopped without a decision, and stopped the same way when resumed. The unchanged
  runner then decided that one candidate in a Linux container without network access: excluded, "ambiguous
  application status". The run went on from there on the Mac. No other clone had lost a file, checked after
  the stop and again at the end.
- **Cloning ahead.** A small helper outside this repository prepared clones shortly before the runner reached
  them. Where the version 4 run had cloned a candidate, it copied that git data and fetched the default branch
  again; otherwise it used the runner's own `clone()`. It decided nothing.
- No decision used any tool's output.

## Known errors and limits

- **Two licences are wrong in the log.** TencentBlueKing/bk-sops is logged as BSD-3-Clause and
  logamee/lin-cms-flask as ISC. Both are MIT: their licence files also hold third-party licences, and the
  script took one of those. MIT passes criterion 4 too, so no decision changes. `projects.yaml` says MIT.
- **System libraries and old pins.** 18 candidates failed to install. Archery failed on python-ldap and Verbi
  on PyAudio, which need system packages the rule doesn't add. Others pin versions that pip couldn't find or
  that conflict with each other. The log keeps only pip's last line, which often doesn't give the cause.
- **The application test** still lets in some projects that aren't applications (`SELECTION.md`, criterion 2).
  The audit sample measures how many.

## Audit sample

40 criterion-2 decisions, 20 the application test included and 20 it excluded, drawn with seed 20261231 by
`scripts/audit_sample.py` from 212 inclusions and 652 exclusions. The candidates drawn for the two earlier
audits were left out first. The sample is in `audit-2026-12-31.yaml`.

**It hasn't been judged yet.** The session that ran the selection can't be the judge. The verdicts can't
change a decision.

# Search snapshot 2026-12-30

Rule: `SELECTION.md` version 4 (tag `selection-v4`). Search responses: `search-2026-12-30/`.

## Result

**25 projects included**, the fixed stopping point. The run stopped at interleaved position 1,018,
so the lists didn't run out: they hold 3,000 results and 2,703 different repositories. The last
rank handled was django 383, flask 383 and fastapi 382. The set is closed: nothing is added or
replaced, whatever turns out about a project.

The included projects are in `projects.yaml` with `selection: rule-v4`. They were `role: held-out`
until the results of v1.0.0-rc.2 were published. In search order:

nl8590687/ASRT_SpeechRecognition, xhongc/music-tag-web, vastsa/FileCodeBox, xlang-ai/OpenAgents, plastic-labs/honcho, KoboldAI/KoboldAI-Client, WebODM/WebODM, qodo-ai/qodo-cover, FuzzyGrim/Yamtrack, yoheinakajima/instagraph, tiny-pilot/tinypilot, swirlai/swirl-search, rafalp/Misago, fabston/TradingView-Webhook-Bot, Cloud-CV/EvalAI, endurain-project/endurain, Qexo/Qexo, dot-agent/nextpy, mwmbl/mwmbl, zoffline/zwift-offline, mozilla/pontoon, Open-Source-Legal/OpenContracts, charent/ChatLM-mini-Chinese, claffin/cloudproxy, qzq1111/flask-restful-example.

## Funnel

1,018 candidates were decided. Each is counted at the first criterion it failed, under the list where it
came first.

| Criterion | Reason | django | flask | fastapi | Total |
| --- | --- | --- | --- | --- | --- |
| 1 | inactive at cutoff | 51 | 89 | 11 | 151 |
| 1 | no commit before cutoff | 26 | 79 | 195 | 300 |
| 2 | ambiguous application status | 82 | 74 | 32 | 188 |
| 2 | not an application | 102 | 80 | 48 | 230 |
| 3 | already pinned or duplicate | 22 | 7 | 0 | 29 |
| 3 | already used | 2 | 0 | 0 | 2 |
| 4 | no OSI licence | 4 | 11 | 4 | 19 |
| 5 | fewer than 10 exact pins | 5 | 18 | 7 | 30 |
| 5 | no production dependency file | 15 | 11 | 11 | 37 |
| 6 | dependencies do not install | 5 | 2 | 0 | 7 |
|  | **included** | 10 | 8 | 7 | 25 |
| | **handled** | 324 | 379 | 315 | 1018 |

Version 3 had decided 781 of these candidates at their 2021 commits. Of the 25 included, 20 were
excluded by version 3 and 5 are new.

## How the run went

- **Search.** Run once on 30 December 2026, 12:38 to 12:41 UTC. Each list returned the full 1,000
  results, and no page was marked incomplete. GitHub counted 2,992 matches for django, 2,354 for flask and
  3,112 for fastapi, so repositories below the thousandth place couldn't be reached. The least starred
  result has 429, 315 and 437 stars. The snapshot was committed and pushed before any candidate was handled.
- **Run.** One uninterrupted run, 12:42 to 15:26 UTC, with no runner fault and no correction entry. The
  rule, the scripts and `used.yaml` match the tag.
- **Cloning ahead.** To save time, a small helper outside this repository cloned candidates shortly before
  the runner reached them, using the runner's own `clone()`. It decided nothing. Some clones were made for
  candidates after the stopping point; those were never decided and aren't in the log.
- No decision used any tool's output.

## Known errors and limits

- **qodo-ai/qodo-cover is a command-line tool, not a web application.** The application test matched a small
  FastAPI app in `templated_tests/`, an example the tool is tested on. The rule decides it, so it stays,
  marked `framework: none`. There may be other errors of this kind; the audit sample measures them.
- **System libraries.** Seven candidates failed to install. Three (jumpserver, Archery, quay) failed at
  least once on python-ldap, which needs system headers the image lacks and the rule doesn't add.
  flask-video-streaming pins `pkg-resources==0.0.0`, which doesn't exist on PyPI. The log keeps only pip's
  last line, which doesn't give the cause for openedx-platform, OpsManage and GeoNode.
- **Licences outside the rule's list.** pgadmin4 (PostgreSQL licence) is excluded as "no OSI licence",
  because the script only knows the licences that `SELECTION.md` lists.

## Audit sample

40 criterion-2 decisions, 20 the application test included and 20 it excluded, drawn with seed 20261230 by
`scripts/audit_sample.py` from 134 inclusions and 399 exclusions. The candidates judged in the version 3
audit were left out first. The sample is in `audit-2026-12-30.yaml`.

It was judged on 31 December 2026 by an AI agent session that didn't run the selection. It got the addresses
and commits in random order, without the test's decisions, and answered from the READMEs and file lists. The
vexproof plugin's tool descriptions were visible in that session; it reports using none of its tools. Verdicts
and reasons are in the file. No decision in `log.yaml` changed.

The judge could answer "unsure". How to count that was fixed before judging: as a disagreement, with the
figures without the unsure answers beside it.

**The test disagreed with the judge, or the judge was unsure, on 9 of 40 (22.5%; exact 95% interval 10.8% to
38.5%).** Without the 2 unsure answers it is 7 of 38 (18.4%; 7.7% to 34.3%).

| Stratum | Population | Disagree or unsure | Exact 95% interval | Without unsure |
| --- | --- | --- | --- | --- |
| Included by the test | 134 | 7 of 20 | 15.4% to 59.2% | 5 of 18 (9.7% to 53.5%) |
| Excluded by the test | 399 | 2 of 20 | 1.2% to 31.7% | 2 of 20 (1.2% to 31.7%) |

**Weighted by stratum size, the estimated error is 16.3%**, or 14.5% without the unsure answers.

- **Included, judged not an application:** charent/ChatLM-mini-Chinese (model training; its API script is a
  demo), dot-agent/nextpy (a framework), riffusion/riffusion-hobby (a library), twtrubiks/docker-tutorial (a
  tutorial) and Alfredredbird/tookie-osint (a terminal tool).
- **Included, unsure:** zhaoyingjun/chatbot and kaixindelele/ChatPaper.
- **Excluded, judged an application:** ansible-community/ara and srbhr/Resume-Matcher.

ChatLM-mini-Chinese and nextpy are among the 25 included projects. They stay, as qodo-cover does, because the
audit never changes a decision.

# Search snapshot 2026-11-30

Rule: `SELECTION.md` version 3 (tag `selection-v3`). Search responses:
`search-2026-11-30/`. Every decision is in `log.yaml`.

## Result

**25 projects included** (the cap is 30). All three lists ran out at interleaved position
800: 900 results, with repositories that appeared in more than one list
handled once. The included projects are in `projects.yaml` with `selection: rule-v3` and
`role: held-out`.

paperless-ngx/paperless-ngx, PostHog/posthog, sissbruecker/linkding, inventree/InvenTree, simple-login/app, liangliangyy/DjangoBlog, Python3WebSpider/ProxyPool, DefectDojo/django-DefectDojo, mediacms-io/mediacms, GreaterWMS/GreaterWMS, nyaadevs/nyaa, pinry/pinry, milesmcc/shynet, momosecurity/aswan, opencve/opencve, alerta/alerta, bookwyrm-social/bookwyrm, meeb/tubesync, indico/indico, Django-CRM/Django-CRM, awolfly9/IPProxyTool, photonixapp/photonix, mozilla/fx-private-relay, etesync/server, openapi-generators/openapi-python-client.

## Funnel

800 candidates were decided under version 3. Each is counted at the first criterion it failed.

| Criterion | Reason | Candidates |
| --- | --- | --- |
| 1 | inactive at cutoff | 62 |
| 1 | no commit before cutoff | 361 |
| 2 | ambiguous application status | 141 |
| 2 | not an application | 150 |
| 3 | already pinned or duplicate | 7 |
| 4 | no OSI licence | 10 |
| 5 | fewer than 10 exact pins | 15 |
| 5 | no production dependency file | 18 |
| 6 | dependencies do not install | 11 |
| | **included** | **25** |

| List | Handled | Included | Last rank handled |
| --- | --- | --- | --- |
| django | 259 | 18 | 300 |
| flask | 291 | 6 | 300 |
| fastapi | 250 | 1 | 300 |

## How the run went

The log keeps every entry. Corrections are appended, and the last entry per candidate counts.

1. **Version 2 run, paused at 105 candidates (107 entries, none included).** All four
   candidates that reached criterion 6 failed to install. Three of those failures came from the
   environment: today's toolchain and an arm64 host. Version 3 changed the install image and
   platform, and every candidate was decided again.
2. **Read-only install (runner bug).** The checkout was mounted read-only, which blocked editable
   VCS installs (WebODM). The runner now installs from a copy inside the container. The five
   install failures decided before the fix were decided again as corrections; no outcome
   changed.
3. **Python version from an Alpine tag (runner bug).** `python:3-alpine3.12` was read as Python
   3.12. Of the 36 candidates that reached criterion 6, only shynet was affected. It was decided
   again as a correction and is now included.
4. **Clone retries.** A transient network fault stopped the run once without a decision. Clones
   are now retried.

6 correction entries in total. No decision depended on any tool's output.

## Known errors and limits

- **openapi-python-client is a CLI tool, not a web application.** The application test took its
  `app = typer.Typer()` for a web entry point. Version 3 decides it, so it stays, marked
  `framework: none`. The audit sample (`SELECTION.md`, "Auditability") measures this kind of
  error. A later version could stop counting CLI app objects for a new snapshot.
- **System libraries.** Four candidates (Archery, IntelOwl, OpsManage, adminset) failed because
  python-ldap needs system headers the base image lacks. Three more (quay, GeoNode, WebODM on
  Python 3.7 and 3.8) failed in a build step whose cause wasn't examined. The rule forbids
  installing system packages, so applications that integrate LDAP and similar libraries are
  under-represented.
- **The FastAPI list gave one project.** Most FastAPI repositories were created after the 2021
  cutoff, so they failed criterion 1.

## Audit sample

40 criterion-2 decisions, 20 the application test included and 20 it excluded, drawn with seed
20261130 by `scripts/audit_sample.py` and judged by hand by Curation, who didn't run the
selection. Verdicts and notes are in `audit-2026-11-30.yaml`. No decision in `log.yaml` changed.

**The test disagreed with the judge on 5 of 40 (12.5%; exact 95% interval 4.2% to 26.8%).**

| Stratum | Population | Disagree | Exact 95% interval |
| --- | --- | --- | --- |
| Included by the test | 86 | 5 of 20 | 8.7% to 49.1% |
| Excluded by the test | 291 | 0 of 20 | 0% to 16.8% |

The sample takes 20 from each stratum, so 12.5% isn't the rate over all 377 decisions.
**Weighted by stratum size, the estimated error is (86/377)×(5/20) + (291/377)×(0/20) ≈ 5.7%.** Every disagreement is an inclusion of something that
isn't a web application, matched by an entry point that isn't the repository's own service:

- codingforentrepreneurs/eCommerce: a course's lecture code;
- Asabeneh/30-Days-Of-Python: a course; the `app.py` is one lesson's exercise;
- DropsDevopsOrg/ECommerceCrawlers: a collection of crawler exercises;
- stephenmcd/mezzanine: a CMS framework; the `wsgi.py` is in its project template;
- openapi-python-client: a CLI tool (`typer.Typer()`), already listed under "Known errors".

Only openapi-python-client was finally included. The other four failed criterion 4 or 5. A
later version of the rule could look at entry points in templates and course folders, and at
non-web app objects, for a new snapshot.

## Still to do

- Settings modules, workloads and labels for the new held-out projects, written by Curation
  under `HELD-OUT.md`.
