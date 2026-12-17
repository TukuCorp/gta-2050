# 0024. PyPI Trusted Publishing workflow

Date: 2026-11-27

## Status

Accepted. Trigger timing amended by ADR 0026: the trigger switches at the v0.1.0 release, not at go-public.

## Context

Milestone M6 (#42) publishes `gta-2030` to PyPI. Storing a long-lived `PYPI_API_TOKEN` in repository secrets creates a credential that can leak or drift across repos when the public `TukuCorp/gta-2030` repository is created at launch (DEC-026). PyPI Trusted Publishing uses short-lived OpenID Connect (OIDC) tokens scoped to a specific GitHub repository, workflow file, and deployment environment.

Adding `pypa/gh-action-pypi-publish`, `actions/upload-artifact`, and `actions/download-artifact` adds third-party CI tools under ADR 0008, so each action needs an ADR entry and a 40-character commit SHA pin at least two weeks old.

## Decision

Add `.github/workflows/publish.yml` with two jobs:

- `build` checks out the tree, installs `hatchling==1.33.0` and its transitive dependencies with `--require-hashes -r requirements-build.txt` (compiled from `requirements-build.in` with `uv pip compile --universal --generate-hashes --python-version 3.11 --exclude-newer 2026-11-13`), builds the sdist and wheel, and uploads `dist/` via `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (v7.0.2, published 2026-10-07).
- `publish` runs in the `pypi` environment with `permissions: id-token: write`, downloads `dist/` via `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333` (v8.0.2, published 2026-10-07), and uploads via `pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086` (v1.14.3, published 2026-10-20).

Two defaults stay revisitable by Tung at launch:

- **Trigger:** the workflow runs on `workflow_dispatch` only until the public repository exists and PyPI OIDC is registered. Switch to `release: types: [published]` at launch.
- **Protected environment:** Tung creates the `pypi` environment in GitHub settings with himself as required reviewer, and registers the Trusted Publisher on PyPI for `TukuCorp/gta-2030`, workflow `publish.yml`, environment `pypi`.

## Consequences

- No PyPI API token is stored in GitHub secrets.
- Separating `build` and `publish` keeps `id-token: write` off the build step.
- `tests/test_publish_workflow.py` checks that `publish.yml` stays dispatch-only, targets the `pypi` environment with `id-token: write`, pins every action to a 40-character commit SHA, and contains no token secrets.
