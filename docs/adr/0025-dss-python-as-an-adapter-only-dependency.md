# 0025. DSS-Python as an adapter-only dependency

Date: 2026-11-28

## Status

Accepted

## Context

The grid flagship needs OpenDSS power flows (M5.2, #133). DSS-Python (BSD-3-Clause, from DSS-Extensions) wraps the OpenDSS engine as a Python package with Windows, Linux and macOS wheels; its backend wheel bundles KLUSolve (LGPL-2.1, dynamically linked), and it brings `numpy`, `cffi`, `pycparser` and `typing-extensions`. OpenDSS scripts can run shell commands (`DOScmd`) and read files (`Redirect`, `Compile`, `file=`), which the design review lists as S7.

## Decision

- The adapter pins `dss-python==0.15.7` in `adapters/opendss-hca/requirements.in` and its hash-pinned `requirements.lock`, compiled as ADR 0011 describes. The hub, dev and test environments do not install it; `tests/adapters/test_opendss_hca.py` builds the adapter environment from the lock, as for PySAM.
- The adapter loads only feeders bundled in its `feeders/` folder, named by an `enum` in the input schema, and sets `AllowDOScmd` and `AllowForms` off before reading one. A test proves the engine then refuses `DOScmd`; another holds the bundled feeder to an allowlist of DSS verbs with no `file=` or `Datapath`.
- The bundled feeder is gta-generated and CC0 (`scripts/synthetic_feeder.py`), because IEEE PES states no licence for its test feeders (`research/2026-11-28_m5-feeder-licence.md`).

## Consequences

- CI's test job downloads the engine and numpy on every run.
- An engine bump is its own PR: recompile the lock, rerun the golden test and explain any change in `tests/golden/opendss-hca/`.
- A user-supplied feeder needs its own design (a DSS parser allowlist or a sandbox) before the `enum` can widen.
