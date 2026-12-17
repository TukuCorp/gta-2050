# Lessons

- **activeContext.md: never check off a line with a global `sed s///`.** The file holds many identical `- [ ] PR, merge` lines from earlier sections, so a pattern replace changes all of them (2026-11-22, twice). Edit by line number after `grep -n`, or append to the current section, then check `git diff -- activeContext.md` before committing.
- **Recording `claude -p` from Git Bash:** set `MSYS_NO_PATHCONV=1` on every command that takes a `/mcp__gta__...` prompt, including the transcript converter, or Git Bash turns it into `C:/Program Files/Git/...`. Give the gta server `PYTHONPATH` in the MCP config's `env`; `cwd` was not applied (2026-11-28, #135).
- **This clone's `.git/info/exclude` ignores `reports/`**, so `docs/examples/*/data/reports/` needs `git add -f` (2026-11-28, #135).
