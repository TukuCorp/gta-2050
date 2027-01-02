"""Playbooks stay in step with the adapters they drive (ADR 0005: the agent follows the text).

Each ```json block headed `<adapter> <run_type>` is an example `start_run` input; it must pass
that run type's input schema, so a renamed or removed field breaks this test, not the agent.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from hub.chains import Chains
from hub.loader import BUILT_IN, PLAYBOOKS, load_adapter, schema_error
from hub.runner import Runner, run_type_spec
from hub.runs import InputError

EXAMPLE = re.compile(r"```json (\S+) (\S+)\n(.*?)```", re.S)
GOLDEN = BUILT_IN.parent / "tests" / "golden"
RECORDED_REOPT = GOLDEN / "reopt-api" / "response.json"


def examples(path: Path) -> list[tuple[str, str, dict[str, object]]]:
    text = path.read_text(encoding="utf-8")
    return [(a, rt, json.loads(body)) for a, rt, body in EXAMPLE.findall(text)]


@pytest.mark.parametrize("playbook", sorted(PLAYBOOKS.glob("*.md")), ids=lambda p: p.stem)
def test_playbook_examples_match_the_input_schemas(playbook: Path) -> None:
    found = examples(playbook)

    assert found, f"{playbook.name} has no example inputs"
    for adapter_name, run_type, inputs in found:
        adapter = load_adapter(BUILT_IN / adapter_name)
        schema = adapter.schemas[run_type_spec(adapter, run_type)["input_schema"]]
        error = schema_error(schema, inputs)
        assert error is None, f"{playbook.name}: {adapter_name} {run_type}: {error}"


def test_the_ppa_playbook_points_at_reopts_hourly_pv_series() -> None:
    pysam = next(i for a, _, i in examples(PLAYBOOKS / "onsite-ppa.md") if a == "pysam")
    response = json.loads(RECORDED_REOPT.read_text(encoding="utf-8"))

    value = response
    for key in str(pysam["generation_pointer"]).split("/")[1:]:
        value = value[key]
    assert len(value) == 8760


def test_the_bank_playbook_runs_the_golden_chain() -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / "bank-transition-risk.md")}
    pacta = json.loads((GOLDEN / "pacta" / "loanbook_alignment.input.json").read_text("utf-8"))
    trisk = json.loads((GOLDEN / "trisk" / "transition_stress.input.json").read_text("utf-8"))

    assert found["pacta"] == pacta
    pacta_result = str(found["trisk"].pop("pacta_result"))
    assert re.fullmatch(r"run_[0-9a-f]{32}/raw_result\.json", pacta_result)
    assert found["trisk"] == trisk


def test_the_grid_playbook_runs_the_golden_case() -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / "grid-hosting-capacity.md")}
    golden = GOLDEN / "opendss-hca" / "node_hosting_capacity.input.json"

    assert found == {"opendss-hca": json.loads(golden.read_text("utf-8"))}


def test_the_n1_playbook_runs_the_golden_case() -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / "grid-n1-security.md")}
    golden = GOLDEN / "pandapower-n1" / "n1_security.input.json"

    assert found == {"pandapower-n1": json.loads(golden.read_text("utf-8"))}


@pytest.mark.parametrize(
    ("playbook", "adapter", "run_type", "capacity"),
    [
        ("solar-yield-ppa", "pvlib", "pv_yield", "ac_capacity_kw"),
        ("wind-yield-ppa", "windpowerlib", "wind_yield", "capacity_kw"),
    ],
)
def test_the_yield_playbooks_run_the_golden_case_and_price_its_capacity(
    playbook: str, adapter: str, run_type: str, capacity: str
) -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / f"{playbook}.md")}
    golden = GOLDEN / adapter / f"{run_type}.input.json"
    result = json.loads((GOLDEN / adapter / f"{run_type}.result.json").read_text("utf-8"))

    assert found[adapter] == json.loads(golden.read_text("utf-8"))
    assert found["pysam"]["system_capacity_kw"] == result[capacity]


def test_the_storage_dispatch_playbook_runs_the_golden_case() -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / "solar-storage-dispatch.md")}
    golden = json.loads((GOLDEN / "oemof-solph" / "storage_dispatch.input.json").read_text("utf-8"))
    dispatch = dict(found["oemof-solph"])
    gen_profile = str(dispatch.pop("generation_profile"))
    assert re.fullmatch(r"run_[0-9a-f]{32}/raw_result\.json", gen_profile)
    assert dispatch.pop("generation_pointer") == "/generation_kw"
    assert dispatch == golden


def test_the_heat_pump_playbook_runs_the_golden_case() -> None:
    found = {a: i for a, _, i in examples(PLAYBOOKS / "heat-pump-sizing.md")}
    golden = GOLDEN / "tespy" / "heat_pump_design.input.json"

    assert found == {"tespy": json.loads(golden.read_text("utf-8"))}


@pytest.mark.parametrize("playbook", sorted(PLAYBOOKS.glob("*.md")), ids=lambda p: p.stem)
def test_playbooks_never_double_prefix_run_ids(playbook: Path) -> None:
    # A run id already starts with `run_`, so `run_<...>` makes an agent pass `run_run_<hex>`.
    assert "run_<" not in playbook.read_text(encoding="utf-8")


def chain(playbook: str) -> list[dict[str, Any]]:
    return json.loads((PLAYBOOKS / f"{playbook}.chain.json").read_text(encoding="utf-8"))


def schemas(step: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    adapter = load_adapter(BUILT_IN / step["adapter"])
    spec = run_type_spec(adapter, step["run_type"])
    return adapter.schemas[spec["input_schema"]], adapter.schemas[spec["result_schema"]]


@pytest.mark.parametrize("playbook", sorted(p.stem for p in PLAYBOOKS.glob("*.md")))
def test_a_playbooks_chain_is_the_order_and_values_its_text_gives(playbook: str) -> None:
    """The fixed chain (ADR 0035) and the prompt must not drift into two different methods."""
    steps, found = chain(playbook), examples(PLAYBOOKS / f"{playbook}.md")
    text = (PLAYBOOKS / f"{playbook}.md").read_text(encoding="utf-8")

    assert [(s["adapter"], s["run_type"]) for s in steps] == [(a, rt) for a, rt, _ in found]
    assert "run_playbook" in text
    assert "from_previous" not in steps[0]
    for number, step in enumerate(steps):
        example, copied = found[number][2], step.get("from_previous", {})
        assert step.get("fixed", {}).items() <= example.items()
        for field, source in copied.items():
            assert field in example, field
            if source == "raw_result":
                assert schemas(step)[0]["properties"][field]["format"] == "gta-file"
            else:
                required = schemas(steps[number - 1])[1]["required"]
                assert source in {f"result.{name}" for name in required}, source


def test_the_ppa_chain_hands_pysam_values_it_accepts() -> None:
    result = json.loads((GOLDEN / "reopt-api" / "onsite_ppa.result.json").read_text("utf-8"))
    second = chain("onsite-ppa")[1]
    pysam = {"generation_profile": "run_0/raw_result.json", "target_irr": 0.08} | second["fixed"]
    for field, source in second["from_previous"].items():
        if source != "raw_result":
            pysam[field] = result[source.removeprefix("result.")]

    assert schema_error(schemas(second)[0], pysam) is None
    assert pysam["installed_cost"] == pytest.approx(992.4167 * 1400)  # pyright: ignore[reportUnknownMemberType]
    assert pysam["analysis_period_years"] == 20


@pytest.mark.parametrize(
    ("pricing", "reason"),
    [
        ({"target_irr": 0.08, "generation_kw": [1.0] * 8760}, "step 2: "),  # the chain names a file
        (
            {"target_irr": 0.08, "ppa_price_per_kwh": 0.2},
            "step 2: the chain sets ppa_price_per_kwh",
        ),
        ({}, "step 2: .*target_irr"),
    ],
)
def test_the_ppa_chain_refuses_a_bad_pricing_input_before_reopt_runs(
    tmp_path: Path, pricing: dict[str, Any], reason: str
) -> None:
    adapters = {name: load_adapter(BUILT_IN / name) for name in ("reopt-api", "pysam")}
    chains = Chains(Runner(tmp_path, GOLDEN / "reopt-api"), adapters.__getitem__)
    site = json.loads((GOLDEN / "reopt-api" / "onsite_ppa.input.json").read_text("utf-8"))

    with pytest.raises(InputError, match=reason):
        chains.start("onsite-ppa", [site, pricing])
    assert not (tmp_path / "runs").exists()
