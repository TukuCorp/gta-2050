# Grid hosting capacity: how much PV and storage each feeder node can take

Use this when someone asks how much rooftop PV or battery storage a distribution feeder can connect, node by node, before voltage or line limits are hit. Run one step at a time with the gta tools; the Evidence records the feeder, the limits and the engine, so the report shows what was actually tested.

**As a fixed chain:** `run_playbook` with `grid-hosting-capacity` and `inputs` holding one object, the inputs of step 2, starts the same run.

## 1. Ask for what the run needs
- The feeder. Only feeders bundled with the adapter can be used; today that is `synthetic_25bus`, a gta-generated 12.47 kV radial feeder that is not a real network. If the user wants their own utility feeder, explain that it is not supported yet and stop.
- Optional: the step size (`step_kw`, default 50), the largest size to try (`max_kw`, default 5,000), the load levels (`pv_load_level`, default 0.3 of peak; `peak_load_level`, default 1.0), the voltage band (`voltage_min_pu` 0.95, `voltage_max_pu` 1.05) and the line limit (`thermal_limit_pct`, default 100).

Read `describe_run_type` for `opendss-hca` `node_hosting_capacity` first, and keep every input at its default unless the user gives a value.

## 2. Run the hosting-capacity scan
Start `opendss-hca` `node_hosting_capacity` and poll `get_run_status` until the run finishes (the timeout is 1,200 seconds).

```json opendss-hca node_hosting_capacity
{
  "feeder": "synthetic_25bus"
}
```

If the run fails because the feeder already breaks a limit before anything is added, tell the user which load level (`pv_load_level` or `peak_load_level`) and which limit, then stop: overvoltage needs a higher load level, undervoltage or a thermal limit a lower one. If it fails on the step count (`max_kw / step_kw` must give 1 to 1,000 steps), suggest a `step_kw` and `max_kw` that fit. Otherwise, from `get_run_result`, note the run id, `nodes_tested`, `pv_hosting_capacity_kw` and `storage_hosting_capacity_kw` (`min`, `median` and `max`), and both binding-limit counts. The per-node values are in the run's `raw_result.json`.

## 3. Report the run
Call `render_report` with the run id, a short title and a plain answer: the range of PV and storage each node can take, the median, and which limit binds most often for each. Then tell the user:
- Each node is tested alone; the feeder cannot take the sum of the per-node results at once.
- These are snapshot power flows at two load levels; time-series effects and protection are not checked, and PV and storage are modelled at unity power factor.
- `max_kw_reached` means the search stopped at `max_kw`, so the real limit at that node is higher.
- The synthetic feeder is balanced three-phase and invented by gta; a real feeder model must come from the utility and be validated by it.
