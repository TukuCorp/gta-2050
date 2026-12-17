# 0019. The wheel bundles the spec, the built-in adapters and the playbooks

Date: 2026-11-22

## Status

Accepted. Extends ADR 0013's origin rule from the checkout's `adapters/` folder to the copy bundled in an installed wheel. It changes no schema and adds no tool or dependency.

## Context

The wheel shipped only `hub/`. The hub found `spec/`, `adapters/` and `playbooks/` one folder above the package, so an installed wheel loaded no built-ins, could not read a schema, and served no playbook (#93). Only `gta --skill` worked, because its guide lives inside `hub/`. Every install so far has been a clone, but a PyPI release needs the wheel to work on its own.

## Decision

- The wheel copies `spec/`, `adapters/` and `playbooks/` into the package as `hub/_bundled/` (hatch `force-include`). The checkout keeps them where they are, and no file is duplicated in git.
- `hub/loader.py` uses `hub/_bundled/` when it exists and the checkout's folders otherwise. Every other module reads `SPEC`, `BUILT_IN` and `PLAYBOOKS` from the loader, as before.
- `origin` is `built-in` for an adapter under whichever `BUILT_IN` the hub found, and `mod` for any other folder. The trust rule of ADR 0013 is otherwise unchanged.
- The hub version comes from the checkout's `pyproject.toml` when there is one, and from the installed distribution's metadata otherwise.
- `tests/test_wheel.py` builds the wheel, unpacks it outside the checkout, and checks that both built-ins load as `built-in` with no stubs, that a spec schema reads, that every playbook is found, and that the version reads. It builds with pip where the venv has pip (CI) and with `uv build` otherwise. Both use the build backend that `pyproject.toml` already pins.

## Consequences

- An installed wheel can serve, check and run the built-ins. PySAM's environment is still built from its lock on first use, now from the bundled folder.
- A folder someone copies into the installed `hub/_bundled/adapters/` reads as built-in, just as a folder copied into the checkout's `adapters/` does (ADR 0013). Writing into the installed package already requires the access needed to change the hub's own code.
- The wheel grows by the adapters and the spec, about 180 KiB in all.
- The build backend in the wheel test runs in pip's or uv's isolated build environment, which is not installed from `requirements-test.txt`. Its version is pinned in `pyproject.toml`, but its hash is not (ADR 0008). This is acceptable for a test that only builds the repo's own wheel.
