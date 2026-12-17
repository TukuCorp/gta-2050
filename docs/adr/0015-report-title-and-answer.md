# 0015. The report takes a title and an answer

Date: 2026-11-20

## Status

Accepted. Changes the `render_report` contract in `spec/README.md`; changes no schema.

## Context

`render_report` took only run ids. A report built from them alone shows numbers, inputs and lineage but never says what question they answer, so the person reading it has to rebuild that from the chat. The design review (A8) found that the report had no content owner. The agent knows the question and the conclusion; the hub does not, and must not invent one.

The agent's words are untrusted in the same way engine text is: they can carry markup, script, or text copied from a hostile input or a mod's output. And a reader must be able to tell the agent's conclusion apart from what the hub recorded.

## Decision

- `render_report` takes `title` and `answer` as well as run ids. Both are required plain text written by the agent: `title` names the question, 1 to 200 characters, and `answer` gives the agent's conclusion, 1 to 4,000 characters. Lengths are counted in Unicode code points on the text as sent, before any stripping or escaping, and text that is empty, only whitespace or too long is a tool error.
- Both are treated exactly like engine text: HTML-escaped, with bidi and zero-width characters stripped, and never read as markup (threat model T7 and T14).
- The report labels the answer as written by the agent and shows it apart from the Evidence it cites, so it cannot pass for a hub or engine result.
- Neither field shapes the report's file name or path, which the hub chooses alone, so agent text can never point a write elsewhere.
- Neither field is stored in an Evidence record. They belong to the report, not the audit trail (ADR 0006).

## Consequences

- Each report states its question and conclusion, so it can be read without the conversation that produced it.
- The agent can still write a wrong or misleading answer. The label and the cited Evidence beside it are the reader's defence, not the hub.
- The T7 conformance test (`test_report_escapes_engine_text`, #36) must also feed markup through `title` and `answer`, and the T14 report tests must cover them too, including `test_report_bounds_title_and_answer` for the limits.
