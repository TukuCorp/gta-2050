# Architecture decision records

An ADR is a short note recording one architectural decision: the context that forced it, the choice made, and what it commits us to. This folder keeps them next to the code they shape.

Write one before:

- adding a new dependency (DEC-018 in `AGENTS.md`);
- changing any contract in `spec/`.

To add an ADR, copy `0000-template.md` to the next number, `0001-<slug>.md`, fill in every section, and open it in the same PR as the change it explains.

ADRs are never edited after acceptance. To change a decision, write a new ADR that supersedes the old one and set the old one's status to `Superseded by <NNNN>`.
