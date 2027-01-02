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

Activate the environment, so that your shell finds `gta`: `source .venv/bin/activate` on Linux and macOS, `.venv\Scripts\activate` in PowerShell, `source .venv/Scripts/activate` in Git Bash. Then check the machine:

```bash
gta doctor
```

`gta doctor` checks Python, builds each adapter's isolated environment (about 800 MB, several minutes the first time) and reports whether Docker, the Docker images and `NLR_DEVELOPER_API_KEY` are available. Missing Docker or an unset key is a warning, not a failure, because only some adapters need them.

Connect an MCP client:

```json
{
  "mcpServers": {
    "gta": {
      "command": "/path/to/gta/.venv/bin/gta",
      "args": ["serve"],
      "env": { "NLR_DEVELOPER_API_KEY": "YOUR_KEY_FOR_REOPT" }
    }
  }
}
```

On Windows the command is `C:\\path\\to\\gta\\.venv\\Scripts\\gta.exe`. Omit `env` if you do not run the REopt adapter.

gta keeps its engines, runs and reports in `~/gta` and reads input files from `~/gta/my-inputs`. To use another folder, pass the same `--data-root` to `gta doctor`, `gta check` and `gta serve`: each data root builds its own copy of the engines.

## Built-in playbooks

Copy the synthetic CC0 inputs for a playbook into `~/gta/my-inputs` (`mkdir -p` it first), without subfolders, then ask the agent to run that playbook. Only `onsite-ppa` needs a key and only `bank-transition-risk` needs Docker.

| Playbook | Question | Inputs |
|---|---|---|
| `onsite-ppa` | Size PV and storage against a synthetic time-of-use tariff | `load_8760_kw.csv`, `tou_rates_8760.csv` from `tests/golden/reopt-api/` |
| `bank-transition-risk` *(beta, v0.2; needs Docker)* | How does a loanbook fare under transition scenarios | `loanbook.csv`, `assets.csv`, `scenario.csv`, `region_isos.csv`, `carbon_price.csv`, `financial_features.csv`, `trisk_assets.csv`, `trisk_scenarios.csv` from `tests/golden/pacta/` |
| `grid-hosting-capacity` | How much PV can a feeder host before a limit binds | None; uses the bundled feeder |
| `grid-n1-security` | Does a meshed grid stay within voltage and line limits when any one line is lost | `buses.csv`, `lines.csv` from `tests/golden/pandapower-n1/` |
| `solar-yield-ppa` | What a solar plant generates in a year, and the PPA price that earns its owner a target return | `weather.epw`, made with `python scripts/synthetic_weather.py ~/gta/my-inputs/weather.epw` |
| `wind-yield-ppa` | The same for wind turbines | `wind_8760.csv` from `tests/golden/windpowerlib/` |
| `solar-storage-dispatch` | How much adding a battery to a solar plant cuts a site's annual electricity bill, offline | `weather.epw` (via `scripts/synthetic_weather.py`), `load_8760_kw.csv`, `tou_rates_8760.csv` from `tests/golden/reopt-api/` |
| `heat-pump-sizing` | Thermodynamic COP, electrical input power, and operating pressures for an industrial or district heat pump | None; takes temperatures, duty, and refrigerant directly |

`pysam` also runs on its own without a key: copy `pv_generation_8760_kw.csv` from `tests/golden/pysam/` and ask the agent for a `ppa_single_owner` run with the values in `ppa_single_owner.input.json` beside it.

For your own solar site, download its weather as an EPW file from [climate.onebuilding.org](https://climate.onebuilding.org). For wind, give a CSV file with a year of hourly wind speed, temperature and pressure (`wind_speed_m_s,temperature_c,pressure_pa`), and the power curve from the turbine's datasheet. `pvlib` and `windpowerlib` also run on their own, without the price.

To browse the recorded example runs, build the static gallery with `python -X utf8 scripts/report_gallery.py` and open `.tmp/gallery/index.html`.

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
mkdir -p ~/gta/mods
cp -r docs/examples/mods/lcoe ~/gta/mods/my-tool
gta check ~/gta/mods/my-tool
```

A mod is a folder with an `adapter.yaml` manifest describing the engine, its inputs, its outputs and the command that runs it. `spec/` holds the JSON schemas for adapters, runs and evidence.

A mod can also be a report view, which adds its own drawing of the runs to a report. Copy `docs/examples/mods/result-cards` to start one.

## Repository layout

| Path | Contents |
|---|---|
| `hub/` | MCP server, CLI, run store, evidence writer, doctor |
| `adapters/` | Built-in adapters: `pysam`, `reopt-api`, `opendss-hca`; new since v0.1: `pandapower-n1`, `pvlib`, `windpowerlib`, `oemof-solph`, `tespy`, `pandapipes`; beta (v0.2, needs Docker): `pacta`, `trisk` |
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
uv pip install --python .venv --require-hashes -r requirements-test.txt -r requirements-dev.txt
python -m pytest tests -q
ruff check hub adapters scripts tests views
pyright
```

`gta --skill` prints the guide an agent follows to wrap a climate tool as a mod.

## Citation and licence

MIT. `CITATION.cff`, `THIRD_PARTY_NOTICES.md` and `LICENSE` cover citation and upstream terms. Fixtures use only data licensed for public redistribution (CC0, CC-BY or public domain). Client work belongs in the separate private `gta-work` repository.
