# 0009. The mod stamp is computed from the lineage, not stored in Evidence

Date: 2026-11-19

## Status

Accepted. Amends the mod-stamp part of ADR 0006; its other decisions stand.

## Context

ADR 0006 locked the mod stamp into the audit trail, and the step-5 Evidence schema stored it as a `mods` array of every mod that touched a result: adapters, playbooks, report views and data packs. The step-6 design review found that the hub cannot fill that array honestly:

- A playbook is an MCP prompt the agent reads. The hub never learns which playbook, if any, led to a `start_run` call.
- A report view runs after the Evidence record is written, so the record cannot name it.
- For adapters, the stamp only repeated `activity.adapter.origin` and `content_hash`, which every record already carries.

A field the hub fills by guessing would be the weakest part of a record meant to be cited.

## Decision

- The Evidence record has no `mods` field. The schema rejects one.
- `render_report` computes the mod stamp for every report: each run in the lineage whose adapter `origin` is `mod`, with its content hash, plus the report view used when it is a mod.
- Playbooks are not stamped. The lineage shows exactly which runs, by which adapters, produced the numbers; that is what a reader needs to trust them.
- The audit-trail lock is unchanged in force: no mod may change the Evidence format, remove the lineage, hide the stamp on a report or remove the limitations note.

Tung chose this option on 2026-11-19 (DEC-025, revised).

## Consequences

- The stamp is always true: it is derived from fields the hub writes itself.
- A conformance test for `render_report` must show a mod run anywhere in the lineage producing a stamp; it joins the hub conformance suite.
- A playbook mod that steers an agent into a misleading sequence of runs is not named on the report. The runs it caused are, with their inputs.
- Data packs (v0.2) need a field that marks a `used` entity as coming from a mod, with its content hash, before they can appear on the stamp.
