# lcoe: an example mod

A gta mod that computes a levelized cost of energy: discounted lifetime cost divided by discounted lifetime energy. It runs on the standard library alone, so its `requirements.lock` is empty and `gta check` needs no network. It is an example for the creator guide, not a built-in, and every report it touches carries the mod stamp. The numbers in `examples/` are synthetic.

Mods are trusted code that run with your permissions and can read your files and keys (ADR 0006). Read a mod before you install it.

## Install

```
gta check docs/examples/mods/lcoe
```

The command prints `passed`. Then copy the folder into `~/gta/mods/lcoe/` and restart the MCP server. `list_parts` shows `lcoe` as a `wrapped` mod. If you serve gta with `--data-root`, pass the same `--data-root` to `gta check` and copy the folder into that root's `mods/`.

To uninstall, delete the folder.

## Files

| File | What |
|---|---|
| `adapter.yaml` | the manifest (`spec/adapter.schema.json`) |
| `schemas/` | the `lcoe` run type's input and result schemas |
| `gta_lcoe/__main__.py` | `python -m gta_lcoe run\|version`, per the adapter CLI contract |
| `examples/lcoe.input.json` | the example input `gta check` runs |
| `requirements.lock` | empty: no dependencies |
