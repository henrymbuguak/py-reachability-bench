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

## Seal 2, 2026-12-31

- **Covers**: workloads, import-sweep settings and recorded observations. No labels: they are written
  after the evaluation run, and sealed separately (`HELD-OUT.md`, "The order: seal, run, label, score").
- **Sealed repository commit** (`py-reachability-bench-sealed`): `7514dc47e41083d17c2db8d3ce89382cc87a5712`
- **SHA-256 of `git archive --format=tar <commit>`**:
  `84241282d391a69f5c28dd35c0b144955bac12329ab9a56c8a2437cb106be1d4`, the same from two separate fresh
  clones, with git 2.54.0 (Apple Git-157).
- **Checked against** this repository at `714a575b160f83c6be8c89609543b4ab5c2295f9`.
- **OSV snapshot**: `labels/osv-snapshot-2026-12-30.yaml`, 30 December 2026, SHA-256
  `2210721ec864cd35cc003c09b4ed6a7d6bb268140ecd948e3961bf84c84ab796`, with a permanent copy in the release
  `osv-pypi-2026-12-30`.
- **Projects covered: 25**, all chosen by rule (`selection: rule-v4`), each with a sweep and a workload:
  asrt_speechrecognition, music-tag-web, filecodebox, openagents, honcho, koboldai-client,
  webodm, qodo-cover, yamtrack, instagraph, tinypilot, swirl-search, misago,
  tradingview-webhook-bot, evalai, endurain, qexo, nextpy, mwmbl, zwift-offline, pontoon,
  opencontracts, chatlm-mini-chinese, cloudproxy, flask-restful-example.
- **Projects with no run-time check: none.**
- **Labels for these projects: none.** The commit also holds the 36 projects of seal 1 with their labels;
  this seal doesn't cover them.
- **Third-party files**: the sealed repository's `THIRD-PARTY-NOTICES.md` lists them with their licences.
  Three data files are not included; `workloads/data/fetch.py` there downloads them and checks their
  SHA-256.

## Evaluation run on seal 2: vexproof v1.0.0-rc.2, 2026-12-31

