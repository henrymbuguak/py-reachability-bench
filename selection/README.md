# Selection run: search snapshot 2026-11-30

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
