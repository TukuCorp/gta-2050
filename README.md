# gta-2050: green-transition-anything

One MCP server that lets AI agents run open-source energy-transition and climate-finance engines, with a locked audit trail behind every run. The v0.1 launch ships `pysam`, `reopt-api` and `opendss-hca` (PySAM, the hosted REopt API and an OpenDSS hosting-capacity engine), none of which need Docker. The `pacta` and `trisk` adapters (PACTA and TRISK) are in beta for v0.2 and need Docker.

**Status:** alpha, built in public. Version 0.1.0a1 is installed from a tag, not from PyPI. Follow progress in GitHub Issues, Milestones, Releases, and [docs/game-plan.html](docs/game-plan.html).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/architecture-light.svg">
  <img alt="Architecture diagram" src=".github/assets/architecture-light.svg">
</picture>

The hub never names an engine. It loads parts, each a self-contained folder: an adapter, a playbook, a report view or a data pack. Built-ins ship with the package; mods live wherever the user puts them.

## Quickstart

Install from a clone with `uv` and Python 3.11 or newer. The first command installs hash-pinned dependencies; the second registers the `gta` command.

```bash
git clone https://github.com/TukuCorp/gta-2050.git && cd gta-2050
uv venv .venv
uv pip install --python .venv --require-hashes -r requirements-test.txt
uv pip install --python .venv --no-deps -e .
```

Check the machine:

```bash
.venv/Scripts/gta doctor     # .venv/bin/gta on Linux and macOS
```

`gta doctor` checks Python, builds each adapter's isolated environment and reports whether Docker, the Docker images and `NLR_DEVELOPER_API_KEY` are available. Missing Docker or an unset key is a warning, not a failure, because only some adapters need them.

Connect an MCP client:

```json
{
  "mcpServers": {
    "gta": {
      "command": "/path/to/gta/.venv/bin/gta",
      "args": ["serve", "--data-root", "/path/to/gta-data", "--inputs", "/path/to/my-inputs"],
      "env": { "NLR_DEVELOPER_API_KEY": "YOUR_KEY_FOR_REOPT" }
    }
  }
}
```

On Windows the command is `C:\\path\\to\\gta\\.venv\\Scripts\\gta.exe`. Omit `env` if you do not run the REopt adapter.

## Built-in playbooks

Copy the synthetic CC0 inputs for a playbook flat into `--inputs`, then ask the agent to run that playbook.

| Playbook | Question | Inputs |
|---|---|---|
| `onsite-ppa` | Size PV and storage against a synthetic time-of-use tariff | `load_8760_kw.csv`, `tou_rates_8760.csv` from `tests/golden/reopt-api/` |
| `bank-transition-risk` *(beta, v0.2; needs Docker)* | How does a loanbook fare under transition scenarios | `loanbook.csv`, `assets.csv`, `scenario.csv`, `region_isos.csv`, `carbon_price.csv`, `financial_features.csv`, `trisk_assets.csv`, `trisk_scenarios.csv` |
| `grid-hosting-capacity` | How much PV can a feeder host before a limit binds | None; uses the bundled feeder |
| `grid-n1-security` | Does a meshed grid stay within voltage and line limits when any one line is lost | `buses.csv`, `lines.csv` from `tests/golden/pandapower-n1/` |

To browse the recorded example runs, build the static gallery with `.venv/Scripts/python -X utf8 scripts/report_gallery.py` and open `.tmp/gallery/index.html`.

Each playbook explains the run order, the evidence it expects and the limits of the answer. The agent can take the steps one at a time, or run them as one fixed chain with the `run_playbook` tool, which passes each result on and stops at the first failure (ADR 0035). The hub has no general workflow engine.

## Sign a report

`gta sign` signs a report, and every file behind it, with your own SSH key. `gta verify` tells a reader whether anything changed since.

```bash
gta sign ~/gta/reports/report_<id>.html --key ~/.ssh/id_ed25519
gta verify ~/gta/reports/report_<id>.html --signer their-key.pub
```

Send the report together with the `.crate` folder beside it, and give your public key by a route the reader trusts. A signature shows which key signed. It does not show that the results are right (ADR 0034).

## User mods

Wrap another CLI tool as a local mod by copying the example mod into your data root, editing it, running `gta check` and restarting `gta serve`:

```bash
cp -r docs/examples/mods/lcoe ~/gta/mods/my-tool
gta check ~/gta/mods/my-tool
```

A mod is a folder with an `adapter.yaml` manifest describing the engine, its inputs, its outputs and the command that runs it. `spec/` holds the JSON schemas for adapters, runs and evidence.

A mod can also be a report view, which adds its own drawing of the runs to a report. Copy `docs/examples/mods/result-cards` to start one.

## Repository layout

| Path | Contents |
|---|---|
| `hub/` | MCP server, CLI, run store, evidence writer, doctor |
| `adapters/` | Built-in adapters: `pysam`, `reopt-api`, `opendss-hca`; new in v0.2: `pandapower-n1`; beta (v0.2, needs Docker): `pacta`, `trisk` |
| `playbooks/` | Practitioner question guides and run order |
| `spec/` | Adapter, evidence and run-output schemas |
| `tests/` | Contract, adapter, repo-rule and golden tests |
| `scripts/` | Maintenance scripts, synthetic inputs, golden recording |
| `catalog/` | Scored list of transition engines, wrapped or not |
| `docs/` | Architecture decisions, launch checklist, game plan |
| `research/` | Design briefs and spikes |

## Development

The repository uses a two-tier workflow: a Claude Code orchestrator and Codex workers, one branch per issue, Conventional Commits, and squash merges. `AGENTS.md` holds the data and git rules; `CLAUDE.md` holds the orchestrator checks and budgets. Changes land through a branch and a pull request, not an unreviewed push to `main`.

```bash
.venv/Scripts/python -m pytest tests -q
.venv/Scripts/ruff check hub adapters scripts tests
.venv/Scripts/pyright --pythonpath .venv/Scripts/python.exe
```

`gta --skill` prints the machine-readable guide that an agent reads when it drives the hub, including the tool list, input rules and evidence expectations.

## Citation and licence

MIT. `CITATION.cff`, `THIRD_PARTY_NOTICES.md` and `LICENSE` cover citation and upstream terms. Fixtures use only data licensed for public redistribution (CC0, CC-BY or public domain). Client work belongs in the separate private `gta-work` repository.
