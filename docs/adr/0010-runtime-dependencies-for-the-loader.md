# 0010. Runtime dependencies for the loader and the `gta` command

Date: 2026-11-19

## Status

Accepted. Amends ADR 0007 (jsonschema and PyYAML become runtime dependencies) and ADR 0008 (import-linter joins, deptry reads `[project]`).

## Context

The first package, `hub/`, loads adapter folders (#32). Before any adapter code runs, the loader must validate `adapter.yaml` against `spec/adapter.schema.json` and check that each run type's schemas are valid JSON Schemas (design review A9). The `gta` command needs a CLI framework, and DEC-018 names typer.

## Decision

`pyproject.toml` gets a `[project]` table for `gta-2030` with three runtime dependencies:

- `jsonschema` (MIT): validates manifests and checks run-type schemas. It moves from test-only to runtime.
- `PyYAML` (MIT): reads manifests, only through a `SafeLoader` subclass that also rejects aliases. It also moves from test-only to runtime.
- `typer` (MIT), pinned below 0.28 because typer still makes breaking changes in minor releases: the `gta` command.

The build backend is `hatchling` 1.33.0 (MIT), pinned exactly in `[build-system]`.

pytest moves to a `test` dependency group. `requirements-test.in` is deleted. `requirements-test.txt` is now compiled from `pyproject.toml`, so the runtime set is declared in one place: `uv pip compile pyproject.toml --group test --universal --generate-hashes --python-version 3.11 --exclude-newer <date two weeks ago> -o requirements-test.txt`. Tests import `hub` from the checkout (`pythonpath = ["."]`), so CI and worker environments still install only the hashed lock.

`import-linter` 2.15 (BSD-2-Clause) joins the dev tools with the contract "the hub never imports an adapter". The second contract, "adapters never import each other", needs two adapters to draw a line between, so it arrives with the second adapter.

## Consequences

- deptry checks imports against `[project]`. Tests count as dev code for pytest only.
- typer brings rich, shellingham, annotated-doc and typing-extensions into the install. Accepted: the CLI's help and errors are the user's first view of gta.
- The wheel does not include `spec/` yet. Packaging is part of the release milestone (#42); until then the hub runs from a checkout.
