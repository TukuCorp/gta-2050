"""The windpowerlib yield adapter on the real engine, in an environment built from its own lock."""

import json
import math
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import accumulate, pairwise
from pathlib import Path
from typing import Any

import pytest

from hub.envs import adapter_python
from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "windpowerlib"
SCHEMAS = ADAPTER / "schemas"
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
# A made-up 2 MW turbine. The zeros just outside its range make SAM stand still there too.
TURBINE = {
    "hub_height_m": 100,
    "power_curve_wind_speeds_m_s": [2.99, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 25, 25.01],
    "power_curve_kw": [0, 25, 100, 250, 450, 720, 1080, 1500, 1850, 1980, 2000, 2000, 2000, 0],
}
SITE = TURBINE | {"wind_measurement_height_m": 80, "air_measurement_height_m": 80, "losses_pct": 0}


def near(value: Any, **tolerance: Any) -> Any:
    return pytest.approx(value, **tolerance)  # pyright: ignore[reportUnknownMemberType]


def make_weather(pressure: float = 101325) -> str:
    """A year of made-up wind: Rayleigh speeds that drift from hour to hour, and mild seasons."""
    rng = random.Random(2030)
    lines, drift = ["wind_speed_m_s,temperature_c,pressure_pa"], 0.0
    for hour in range(8760):
        drift = 0.9 * drift + math.sqrt(1 - 0.9**2) * rng.gauss(0, 1)
        speed = 7.5 * math.sqrt(-math.log(0.5 * math.erfc(drift / math.sqrt(2))))
        air = 15 - 10 * math.cos(2 * math.pi * hour / 8760)
        lines.append(f"{speed:.2f},{air:.1f},{pressure:.0f}")
    return "\n".join(lines) + "\n"


