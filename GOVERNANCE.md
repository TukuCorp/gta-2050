# Governance

## Maintainer

Tung Ho is the sole maintainer and is accountable for everything in this repository, including code written and merged by AI agents (see [AI_POLICY.md](AI_POLICY.md)).

## How decisions are made

The maintainer decides. Significant decisions are recorded with their reasons, in `research/` during the design phase and in `docs/adr/` from then on. Anyone can propose a change by opening an issue.

## Roles

| Role | Who | Can do |
|---|---|---|
| Maintainer | Tung Ho | Everything, and sets direction. Merges every change to `hub/`, `spec/` or the Evidence schema |
| Orchestrator agent | Claude Code | Issues, reviews, PRs, and merges of everything outside `hub/`, `spec/` and the Evidence schema after its review and all checks pass |
| Worker agent | Codex CLI | Implements a written brief on its own branch. Never pushes or merges |
| Contributors | Anyone | Open issues and publish mods in their own repos |

## If the maintainer steps away

If no maintainer is active for six months and no successor has been named, the repository will be archived read-only with a note in the README. The MIT licence lets anyone fork and continue the work.
