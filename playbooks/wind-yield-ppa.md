# Wind yield to PPA price: hourly generation with windpowerlib, price with PySAM

Use this when someone has a year of measured wind and a turbine in mind, and asks how much the turbines would generate and what PPA price earns their owner a target return. Run one step at a time with the gta tools; the pricing run's Evidence links back to the yield run it used.

**As a fixed chain:** `run_playbook` with `wind-yield-ppa` runs steps 2 and 3 in this order. `inputs` is two objects: windpowerlib's inputs, then PySAM's without the fields the chain sets (`system_capacity_kw`, `generation_profile`, `generation_pointer`, `inverter_replacement_cost_per_kw`). Always include `om_cost_per_kw_year` and `degradation_per_year` as step 3 describes, because their defaults are for solar. Poll `get_run_status` with the returned run id until `playbook` is no longer `running`. If it succeeded, go to step 4 with the `run_ids` it lists. If it stopped, tell the user its `error` and never report a failed run: at its `step` 2 the yield run succeeded, so report that run alone; at its `step` 1 there is nothing to report.

## 1. Ask for what the runs need
- A CSV file in the user's `--inputs` folder with the columns `wind_speed_m_s`, `temperature_c` and `pressure_pa` and 8,760 hourly rows, and the heights above ground of the wind and of the air measurements. The synthetic CC0-1.0 file of the example, `wind_8760.csv`, lives in `tests/golden/windpowerlib/`.
- The turbine: hub height and power curve from its datasheet, how many there are, and the losses in percent (wakes, downtime, electrical). Never fill in a power curve from memory.
- The total installed cost in USD, the yearly operating cost per kW, the PPA price to test per kWh, and the owner's target after-tax IRR as a fraction. If they have no target, say you are assuming 8%.

Read `describe_run_type` for `windpowerlib` `wind_yield` and for `pysam` `ppa_single_owner` before starting either run, and keep every other input at its default unless the user gives a value.

## 2. Estimate the hourly generation with windpowerlib
Start `windpowerlib` `wind_yield` and poll `get_run_status` until it finishes. The turbine below is made up.

```json windpowerlib wind_yield
{
  "weather": "wind_8760.csv",
  "wind_measurement_height_m": 80,
  "air_measurement_height_m": 80,
  "hub_height_m": 100,
  "power_curve_wind_speeds_m_s": [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 25],
  "power_curve_kw": [25, 100, 250, 450, 720, 1080, 1500, 1850, 1980, 2000, 2000, 2000],
  "turbines": 5,
  "losses_pct": 15
}
```

From `get_run_result`, note the run id, `capacity_kw`, `annual_generation_kwh`, `capacity_factor` and any warnings. A warning about a power curve that ends too low or a hub far above the measurement means the yield may be wrong: tell the user before you price it.

## 3. Price the offer with PySAM
Start `pysam` `ppa_single_owner` on the hours of the yield run:
- `system_capacity_kw`: windpowerlib's `capacity_kw`.
- `generation_profile`: `<windpowerlib run id>/raw_result.json` (the run id already starts with `run_`), with `generation_pointer` `/generation_kw`.
- `inverter_replacement_cost_per_kw`: 0. The default pays for a solar plant's new inverters.
- `om_cost_per_kw_year` and `degradation_per_year`: the user's. The defaults (20 USD and 0.5%) are for solar. If the user has none, use 40 USD, SAM's own default for wind, and 0, and say so.
- `installed_cost`, `ppa_price_per_kwh` and `target_irr`: the user's.

```json pysam ppa_single_owner
{
  "system_capacity_kw": 10000,
  "generation_profile": "run_0123456789abcdef0123456789abcdef/raw_result.json",
  "generation_pointer": "/generation_kw",
  "inverter_replacement_cost_per_kw": 0,
  "installed_cost": 16000000,
  "om_cost_per_kw_year": 40,
  "degradation_per_year": 0,
  "ppa_price_per_kwh": 0.06,
  "target_irr": 0.08
}
```

## 4. Report both runs
Call `render_report` with both run ids, a short title and a plain answer: the generation in a year, the owner's IRR at the offered price, and the price that reaches the target IRR. Then tell the user:
- Any warning of the yield run, before the price: the yield, and so the price, may be wrong.
- The yield is for the one measured year. Wind changes from year to year, and this is not a P50 or P90 estimate.
- Wakes between turbines are only as good as the losses the user gave.
- PySAM's tax, debt and incentive inputs are SAM's generic defaults for a solar project, listed in the report; the project's own will move the price. SAM's wind defaults ask for more cash cover on the debt (1.4 instead of 1.3).
