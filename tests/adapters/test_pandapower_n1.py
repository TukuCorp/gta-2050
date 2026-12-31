"""The pandapower N-1 adapter on the real engine, in an environment built from its own lock."""

import json
import math
import subprocess
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub.envs import adapter_python
from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "pandapower-n1"
GOLDEN = ROOT / "tests" / "golden" / "pandapower-n1"
INPUT = json.loads((ADAPTER / "schemas" / "n1_security.input.json").read_text("utf-8"))
RESULT = json.loads((ADAPTER / "schemas" / "n1_security.result.json").read_text("utf-8"))
BUSES = "bus,load_mw,load_mvar,generation_mw\n"
LINES = "line,from_bus,to_bus,length_km,r_ohm_per_km,x_ohm_per_km,c_nf_per_km,max_i_ka\n"


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def run(python: Path, folder: Path, buses: str, lines: str, **changes: Any) -> dict[str, Any]:
    """The adapter's run output for a grid given as CSV rows, through its own CLI."""
    (folder / "buses.csv").write_text(BUSES + buses, encoding="utf-8")
    (folder / "lines.csv").write_text(LINES + lines, encoding="utf-8")
    inputs = {"nominal_kv": 110, "frequency_hz": 50, "slack_bus": "a"} | changes
    inputs |= {name: str(folder / f"{name}.csv") for name in ("buses", "lines")}
    assert schema_error(INPUT, inputs) is None
    (folder / "input.json").write_text(json.dumps(with_defaults(INPUT, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "n1_security", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_pandapower_n1", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    if output["status"] == "succeeded":
        assert schema_error(RESULT, output["normalized_result"]) is None
    return output


def test_a_two_bus_grid_matches_the_closed_form_solution(
    engine_python: Path, tmp_path: Path
) -> None:
    # Two identical lines without charging: the receiving voltage solves a quadratic in V².
    p, q, r, x = 60.0, 20.0, 0.12 * 40, 0.39 * 40
    line = "a,b,40,0.12,0.39,0,0.6\n"
    output = run(engine_python, tmp_path, f"a,0,0,0\nb,{p},{q},0\n", f"one,{line}two,{line}")

    def expected(circuits: int) -> tuple[float, float]:
        rr, xx, sent = r / circuits, x / circuits, 110.0**2
        half = sent / 2 - (p * rr + q * xx)
        volts = math.sqrt(half + math.sqrt(half**2 - (p**2 + q**2) * (rr**2 + xx**2)))
        amps = math.hypot(p, q) / (math.sqrt(3) * volts) / circuits
        return volts / 110, amps / 0.6 * 100

    result = output["normalized_result"]
    intact, worst = result["intact_grid"], json.loads((tmp_path / "raw_result.json").read_text())
    for state, circuits in ((intact, 2), (worst["outages"][0], 1), (worst["outages"][1], 1)):
        volts, loading = expected(circuits)
        assert abs(state["min_voltage_pu"] - volts) < 2e-6
        assert abs(state["max_loading_pct"] - loading) < 2e-4
    assert result["n1_secure"] is True


def test_a_cut_off_bus_is_never_reported_as_secure(engine_python: Path, tmp_path: Path) -> None:
    # pandapower solves the rest of the grid and gives the lost bus NaN, which passes any limit.
    output = run(engine_python, tmp_path, "a,0,0,0\nb,5,1,0\n", "only,a,b,10,0.12,0.39,9,0.6\n")

    result = output["normalized_result"]
    assert result["n1_secure"] is False
    assert result["violation_counts"] == {"islanded": 1}
    assert result["insecure_outages"][0]["cut_off_buses"] == ["b"]
    assert result["insecure_outages"][0]["lost_load_mw"] == 5


def test_a_stranded_line_does_not_stop_the_run(engine_python: Path, tmp_path: Path) -> None:
    # Losing ab strands b and c with line bc between them still in service.
    lines = "ab,a,b,10,0.12,0.39,9,0.6\nbc,b,c,10,0.12,0.39,9,0.6\n"
    output = run(engine_python, tmp_path, "a,0,0,0\nb,5,1,0\nc,4,1,0\n", lines)

    first, second = output["normalized_result"]["insecure_outages"]
    assert (first["cut_off_buses"], first["lost_load_mw"]) == (["b", "c"], 9)
    assert first["max_loading_line"] is None
    assert (second["cut_off_buses"], second["max_loading_line"]) == (["c"], "ab")


def test_an_outage_with_no_solution_is_reported_and_the_rest_still_run(
    engine_python: Path, tmp_path: Path
) -> None:
    strong, weak = "a,b,20,0.05,0.3,0,5\n", "a,b,400,0.12,0.39,0,5\n"
    output = run(engine_python, tmp_path, "a,0,0,0\nb,200,60,0\n", f"s,{strong}w,{weak}")

    outages = json.loads((tmp_path / "raw_result.json").read_text("utf-8"))["outages"]
    assert output["normalized_result"]["violation_counts"] == {"not_converged": 1}
    assert [outage["violations"] for outage in outages] == [["not_converged"], []]
    assert outages[0]["min_voltage_pu"] is None


def test_an_outage_that_only_raises_the_voltage_is_not_secure(
    engine_python: Path, tmp_path: Path
) -> None:
    line = "a,b,40,0.2,0.4,0,2\n"
    grid = ("a,0,0,0\nb,0,0,40\n", f"one,{line}two,{line}")
    result = run(engine_python, tmp_path, *grid, voltage_max_pu=1.02)["normalized_result"]

    assert result["intact_grid"]["violations"] == []
    assert result["violation_counts"] == {"overvoltage": 2}


def test_a_short_bus_coupler_does_not_stop_the_solver(engine_python: Path, tmp_path: Path) -> None:
    feed, coupler = "a,b,30,0.05,0.3,9,2\n", "b,c,0.001,0.05,0.3,0,5\n"
    lines = f"f1,{feed}f2,{feed}c1,{coupler}c2,{coupler}"
    buses = "a,0,0,0\nb,50,10,0\nc,100,20,0\n"
    output = run(engine_python, tmp_path, buses, lines, nominal_kv=400)

    assert output["status"] == "succeeded", output["error"]
    assert output["normalized_result"]["n1_secure"] is True


def test_an_intact_grid_over_its_limits_is_not_secure(engine_python: Path, tmp_path: Path) -> None:
    line = "a,b,10,0.12,0.39,9,0.6\n"
    output = run(
        engine_python,
        tmp_path,
        "a,0,0,0\nb,0,0,150\n",
        f"one,{line}two,{line}",
        thermal_limit_pct=50,
    )

    assert output["normalized_result"]["intact_grid"]["violations"] == ["thermal"]
    assert output["normalized_result"]["n1_secure"] is False
    assert output["warnings"] == ["The intact grid already breaks a limit: thermal"]


GOOD_LINE = "one,a,b,10,0.12,0.39,9,0.6\n"


REFUSED: list[tuple[str, str, dict[str, Any], str]] = [
    ("a,0,0,0\nb,1,0,0\nc,1,0,0\n", GOOD_LINE, {}, "no path to the slack bus"),
    ("a,0,0,0\nb,9000,0,0\n", GOOD_LINE, {}, "did not converge with every line in service"),
    ("a,0,0,0\na,1,0,0\n", GOOD_LINE, {}, "needs its own bus name"),
    ("a,0,0,0\nb,nan,0,0\n", GOOD_LINE, {}, "b: load_mw must be finite"),
    ("a,0,0,0\nb,-1,0,0\n", GOOD_LINE, {}, "b: load_mw must be at least 0"),
    ("a,0,0,0\nb,1,000,0,0\n", GOOD_LINE, {}, "a row in buses has more values"),
    ("a,0,0,0\nb,1\n", GOOD_LINE, {}, "b: load_mvar must be a number"),
    ("a,0,0,0\nb,1,0,0\n", "one,a,c,10,0.12,0.39,9,0.6\n", {}, "must be two buses"),
    ("a,0,0,0\nb,1,0,0\n", "one,a,b,10,0.12,0,9,0.6\n", {}, "x_ohm_per_km must be above 0"),
    ("a,0,0,0\nb,1,0,0\n", "", {}, "lines needs 1 to 1000 rows"),
    ("a,0,0,0\nb,1,0,0\n", GOOD_LINE, {"slack_bus": "z"}, "slack_bus z is not in"),
]


@pytest.fixture(scope="module")
def refusals(
    engine_python: Path, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[list[Future[dict[str, Any]]]]:
    """Each refused grid in its own process, three at a time, since loading the engine is slow."""
    with ThreadPoolExecutor(3) as pool:
        yield [
            pool.submit(
                run, engine_python, tmp_path_factory.mktemp("grid"), buses, lines, **changes
            )
            for buses, lines, changes, _ in REFUSED
        ]


@pytest.mark.parametrize("case", range(len(REFUSED)), ids=[message for *_, message in REFUSED])
def test_a_grid_it_cannot_answer_for_is_refused(
    refusals: list[Future[dict[str, Any]]], case: int
) -> None:
    output = refusals[case].result()

    assert output["status"] == "failed"
    assert REFUSED[case][3] in output["error"]["message"]


def test_the_run_type_description_names_every_violation() -> None:
    description = load_adapter(ADAPTER).manifest["run_types"][0]["description"]
    violations = RESULT["$defs"]["violations"]["items"]["enum"]
    assert [violation for violation in violations if violation not in description] == []


def test_a_hub_run_matches_the_golden_result(data_root: Path) -> None:
    inputs = json.loads((GOLDEN / "n1_security.input.json").read_text(encoding="utf-8"))

    runner = Runner(data_root, GOLDEN)
    record = runner.wait(runner.start(load_adapter(ADAPTER), "n1_security", inputs)).evidence

    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    expected = json.loads((GOLDEN / "n1_security.result.json").read_text("utf-8"))
    assert record["entity"]["normalized_result"] == expected
    assert record["activity"]["engine"] == {"name": "pandapower", "version": "3.5.6"}
    assert [used["role"] for used in record["used"]][1:] == ["buses", "lines"]
