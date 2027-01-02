# activeContext

## 2026-10-27 · Two-tier agent workflow (DEC-020) + private repo on TukuCorp

Goal: record the Opus-orchestrates / Codex-worker workflow as a decision backed by best-practice research, update the game plan (local + published artifact), then create private `TukuCorp/gta` and push the first commit.

- [x] Research best practice for frontier orchestrator + cheaper worker coding setups
- [x] Check local Codex CLI: `codex exec` flags (`-s`, `-C`, `-m`, `--output-schema`, `-o`) and the opencode-go model slug (`opencode-go/deepseek-v4.1-flash`)
- [x] Add DEC-020 (two-tier workflow) and revise DEC-009 (TukuCorp org, not personal account) in the brainstorm
- [x] Redact client names from the brainstorm before the first commit (CON-001; history goes public)
- [x] Write `AGENTS.md` (shared rules for Codex and Claude) + `CLAUDE.md` stub that imports it
- [x] Add `docs/agents/task-brief.md` template and `docs/agents/handoff.schema.json`
- [x] Update `docs/game-plan.html` and republish the artifact
- [x] `git init`, README, LICENSE, .gitignore, initial commit (DCO sign-off)
- [x] Create private `TukuCorp/gta`, push `main`

## Review

- Done: DEC-020 recorded, DEC-009 revised to TukuCorp, game plan updated (local file and artifact), repo created private and pushed.
- Not done (still step 0): `gta-work` repo, full community files, CI, denylist pre-commit hook. A Codex worker dry run on a real issue is still needed to confirm the `codex exec` command in AGENTS.md works end to end.

## 2026-10-27 · Design-phase gap analysis (blind spots)

Goal: find what a non-engineer, first-time OSS maintainer is likely missing from the brainstorm, game plan and artifact.

- [x] Read brainstorm, game plan, AGENTS/CLAUDE, docs/agents
- [x] Research in parallel: legal/licence/data, OSS maintainer practice, MCP security + upstream health (`research/2026-10-27_design-gaps-*.md`)
- [x] Write `reports/2026-10-27-design-phase-blind-spots-gap-analysis.md`

## Review

- 3 critical gaps (employer written consent, later withdrawn by DEC-026, MCP Tasks unsupported in Python SDK v2, launch scope), 8 high, 8 medium/low.
- Not yet folded into the brainstorm or game plan: waiting on Tung's decisions (GAP-01, GAP-03).
- 2026-10-27 follow-up: folded the gap analysis into the brainstorm (DEC-021 to DEC-024; revised DEC-005/006/011/013/015/017/019/020; Q-002 and Q-004 answered; Q-011 to Q-013 added), AGENTS.md (no agent sign-off, data-rights rule), README (NLR naming), and docs/game-plan.html + artifact (version 7). Not committed.

## 2026-11-09 · Visual PRD and user mods (DEC-025)

Goal: publish a visual PRD synthesized from the brainstorm, then make gta malleable through user mods on the Herdr and DeepSeek Harness pattern.

- [x] Build `docs/prd.html` and publish the artifact
- [x] Read Herdr mods and DeepSeek Harness creator mode, add the mods section to the PRD
- [x] Tung decided: audit trail locked, no sandbox
- [x] Record DEC-025 and the DEC-008/DEC-023 refinements in the brainstorm
- [x] Update the PRD and game plan (local files and artifacts)

## Review

- DEC-025 recorded and `AGENTS.md` updated, in the PR for issue #1.
- PRD stays a draft until Q-011, Q-005, the user calls, Q-003, Q-001 and Q-013 are settled.

## 2026-11-09 · Orchestrator may merge (issue #3)

- [x] Change the merge rule in `AGENTS.md` and `CLAUDE.md`
- [x] Revise DEC-017, DEC-020, DEC-024 and Q-007; add Q-014
- [x] Update the game plan and PRD (local files and artifacts)

## 2026-11-09 · Step 0 guardrails

Goal: finish the repo guardrails so secrets and client names can't enter history. Tung asked to execute these on 2026-11-09.

- [x] Private `gta-work` repo with an empty denylist (Tung fills it in)
- [x] Install gitleaks and pre-commit locally
- [x] #5 Hooks and minimal CI
- [x] #6 Codex worker dry run
- [x] #7 Community files

## 2026-11-10 · #6 Codex worker dry run

