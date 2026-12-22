# result-cards: an example report view mod

Adds one card per run to a report: the headline numbers large, and groups of numbers as bars. It uses the standard library alone.

Mods are trusted code that run with your permissions and can read your files and keys (ADR 0006). Read a mod before you install it.

## Install

```
gta check docs/examples/mods/result-cards
```

The command prints `passed`. Then copy the folder into `~/gta/mods/result-cards/`, restart the MCP server and ask your agent for a report with the `result-cards` view. If you serve gta with `--data-root`, pass the same `--data-root` to `gta check` and copy the folder into that root's `mods/`.

To uninstall, delete the folder.

## Make your own

Copy the folder, change `name` in `view.yaml` and edit `view.py`. It is one file, run as `python -I view.py`:

- It reads a JSON list of Evidence records on stdin (`spec/evidence.schema.json`). A failed run has an empty `entity`.
- It writes `{"style": "<CSS>", "sections": "<HTML>"}` as JSON on stdout.
- Escape every string from a record with `html.escape`.

gta puts the output in a frame that allows no script, form, link target or remote load, so draw with HTML and CSS. The frame has a fixed height and scrolls. gta still draws the answer, the mod stamp, the limitations note and every run around it.
