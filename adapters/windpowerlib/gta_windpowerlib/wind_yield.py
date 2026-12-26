"""One year of wind generation from hourly wind data and a power curve, with windpowerlib."""

import csv
import math
from itertools import pairwise
from pathlib import Path
from typing import Any

import pandas  # pyright: ignore[reportMissingImports]
import windpowerlib

# Neither has complete type information here; Any keeps strict mode to this one boundary.
PANDAS: Any = pandas  # pyright: ignore[reportUnknownVariableType]
ENGINE: Any = windpowerlib
VERSION: str = ENGINE.__version__

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
HOURS = 8760
# Column and the range a real value stays in. A pressure in hPa or a temperature in kelvin falls
# outside.
COLUMNS = [
    ("wind_speed_m_s", 0, 75),
    ("temperature_c", -70, 70),
    ("pressure_pa", 40_000, 110_000),
]
# SAM's wind model refuses a hub further than this from the wind measurement (ADR 0037).
MAX_HEIGHT_GAP = 35
# Turbines usually cut out at 20 m/s or more; a curve that ends lower is probably cut short.
LOWEST_CUT_OUT = 20

ASSUMPTIONS = [
    "Wind speed at the hub follows the power law with one shear exponent for every hour",
    "Air density at the hub from the measured pressure, falling 1/8 hPa per metre, and "
    "the measured temperature, falling 6.5 C per km",
    "The power curve holds for air of 1.225 kg/m3; its wind speeds are adjusted to each hour's air "
    "density (Svenningsen, 2010). Outside the curve the turbine stands still",
    "Every turbine sees the same wind; wakes, downtime and electrical losses only as far as "
    "losses_pct covers them",
]


def _number(value: str | None) -> float:
    try:
        return float(value or "")
    except ValueError:
        return math.nan


def read_weather(path: str) -> dict[str, list[float]]:
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    # Without strict, csv takes a quotation mark that is never closed as one long value.
    reader = csv.DictReader(text.splitlines(), skipinitialspace=True, strict=True)
    try:
        names, rows = reader.fieldnames or [], list(reader)
    except csv.Error as exc:
        raise ValueError(
            f"weather cannot be read as CSV ({exc}); look for a quotation mark that is never closed"
        ) from exc
    if missing := [name for name, *_ in COLUMNS if name not in names]:
        raise ValueError(
            f"weather has no column {', '.join(missing)}; its first line must name the columns "
            f"{', '.join(name for name, *_ in COLUMNS)}, separated by commas"
        )
    if len(rows) != HOURS:
        raise ValueError(f"weather needs {HOURS} hourly rows, got {len(rows)}")
    for number, row in enumerate(rows, 1):
        if None in row:  # where csv puts them; a decimal comma does this
            raise ValueError(f"weather row {number} has more values than the first line has names")
    values = {name: [_number(row[name]) for row in rows] for name, *_ in COLUMNS}
    for name, low, high in COLUMNS:
        for number, value in enumerate(values[name], 1):
            if not low <= value <= high:
                raise ValueError(
                    f"weather row {number}: {name} is missing or outside {low} to {high}"
                )
    return values


def read_curve(speeds: list[float], power: list[float]) -> Any:
    if len(speeds) != len(power):
        raise ValueError("power_curve_wind_speeds_m_s and power_curve_kw need the same length")
    if any(low >= high for low, high in pairwise(speeds)):
        raise ValueError("power_curve_wind_speeds_m_s must rise from each value to the next")
    if not max(power) > 0:
        raise ValueError("power_curve_kw has no value above 0")
    return PANDAS.DataFrame({"wind_speed": speeds, "value": [kw * 1000 for kw in power]})


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    values = read_weather(inputs["weather"])
    speeds, power = inputs["power_curve_wind_speeds_m_s"], inputs["power_curve_kw"]
    curve = read_curve(speeds, power)
    measured, air = inputs["wind_measurement_height_m"], inputs["air_measurement_height_m"]
    hub = inputs["hub_height_m"]

    index = PANDAS.date_range("2001-01-01", periods=HOURS, freq="h")
    weather = PANDAS.DataFrame(
        {
            ("wind_speed", measured): values["wind_speed_m_s"],
            ("temperature", air): [celsius + 273.15 for celsius in values["temperature_c"]],
            ("pressure", air): values["pressure_pa"],
            # The engine wants this column, but the power law below does not use it.
            ("roughness_length", 0): 0.1,
        },
        index=index,
    )
    turbine = ENGINE.WindTurbine(hub, nominal_power=max(power) * 1000, power_curve=curve)
    chain = ENGINE.ModelChain(
        turbine,
        wind_speed_model="hellman",
        hellman_exp=inputs["shear_exponent"],
        density_correction=True,
    )
    chain.run_model(weather)
    turbines = inputs["turbines"]
    generation = chain.power_output / 1000 * turbines * (1 - inputs["losses_pct"] / 100)

    annual, capacity = float(generation.sum()), max(power) * turbines
    ends = [24 * sum(DAYS[: month + 1]) for month in range(12)]
    months = [generation.iloc[end - 24 * days : end] for end, days in zip(ends, DAYS, strict=True)]
    at_hub = chain.wind_speed_hub(weather)
    result = {
        "capacity_kw": round(capacity, 3),
        "annual_generation_kwh": round(annual, 1),
        "monthly_generation_kwh": [round(float(month.sum()), 1) for month in months],
        "capacity_factor": round(annual / (capacity * HOURS), 4),
        "peak_kw": round(float(generation.max()), 3),
        "mean_hub_wind_speed_m_s": round(float(at_hub.mean()), 3),
        "mean_hub_air_density_kg_m3": round(float(chain.density_hub(weather).mean()), 4),
    }
    warnings: list[str] = []
    if abs(hub - measured) > MAX_HEIGHT_GAP:
        warnings.append(
            f"the hub is {abs(hub - measured):g} m from the wind measurement; beyond "
            f"{MAX_HEIGHT_GAP} m the shear exponent decides much of the yield, and SAM's wind "
            "model refuses such a run. Use wind data closer to the hub if you can"
        )
    # Dense air moves the end of the curve down, by less than a fifth in any real weather.
    stopped = int(((generation == 0) & (at_hub > 0.8 * speeds[-1])).sum())
    if power[-1] > 0 and speeds[-1] < LOWEST_CUT_OUT and stopped:
        warnings.append(
            f"{stopped} hours of strong wind count as a standstill: the power curve ends at "
            f"{speeds[-1]:g} m/s. If the turbine runs on above that, extend the curve to its "
            "cut-out speed"
        )
    return result, {"generation_kw": [round(float(kw), 6) for kw in generation]}, warnings
