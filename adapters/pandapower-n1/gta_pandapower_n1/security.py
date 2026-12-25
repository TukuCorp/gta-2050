"""N-1 security with pandapower: one AC power flow intact, then one per line outage."""

import csv
import math
from pathlib import Path
from typing import Any

import pandapower  # pyright: ignore[reportMissingImports]
from pandapower import topology  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

# pandapower's type information is incomplete; Any keeps strict mode to this one boundary.
ENGINE: Any = pandapower  # pyright: ignore[reportUnknownVariableType]
TOPOLOGY: Any = topology  # pyright: ignore[reportUnknownVariableType]
VERSION: str = ENGINE.__version__
BUS_COLUMNS = ["bus", "load_mw", "load_mvar", "generation_mw"]
LINE_COLUMNS = ["line", "from_bus", "to_bus"]
LINE_NUMBERS = ["length_km", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka"]
MAX_LINES = 1000  # one power flow per line, so a run stays well inside its timeout

# The default, 0.01 W, is below rounding noise at a short bus coupler, so a sound grid would
# fail. 10 W still fixes the voltages far past the digits reported.
TOLERANCE_MVA = 1e-5
MAX_ITERATIONS = 50  # the default, 10, gives up on heavily loaded grids that do solve

ASSUMPTIONS = [
    "Loads stay at constant power at every voltage",
    "Generation is fixed, at unity power factor; the slack bus covers any surplus or shortfall",
    "The same limits apply with every line in service and after an outage",
    "A bus with no path to the slack bus loses its load and generation; no island runs alone",
]


def _rows(path: str, field: str, columns: list[str]) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != columns:
            raise ValueError(f"{field} needs the columns {', '.join(columns)}, in this order")
        rows = list(reader)
    if any(len(row) > len(columns) for row in rows):  # such as 1,000 for a thousand
        raise ValueError(f"a row in {field} has more values than columns")
    names = [row[columns[0]] for row in rows]
    if len(set(names)) != len(names) or not all(names):
        raise ValueError(f"every row in {field} needs its own {columns[0]} name")
    return rows


def _number(row: dict[str, str], column: str, name: str) -> float:
    try:
        value = float(row[column])
    except (TypeError, ValueError):
        raise ValueError(f"{name}: {column} must be a number") from None
    positive = column in ("length_km", "x_ohm_per_km", "max_i_ka")
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{name}: {column} must be {'above 0' if positive else 'finite'}")
    if value < 0 and column != "load_mvar":  # a capacitive load has negative Mvar
        raise ValueError(f"{name}: {column} must be at least 0")
    return value


def build(inputs: dict[str, Any]) -> Any:
    """The pandapower net; its element order is the order of the CSV rows."""
    buses = _rows(inputs["buses"], "buses", BUS_COLUMNS)
    lines = _rows(inputs["lines"], "lines", LINE_COLUMNS + LINE_NUMBERS)
    if not 1 <= len(lines) <= MAX_LINES:
        raise ValueError(f"lines needs 1 to {MAX_LINES} rows, got {len(lines)}")
    power = [[_number(row, column, row["bus"]) for column in BUS_COLUMNS[1:]] for row in buses]
    index = {row["bus"]: position for position, row in enumerate(buses)}
    if inputs["slack_bus"] not in index:
        raise ValueError(f"slack_bus {inputs['slack_bus']} is not in the buses file")
    numbers: list[list[float]] = []
    for row in lines:
        name, ends = row["line"], (row["from_bus"], row["to_bus"])
        if ends[0] == ends[1] or not index.keys() >= set(ends):
            raise ValueError(f"{name}: from_bus and to_bus must be two buses in the buses file")
        numbers.append([_number(row, column, name) for column in LINE_NUMBERS])
    # One call per table: adding rows one at a time copies the whole table for each row.
    net = ENGINE.create_empty_network(f_hz=inputs["frequency_hz"])
    ENGINE.create_buses(net, len(index), vn_kv=inputs["nominal_kv"], name=list(index))
    load, reactive, generation = zip(*power, strict=True)
    ENGINE.create_loads(net, net.bus.index, p_mw=load, q_mvar=reactive)
    ENGINE.create_sgens(net, net.bus.index, p_mw=generation)
    ENGINE.create_ext_grid(net, index[inputs["slack_bus"]], vm_pu=inputs["slack_voltage_pu"])
    ENGINE.create_lines_from_parameters(
        net,
        [index[row["from_bus"]] for row in lines],
        [index[row["to_bus"]] for row in lines],
        name=[row["line"] for row in lines],
        **dict(zip(LINE_NUMBERS, zip(*numbers, strict=True), strict=True)),
    )
    return net


def solve(net: Any, inputs: dict[str, Any]) -> dict[str, Any]:
    """One power flow as the result schema's `state`, without the outage's name."""
    # pandapower leaves a cut-off bus out of its results as NaN, so it must be found first.
    cut_off = sorted(TOPOLOGY.unsupplied_buses(net))
    lost = net.load[net.load.bus.isin(cut_off)].p_mw.sum()
    violations = ["islanded"] if cut_off else []
    state: dict[str, Any] = {
        "violations": violations,
        "max_loading_pct": None,
        "max_loading_line": None,
        "min_voltage_pu": None,
        "max_voltage_pu": None,
        "cut_off_buses": [str(net.bus.name[bus]) for bus in cut_off],
        "lost_load_mw": round(float(lost), 6),
    }
    try:
        ENGINE.runpp(
            net,
            numba=False,
            tolerance_mva=TOLERANCE_MVA,
            max_iteration=MAX_ITERATIONS,
            # The start value pandapower would look up again in its tables for every solve.
            init_vm_pu=inputs["slack_voltage_pu"],
        )
    except ENGINE.LoadflowNotConverged:
        violations.append("not_converged")
        return state
    live = net.line.in_service & ~net.line.from_bus.isin(cut_off)
    loading, volts = net.res_line.loading_percent[live], net.res_bus.vm_pu.drop(cut_off)
    if volts.isna().any() or loading.isna().any():
        raise ValueError("the engine returned no value for a connected bus or line")
    low, high = float(volts.min()), float(volts.max())
    if not loading.empty:
        state["max_loading_pct"] = round(float(loading.max()), 4)
        state["max_loading_line"] = str(net.line.name[loading.idxmax()])
    if (loading > inputs["thermal_limit_pct"]).any():
        violations.append("thermal")
    if high > inputs["voltage_max_pu"]:
        violations.append("overvoltage")
    if low < inputs["voltage_min_pu"]:
        violations.append("undervoltage")
    # Rounded only for the record, past the solver's tolerance, so results match across platforms.
    return state | {
        "min_voltage_pu": round(low, 6),
        "max_voltage_pu": round(high, 6),
    }


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    net = build(inputs)
    intact = solve(net, inputs)
    if intact["cut_off_buses"]:
        cut_off = ", ".join(intact["cut_off_buses"][:10])
        raise ValueError(f"no path to the slack bus with every line in service: {cut_off}")
    if "not_converged" in intact["violations"]:
        raise ValueError("the power flow did not converge with every line in service")
    outages: list[dict[str, Any]] = []
    for line in net.line.index:
        net.line.loc[line, "in_service"] = False
        outages.append({"outage": str(net.line.name[line])} | solve(net, inputs))
        net.line.loc[line, "in_service"] = True
    insecure = [outage for outage in outages if outage["violations"]]
    counts: dict[str, int] = {}
    for outage in insecure:
        for violation in outage["violations"]:
            counts[violation] = counts.get(violation, 0) + 1
    result = {
        "n1_secure": not insecure and not intact["violations"],
        "buses": len(net.bus),
        "outages_tested": len(outages),
        "outages_secure": len(outages) - len(insecure),
        "violation_counts": dict(sorted(counts.items())),
        "intact_grid": intact,
        "insecure_outages": insecure,
    }
    warnings = [
        f"The intact grid already breaks a limit: {violation}" for violation in intact["violations"]
    ]
    # The Evidence record names the two files; their staged paths stay out of the raw result.
    settings = {name: value for name, value in inputs.items() if name not in ("buses", "lines")}
    return result, {"inputs": settings, "intact_grid": intact, "outages": outages}, warnings
