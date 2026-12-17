# Step 6 design review

Date: 2026-11-19 · Issue #27 · Reviewers: architecture-critic and security-auditor agents, each in a fresh context, over `spec/`, `docs/security/threat-model.md`, the ADRs, `CONTEXT.md`, the PRD and the game plan. No human reviewer in v0.1 (game plan step 6).

Gate: **the design review has no unresolved serious issues.** Each serious finding below is resolved by a decision from Tung, a contract change with a test, or both. Moderate and minor findings become build-time conformance tests or are fixed in the contracts.

## Serious findings

| # | Finding | Resolution |
|---|---|---|
| A1 | The v0.1 scope (hub, five adapters, three flagships, federation, report, RO-Crate, `.mcpb`, mod loader) does not fit ~40 build days before a January launch with a month of dogfood | **Decision (Tung):** keep the scope, move the launch window to February–March 2027 (DEC-019 revised; PRD clock and game plan updated) |
| A2 | The PySAM thin slice has no source for its generation profile, so the PPA run cannot start | **Contract (#27, second PR):** the PySAM `ppa_single_owner` run type takes an 8760 `generation_kw` series or a staged profile file; a built-in `pysam.evidence.json` example reads a CC0 synthetic profile and is tested |
| A3 | No contract for file inputs or where a run's files live; `raw_result.path` and `used[].path` have no anchor | **Contract (#27, second PR):** run folder layout `<runs_root>/<run_id>/{input.json, raw_result.*, evidence.json}`; `raw_result.path` is relative to the run folder and `used[].path` to the data root, under `inputs/` or a run folder; file inputs are marked `gta-file` in the input schema and staged into `inputs/` |
| A4 | The interpreter, dependencies and environment an adapter runs with are unspecified, so the content hash does not describe what ran | **Contract (#27, second PR):** Python adapters run under a per-adapter venv with `python -I`; the child environment is an allowlist (OS basics such as `SYSTEMROOT`, `TEMP`, plus declared secrets); the content hash covers the adapter folder and its lock file |
| A5 / S5 | Federation has no v0.1 user and Evidence cannot represent a federated call | **Decision (Tung):** deferred to v0.2 (DEC-006 revised); removed from `spec/README.md`, threat model T6 and boundary 5, the glossary and the notices |
| A6 | The `mods` stamp in Evidence cannot be filled honestly: the hub does not see playbooks, report views run later, and the adapter stamp repeats `origin` | **Decision (Tung):** `mods` removed from Evidence; `render_report` computes the stamp from the lineage (DEC-025 revised, ADR 0009); the schema rejects `mods` |
| S1 | No path-input contract: an injected input could point at any file, a UNC share or a device | **Contract (#27, second PR):** file inputs must resolve under an allowed inputs root; UNC, device (`\\.\`, `\\?\`) and reparse-point paths are rejected; the hub stages a read-only copy into `inputs/` |
| S2 | The content hash does not cover the code that runs (PATH, cwd and `sys.path` shadowing) | **Contract (#27, second PR):** same fix as A4: isolated interpreter, run-folder cwd holds no importable code, hash covers lock file and, for Docker, the image digest |
| S3 | No Docker invocation contract; a manifest could make the hub run `docker` with any flags | **Contract (#27, second PR):** the hub builds the `docker run` line itself (`--rm --pull=never --network=none --read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges`, non-root user, only the run folder and a tmpfs `/tmp` writable, inputs read-only, `--` before the image, `--env NAME` only); python and hosted-API adapters must start with `python`, and no manifest `command` may start with a common launcher or shell |
| S4 | Secrets can leak through stderr and error text into Evidence and the agent | **Contract (#27, second PR):** the hub redacts every declared secret value (plain, URL- and base64-encoded) and the home path from stderr and `activity.error`, and caps it at 4,000 characters. Adapter-written fields (raw result, warnings, assumptions) stay the adapter's duty, checked by `conformance/test_no_secret_in_outputs` |

## Moderate findings

| # | Finding | Resolution |
|---|---|---|
| A7 | Progress notifications are promised but unspecified | Build: `get_run_status` progress comes from an optional `progress.json` the adapter writes; conformance test with the first slow adapter |
| A8 | The HTML report has no content owner (title, answer) | Build: `render_report` takes `title` and `answer` text, escaped like engine text (T7) |
| A9 | Loading needs a static gate before any adapter code runs | Build: the loader validates the manifest and hashes the folder before import or exec; `conformance/test_load_gate` |
| A10 | The REopt golden test has no recorded input | Build: golden test from the recorded Q-003 response, no network |
| A11 | `content_hash` is undefined and line endings change it across platforms | **Contract (#27, second PR):** defined as SHA-256 over sorted relative paths and bytes; `.gitattributes` sets `eol=lf` for adapter folders |
| S6 | Prompt-injection limits: unbounded strings, unvalidated `normalized_result`, bidi and zero-width characters | **Contract (#27, second PR):** `maxLength`/`maxItems` on free-text Evidence fields; the hub validates `normalized_result` against the run type's `result_schema`; report strips bidi and zero-width characters (conformance) |
| S7 | OpenDSS scripts can run shell commands | Build: the HCA adapter loads only bundled feeders and sets `AllowDOScmd` off; conformance test |
| S8 | Lineage and file hashes are claimed but not verified | Build: the hub recomputes `used[].sha256` and checks lineage run ids exist; part of `conformance/test_evidence_cross_checks` |
| S9 | Windows path gaps in the schema regexes (reserved names, trailing dot, leading `-`, newlines) | **Contract (#27, second PR):** every string pattern's closing anchor is now the true end of the string, so a trailing newline fails; schema paths reject device names, trailing dots and a leading `-`; Evidence and run-output paths and adapter names reject device names |
| S10 | Secret scoping: a manifest could declare `PATH` or `PYTHONPATH` as a "secret" to steer the child | **Contract (#27, second PR):** secret names exclude a denylist of process-control variables |

## Minor findings

| # | Finding | Resolution |
|---|---|---|
| A12 | Failure path and idempotency details | Build: covered by `start_run` conformance tests |
| S11 | `.claude/settings.json` enabled the unpinned third-party CLI-Anything plugin for everyone who opens the repo | **Decision (Tung):** moved to the gitignored `.claude/settings.local.json` |
| S12 | CI's denylist job runs the PR's own script with the secret; `persist-credentials` is left on | Accepted while the repo is private and only the maintainer opens PRs; revisit at launch with the public-repo runbook (Q-009) |

## What changed in the design

- v0.1 keeps its scope; launch moves to February–March 2027.
- No federation in v0.1.
- Evidence has no `mods` field; reports compute the stamp.
- The contracts gain a run folder, file-input rules, a fixed Docker invocation, an environment allowlist, secret redaction and tighter path patterns (`spec/README.md`, the three schemas, threat model T2, T4 and T12–T14).
