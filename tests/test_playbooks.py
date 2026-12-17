"""Playbooks stay in step with the adapters they drive (ADR 0005: the agent follows the text).

Each ```json block headed `<adapter> <run_type>` is an example `start_run` input; it must pass
that run type's input schema, so a renamed or removed field breaks this test, not the agent.
"""

import json
import re
from pathlib import Path

import pytest

from hub.loader import BUILT_IN, PLAYBOOKS, load_adapter, schema_error
from hub.runner import run_type_spec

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


@pytest.mark.parametrize("playbook", sorted(PLAYBOOKS.glob("*.md")), ids=lambda p: p.stem)
def test_playbooks_never_double_prefix_run_ids(playbook: Path) -> None:
    # A run id already starts with `run_`, so `run_<...>` makes an agent pass `run_run_<hex>`.
    assert "run_<" not in playbook.read_text(encoding="utf-8")
