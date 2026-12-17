# 0018. The v0.1 hub budget is about 1,700 lines

Date: 2026-11-21

## Status

Accepted. Revises the "v0.1 hub core: about 1,500 lines" budget in `CLAUDE.md` and the build plan, which only an ADR can change.

## Context

The ~1,500-line budget for `hub/` (tests excluded, `wc -l hub/*.py`) was set at the design phase. It was meant to keep the hub thin: engines live in adapters (ADR 0002), and the hub only loads, runs and records. Several features were added since, each by its own decision: the report page and its Process Run Crate (ADRs 0015, 0016), `gta doctor`, mods with the conformance check `gta check` (ADR 0017), and `gta --skill`. They put the hub at 1,678 lines at the end of M3.

A read-through for behaviour-preserving cuts (#95) found about 30 lines. Cutting 24 of them brought the hub to 1,654. The rest were left alone, because they would touch secret redaction, write the mod-check rule in two places, or turn named limits into bare numbers. Without the report, crate, check, doctor and CLI modules, the hub is about 1,120 lines, so the overrun is the features, not bloat in the core. Tung asked for cuts first and then said to proceed (2026-11-21).

## Decision

- The v0.1 hub budget is about 1,700 lines of `hub/*.py`, tests excluded, counted by `wc -l`.
- It covers everything in `hub/` until v0.1 ships. A feature that would take the hub past it needs a new ADR, as before.
- The 1,000-line cap per code file is unchanged.

## Consequences

- M3 closes within budget at 1,654 lines, leaving about 45 lines for fixes before v0.1.
- The bank alpha (#40) adds Docker adapters. If that needs hub code, it has to fit in the 45 lines or come with an ADR that weighs cutting something else.
- This is still a number agents read and judge, not a check that fails. Every PR summary that grows the hub states the new count, as the M3 PRs did.
