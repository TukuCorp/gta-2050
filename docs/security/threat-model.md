# Threat model

Date: 2026-11-14 · Decision: DEC-023 · Words follow `CONTEXT.md`

gta-2050 runs on the user's own machine, driven by an AI agent through MCP. The agent, the engines and the hosted API all produce text the hub must treat as untrusted. Mods are trusted code by decision (ADR 0006), so this model protects against bad input and bad engine output, not against a malicious mod.

## Assets

| Asset | Why it matters |
|---|---|
| The user's NLR developer key and any other declared secret | Misuse is billed to, or blocked for, the user |
| Local files | The hub reads inputs and writes run folders on the user's disk |
| Docker access | Running a container is close to running as an administrator |
| Integrity of Evidence records and reports | Results are cited; a wrong or silently altered number damages trust |

## Trust boundaries

1. **MCP client → hub.** MCP tool arguments are written by an LLM and may be shaped by prompt injection.
2. **Hub → adapter CLI.** The hub starts a process with arguments built partly from those strings.
3. **Hub → Docker.** Adapters with a `docker` runtime start containers.
4. **Adapter → hosted API.** The REopt adapter sends inputs and the user's key to `developer.nlr.gov`.
5. **Hub → federated server.** Deferred with federation to v0.2 (DEC-006, revised 2026-11-19). No v0.1 code crosses it; the number is kept so references stay stable.
6. **Engine output → Evidence record and HTML report.** Engine and API text ends up in files a person opens in a browser.
7. **Mod → everything.** Accepted risk: a mod runs with the user's permissions.

## Threats and controls

Each control becomes a conformance test (DEC-010). "Now" marks controls the schema tests in `tests/test_spec_contracts.py` already enforce; the rest are written with the hub and adapters.

