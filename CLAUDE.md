@AGENTS.md

# Orchestrator rules (Claude Code, DEC-020)

The shared code rules (stack, contracts first, anti-slop) are in AGENTS.md above. This file adds what only the orchestrator needs (DEC-018).

## Checks (CI runs all of them; run them before every push)
Install once: `uv venv .venv` then `uv pip install --python .venv --require-hashes -r requirements-test.txt -r requirements-dev.txt`.

| Check | Command | Catches |
|---|---|---|
| tests | `.venv/Scripts/python -m pytest tests -q` | contracts, scripts, repo rules (incl. the 1,000-line file cap) |
| ruff | `.venv/Scripts/ruff check hub adapters scripts tests views` and `.venv/Scripts/ruff format --check hub adapters scripts tests views` | lint, import order, formatting |
| pyright strict | `.venv/Scripts/pyright --pythonpath .venv/Scripts/python.exe` | type errors; silence a third-party typing gap only on its line, by rule name |
| vulture | `.venv/Scripts/vulture hub adapters scripts tests views --min-confidence 80` | dead code |
| import-linter | `PYTHONPATH="adapters/pysam;adapters/reopt-api;adapters/opendss-hca;adapters/pandapower-n1;adapters/pvlib;adapters/windpowerlib" .venv/Scripts/lint-imports` (`:` on Linux) | the hub importing an adapter, adapters importing each other |
| deptry | `.venv/Scripts/deptry .`, plus each adapter line below | imports missing from the pins, pins nothing uses; each adapter against its own `requirements.in` |
| PR size | CI only | warns above ~400 changed lines (lock files excluded) |

```bash
(cd adapters/pysam && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_pysam --package-module-name-map NLR-PySAM=PySAM)
(cd adapters/reopt-api && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_reopt_api)
(cd adapters/opendss-hca && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_opendss_hca --package-module-name-map dss-python=dss)
(cd adapters/pandapower-n1 && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_pandapower_n1)
(cd adapters/pvlib && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_pvlib)
(cd adapters/windpowerlib && ../../.venv/Scripts/deptry . --requirements-files requirements.in --known-first-party gta_windpowerlib)
```

- import-linter enforces "the hub never imports an adapter" (ADR 0010) and "adapters never import each other". Add each new Python adapter to `root_packages`, the hub's forbidden list, the independence contract, and the `PYTHONPATH` and per-adapter `deptry` lines in CI and above; `tests/test_repo_rules.py` names any place that lacks one.
- Widen `adapters scripts tests` in these commands to each new top-level package as it lands.
- Tool versions are hash-pinned in `requirements-dev.txt` (ADR 0008). A new tool, runtime dependency or test dependency needs an ADR.

## Budgets (revised only by ADR)
- v0.4 hub: about 2,200 lines of `hub/*.py`, tests excluded, enforced by `tests/test_repo_rules.py` (ADR 0034; was 2,000 in ADR 0029).
- A PR: about 400 changed lines. Over that, the summary says why, or the PR is split.
- A code file: 1,000 lines at most (enforced by `tests/test_repo_rules.py`).

## Review layers
- Every PR: `/simplify`, then `/code-review`. If a forked `/code-review` returns nothing, run a fresh-context reviewer agent on the diff instead; never merge on an empty review.
- Changes to `hub/`, `spec/` or the Evidence schema: review at medium effort or higher.
- Each milestone: a `/codebase` architecture review.
- Every PR summary answers Tung's question: what could be deleted, and why is each new file needed?
- Prefer deleting to adding. Generalize only when a second or third adapter needs the same thing.

## GitHub identity (DEC-026)
- This clone's git config sets the personal identity (`tukumalu`, noreply email) and a repo-local credential helper, so `git push` authenticates as `tukumalu`. Never change it.
- The machine's active `gh` account may be a work account. Run every `gh` command for this repo as `GH_TOKEN=$(gh auth token --user tukumalu) gh ...`, and check the PR author is `tukumalu` before merging.

## Keep for yourself
- Issues, task briefs, and anything in `hub/`, `spec/` or the Evidence schema.
- Every review, push, PR and merge. Work in `gta-work` or with client data, API keys or the denylist.

## Delegate to a Codex worker
Fixtures, golden tests, adapter boilerplate and docs, but only when the brief can name its acceptance command.

1. Write the brief from `docs/agents/task-brief.md`, including the failing test, and confirm the test fails.
2. Create an isolated worktree: `git worktree add ../gta-wt/<issue#> -b <type>/<issue#>-<slug>`. Commit the failing test there.
3. Give the worktree its own test environment, because the sandbox has no network and can't write the uv cache:
   `uv venv ../gta-wt/<issue#>/.venv` then `uv pip install --python ../gta-wt/<issue#>/.venv -r requirements-test.txt`. The brief's commands run `.venv/Scripts/python -m pytest --worker-sandbox`, which builds `tmp_path` under the gitignored `.tmp/` (#9).
4. Run the worker headless, with the sandbox overriding the global config:
   `codex exec -m opencode-go/deepseek-v4.1-flash -s workspace-write -C ../gta-wt/<issue#> --output-schema docs/agents/handoff.schema.json -o ../gta-wt/<issue#>.handoff.json - < brief.md`
   Never give the sandbox write access to `.git`: a worker could then plant a git hook that runs unsandboxed on your next commit.
5. Never trust the handoff. Read the diff, re-run the acceptance commands, run the full test suite outside the sandbox, then run `/simplify` and `/code-review`.
6. Send rework at most twice. After that, do it yourself or re-scope the issue.
7. Commit the worker's changes yourself with both trailers (`Assisted-by: codex/<model>` and your own). Push the branch, open the PR with the plain-language summary, and log the worker model and rework rounds on the issue (Q-010). Squash-merge once your review and all checks pass.
8. At most 3 workers in parallel.
