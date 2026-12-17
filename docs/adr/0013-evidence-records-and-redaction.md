# 0013. Evidence records, result checks and redaction

Date: 2026-11-20

## Status

Accepted. Fills in contract details `spec/README.md` left open and narrows the earlier-run file rule of ADR 0012; changes no schema.

## Context

The hub now writes `evidence.json` for every run (#45). The spec said the hub records input hashes and lineage, validates `normalized_result`, and checks that a referenced run exists and its file's hash matches. Four points were not precise enough to implement or test:

- `used` must hold at least one entry, but a run with no file inputs used nothing the spec named.
- "The file's hash matches" did not say matches what. A file in an earlier run's folder has no recorded hash unless that run's Evidence names it.
- Nothing said whether a failed run can be lineage, or what a record looks like when the adapter crashed before reporting an engine version.
- Redaction covered stderr and error text. An adapter that echoes a secret into its result or assumptions would still put it in the record.

## Decision

- `used` always starts with the run's own `input.json`, role `inputs`, at `runs/<run_id>/input.json`: the exact document the adapter read, staged paths included. File inputs follow it. Readers must not take that entry as lineage.
- A run named in `derived_from`, or whose file is an input, must have a valid Evidence record with status `succeeded`. An earlier-run file must be the `raw_result` that record names, and its SHA-256 must still match. The hub stages a read-only copy of the bytes it checked under `inputs/<sha256>/` and passes the adapter that copy, so the file cannot change between the check and the read. Other files in a run folder can be used once a record names them.
- On a succeeded run output the hub checks `normalized_result` against the run type's `result_schema` and re-hashes `raw_result` in the run folder. The raw result may not be one of the hub's own files (`input.json`, `evidence.json`), and may not contain a declared secret in any of the forms below: the hub cannot redact it without breaking its hash. Any of these failures records a failed run with an empty `entity`, so nothing unchecked reaches the record.
- A failed run's record keeps the adapter's assumptions and warnings when it printed a run output. When it printed none, the engine version is `unknown`.
- The hub redacts every declared secret, plain, URL-encoded and base64-encoded (standard and URL-safe, with or without padding), from the adapter's text in the record (`normalized_result`, assumptions, warnings, engine version and error), never from the hub's own ids, hashes and paths, and also replaces the home path with `~` in error text. It redacts before it cuts stderr to its last 3,000 characters and the error to 4,000, so no part of a secret survives a cut.
- `origin` is `built-in` for an adapter under the checkout's `adapters/` folder and `mod` for any other folder, so an adapter of unknown origin gets the mod stamp (ADR 0009).
- Before writing, the hub validates the record against `evidence.schema.json` and checks what JSON Schema cannot: the record is not in its own lineage, and it ends no earlier than it starts. `evidence.json` is written last.

## Consequences

- A test adapter that echoes its environment, as the echo fixture does, gets `[redacted]` in place of the secret's value. Short secrets can redact unrelated text that happens to contain them.
- Stripping secrets from the raw result stays the adapter's job (T4); the hub only refuses a raw result that still carries one. A secret short enough to occur by chance in engine output, such as `0`, fails every run that declares it.
- `origin` follows the folder, so a folder a user copies into the checkout's `adapters/` reads as built-in. Mods get their own location in M3 (#39).
- `agent.client` is left out until the MCP server (#35) knows which client asked.
