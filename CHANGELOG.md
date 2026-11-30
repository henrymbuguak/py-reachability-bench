# Changelog

## Unreleased

### Added

- `projects.yaml`: 17 pinned projects, 4 tuning (shop, justdjango, healthchecks, babybuddy) and
  13 held-out, plus 5 candidates left out, with reasons.
- `scripts/check_projects.py`: schema and pin checks, optionally against local clones.
- `SELECTION.md`: the rule for choosing new held-out projects, version 1, approved and frozen
  on 30 November 2026 (tag `selection-v1`).
- `scripts/classify_application.py`: the mechanical application test (criterion 2 of
  `SELECTION.md`). On known cases it includes 17 of 17 applications and excludes 5 of 5
  non-applications and 19 of 20 web libraries.
- `HELD-OUT.md`: roles, sealing and hash commitments for held-out material.
- `scripts/select_projects.py`: runs `SELECTION.md` version 1 end to end, resumable, with
  dependency installs in the official `python:<minor>` Docker images.

### Changed

- djangogirls and netbox move to tuning: rules were written because they were blocked (both
  dropped before publication). 11 projects remain held out.
- Each project records `selection` (`hand` or `rule-v1`); hand-picked projects are a separate
  tier and never make the headline held-out figure.
