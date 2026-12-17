# 0027. Rename the distribution and public repo to gta-2050

Date: 2026-12-17

## Status

Accepted. Revises Q-012.

## Context

Q-012 named the PyPI distribution and the public repository `gta-2030`. Nothing has been published under that name: there is no PyPI release and no `TukuCorp/gta-2030` repository. The working folder is already called `gta-2050`, and the maintainer wants one name everywhere before the repository goes public (ADR 0026).

## Decision

The PyPI distribution and the public repository are `gta-2050` (`TukuCorp/gta-2050`). The CLI command stays `gta`.

This changes the contracts in `spec/`: the schema `$id` URLs point at `TukuCorp/gta-2050`, and the Evidence schema's `agent.software.name` constant becomes `gta-2050`. The spec examples, the recorded examples in `docs/examples/` and the report golden files are updated to match, and each example crate's `sha256` values are recomputed for the files that changed. Earlier ADRs keep the old name, since ADRs are not edited after acceptance.

## Consequences

- Evidence records written by `gta-2030` alpha builds no longer validate against the current schema. No such records exist outside this repository and the private `gta-work`.
- `gta-2050` was unregistered on PyPI on 2026-12-17; it is claimed only when Trusted Publishing first publishes at the v0.1.0 release (ADR 0024).
- The name still contains "GTA", so the small trademark risk Q-012 accepted remains.
