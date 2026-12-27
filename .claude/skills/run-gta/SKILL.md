---
name: run-gta
description: Start and check the gta MCP server. Use before claiming a change to the hub, an adapter, a playbook or a report view works, or when asked to run or start gta.
---

# Run gta

From the repo root, with the `.venv` from the README's Quickstart. On Linux and macOS the commands are in `.venv/bin`.

```bash
.venv/Scripts/gta doctor                                  # engines, Docker and secrets
.venv/Scripts/python .claude/skills/run-gta/smoke.py .venv/Scripts/gta.exe
```

- `gta serve` talks MCP over standard input, so started by hand it only waits. `smoke.py` starts it on a temporary data root and prints the server name and its tools.
- `gta check <folder>` is for mods, which carry their own examples; try it on one in `docs/examples/mods/`. The built-in adapters are covered by `pytest`.
- `doctor` builds missing engine environments, which can take minutes the first time. A `warn` for Docker or the REopt key is fine unless your change needs them.
- For a report view, build the gallery with `.venv/Scripts/python -X utf8 scripts/report_gallery.py` and open `.tmp/gallery/index.html`.
- Then run the checks in `CLAUDE.md`.
