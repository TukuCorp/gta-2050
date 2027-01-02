# Solar and battery dispatch: hourly yield with pvlib, optimal dispatch with oemof-solph

Use this when someone has a site's hourly load, a time-of-use electricity tariff, and a planned solar array plus battery, and asks how much adding the battery cuts the annual electricity bill and how it dispatches hour by hour — completely offline, with no API key. Run one step at a time with the gta tools; the dispatch run's Evidence links back to the yield run it used.

**As a fixed chain:** `run_playbook` with `solar-storage-dispatch` runs steps 2 and 3 in this order. `inputs` is two objects: pvlib's inputs, then oemof-solph's without the fields the chain sets (`generation_profile`, `generation_pointer`). Poll `get_run_status` with the returned run id until `playbook` is no longer `running`. If it succeeded, go to step 4 with the `run_ids` it lists. If it stopped, tell the user its `error` and never report a failed run: at its `step` 2 the yield run succeeded, so report that run alone; at its `step` 1 there is nothing to report.

## 1. Ask for what the runs need
- The site's weather as an EnergyPlus file (`.epw`, 8,760 hourly rows) in the user's `--inputs` folder. `python scripts/synthetic_weather.py <inputs folder>/weather.epw` writes the synthetic CC0-1.0 file of the example; it is not a real place.
- Two CSV files in the user's `--inputs` folder, each with 8,760 hourly rows: `load_profile` (one column `load_kw`) and `tariff` (one column `rate_per_kwh`). The synthetic CC0-1.0 files `load_8760_kw.csv` and `tou_rates_8760.csv` live in `tests/golden/reopt-api/`.
- The solar array: module capacity (`dc_capacity_kw`), `tilt_deg` and `azimuth_deg` (180 faces south).
- The battery: nameplate energy (`battery_energy_kwh`), charge/discharge power limit (`battery_power_kw`), optional export credit (`export_price_per_kwh`), and optional cycle-wear cost (`degradation_cost_per_kwh`).

Read `describe_run_type` for `pvlib` `pv_yield` and for `oemof-solph` `storage_dispatch` before starting either run, and keep every optional input at its default unless the user gives a value.

## 2. Estimate the hourly solar generation with pvlib
Start `pvlib` `pv_yield` and poll `get_run_status` until it finishes.

```json pvlib pv_yield
{
  "weather": "weather.epw",
  "dc_capacity_kw": 600,
  "tilt_deg": 30,
  "azimuth_deg": 180
}
```

If the run fails because the file's hours do not fit the sun, the error names the `sun_time_shift_minutes` that fits. Tell the user before you use it. From `get_run_result`, note the run id, `ac_capacity_kw`, `annual_generation_kwh` and `capacity_factor_ac`.

## 3. Optimize the hourly battery dispatch with oemof-solph
Start `oemof-solph` `storage_dispatch` on the site load, tariff, and the yield run's hourly generation:
- `generation_profile`: `<pvlib run id>/raw_result.json` (the run id already starts with `run_`), with `generation_pointer` `/generation_kw`.
- `load_profile`, `tariff`, `battery_energy_kwh`, `battery_power_kw`, and any optional tariff or battery parameters: the user's.

```json oemof-solph storage_dispatch
{
  "load_profile": "load_8760_kw.csv",
  "tariff": "tou_rates_8760.csv",
  "generation_profile": "run_0123456789abcdef0123456789abcdef/raw_result.json",
  "generation_pointer": "/generation_kw",
  "battery_energy_kwh": 1000,
  "battery_power_kw": 250,
  "export_price_per_kwh": 0.03,
  "degradation_cost_per_kwh": 0.01
}
```

From `get_run_result`, note the run id, `baseline_bill`, `optimized_bill`, `annual_bill_savings`, `annual_degradation_cost`, `net_annual_savings`, `equivalent_full_cycles`, `self_consumption_ratio` and any warnings.

## 4. Report both runs
Call `render_report` with both run ids, a short title and a plain answer: the solar generation in a year, the annual bill with solar alone versus solar plus battery, net savings after degradation cost, equivalent full cycles, and solar self-consumption share. Then tell the user:
- Any warning from `oemof-solph` (such as zero battery cycling or more than 500 equivalent full cycles per year), before summarizing the savings.
- Unless overridden, `oemof-solph` allows grid charging (`allow_grid_charging: true`) and uses 95% charge and discharge efficiencies (90.25% round-trip) with a 10% to 100% state-of-charge window.
- Perfect foresight over the full year: real controllers cannot see future load, weather or prices, so modelled savings are an upper bound.
- Energy charges only: demand charges (peak kW ratchets), fixed customer fees and taxes are not modelled, and hourly `grid_import_kw` in `raw_result.json` is one of potentially many equal-cost dispatches (do not use its peak for demand charges or connection sizing).
- Constant battery capacity and efficiencies: capacity fade, temperature effects, inverter clipping and battery-to-grid exports are not modelled.
- The solar yield is for the one year in the weather file (not a P50 or P90 estimate), for a fixed-tilt open-rack array without shading or trackers.
