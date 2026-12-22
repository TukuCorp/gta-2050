# 0031. Report view mods draw inside a sandboxed frame

Date: 2026-12-22

## Status

Accepted. Builds on ADR 0009, ADR 0017 and ADR 0029, and does the report view half of #8.

## Context

ADR 0029 moved the report body to a built-in view and left mods out, because CSS or markup from a mod could hide or forge the answer, the mod stamp or the limitations note. No mod may do that, or remove the lineage (DEC-025). The run sections hold the lineage and the warnings, so a mod that replaced them could drop both.

Cleaning a mod's HTML and scoping its CSS would be a large filter in the hub, and one gap would be enough to forge the stamp. Having a mod return data for the hub to draw would put a chart vocabulary in the hub.

## Decision

- A report view mod is a folder in `<data root>/mods/<name>/` with `view.yaml` (`spec/view.schema.json`) and one file of code, `view.py`. It has the built-in view's contract: Evidence records on stdin, `{"style", "sections"}` on stdout, run with the hub's `python -I`, standard library only.
- The hub puts the output in an `<iframe sandbox srcdoc>` with every permission off and the report's own Content-Security-Policy. It strips literal hidden characters, as it does everywhere, and escapes the whole document as one attribute.
- The view adds to the report and replaces nothing. The hub draws everything it draws without a view, and one line above the frame says a mod drew it.
- The mod stamp names the view, its version and its content hash, apart from the mods that made numbers. The crate lists it as software the page is based on, not as a run. Evidence never mentions it (ADR 0009).
- `gta check` runs a view on the example Evidence in `spec/examples/`. The pass, the re-hash before use and the stub rules are the ones adapters have (ADR 0017). A folder with both manifests does not load, so one content hash can never pass as two kinds of part.
- `render_report` takes an optional `view`, the name of an installed and checked view. No tool installs one.

## Consequences

- A view's code is still trusted code that runs as the user (ADR 0006). The frame protects the report's reader from the view's output, not the user from its code.
- A view can show anything inside its own frame, including a false claim, or text hidden or reordered with an HTML entity or CSS. The label above the frame and the hub's own sections around it are what a reader should trust.
- A frame without scripts cannot size itself, so it has a fixed height and scrolls. Printing cuts it off there.
- The hub grows to about 1,930 lines, which leaves about 70 of the v0.2 budget (ADR 0029). A fixed-chain playbook tool (ADR 0028) will need a cut first.
- Data packs, the other half of #8, still wait for an outside reviewer (ADR 0028).
