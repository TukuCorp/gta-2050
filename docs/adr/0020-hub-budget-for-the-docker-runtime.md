# 0020. The v0.1 hub budget is about 1,800 lines, for the Docker runtime

Date: 2026-11-22

## Status

Accepted. Revises ADR 0018's "about 1,700 lines". Tung chose this on 2026-11-22, over cutting first or moving the Docker code outside `hub/`.

## Context

ADR 0018 set the v0.1 hub budget at about 1,700 lines of `hub/*.py`. It noted that the bank alpha (#40) would need hub code that either fits the remaining room or comes with an ADR. Since then #83, #100 and #93 have taken the hub to 1,688 lines, leaving about 12.

The Docker runtime was in v0.1 scope from the start (DEC-011, DEC-023). The spec fixes its `docker run` line (`spec/README.md`), and threat T12 depends on the hub building that line itself, not on an adapter. That builder, the mapping of a run's folders onto `/run` and `/inputs`, and the doctor's Docker engine check are estimated at 40 to 60 lines. Moving them outside `hub/` would keep the number but defeat the reason for the budget, which is to make hub growth visible.

## Decision

- The v0.1 hub budget is about 1,800 lines of `hub/*.py`, tests excluded, counted by `wc -l`.
- The extra room is for the Docker runtime of M4 (#40) and for fixes. A feature beyond that still needs its own ADR.
- Before M4.1 merges, its PR looks for cuts in the code it touches, as #95 did, and states the new count.

## Consequences

- M4 can build the Docker invocation in `hub/runner.py`, beside the Python launcher it mirrors.
- About 50 lines stay for M5 and fixes. The grid alpha (#41) adds an adapter, not hub code, so that should be enough.
- The 1,000-line cap per code file is unchanged.
