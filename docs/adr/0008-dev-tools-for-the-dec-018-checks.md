# 0008. Dev tools for the DEC-018 checks

Date: 2026-11-19

## Status

Accepted. Amended by ADR 0010.

## Context

DEC-018 moves code-cleanliness rules out of review and into CI wherever a tool can check them, so that clean code does not depend on Tung reading it. The stack already names ruff and pyright strict. DEC-018 adds vulture (dead code), deptry (unused or missing dependencies), import-linter (module boundaries) and a PR size warning. There is no product package yet, only `scripts/` and `tests/`.

## Decision

Add five dev-only tools. They are listed in `requirements-dev.in` and compiled, hash-pinned with a release cutoff at least two weeks old, into `requirements-dev.txt`. A new `lint` job in CI installs them with `--require-hashes`:

- `ruff` 0.17.3 (MIT): lint and format, configured in `pyproject.toml` (line length 100, rules E, F, W, I, B, UP, SIM).
- `pyright` 1.1.414 (MIT): strict mode over `scripts/` and `tests/`. The PyPI wrapper fetches the matching Node build and npm package on first run.
- `types-PyYAML` 6.0.12.20261103 (Apache-2.0): stubs so strict mode can type `yaml`.
- `vulture` 2.16 (MIT): dead code at confidence 80 or more.
- `deptry` 0.25.1 (MIT): with no runtime package yet, it treats `requirements-test.in` as the declared set and scans `tests/` too.

import-linter is not added yet: it needs at least one package to draw boundaries between. It is added, with its own lock entry, in the PR that creates the first package. The PR size check is a shell step and needs no dependency.

`pyproject.toml` holds only tool configuration for now. The `[project]` table comes with the first package.

## Consequences

- CI fails on lint, type, dead-code or dependency drift. The size check only warns.
- The pyright wrapper downloads Node and the pyright npm package at run time, outside the pip hash check. This is accepted for a dev tool; if it becomes a problem, switch to a pinned Node setup or `basedpyright`.
- Each bump is its own PR. Regenerate the lock with `uv pip compile requirements-dev.in --universal --generate-hashes --python-version 3.11 --exclude-newer <date two weeks ago> -o requirements-dev.txt`.
- Once the first package lands, deptry reads `[project]` dependencies and the test pins become a dev group.
