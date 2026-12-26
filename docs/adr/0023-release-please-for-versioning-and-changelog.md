# 0023. Release Please for versioning and changelog

Date: 2026-11-27

## Status

Accepted. Trigger timing amended by ADR 0026: the trigger switches at the v0.1.0 release, not at go-public.

## Context

Every commit on `main` uses Conventional Commits (DEC-017). Hand-editing `pyproject.toml`, writing `CHANGELOG.md`, and tagging releases by hand invites drift between the package version, the git tag, and the release notes. Milestone M6 (#42) needs a repeatable way to open a release PR from commit history without adding a PyPI publish step yet.

Adding a third-party GitHub Action counts as adding a dev tool under ADR 0008, so it requires an ADR and an exact commit SHA pin at least two weeks old.

## Decision

Add `googleapis/release-please-action` v5.0.0 (published 2026-04-22, pinned to commit `45996ed1f6d02564a971a2fa1b5860e934307cf7`) in `.github/workflows/release-please.yml`, configured with `release-please-config.json` (`release-type: "python"`, package `gta-2030`, `changelog-path: "CHANGELOG.md"`) and `.release-please-manifest.json` (`0.1.0-alpha.1`, matching `0.1.0a1` in `pyproject.toml`).

Three defaults stay revisitable by Tung before launch:

- **Trigger:** the workflow runs on `workflow_dispatch` only while the repository is private. Switch to `push: branches: [main]` when the repository goes public.
- **Citation version:** `CITATION.cff` stays versionless (no `extra-files` entry) until `0.1.0` ships.
- **No publishing:** the workflow requests `contents: write` and `pull-requests: write` only. It creates release PRs and GitHub releases; PyPI Trusted Publishing and Zenodo DOI minting arrive in separate launch steps.

## Consequences

- Running the workflow builds a release PR that bumps `pyproject.toml` and, since #27, `mcpb/manifest.json`, and updates `CHANGELOG.md` from Conventional Commits. Merging that PR tags the release.
- GitHub repository settings must allow GitHub Actions to create and approve pull requests before the first dispatch succeeds.
- Each action version bump is its own PR, pinned to a full 40-character commit SHA at least two weeks after release.
- `tests/test_release_config.py` checks that the manifest version matches `pyproject.toml`, that the workflow stays dispatch-only and SHA-pinned, and that no PyPI publish step appears.
