"""One year of optimal behind-the-meter battery dispatch with oemof-solph and HiGHS."""

import csv
import json
import math
import re
from pathlib import Path
from typing import Any, cast

import highspy  # pyright: ignore[reportMissingImports]
import oemof.solph as solph  # pyright: ignore[reportMissingImports]
import pandas  # pyright: ignore[reportMissingImports]

# Third-party engines lack complete type stubs; Any keeps strict mode at this boundary.
SOLPH: Any = solph  # pyright: ignore[reportUnknownVariableType]
HIGHS: Any = highspy  # pyright: ignore[reportUnknownVariableType]
PANDAS: Any = pandas  # pyright: ignore[reportUnknownVariableType]

VERSION: str = str(SOLPH.__version__)
HIGHS_VERSION: str = str(HIGHS.Highs().version())

HOURS = 8760
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
INDEX = re.compile(r"0|[1-9][0-9]*")
HIGH_CYCLES_WARNING = 500.0
SOLVER_TOL = 1e-6

ASSUMPTIONS = [
    f"Solved as a linear program with oemof-solph {VERSION} and HiGHS {HIGHS_VERSION}",
    "Perfect foresight over all 8760 hours (upper bound on achievable bill savings)",
    "Cyclic state of charge: hour 8760 ends at initial_soc_fraction so initial energy is not free",
    "Battery serves on-site load only and does not export stored energy to the grid",
    "Constant charge/discharge efficiencies, fixed battery capacity, and no demand charges",
    "When degradation_cost_per_kwh is 0, a 1e-6 * max(max_rate, 1) tie-breaker on battery "
    "discharge (above HiGHS's 1e-7 dual tolerance) prevents simultaneous charge/discharge during "
    "zero-cost curtailment without entering reported bills; the same tie-breaker on zero-rate "
    "grid imports keeps on-site generation ahead of free grid imports",
]


def _read_single_column_csv(path: str, column: str, label: str) -> list[float]:
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    reader = csv.DictReader(text.splitlines(), skipinitialspace=True, strict=True)
    try:
        names, rows = reader.fieldnames or [], list(reader)
    except csv.Error as exc:
        raise ValueError(
            f"{label} cannot be read as CSV ({exc}); look for a quotation mark that is never closed"
        ) from exc
    if names != [column]:
        raise ValueError(f"{label} needs one column named {column}, got {names}")
    if len(rows) != HOURS:
        raise ValueError(f"{label} needs {HOURS} hourly rows, got {len(rows)}")
    values: list[float] = []
    for number, row in enumerate(rows, 1):
        if None in row:
            raise ValueError(f"{label} row {number} has more values than the first line has names")
        raw = row[column]
        try:
            val = float(raw if raw is not None else "")
        except ValueError:
            val = math.nan
        if not math.isfinite(val) or val < 0:
            raise ValueError(
                f"{label} row {number}: {column} must be a finite number >= 0, got {raw!r}"
            )
        values.append(val)
    return values


def _read_pointed_json(path: str, pointer: str) -> list[float]:
    try:
        value: Any = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"generation_profile is not a JSON file: {exc}") from None
    for token in pointer.split("/")[1:]:
        key = token.replace("~1", "/").replace("~0", "~")
        try:
            step: int | str = int(key) if isinstance(value, list) and INDEX.fullmatch(key) else key
            value = cast(Any, value)[step]
        except (KeyError, IndexError, TypeError):
            raise ValueError(f"generation_pointer {pointer} names nothing in the file") from None
    if not isinstance(value, list) or not all(
        isinstance(v, int | float) and not isinstance(v, bool) for v in cast(list[Any], value)
    ):
        raise ValueError(f"generation_pointer {pointer} must name an array of numbers")
    series = [float(v) for v in cast(list[float], value)]
    if len(series) != HOURS:
        raise ValueError(f"generation_profile needs {HOURS} hourly values, got {len(series)}")
    if not all(math.isfinite(v) and v >= 0 for v in series):
        raise ValueError("generation_profile values must be finite and not negative")
    return series


def _read_generation(inputs: dict[str, Any]) -> list[float] | None:
    if "generation_profile" not in inputs:
        return None
    if "generation_pointer" in inputs:
        return _read_pointed_json(inputs["generation_profile"], inputs["generation_pointer"])
    return _read_single_column_csv(
        inputs["generation_profile"], "generation_kw", "generation_profile"
    )


