"""The pvlib yield adapter on the real engine, in an environment built from its own lock."""

import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub.envs import adapter_python
from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "pvlib"
SCHEMAS = ADAPTER / "schemas"
WEST = {"dc_capacity_kw": 1000, "tilt_deg": 25, "azimuth_deg": 240}


def write_weather(path: Path, *site: str) -> str:
    script = ROOT / "scripts" / "synthetic_weather.py"
    subprocess.run([sys.executable, str(script), str(path), *site], check=True, timeout=60)
    return path.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


@pytest.fixture(scope="session")
def weather(tmp_path_factory: pytest.TempPathFactory) -> str:
    """A synthetic year at 35 degrees north, as EPW text."""
    return write_weather(tmp_path_factory.mktemp("epw") / "site.epw")


def run(python: Path, folder: Path, weather: str | bytes, **changes: Any) -> dict[str, Any]:
    """The adapter's run output for a weather file, through its own CLI."""
    epw = folder / "site.epw"
    epw.write_bytes(weather if isinstance(weather, bytes) else weather.encode())
    schema = json.loads((SCHEMAS / "pv_yield.input.json").read_text("utf-8"))
    inputs = WEST | {"weather": str(epw)} | changes
    assert schema_error(schema, inputs) is None
    (folder / "input.json").write_text(json.dumps(with_defaults(schema, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "pv_yield", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_pvlib", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    if output["status"] == "succeeded":
        result = json.loads((SCHEMAS / "pv_yield.result.json").read_text("utf-8"))
        assert schema_error(result, output["normalized_result"]) is None
    return output


def run_each(
    python: Path, folder: Path, cases: list[tuple[str, dict[str, Any]]]
) -> list[dict[str, Any]]:
    """One output per case, three at a time, since loading the engine is slow."""

    def one(number: int) -> dict[str, Any]:
        own = folder / str(number)
        own.mkdir()
        return run(python, own, cases[number][0], **cases[number][1])

    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(one, range(len(cases))))


def hours(folder: Path) -> list[float]:
    return json.loads((folder / "raw_result.json").read_text("utf-8"))["generation_kw"]


def test_every_hour_agrees_with_sam_an_independent_engine(
    engine_python: Path, data_root: Path, weather: str, tmp_path: Path
) -> None:
    # A west-facing array: a wrong hour, direction or time zone cannot cancel out over the day.
    output = run(engine_python, tmp_path, weather)
    sam_python = adapter_python(load_adapter(ROOT / "adapters" / "pysam"), data_root)
    script = Path(__file__).with_name("sam_pvwatts.py")
    system = [str(value) for value in WEST.values()]
    proc = subprocess.run(
        [str(sam_python), "-I", str(script), str(tmp_path / "site.epw"), *system],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr

    sam, ours = json.loads(proc.stdout), hours(tmp_path)
    annual = output["normalized_result"]["annual_generation_kwh"]
    assert abs(annual / sum(sam) - 1) < 0.01
    gap = sum(abs(a - b) for a, b in zip(ours, sam, strict=True)) / sum(sam)
    assert gap < 0.03  # 0.019 when recorded; the sun 30 minutes off already gives 0.066


def test_one_hour_matches_the_pvwatts_equations_by_hand(
    engine_python: Path, tmp_path: Path
) -> None:
    # Near noon at midsummer on the Tropic of Cancer the sun is almost overhead, so a flat array
    # sees the horizontal irradiance and loses nothing to reflection.
    site = ("--latitude", "23.4", "--longitude", "0", "--utc-offset", "0")
    text = write_weather(tmp_path / "tropic.epw", *site)
    flat = {"tilt_deg": 0, "azimuth_deg": 180, "dc_ac_ratio": 1.0, "dc_capacity_kw": 100}
    output = run(engine_python, tmp_path, text, **flat)
    assert output["status"] == "succeeded", output

    hour = (31 + 28 + 31 + 30 + 31 + 20) * 24 + 11  # 21 June, 11:00 to 12:00
    row = text.splitlines()[8 + hour].split(",")
    assert row[1:4] == ["6", "21", "12"]
    air, sunlight, wind = float(row[6]), float(row[13]), float(row[21])
    module = sunlight * math.exp(-3.56 - 0.075 * wind) + air
    cell = module + 3 * sunlight / 1000
    dc = 100 * sunlight / 1000 * (1 - 0.0037 * (cell - 25)) * (1 - 0.14)
    load = dc / (100 / 0.96)
    ac = dc * 0.96 / 0.9637 * (-0.0162 * load - 0.0059 / load + 0.9858)
    assert hours(tmp_path)[hour] == pytest.approx(ac, rel=2e-3)  # pyright: ignore[reportUnknownMemberType]


def test_a_north_facing_array_wins_in_the_southern_hemisphere(
    engine_python: Path, tmp_path: Path
) -> None:
    text = write_weather(
        tmp_path / "s.epw", "--latitude", "-33", "--longitude", "151", "--utc-offset", "10"
    )
    cases = [(text, {"tilt_deg": 33, "azimuth_deg": azimuth}) for azimuth in (0, 180)]
    north, south = (o["normalized_result"] for o in run_each(engine_python, tmp_path, cases))

    assert north["annual_generation_kwh"] > 1.3 * south["annual_generation_kwh"]
    assert north["latitude"] == -33


def moved(weather: str) -> str:
    """The same sunlight at a site 10 degrees further east, so its hours are 40 minutes off."""
    return weather.replace(",-90.0,", ",-80.0,", 1)


def test_a_file_whose_hours_are_off_needs_the_shift_that_fits(
    engine_python: Path, weather: str, tmp_path: Path
) -> None:
    off = moved(weather)
    cases: list[tuple[str, dict[str, Any]]] = [
        (off, {}),
        (off, {"sun_time_shift_minutes": -40}),
        (weather, {}),
        (weather, {"sun_time_shift_minutes": 30}),
    ]
    refused, shifted, plain, wrong = run_each(engine_python, tmp_path, cases)

    assert refused["status"] == "failed"
    assert "sun_time_shift_minutes to -40" in refused["error"]["message"]
    assert "sun_time_shift_minutes to 0" in wrong["error"]["message"]
    annual = [r["normalized_result"]["annual_generation_kwh"] for r in (shifted, plain)]
    assert abs(annual[0] / annual[1] - 1) < 0.001


def edited(weather: str, column: int, value: str) -> str:
    """The weather with one value changed on its first day at noon."""
    lines = weather.splitlines()
    row = lines[19].split(",")
    row[column] = value
    return "\n".join([*lines[:19], ",".join(row), *lines[20:]])


def without_sunlight(weather: str) -> str:
    """The weather with every irradiance column at zero, as some exports leave it."""
    lines = weather.splitlines()
    rows = [line.split(",") for line in lines[8:]]
    return "\n".join([*lines[:8], *(",".join([*r[:13], "0", "0", "0", *r[16:]]) for r in rows)])


def refused_files(weather: str) -> list[tuple[str, str]]:
    """Weather files that cannot give an honest answer, and what the message must say."""
    lines = weather.splitlines()
    return [
        ("<!DOCTYPE html>\n<html>temporarily unavailable</html>\n", "not an EPW file"),
        ("\n".join(lines[:-24]), "8760 hourly rows, got 8736"),
        ("\n".join([*lines[:8], lines[9], lines[8], *lines[10:]]), "row 1 is not 1/1 hour 1"),
        (edited(weather, 14, "9999"), "1/1 hour 12: direct normal irradiance"),
        (edited(weather, 6, "99.9"), "1/1 hour 12: air temperature"),
        (edited(weather, 21, "calm"), "1/1 hour 12: wind speed"),
        (weather.replace(",35.0,-90.0,", ",35.0,90.0,", 1), "does not fit the sun"),
        (without_sunlight(weather), "does not fit the sun"),
    ]


@pytest.fixture(scope="module")
def refusals(
    engine_python: Path, weather: str, tmp_path_factory: pytest.TempPathFactory
) -> list[dict[str, Any]]:
    cases: list[tuple[str, dict[str, Any]]] = [(text, {}) for text, _ in refused_files(weather)]
    return run_each(engine_python, tmp_path_factory.mktemp("refused"), cases)


@pytest.mark.parametrize("case", range(8))
def test_weather_it_cannot_answer_for_is_refused(
    refusals: list[dict[str, Any]], weather: str, case: int
) -> None:
    output = refusals[case]

    assert output["status"] == "failed"
    assert refused_files(weather)[case][1] in output["error"]["message"]


def test_a_first_line_it_cannot_use_is_refused_in_plain_words(
    engine_python: Path, weather: str, tmp_path: Path
) -> None:
    first, rest = weather.split("\n", 1)
    # EPW's code for a missing elevation is 9999.9.
    no_elevation = ",".join([*first.split(",")[:9], "9999.9"])
    files = ["\n" + weather, no_elevation + "\n" + rest, '"' + weather]

    blank, high, quote = run_each(engine_python, tmp_path, [(text, {}) for text in files])

    assert "not an EPW file" in blank["error"]["message"]
    assert "elevation that cannot exist" in high["error"]["message"]
    assert "not an EPW file" in quote["error"]["message"]


def test_a_file_with_a_byte_order_mark_and_an_old_encoding_is_read(
    engine_python: Path, weather: str, tmp_path: Path
) -> None:
    text = weather.replace("COMMENTS 2,", "COMMENTS 2,Meteorolog\xeda", 1).encode("cp1252")
    assert run(engine_python, tmp_path, b"\xef\xbb\xbf" + text)["status"] == "succeeded"


def test_pysam_prices_a_ppa_on_the_hours_of_an_earlier_yield_run(
    data_root: Path, weather: str, tmp_path: Path
) -> None:
    (tmp_path / "site.epw").write_text(weather, encoding="utf-8")
    runner = Runner(data_root, tmp_path)

    solar = runner.wait(
        runner.start(load_adapter(ADAPTER), "pv_yield", WEST | {"weather": "site.epw"})
    )
    record = solar.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert record["activity"]["engine"] == {"name": "pvlib", "version": "0.16.1"}
    assert [used["role"] for used in record["used"]][1:] == ["weather"]
    result = record["entity"]["normalized_result"]
    assert sum(result["monthly_generation_kwh"]) == pytest.approx(  # pyright: ignore[reportUnknownMemberType]
        result["annual_generation_kwh"], abs=1
    )

    offer = {
        "system_capacity_kw": result["ac_capacity_kw"],
        "generation_profile": f"{solar.folder.name}/raw_result.json",
        "generation_pointer": "/generation_kw",
        "installed_cost": 1_000_000,
        "ppa_price_per_kwh": 0.08,
        "target_irr": 0.08,
    }
    pysam = load_adapter(ROOT / "adapters" / "pysam")
    priced = runner.wait(runner.start(pysam, "ppa_single_owner", offer)).evidence
    assert priced["activity"]["status"] == "succeeded", priced["activity"].get("error")
    assert solar.folder.name in json.dumps(priced["wasDerivedFrom"])
