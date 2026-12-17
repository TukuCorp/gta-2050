# Task brief: #<issue> <title>

Branch: `<type>/<issue#>-<slug>` · Worker model: `opencode-go/deepseek-v4.1-flash`

## Goal
One or two sentences: what changes and why. Link the issue.

## Files you may change
- `path/one`

## Files you must not touch
- `hub/`, `spec/`, the Evidence schema, `AGENTS.md`, `CLAUDE.md`, CI config

## Hard constraints
- Implement what is specified. Do not redesign, rename public interfaces or add dependencies.
- Synthetic data only (CON-001).
- Leave your changes uncommitted (AGENTS.md, worker rule 3).
- If a command fails because of the sandbox, stop and report `blocked`.

## Failing test to turn green
`.venv/Scripts/python -m pytest --worker-sandbox path/to/test_x.py::test_name` (it fails now with: <error>)

## Acceptance commands (all must pass)
Name only the tests this task touches; the orchestrator runs the full suite outside the sandbox.
- `.venv/Scripts/python -m pytest --worker-sandbox path/to/test_x.py -q -p no:cacheprovider`
- `git status --porcelain` lists only the files above

## Context
Pointers to the spec section, related files and examples. Keep it short.
