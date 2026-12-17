# 0014. The MCP Python SDK and background runs

Date: 2026-11-20

## Status

Accepted. Adds a runtime dependency; changes no schema. Amended by 0017: a mod is wrapped only with a conformance pass recorded for its content hash.

## Context

The hub's run tools (#35) need an MCP server. DEC-005 named the MCP Python SDK, and the build plan pinned it to `mcp>=2.3,<3`. ADR 0003 makes every run go through `start_run`, `get_run_status` and `get_run_result`, so `start_run` must return before the engine finishes. Neither said where a run executes while the agent waits, how idempotency keys are kept, or what `list_parts` reports as wrap status before the conformance check exists. ADR 0012 left the environment build lock to this issue.

## Decision

- `mcp>=2.3,<3` (MIT) joins the runtime dependencies. The server uses `MCPServer` from `mcp.server.mcpserver` over stdio, and tests use the SDK's in-process `Client`. It brings pydantic (MIT), starlette, uvicorn, sse-starlette and httpx2 (BSD-3-Clause), cryptography (Apache-2.0 or BSD-3-Clause), pyjwt (MIT) and opentelemetry-api (Apache-2.0) into the lock. The hub uses none of their HTTP parts. Each SDK bump is its own PR (DEC-005).
- `gta serve` starts the server. The data root defaults to `~/gta` and the inputs folder to `<data root>/my-inputs`. Both are command options the user sets in the MCP client's config, never MCP arguments.
- The server loads every folder under the hub's `adapters/` at start. A folder that fails to load is listed as a stub with the loader's reason. A loaded adapter is listed as `wrapped`: built-ins are checked by CI. The conformance check that decides wrap status for mods arrives with M3 (#39).
- `start_run` validates and stages the inputs and makes the run folder before it returns, so a rejected request is a tool error and starts no run. The adapter's environment build and the engine then run on a pool of four worker threads. A failed environment build is now a failed run with Evidence, not an exception.
- Builds of one adapter's environment are serialized with a per-adapter lock inside the process.
- `get_run_status` reports `queued` or `running` for a run this process is working on, and otherwise reads the status from the run's `evidence.json`. Runs from an earlier server process therefore keep their status and result. A run folder without a record, left by a stopped server, is reported as unknown.
- Idempotency keys live in memory for the life of the server process. A repeated key with the same request returns the original run id without starting a new run; the same key with a different request is a tool error.
- Tool errors and stub reasons carry the hub's message with the home path replaced by `~`. A second folder declaring a name already taken is listed as a stub, never as a replacement. A run whose worker fails outside the engine is reported as `failed`, and `get_run_result` gives the reason.

## Consequences

- The lock grows by about twenty packages, most of them for HTTP transports the hub does not use. Accepted: the SDK is the reference implementation, and DEC-005 chose it over writing the protocol.
- A server restart forgets idempotency keys, so a client that retries across a restart can start a second run.
- Runs left `running` when the server stops leave a folder without Evidence. A later `doctor` or cleanup step can report them.
- `agent.client` in Evidence is still left out: the SDK exposes the client's identity only through the low-level session, and nothing needs it yet.
