# 0002. One engine-agnostic hub over CLI-first adapters

Date: 2026-11-14

## Status

Accepted

## Context

The engines gta-2030 runs need different runtimes: Python (PySAM), R in Docker (PACTA, TRISK), a hosted web API (REopt) and a native library behind Python (OpenDSS). Options were one MCP server per engine, a hub that imports each engine's library directly, or a hub over adapters that each expose a command-line interface with JSON in and out (DEC-005, DEC-018).

## Decision

- One hub serves every part to agents. The hub never names an engine; it discovers adapters from their manifests.
- Each adapter is a self-contained folder that runs its engine through a CLI with JSON in and out. Adapters never import each other.
- Built-ins and mods load through the same single path (DEC-025).

## Consequences

- Adding an engine means adding a folder, never changing the hub. The same path serves users' mods.
- Every adapter can be run and tested from a shell, without an agent or MCP client.
- Each run pays the cost of starting a process and serialising JSON. That is small next to engine solve times.
- Shared logic between adapters cannot live in a common module. Duplication is accepted over coupling.
