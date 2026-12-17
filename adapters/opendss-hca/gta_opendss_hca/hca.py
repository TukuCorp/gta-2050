"""Stepwise hosting capacity on a bundled feeder with DSS-Python, one node at a time."""

import math
import statistics
from pathlib import Path
from typing import Any

import dss  # pyright: ignore[reportMissingImports]

# DSS-Python ships no complete type information; Any keeps strict mode to this one boundary.
ENGINE: Any = dss.DSS  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
VERSION: str = dss.__version__  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
FEEDERS = Path(__file__).resolve().parent.parent / "feeders"
TECHNOLOGIES = ("pv", "storage")
MAX_STEPS = 1000  # per node and technology, so a run stays well inside its timeout

ASSUMPTIONS = [
    "PV injects at unity power factor at the PV load level",
    "Storage charges at unity power factor at the peak load level",
    "Loads and test elements stay constant power (model=1, Vminpu=0, Vmaxpu=2)"
    " across the tested voltage band",
    "Thermal limit is each line's normal rating; voltage limits are checked on every bus",
    "The feeder is read from the adapter's own feeders folder, so its content hash covers it",
]


def open_feeder(feeder: str) -> Any:
    """Load a bundled feeder with shell commands and forms off (design review S7)."""
    bundled = {path.stem for path in FEEDERS.glob("*.dss")}
    if feeder not in bundled:  # the hub's schema check comes first; this guards direct runs
        raise ValueError(f"feeder must be one of {sorted(bundled)}")
    ENGINE.AllowDOScmd = False
    ENGINE.AllowForms = False
    text = ENGINE.Text
    for line in (FEEDERS / f"{feeder}.dss").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("!"):
            text.Command = line
    circuit = ENGINE.ActiveCircuit
    idx = circuit.Loads.First
    while idx:
        circuit.Loads.Vminpu = 0.0
        circuit.Loads.Vmaxpu = 2.0
        idx = circuit.Loads.Next
    return circuit


def _violation(circuit: Any, limits: dict[str, Any]) -> str | None:
    circuit.Solution.Solve()
    if not circuit.Solution.Converged:
        return "not_converged"
    volts: list[float] = list(circuit.AllBusVmagPu)
    if max(volts) > limits["voltage_max_pu"]:
        return "overvoltage"
    if min(volts) < limits["voltage_min_pu"]:
        return "undervoltage"
    rating = limits["thermal_limit_pct"] / 100
    line = circuit.Lines.First
    while line:
        amps: list[float] = list(circuit.ActiveCktElement.CurrentsMagAng)[0:6:2]
        if max(amps) > rating * circuit.Lines.NormAmps:
            return "thermal"
        line = circuit.Lines.Next
    return None


def _base_loads(circuit: Any) -> list[tuple[str, float, float]]:
    loads: list[tuple[str, float, float]] = []
    idx = circuit.Loads.First
    while idx:
        loads.append((circuit.Loads.Name, float(circuit.Loads.kW), float(circuit.Loads.kvar)))
        idx = circuit.Loads.Next
    return loads


def _load_level(
    circuit: Any,
    base_loads: list[tuple[str, float, float]],
    technology: str,
    inputs: dict[str, Any],
) -> None:
    """Scale only the feeder's base loads so the storage test load is never scaled (#141)."""
    level = inputs["pv_load_level" if technology == "pv" else "peak_load_level"]
    for name, kw, kvar in base_loads:
        circuit.Loads.Name = name
        circuit.Loads.kW = kw * level
        circuit.Loads.kvar = kvar * level


def _steps(inputs: dict[str, Any]) -> int:
    steps = math.ceil(inputs["max_kw"] / inputs["step_kw"] - 1e-9)
    if not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"max_kw / step_kw must give 1 to {MAX_STEPS} steps, got {steps}")
    return steps


def _size(i: int, inputs: dict[str, Any]) -> float:
    """Step i's size, from a counter so there is no float drift; the last step is max_kw."""
    return min(round(i * inputs["step_kw"], 6), inputs["max_kw"])


def _capacity(
    circuit: Any,
    base_loads: list[tuple[str, float, float]],
    bus: str,
    technology: str,
    inputs: dict[str, Any],
) -> dict[str, Any]:
    _load_level(circuit, base_loads, technology, inputs)
    element = "Generator" if technology == "pv" else "Load"
    name = f"{element}.hca_{technology}_{bus}"
    text = ENGINE.Text
    passed, limit = 0.0, None
    for i in range(1, _steps(inputs) + 1):
        kw = _size(i, inputs)
        if i == 1:
            kv = circuit.Settings.VoltageBases[0]
            text.Command = (
                f"New {name} bus1={bus} phases=3 kV={kv} kW={kw} pf=1 model=1 vminpu=0 vmaxpu=2"
            )
        else:
            text.Command = f"Edit {name} kW={kw}"
        limit = _violation(circuit, inputs)
        if limit is not None:
            break
        passed = kw
    text.Command = f"Disable {name}"
    return {"kw": passed, "binding_limit": limit or "max_kw_reached"}


def _summary(nodes: list[dict[str, Any]], technology: str) -> dict[str, Any]:
    values = [node[technology]["kw"] for node in nodes]
    counts: dict[str, int] = {}
    for node in nodes:
        limit = node[technology]["binding_limit"]
        counts[limit] = counts.get(limit, 0) + 1
    return {
        f"{technology}_hosting_capacity_kw": {
            "min": min(values),
            "median": statistics.median(values),
            "max": max(values),
        },
        f"{technology}_binding_limit_counts": dict(sorted(counts.items())),
    }


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    _steps(inputs)
    circuit = open_feeder(inputs["feeder"])
    base_loads = _base_loads(circuit)
    for technology in TECHNOLOGIES:
        _load_level(circuit, base_loads, technology, inputs)
        if (limit := _violation(circuit, inputs)) is not None:
            raise ValueError(f"at the {technology} load level the feeder breaks {limit} already")
    source = circuit.Vsources.First and circuit.ActiveCktElement.BusNames[0]
    buses = [bus for bus in circuit.AllBusNames if bus != source]
    nodes = [
        {
            "bus": bus,
        }
        | {tech: _capacity(circuit, base_loads, bus, tech, inputs) for tech in TECHNOLOGIES}
        for bus in buses
    ]
    result: dict[str, Any] = {"feeder": inputs["feeder"], "nodes_tested": len(nodes)}
    for technology in TECHNOLOGIES:
        result |= _summary(nodes, technology)
    warnings = [
        f"{technology} at {node['bus']}: the first {_size(1, inputs)} kW step breaks a limit"
        for node in nodes
        for technology in TECHNOLOGIES
        if node[technology]["kw"] == 0
    ]
    return result, {"inputs": inputs, "nodes": nodes}, warnings
