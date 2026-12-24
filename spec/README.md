# gta-2050 contracts

These files define correct behaviour before any hub or adapter code exists (AGENTS.md: contracts first). Words follow `CONTEXT.md`.

| File | Contract between |
|---|---|
| `adapter.schema.json` | an adapter's `adapter.yaml` manifest and the hub's loader |
| `view.schema.json` | a report view mod's `view.yaml` manifest and the hub's loader |
| `run-output.schema.json` | an adapter CLI's stdout and the hub |
| `evidence.schema.json` | the hub and everyone who reads a result: agents, reports, citations |
| `examples/` | valid documents for each flagship: PPA (synthetic numbers from the Q-003 spike), bank and grid (illustrative numbers, marked in each record's warnings). A built adapter's manifest lives only in `adapters/<name>/adapter.yaml`; its example is deleted when the adapter lands |

Each schema carries its own `$id` and `schema_version`, separate from the package version. A field is deprecated in one minor release and removed no earlier than the next (DEC-013). `tests/test_spec_contracts.py` checks every example and the rules below.

## Who writes what

The audit trail is written by the hub alone (ADR 0006). An adapter returns its result, assumptions and warnings; the hub adds the run id, timestamps, input hashes, lineage, the adapter's origin and content hash, and the limitations note. The run-output schema has no place for those fields, so no adapter can write or omit them. The mod stamp is not stored in the record: `render_report` computes it from the lineage, naming every run whose adapter `origin` is `mod`, with its content hash (ADR 0009), and the report view mod that drew part of the page, if one did (ADR 0031).

The hub validates every `normalized_result` against the run type's `result_schema` and re-hashes `raw_result` before writing the record; a run whose result or raw-result hash does not match is recorded as failed, with an empty `entity`. Before writing, it also checks what JSON Schema cannot: no record lists itself in its lineage, and no run ends before it starts. `used` always starts with the run's own `input.json` (role `inputs`, path `runs/<run_id>/input.json`), so every record names what the adapter read; readers must not take that entry as lineage. `origin` is `built-in` for an adapter in the hub's own `adapters/` folder and `mod` for any other (ADR 0013).

Built-in or mod is decided by where a part is installed, and wrap status by the conformance check (see Mods). Neither appears in a manifest.

## Adapter CLI contract

The hub runs the manifest's `command` as an argv list, never through a shell, with the run folder as the working directory:

```
<command> run --run-type <name> --input <input.json> --out <run folder>
<command> version
```

- `run` reads one JSON input that matches the run type's `input_schema`, with every top-level schema default already filled in by the hub, writes the engine's raw output into the run folder with secrets removed, and prints one `run-output` JSON document to stdout. It exits 0 whenever it printed that document, including when the run failed; a non-zero exit means the adapter itself crashed, and the hub records a failed run with the end of stderr.
- `version` prints `{"engine_version": "..."}` for the doctor.
- The adapter never prints a secret.

## Run folders and file inputs

All run data lives under one data root (default `~/gta`, set by the user, never by an MCP call):

```
<data root>/inputs/<sha256>/<name>        staged copies of file inputs, read-only, named by content
<data root>/envs/<name>                   each Python adapter's own environment
<data root>/mods/<name>/                  each installed mod's folder (ADR 0017)
<data root>/checks/<content hash>.json    a conformance pass recorded by `gta check`
<data root>/runs/<run_id>/input.json      the validated inputs the adapter reads, schema defaults filled in
<data root>/runs/<run_id>/raw_result.*    the engine's raw output, secrets removed
<data root>/runs/<run_id>/evidence.json   the Evidence record, written last by the hub
<data root>/reports/report_<random>.html  each render_report page, named by the hub alone
<data root>/reports/report_<random>.crate/ro-crate-metadata.json  its Process Run Crate (ADR 0016)
<data root>/reports/report_<random>.crate/ro-crate-metadata.json.sig  the user's SSH signature over it, if `gta sign` made one (ADR 0034)
```

- `raw_result.path` is relative to the run folder. `used[].path` is relative to the data root and must sit under `inputs/` or an earlier run's folder; the schema enforces those prefixes, and the hub checks that a referenced run exists and the file's hash matches.
- An input schema marks a file argument with `"format": "gta-file"` on a top-level property of type `string`; the loader rejects it anywhere else. A relative path is read from the user's configured inputs folder. The hub accepts the file only if its path, with every link resolved, is the same path and sits under that folder, so `..`, UNC paths, device paths (`\\.\`, `\\?\`), reparse points and symlinks are rejected. File names use letters, digits, `.`, `_` and `-` only, so they fit `used[].path`. The hub copies the file read-only to `inputs/<sha256>/<name>`, so a changed file never overwrites a copy an earlier run used, records its SHA-256 in `used`, and passes the adapter the staged copy's full path.
- A file from an earlier run is passed as `run_<id>/<file name>`. That run must have succeeded, and the file must be the `raw_result` its Evidence names, with the same SHA-256; the hub stages a read-only copy of the checked bytes like any file input, passes the adapter that copy's full path, records it in `used` as `runs/<run_id>/<file name>` and adds that run to the lineage. A run named in `derived_from` must have succeeded too (ADR 0013).
- Rejected inputs, including a failed `input_schema` check, start no run and create no run folder.

## How the hub starts an adapter

- **Python and hosted API** (`runtime.kind` is `python` or `hosted-api`, and `command[0]` must be `python`): the hub replaces `python` with the interpreter of the adapter's own environment (`<data root>/envs/<name>`, built from the adapter folder's `requirements.lock` with `pip --require-hashes --only-binary=:all:` and rebuilt when the lock, the folder or the hub's Python changes), run as `python -I` so the user's site-packages, `PYTHONPATH` and the working directory cannot shadow the adapter's code. A `gta_<name>.pth` file in that environment's site-packages puts the adapter folder on `sys.path`; `-I` still reads `.pth` files (ADR 0011). The run gets the run type's `timeout_seconds`, then the hub kills it and every process it started, and records a failed run.
- **Docker**: the manifest `command`, even one starting with `python`, runs unchanged inside the image. The hub builds the outer line itself and ends its options with `--` before the image, whose name must start with a lowercase letter or digit, so no manifest value can add a flag: `docker run --rm --pull=never --network=none --read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges`, a non-root user (the invoking user's uid:gid on Linux so the run folder stays writable, `65534:65534` elsewhere), the run folder mounted read-write at `/run`, the adapter folder mounted read-only at `/adapter`, staged inputs and earlier-run files mounted read-only at `/inputs`, and each secret passed as `--env NAME` so its value never appears in the argv. v0.1 has no networked Docker adapter, so there is no network option.
- A hosted-API adapter calls only its manifest `base_url`.
- **Environment**: the child gets an allowlist, never the hub's environment. That is the OS basics a process needs (`SYSTEMROOT`, `TEMP`, `TMP`, `PATH` set by the hub, and `HOME` or `USERPROFILE` on Unix or Windows) plus the secrets its manifest declares. The hub sets those basics itself, which is why names that steer a process (`PATH`, `HOME`, `PYTHON*`, `LD_*`, `DOCKER_*` and similar) cannot be declared as secrets; the denylist covers the common ones, not every variable an engine might read.
- **Errors**: before stderr or an error message reaches Evidence, a log or the agent, the hub removes every declared secret's value (also URL- and base64-encoded), replaces the user's home path with `~`, and only then cuts the text to 4,000 characters. It removes secret values from the adapter's other text in the record too (result, assumptions, warnings). The raw result file is the adapter's to clean, since its hash must match; the hub fails a run whose raw result still contains a secret, or whose result has one in a field name, which cannot be redacted without renaming the field.

## Content hash

An adapter's `content_hash` is the SHA-256 of a listing of its folder: one line per regular file, `<relative POSIX path>\0<SHA-256 of the file's bytes>\n`, sorted by the UTF-8 bytes of the path. `__pycache__/` and `.git/` are skipped, and a symlink anywhere in the folder fails the load. The listing includes the manifest, the code and the lock file that pins the environment; a Docker adapter's image digest is in its manifest. Git checkouts get LF line endings (`.gitattributes`); a mod installed another way is hashed exactly as its bytes are, so the same mod can hash differently if its line endings change.

## Mods and the conformance check

A mod is installed by copying its folder to `<data root>/mods/<name>/`; deleting the folder uninstalls it. `gta serve` and `gta doctor` load that folder after the hub's `adapters/` through the same loader; a missing `mods/` folder means no mods. Names are compared by the manifest `name` across both folders, and the first folder found keeps the name, so a built-in always wins a clash and the clashing mod is a stub (ADR 0017).

- **Example inputs.** The conformance check needs one example input per run type at `examples/<run_type>.input.json` in the folder, covered by the content hash. A `gta-file` value in an example names a file in that `examples/` folder; an input that would normally be an earlier run's file takes a copy of such a file there, so every example runs alone.
- **The check.** `gta check <folder> [--data-root <path>]` runs the load gate, then each run type's example through the runner in a scratch data root under the system temp folder, with `examples/` as the inputs folder. Every run must succeed, so its output passed the run-output schema and its `normalized_result` passed the result schema. The scratch data root is deleted afterwards, pass or fail. Building the adapter's environment there needs whatever network its lock file needs.
- **The recorded pass.** Only when every run type passes, and the folder still has the content hash it had when loaded, does `gta check` write `<data root>/checks/<content hash>.json` with the adapter's name, version and pass time. `--data-root` must be the one `gta serve` uses. A failure names the run type and the reason and writes nothing.
- **Report views.** A folder with `view.yaml` and `view.py` is a report view mod (ADR 0031); a folder that also has `adapter.yaml` does not load. The hub runs `view.py` with its own `python -I`: a JSON list of Evidence records on stdin, `{"style", "sections"}` as JSON on stdout, standard library only. The check runs it on `spec/examples/*.evidence.json`. Its output goes into the report inside a sandboxed frame, beside everything the hub draws itself, never instead of it.
- **Wrap status.** A loaded mod is `wrapped` only if its current content hash has a recorded pass; any other mod is a `stub` that cannot run, and its reason says to run `gta check`. Before each run of a mod, a report view included, the hub hashes its folder again and refuses the run if it changed since the server started. A loaded built-in is `wrapped` and needs no examples, because CI checks it (ADR 0014).
- No MCP tool runs the check or writes `checks/` (T9, T10). A pass records that the folder ran its own examples; it is not an approval. The approval is a person copying the folder into `mods/`, outside MCP. An agent with a shell can do both, as it can edit any file the user can (ADR 0006).

## Hub MCP tools

Eight MCP tools, the same for every engine. Every run, short or long, starts in the background, through `start_run` (ADR 0003) or as a step of `run_playbook` (ADR 0035).

| MCP tool | Takes | Returns |
|---|---|---|
| `doctor` | nothing | Readiness of Python, Docker, each declared secret (set or not, never its value) and each adapter's engine version, with a fix for each problem |
| `list_parts` | nothing | Every part found: name, kind, built-in or mod, wrap status, and for adapters their run types. Stubs appear with the reason they did not load |
| `describe_run_type` | adapter, run type | The input and result schemas and the adapter's limitations |
| `start_run` | adapter, run type, inputs, `derived_from` (run ids), idempotency key | `run_id` and status. Inputs are validated against the input schema before the engine starts; a repeated idempotency key returns the original run |
| `run_playbook` | playbook, `inputs` (one object for each step) | The first run's `run_id` and status. The steps run in the fixed order of `playbooks/<name>.chain.json`, each on the result of the one before, and stop at the first failure. Every step's inputs are checked before the first run starts; a field the chain sets is refused |
| `get_run_status` | run id | `queued`, `running`, `succeeded` or `failed`. For a run that `run_playbook` started, also `playbook`: the chain's `name`, `status` (`running`, `succeeded` or `stopped`), `step`, `steps`, `run_ids` so far, and the `error` that stopped it |
| `get_run_result` | run id | The Evidence record |
| `render_report` | run ids, `title`, `answer`, `view` (optional) | Paths of one offline HTML report built from those runs and everything in their lineage, and of the Process Run Crate beside it (ADR 0016). `title` (the question, 1 to 200 characters) and `answer` (the agent's conclusion, 1 to 4,000) are plain text from the agent, counted in code points as sent, then stripped and escaped like engine text and labelled as the agent's words; they never shape the report's path (ADR 0015). `view` names an installed, checked report view mod (ADR 0031) |

- `gta serve` serves these tools over stdio. The data root and the inputs folder are its options (`--data-root`, `--inputs`), set in the MCP client's config, never MCP arguments. `start_run` checks and stages the inputs before it returns, so a rejected request is a tool error and starts no run; the engine then runs in the background. Idempotency keys last as long as the server process (ADR 0014).
- `gta doctor` prints the `doctor` checks and exits non-zero on any problem except an unset or empty secret, a missing Docker, or an unpulled Docker image: each blocks only some adapters' runs, so the check carries `"warning": true` and names the adapters, the report lists it in `warnings`, and `ok` stays true. Both build any adapter environment not built yet and run its `version` command, so a missing wheel shows up before the first run.
- Playbooks are the hub's own `playbooks/*.md` files, served as MCP prompts named after the file (`onsite-ppa`). A mod cannot add one, and the conformance tests pin the prompt set as they pin the tools (T9). Each ```json block headed `<adapter> <run_type>` is an example input that must pass that run type's input schema. `playbooks/<name>.chain.json` holds the same steps for `run_playbook`: `adapter`, `run_type`, `fixed` (constants) and `from_previous` (each field takes `raw_result`, the previous run's file, or `result.<field>`). A test compares it with the text (ADR 0035).
- Lineage comes from `derived_from` plus any earlier run whose output files appear in the inputs.
- There is deliberately no MCP tool that installs, enables or edits a part, runs an arbitrary command, or writes outside a run folder (ADR 0006, DEC-023).
