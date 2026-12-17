---
name: wrap-climate-tool
description: Wrap an open-source climate or energy tool as a gta mod, a folder that gta's MCP hub can run and cite. Use when the user asks to add a tool, model or calculation to gta, or to "wrap" an engine for it. Ends with the user running `gta check` and installing the folder themselves.
---

# Wrap a climate tool as a gta mod

A mod is a folder holding a manifest, two JSON schemas per run type, a small CLI and one example input per run type. You build the folder, the user checks it, and the user installs it. gta then runs it like a built-in adapter, and every report built from its numbers carries a mod stamp with the folder's content hash.

**Mods are not sandboxed.** A mod runs as the user, with the user's permissions: it can read their files, including credential files, and the secrets its manifest declares (ADR 0006). The hub passes it only an allowlisted environment, but nothing stops it reading the disk. Tell the user this before they install, and write code they can read in one sitting. Never add a network call, file access or secret the run type doesn't need.

This guide covers a Python mod (`runtime.kind: python`). The paths below are in the gta repository, https://github.com/TukuCorp/gta-2050: the contracts are in `spec/`, the decisions in `docs/adr/`, and the worked example is `docs/examples/mods/lcoe/`, a levelized cost of energy calculator on the standard library alone. Copy its shape. For a Docker image or a hosted web API, read `spec/README.md` (How the hub starts an adapter) first; the layout and steps 4 and 5 differ.

## Layout

```
<name>/
  adapter.yaml
  requirements.lock
  gta_<name>/__init__.py
  gta_<name>/__main__.py
  schemas/<run_type>.input.json
  schemas/<run_type>.result.json
  examples/<run_type>.input.json
```

`<name>` is lowercase letters, digits and hyphens, starting with a letter; the package is `gta_` plus the name with hyphens as underscores (`solar-yield` → `gta_solar_yield`). Add one pair of schemas and one example for each extra run type. Keep the folder free of symlinks; the loader refuses them.

## Steps

1. **Analyze the tool.** Read its documentation and source. Find the smallest set of inputs that answers a real question, what it outputs, its licence, and the methodology it follows. Choose a tool whose licence lets the user run it. If it needs a paid key or data you can't redistribute, stop and ask the user.

2. **Design the run types.** Each run type is one question with one answer, such as `lcoe`. Name the inputs a person would recognize, with units in the description. Give every optional input a `default`; the hub fills defaults in before your code runs, so don't repeat them in code. Mark a file argument with `"format": "gta-file"` on a top-level string property; the hub stages it and passes your code a path. Write `schemas/<run_type>.input.json` and `schemas/<run_type>.result.json` as JSON Schema 2020-12 with `"additionalProperties": false`.

3. **Write the manifest.** `adapter.yaml` follows `spec/adapter.schema.json`: `schema_version: "0.1"`, `name`, `version`, `description`, `engine` (name, licence, source), `runtime` (`kind: python`), `command` (`[python, -m, gta_<name>]`), `run_types`, `methodology` with a link, and `limitations` in plain words. List a key under `secrets`, by its environment variable name, only if the engine needs it.

4. **Pin the environment.** `requirements.lock` lists every package with `--hash` lines (`uv pip compile --generate-hashes`). The hub installs it with `pip --require-hashes --only-binary=:all:`, so every package needs a wheel. A mod that needs only the standard library leaves the file empty.

5. **Implement the CLI.** `gta_<name>/__main__.py` follows the adapter CLI contract in `spec/README.md`:
   - `run --run-type <name> --input <input.json> --out <run folder>` reads the input, writes the engine's raw output into the run folder with secrets removed, and prints one `run-output` document (`spec/run-output.schema.json`) to stdout. It always has `schema_version: "0.1"`, `status`, `engine_version`, `assumptions` and `warnings`; a succeeded run adds `normalized_result` (matching the result schema) and `raw_result` (file name, SHA-256 and media type of the raw file). Nothing else is allowed.
   - On an engine failure, print `status: failed` with an `error.message` and exit 0. Exit non-zero only when your own code crashed.
   - `version` prints `{"engine_version": "..."}`.
   - Never print a secret. Put each assumption the result depends on in `assumptions`, so it reaches the report.

6. **Write the example inputs.** `examples/<run_type>.input.json` holds one realistic input for each run type, with synthetic numbers and nothing from a client. A `gta-file` value names a file you place in `examples/`. An input that would normally come from an earlier run takes a copy of such a file instead, so each example runs alone.

7. **Have the user run the check.** The user runs it in a terminal, not you and not through MCP; that, and the copy into `mods/`, are their approval:

   ```
   gta check <folder>
   ```

   It runs every example through the real runner in a scratch data root and prints `passed` only if every run succeeds and its result matches its schema. A failure names the run type and the reason; fix the folder and run it again. If the user serves gta with `--data-root`, they pass the same `--data-root` here.

8. **Hand over.** Tell the user what the mod does, what it can reach (files, network, secrets) and its limitations. They read the code, then install it by copying the folder to `~/gta/mods/<name>/` (or `<data root>/mods/<name>/`) and restarting the server. `list_parts` then shows it as `wrapped`. Editing any file afterwards changes the content hash, which turns it back into a stub until `gta check` passes again. Deleting the folder uninstalls it.

## Don'ts

- Don't name your mod after a built-in adapter; the built-in keeps the name and your mod becomes a stub.
- Don't write run ids, timestamps, hashes of inputs, lineage or a limitations note into the output. The hub writes the audit trail, and the run-output schema has no place for them.
