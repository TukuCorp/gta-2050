# 0016. A Process Run Crate beside each report

Date: 2026-11-20

## Status

Accepted. Adds the crate to the `render_report` contract in `spec/README.md`. It changes no schema and adds no tool.

## Context

DEC-013 promised a Workflow Run RO-Crate beside each report, so an outside reviewer can read a report's provenance in a format they already know, without learning the Evidence schema. The profile that fits "a tool was run on inputs and made outputs" is the Process Run Crate. Its current release is 0.6 (https://w3id.org/ro/wfrun/process/0.6), built on RO-Crate 1.3; the research note of 2026-10-27 had confirmed only 0.5.

A report's files stay where gta wrote them, in run folders and the staged inputs, all under the data root. Copying them into each crate would duplicate every input for every report. RO-Crate 1.3 lets a `File` entity whose `@id` starts with `#` describe a file that is deliberately not in the crate, with `localPath` saying where to find it. A relative `@id` would have to resolve inside the crate folder, and an absolute `file://` id would put the user's home path in the crate.

## Decision

- `render_report` writes `reports/report_<id>.crate/ro-crate-metadata.json` next to `reports/report_<id>.html`, and returns both paths. The crate is written first and the page last, so a page never lacks its crate.
- The crate conforms to Process Run Crate 0.6 and RO-Crate 1.3. Its `@context` is the RO-Crate 1.3 context plus the workflow-run terms context, which defines `sha256`.
- Each run in the report's lineage is one `CreateAction`, `@id` `#<run id>`, listed under the root's `mentions`:
  - `instrument` is the engine, a `SoftwareApplication` with `name` and `softwareVersion` from the Evidence record;
  - `object` is every file in `used`, `result` is the raw result, and `subjectOf` is the run's `evidence.json`;
  - `startTime`, `endTime`, `actionStatus` (`CompletedActionStatus` or `FailedActionStatus`), and `error` for a failed run;
  - `description` names the adapter, its version, whether it is built in or a mod, and its content hash, so the mod stamp (ADR 0009) survives the export.
- Every file is a `#<path from the data root>` `File` entity with `sha256`, `encodingFormat`, `localPath` (the same path) and, for an input with a recorded licence, `license`. A `used` entry without a path is named by its hash instead. All of them, and the report page as `mainEntity`, are listed under the root's `hasPart`.
- Every string in the crate is stripped of hidden characters, as on the page (T14). The root's `name` is the report title. Its `license` says that gta grants no licence for the results.
- If two records in a lineage give the same file different hashes, no report or crate is written.
- The crate is an export. The Evidence record stays the source of truth (ADR 0006), and nothing in the crate is read back by gta.

## Consequences

- A reviewer can load a report's provenance into RO-Crate tools. The files themselves travel separately, with the data root or as the reviewer asks for them.
- A later profile release needs a new ADR, a change to the profile and context constants in `hub/crate.py`, and a new golden crate.
- The crate does not carry assumptions, warnings or the limitations note. The page carries those, and the Evidence records it points to hold them in full.
