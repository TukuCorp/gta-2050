# AGENTS.md: rules for every agent working in gta

`gta` (green-transition-anything) is a thin MCP hub over CLI-first adapters for open-source climate and transition tools. The design lives in `research/2026-10-26_green-transition-anything-brainstorm.md` (DEC-001 to DEC-026) and `docs/adr/`. gta is built in public (ADR 0026): write everything here for any reader.

## Data (CON-001, DEC-007)
- Fixtures use only data licensed for public redistribution (CC0, CC-BY or public domain) or data gta generates itself, with the source and licence recorded. Never IEA, NGFS or ABCD data (DEC-021).
- Synthetic, generic data only. No client names, client data or Vietnam-specific material, anywhere in the repo or its history.
- Real-work configs and outputs belong in the private `gta-work` repo, never here.
- Issues, PR bodies, review comments, commit messages and tracked notes (`activeContext.md`, `lessons.md`) are public too. The same rules apply to them, and nothing about `gta-work`, its clients or the denylist goes in them.

## Git (DEC-017)
- Never push to `main`. One branch per issue: `<type>/<issue#>-<slug>` with types `feat`, `fix`, `docs`, `test`, `chore`, `refactor`.
- Conventional Commits (`feat(pysam): add run tool`). Agents never add `Signed-off-by`: only Tung certifies the DCO. Agent commits carry an `Assisted-by: <harness>/<model>` trailer (DEC-017, DEC-024).
- The orchestrator squash-merges its own PRs once its review and all checks pass; from go-public (Gate 1, ADR 0026), PRs touching `hub/`, `spec/` or the Evidence schema are merged by Tung (Q-014). Workers never merge. Undo with a revert PR, never by rewriting history.
- Identity (DEC-026): commit only as the maintainer's personal GitHub account with its noreply email; the `author-noreply` hook enforces it. Never use a work account, work email or work machine, and never name an employer anywhere in the repo.

## Code (DEC-018)
- Contracts first: `spec/adapter.yaml` and the Evidence schema define correct behaviour.
- Adapters are self-contained folders and never import each other. The hub never names a specific engine.
- Stack: Python 3.11+, uv, ruff, pyright strict, pytest, MCP Python SDK, pydantic, typer. A new dependency needs an ADR in `docs/adr/`.
- No speculative features, catch-all `utils`, TODO/placeholder code, mocked engine tests, or comments that restate code.
- The audit trail is locked (DEC-025). Never give a mod a way to change the Evidence schema or remove the mod stamp, lineage or limitations note. Never add an MCP tool that installs or enables a mod.

## Two-tier workflow (DEC-020)
Opus 5.5 in Claude Code is the **orchestrator**. Codex CLI running an opencode-go model is the **worker**.

**If you are a worker** (started by `codex exec` with a task brief):
1. Do only what the brief says. Change only the files it allows. Do not redesign, rename public interfaces, or add dependencies.
2. Turn the brief's failing test green, then run every acceptance command in the brief.
3. Leave your changes uncommitted. Your sandbox can't write `.git` on purpose; the orchestrator commits after review. Do not push or open a PR.
4. If you are blocked or the brief seems wrong, stop and report `blocked`. Do not improvise around it. If a command fails because of the sandbox (permissions, no network), report it; do not patch Python, redirect caches or retry elsewhere.
5. Reply with JSON that matches `docs/agents/handoff.schema.json`.

**If you are the orchestrator:** see `CLAUDE.md`.
