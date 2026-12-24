"""Fixed chains (ADR 0035): `run_playbook` over a real MCP client and real echo runs."""

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from hub import chains
from tests.conformance.test_mcp_threats import drive
from tests.mcp_calls import call, error

TWO_STEPS: list[dict[str, Any]] = [
    {"adapter": "echo", "run_type": "echo"},
    {
        "adapter": "echo",
        "run_type": "echo",
        "fixed": {"greeting": "fixed"},
        "from_previous": {"file": "raw_result", "text": "result.executable"},
    },
]


@pytest.fixture
def playbooks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "playbooks"
    folder.mkdir()
    monkeypatch.setattr(chains, "PLAYBOOKS", folder)
    write(folder, TWO_STEPS)
    return folder


def write(folder: Path, steps: list[dict[str, Any]]) -> None:
    (folder / "demo.chain.json").write_text(json.dumps(steps), encoding="utf-8")


async def ended(client: Client, run_id: str) -> dict[str, Any]:
    """The chain's progress once it stops, as an agent would poll for it."""
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        chain = (await call(client, "get_run_status", {"run_id": run_id}))["playbook"]
        if chain["status"] != "running":
            return chain
        await asyncio.sleep(0.2)
    raise AssertionError("the chain did not end")


def test_a_chain_runs_each_step_on_the_one_before(
    playbooks: Path, data_root: Path, inputs_folder: Path
) -> None:
    async def body(client: Client) -> None:
        asked = {"playbook": "demo", "inputs": [{"greeting": "hi"}, {}]}
        started = await call(client, "run_playbook", asked)
        chain = await ended(client, started["run_id"])

        assert (chain["name"], chain["status"]) == ("demo", "succeeded")
        assert (chain["step"], chain["steps"]) == (2, 2)
        first, second = chain["run_ids"]
        assert first == started["run_id"]
        record = await call(client, "get_run_result", {"run_id": second})
        result = record["entity"]["normalized_result"]
        assert result["inputs"]["greeting"] == "fixed"
        before = await call(client, "get_run_result", {"run_id": first})
        said = before["entity"]["normalized_result"]
        assert result["inputs"]["text"] == said["executable"]
        assert said["inputs"]["greeting"] == "hi"
        assert result["file_text"] == "{}"  # the first step's raw result
        assert record["wasDerivedFrom"] == [first]
        # Every run of the chain reports it, so an agent may poll any of them.
        assert await ended(client, second) == chain

    drive(data_root, inputs_folder, body)


def test_a_failed_step_stops_the_chain(
    playbooks: Path, data_root: Path, inputs_folder: Path
) -> None:
    write(playbooks, [TWO_STEPS[0] | {"run_type": "fail"}, TWO_STEPS[1]])

    async def body(client: Client) -> None:
        started = await call(client, "run_playbook", {"playbook": "demo", "inputs": [{}, {}]})
        chain = await ended(client, started["run_id"])

        assert chain["status"] == "stopped"
        assert chain["run_ids"] == [started["run_id"]]
        assert "step 1: echo failed" in chain["error"]

    drive(data_root, inputs_folder, body)


def test_a_last_step_that_fails_is_not_a_success(
    playbooks: Path, data_root: Path, inputs_folder: Path
) -> None:
    write(playbooks, [TWO_STEPS[0], TWO_STEPS[1] | {"run_type": "fail"}])

    async def body(client: Client) -> None:
        started = await call(client, "run_playbook", {"playbook": "demo", "inputs": [{}, {}]})
        chain = await ended(client, started["run_id"])

        assert chain["status"] == "stopped"
        assert "step 2: echo failed" in chain["error"]

    drive(data_root, inputs_folder, body)


def test_a_value_the_next_step_refuses_stops_the_chain(
    playbooks: Path, data_root: Path, inputs_folder: Path
) -> None:
    """As when REopt finds no PV worth building, so there is no price to pass on."""
    second = TWO_STEPS[1] | {"from_previous": {"text": "result.file_text"}}
    write(playbooks, [TWO_STEPS[0], second])

    async def body(client: Client) -> None:
        started = await call(client, "run_playbook", {"playbook": "demo", "inputs": [{}, {}]})
        chain = await ended(client, started["run_id"])

        assert chain["status"] == "stopped"
        assert chain["run_ids"] == [started["run_id"]]
        assert "step 2: " in chain["error"]
        assert "None is not of type 'string'" in chain["error"]

    drive(data_root, inputs_folder, body)


BAD: list[tuple[list[dict[str, Any]], str]] = [
    ([{}], "takes 2"),
    ([{}, {"text": "mine"}], "step 2: the chain sets text"),  # the chain fills it
    ([{}, {"greeting": "mine"}], "step 2: the chain sets greeting"),  # the chain fixes it
    ([{}, {"unknown": 1}], "step 2: "),
    ([{"text": 1}, {}], "step 1: "),
    ([{"file": "missing.csv"}, {}], "step 1: "),
]


@pytest.mark.parametrize(("inputs", "reason"), BAD)
def test_bad_inputs_are_refused_before_any_run(
    playbooks: Path,
    data_root: Path,
    inputs_folder: Path,
    inputs: list[dict[str, Any]],
    reason: str,
) -> None:
    before = set((data_root / "runs").glob("*"))

    async def body(client: Client) -> None:
        said = await error(client, "run_playbook", {"playbook": "demo", "inputs": inputs})
        assert reason in said

    drive(data_root, inputs_folder, body)
    assert set((data_root / "runs").glob("*")) == before


def test_a_missing_file_for_a_later_step_is_refused_before_any_run(
    playbooks: Path, data_root: Path, inputs_folder: Path
) -> None:
    write(playbooks, [TWO_STEPS[0], {"adapter": "echo", "run_type": "echo"}])
    before = set((data_root / "runs").glob("*"))

    async def body(client: Client) -> None:
        asked = {"playbook": "demo", "inputs": [{}, {"file": "missing.csv"}]}
        assert "missing.csv" in await error(client, "run_playbook", asked)

    drive(data_root, inputs_folder, body)
    assert set((data_root / "runs").glob("*")) == before


@pytest.mark.parametrize("name", ["nothing", "../demo", "demo.chain"])
def test_only_a_known_playbook_runs(
    playbooks: Path, data_root: Path, inputs_folder: Path, name: str
) -> None:
    async def body(client: Client) -> None:
        said = await error(client, "run_playbook", {"playbook": name, "inputs": []})
        assert "the playbooks are demo" in said

    drive(data_root, inputs_folder, body)


def test_a_single_run_reports_no_playbook(data_root: Path, inputs_folder: Path) -> None:
    async def body(client: Client) -> None:
        asked: dict[str, Any] = {"adapter": "echo", "run_type": "echo", "inputs": {}}
        started = await call(client, "start_run", asked)
        status = await call(client, "get_run_status", {"run_id": started["run_id"]})
        assert set(status) == {"run_id", "status"}

    drive(data_root, inputs_folder, body)