| # | Threat | Boundary | Control | Test |
|---|---|---|---|---|
| T1 | Argument or shell injection through a run input | 1, 2 | Commands are argv lists, never `shell=True`; inputs go through a JSON file, never the command line; the manifest `command` cannot contain shell metacharacters | `test_manifest_command_is_an_argv_list_not_a_shell_string`, `test_manifest_command_items_reject_shell_metacharacters` (now); `conformance/test_no_shell` |
| T2 | Path escape: reading or writing outside allowed folders, including through symlinks, UNC shares or device paths | 1, 2 | File inputs are marked `gta-file` and must resolve under the user's inputs folder; UNC, device and reparse-point paths and symlinks are rejected; the hub stages a read-only copy; Evidence paths must sit under `inputs/` or a run folder; schema paths reject Windows device names, trailing dots and leading `-` | `test_used_paths_sit_under_inputs_or_a_run_folder`, `test_schema_paths_reject_windows_device_names_newlines_and_flags` (now); `conformance/test_path_confinement` |
| T3 | Guessing or replaying another run | 1 | Run ids are 128-bit random; idempotency keys only return the caller's original run | `conformance/test_run_ids_unguessable` |
| T4 | Secret leak to the agent, a log or an Evidence record | 1, 2, 4 | Manifests name secrets but cannot hold values; adapters see only declared secrets; `doctor` reports set or not set; adapters strip secrets from raw output, including the `api_key` and `user_uuid` fields the REopt API echoes back (Q-003); the hub also redacts every secret value, plain, URL- and base64-encoded, from stderr and error text, replaces the home path and caps the text at 4,000 characters | `test_manifest_names_secrets_but_never_holds_their_values`, `test_free_text_in_evidence_and_run_output_is_bounded` (now); `conformance/test_no_secret_in_outputs`, `conformance/test_error_redaction` |
| T5 | Token passthrough: the agent's credentials forwarded to an engine or API | 1, 4 | Adapters hold their own keys from the environment; the hub never forwards client tokens (MCP forbids it) | `conformance/test_no_token_passthrough` |
| T6 | A federated server changes its tools or injects instructions | 5 | Deferred with federation to v0.2, which must add `origin: federated`, a federation schema and hash-pinned tools before any call is proxied | none in v0.1 |
| T7 | Script injection into the HTML report | 6 | All engine, API and input text, and the agent's report `title` and `answer` (ADR 0015), is HTML-escaped; the report loads no remote resources. A report view mod's output stays in a frame with every permission off, beside the hub's own sections (ADR 0031) | `conformance/test_report_escapes_engine_text`, `conformance/test_a_hostile_view_stays_in_a_frame_with_no_permissions` |
| T8 | An adapter writes, omits or forges audit-trail fields | 2, 6 | The run-output schema has no audit-trail fields; the hub writes them; the record stores no mod stamp, so the report computes it from each lineage run's `origin` and content hash (ADR 0009). JSON Schema cannot compare two values, so the hub also checks that no record lists itself in its lineage and that a run ends after it starts | `test_adapter_output_cannot_carry_audit_trail_fields`, `test_evidence_carries_no_mods_array_because_reports_compute_the_stamp` (now); `conformance/test_evidence_cross_checks` |
| T9 | Text returned by an engine or server talks the agent into installing a mod | 1 | No MCP tool installs, enables or edits a part or records a conformance pass, and the prompts and fixed chains are only the built-in playbooks' (ADR 0035); installing is copying a folder into `mods/` outside MCP | `conformance/test_no_install_tool` (tools and prompts pinned) |
| T10 | A part claims a status it has not earned | 2 | Manifests cannot declare origin or wrap status; the hub derives them from install location and from a conformance pass `gta check` recorded for the folder's current content hash, re-hashed before each mod run (ADR 0017). A folder with two manifests does not load, so a pass cannot count for another kind of part. The pass is a plain file, not a signature: it marks that the mod ran its examples, not who approved it | `test_manifest_cannot_declare_its_own_wrap_status_or_origin` (now); `conformance/test_unchecked_mod_is_a_stub` |
| T11 | Unpinned container image swapped upstream | 3 | Docker images are pinned by digest in the manifest | `test_docker_runtime_needs_an_image_pinned_by_digest` (now); `conformance/test_images_pinned` |
| T12 | A manifest runs a container with host access, or puts a secret in the argv | 2, 3 | The hub builds the `docker run` line itself (no network, read-only root, all capabilities dropped, no new privileges, non-root user, only the run folder and a tmpfs `/tmp` writable, the hashed adapter folder mounted read-only at `/adapter`, `--` before an image name that cannot start with `-`, secrets as `--env NAME`); python and hosted-API manifests must start with `python`; other manifests cannot start with a common launcher or shell (a partial denylist: a Docker command runs inside the image) | `test_manifest_command_cannot_start_with_a_launcher_or_shell` (now); `conformance/test_docker_invocation` |
| T13 | The code that runs is not the code that was hashed (PATH, working directory, `PYTHONPATH` or site-packages shadowing) | 2 | Python adapters run under their own environment's interpreter with `-I`; the child environment is an allowlist; secrets cannot be named `PATH`, `PYTHON*`, `LD_*` or `DOCKER_*`; the content hash covers the manifest, code and lock file | `test_python_adapter_command_starts_with_python_so_the_hub_can_pin_the_interpreter`, `test_secret_names_cannot_steer_the_child_process` (now); `conformance/test_isolated_interpreter` |
| T14 | Oversized or disguised engine text floods or misleads the agent or the report reader | 1, 6 | Assumptions, warnings, error text and the limitations note have length and count limits (other adapter strings, such as `engine_version`, are not yet capped); the hub validates `normalized_result` against the run type's `result_schema`; the report's `title` and `answer` have length limits; the report strips bidi and zero-width characters, the `title` and `answer` included | `test_free_text_in_evidence_and_run_output_is_bounded` (now); `conformance/test_result_matches_result_schema`, `conformance/test_report_strips_bidi`, `conformance/test_report_bounds_title_and_answer` |
| T15 | A report, or a file behind it, is edited after it was made | 6 | `gta sign` signs the crate, which holds the sha256 of the page and of every file behind it, with the user's SSH key; `gta verify` checks the signature and each hash, and opens only files under the data root that the crate names by the Evidence path rule (ADR 0034) | `conformance/test_signed_reports` |

## Accepted risks

- **Malicious mods.** A mod can read local files and the NLR key. `SECURITY.md`, the README and the creator guide say so (ADR 0006).
- **Unsigned reports.** Signing is the user's choice. Without `gta sign`, nothing proves that a report or its Evidence was not edited afterwards (ADR 0034).
- **What a signature leaves open.** It proves which key signed which files. It does not prove who owns the key, when it signed, or that the results are right. An agent with a shell can sign with a key that has no passphrase (ADR 0034).
- **Hosted-API dependence.** REopt results depend on an outside service and its version at run time; the version used is recorded in every Evidence record (ADR 0004).

## Review

Step 6 runs a security-auditor pass over this model and the contracts. The model is revisited whenever a trust boundary is added, such as a new runtime kind or federation in v0.2.