- **Tool**: [vexproof](https://github.com/henrymbuguak/vexproof) `v1.0.0-rc.2`, commit
  `28058d41b2bd3b73db82dcdd726f034c494780b7`.
- **Command**, run once from the vexproof checkout:

  ```bash
  caffeinate -i uv run --frozen vexproof bench-run ../py-reachability-bench --release --osv-snapshot ../py-reachability-bench/labels/osv-snapshot-2026-12-30.yaml --output ../out.json
  ```

- **Seal used**: Seal 2, with this repository at `714a575b160f83c6be8c89609543b4ab5c2295f9`. The tool was
  given nothing from the sealed repository.
- **OSV snapshot**: `labels/osv-snapshot-2026-12-30.yaml`, 30 December 2026, SHA-256
  `2210721ec864cd35cc003c09b4ed6a7d6bb268140ecd948e3961bf84c84ab796`.
- **SHA-256 of the complete output**:
  `7161186938f62759a80f49705089e601a5af93743c4e33bfb92a94a70c2d9c45`.
- The output stays with Release evaluation until the results are published.

## Alert list for the vexproof v1.0.0-rc.2 run on seal 2, 2026-12-31

- **SHA-256 of the complete output it belongs to**:
  `7161186938f62759a80f49705089e601a5af93743c4e33bfb92a94a70c2d9c45`.
- **SHA-256 of the list**: `9cdabd39979bf73960fcdd5ce69a3132cab2d83d2ec4af2a301359298e4defc5`.
- **SHA-256 of the key**: `56e5be580c8c93b98910686ab95589c71af067da353800d139d131097566eb50`.

## Seal 3, 2026-12-31

The labels of the alert list above, written under `HELD-OUT.md` step 4 without knowing which alerts are
scored.

- **Sealed commit**: `009eb24ac3d8e2158afa2445f9a7a1fd5849bab2` in the private repository
  `py-reachability-bench-sealed`.
- **SHA-256 of its archive** (`git archive --format=tar <commit>`):
  `cc6557b125ae31f8b30b3414c72975f4ca564ac128cc90c1ef3fe764cd503961`.
- **List labelled**: the one with SHA-256
  `9cdabd39979bf73960fcdd5ce69a3132cab2d83d2ec4af2a301359298e4defc5`, whole: 422 alerts in 23 of seal 2's
  25 projects. The other two have no alert on it.
- **Each label has a second method**: a second reader who was not shown the first label. A disagreement
  makes the label unknown.
- **Run checks: 121.** They cover every reachable label, every label about native code, and a random
  sample of at least 10% of the others per project, drawn with a recorded seed before any check ran.
- **OSV snapshot**: `labels/osv-snapshot-2026-12-30.yaml`, 30 December 2026, SHA-256
  `2210721ec864cd35cc003c09b4ed6a7d6bb268140ecd948e3961bf84c84ab796`.
- **Seal 2's workloads and observations are unchanged.** Observations made for the run checks are beside
  them.
- **Tool check**: no vexproof plugin, skill, MCP server or command was available to the labelling session
  or to its ten second readers.
- **Known gap**: one workload of seal 2 left part of its application unexercised. It stays as sealed, and
  the commit records it.

## Seal 4, 2027-01-01

- **Covers**: workloads, import-sweep settings and recorded observations. No labels: they are written
  after the evaluation run, and sealed separately (`HELD-OUT.md`, "The order: seal, run, label, score").
- **Sealed repository commit** (`py-reachability-bench-sealed`): `6b4988c099af9132796779a0cd92968ea396ca34`
- **SHA-256 of `git archive --format=tar <commit>`**:
  `0bee6bfbfc6469b7f5a05a9f7c6963a4fe8f7257276ecae6af4e0c1fa83eb8f2`, the same from two separate fresh
  clones, with git 2.54.0 (Apple Git-157).
- **Checked against** this repository at `7ee0c8a85d320717781d76a3be03291953e4878b`.
- **OSV snapshot**: `labels/osv-snapshot-2026-12-31.yaml`, 31 December 2026, SHA-256
  `e54b4366ff724d38c60d970bf9638ae0609af534bbdabd0c0374e60ed35d9b4a`, with a permanent copy in the release
  `osv-pypi-2026-12-31`.
- **Projects covered: 25**, all chosen by rule (`selection: rule-v5`), each with a sweep and a workload:
  howtrader, kiwitcms, bk-sops, pepy, susunjadwal-backend, chat-with-your-data-solution-accelerator,
  rag-search, nsupdate.info, lin-cms-flask, courtlistener, ix, vas3k.club, free-gpt4-web-api,
  marker-api, ransomlook, modelcache, vulnerability-lookup, python-type-challenges,
  code-review-gpt-gitlab, lccn_predictor, resumeio-to-pdf, parse-video-py, db-gpt, skylearn, streamrag.
- **Projects with no run-time check: none.**
- **Labels for these projects: none.** The commit also holds the projects of seals 1 to 3; this seal
  doesn't cover them.
- **Known gaps**: some workloads leave part of their application unexercised. The sealed commit records which.
- **Third-party files**: the sealed repository's `THIRD-PARTY-NOTICES.md` lists them with their licences.
  Some data files are not included; `workloads/data/fetch.py` there downloads them and checks their
  SHA-256.

## Evaluation run on seal 4: vexproof v1.0.0-rc.3, 2027-01-01

- **Tool**: [vexproof](https://github.com/henrymbuguak/vexproof) `v1.0.0-rc.3`, commit
  `de0b8479a1016b637c00984f1d8674ea47d8bd39`.
- **Command**, run once from the vexproof checkout:

  ```bash
  caffeinate -i uv run --frozen vexproof bench-run ../py-reachability-bench --release --osv-snapshot ../py-reachability-bench/labels/osv-snapshot-2026-12-31.yaml --output ../out.json
  ```

- **Seal used**: Seal 4, with this repository at `9f3c88320268d56cc76389a8af6ed691db59773f`. The tool was
  given nothing from the sealed repository.
- **OSV snapshot**: `labels/osv-snapshot-2026-12-31.yaml`, 31 December 2026, SHA-256
  `e54b4366ff724d38c60d970bf9638ae0609af534bbdabd0c0374e60ed35d9b4a`.
- **SHA-256 of the complete output**:
  `28493aaa5e7f29b6c39ec9b97f1d685d0013d686d33c3fed00a385d2903340d8`.
- The output stays with Release evaluation until the results are published.

## Alert list for the vexproof v1.0.0-rc.3 run on seal 4, 2027-01-01

- **SHA-256 of the complete output it belongs to**:
  `28493aaa5e7f29b6c39ec9b97f1d685d0013d686d33c3fed00a385d2903340d8`.
- **SHA-256 of the list**: `dc5b3e189b8c7e7911303d1a0224bbf9b4624112b71cb9f2d3d2c065a9354cb9`.
- **SHA-256 of the key**: `eda94e18ac6c8d1d8abd21e3f439b76985440bc0becb2261248e3f5dea81d5b0`.
