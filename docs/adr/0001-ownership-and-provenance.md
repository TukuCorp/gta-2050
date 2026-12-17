# 0001. Ownership and provenance

Date: 2026-11-14

## Status

Accepted

## Context

gta will be published under the MIT licence and cited in public. Anyone who reuses or cites it needs to know who owns the code, where it came from, and that no third party can later claim it or force a takedown.

Tung Ho, the maintainer, confirmed on 2026-11-14 that their employment contract does not cover personal tool creation. The private history up to that date was committed under an earlier work identity, and `AGENTS.md` forbids rewriting history.

## Decision

- gta is Tung Ho's personal project. No employer or client has rights in it, and none is credited, thanked or named in the repository.
- Copyright is held by the contributors and recorded as "The gta Authors". Contributions come in under the MIT licence with a DCO sign-off (DEC-017); there is no CLA.
- All code, fixtures and docs are written fresh from public upstream documentation. Nothing is copied from any other repository: no code, configs, data or prompts (CON-002). Fixtures follow CON-001 and CON-005.
- Commits use the maintainer's personal GitHub identity and its noreply email. `scripts/check_author.py` runs as a pre-commit hook and blocks any other author email.
- The public repository starts from one squashed commit made with the personal identity. The private history stays private.
- Third-party engines are called as separate programs under their own licences, listed in `THIRD_PARTY_NOTICES.md` (DEC-021).

## Consequences

- Publishing, citing and forking gta need no one's permission.
- The private issue and PR history does not carry over to the public repository, so the launch loses that history as a credibility signal.
- Every agent and collaborator must commit with a GitHub noreply email, or the hook rejects the commit.
- If a contributor's employer could claim their work, that is settled by the contributor's DCO sign-off, not by gta.
