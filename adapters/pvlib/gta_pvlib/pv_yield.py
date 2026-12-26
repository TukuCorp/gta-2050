"""One year of PV generation from an hourly weather file, with pvlib's own PVWatts chain."""

import csv
import math
from datetime import timedelta, timezone
from pathlib import Path
from typing import Any

import pandas  # pyright: ignore[reportMissingImports]
import pvlib

# Neither has complete type information here; Any keeps strict mode to this one boundary.
PANDAS: Any = pandas  # pyright: ignore[reportUnknownVariableType]
ENGINE: Any = pvlib
VERSION: str = ENGINE.__version__

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
HOURS = 8760
# EPW column, pvlib's name, what an error calls it, and the range a real value stays in. EPW's
# codes for a missing value (9999, 99.9, 999) all fall outside.
COLUMNS = [
    (13, "ghi", "global horizontal irradiance", 0, 1500),
    (14, "dni", "direct normal irradiance", 0, 1500),
    (15, "dhi", "diffuse horizontal irradiance", 0, 1500),
    (6, "temp_air", "air temperature", -70, 70),
    (21, "wind_speed", "wind speed", 0, 60),
]
# Global sunlight is direct sunlight times cos(zenith) plus diffuse. Over a year, 20 public files
# miss that by 0.93 % at most at the sun time that fits them best, and by 1.71 % or more when
# they are 20 minutes away from it (ADR 0036).
MAX_IMBALANCE = 0.015
SHIFTS = range(-90, 91, 10)

ASSUMPTIONS = [
    "Sunlight values are averages over the hour that ends at the row's hour, as EPW defines them; "
    "the sun is placed at the middle of that hour plus sun_time_shift_minutes",
    "PVWatts DC, inverter and loss equations; Perez sky; SAPM cell temperature "
    "for an open rack; glass reflection from the physical model; ground reflectance 0.25",
    "One plane of modules with a clear view of the sky: no row-to-row or horizon shading",
    "Snow and soiling only as far as system_losses_pct covers them; no degradation",
]


def _number(row: list[str], column: int) -> float:
    try:
        return float(row[column])
    except (IndexError, ValueError):
        return math.nan


def read_epw(path: str) -> tuple[list[float], Any]:
    """The site (latitude, longitude, UTC offset, elevation) and the hourly weather."""
    # Some publishers write place names in an old encoding; no value used here is affected.
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    # One line at a time, so a stray quotation mark cannot swallow the rest of the file.
    lines = [[v for row in csv.reader([line]) for v in row] for line in text.splitlines()]
    first = lines[0] if lines else []
    site = [_number(first, column) for column in range(6, 10)]
    if not first or first[0].strip() != "LOCATION" or not all(map(math.isfinite, site)):
        raise ValueError(
            "weather is not an EPW file: its first line must start with LOCATION and give the "
            "latitude, longitude, time zone and elevation"
        )
    if abs(site[0]) > 90 or abs(site[1]) > 180 or abs(site[2]) > 14:
        raise ValueError("weather has a latitude, longitude or time zone that cannot exist")
    if not -500 <= site[3] <= 9000:
        raise ValueError(f"weather has an elevation that cannot exist: {site[3]:g} m")
    rows = [row for row in lines[8:] if row]
    if len(rows) != HOURS:
        raise ValueError(f"weather needs {HOURS} hourly rows, got {len(rows)}")
    expected = (
        (m, d, h)
        for m, days in enumerate(DAYS, 1)
        for d in range(1, days + 1)
        for h in range(1, 25)
    )
    for number, (row, (month, day, hour)) in enumerate(zip(rows, expected, strict=True), 1):
        if [_number(row, column) for column in (1, 2, 3)] != [month, day, hour]:
            raise ValueError(f"weather row {number} is not {month}/{day} hour {hour}")
        for column, _, label, low, high in COLUMNS:
            if not low <= _number(row, column) <= high:
                raise ValueError(
                    f"weather {month}/{day} hour {hour}: {label} is missing or outside "
                    f"{low} to {high}"
                )
    zone = timezone(timedelta(hours=site[2]))
    index = PANDAS.date_range("2001-01-01 00:30", periods=HOURS, freq="h", tz=zone)
    values = {name: [_number(row, column) for row in rows] for column, name, *_ in COLUMNS}
    return site, PANDAS.DataFrame(values, index=index)