WEATHER = make_weather()


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def run(python: Path, folder: Path, weather: str, **changes: Any) -> dict[str, Any]:
    """The adapter's run output for a weather file, through its own CLI."""
    folder.mkdir(exist_ok=True)
    (folder / "wind.csv").write_text(weather, encoding="utf-8")
    schema = json.loads((SCHEMAS / "wind_yield.input.json").read_text("utf-8"))
    inputs = SITE | {"weather": str(folder / "wind.csv")} | changes
    assert schema_error(schema, inputs) is None
    (folder / "input.json").write_text(json.dumps(with_defaults(schema, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "wind_yield", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_windpowerlib", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    if output["status"] == "succeeded":
        result = json.loads((SCHEMAS / "wind_yield.result.json").read_text("utf-8"))
        assert schema_error(result, output["normalized_result"]) is None
    return output


def hours(folder: Path) -> list[float]:
    return json.loads((folder / "raw_result.json").read_text("utf-8"))["generation_kw"]


@pytest.mark.parametrize(
    ("pressure", "year_limit", "hour_limit"),
    [
        (101325, 0.003, 0.005),  # 0.0012 and 0.0027 when recorded
        (84500, 0.025, 0.025),  # 0.019 for both; about 1,500 m up, where methods differ
    ],
)
def test_every_hour_agrees_with_sam_an_independent_engine(
    engine_python: Path,
    data_root: Path,
    tmp_path: Path,
    pressure: float,
    year_limit: float,
    hour_limit: float,
) -> None:
    output = run(engine_python, tmp_path, make_weather(pressure))
    sam_python = adapter_python(load_adapter(ROOT / "adapters" / "pysam"), data_root)
    script = Path(__file__).with_name("sam_windpower.py")
    proc = subprocess.run(
        [str(sam_python), "-I", str(script), str(tmp_path / "input.json")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr

    sam, ours = json.loads(proc.stdout), hours(tmp_path)
    annual = output["normalized_result"]["annual_generation_kwh"]
    assert abs(annual / sum(sam) - 1) < year_limit
    gap = sum(abs(a - b) for a, b in zip(ours, sam, strict=True)) / sum(sam)
    assert gap < hour_limit
    ends = [0, *accumulate(24 * days for days in DAYS)]
    months = [sum(sam[start:end]) for start, end in pairwise(ends)]
    assert output["normalized_result"]["monthly_generation_kwh"] == near(months, rel=year_limit * 2)


def test_one_hour_matches_the_equations_by_hand(engine_python: Path, tmp_path: Path) -> None:
    lines = WEATHER.splitlines()
    lines[13] = "6.00,20.0,95000"  # the hour from 12:00 on 1 January
    farm = {"turbines": 5, "losses_pct": 10}
    changes = farm | {"air_measurement_height_m": 2, "shear_exponent": 0.2}
    output = run(engine_python, tmp_path, "\n".join(lines), **changes)
    assert output["warnings"] == []

    speed = 6 * (100 / 80) ** 0.2
    pressure = 95000 - 12.5 * (100 - 2)
    density = pressure / (287.05 * (20 + 273.15 - 0.0065 * (100 - 2)))
    # Below 7.5 m/s the curve's wind speeds rise with the cube root of the missing density.
    low, high = (v * (1.225 / density) ** (1 / 3) for v in (6, 7))
    power = 450 + (720 - 450) * (speed - low) / (high - low)
    assert low < speed < high
    generation = hours(tmp_path)
    assert generation[12] == near(power * 5 * 0.9, rel=1e-3)

    result = output["normalized_result"]
    assert result["capacity_kw"] == 2000 * 5
    assert result["capacity_factor"] == near(sum(generation) / (10_000 * 8760), abs=1e-4)
    assert result["peak_kw"] == near(max(generation), abs=1e-3)
    speeds = [float(line.split(",")[0]) for line in lines[1:]]
    assert result["mean_hub_wind_speed_m_s"] == near(
        sum(speeds) / 8760 * (100 / 80) ** 0.2, abs=1e-3
    )


def test_the_mean_air_density_is_the_one_at_the_hub(engine_python: Path, tmp_path: Path) -> None:
    steady = "\n".join([WEATHER.splitlines()[0], *["6.00,20.0,95000"] * 8760])
    result = run(engine_python, tmp_path, steady, air_measurement_height_m=2)["normalized_result"]

    density = (95000 - 12.5 * 98) / (287.05 * (293.15 - 0.0065 * 98))
    assert result["mean_hub_air_density_kg_m3"] == near(density, rel=1e-3)


def test_a_hub_far_above_the_measurement_is_flagged(engine_python: Path, tmp_path: Path) -> None:
    output = run(engine_python, tmp_path, WEATHER, wind_measurement_height_m=10)

    assert output["status"] == "succeeded"
    assert "90 m from the wind measurement" in output["warnings"][0]


@pytest.mark.parametrize(
    ("row", "stopped"),
    [
        ("13.00,10.0,101325", 8760),
        ("13.00,10.0,84500", 0),  # thin air moves the end of the curve up to 13.3 m/s
        ("11.80,-20.0,103000", 8760),  # cold, dense air moves it down to 11.0 m/s
    ],
)
def test_a_curve_that_ends_before_the_cut_out_is_flagged(
    engine_python: Path, tmp_path: Path, row: str, stopped: int
) -> None:
    steady = "\n".join([WEATHER.splitlines()[0], *[row] * 8760])
    curve = {"power_curve_wind_speeds_m_s": [3, 12], "power_curve_kw": [0, 2000]}
    output = run(engine_python, tmp_path, steady, wind_measurement_height_m=100, **curve)

    assert hours(tmp_path).count(0) == stopped
    assert [w.split(" hours")[0] for w in output["warnings"]] == [str(stopped)] * bool(stopped)


def refused_runs() -> list[tuple[str, dict[str, Any], str]]:
    """Inputs that cannot give an honest answer, and what the message must say."""
    lines = WEATHER.splitlines()
    curve = "power_curve_wind_speeds_m_s"
    return [
        (WEATHER.replace("pressure_pa", "pressure", 1), {}, "no column pressure_pa"),
        ("\n".join(lines[:-24]), {}, "8760 hourly rows, got 8736"),
        ("\n".join([*lines, *lines[1:25]]), {}, "8760 hourly rows, got 8784"),
        ("\n".join([*lines[:3], "NaN,10,101325", *lines[4:]]), {}, "row 3: wind_speed_m_s"),
        ("\n".join([*lines[:3], "5,,101325", *lines[4:]]), {}, "row 3: temperature_c"),
        ("\n".join([*lines[:3], "5,10,101325,7", *lines[4:]]), {}, "row 3 has more values"),
        (make_weather(1013), {}, "row 1: pressure_pa is missing or outside 40000 to 110000"),
        (WEATHER, {curve: [3, 25]}, "need the same length"),
        (WEATHER, {curve: [3, 25, 4], "power_curve_kw": [0, 1, 2]}, "must rise"),
        (WEATHER, {curve: [3, 25], "power_curve_kw": [0, 0]}, "no value above 0"),
    ]


def test_inputs_it_cannot_answer_for_are_refused(engine_python: Path, tmp_path: Path) -> None:
    def one(case: int) -> dict[str, Any]:
        weather, changes, _ = refused_runs()[case]
        return run(engine_python, tmp_path / str(case), weather, **changes)

    expected = [message for *_, message in refused_runs()]
    with ThreadPoolExecutor(3) as pool:
        outputs = list(pool.map(one, range(len(expected))))
    assert [o["status"] for o in outputs] == ["failed"] * len(expected)
    for output, message in zip(outputs, expected, strict=True):
        assert message in output["error"]["message"]


def test_pysam_prices_a_ppa_on_the_hours_of_an_earlier_yield_run(
    data_root: Path, tmp_path: Path
) -> None:
    # A space after each comma, as some tools write.
    (tmp_path / "wind.csv").write_text(WEATHER.replace(",", ", "), encoding="utf-8")
    runner = Runner(data_root, tmp_path)

    inputs = SITE | {"weather": "wind.csv"}
    wind = runner.wait(runner.start(load_adapter(ADAPTER), "wind_yield", inputs))
    record = wind.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert record["activity"]["engine"] == {"name": "windpowerlib", "version": "0.2.2"}
    assert [used["role"] for used in record["used"]][1:] == ["weather"]
    result = record["entity"]["normalized_result"]
    assert sum(result["monthly_generation_kwh"]) == near(result["annual_generation_kwh"], abs=1)

    offer = {
        "system_capacity_kw": result["capacity_kw"],
        "generation_profile": f"{wind.folder.name}/raw_result.json",
        "generation_pointer": "/generation_kw",
        "installed_cost": 3_000_000,
        "ppa_price_per_kwh": 0.08,
        "target_irr": 0.08,
    }
    pysam = load_adapter(ROOT / "adapters" / "pysam")
    priced = runner.wait(runner.start(pysam, "ppa_single_owner", offer)).evidence
    assert priced["activity"]["status"] == "succeeded", priced["activity"].get("error")
    assert wind.folder.name in json.dumps(priced["wasDerivedFrom"])


def test_a_quotation_mark_that_is_never_closed_is_named(
    engine_python: Path, tmp_path: Path
) -> None:
    lines = WEATHER.splitlines()
    for number in (0, 8000):  # the header, and a row near the end
        broken = [*lines[:number], '"' + lines[number], *lines[number + 1 :]]
        output = run(engine_python, tmp_path, "\n".join(broken))

        assert output["status"] == "failed"
        assert "quotation mark that is never closed" in output["error"]["message"], number
