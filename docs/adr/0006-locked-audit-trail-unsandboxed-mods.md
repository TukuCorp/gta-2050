# 0006. The audit trail is locked; mods are trusted and unsandboxed

Date: 2026-11-14

## Status

Accepted. Amended by 0009: reports compute the mod stamp from the lineage, naming mod runs and a mod report view but not playbooks. Amended by 0028: signing and an opt-in mod sandbox are allowed. Amended by 0034: a user can sign a report.

## Context

gta-2030 results are meant to be cited in proposals and at events (DEC-002), so a reader must be able to trust where a number came from. Users also need to change what gta-2030 does through mods (DEC-025). A sandbox would let untrusted mods run safely but adds a large, hard-to-test layer. Signed Evidence records would prove integrity but need key management. Tung decided both trust questions on 2026-11-09.

## Decision

- No mod can change the Evidence record format or remove the lineage, the mod stamp or the limitations note. This is the one exception to built-ins and mods loading the same way.
- Every report names each mod that touched its result, with the mod's content hash.
- Mods are trusted code that run with the user's permissions. There is no sandbox.
- No MCP tool installs or enables a mod. A human approves every install outside MCP.
- Evidence fields use W3C PROV names, and each report exports a Process Run Crate. Evidence records are not signed (DEC-013).

## Consequences

- A cited number always shows its engine, inputs, lineage and any mods involved.
- A malicious mod can read local files and the user's NLR key. `SECURITY.md`, the README and the creator guide say so, and the threat model records it as an accepted risk (DEC-023).
- Text returned by an engine or a federated server cannot trigger a mod install.
- Without signing, the audit trail shows provenance but does not prove a record was not edited after the fact.