def _clean_nonneg(series: list[float], label: str) -> list[float]:
    cleaned: list[float] = []
    for val in series:
        if val < -SOLVER_TOL:
            raise ValueError(f"solver returned negative {label}: {val}")
        cleaned.append(0.0 if val < 0.0 else val)
    return cleaned


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    load = _read_single_column_csv(inputs["load_profile"], "load_kw", "load_profile")
    rates = _read_single_column_csv(inputs["tariff"], "rate_per_kwh", "tariff")
    generation = _read_generation(inputs)

    energy_kwh = float(inputs["battery_energy_kwh"])
    power_kw = float(inputs["battery_power_kw"])
    eta_c = float(inputs["charge_efficiency"])
    eta_d = float(inputs["discharge_efficiency"])
    min_soc = float(inputs["min_soc_fraction"])
    max_soc = float(inputs["max_soc_fraction"])
    init_soc = float(inputs["initial_soc_fraction"])
    loss_rate = float(inputs["self_discharge_per_hour"])
    export_price = float(inputs["export_price_per_kwh"])
    deg_cost = float(inputs["degradation_cost_per_kwh"])
    allow_grid_charging = bool(inputs["allow_grid_charging"])

    if min_soc >= max_soc:
        raise ValueError("min_soc_fraction must be strictly less than max_soc_fraction")
    if not min_soc <= init_soc <= max_soc:
        raise ValueError(
            "initial_soc_fraction must be between min_soc_fraction and max_soc_fraction"
        )
    if not allow_grid_charging and generation is None:
        raise ValueError(
            "allow_grid_charging is false, but no generation_profile was given; "
            "the battery has no source to charge from"
        )
    min_rate = min(rates)
    if export_price > 0 and export_price >= min_rate:
        raise ValueError(
            f"export_price_per_kwh ({export_price:g}) must be strictly less than the lowest "
            f"hourly import rate ({min_rate:g}) for behind-the-meter net billing"
        )

    tie_breaker = 1e-6 * max(max(rates), 1.0)
    import_obj = [r if r > 0 else tie_breaker for r in rates]

    timeindex = PANDAS.date_range("2026-01-01", periods=HOURS, freq="h")
    es = SOLPH.EnergySystem(timeindex=timeindex, infer_last_interval=True)
    b_site = SOLPH.Bus(label="site")
    es.add(
        b_site,
        SOLPH.components.Source(
            label="grid_import", outputs={b_site: SOLPH.Flow(variable_costs=import_obj)}
        ),
        SOLPH.components.Sink(
            label="load", inputs={b_site: SOLPH.Flow(fix=load, nominal_capacity=1.0)}
        ),
    )

    in_bus = b_site
    if generation is not None:
        b_gen = SOLPH.Bus(label="gen_bus")
        es.add(
            b_gen,
            SOLPH.components.Source(
                label="generation",
                outputs={b_gen: SOLPH.Flow(fix=generation, nominal_capacity=1.0)},
            ),
            SOLPH.components.Sink(
                label="curtailment", inputs={b_gen: SOLPH.Flow(variable_costs=0.0)}
            ),
            SOLPH.components.Converter(
                label="gen_to_site",
                inputs={b_gen: SOLPH.Flow()},
                outputs={b_site: SOLPH.Flow()},
                conversion_factors={b_site: 1.0},
            ),
        )
        if export_price > 0:
            es.add(
                SOLPH.components.Sink(
                    label="grid_export",
                    inputs={b_gen: SOLPH.Flow(variable_costs=-export_price)},
                )
            )
        if not allow_grid_charging:
            in_bus = b_gen

    deg_obj = deg_cost if deg_cost > 0 else tie_breaker
    es.add(
        SOLPH.components.GenericStorage(
            label="battery",
            nominal_capacity=energy_kwh,
            inputs={in_bus: SOLPH.Flow(nominal_capacity=power_kw)},
            outputs={b_site: SOLPH.Flow(nominal_capacity=power_kw, variable_costs=deg_obj)},
            inflow_conversion_factor=eta_c,
            outflow_conversion_factor=eta_d,
            min_storage_level=min_soc,
            max_storage_level=max_soc,
            initial_storage_level=init_soc,
            balanced=True,
            loss_rate=loss_rate,
        )
    )

    model = SOLPH.Model(es)
    try:
        results = model.solve(solver="highs", solve_kwargs={"tee": False})
    except Exception as exc:
        raise ValueError(
            f"HiGHS could not find a feasible optimal dispatch ({exc}); check that "
            "battery_power_kw and the charging source (allow_grid_charging or "
            "generation_profile) can hold min_soc_fraction and return to "
            "initial_soc_fraction against self_discharge_per_hour"
        ) from None

    flow = results["flow"]
    in_label = "site" if allow_grid_charging or generation is None else "gen_bus"
    grid_import = _clean_nonneg([float(v) for v in flow[("grid_import", "site")]], "grid_import")
    charge = _clean_nonneg([float(v) for v in flow[(in_label, "battery")]], "battery_charge")
    discharge = _clean_nonneg([float(v) for v in flow[("battery", "site")]], "battery_discharge")
    # storage_content has HOURS + 1 points (initial at index 0, end-of-hour at 1..HOURS).
    soc_series = [float(v) for v in results["storage_content"]["battery"]]
    soc = _clean_nonneg(soc_series[1:], "battery_soc")

    if generation is not None:
        curtailed = _clean_nonneg([float(v) for v in flow[("gen_bus", "curtailment")]], "curtailed")
        grid_export = (
            _clean_nonneg([float(v) for v in flow[("gen_bus", "grid_export")]], "grid_export")
            if export_price > 0
            else [0.0] * HOURS
        )
        gen_vals = generation
    else:
        curtailed = [0.0] * HOURS
        grid_export = [0.0] * HOURS
        gen_vals = [0.0] * HOURS

    base_import = [max(ld - g, 0.0) for ld, g in zip(load, gen_vals, strict=True)]
    base_export = [
        max(g - ld, 0.0) if export_price > 0 else 0.0 for ld, g in zip(load, gen_vals, strict=True)
    ]
    base_cost = [
        bi * r - be * export_price
        for bi, be, r in zip(base_import, base_export, rates, strict=True)
    ]
    opt_cost = [
        imp * r - exp * export_price
        for imp, exp, r in zip(grid_import, grid_export, rates, strict=True)
    ]
    hourly_savings = [b - o for b, o in zip(base_cost, opt_cost, strict=True)]

    ends = [24 * sum(DAYS[: month + 1]) for month in range(12)]
    monthly_savings = [
        round(sum(hourly_savings[end - 24 * days : end]), 2)
        for end, days in zip(ends, DAYS, strict=True)
    ]

    annual_load = sum(load)
    annual_gen = sum(gen_vals)
    baseline_bill = sum(base_cost)
    optimized_bill = sum(opt_cost)
    bill_savings = baseline_bill - optimized_bill
    discharge_kwh = sum(discharge)
    charge_kwh = sum(charge)
    export_kwh = sum(grid_export)
    curtailed_kwh = sum(curtailed)
    deg_total = discharge_kwh * deg_cost
    net_savings = bill_savings - deg_total
    cycles = discharge_kwh / energy_kwh

    self_consumption: float | None = None
    if annual_gen > 0:
        raw_ratio = (annual_gen - export_kwh - curtailed_kwh) / annual_gen
        self_consumption = round(min(1.0, max(0.0, raw_ratio)), 4)

    warnings: list[str] = []
    if discharge_kwh < 1e-3:
        warnings.append(
            "The battery did not cycle over the year; the tariff spread or surplus generation "
            "did not cover its efficiency losses and degradation cost"
        )
    if cycles > HIGH_CYCLES_WARNING:
        warnings.append(
            f"The dispatch uses {cycles:.0f} equivalent full cycles in one year; "
            "the model assumes constant battery capacity and no cycle-life limit"
        )
    max_simul = max(min(c, d) for c, d in zip(charge, discharge, strict=True))
    if max_simul > 1e-4:
        warnings.append(
            f"Simultaneous charge and discharge reached {max_simul:.3f} kW in at least one hour"
        )

    result = {
        "annual_load_kwh": round(annual_load, 1),
        "annual_generation_kwh": round(annual_gen, 1),
        "baseline_bill": round(baseline_bill, 2),
        "optimized_bill": round(optimized_bill, 2),
        "annual_bill_savings": round(bill_savings, 2),
        "annual_degradation_cost": round(deg_total, 2),
        "net_annual_savings": round(net_savings, 2),
        "monthly_bill_savings": monthly_savings,
        "grid_import_kwh": round(sum(grid_import), 1),
        "grid_export_kwh": round(export_kwh, 1),
        "curtailed_kwh": round(curtailed_kwh, 1),
        "battery_charge_kwh": round(charge_kwh, 1),
        "battery_discharge_kwh": round(discharge_kwh, 1),
        "equivalent_full_cycles": round(cycles, 2),
        "self_consumption_ratio": self_consumption,
        "solver": f"HiGHS {HIGHS_VERSION}",
    }
    raw = {
        "grid_import_kw": [round(v, 6) for v in grid_import],
        "grid_export_kw": [round(v, 6) for v in grid_export],
        "battery_charge_kw": [round(v, 6) for v in charge],
        "battery_discharge_kw": [round(v, 6) for v in discharge],
        "battery_soc_kwh": [round(v, 6) for v in soc],
        "curtailed_kw": [round(v, 6) for v in curtailed],
    }
    return result, raw, warnings