Goal: run the DEC-020 worker flow end to end on one small docs task: an ADR template in `docs/adr/` (AGENTS.md requires ADRs for new dependencies, but the folder doesn't exist).

- [x] Worktree `../gta-wt/6` on `docs/6-adr-template`; commit a failing repo-rule test there and confirm it fails
- [x] Write the brief from `docs/agents/task-brief.md`
- [x] Run `codex exec` as written in CLAUDE.md; record what breaks
- [x] Check the handoff, read the diff, re-run the acceptance commands, review
- [x] Push, open the PR, log the worker model and rework rounds on #6 (Q-010), merge

## Review

- Merged in #10. Run 1 was blocked: the worker couldn't commit (the worktree's `.git` is outside the sandbox) or run tests (no network, uv cache outside the sandbox). Run 2 finished after the fixes: workers leave changes uncommitted, each worktree gets an offline `.venv`, and briefs say to stop on any sandbox error.
- Still open: pytest `tmp_path` fails inside the Windows sandbox (#9), so workers run only the tests their brief names.
- Q-010 log: deepseek-v4.1-flash, 2 runs, 1 rework round caused by the workflow, ~95k then ~78k tokens.
- Separate follow-up: `ruff check tests` flags PLW1510 in `tests/test_scan_denylist.py` (ruff isn't in CI yet).

## 2026-11-14 · #7 Community files (finish step 0)

Goal: land the community files DEC-017, DEC-022 and DEC-024 require, closing step 0. Tung asked to finish step 0 on 2026-11-14.

- [x] Branch `docs/7-community-files`; add a failing repo-rule test listing the required files
- [x] Add the missing `SUPPORT.md`; review the drafts for CON-001 (no client names, no country-specific material)
- [x] Run the tests and hooks, commit (with the #6 notes left on main), push, PR, merge. Done: early PR #11, 2026-11-14.
- [x] Mark step 0 done in `docs/game-plan.html` and republish the artifact

## 2026-11-14 · #12 Step 1: close the evidence questions (Q-003, Q-006)

Goal: answer the two step-1 questions with evidence, record the answers in the brainstorm, and update the game plan. Tung asked to execute step 1 on 2026-11-14. Q-010 stays open: it needs 10 delegated issues.

- [x] Q-003: run one synthetic PPA-shaped job (custom load + tariff, PV, storage, PPA price) against the REopt API v3 at developer.nlr.gov; record limits and gaps
- [x] Q-006: download the latest OpenSustain.tech projects CSV, apply the category filter, count the funnel, hand-score 20 known tools on the DEC-016 rubric
- [x] Write `research/2026-11-14_*.md` findings; mark Q-003/Q-006 answered in the brainstorm (ASM-002 too)
- [x] Update `docs/game-plan.html`, `docs/prd.html` and both artifacts; PR, review, merge

## Review

- Q-003 answered: the REopt API v3 runs an on-site PPA case (custom load, TOU tariff, PV + storage, two-party ownership), optimal in ~3 min. Gaps: PPA price is an output, no offsite/virtual PPAs, response echoes an `api_key` to strip.
- Q-006 answered: 957 projects after the category filter, ~600 alive; rubric weights hold. Fix licence detection, the maintainer gate and OST coverage before automating. OST API data is CC-BY-SA-4.0 (DEC-016 revised; ADR needed before v0.2).
- Q-010 stays open until 10 delegated issues.

## 2026-11-14 · #15 No employer consent needed, by design (DEC-026)

Goal: make gta independent of any employer. Tung confirmed on 2026-11-14 that the employment contract does not cover personal tool creation, and asked to apply every step.

- [x] Repo-local git identity: Tung Ho, `tukumalu` noreply email; repo-local credential helper and `GH_TOKEN` for gh as `tukumalu`
- [x] Hook + test: block commits whose author email is not a GitHub noreply address
- [x] Remove the employer credit (README), copyright to "The gta Authors", CODEOWNERS to `@tukumalu`
- [x] DEC-026, Q-001 answered, CON-006/DEC-009 revised; supersede notes in the legal research and gap report; ADR 0001 ownership and provenance
- [x] AGENTS.md and CLAUDE.md identity rules; game plan, PRD and artifacts
- [x] PR, checks, merge as `tukumalu` (#16)

## 2026-11-14 · #17 Step 2: record Tung's decisions

- [x] Ask the step-2 questions; record answers for Q-005, Q-007, Q-008, Q-009, Q-011 to Q-014 in the brainstorm (DEC-024 revised)
- [x] Update AI_POLICY.md, GOVERNANCE.md, AGENTS.md merge rule, README/CITATION/.zenodo names (gta-2030)
- [x] Update the game plan and PRD (local files and artifacts); PR, merge as `tukumalu`

## Review

- Decided: PPA launches; name `gta-2030`; no event target; no human reviewer in v0.1; Tung signs the launch commit and merges core changes after launch; public repo in TukuCorp after the org cleanup; Q-007/8/9 defaults.
- Only Q-010 stays open. Next: step 3 (glossary + ADRs).

## 2026-11-14 · #19 Step 3: glossary and first ADRs

- [x] Tung settled four terms: mod = user-added only (shipped = built-in), one status ladder (listed for catalog entries; stub/wrapped/certified for parts), one run → one Evidence record, engine + MCP tool (not "tool")
- [x] Write `CONTEXT.md`
- [x] ADRs 0002–0006: engine-agnostic hub over CLI adapters; start/status/result instead of MCP Tasks; hosted REopt API; agent-chained playbooks; locked audit trail with unsandboxed mods
- [x] Remove the country-specific module path from the brainstorm (CON-001); open #20 for the wider sibling-repo cleanup
- [x] Game plan + artifact; PR, merge

## Review

- `CONTEXT.md` defines 40-odd terms in seven groups. ADR candidates that failed the three tests (catalog licence: not yet decided; Evidence field names: folded into 0006) were skipped.
- Next: step 4, the PRD final (needs GAP-16 user calls) and step 5, contracts.

## 2026-11-14 · #22 Step 5: contracts

Goal: the contracts that define correct behaviour before any hub or adapter code (AGENTS.md "contracts first").

- [x] ADR 0007: jsonschema + PyYAML as test-only dependencies; CI installs them
- [x] Red: `tests/test_spec_contracts.py` (examples validate, audit-trail fields rejected from adapter output, mod runs need a stamp)
- [x] `spec/adapter.schema.json`, `spec/run-output.schema.json`, `spec/evidence.schema.json` (PROV names) + PPA examples
- [x] `spec/README.md`: CLI contract and the hub's MCP tool list
- [x] `docs/security/threat-model.md` (DEC-023), each control named as a conformance test
- [x] Game plan + artifact; PR, merge

## Review

- `/code-review` (medium) found 10 issues: 8 fixed with tests first (path escapes in schema and raw-result paths, unchecked timestamps and URLs, a weak command guard, untested and unguarded conditionals, empty versions, unpinned transitive test deps → hashed `requirements-test.txt`); 1 moved to a hub conformance check (stamp/lineage cross-checks, which JSON Schema can't express); 1 dismissed (`gta-2030` in `$id` is the Q-012 public name).
- 72 tests pass, including a clean `--require-hashes` install as CI does it.

## 2026-11-18 · #9 pytest tmp_path inside the worker sandbox (delegated to GLM 5.3)

Goal: tests that use `tmp_path` pass inside the Codex `workspace-write` sandbox, so workers can run the full suite. Tung asked on 2026-11-18 to delegate the next coding step to OpenCode GLM 5.3 (`opencode-go/glm-5.3`) and review it, nothing further.

- [x] Worktree `../gta-wt/9` on `chore/9-sandbox-tmp-path` from main; offline `.venv`
- [x] Red: `tests/test_scan_denylist.py` errors at setup inside the sandbox
- [x] Brief + `codex exec -m opencode-go/glm-5.3`
- [x] Review: diff, acceptance re-run in the sandbox, full suite outside (/simplify, /code-review not run)

### Results (2026-11-18)
- GLM 5.3 run 1 was killed for low memory; run 2 was stopped on request. Moved to `opencode-go/deepseek-v4.1-flash` in Herdr. It looped on re-checks, wrote no handoff, and was stopped. It left 13 test folders, which were removed from outside the sandbox.
- Acceptance passes: 16/16 denylist and 22/22 full suite inside the sandbox (twice), and 22/22 outside.
- Not merge-ready: `tests/conftest.py` (49 lines) replaces `tmp_path_factory` for every run, so `--basetemp` and pytest retention are ignored outside the sandbox too. It still depends on `_retention_policy` implicitly. Rework: make it smaller, or apply it only inside the sandbox. Uncommitted.

### Results (2026-11-19)
- Reworked by the orchestrator: an opt-in `--worker-sandbox` flag (`tests/conftest.py`, 37 lines) builds `tmp_path` under `.tmp/` only when passed. Root cause: Python ≥3.12.4 on Windows turns `mkdir(mode=0o700)` into an owner-only ACL that the sandbox's restricted token can't open, and `%TEMP%` is outside the workspace. A Python 3.12 venv fails the same way.
- Sandbox: 22/22 with the flag (twice), 16 errors without it. Outside: 22/22 either way. Merged as #23. CLAUDE.md and the task brief now use the flag.

## 2026-11-19 · #24 Bank and grid flagship examples

Goal: close the gate item "one example per flagship validates against the schemas" (PPA done in #22). Stacked on #22, whose push waits on the `workflow` token scope.

- [x] Red: list the new examples in `EXAMPLE_SCHEMAS`, plus a TRISK-derives-from-PACTA test and evidence-id checks over every Evidence example
- [x] `pacta.adapter.yaml`, `trisk.adapter.yaml` (docker), `opendss-hca.adapter.yaml` (python)
- [x] `pacta.evidence.json`, `trisk.evidence.json`, `opendss-hca.evidence.json` (values illustrative, marked in warnings)
- [x] Full suite (84 pass), game plan + artifact (v16)
- [x] PR #26 after #22 merged (#25)

### Results (2026-11-19)
- 6 examples added; 84 tests pass. TRISK licence mismatch upstream (LICENSE GPL-3.0, DESCRIPTION LGPL >= 3): GPL-3.0-only recorded. Docker digest and hashes are illustrative; golden outputs replace them per adapter.
- `/code-review low` returned nothing (forked run ended after 1 tool call); manual review instead. Re-run `/code-review` before merging.
- Fresh-context review (code-reviewer agent; `/code-review` forked runs came back empty twice) found 4 issues, fixed: HCA values off the 50 kW step, one binding-limit count for PV and storage, TRISK lineage not backed by a PACTA output, stale spec README line. Added a manifest↔Evidence consistency test (88 pass).
- Open for Tung: the IEEE 13-node feeder file is BSD-3-Clause (as shipped with OpenDSS), not in the AGENTS.md fixture list (CC0, CC-BY, public domain, gta-generated). Decide before the HCA adapter's fixtures land.

## 2026-11-19 · #27 Step 6 design review and #28 step 7 full CLAUDE.md + CI checks

Tung asked on 2026-11-19 to implement steps 6 and 7.

- [x] #27: architecture-critic + security-auditor over the design (6 + 5 serious, merged to 8)
- [x] Tung's calls: keep the v0.1 scope and move the launch; defer federation to v0.2; compute the mod stamp from lineage (DEC-025 revised); move the CLI-Anything plugin to local settings
- [x] #28: pyproject tool config, ruff/pyright strict/vulture/deptry clean, `requirements-dev.in/.txt` hashed, CI `lint` + `pr-size` jobs, ADR 0008, full CLAUDE.md, CONTRIBUTING step 6
- [x] #28 PR #29: review fixed the local pyright and ruff commands; merged
- [x] #27 PR #30 (merged after a review round removed 4 stale claims): review report, decisions (DEC-006/019/025 revised), remove `mods` from Evidence, defer federation, plugin move, game plan + PRD
- [x] #27 second PR: contract hardening (run folder + file inputs, interpreter + env, Docker invocation, secret redaction, path regexes, standalone PySAM example)

### Results (2026-11-19)
- Step 7: CI now runs `lint` (ruff, pyright strict, vulture, deptry) and `pr-size`; it caught a leftover import on its first real PR. import-linter joins with the first package (ADR 0008).
- Step 6: all 8 serious findings are resolved, 4 by Tung's decisions and the rest by contract changes with 27 new red-first contract tests (114 total). Moderate items are listed as hub conformance tests in `docs/reviews/2026-11-19-design-review.md` and threat model T12–T14.
- Open: S12 (CI denylist job runs the PR's own script with the secret) is accepted while the repo is private and comes back with the launch runbook; the BSD-3 IEEE feeder licence question is still Tung's.

## 2026-11-19 · #43 Step 8 build plan, then M1

Tung asked on 2026-11-19 to implement step 8 (/plan → code).

- [x] `plans/2026-11-19-v0.1-build-plan.md`: six milestones to 2027-02-28; M1 split into one issue per PR (#32–#37, #45, #46 after review), M2–M6 tracking issues (#38–#42)
- [x] Plan PR #44 (review: 10 findings fixed; #45, #46 added), merged; game plan + artifact v18
- [x] M1.1 (#32): PR #47 merged. Loader, `gta check`, ADR 0010, import-linter. Review: round 1 found 8 issues (load-gate gaps), all fixed; round 2 found no new issues, plus 2 small fixes. 153 tests pass
- [x] M1.2 (#33): PySAM adapter, branch `feat/33-pysam-adapter`
  - [x] Red: `tests/adapters/test_pysam.py` (golden run on the synthetic profile, array vs file input, stdout against `run-output.schema.json`, `version`, failed run) fails
  - [x] `scripts/synthetic_pv_profile.py` → `tests/golden/pysam/pv_generation_8760_kw.csv` (CC0, deterministic, CF 16.8 %). Done inline: smaller than a worker brief
  - [x] `adapters/pysam/`: manifest, input and result schemas, `gta_pysam` CLI, `requirements.in` + hash-pinned `requirements.lock`. Found: a PySAM `Outputs` group read after its model is freed segfaults; solving for a price needs `en_electricity_rates=1`
  - [x] Engine is NLR-PySAM 8.0.0 (the only NLR release): manifest and spec examples move to `>=8,<9` / 8.0.0
  - [x] ADR 0011: adapter-only dependency, `.pth` path rule for #34, per-adapter deptry
  - [x] Green (160 pass), all DEC-018 checks, /simplify (4 angles; fixed: defaults read from the schema, test helper, staging copy, hoisted trig, per-adapter deptry, `.pth` rule in ADR. Skipped: one model run twice, uv in the fixture (CI has no uv), merging the duplicate manifest with the spec example)
  - [x] /code-review (medium): 7 findings; fixed 6 (input and write errors now a failed run, one generation source enforced, non-converged solver fails, target_irr range, deptry regex anchored, cross-platform tolerances); 1 was already done
  - [x] PR #48 merged; CI on Linux 160 passed (golden matched off Windows); game plan + artifact
- [x] M1.3 (#34): run folders, staging and the runner (see its own section)

## 2026-11-19 · #34 M1.3 run folders, staging and the runner

Tung said "Proceed" after #33. Branch `feat/34-runner`.

- [x] Red: `tests/conformance/test_runner_threats.py` (T1 `test_no_shell`, T2 `test_path_confinement`, T3 `test_run_ids_unguessable`, T13 `test_isolated_interpreter`) on a stdlib-only echo fixture adapter; a real PySAM run through the hub in `tests/adapters/test_pysam.py`
- [x] `hub/staging.py`: `gta-file` inputs confined to the inputs folder (UNC, device, link, `..` rejected), staged read-only at `inputs/<sha256>/<name>`; earlier-run files as `run_<id>/<file>`
- [x] `hub/runner.py`: 128-bit run ids, `envs/<name>` from `requirements.lock` (`--require-hashes --only-binary`), `.pth` path rule, `python -I`, env allowlist plus declared secrets, timeout, no shell, run-output validated
- [x] Spec: README run-folder and file-input rules, examples' `inputs/` paths content-addressed; ADR 0012
- [x] All checks, /simplify, /code-review (medium: hub/ and spec/), PR, merge, game plan + artifact
  - [x] Green, all DEC-018 checks; /simplify (4 angles; fixed: one run-id pattern and one `run_folder` check that rejects links, `Adapter.schemas` from the hashed bytes instead of a re-read, cached spec schemas, per-folder link check instead of comparing resolved paths, one read-and-hash path, Python version in the env stamp, shared `schema_error` in the PySAM tests, 1 s hang. Skipped: content-addressed env folders and a `gta-run:` scheme (later, if #35 needs them), streamed hashing, `--without-pip` (the hub's uv venv has no pip))
  - [x] /code-review (medium): 8 findings; fixed 4 with red tests first (process-tree kill on timeout, a leftover partial no longer blocks staging, `gta-file` only on top-level string properties so nothing nested reaches the adapter unconfined, non-string values rejected); deferred 2 to #45 (result-schema and raw-result hash checks, secret redaction in errors); 2 nits noted (failed runs as lineage, env build lock for #35)
  - [x] PR #49 merged; CI on Linux 185 passed (two test-only fixes: venv symlink, PEP 538 LC_CTYPE); game plan + artifact
- [x] M1.4 (#45): Evidence records, result validation and redaction (includes the two findings deferred from #34)

### Review
185 tests pass, 1 skipped (POSIX-only FIFO). Hub at 493 lines of the ~1,500 budget. A real PySAM run completes through the hub in its own run folder with a content-addressed input.

## 2026-11-20 · #45 M1.4 Evidence, result validation and redaction

Tung asked for the next three steps unattended (#45, #35, #46). Branch `feat/45-evidence`.

- [x] Red: `tests/conformance/test_evidence_threats.py` (T4 `test_error_redaction`, `test_no_secret_in_outputs`; T5 `test_no_token_passthrough`; T8 `test_evidence_cross_checks`; T14 `test_result_matches_result_schema`); the PySAM hub run's Evidence validates
- [x] `hub/evidence.py`: redaction (plain, URL-, base64-encoded secrets; home path; 4,000 cap), the record, cross-checks, `evidence.json` written last
- [x] Runner: `normalized_result` against `result_schema`, raw result re-hashed, lineage runs must have succeeded and earlier-run files must match their recorded hash
- [x] Spec README + ADR 0013
- [x] All checks, /simplify, /code-review (medium), PR, merge, game plan + artifact
  - [x] Green, all DEC-018 checks; /simplify (4 angles; fixed: origin set by the loader, `record` builds the activity, one `ended` path, `ended_at` never before `started_at`, lazy version, a home-path helper instead of an empty Redactor, shared `read_file`; skipped: the double read of an earlier record, validator caching, streamed hashing, a `used`-entry helper)
  - [x] PR #50 merged; CI on Linux 195 passed; game plan + artifact (v22)
  - [x] /code-review (medium): 8 findings; fixed 3 important with red tests first (a short secret corrupted hub ids and hashes, now only adapter text is redacted; a raw result carrying a secret now fails the run; an earlier-run file is now passed as a staged copy, closing the check-then-read gap) and 3 nits (all record problems reported, hub file names reserved as raw results, `activity.run_id` checked); noted 2 (a hub-built invalid record raises; path-based origin until M3)

## 2026-11-20 · #35 M1.5 MCP server with the run tools

Second of the three unattended steps. Branch `feat/35-mcp-server`.

- [x] ADR 0014: `mcp>=2.3,<3` (MIT) as a runtime dependency; lock recompiled
- [x] Red: `tests/conformance/test_mcp_threats.py` (T9 `test_no_install_tool`: the exact tool list at each step; start, status, result, idempotency key, rejected inputs as tool errors on the echo adapter); an in-process MCP client drives the real PySAM run
- [x] Runner split: `start_run` validates and stages synchronously, the engine runs in the background; env builds serialized per adapter
- [x] `hub/server.py`: `list_parts`, `describe_run_type`, `start_run`, `get_run_status`, `get_run_result`; `gta serve` over stdio
- [x] Spec README, ADR, all checks, /simplify, /code-review (medium), PR, merge, game plan + artifact
  - [x] Green, all DEC-018 checks; /simplify (4 angles; fixed: one run-type lookup, `Pending` carries spec and data root, `discover` moved to the loader, one tool-error boundary that scrubs the home path, finished runs read from memory, MCP SDK imported only by `gta serve`; skipped: folder-based run state and env lock (ADR 0014 accepts), narrowing the start lock (tool calls already run on worker threads), env warm-path cache, deleting the test-only `execute_run`)
  - [x] /code-review (medium): 8 findings; fixed 4 with red tests first (a key reused for a different request is a tool error; a duplicate adapter name is a stub, never a replacement; `gta serve` tested over real stdio) plus a worker failure reported as `failed` and stub reasons scrubbed; noted 3 nits (pool shutdown on disconnect, the start lock, `version()` needs the checkout) and the PR size
  - [x] PR #51 merged; CI on Linux 203 passed

## 2026-11-20: M1.6 (#46) render_report takes a title and an answer

- [x] ADR 0015: `title` (≤200) and `answer` (≤4,000), required plain text from the agent, escaped and bidi-stripped like engine text, labelled as the agent's words, never stored in Evidence
- [x] Spec tool table, threat model T7 and T14 name both fields
- [x] Game plan + artifact (M1: #35 and #46 done; next #36)
- [x] /code-review (medium): 5 nits; fixed 4 (non-empty fields, lengths counted in code points before stripping, agent text never shapes the report path, a named T14 limit test for #36); skipped an xfail placeholder (#36 writes the tests red first)
- [x] PR, merge

## Review (#46)
Docs-only contract change; no code, so no new test (the T7/T14 report tests in #36 must cover both fields, as ADR 0015 says).

## 2026-11-20 · #36 M1.7 offline HTML report, then #37 M1.8 gta doctor

Tung asked to finish what was pending, then the next two steps (#36, #37). Pending from #46: only two stale checkboxes, now ticked. The golden HTML case is done inline: it is the renderer's own output, smaller than a worker brief.

#36, branch `feat/36-report`:
- [x] Red: `tests/conformance/test_report_threats.py` (T7 `test_report_escapes_engine_text`, T14 `test_report_strips_bidi`, `test_report_bounds_title_and_answer`); golden report from the spec example records; the stamp from `pysam-mod.evidence.json` anywhere in the lineage; `render_report` from an MCP client on the real PySAM run
- [x] `hub/report.py`: lineage walk, stamp, escaped and stripped text, a CSP that blocks scripts and remote loads, a hub-chosen path under `reports/`
- [x] `render_report` MCP tool; the exact tool set updated
- [x] All checks, /simplify, /code-review (medium), PR #53, merge
  - [x] /simplify (4 angles; fixed: `InputError` reused for report errors, `seed` writes through `evidence.write`, the bounds test needs no run, duplicate tests folded into the golden test, dead test code; skipped: an escaping builder type (the tag-allowlist test and CSP guard it), moving the hidden-character filter to `evidence` until a second user needs it, a `reports/` helper in staging, deque, validator caching)
  - [x] /code-review (medium): 4 findings; fixed 1 important red-first (the hidden-character list missed tag characters, variation selectors, soft hyphen, controls and line separators; it now strips by Unicode category) and 2 nits (the golden file holds `{version}`; the report is written whole, then renamed); skipped a cap on run ids (a lineage can only name runs on disk)

#37, branch `feat/37-doctor`:
- [x] Red: doctor on the echo fixture with `GTA_ECHO_TOKEN` set and unset, the value never printed in any form; `gta doctor --data-root` on the real PySAM environment reports engine 8.0.0
- [x] `hub/doctor.py`: Python, Docker (needed or not), each adapter's environment and engine version, each declared secret, stubs; a fix for each problem
- [x] `gta doctor` command and `doctor` MCP tool (the engine check lives in `runner.engine_version`, which launches `version` like a run)
- [x] All checks, /simplify, /code-review (medium), PR, merge, game plan + artifact
  - [x] /simplify (4 angles; fixed: one `_launch` for runs and `version`, so doctor kills the whole tree on timeout too; environment-build errors redacted; `doctor()` returns `ok`; one default data root; shared `ENCODED`; merged duplicate tests. Skipped: parallel env builds (one adapter today), caching the doctor report, a Docker runtime dispatch (reworked in #40), dropping the Python check (the spec names it))
  - [x] /code-review (medium): 6 findings; 1 false positive (the SDK already runs sync tools on a worker thread); fixed an `OSError` from an unwritable data root or broken interpreter becoming a failed check, an empty secret reported as empty (red-first), a non-zero `version` exit, and a progress line for the CLI; skipped tests for `version` timeout, garbage and length (the echo `version` has no failure modes; the timeout path is shared with runs and tested there)

### Paused (2026-11-20, at Tung's request)
- #36: merged as PR #53 (CI green).
- #37: PR #54 open, CI was running at the pause, **not merged**. It also carries the `docs/game-plan.html` line (M1: #36, #37 done; next the /codebase review and the alpha tag); the published artifact is **not yet updated**.
- Left to do for #37: merge #54 once CI passes (author is tukumalu), publish the game plan artifact, tick the last box above.
- Next after that (M1 close): the `/codebase` architecture review, then tag `v0.1.0-alpha.1`.
- Resumed 2026-11-20: CI green, PR #54 squash-merged (a2c93ce), game plan artifact v24 published.

## 2026-11-20 · M1 close: /codebase architecture review, then tag v0.1.0-alpha.1

- [x] Review hub/ (1,337 of ~1,500 lines; the 1,436 first quoted included the PySAM adapter) and adapters/pysam; report `reports/architecture-review-20261120.html`
  - 1 run store owns the run-folder layout (Strong, top pick) · 2 one owner for the run lifecycle, delete `execute_run` (Strong) · 3 parse the manifest at load, runtime seam with #40 (Worth exploring) · 4 one exit point scrubs outgoing text (Worth exploring)
- [x] Tung: "follow top recommendation" → #55, branch `refactor/55-run-store`
  - Decisions: `hub/runs.py` sits just above `loader`; `InputError` and `read_file` move there too (staging would otherwise import runs and vice versa); staging keeps user-file confinement and the content-addressed `inputs/` copies
  - [x] Enforcement first (e15b85c): `test_only_the_run_store_knows_the_run_folder_layout` failed on 8 real lines in evidence, runner and staging
  - [x] Refactor: run id, folder, `input.json`, `evidence.json` write (T8 checks) and validated read, succeeded-run lookup, one `raw_file` read-and-verify for both the adapter's own and an earlier run's raw result
  - [x] /simplify (4 angles; fixed: `input.json` literal in runner and added to the rule, one `runs.folder`, one `raw_file` instead of two hash checks, `create` builds one dict; skipped: a run handle that hides the folder (with candidate 2), moving `InputError` to loader, an AST-based rule, the pre-existing double read of an earlier record, renames and import style)
  - [x] /code-review (medium): 4 nits, all fixed (run id back in raw-file errors, the rule scans `hub/**`, shadowing locals renamed); no doc pins the old wording
- [x] PR #56 merged (be240f5); CI 4/4 green
- [x] Tag `v0.1.0-alpha.1` (#57): exit test `test_an_mcp_client_drives_the_run` and 52 conformance tests pass on main; game plan marks M1 done and ticks the conformance gate item (T1–T5, T7–T9, T13, T14 tested). Done: tag v0.1.0-alpha.1 on 39e5f31, 2026-11-20; early PR #58.

### Review (#55)
226 tests pass, 1 skipped; pyright, ruff, vulture clean. Hub at 1,370 lines (+33 for the new module's header, imports and constants), 130 under budget. No behaviour change except clearer raw-result error text.

## 2026-11-20 · #59 One owner for a run's lifecycle (review candidate 2)

Tung said "Proceed" after the alpha tag; candidate 2 goes before M2 because M2's chained runs build on it. Branch `refactor/59-run-lifecycle`.

- [x] Red: the echo helper and the PySAM hub run go through `Runner.start` + `wait` (fails: no `Runner`)
- [x] `hub/runner.py`: `Runner` owns pool, futures, idempotency keys and lock; `start`/`status`/`record`/`wait`; `execute_run` deleted, `_prepare`/`_complete` private; key reuse and unfinished runs are `InputError`, a hub crash `RunError`
- [x] `hub/server.py`: tool definitions, adapter lookup and the tool-error mapping only
- [x] Enforcement: prove pyright's `reportPrivateUsage` fails on a scratch import of `_prepare`
- [x] All checks, /simplify, /code-review (medium), PR, merge. Done: early PR #60, 2026-11-20.
  - Proven: a scratch `from hub.runner import _prepare` in `hub/server.py` fails pyright with `reportPrivateUsage`
- [x] /simplify (4 angles; fixed: dropped the per-folder `Runner` cache in the echo helper (it never hit and kept pools alive), one data root on the runner, the adapter lookup raises `InputError` inside the tool-error boundary; skipped: the lock around staging and in-memory finished runs and keys (ADR 0014, #35), a shared start-and-wait test helper (two callers), one decorator for every tool's errors (review candidate 4))
- [x] /code-review (medium): 5 nits; fixed 1 (this checklist); 2 false positives (pool threads exit once a `Runner` is garbage: 0 left after 15 runs; an environment `RunError` is already a failed run in `_complete`, never wrapped); skipped Runner-level duplicates of the MCP idempotency and crash tests (the higher level already covers them) and keeping a second `data_root` on `Hub`
- [x] PR, merge. Done: early PR #60, 2026-11-20.

### Review (#59)
226 tests pass, 1 skipped; ruff, pyright strict, vulture, import-linter, deptry clean. Hub 1,370 → 1,368 lines. `hub/server.py` lost its pool, futures, keys and lock; every test now starts runs through `Runner.start`, the path `start_run` takes.

## 2026-11-20 · M2 PPA flagship (#38): split, then M2.1

Tung said "Proceed" after #59. Calls on 2026-11-20: PySAM takes REopt's generation through a file plus a JSON pointer; REopt is tested as golden halves plus a weekly live run; the Process Run Crate goes beside every report.

- [x] Split into #61–#67; plan section "M2: PPA flagship"
- [x] Plan PR, merge; game plan + artifact. Done: early PR #68, 2026-11-20.
- [x] M2.1 (#61) REopt API adapter. Done: early PR #69, 2026-11-20.

### M2.1 (#61), branch `feat/61-reopt-adapter`, merged as #69 (eb2e1f4)
- [x] `scripts/synthetic_site_profiles.py` → `tests/golden/reopt-api/load_8760_kw.csv`, `tou_rates_8760.csv` (CC0, byte-identical on re-run); `onsite_ppa.input.json`
- [x] `adapters/reopt-api/`: manifest (from the spec example), input schema, empty lock (pip accepts it, exit 0), `gta_reopt_api` with `request`, `scrub`, the API client (key only in `X-Api-Key`, redirects refused, deadline 1,380 s under the 1,500 s timeout) and the CLI
- [x] Recorded 2026-11-20 with DEMO_KEY (second attempt, in the foreground; the first was stopped for low system memory): `optimal`, REopt.jl 1.0.1, the key accepted in `X-Api-Key`, the same numbers as the Q-003 spike (941.2 kW PV, 203.8 kW / 992.8 kWh, payment $155,571, $0.1036/kWh implied)
- [x] `onsite_ppa.result`, result schema, golden tests (request half, result half, scrub, non-optimal, bad profiles, `base_url`, a keyless hub run). The keyless hub run caught a real bug (a failed run omitted `assumptions`/`warnings`). import-linter independence contract "adapters never import each other" (proved on a planted import); `gta_reopt_api` in the hub's forbidden imports. /simplify: poll 60 s (DEMO_KEY ~10 calls/h), one session data root so the adapter env builds once, the regex rule replaced by import-linter, pytest `pythonpath` instead of `sys.path.insert`; kept the `Result` dataclass and recursive `scrub` (echo depth unknown); CI deptry for the adapter
- [x] All checks, /simplify, /code-review (medium; fixed: unexpected response shape now a failed run, deadline counts a whole poll, 2 poll retries; skipped: synthetic weekdays assume a Monday start, the pysam doctor test's placeholder key), PR #69, CI green, squash-merged 2026-11-20

## 2026-11-20 · M2.3 (#63): PySAM generation from an earlier run, branch `feat/63-pysam-generation-pointer`
Design: the hub already stages `run_<id>/raw_result.json` and adds the run to `wasDerivedFrom`, so only the PySAM adapter changes. REopt has no total-PV kW series; only `outputs/PV/production_factor_series` × `size_kw` matches year-one output (1,501,288 vs 1,501,287 kWh; the to-load/storage/grid series sum to 1,450,195). A pointer cannot multiply, so PySAM gains a generic `generation_per_kw` flag (the series is per kW of `system_capacity_kw`). The existing `generation_profile` field takes the JSON file, so no public field is renamed (the issue says `generation_file`).
- [x] Failing tests (5, all red for the right reason, then green): hub chain (echo `replay` run of the recorded REopt response → PySAM run; lineage; year-one kWh), bad pointer / non-array / wrong length are failed runs, schema rejects a pointer without a profile and a malformed pointer
- [x] Echo fixture `replay` run type
- [x] Schema: `generation_pointer` (RFC 6901), `generation_per_kw`; adapter reads JSON + resolves the pointer
- [x] Spec example, adapter.yaml description
- [x] Checks, /simplify, /code-review (medium). Fixed: RFC 6901 indexes (no leading zero), a non-JSON profile names the problem, capacity basis stated for generation_per_kw, test values read from the recording, `used` matched by path, the echo replay branch in one place. Skipped: restricting generation_per_kw to the pointer path, a trailing newline the pattern lets through (fails later as "names nothing")

## 2026-11-20 · M2.4 (#64): the PPA playbook as an MCP prompt, branch `feat/64-ppa-playbook-prompt`
- [x] Failing tests first: T9 pins the prompt set `{"onsite-ppa"}`; each prompt returns its playbook text; each playbook's ```json `<adapter> <run_type>` example passes that input schema (proved on a planted `generation_per_kwh`); the PySAM pointer resolves to 8,760 values in the recorded REopt response
- [x] `playbooks/onsite-ppa.md`; `hub/server.py` serves each built-in playbook as a prompt (+15 lines, hub 1,383)
- [x] spec/README.md playbook line, threat model T9 row, game plan (#63 ✓)
- [x] /simplify, /code-review (medium). Fixed: empty playbook no longer crashes startup, PLAYBOOKS in loader, no-PV stop step, no hard-coded cost, a mod fixture playbook proves mods are ignored. Skipped: wheel packaging (spec/ and adapters/ do not ship either until #42), cited output-field check

## 2026-11-20 · M2.5 (#65): Process Run Crate beside every report, branch `feat/65-process-run-crate`
- [x] Profile checked live: Process Run Crate 0.6 on RO-Crate 1.3 (not the 0.5 the research note had); ADR 0016
- [x] Failing tests first (golden crate, every run and file with hashes, required properties, the mod named), then `hub/crate.py` and `render_report` writing the crate before the page
- [x] The spec examples disagreed on the REopt raw result hash; fixed, and a lineage that disagrees on a file hash now gets no report
- [x] Checks, /simplify, /code-review (medium). Fixed: hidden characters stripped from every crate string (T14, proved by removing the strip), a later mention adds a missing licence, the record read through the link guard, `crate.folder` owns the suffix, `visible` moved to evidence.py. Skipped: percent-encoding ids (paths are `[A-Za-z0-9_.-]`), dropping the `subjectOf` record link. Hub 1,529 lines

## 2026-11-20 · M2.2 (#62): weekly live REopt drift check, branch `feat/62-weekly-live-reopt`
- [x] `test_live_a_hub_run_matches_the_recording`: skipped unless `GTA_LIVE=1`; one hub run with the repo key, Evidence valid, sizes and price within 5% of the recording
- [x] `.github/workflows/live-reopt.yml`: Mondays 06:17 UTC and `workflow_dispatch`, fails loudly without the secret
- [x] /code-review (medium). Fixed: an issue opens when a scheduled run fails, Python 3.11 pinned with setup-python, engine version and year-one kWh compared too, skipped without a key. Kept weekly (Tung, 2026-11-20) over ADR 0004's nightly. Note: GitHub disables schedules after 60 days without repo activity
- [x] PR #74 merged; manual dispatch run 44709693195 passed (1 live hub run, 3 min)

## 2026-11-20 · M2.6 (#66): recorded agent run, branch `docs/66-recorded-agent-run`
- [x] Headless Claude Code (sonnet 5.5) over `gta serve`, gta MCP + `sleep` only; two DEMO_KEY attempts hit 429 (filed #76), third with the maintainer's key (Tung, 2026-11-20) succeeded: REopt → PySAM → report + crate
- [x] `docs/examples/onsite-ppa/`: transcript (data root and client temp masked, no init block), Evidence, report, crate; raw results, input.json (absolute paths, review finding) and staged CSVs left out; key and private names scanned for, none found
- [x] `tests/test_examples.py`: Evidence validates; the crate's runs are exactly the transcript's `start_run` results, lineage inside them (proved on a tampered transcript)
- [x] /code-review (medium): 1 important (input.json held absolute paths: dropped), 4 nits fixed; PR #77 merged (4592f7b), CI green; game plan artifact v29

## 2026-11-20 · M2.7 (#67): gta-work alpha pin
- [x] `gta.pin` (v0.1.0-alpha.1 @ 39e5f31), clone-and-verify setup, smoke test (doctor + one PySAM run over `gta serve`) passed locally; gta-work PR #1 merged; dogfood issues #75, #76

## 2026-11-20 · M2 close: /codebase architecture review, then tag v0.1.0-alpha.2
- [x] Review hub/ and adapters/; report `reports/architecture-review-20261120-m2.html`
  - 1 staging fills schema defaults (Strong, top pick) · 2 delete the spec example manifests that copy real ones (Strong) · 3 hub hashes raw results (Worth exploring, amends ADR 0013) · 4 render_report owns both outputs (Worth exploring)
- [x] Tung: "1,2" → #78 (staging fills defaults), #79 (delete copied manifests)
- [x] #78: repo rule `test_adapters_never_read_their_own_schemas` failed on both adapters; echo conformance test failed on a missing default; `staging.with_defaults`, adapters drop `DEFAULTS`; hub 1,539 lines (+10)
  - /code-review (medium): 1 important (the re-record script crashed without defaults: fixed, proved it builds the golden request) and 5 nits; fixed 4 (defaulted file fields staged, filled inputs validated and deep-copied, rule scans subpackages, spec says defaults arrive filled); skipped adapter golden tests using `with_defaults` (the conformance test covers it)
- [x] #79 PR #81 merged (807bfde), CI 4/4
- [x] PR #82 merged (f081223), #38 closed; tagged `v0.1.0-alpha.2` on f081223 and pushed
- [x] gta-work pin → alpha.2 (gta-work PR #2, 748b59a); smoke passed, same result as alpha.1, input.json now holds defaults; doctor fails without an NLR key → smoke falls back to DEMO_KEY, filed dogfood #83
- [x] #78 PR #80 merged (20214ca), CI 4/4
- [x] #79: rule `test_no_spec_example_copies_a_real_manifest` failed with a copy present; contract and loader tests read `adapters/<name>/adapter.yaml` (example until the adapter exists); copies deleted; 254 pass
  - /code-review (medium): 1 important (direct pacta loads would break when that adapter lands: routed through `manifest_path`), README row fixed; skipped the fallback being dead for built adapters, preconditions on real manifests, and the dated review report

## 2026-11-21 · M3 (#39): mods and the creator guide
Tung: mods in `<data root>/mods/`; check = load gate + a real example run per run type; pass recorded by content hash; example mod = LCOE.
- [x] Split into #84–#88; build plan M3 section
- [x] M3.1 (#84) spec + ADR 0017: mods folder, example inputs, recorded pass
  - /code-review (medium): 5 important fixed (pass is not an approval; `check --data-root`; earlier-run files as example copies; re-hash a mod before each run; discovery across two folders by manifest name), 2 nits fixed (scratch root and network; conformance check vs tests); skipped editing ADR 0014 bullets (ADRs are not edited; its status points to 0017)
- [x] M3.2 (#85) hub loads mods through the same `discover`; T10 tests (7), gate tests failed with gates removed; hub 1,581
  - /code-review (medium): 3 important + 3 nits fixed (re-hash next to launch, gate before clash, linked root rejected); /simplify: checks arg not callback, one re-hash, link check in read_folder
- [x] M3.3 (#86) `gta check` runs the conformance check and records the pass; 7 CLI tests; hub 1,659
  - /code-review (medium): 2 important fixed (unwritable data root, non-object example), atomic pass record; repo rule narrowed to bare `input.json`
- [x] M3.4 (#87) example LCOE mod, end to end with the stamp; E2E install → check → run → stamp
- [x] M3.5 (#88) `skills/wrap-climate-tool` + `gta --skill`; guide in hub/skills (wheel ships only hub/), verified from a built wheel; wheel packaging gap filed as #93
- [x] #95 hub cuts (PR #96): 1,678 → 1,654, behaviour unchanged; /code-review caught a reordered idempotency replay, restored
- [x] #97 ADR 0018 (PR #98): hub budget ~1,500 → ~1,700; Tung asked for cuts first, then said proceed; fresh-context review after an empty /code-review
- [x] M3 close: /codebase review (local report `reports/architecture-review-20261121-m3.html`; top recommendation filed as #100), tag `v0.1.0-alpha.3` at a8beee0, gta-work pin (gta-work #3, smoke test passed)

## Review (M3 so far)
Five issues merged (#84–#88) plus #95 and #97. Mods load from `<data root>/mods/` only with a recorded `gta check` pass for their current hash, are re-hashed before each run, and carry the mod stamp; the LCOE example mod runs end to end; `gta --skill` prints the creator guide from an installed wheel. Full suite 272 passed, 2 skipped. Open: #93 (an installed wheel can't find `spec/` or the built-ins), #83 (doctor fails the whole check on one unset key).

## 2026-11-22 · #83: doctor warns on an unset secret, branch `fix/83-doctor-secret-warning`
Option 1 from the issue: a missing or empty secret blocks only its adapter's runs, so it warns and keeps `ok` true; every other problem still fails.
- [x] Failing tests first (unit `warning` + `ok`, CLI exit 0 with `warn`), red on `KeyError: 'warning'` and exit 1
- [x] `hub/doctor.py` `"warning": true` and the adapter named; CLI `warn` label; spec/README.md line; the PySAM doctor test no longer sets a fake REopt key and asserts the warning
- [x] All checks (273 passed, 2 skipped; ruff, pyright 0, vulture, import-linter 2 kept, deptry). Hub 1,658 (+4)
- [x] /code-review (medium): 1 important fixed (an agent reading only `ok` missed the warning: top-level `warnings` list, MCP docstring), nits fixed (`_check` owns the `warning` shape, the assumption recorded, CLI test asserts the fix line); skipped a manifest flag for engine-required secrets (build and `version` fail on their own). Hub 1,663 (+9)
- [x] PR #102 merged (3427fa4), CI 4/4, #83 closed

## 2026-11-22 · #100: one admission rule owns the conformance pass, branch `refactor/100-one-admission-rule`
- [x] Red test: a pass deleted while the server runs → the next run of that mod fails "no conformance pass" (it succeeded before)
- [x] `loader.refusal(adapter, checks)` is the one rule (built-in, or unchanged bytes + a pass for the hash); `discover` and `runner._complete` both call it; `loader.record_pass` writes the pass for `gta check` and the test conftest (no hand-written `{}`); path helper private `_pass`; `write_whole` moved to the loader (runs imports loader, not the reverse)
- [x] `Runner(..., checking=True)` only for `gta check`, which runs a mod before its pass exists; the PySAM chain test now records echo's pass (it ran an unchecked mod)
- [x] Locks proven on a scratch file: pyright `reportPrivateUsage` on `_pass`, repo rule `test_only_the_loader_knows_where_passes_live` (scoped to hub/: tests tamper with passes on purpose)
- [x] All checks: 275 passed, 2 skipped; T10 tests unchanged. Hub 1,681 (+18, not neutral: the rule's docstring and `record_pass`)
- [x] /code-review (medium): 1 important fixed (a refused mod had its env built first: `refusal` now runs before the build and again next to launch), nits fixed (`is not None`, the pass test reads the folder not CLI wording, the rule also catches `joinpath`/`Path(..., "checks")`, ignores dict keys). Skipped: dropping the re-hash in `discover` (keeps one rule; mods are small), `write_whole` back in runs (the cycle runs → loader), conftest import in test_pysam (existing pattern). Hub 1,683
- [x] PR #103 merged (07545c4), CI 4/4, #100 closed

## 2026-11-22 · #93: the wheel ships the spec, built-ins and playbooks, branch `fix/93-wheel-ships-built-ins`
- [x] Red test `tests/test_wheel.py`: build the wheel, unpack it outside the checkout, load the built-ins (failed: no `spec/*.schema.json`; discovery silently found no adapters)
- [x] hatch `force-include` → `hub/_bundled/{spec,adapters,playbooks}`; loader uses `_bundled` when present; hub version from dist metadata outside a checkout; ADR 0019
- [x] Wheel 50 files, 184 KiB, no caches. All checks: 276 passed, 2 skipped. Hub 1,688
- [x] /code-review (medium): nits only; fixed the stale loader comment, `hub/_bundled/` gitignored, no-cache assertion on the wheel, dead cleanup line. Skipped: a clear error when dist metadata is missing (a wheel always has it), building from a copied tree (the build leaves no debris)
- [x] PR #104 merged (ee7e83d), CI 4/4, #93 closed

## 2026-11-22 · #75: README says how to install from a clone, branch `docs/75-install-from-a-clone`
- [x] Steps verified in a fresh venv: hash-pinned deps, `uv pip install --no-deps -e .`, `gta --help`, `gta doctor` from outside the checkout (pysam and reopt-api engines ok, the unset key a `warn`)
- [x] README install section and MCP client pointer; stale "no product code yet" status replaced
- [x] /code-review (low): 1 important (a sed over activeContext checked off two other sections' lines): fixed
- [x] PR #105 merged (8ca4b21), CI 4/4, #75 closed

## 2026-11-22 · #76: REopt waits out a rate limit, branch `fix/76-reopt-rate-limit-backoff`
- [x] Red test first: a local server replays the recorded response after 4 HTTP 429 polls (more than the 3-failure blip allowance); the old client failed on the 429
- [x] `api.py`: a 429 carries `Retry-After` (300 s when missing or a date), the next poll waits that long (at least 60 s), and does not count as a failure; a wait past the deadline fails at once, naming DEMO_KEY's limit and the free key signup
- [x] All checks: 278 passed, 2 skipped
- [x] /code-review (medium): 1 important fixed (a 429 on the job submission got no guidance), nits fixed (the DEMO_KEY hint only for DEMO_KEY, fixture closes its socket and resets state); skipped a Retry-After shorter than 60 s (DEMO_KEY's call budget) and HTTP-date parsing (300 s fallback)
- [x] PR #106 merged (1debbce), CI 4/4, #76 closed

## 2026-11-22 · #20: remove earlier-prototype references, branch `docs/20-remove-prototype-references`
- [x] Names from the brainstorm's prototype list (9 local repos); CLI-Anything and PowerMCP are public and stay
- [x] Brainstorm (18 passages incl. the prototype list and "key repo surfaces"), gap report (9), game plan (2) rewritten generically: no code, history or pattern reuse claimed (DEC-026, ADR 0001); decision IDs and meaning unchanged
- [x] `git grep` for every name, path and identifier from the list: none left
- [x] /code-review (low) empty, so a fresh-context reviewer (sonnet): 7 leftovers (a false claim in the gap report, the legal note, "client context" in history, the prior-work description, the source request, ALT-006, this log): all fixed
- [x] PR #107 merged (f9bcec1), CI 4/4, #20 closed

## 2026-11-22 · M4 (#40): bank alpha split
Tung, 2026-11-22: Docker work is built and tested in CI only (no Docker on this machine); a new ADR raises the hub budget for the Docker runtime; split, then start M4.1.
- [x] Split into #108 (M4.1 fixed `docker run` line, T12), #109 (M4.2 image by digest, T11), #110 (M4.3 CC0 synthetic loan book), #111 (M4.4 PACTA), #112 (M4.5 TRISK chain + playbook)
- [x] ADR 0020: hub budget ~1,800 (CLAUDE.md, build plan updated)
- [x] PR #113 merged (e391942), CI 4/4
- [x] M4.1 (#108): started the same session at 22% (Tung: keep going to 20%)

## 2026-11-22 · M4.1 (#108): the fixed docker run line (T12)
- [x] Red: `tests/conformance/test_docker_invocation.py` (no `docker_argv`)
- [x] `hub/runner.py`: `docker_argv` (spec line, `--name gta-<run>`, per-file read-only `/inputs` mounts, secrets by name), `container_path`, `_command`; start() writes container paths; the "#40" refusal is gone
- [x] Fresh reviewer (sonnet): timed-out container kept running → `docker kill`; root hub → refused; duplicate mounts → deduped
- [x] Hub 1,743 (ADR 0020: ~1,800). Checks green, 282 passed locally
- [x] PR, merge. Done: early PR #114, 2026-11-22.
- Left for #109: doctor's Docker engine check and one real container run in CI (both need the image)

## 2026-11-23 · #110 (part): fixture source rule, branch `test/110-fixture-source-rule`
- [x] Red: `test_every_fixture_records_an_open_source_and_licence` failed on `tests/golden/report` (no README table)
- [x] `tests/golden/report/README.md` records both files; a mutation (IEA in a source cell) is caught
- [x] Checks: 283 passed, 2 skipped; ruff, pyright, vulture clean
- [x] /code-review (low) empty, so a fresh reviewer (sonnet): 3 important fixed (banned names caught in any case and anywhere in the row, files in subfolders and stray files at the top level, the licence must be the whole cell); nits skipped (escaped `|` in a cell fails loudly anyway; a strict licence spelling is on purpose). A tmp-folder test pins each case. 284 passed, 2 skipped
- [x] PR #115 merged (6d68f9f), CI 4/4
- Agy (Gemini 4 Neon) in a Herdr pane as the executing buddy; the orchestrator reviews and merges. Tung, 2026-11-23: stop when either weekly quota (Claude, Gemini) falls to 90% remaining
- Left for #110: the loan book and scenario generator (needs PACTA's input format, #111)

## 2026-11-23 · M4.2 (#109): gta-r-engines image pinned by digest (T11), branch `feat/109-r-engines-image`
Executed by agy (Gemini 4 Neon High) in a Herdr pane; the orchestrator briefed, reviewed and merges.
- [x] Red: `tests/conformance/test_images_pinned.py` (no `docker/*/Dockerfile`)
- [x] `docker/gta-r-engines/`: rocker/r-ver 4.5.3 by digest, CRAN from the dated p3m snapshot 2026-04-23 with versions asserted, trisk.model 2.7.0 by commit SHA, its NGFS `testdata` deleted in the same layer; NOTICES.txt with the GPL source offer. CI job builds and smoke-tests on every PR, pushes to GHCR on main. ADR 0021
- [x] Orchestrator verified the base digest, the trisk commit and the snapshot URL against the registries
- [x] Fresh reviewer (sonnet): 3 important (a dash version would fail the build, an unpinned `# syntax=` image, install calls outside the lock block passed T11), 2 nits (ADR wording, licence notes): rework 1 fixed all; skipped a transitive lock file, a tarball checksum and an apt pin
- [x] 285 passed, 2 skipped; ruff, pyright, vulture clean
- [x] PR, CI docker build, merge; then make the GHCR package public and record the digest for #111. Done: early PR #116; image public since 2026-12-17; digest in `adapters/pacta/adapter.yaml`.
- [x] PR #116 merged (4c7108e), CI 5/5; GHCR push needed the org's package creation allowed (Tung, 2026-11-23). Image: `ghcr.io/tukucorp/gta-r-engines@sha256:8d36e57724ef935c070aade6486b1e8c9904949c8161218983490933be64cc62` (private; make public at launch)

## 2026-11-23 · #110 (rest): CC0 synthetic loan book and scenarios, branch `test/110-synthetic-loan-book`
Executed by agy (Gemini 4 Neon High); the orchestrator reviews and merges.
- [x] Red then green: `tests/scripts/test_synthetic_loan_book.py` (two runs byte-identical and equal to `tests/golden/pacta/`; headers per pinned R source)
- [x] `scripts/synthetic_loan_book.py` (stdlib, CC0): 20 invented power and automotive borrowers, 3 scenarios; 8 CSVs for r2dii.match/analysis and trisk.model, README maps each to its R argument
- [x] Fresh reviewer (sonnet) traced both R pipelines at the pinned versions: no important findings. Nit fixed: README names the scenario arguments TRISK needs. Skipped: vocabulary checks on values, cross-platform `pow` (CI on Linux checks the bytes). For #112: asset years end at the default shock year 2030
- [x] 289 passed, 2 skipped; ruff, pyright, vulture clean
- [x] PR, merge (closes #110). Done: early PR #117, 2026-11-23.

## 2026-11-23 · #111 step A: Docker adapters see their folder read-only at `/adapter`, branch `feat/111-adapter-mount`
Gap found briefing #111: the hub mounted only `/run` and `/inputs`, so a Docker adapter's own code never reached the container. Orchestrator's call: mount the hashed adapter folder read-only at `/adapter` (ADR 0022); rejected baking adapter code into the shared image (a rebuild and digest per change, two copies of the code).
- [x] Executed by agy (Gemini 4 Neon medium): red test, `docker_argv` mount, spec line, T12 row, ADR 0022. Hub 1,746
- [x] Orchestrator read the diff: correct and minimal
- [x] /code-review (medium, 2026-11-27): 1 important (the folder is mounted live, so it can change between the re-hash and `docker run`): the same window as a Python adapter's live import, stated in ADR 0022 rather than staging a copy; nits skipped (comma message naming the mount, the full option-order pin is on purpose)
- [x] CI, merge. Done: early PR #118, 2026-11-27.
- [x] Step B: `adapters/pacta/` (`Rscript /adapter/...`, manifest image `ghcr.io/tukucorp/gta-r-engines@sha256:8d36e57724ef935c070aade6486b1e8c9904949c8161218983490933be64cc62`, golden test on `tests/golden/pacta/` in CI), delete `spec/examples/pacta.*` (#79), add to import-linter only if it has a Python package. Done: early PR #119, 2026-11-27; the Evidence example stays on purpose.

## 2026-11-27 · #111 step B: `adapters/pacta/`, branch `feat/111-pacta-adapter`
Coop run (claude drives, agy peer) in `.coop/pacta-adapter/`. Tung, 2026-11-27: keep going until 30% of the 5-hour quota is left on Claude and agy.
- [x] PR #118 (step A) merged (782441d) after the medium /code-review: the live-mount window stated in ADR 0022
- [x] Plan: `Rscript /adapter/run.R` on the pinned image; CI job pulls the digest; golden result from the first real CI run, recomputed by hand. Only `spec/examples/pacta.adapter.yaml` deleted (evidence example kept, as for pysam)
- [x] Doctor: missing Docker warns (blocks only Docker adapters), red test first
- [x] S1 manifest, schemas, golden input, contract tests (759a4b4)
- [x] S2 `run.R`, `docker`-marked golden test, CI job `docker-adapters` (pulls every pinned image, runs `-m docker`). The first runs matched no loan: r2dii.data 0.6.1 lists lettered ISIC Rev 5 codes, so the synthetic book now uses D3511 (power) and C2910 (automotive)
- [x] S3 golden result from the CI run; projected shares recomputed to 6 decimals in Python (production x loan size / the company's total production), counts and aligned flags match agy's independent recompute
- [x] /simplify (6 fixed, 6 declined), /code-review (medium): fixed partial technology coverage (missing projected = 0, missing target dropped with a warning), loan size checks, start year from the shares, `xargs -r`; GHCR access was a false positive (CI pulls with GITHUB_TOKEN); declined a float tolerance. agy review r1: APPROVE 9/10
- [x] agy verify PASS 10/10; PR description by agy, fact-guarded; squash-merge of #119
- Follow-ups: a golden case with a technology missing on one side; `gta doctor` runs no Docker engine `version` (the image may not be pulled); parse `runtime.image` with yaml in CI when #112 adds a second Docker adapter

### Results (#111 step B)
- PR #119: `adapters/pacta/` on the pinned R image; golden result from CI, projected shares recomputed to 6 decimals; CI 6/6 green, `docker-adapters` runs 3 engine tests un-skipped.
- Scores: agy critique CHANGES (6, all fixed), review APPROVE 9/10, verify PASS 10/10; claude 9/10.
- 613 changed lines, over budget; about 230 are data, schemas or deletions (reason in the PR).
- Run folder `.coop/pacta-adapter/` (ledger, reviews, verify).

## 2026-11-27 · #112 step A: `adapters/trisk/`, branch `feat/112-trisk-adapter`
Coop run (claude drives, agy peer) in `.coop/trisk-adapter/`, started after #111 merged.
- [x] Plan: `Rscript /adapter/run.R` on the pinned image; `pacta_result` is the PACTA run's raw result (earlier-run file); PD and expected loss weighted by exposure, joined on company_id and sector; reuse the TRISK CSVs in `tests/golden/pacta/` (agy critique: APPROVE, 4 applied)
- [x] S1 manifest, schemas, golden input; spec example deleted (#79 pattern)
- [x] S2 `run.R` (GPL-3.0-only header; THIRD_PARTY_NOTICES line), `docker` chain tests
- [x] S3 golden result from CI; agy's recompute matches to 4.7e-10. The first run had a summarise() ordering bug (PD summed, not weighted), caught before the golden file
- [x] /code-review medium, /simplify, agy review APPROVE 9/10, agy verify PASS 10/10; PR #120 description by agy, fact-guarded
- Follow-ups: Tung decides the wheel's licence metadata for the bundled GPL `run.R`; shared R CLI scaffold and golden regeneration script at the third R adapter; step B (bank playbook, recorded run)

### Results (#112 step A)
- PR #120: synthetic book PD 0.30 % -> 2.69 %, expected loss +535,248 USD on 49.82 M USD; power drives it. CI 6/6, docker-adapters 7 passed. 536 changed lines (about 200 schemas and golden JSON).

## 2026-11-27 · #112 step B (part): bank playbook, branch `docs/112-bank-playbook`
Coop run (claude drives, agy peer) in `.coop/bank-playbook/`. Tung, 2026-11-27: lean on agy; Claude spends at most 3-5% of the weekly quota; stop at 1% of agy's 5-hour window. agy's Claude/GPT quota ran out mid-critique, so agy switched to Gemini 4 Neon.
- [x] Red: T9 prompt pin lists `bank-transition-risk`; `test_the_bank_playbook_runs_the_golden_chain` (examples equal the golden PACTA and TRISK inputs)
- [x] agy critique CHANGES (3 applied: run id already starts with `run_`; PACTA fails, not 0 matches; polling and currency)
- [x] `playbooks/bank-transition-risk.md` written by agy; fields checked against the result schemas, caveats against both `limitations` lists
- [x] 295 passed, 9 skipped; ruff, pyright, vulture clean. /simplify clean; /code-review low empty, agy review APPROVE 9/10 as the fresh-context review
- [x] PR #121, CI, merged
- Left for #112: the recorded agent run of this playbook (needs Docker; CI or a machine with Docker)

## 2026-11-27 · M4 follow-ups and M6 release prep (#112, #42)
Coop run (`claude` driver in `t37`, `coop-agy` on Gemini 4 Neon as planner/builder, separate `agy-review` instances for fresh reviews) in `.coop/m4-followups/`. Delegation mode (Tung, 2026-11-27): Claude spends <=2% weekly quota; agy works down its Gemini 5-hour window to 10% (`q5h`: 89% -> 18%; stopped at the Claude cap).
- [x] PR #122 (`coop/m4-followups`, merged `20d3e32`): `scripts/docker_images.py` replaces `grep` in CI; PACTA one-sided technology test (`hydrocap` zeroed, `gascap` warned after fixing `run.R` where `r2dii.analysis::join_abcd_scenario_()` dropped technologies absent from `scenario.csv`); `gta doctor` checks local Docker images via `docker image inspect` (warning only, cached per digest, `spec/README.md` updated). Hub 1,782 lines (ADR 0020 cap ~1,800). Reviews R1 & R2 APPROVE 9/10; CI 6/6 green
- [x] PR #123 (`chore/42-release-please`, merged `96522b3`): `release-please-config.json`, `.release-please-manifest.json` (`0.1.0-alpha.1`), dispatch-only SHA-pinned workflow (`v5.0.0`, published 2026-04-22), ADR 0023, `tests/test_release_config.py`. Review R2 APPROVE 9/10; CI 6/6 green
- [x] PR #124 (`test/42-citation-zenodo-metadata`, merged `eb1a517`): `tests/test_citation_metadata.py` checks CFF 1.2.0, `.zenodo.json`, and `pyproject.toml` consistency with stdlib + pinned PyYAML. Review R2 APPROVE 9/10; CI 6/6 green
- [x] PR #125 (`docs/42-readme-quickstart`, merged `b41a19f`): unslopped `README.md` quickstart (`uv` clone install, `gta doctor`, MCP client JSON for `gta serve`, flat per-playbook CSV copy list after R2 finding R1, mods, `CITATION.cff`) and `tests/test_readme.py`. CI 6/6 green
- [x] PR #126 (`feat/42-mcpb-bundle`, merged; R4 APPROVE): `mcpb/manifest.json` (`uvx --from gta-2030 gta serve`, v0.3 schema), `scripts/build_mcpb.py` (validates version against `pyproject.toml`), `tests/test_mcpb.py`. R3 CHANGES 6/10 -> fixed R1 (`--from gta-2030 gta`), R2 (version check), R3 (v0.3 `$schema`)
- [x] PR #127 (`chore/42-pypi-publish-workflow`, merged; R4 APPROVE): dispatch-only `.github/workflows/publish.yml` (`pypi` environment, OIDC `id-token: write`, SHA-pinned actions), `requirements-build.in` + hash-pinned `requirements-build.txt` (`hatchling==1.33.0`, `--exclude-newer 2026-11-13`), ADR 0024, `tests/test_publish_workflow.py`. R3 APPROVE 9/10 -> fixed R1 (hash-pinned build lock) and R2 (scoped `id-token` test)
- [x] PR #128 (`docs/42-launch-checklist`, merged; R4 APPROVE): unslopped `docs/launch-checklist.md` tracking all 8 `docs/prd.html` checks and 7 M6 launch steps, plus `tests/test_launch_checklist.py`. R3 CHANGES 8/10 -> fixed R1 (`is:open label:dogfood label:critical`) and R2 (`uvx --from gta-2030 gta serve`)
- [x] PR #129 (`fix/112-review-nits`, merged; R4 APPROVE): declined R2 nits from #122 (`loan_size_outstanding > 0` and matched-name join in `adapters/pacta/run.R` + docker test), #123 (exact permissions, no `twine`/`uv publish`), #124 (missing-field and missing `pyproject.toml` licence tests)
- [x] PRs #126–#129 merged after R4 review (9, 10, 10, 10) and CI 6/6

### Results (M4 follow-ups & M6 prep)
- 8 PRs merged (#122–#129); hub at 1,782 lines; zero new runtime dependencies.
- Quota cadence: `agy` Gemini 5-hour window ran steadily from `q5h=89%` to `q5h=18%`; Claude used 2% of its weekly quota (31% -> 29%).
- Process note: never run `git commit -a` while a coop peer is editing (caught once during M6 split and reset cleanly).
- Left for Tung at launch: enable `push` trigger on `release-please.yml`, create protected `pypi` environment + PyPI OIDC and switch `publish.yml` to `release: published`, confirm `CITATION.cff` authors/version before toggling Zenodo, make `ghcr.io/tukucorp/gta-r-engines` public, and run `docs/launch-checklist.md`.

## 2026-11-28 · Next steps to 85% weekly quota (#42, #112, #41)
Tung, 2026-11-28: work on next steps until the Claude weekly quota reaches 85% used (started at 81%).
- [x] PR #130 (coop log) merged; stale `PR, CI, merge` line for #121 checked off
- [x] #112 recorded bank playbook run: blocked here (no Docker or WSL distro on this machine). Done: public PR #15, 2026-12-22: `docs/examples/bank-transition-risk/`.
- [x] #41 feeder licence: `research/2026-11-28_m5-feeder-licence.md`; IEEE PES states no data licence ("all rights reserved"), recommends a gta-generated CC0 feeder; Tung decides. This corrects the "BSD-3 as shipped with OpenDSS" assumption in the 2026-11-19 sections
- [x] PR #131: fresh-context review (5 non-blocking findings, all applied), CI 6/6, merged

### Results (2026-11-28)
- 2 PRs merged (#130, #131). Claude weekly quota went from 81% to 81% used.
- Left for Tung: pick a feeder option in `research/2026-11-28_m5-feeder-licence.md` (B recommended) to unblock M5; a machine with Docker (or an agent-run CI job, which needs a new secret) for the #112 recorded bank run.

## 2026-11-28 · M5 on a synthetic feeder (#41), continued to 85% quota
Tung, 2026-11-28: option B (gta-generated CC0 feeder); skip Docker for now; continue until 85% weekly quota used.
- [x] Split M5 into #132–#135 (plan section "M5: Grid flagship")
- [x] PR #136 for #132: synthetic feeder, test; fresh review (2 non-blocking, fixed), CI 6/6, merged
- [x] PR #137 for #133: `adapters/opendss-hca/` (DSS-Python 0.15.7 lock, ADR 0025, S7 tests, golden from the real engine, spec example from a real hub run); fresh review (5 non-blocking, fixed), CI 6/6, merged
- [x] PR #138 for #134: `playbooks/grid-hosting-capacity.md`, prompt pin, golden-input test; fresh review (3 non-blocking, fixed), CI failed once on the README playbook test (fixed), merged
- [x] PR #139 for #135: recorded grid run (`docs/examples/grid-hosting-capacity/`), lineage check only for multi-run examples; fresh review (3 blocking, 4 non-blocking, all fixed), CI 6/6, merged

### Results (2026-11-28, M5)
- M5 build done: 4 PRs merged (#136 feeder, #137 adapter, #138 playbook, #139 recorded run); issues #132–#135 closed. Claude weekly quota went from 81% to 85% used; stopped there.
- Each PR had a fresh-context reviewer (not `/simplify` + `/code-review`); 13 findings across the four, all fixed. #138 failed CI once because I ran only a test subset locally (README must name every playbook).
- Left for Tung: the M5 `/codebase` milestone review and closing #41; the #112 recorded bank run (needs Docker); M6 release steps and launch checks.

## 2026-11-29 · M5 milestone review and #141 nits, to 95% quota
Tung, 2026-11-29: next steps until 95% weekly quota used (started at 91%). Codex did the reading and the reviews to save Claude quota.
- [x] M5 milestone architecture review (Codex read-only, findings checked against the code): S7 holds and the examples validate; 2 blocking bugs, 3 non-blocking, 1 deletion opportunity, filed as #141; #41 stays open
- [x] PR #142: items 3-5 of #141 (step ceiling at `max_kw`, allowlist over every feeder, manifest names every binding limit). 339 passed; Codex fresh review: no blocking findings, 1 nit fixed; CI 6/6, merged

### Results (2026-11-29)
- Left for #141: item 1 (storage test load scaled by `LoadMult`) and item 2 (load `Vminpu`/`Vmaxpu` on the limit band). Both change the golden result and need the grid example (#139) re-recorded. Then close #41.
- Quota: Claude weekly 91% -> 94% used.
- Process: a Codex review that runs the 13-minute suite times out at 10 minutes; tell it not to run tests.

## 2026-11-30 · Finish #141, close M5 (#41), update game plan (agy 5h quota run)
Tung, 2026-11-30: work on next steps until the Gemini 5-hour quota reaches 1% remaining (started at 74% remaining).
- [x] PR #144 (`fix/141-storage-loadmult-and-voltage-band`, merged `77eb76d`): closed #141 items 1 & 2 (`_base_loads` direct scaling instead of `Solution.LoadMult`; `Vminpu=0.0`/`Vmaxpu=2.0` on base loads and test elements + `ASSUMPTIONS`). Default golden result and `raw_result.json` hash unchanged (so `docs/examples/grid-hosting-capacity/` stays numerically identical); added `half_peak` (`peak_load_level: 0.5`) golden case and updated `spec/examples/opendss-hca.evidence.json`. Fresh review: APPROVE (1 test nit applied); CI 6/6 green
- [x] Closed #41 (M5 grid flagship alpha)
- [x] PR `docs/41-close-m5-game-plan`: updated `docs/game-plan.html` to M5 done (1,781 hub lines, 1 open Q, synthetic 25-bus feeder, ADRs 0001–0025, T1–T5 & T7–T14); fixed mobile overflow and verified rendered screenshots with `shot.py`

## 2026-11-30 · Review of the agy pre-launch PRs (#146-#149)
Tung, 2026-11-30: "review and merge recent PR by agy".
- [x] #146 CLI envelope test: fresh review APPROVE, unchanged
- [x] #147 notices and PRD: APPROVE; pushed the post-#149 hub line count (1,809); merge after #149
- [x] #148 audit fixes: CHANGES (lint command failed on Windows); fixed and pushed
- [x] #149 hub hardening: three review rounds; fixes pushed (`3016b11`)
- [x] Merged on local checks, Tung's call ("merge now"): #146 `76e9813`, #149 `1ef662a`, #147 `fb925d9`, #148 `f6e1a7d`; merged `main` tree identical to the tested tree
- [x] Re-run CI on `main` once Actions can start jobs: Linux tests, Docker adapters, secret and client-name scans have not run on these changes. Done: CI 5/5 green on main, see the 2026-12-04 section.
- [x] Follow-up, fresh session: build-child output encoding (pip/venv errors can show a non-ASCII user name), `JSONDecodeError` not caught in `_build_env`, adapter processes without UTF-8 mode, 3.11 `.pth` encoding, secrets in `raw_result` path/media type. Done: early PR #151, see the 2026-12-04 section.

### Results (2026-11-30, review)
- Combined tree on Windows, Python 3.13: 372 passed, 12 skipped; ruff, pyright, vulture, import-linter, deptry, gitleaks clean. No Linux or Docker run.
- `gta-work/denylist.txt` has no names, so the local client-name scan checks nothing; CI's scan did not run either.

## 2026-12-04 · Pre-launch hub hardening follow-ups and main CI re-run (#42)
Coop run (`agy` driver, `coop-claude` peer on Opus 5.5, `--review` mode under 3% weekly burn cap on both sides) in `.coop/v01-hub-hardening/`, branch `fix/42-hub-encoding-and-raw-redaction`.
- [x] Re-ran `main` CI (`46343511979`, December Actions minutes reset): 5/5 green (`lint`, `test`, `docker-adapters`, `r-engines-image`, `scan`)
- [x] S1: pinned `PYTHONIOENCODING=utf-8` + UTF-8 decoding in `_child_stdout` (keeping `pip.ini` in the system code page) and guarded `json.loads` / non-string `purelib` output in `_build_env`
- [x] S2: added `-X utf8` to `_python_argv` under `-I` (matching `_launch` UTF-8 decoding and Python 3.11 UTF-8 `.pth` reading)
- [x] S3: refused runs whose `raw_result` metadata (`path`, `media_type`) contains a declared secret before `runs.raw_file` (T4)
- [x] Review r1, Verify r1, and PR/merge: PR #151, CI 6/6 green, squash-merged `fb0a585` on Tung's call ("merge all pr")

### Results (2026-12-04, hardening)
- The 2026-11-30 follow-up list is closed: S1-S3 cover build-child encoding, the `_build_env` JSON guard, UTF-8 mode for adapters and `.pth` reading, and secrets in `raw_result` metadata.
- `main` CI ran again after the December minutes reset: 5/5 green.
- `#152` (README rewrite) also landed on `main` before #151.
- The hub is now 1,818 lines (`cat hub/*.py | wc -l`) against ADR 0020's "about 1,800". Any further hub growth needs a cut or a new ADR.

## 2026-12-05 · Project vision (/vision), finished 2026-12-19
Tung, 2026-12-05: ran `/vision`; paused round 2 to merge #151 and update the docs.
- [x] Evidence: no VISION.md or STRATEGY.md on `main`, so the target is a new `STRATEGY.md` with a Vision section; built from the 100 merged PRs, 14 PR bodies, DEC-001-026, ADRs 0002 and 0006, CONTEXT.md, GOVERNANCE.md and AI_POLICY.md
- [x] Round 1: 12 hypotheticals answered (the board failed to show the draft; template-fill bug, fixed)
- [x] Round 2 (settled in round 3, see 2026-12-19): confirm 4 reversals of recorded decisions (DEC-006 federation, DEC-008 country packs, DEC-012 workflow engine, DEC-013 signing) and answer H-3b, H-7b, H-8b, H-12b
- [x] Author approval, then write `STRATEGY.md` on its own branch; any reversal Tung confirms also needs an ADR or a DEC revision

## 2026-12-06 · Defer the Docker bank flagship to v0.2 and run launch readiness (#42)
Tung, 2026-12-06: "Leaving docker for future version"; coop run (`claude` driver, `coop-agy` builder on Gemini 4 Neon Medium, `--review` mode, caps Claude 5% / agy 7% weekly) in `.coop/v01-defer-docker/`, branch `docs/42-defer-docker-scope`.
- [x] Merged PR #154 (game plan and PRD dates), CI 6/6
- [x] Created GitHub milestone `v0.2`; moved #40 and #112 there with a comment
- [x] README, launch checklist (ghcr row dropped), build plan, PRD Q-011 and game plan say the bank flagship (`pacta`, `trisk`, `bank-transition-risk`) is experimental, needs Docker and moves to v0.2
- [x] README fixes found by the readiness audit: `gta mods create` (not a command) replaced by copy + `gta check <folder>`; "EVN" tariff wording removed (AGENTS.md)
- [x] Local launch-readiness audit: data-rights tests pass; clean clone installs and `gta doctor` passes without Docker; wheel, sdist and `.mcpb` build; `scripts/check_author.py` passes; zero open `dogfood`+`critical` issues

### Results (2026-12-06)
- Open for Tung: fill `gta-work/denylist.txt` and the `GTA_DENYLIST` secret (0 names today, so the client-name scan checks nothing); change the clone URL in README and `CITATION.cff` to `gta-2030` at launch; confirm CITATION authors; every Tung-owned row in `docs/launch-checklist.md`.
- No `gta` CLI run path: the PPA flagship runs only through an MCP client with `NLR_DEVELOPER_API_KEY`, so an agent can't run it end to end here.

## 2026-12-06 · Public launch automation kit and clean-machine simulation (#42)
Tung, 2026-12-06 (AFK, max 7% weekly agy quota burn): automate everything possible for the v0.1 public launch without crossing human-only gates (DCO sign-off, empty denylist, PyPI/Zenodo login, colleague test, real engagement dogfood).
- [x] Clean-machine README simulation in a fresh temp export: `uv venv`, hash-pinned `requirements-test.txt`, editable install, `gta doctor` (Python 3.13.12, OpenDSS 0.15.7, PySAM 8.0.0, REopt API v3 ok; Docker and `NLR_DEVELOPER_API_KEY` warn), `gta check` on the LCOE mod, and `gta serve` over stdio (7 MCP tools)
- [x] `scripts/launch_public_repo.py` + `tests/scripts/test_launch_public_repo.py` (`chore/42-public-launch-kit`):
  - `prepare`: exports clean one-commit tree via `git archive`, enforces noreply author and non-empty denylist scan, flips all 8 `TukuCorp/gta` URL files to `TukuCorp/gta-2030`, flips `release-please.yml` (`push: [main]`) and `publish.yml` (`release: [published]`) plus their tests, runs launch tests on the exported tree, and leaves the repo staged with 0 commits for Tung's `git commit -s`
  - `configure-github`: enables Actions PR creation, creates the protected `pypi` environment (`tukumalu`), creates the `main` ruleset (`scan`, `test`, `lint`, resolved threads, no solo-maintainer CODEOWNERS deadlock), enables secret scanning + push protection, and submits `TukuCorp/gta-2030` to Software Heritage Save Code Now
- [x] Fresh-context review (`flash` subagent): 3 blocking + 4 non-blocking findings, all fixed (disposable fixture repo for CI, solo-maintainer ruleset fix, line lengths, strict typing, UTF-8/LF, relative denylist scan, dry-run test); ruff, pyright strict, vulture, import-linter, deptry, and 14 tests green
- [x] Push PR, pass CI, squash-merge, and stage dry-run export at `../gta-2030-launch`. Done: early PR #156; the public export itself is 415c7ed, 2026-12-17.

## 2026-12-17 · Build in public (ADR 0026)
Tung, 2026-12-17: make gta a build-in-public project and update the design, plan and workflow to match. Coop run (`claude` driver, `coop-agy` peer on Gemini 4 Neon Medium, full mode).
- [x] Decision: split going public (Gate 1, no date) from the v0.1.0 release (Gate 2, M6, Feb-Mar 2027); keep the DEC-026 one-commit export because the private history carries a work identity; `gta-work` stays private
- [x] ADR 0026; dated revision notes under DEC-017, DEC-019, Q-009, Q-014; ADR 0023 and 0024 status lines point to ADR 0026
- [x] AGENTS.md: public-writing rule for issues, PRs, commits and tracked notes; stale design-phase line; Q-014 starts at Gate 1. `.coop/` in `.gitignore`
- [x] `docs/launch-checklist.md`, `docs/prd.html` gate, `docs/game-plan.html` rollout, build plan, README status
- [x] `scripts/launch_public_repo.py prepare` no longer switches the release workflows on; both stay dispatch-only until Gate 2
- [x] Branch, PR and merge (PR #159 on the private repo)

## 2026-12-17 · Rename to gta-2050 and go public (#42)
Tung, 2026-12-17: rename the repo and package to `gta-2050`, then go public. Export without a denylist (Tung's call: the denylist is empty).
- [x] ADR 0027: distribution, public repo, schema `$id` URLs and the Evidence `agent.software.name` constant become `gta-2050`; examples and goldens updated, example crate hashes recomputed
- [x] PR, CI, merge; export one commit; Tung signs it; create public `TukuCorp/gta-2050`; push; `configure-github`

### Results (2026-12-17)
- Public since 2026-12-17: one commit signed off by Tung; CI green (lint, test, scan, docker-adapters, r-engines-image).
- `configure-github`: `Protect main` ruleset, secret scanning and push protection, `pypi` environment, Software Heritage save request. The `gta-r-engines` image was made public and given write access for this repo.
- Open: the organisation does not let Actions open PRs, which Release Please needs at the v0.1.0 release (Gate 2); collaborator-only PRs is a manual setting.

## 2026-12-19 · Project vision for v0.2 and beyond (#2)
Coop run (`claude` driver and checker, `coop-agy` builder). Resumed the vision run paused on 2026-12-05.
- [x] Round 3 draft and 12 cards. Tung took the recommended answer on every card
- [x] `STRATEGY.md` (Vision section) and ADR 0028 for the decisions it revises
- [x] v0.2 plan (new "Beyond v0.2" section), PRD and game plan brought in line
- [x] Follow-ups: CI check for the hub budget (#7); a source for catalog health metrics without CC-BY-SA data (#9). Done: hub budget test (PR #12) and a catalog source without CC-BY-SA data (ADR 0030, PR #16).
- [ ] Follow-up: find an outside reviewer for the Evidence schema (#8)

## 2026-12-21 · #7 Cut pass: the report body moves to a built-in report view
Tung, 2026-12-21: the #7 cut only (no report-view mods); the hub draws the locked block (answer, mod stamp, limitations note, CSP, crate); the view runs as a child process from `views/report/`.
- [x] Failing test first: `test_the_hub_stays_within_its_line_budget` (1,800, ADR 0020) fails at 1,818
- [x] `views/report/view.py`: stdlib only, Evidence records as JSON on stdin, `{"style", "sections"}` on stdout; its own hidden-character stripping and escaping
- [x] `hub/report.py` runs it with the hub's `python -I`, an allowlisted env and a timeout; the page stays byte-identical
- [x] Wheel bundles `views/` (ADR 0019); ruff, pyright, vulture and CI paths gain `views`
- [x] ADR 0029: the built-in report view, and the v0.2 hub budget of about 2,000 lines
- [x] All checks, /simplify, /code-review (medium), PR #12 (Tung merges: touches hub/, Q-014)

## 2026-12-22 · Towards v0.2: re-record, bank beta, catalog, report views (#13, #3, #4, #9, #8)
Coop run (`claude` driver and builder, `coop-agy` reviewer). One PR per issue; PRs that touch `hub/` or `spec/` wait for Tung.
- [x] #13: REopt golden re-recorded on REopt.jl 1.1.0 (PR #14). The whole change in results comes from the API's new default electricity cost escalation, now listed as an assumption
- [x] M7 (#3, #4): a scripted MCP client runs the bank playbook on every PR; the recorded run is in `docs/examples/bank-transition-risk/` and the flagship is beta (PR #15)
- [x] M9 seed (#9): `catalog/` with 981 tools, 20 of them scored in the Q-006 calibration, from a CC-BY list and each project's own git history (ADR 0030)
- [x] M8, view half only (#8): report view mods in a sandboxed frame (ADR 0031), PR #17, merged 2026-12-22. Data packs wait for an outside reviewer (V2-3)
- [x] Follow-ups on #9: the monthly rebuild job, and the first tool from listed to wrapped. Done: PRs #18 and #21.
- [x] DSS-Python: ADR 0028's rule for stalled engines does not apply. Its last stable release is from 2024-03-29, but it shipped 0.16.0b2 on 2026-02-26 and its engine, dss_capi, shipped 0.15.0rc1 on 2026-12-15 (decided 2026-12-22)

## 2026-12-23 · Towards v0.3: the start conditions (#9)
Tung, 2026-12-23: "Work towards v0.3", unattended, no questions. v0.3 (city and corporate GHG) starts on three conditions in `docs/v0.2-plan.html`; this run works on the two an agent can move.
- [x] Monthly catalog job: PR #18 (ADR 0032)
- [x] Start the monthly workflow once by hand after #18 merges, to see it run on GitHub before the first cycle on 2027-01-02
- [x] Eight GHG engines judged, seven scored (GHGPy's licence is non-commercial); note in `research/2026-12-23_v03-ghg-engines.md`
- [ ] Two monthly cycles merged (due 2027-01-02 and 2027-02-02)
- [ ] V3-1 (Tung): does a planned corporate GHG flagship count for fit? `pymrio` scores 9 today and 11 if it does. Put off with no date by Tung on 2026-12-25 (`docs/v0.2-plan.html`, 16fcc6e).
- [ ] A named practitioner who wants to cite a GHG report (Tung). Put off with no date by Tung on 2026-12-25 (`docs/v0.2-plan.html`, 16fcc6e).
- [x] First tool from listed to wrapped (#9). Held until V3-1: `pandapower` (12) leads today, `pymrio` would serve v0.3. Wrapped 2026-12-24, see the next section

### Results (2026-12-23)
- v0.3 cannot start yet. No open city engine exists outside a web application, and EXIOBASE 3.9 is non-commercial.
- The review found GHGPy listed as MIT. `licence()` matched only MIT's opening words; it now needs "without restriction". No other scored tool changed; the next rebuild rereads the rest.
- The rebuild on 2026-12-23 lost 8 rows' health columns because their university GitLab hosts did not answer.

## 2026-12-24 · First tool from listed to wrapped: pandapower N-1 (#9)
Tung, 2026-12-24: "Proceed as u may toward v0.4". No plan defines v0.4 yet, and v0.3 waits on dates, V3-1 and a practitioner, so this run takes the last open part of M9 that an agent can do.
- [x] Monthly workflow started once by hand; it passed and opened issue #20
- [x] The hold on this wrap is lifted: `pandapower` leads by today's rubric, and V3-1 can only move `pymrio` to 11. V3-1 itself stays open
- [x] `adapters/pandapower-n1`: N-1 security of a user-supplied grid, two CSV files in, checked against a closed-form two-bus solution (ADR 0033)
- [x] Catalog row is `wrapped`; no `hub/` or `spec/` change
- [x] Review, then merge (PR #21)
- [x] A playbook that uses it, which makes it certified (2026-12-25, #9)

## 2026-12-24 · v0.4: signed reports, then fixed chains (#22)
Tung, 2026-12-24: "Proceed as suggested", to v0.4 as signed Evidence plus playbooks that run as one fixed chain, started ahead of its signal. PRs here touch `hub/`, so Tung merges them.
- [x] Signing design: one signature over the crate, by the user's own SSH key through `ssh-keygen` (ADR 0034). No schema change, so it does not wait for the outside reviewer (V2-3)
- [x] `gta sign` and `gta verify`, tested on a real run with real keys
- [x] Hub budget about 2,200 lines (ADR 0034)
- [x] Review; Tung merged (PR #23)
- [x] Fixed chains: `run_playbook` runs a playbook's steps in order and stops at the first failure (#24, ADR 0035)
- [x] Full test suite on the fixed-chain branch: 518 passed, 2 failed. The two report goldens lacked the two new `reopt-api` result fields; regenerated, and only those rows and the report hash changed
- [x] PR #25 opened; code review found four small issues, all fixed
- [x] The other agent's review of PR #25: approved in round 2; merged 2026-12-24 as `54f7530`

Paused 2026-12-24 with both halves of v0.4 on `main`. The hub is at 2,199 of 2,200 lines, so the next hub change needs a cut or a budget ADR. The `onsite-ppa` chain is checked against REopt's recorded result, not run live; the bank chain runs in CI's Docker job.

Next, not started: one discovery call for every part kind in `hub/loader.py`, which should free hub lines; then a shared adapter kit for the four Python adapters. Locally, `deptry .` also scans `.coop/`, and the pyright, vulture and pytest launchers in `.venv` do not start (`python -m` works); CI is not affected.

## 2026-12-25 · After v0.4: the masterplan's open items

- [x] S1 One discovery call (`refactor/7-discover-parts`)
- [x] S2 Launching gets its own hub module (`refactor/7-launch-module`)
- [x] S3 Shared adapter kit (`refactor/7-adapter-kit`)
- [x] S4 A playbook for grid N-1 security (`feat/9-n1-playbook`)
- [x] S5 Reuse engine environments between test runs (`test/7-shared-test-envs`)
- [x] S6 GHG, decision V3-1 and the named practitioner put off to much later versions (`docs/9-defer-ghg`)
- [x] S7 A static gallery of the recorded reports (`feat/8-report-gallery`)

### Results
- The hub is 2,189 of 2,200 lines (2,199 before). The report can no longer import the runner; import-linter checks it.
- The Python adapters carry one identical `kit.py`; every golden is unchanged.
- `grid-n1-security` runs on real pandapower over MCP. pandapower moves from wrapped to certified.
- Local adapter tests: 556 s with nothing installed, 240 s on the next run (one Windows machine). CI still starts empty.
- The branches were stacked in the order above, with S6 and S7 before S5, and merged as PR #26 on 2026-12-25.
- Not started, because each needs a decision from Tung: a sandbox for mods, federation, MCP Tasks.

## 2026-12-25 · Code audit: less code, same behaviour (#27)
Tung, 2026-12-25: audit the whole repo for code and tests that earn nothing, unattended; ship the low-risk part. Every finding went to a second agent whose job was to show the code is needed.
- [x] Fix the adapter bugs found on the way: REopt polls that break, byte order marks, an API key with a line break reaching the record (PR #28)
- [x] Merge or drop repeated conformance and hub tests (PR #29)
- [x] Drop repeated adapter and script tests, and test the hub's refusal to write an invalid record (PR #33)
- [x] Remove the finished launch script and its tests (PR #30, for Tung: it deletes test files). Done: merged 2026-12-26 as ea5047d.
- [x] Remove unreachable branches from the hub's report table (PR #31, for Tung: it touches `hub/`). Done: merged 2026-12-26 as 84681d2.
- [x] Let a release bump move `mcpb/manifest.json` too (PR #32, for Tung: it changes two existing tests). Done: merged 2026-12-26 as da1d079.

### Results
- The six PRs together: 375 lines added, 1,098 removed, check files included. Every golden is unchanged.
- Full suite: 541 passed and 15 skipped before; 513 passed and 13 skipped with all six applied.
- 17 deliberate breaks of the hub were all caught by the conformance and hub tests that stay.
- The hub is 2,175 of 2,200 lines once PR #31 merges. Larger hub rewrites saved a line or two each and read worse, so they were dropped.
- `kit.py` stays copied in each Python adapter: that is a decision, not a repeat.
- Left for later: a smaller citation checker, and one test that every workflow action is pinned (`ci.yml` and `live-reopt.yml` have none).

## 2026-12-25 · A faster local check loop (#35)
Tung, 2026-12-25: find what costs the most time in the local checks and fix the top items, unattended. Each change is timed before and after, three runs each.
- [x] Keep `deptry .` out of the ignored `.coop/` folder (PR #36)
- [x] Start pandapower three at a time in the refused-grid tests (PR #38)
- [x] Build an environment without pip when its lock file is empty (PR #37, for Tung: it touches `hub/`). Done: merged 2026-12-26 as 4ade250.

### Results
One Windows machine, shared with other work, so each "after" ran straight after its "before".

| Command | Before | After |
|---|---|---|
| Tests that build an empty environment (PR #37) | 123, 129, 103 s | 23, 25, 26 s |
| `test_pandapower_n1.py` (PR #38) | 90, 97, 94 s | 89, 70, 65 s |
| Full suite, all three changes | 407, 324, 453 s | 276, 325, 210 s |

- The second full-suite pair shows no gain: tests that no change touches ran about 2.5 times slower in its "after" run.
- No test was dropped: 516 passed before, 517 with the new one in PR #37.
- `deptry .` failed locally before and passes now.
- Tried and dropped: the suite as three processes at once (235 s, for a new script and three times the memory), and a long-lived engine process.
- Left for later: the other pandapower tests could share starts too, for about 15 s.

## 2026-12-26 · Faster engine runs, and pull requests ready to merge (#40)
Tung, 2026-12-26: keep the open pull requests ready to merge, then find the largest measured saving for someone who uses the adapters, outside `hub/`, unattended.
- [x] Bring PRs #30, #31, #32 and #37 up to date with `main`, checked and reviewed again
- [x] `pandapower-n1`: build the grid with one call per table, and give each solve its start voltage (PR #41)
- [x] `opendss-hca`: read every line's loading in one call (PR #41)

### Results
Whole adapter command, before and after in turns, on one busy Windows laptop. The output was byte-identical in all 15 pairs and on 200 random inputs.

| Run | Before | After |
|---|---|---|
| N-1, 1,000 lines | 230, 154, 147 s | 108, 110, 127 s |
| N-1, 300 lines | 39, 37, 37 s | 19, 23, 29 s |
| Hosting capacity, 5 kW steps | 32, 18, 26 s | 15, 11, 14 s |

- Merge order for the open pull requests: #37 first, because it saves the most, then #31, then #30 and #32. Together on `main` they passed the full suite: 514 passed, 13 skipped.
- Tried and dropped because the answers changed: bisecting the hosting-capacity steps, and starting each outage from the last one's voltages.
- For Tung to decide: `insecure_outages` has no limit. With all 100 outages failing on a 100-line grid it is about 20,000 characters, so 1,000 would be about 200,000, too much for an agent to read. A limit would change what the record holds.

## 2026-12-26 · Second hunt: finished REopt jobs picked up sooner (#43)
Tung, 2026-12-26: one more hunting round outside `hub/`, unattended.
- [x] `reopt-api`: look for the result every 20 s with the user's own key; `DEMO_KEY` keeps 60 s, and so does the wait after a broken poll
- [x] Try splitting large N-1 runs over processes, and drop it

### Results
- Against a local server on a real clock, a 189 s job (the length of the one real job on record) comes back after 202 s instead of 242 s. A job saves 40, 20 or 0 s depending on when in a minute it ends, 20 s on average. The live API was not called.
- Four jobs at once on one key make about 720 requests an hour, of the 1,000 allowed.
- Dropped: N-1 outages in four processes. The output was identical. A 1,000-line grid took 79 s instead of 143 s and a 700-line grid 43 s instead of 63 s, but 500 lines and fewer gained little or nothing. A run takes about 830 MB instead of 170 MB, and the hub can start four at once.

## 2026-12-26 · The first `gta doctor` builds two engines at a time (#50)
Tung, 2026-12-26: make the first `gta doctor` take much less than its 323 s, unattended. It is in `hub/`, so Tung merges it.
- [x] Measure how many builds at once 4 cores and little memory can take
- [x] Build two at a time, with the same report in the same order
- [x] Ctrl-C still ends it at once: no build waits in a queue

### Results
First builds of every Python engine, `pvlib` (#9) included, with a warm pip cache on one busy Windows laptop.

| Builds at once | Round 1 | Round 2 |
|---|---|---|
| 1 | 444 s | 330 s |
| 2 | 208 s | 161 s |
| 3 | 352 s, next to another heavy job | 188 s |

- A third build saves nothing, because `pandapower-n1` alone takes most of the time. One build of a large engine holds about 540 MB of memory.
- Dropped: `pip --no-compile`. pip took 68 s instead of 116 s for `pandapower-n1`, but its first `version` then took 62 s, over the hub's 60 s limit.
- The hub is at 2,200 lines, its whole budget. Merge #37 and #31 first: together they remove 10 lines.

## 2026-12-26 · Last hunt: a new user with only the README (#45, #46)
Tung, 2026-12-26: go from a clean clone to a first correct result with each adapter that needs no key, measure it, and fix what is costly outside `hub/`, unattended.
- [x] README: one data root for `gta doctor` and the client config, commands that run as written, where the example inputs are, and a first `pysam` run without a key (#45)
- [x] `gta --skill` crashes on Windows when its output is captured (#46): in its own pull request, for Tung to merge because it is in `hub/`. Done: PR #48, merged 2026-12-26.

### Results
Clean clone, empty home folder and empty caches, on one busy Windows laptop.

| Step | Old README | New README |
|---|---|---|
| Clone and install | 13 s | the same |
| First `gta doctor` | 323 s, 780 MB | the same |
| First runs with `opendss-hca`, `pandapower-n1` and `pysam` | 57, 155 and 37 s | 3, 7 and 1 s |
| Engines on disk | two copies, 1.5 GB | one copy, 780 MB |

- The old client config named another data root, so the server built every engine a second time. The `pandapower-n1` run is one with a wrong bus name: the error took 155 s to come back.
- `pandapower-n1` and `pysam` gave the recorded results. The test suite passed without `PYTHONUTF8`: 519 passed, 15 skipped.
- CSV files saved from Excel work. Other common mistakes in them give an error that names the problem.
- Not measured: `reopt-api` (needs a key), `pacta` and `trisk` (need Docker).
- Left for Tung: the first `gta doctor` builds the engines one after another, in `hub/`.

## 2026-12-26 · M9: pvlib goes from listed to wrapped (#9)
Tung, 2026-12-26: wrap the next tool from the catalog, unattended.
- [x] Check the list: the rebuild ran 68 minutes before `pandapower-n1` merged, so #20 is out of date and `main` is right
- [x] Pick `pvlib-python`; ADR 0036 says which tools were passed over and why
- [x] Adapter `pvlib` with one run type, `pv_yield`, and tests against SAM on the same weather file

### Results
- Against SAM on a west-facing 1 MW array, the year differs by 0.6 % and the hours by 1.9 % on average. Placing the sun at the start of each hour instead of the middle gives 6.6 %.
- `gta check` passes on a copy of the folder with an example input added.
- The first `gta doctor` grows by 234 MB and one more environment.
- Of 20 public weather files, five have hours 30 or 40 minutes off the sun. The adapter refuses them and names the shift that fits.
- A playbook that runs `pvlib` and then `pysam` came later the same day, see below.

## 2026-12-26 · M9: windpowerlib goes from listed to wrapped (#9)
Tung, 2026-12-26: wrap the next tool from the catalog after `pvlib`, unattended.
- [x] Pick `windpowerlib`; ADR 0037 says which tools were passed over, and that this one's last commit is from February 2024
- [x] Adapter `windpowerlib` with one run type, `wind_yield`, and tests against SAM on the same wind

### Results
- Against SAM on a made-up 2 MW turbine, the year differs by 0.12 % at sea level and 1.9 % at about 1,500 m, where the two engines correct for thin air in different ways.
- The first `gta doctor` grows by about 150 MB and one more environment.
- A playbook that runs `windpowerlib` and then `pysam` came later the same day, see below.

## 2026-12-26 · Playbooks from hourly yield to a PPA price (#9)
- [x] `solar-yield-ppa` (`pvlib`, then `pysam`) and `wind-yield-ppa` (`windpowerlib`, then `pysam`), each with a fixed chain, golden case and recorded example
- [x] `pysam` takes `inverter_replacement_cost_per_kw`; the default of 100 is what it used before, so earlier results do not move

### Results
- Both adapters move from wrapped to certified. Neither playbook needs a key or Docker.
- `pysam` prices every plant with SAM's solar defaults. SAM's wind defaults have no reserve for new inverters. In a separate check (10 MW at a flat 32 % capacity factor, 16 million USD, 7 cents per kWh), that reserve alone lowered the owner's return from 10.5 % to 8.1 % and raised the target price by 4 %, so the wind chain sets it to 0.
- One solar default stays in the wind price: cash cover on the debt of 1.3, where SAM's wind default is 1.4. It moves the price by 0.6 %, and the playbook tells the user.

## 2026-12-31 · Adapter registration test, a true open list, engine environments apart (#9, #2)
Tung, 2026-12-31: three small pieces in this order, unattended. No new feature.
- [x] One test names every list that forgot an adapter: import rules, `PYTHONPATH` and deptry lines in CI and `CLAUDE.md`. It found five adapters missing from the deptry commands in `CLAUDE.md`
- [x] Check the 25 open boxes above against merged pull requests, tags and code, and close the finished ones: 21 were done, one was done in part and is now split, three stay open
- [ ] Engine environments in their own hub module, as a pull request for Tung to merge: it touches `hub/`

"Early PR" in the notes above means a pull request from before the repo went public on 2026-12-17. Four older items are still open: an outside reviewer for the Evidence schema (#8), two monthly catalog cycles, and two that Tung put off with no date (V3-1 and a named practitioner).

## 2027-01-02 · One adapter-check script, monthly catalog check, and next catalog engines (#9)
- [x] One script (`scripts/check_adapters.py`) runs `import-linter` and per-adapter `deptry` from `adapters/*/adapter.yaml`; CI, `CLAUDE.md`, and `CONTRIBUTING.md` call it instead of hand-typed lists
- [x] Replace the retired `/codebase` rule in `CLAUDE.md` with `/masterplan`
- [ ] Check whether the monthly catalog workflow pushed a January branch; review and merge if so
- [x] Evaluate the top of `catalog/catalog.csv` (ADRs 0036–0037 method) and wrap the next qualifying engine with ADR, lock, limitations, honest refusals, and independent tests: `oemof-solph` (score 10, MIT, 29 authors; ADR 0038; 12 wheel packages / ~115 MB with `highspy`, no OS solver binary; `storage_dispatch` run type)
- [x] Add a playbook with fixed chain, golden case, and recorded example for the new engine if it answers a practitioner question: `solar-storage-dispatch` (`pvlib` -> `oemof-solph`, moving `oemof-solph` from `wrapped` to `certified`)
- [x] Score and wrap `tespy` (score 10, MIT, 24 authors; ADR 0039; ~271 MB wheel-only lock; `heat_pump_design` run type) from listed to wrapped
- [x] Add `heat-pump-sizing` playbook, golden case, and recorded example moving `tespy` from `wrapped` to `certified`
- [x] Score and wrap `pandapipes` (score 10, BSD-3-Clause, 13 authors; ADR 0040; ~298 MB wheel-only lock; `gas_conversion` run type) from listed to wrapped

## 2027-01-02 · Finish pandapipes, hydrogen-pipe-conversion playbook, January catalog, and next engine (#9)
- [x] Finish and merge `pandapipes` adapter (`gas_conversion`, ADR 0040) after tests, `gta check`, and fresh review
- [ ] Add `hydrogen-pipe-conversion` playbook with fixed chain, golden case, and recorded example moving `pandapipes` from `wrapped` to `certified`
- [ ] Check whether `.github/workflows/catalog.yml` pushed a January branch; review and merge if present
- [ ] Evaluate the next qualifying engine from `catalog/catalog.csv` (ADRs 0036–0040 method) and wrap it with ADR, tests, and playbook if it fits
