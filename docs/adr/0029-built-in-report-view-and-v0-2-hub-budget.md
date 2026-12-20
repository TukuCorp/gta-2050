# 0029. The report body moves to a built-in report view; the v0.2 hub budget is about 2,000 lines

Date: 2026-12-21

## Status

Accepted. Revises ADR 0020's budget for v0.2 and builds on ADR 0015 and ADR 0028. Tung chose the scope, the split and the runtime on 2026-12-21 (#7).

## Context

The hub was at 1,818 lines of `hub/*.py`, past the v0.1 budget of about 1,800 (ADR 0020). ADR 0028 makes the budget a failing CI check and asks for a v0.2 budget (V2-4). `STRATEGY.md` counts moving a responsibility into a part type the glossary already defines, such as a report view, as a real cut, as long as the audit-trail rules still bind that part.

The report's run sections and style are presentation, not hub work. The answer, the mod stamp, the limitations note, the security policy and the Process Run Crate are the audit trail (DEC-025).

## Decision

- The run sections and the style move to a built-in report view, `views/report/view.py`. It uses only the standard library, reads the Evidence records as JSON on stdin and writes `{"style", "sections"}` as JSON on stdout. It strips hidden characters and escapes every string itself (T7, T14).
- The hub keeps the locked parts: the title and answer checks, the answer block, the mod stamp, the limitations note, the Content-Security-Policy, the footer and the crate. A view cannot drop or change them, because they never pass through it.
- The hub runs the view as a child process under its own `python -I -X utf8`, through the runner's launcher: an allowlisted environment, no shell, and a timeout that kills the process tree (T1). The hub never imports a view.
- The wheel bundles `views/` beside `spec/`, `adapters/` and `playbooks/` (ADR 0019).
- This is the #7 cut only. The hub trusts the built-in view's HTML and CSS as its own. Report-view mods (#8) are not loaded yet: CSS or markup from a mod view could hide or forge the locked block, so #8 must scope or check a view's output first.
- A view that fails, times out or returns the wrong shape raises a RunError with the tail of its stderr.
- The v0.2 hub budget is about 2,000 lines of `hub/*.py`, tests excluded. `tests/test_repo_rules.py` fails above it.

## Consequences

- The report page is byte-identical to before, and the existing report tests prove it.
- The hub is at 1,796 lines after the cut, leaving about 200 lines for v0.2, including a fixed-chain playbook tool (ADR 0028).
- The view repeats the hub's hidden-character rule, because a part does not import the hub. A parity test and the report threat tests (T7, T14) fail if the two copies drift.
- Each report now starts one short child process.
