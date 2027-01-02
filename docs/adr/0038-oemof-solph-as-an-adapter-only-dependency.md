# 0038. oemof-solph as an adapter-only dependency

Date: 2027-01-02

## Status

Accepted

## Context

M9 wraps the tools at the top of `catalog/catalog.csv` (#9). After `pvlib` (ADR 0036) and `windpowerlib` (ADR 0037), gta can estimate hourly solar and wind yields and price a generator PPA (`pysam`) without an API key, but it still cannot optimize behind-the-meter battery dispatch offline; `reopt-api` requires an API key and a hosted call.

The highest-scoring unwrapped tools in the catalog all score 10 of 12:

| Tool | Status |
|---|---|
| Calliope | `calliope==0.7.0` requires Python 3.12; gta supports 3.11 |
| PyPSA | ~801 MB and 50+ packages (ADR 0036), which every user pays in the first `gta doctor` |
| oemof-solph | Selected here (MIT, 29 authors in 12 months, Python >=3.10) |
| HOPP | 46 dependencies, some without binary wheels (ADR 0036); 2 authors in 12 months |
| SBTi Temperature Alignment tool | Implements v1.0 of its method; last PyPI release `1.0` in September 2020; 2 authors in 12 months |

ADR 0036 passed over `oemof-solph` on the assumption that it required an externally installed solver binary. `oemof-solph==0.6.7` declares `highspy` (MIT) in its `[solver]` extra and solves directly through Pyomo's `highs` interface using binary wheels from PyPI. The full adapter environment is 12 packages (~115 MB, all wheels) with no external binaries.

## Decision

- The adapter pins `oemof-solph==0.6.7`, `highspy==1.16.1`, and `pandas==3.1.2` in `adapters/oemof-solph/requirements.in` and its hash-pinned `requirements.lock`, compiled with `--universal --generate-hashes --python-version 3.11 --exclude-newer 2026-12-19` as ADR 0011 describes. The hub, dev, and test environments install none of them.
- The one run type, `storage_dispatch`, optimizes 8,760 hours of behind-the-meter battery dispatch against a site's hourly load (`load_kw` CSV), hourly import tariff (`rate_per_kwh` CSV), and optional on-site generation (`generation_kw` CSV or JSON file + RFC 6901 `generation_pointer`, matching `pysam` so `pvlib` and `windpowerlib` outputs chain directly).
- When on-site generation is supplied, the model uses two buses (`gen_bus` -> `site` via a one-way unity-efficiency converter): on-site generation can feed the site, export to the grid, or curtail, while grid imports enter `site` directly and can never be re-exported or curtailed. When `allow_grid_charging` is `false`, battery charging connects to `gen_bus` instead of `site`.
- The battery enforces cyclic state of charge (`balanced=True`, returning to `initial_soc_fraction` at hour 8,760) so the optimizer cannot claim free energy from initial stored charge, and discharges only to `site` (no grid export from the battery).
- CSV inputs are parsed with Python's `csv` module (`utf-8-sig`, `strict=True`) and every value is validated as finite and non-negative across exactly 8,760 rows. The adapter refuses `min_soc_fraction >= max_soc_fraction`, `initial_soc_fraction` outside `[min_soc_fraction, max_soc_fraction]`, `allow_grid_charging=false` with no `generation_profile`, `export_price_per_kwh > 0` at or above the lowest hourly import rate, and non-optimal solver termination.
- When `degradation_cost_per_kwh == 0`, the LP adds a small tie-breaker (`1e-6 * max(max_rate, 1.0)` per kWh discharged — above HiGHS's `1e-7` dual feasibility tolerance) on battery outflow so the solver never burns zero-cost curtailed surplus in simultaneous charge-and-discharge losses or cycles a lossless battery on a flat tariff. The same tie-breaker applies in the objective to zero-rate grid import hours so on-site generation is always consumed before free grid power. Reported `optimized_bill` and `annual_degradation_cost` use only the user's actual tariff and `degradation_cost_per_kwh`.
- Normalized results omit peak grid import because an energy-only LP leaves the hourly peak undetermined among equal-cost dispatches; hourly `grid_import_kw` remains in `raw_result.json` with a limitation note.
- Tests check the real engine against closed-form analytical solutions (arbitrage, solar self-consumption, and degradation-cost threshold) and against an independent direct `highspy` LP built without `oemof-solph` or `pyomo` on the real synthetic `pvlib` + site load + TOU tariff case.

## Consequences

- The first `gta doctor` grows by one environment of about 115 MB (12 wheel packages).
- Perfect foresight over the full year, constant efficiencies, linear power limits, no demand charges, no capacity fade, and no battery-to-grid export are documented in the manifest's `limitations` and in Evidence `assumptions`.
- No playbook uses the adapter yet, so the catalog lists it as `wrapped`; a follow-up playbook (`solar-storage-dispatch`) moves it to `certified`.
- An engine or solver bump is its own PR: recompile the lock and rerun the closed-form and independent LP checks.
