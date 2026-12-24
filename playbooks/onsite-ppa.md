# Onsite solar PPA: size with REopt, price with PySAM

Use this when someone asks what onsite solar (and storage) a site should host under a third-party PPA, and at what price the owner earns its target return. Run one step at a time with the gta tools; each run's Evidence links back to the runs it used, so the report shows the path you actually took.

**As a fixed chain:** once you have the inputs, `run_playbook` with `onsite-ppa` runs steps 2 and 3 in this order. `inputs` is two objects: REopt's inputs, then PySAM's without the fields the chain sets (`system_capacity_kw`, `generation_profile`, `generation_pointer`, `generation_per_kw`, `installed_cost`, `ppa_price_per_kwh`, `analysis_period_years`), so usually only `target_irr`. Poll `get_run_status` with the returned run id until `playbook` is no longer `running`. If it succeeded, go to step 4 with the `run_ids` it lists. If it stopped, tell the user its `error` and never report a failed run: at its `step` 2 REopt succeeded, so report the REopt run alone (REopt finding no PV worth building stops the chain there); at its `step` 1 there is nothing to report.

## 1. Ask for what the runs need
- The site's latitude and longitude.
- Two CSV files in the user's inputs folder, 8,760 hourly rows each: the site load in kW (column `load_kw`) and the time-of-use energy rate per kWh (column `rate_per_kwh`).
- The owner's target after-tax IRR, as a fraction. If they have none, say you are assuming 8%.

Read `describe_run_type` for `reopt-api` `onsite_ppa` and for `pysam` `ppa_single_owner` before starting either run, and keep every other input at its default unless the user gives a value.

## 2. Size the system with REopt
Start `reopt-api` `onsite_ppa`. It needs the user's own NLR key in the hub's environment; if the run fails asking for `NLR_DEVELOPER_API_KEY`, tell the user how to set it and stop. A REopt job takes a few minutes, so check `get_run_status` about once a minute.

```json reopt-api onsite_ppa
{
  "latitude": 39.74,
  "longitude": -104.99,
  "load_profile": "load_8760_kw.csv",
  "tou_rates": "tou_rates_8760.csv"
}
```

From `get_run_result`, note the run id, `pv_kw`, `storage_kw`, `storage_kwh`, `annual_payment_to_owner` and `implied_ppa_price_per_kwh`. If `pv_kw` is 0 or the implied price is null, REopt found no PV worth building: tell the user that, report the REopt run alone, and skip step 3.

## 3. Price the offer with PySAM
Start `pysam` `ppa_single_owner` on REopt's generation, by naming REopt's raw result and the hourly series inside it:
- `system_capacity_kw`: REopt's `pv_kw` (the series is per kW of that size).
- `generation_profile`: `<REopt run id>/raw_result.json` (the run id already starts with `run_`), with `generation_pointer` `/outputs/PV/production_factor_series` and `generation_per_kw` true.
- `installed_cost`: REopt's `pv_installed_cost`.
- `ppa_price_per_kwh`: REopt's `implied_ppa_price_per_kwh`, the offer to test.
- `target_irr`: the owner's target; `analysis_period_years`: REopt's `analysis_years`.

```json pysam ppa_single_owner
{
  "system_capacity_kw": 941.2412,
  "generation_profile": "run_0123456789abcdef0123456789abcdef/raw_result.json",
  "generation_pointer": "/outputs/PV/production_factor_series",
  "generation_per_kw": true,
  "installed_cost": 1317737.68,
  "ppa_price_per_kwh": 0.1036,
  "target_irr": 0.08,
  "analysis_period_years": 20
}
```

## 4. Report both runs
Call `render_report` with both run ids, a short title and a plain answer: the system size, the owner's IRR at REopt's implied price, and the price that reaches the target IRR. Then tell the user:
- PySAM prices the PV only. REopt's storage, and its tariff savings, are outside PySAM's cash flows.
- REopt's implied price is its annual payment divided by year-one PV output, not a contract price.
- Both engines use their own default tax, incentive and degradation assumptions, listed in the report.
