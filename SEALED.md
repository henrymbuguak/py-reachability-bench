# Sealed held-out sets

One entry per seal (`HELD-OUT.md`, "Sealing"). An entry is never edited; a correction is a new seal.

## Seal 1, 2026-12-30

- **Sealed repository commit** (`py-reachability-bench-sealed`): `8f0b7ae39dd3e875093ffd49e9aed0f09d501ec5`
- **SHA-256 of `git archive --format=tar <commit>`**:
  `38844833add1148d428ccdfd8b1f6f52b9d5658326ba170ee5ed209e9e3c82ae`, the same from two separate fresh
  clones, with git 2.54.0 (Apple Git-157).
- **Checked against** this repository at `a028309258a1aa0b32275593a7893fde5b8d81c0`, with the OSV
  snapshot of 2026-12-02.
- **Projects covered: 36**, each with a sweep, a workload and labels.
  - Chosen by rule (`selection: rule-v3`), 25: paperless-ngx, posthog, linkding, inventree,
    simple-login-app, djangoblog, proxypool, django-defectdojo, mediacms, greaterwms, nyaa, pinry, aswan,
    opencve, alerta, bookwyrm, tubesync, indico, django-crm, ipproxytool, photonix, fx-private-relay,
    etesync-server, openapi-python-client, shynet.
  - Picked by hand (`selection: hand`), 11: fastapi-realworld, saleor, kitsune, readthedocs,
    djangoproject.com, ralph, djangopackages, flaskbb, dispatch, redash, ctfd.
- **Projects with no labels: none.**
- **Labels: 5,474** (3,800 on the rule-chosen projects, 1,674 on the hand-picked ones). Every label has a
  second method.
- **Run checks: 2,609.** Required run checks missing: 0. Run checks that did not agree: 14; those labels
  are `unknown`.
- **Third-party files**: the sealed repository's `THIRD-PARTY-NOTICES.md` lists them with their licences.
  Two data files with no known licence are not included; `workloads/data/fetch.py` there downloads them
  and checks their SHA-256.