def imbalance(place: Any, weather: Any, minutes: float) -> float:
    """How far the sunlight is from fitting the sun `minutes` later, as a share of the total."""
    sun = place.get_solarposition(weather.index + PANDAS.Timedelta(minutes=minutes))
    height = ENGINE.tools.cosd(sun.apparent_zenith.to_numpy()).clip(0)
    gap = (weather.dni * height + weather.dhi - weather.ghi).abs().sum()
    total = weather.ghi.sum()
    return float(gap / total) if total else math.inf


def check_sun_time(place: Any, weather: Any, shift: float) -> None:
    if imbalance(place, weather, shift) <= MAX_IMBALANCE:
        return
    off, best = min((imbalance(place, weather, minutes), minutes) for minutes in SHIFTS)
    if off > MAX_IMBALANCE:
        raise ValueError(
            "the sunlight in weather does not fit the sun at its latitude, longitude and time "
            "zone; check the first line of the file"
        )
    raise ValueError(
        "the hours in weather do not fit the sun, which would skew the yield; some publishers' "
        f"files are 30 to 40 minutes off. Set sun_time_shift_minutes to {best}"
    )


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    site, weather = read_epw(inputs["weather"])
    latitude, longitude, utc_offset, elevation = site
    place = ENGINE.location.Location(latitude, longitude, altitude=elevation)
    check_sun_time(place, weather, inputs["sun_time_shift_minutes"])
    weather.index += PANDAS.Timedelta(minutes=inputs["sun_time_shift_minutes"])

    dc_kw, efficiency = inputs["dc_capacity_kw"], inputs["inverter_efficiency_pct"] / 100
    ac_kw = dc_kw / inputs["dc_ac_ratio"]
    plane = ENGINE.pvsystem.Array(
        ENGINE.pvsystem.FixedMount(inputs["tilt_deg"], inputs["azimuth_deg"]),
        module_parameters={
            "pdc0": dc_kw * 1000,
            "gamma_pdc": inputs["temperature_coefficient_pct_per_c"] / 100,
        },
        temperature_model_parameters=ENGINE.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][
            "open_rack_glass_polymer"
        ],
    )
    # pvlib multiplies ten separate losses; the user gives their total, so nine are zero.
    losses = dict.fromkeys(
        ("shading", "snow", "mismatch", "wiring", "connections", "lid", "nameplate_rating", "age"),
        0,
    )
    system = ENGINE.pvsystem.PVSystem(
        [plane],
        inverter_parameters={"pdc0": ac_kw * 1000 / efficiency, "eta_inv_nom": efficiency},
        losses_parameters=losses | {"availability": 0, "soiling": inputs["system_losses_pct"]},
    )
    chain = ENGINE.modelchain.ModelChain.with_pvwatts(system, place)
    chain.run_model(weather)
    generation = chain.results.ac / 1000
    if generation.isna().any():
        raise ValueError("the engine returned no value for an hour")
    annual = float(generation.sum())
    ends = [24 * sum(DAYS[: month + 1]) for month in range(12)]
    months = [generation.iloc[end - 24 * days : end] for end, days in zip(ends, DAYS, strict=True)]
    result = {
        "latitude": latitude,
        "longitude": longitude,
        "utc_offset_hours": utc_offset,
        "ac_capacity_kw": round(ac_kw, 3),
        "annual_generation_kwh": round(annual, 1),
        "monthly_generation_kwh": [round(float(month.sum()), 1) for month in months],
        "specific_yield_kwh_per_kw_dc": round(annual / dc_kw, 1),
        "capacity_factor_ac": round(annual / (ac_kw * HOURS), 4),
        "peak_kw": round(float(generation.max()), 3),
        "plane_of_array_kwh_per_m2": round(
            float(chain.results.total_irrad.poa_global.sum()) / 1000, 1
        ),
    }
    return result, {"generation_kw": [round(float(kw), 6) for kw in generation]}
