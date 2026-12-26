# Solar yield to PPA price: hourly generation with pvlib, price with PySAM

Use this when someone already knows the size of a solar plant and asks how much it would generate and what PPA price earns its owner a target return. To have the size worked out from a site's load and tariff, use `onsite-ppa` instead. Run one step at a time with the gta tools; the pricing run's Evidence links back to the yield run it used.

**As a fixed chain:** `run_playbook` with `solar-yield-ppa` runs steps 2 and 3 in this order. `inputs` is two objects: pvlib's inputs, then PySAM's without the fields the chain sets (`system_capacity_kw`, `generation_profile`, `generation_pointer`). Poll `get_run_status` with the returned run id until `playbook` is no longer `running`. If it succeeded, go to step 4 with the `run_ids` it lists. If it stopped, tell the user its `error` and never report a failed run: at its `step` 2 the yield run succeeded, so report that run alone; at its `step` 1 there is nothing to report.

## 1. Ask for what the runs need
- The site's weather as an EnergyPlus file (`.epw`, 8,760 hourly rows) in the user's `--inputs` folder. `python scripts/synthetic_weather.py <inputs folder>/weather.epw` makes the synthetic CC0-1.0 file of the example; it is not a real place.
- The plant: module capacity (`dc_capacity_kw`), `tilt_deg` and `azimuth_deg` (180 faces south).
- The total installed cost in USD, the PPA price to test per kWh, and the owner's target after-tax IRR as a fraction. If they have no target, say you are assuming 8%.

Read `describe_run_type` for `pvlib` `pv_yield` and for `pysam` `ppa_single_owner` before starting either run, and keep every other input at its default unless the user gives a value.

## 2. Estimate the hourly generation with pvlib
Start `pvlib` `pv_yield` and poll `get_run_status` until it finishes.

```json pvlib pv_yield
{
  "weather": "weather.epw",
  "dc_capacity_kw": 1200,
  "tilt_deg": 30,
  "azimuth_deg": 180
}
```

If the run fails because the file's hours do not fit the sun, the error names the `sun_time_shift_minutes` that fits. Tell the user before you use it. From `get_run_result`, note the run id, `ac_capacity_kw`, `annual_generation_kwh` and `capacity_factor_ac`.

## 3. Price the offer with PySAM
Start `pysam` `ppa_single_owner` on the hours of the yield run:
- `system_capacity_kw`: pvlib's `ac_capacity_kw`. PySAM's costs per kW are per kW of this capacity.
- `generation_profile`: `<pvlib run id>/raw_result.json` (the run id already starts with `run_`), with `generation_pointer` `/generation_kw`.
- `installed_cost`, `ppa_price_per_kwh` and `target_irr`: the user's.

```json pysam ppa_single_owner
{
  "system_capacity_kw": 1000,
  "generation_profile": "run_0123456789abcdef0123456789abcdef/raw_result.json",
  "generation_pointer": "/generation_kw",
  "installed_cost": 1400000,
  "ppa_price_per_kwh": 0.10,
  "target_irr": 0.08
}
```

## 4. Report both runs
Call `render_report` with both run ids, a short title and a plain answer: the generation in a year, the owner's IRR at the offered price, and the price that reaches the target IRR. Then tell the user:
- The yield is for the one year in the weather file. It is not a P50 or P90 estimate, and lenders ask for those.
- The array has a fixed tilt on an open rack. Shading, trackers and curtailment are not modelled.
- PySAM's tax, debt and incentive inputs are SAM's generic defaults, listed in the report; the project's own will move the price.
- PySAM lowers the generation by 0.5% a year and charges 20 USD per kW a year for operations, unless the user gave other values.
