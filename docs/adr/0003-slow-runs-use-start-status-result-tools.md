# 0003. Slow runs use start, status and result MCP tools, not MCP Tasks

Date: 2026-11-14

## Status

Accepted

## Context

REopt runs take minutes (189 s in the Q-003 spike, up to a 1,200 s timeout), and CON-003 expects TRISK runs to need the same treatment. MCP clients typically time out a single call after 30–60 seconds. The MCP Tasks extension is designed for long jobs, but the official Python SDK (`mcp` 2.x) does not support it today (DEC-005, revised 2026-10-27).

## Decision

A slow run is three plain MCP tools: `start_run` returns a random run id and accepts an idempotency key, `get_run_status` reports progress, and `get_run_result` returns the Evidence record. Progress notifications are sent along the way. gta-2030 moves to MCP Tasks once the SDK supports it.

## Consequences

- Every MCP client works today, with no dependence on an unreleased SDK feature.
- The agent has to poll, which costs a few extra calls per run.
- The hub keeps run state between calls, so run ids must be unguessable (DEC-023).
- Moving to MCP Tasks later changes the agent-facing interface, so it will need a deprecation period under the schema versioning rule (DEC-013).
