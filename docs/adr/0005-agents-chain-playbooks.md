# 0005. Agents chain playbooks; there is no workflow engine

Date: 2026-11-14

## Status

Accepted. Amended by 0028: a playbook may also run as a fixed chain through one MCP tool. Amended by 0035, which adds that tool.

## Context

Each flagship is several runs in sequence, for example REopt sizing feeding PySAM pricing feeding a report. A workflow engine (a DAG runner with retries and scheduling) is the usual way to chain such steps. gta-2030's users already drive it through an AI agent, and DEC-018 keeps the hub small (DEC-012).

## Decision

A playbook is written guidance that the agent follows, calling MCP tools one run at a time. Lineage in the Evidence records links the runs; nothing in the hub knows the order of steps.

## Consequences

- No scheduler, DAG format or retry framework to build, test or explain.
- Users can change a flagship by editing a playbook, without touching code.
- Two agents may chain the same playbook slightly differently. The report shows the lineage actually followed, so the result stays auditable even when the path differs.
- Unattended batch runs (hundreds of scenarios) are not supported in v0.1; they would need a script calling the adapters directly.
