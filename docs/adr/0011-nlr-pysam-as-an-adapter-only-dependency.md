# 0011. NLR-PySAM as an adapter-only dependency

Date: 2026-11-19

## Status

Accepted

## Context

The first adapter, `adapters/pysam/` (#33), prices a PPA with SAM's Single Owner model. The engine is NLR-PySAM (BSD-3-Clause), which brings `requests` and its dependencies. The hub must never name an engine (AGENTS.md), and every adapter runs in its own environment built from its own lock file (`spec/README.md`), so the engine must not join the hub's `pyproject.toml`.

NLR-PySAM has one release on PyPI, 8.0.0 (its predecessor was published under a different name), so the manifest and the spec examples move from `>=7,<8` to `>=8,<9`.

## Decision

- The adapter pins `NLR-PySAM==8.0.0` in `adapters/pysam/requirements.in` and its hash-pinned `requirements.lock`, compiled with `uv pip compile requirements.in --universal --generate-hashes --python-version 3.11 --exclude-newer <date two weeks ago> -o requirements.lock` from the adapter folder. The lock sits in the adapter folder, so it is part of the content hash.
- The dev and test environments do not install the engine. `tests/adapters/test_pysam.py` builds a venv from the adapter's lock once per session and runs the real CLI in it under `python -I`, as the runner will (#34). It skips under `--worker-sandbox`, which has no network.
- Adapter code reaches `sys.path` through a `gta_<name>.pth` file in the environment's site-packages naming the adapter folder; `python -I` still reads `.pth` files. The runner (#34) builds environments this way, and the test fixture is its first copy.
- The root deptry run skips `adapters/`, whose imports are not the hub's pins; a second deptry run inside each adapter folder checks its imports against its own `requirements.in`. ruff, pyright strict and vulture cover `adapters/`. PySAM has no type information, so pyright's gaps are silenced only on the two lines that bind the PySAM module to `Any`.

## Consequences

- CI's test job downloads the engine on every run (an 83 MB Linux wheel).
- An engine bump is its own PR: recompile the lock, rerun the golden test and explain any change in `tests/golden/pysam/`.
- The adapter's CLI uses only the standard library besides the engine, so its lock stays the engine's own dependency set.
