# 0007. jsonschema and PyYAML for contract tests

Date: 2026-11-14

## Status

Accepted. Amended by ADR 0010.

## Context

The contracts in `spec/` are JSON Schemas, and adapter manifests are YAML files (DEC-010). Tests must prove that the examples match the schemas and that invalid documents, such as an adapter output carrying audit-trail fields, are rejected. The standard library can parse neither JSON Schema rules nor YAML. pydantic is already in the stack (DEC-018) but validates Python models, not schema files written first.

## Decision

Add two test-only dependencies. They are listed in `requirements-test.in` and compiled, with every transitive dependency hash-pinned and a release cutoff at least two weeks old, into `requirements-test.txt`, which CI (`--require-hashes`), contributors and Codex worker environments all install from:

- `jsonschema` 4.26.0 (MIT), for Draft 2020-12 validation.
- `PyYAML` 6.0.3 (MIT), loaded only through `yaml.safe_load`.

## Consequences

- The schema files stay the single source of truth; tests validate against them directly.
- Neither package ships to users yet. If the hub later validates manifests at load time, they become runtime dependencies and need a new ADR.
- Each version bump is its own PR (through Dependabot once it is switched on, DEC-017). Regenerate the lock with `uv pip compile requirements-test.in --universal --generate-hashes --python-version 3.11 --exclude-newer <date two weeks ago> -o requirements-test.txt`.
