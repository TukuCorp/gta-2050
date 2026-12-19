# 0028. Decisions revised by the project vision

Date: 2026-12-19

## Status

Accepted. Amends 0005 and 0006, and revises DEC-006, DEC-008, DEC-012, DEC-013, DEC-016, DEC-024 and DEC-025.

## Context

`STRATEGY.md` now holds the project vision: the test for accepting or resisting a change. Writing it exposed recorded decisions that no longer match what the maintainer wants. This ADR records the changes in one place. It permits work; it does not schedule any.

## Decision

- **Federation (DEC-006):** stays on hold until a named user needs it (V2-1). It then needs hash-pinned, allowlisted tools, a federation schema and `origin: federated` in the Evidence.
- **Data packs (DEC-008):** openly licensed packs that cover many countries the same way are welcome. Material aimed at one client or one country is not.
- **Playbooks (DEC-012, ADR 0005):** a playbook may run as a fixed chain through one MCP tool. There is still no general DAG engine or scheduler.
- **Signing (DEC-013, ADR 0006):** signing Evidence and reports is allowed. It adds to provenance and never replaces it.
- **Sandbox (DEC-025, ADR 0006):** a user may opt in to running a mod in the hardened container. Mods stay trusted and unsandboxed by default.
- **Restricted data and closed engines:** an adapter that needs either may exist as a mod, never as a built-in or a flagship.
- **Catalog licences (DEC-016):** `catalog/` uses only CC0, CC-BY or public-domain sources, so the CC-BY-SA ecosyste.ms data is out.
- **Human review (DEC-024, V2-3):** an Evidence schema change waits until an outside human reviewer signs off.
- **Hub budget (ADR 0018, 0020):** becomes a failing CI check once the v0.2 budget ADR lands (#7).
- **Stalled engines:** a flagship whose engine is no longer maintained goes back to experimental.

## Consequences

- Each permitted feature still needs its own issue, and its own ADR where `AGENTS.md` asks for one.
- Signing brings key management, and a public transparency log would publish the signer's identity. Both need settling before any signing work.
- A fixed-chain tool adds hub code for step order and failures, which has to fit the hub budget.
- The Evidence schema change for data packs (#8) is blocked until a reviewer is found.
- Without the ecosyste.ms data, the catalog (#9) needs its health metrics from another source.
