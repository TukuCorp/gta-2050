# 0032. The monthly catalog job hands over a branch, not a pull request

Date: 2026-12-23

## Status

Accepted. Completes the monthly job that ADR 0030 left open (#9).

## Context

DEC-016 rebuilds the catalog every month. The rebuild clones about a thousand outside repositories and its result goes into a public repository. The organisation does not let GitHub Actions open pull requests, and a pull request opened with the workflow's own token starts no checks, while `main` requires them.

## Decision

- `.github/workflows/catalog.yml` runs on the 2nd of each month and on demand.
- The job that reads outside repositories has read-only access. It passes three files to a second job, which can write but runs no Python and clones nothing from outside.
- The second job pushes a branch and opens an issue with the wrap candidates and a link. A maintainer, or their agent, opens the pull request from that link, so every check runs.
- The pinned commit of the outside list moves out of `scripts/catalog.py` into `catalog/list-commit.txt`. `--latest` moves it.
- A rebuild that cannot read more than a tenth of the repositories, or that loses more than a tenth of the tools, writes nothing and fails.

## Consequences

- A monthly cycle counts once its pull request is merged, so it needs one human step.
- The branch's commit is by `github-actions[bot]` with its noreply address, an exception to DEC-026 for this job only. The squash merge into `main` carries the maintainer's identity.
- The client-name scan runs on the pull request, after the branch is pushed. The new text comes only from a list that is already public.
- A repository whose host is down that day loses its health columns, and so its score, until the next rebuild.
- If the outside list really shrinks by more than a tenth, the job fails until a pull request accepts it by changing `MAX_LOSS`.
- GitHub switches a schedule off after 60 days without activity in a public repository.
