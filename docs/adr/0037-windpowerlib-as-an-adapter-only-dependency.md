# 0037. windpowerlib as an adapter-only dependency

Date: 2026-12-26

## Status

Accepted

## Context

M9 wraps the tools at the top of the catalog (#9). After `pvlib` (ADR 0036), gta can estimate the hourly generation of a PV system but not of a wind turbine, and `pysam` needs those hours to price a wind PPA. `windpowerlib` (MIT) does that and scores 9 of 12.

The tools that score 10 are passed over for the reasons in ADR 0036. The others that score 9:

| Tool | Why not now |
|---|---|
| EnergyPlus | A building simulator that needs a full building model as input; far more than a small adapter |
| Temoa | Needs Python 3.12; gta supports 3.11 |
| pymrio | Input-output footprints; greenhouse-gas accounting comes in a later version |

windpowerlib's weak point is upkeep: its last commit is from February 2024, and the catalog counts no authors in the last 12 months. We accept that because the part we use is small, its results are checked against another engine, and the pinned version runs on current pandas and numpy. If a later pandas breaks it, the adapter can stay on its lock.

`pysam` already contains SAM's wind model, so a second run type there could have given a yield too. As with `pvlib`, a separate engine lets each check the other.

## Decision

- The adapter pins `windpowerlib==0.2.2` and `pandas==3.1.2` in `adapters/windpowerlib/requirements.in` and its hash-pinned `requirements.lock`, compiled as ADR 0011 describes. pandas is pinned because the adapter calls it directly. The hub, dev and test environments install neither.
- The one run type, `wind_yield`, covers identical turbines: wind speed at the hub by the power law, air density at the hub from the measured temperature and pressure, and the power curve adjusted to that density.
- The user supplies the weather as a CSV file and the power curve as numbers. The engine comes with a table of real turbines; the adapter does not offer it, because the licence of that data is not stated in the package. The adapter makes no network calls.
- The adapter refuses a file without 8760 rows, a missing value, and a value outside a wide physical range. That range also catches pressure in hPa and temperature in kelvin.
- The adapter warns when the power curve ends below 20 m/s at full power and the wind goes above that, because a curve copied only up to rated speed would lose every windier hour.
- The adapter warns when the hub is more than 35 m from the height of the wind measurement. SAM's wind model refuses such a run. A warning is enough here, because much public wind data is measured at 10 m and the user may have no other.
- The expected numbers come from SAM's wind model, an independent engine, which the test runs on the same inputs. At sea level the year differs by 0.12 % and the hours by 0.27 % on average. In the thin air of about 1,500 m the year differs by 1.9 %, because the engines correct for density in different ways: SAM lowers the power, windpowerlib moves the curve's wind speeds. Without a density correction, windpowerlib is about 10 % above SAM there.

## Consequences

- The first `gta doctor` grows by one more environment of about 150 MB.
- The test wind and the test turbine are made up, so the repository holds no measured wind data and no manufacturer's curve.
- Wakes are part of the losses the user gives. Wind farms with a layout, several turbine types and P50/P90 estimates wait until someone needs them; the adapter's limitations say so.
- The `wind-yield-ppa` playbook runs the adapter and then `pysam`, so the catalog lists it as certified.
- An engine bump is its own PR: recompile the lock and rerun the comparison with SAM.
