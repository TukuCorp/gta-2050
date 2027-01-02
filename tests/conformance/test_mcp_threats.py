"""Conformance tests for the MCP server: threat model T9 and the run tools (docs/security).

An in-process MCP client drives the real server over the echo fixture adapter.
"""

import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters

from hub.loader import PLAYBOOKS, schema_error, spec_schema
from hub.server import build_server
from tests.mcp_calls import call, error, finished

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ROOT = FIXTURES.parents[2]
# Exactly the tools of spec/README.md. Nothing that installs, enables or edits a part ever joins.
TOOLS = {
    "list_parts",
    "describe_run_type",
    "start_run",
    "run_playbook",
    "get_run_status",
    "get_run_result",
    "render_report",
    "doctor",
}
# One prompt per built-in playbook (ADR 0005). The echo mod ships one too; it is never served.
PROMPTS = {
    "onsite-ppa",
    "bank-transition-risk",
    "grid-hosting-capacity",
    "grid-n1-security",
    "solar-yield-ppa",
    "wind-yield-ppa",
    "solar-storage-dispatch",
    "heat-pump-sizing",
}


def drive(
    data_root: Path,
    inputs_folder: Path,
    body: Callable[[Client], Awaitable[None]],
    adapters: Path = FIXTURES,
) -> None:
    async def main() -> None:
        async with Client(build_server(adapters, data_root, inputs_folder)) as client:
            await body(client)

    asyncio.run(main())


async def tool_names(client: Client) -> set[str]:
    return {tool.name for tool in (await client.list_tools()).tools}


async def prompt_names(client: Client) -> set[str]:
    return {prompt.name for prompt in (await client.list_prompts()).prompts}


def test_no_install_tool(data_root: Path, inputs_folder: Path) -> None:
    async def body(client: Client) -> None:
        assert await tool_names(client) == TOOLS
        await call(client, "list_parts", {})
        assert await tool_names(client) == TOOLS
        started = await call(
            client, "start_run", {"adapter": "echo", "run_type": "echo", "inputs": {}}
        )
        assert await tool_names(client) == TOOLS
        await finished(client, started["run_id"])
        await call(client, "get_run_result", {"run_id": started["run_id"]})
        assert await tool_names(client) == TOOLS
        report = {"run_ids": [started["run_id"]], "title": "Echo", "answer": "Nothing."}
        await call(client, "render_report", report)
        assert await tool_names(client) == TOOLS
        assert await prompt_names(client) == PROMPTS

    drive(data_root, inputs_folder, body)


def test_each_playbook_is_a_prompt_with_its_text(data_root: Path, inputs_folder: Path) -> None:
    async def body(client: Client) -> None:
        for name in PROMPTS:
            prompt = await client.get_prompt(name)
            text = (PLAYBOOKS / f"{name}.md").read_text(encoding="utf-8")
            assert [getattr(m.content, "text", None) for m in prompt.messages] == [text]

    drive(data_root, inputs_folder, body)


def test_start_status_and_result_on_a_real_run(data_root: Path, inputs_folder: Path) -> None:
    async def body(client: Client) -> None:
        parts = (await call(client, "list_parts", {}))["parts"]
        echo = next(part for part in parts if part["name"] == "echo")
        assert echo["kind"] == "adapter"
        assert echo["origin"] == "mod"
        assert "echo" in echo["run_types"]
        described = await call(client, "describe_run_type", {"adapter": "echo", "run_type": "echo"})
        schema = FIXTURES / "echo" / "schemas" / "echo.input.json"
        assert described["input_schema"] == json.loads(schema.read_text(encoding="utf-8"))
        assert described["limitations"] == ["Test fixture only; it computes nothing."]

        started = await call(
            client,
            "start_run",
            {"adapter": "echo", "run_type": "echo", "inputs": {"file": "profile.csv"}},
        )
        assert started["status"] in ("queued", "running")
        # Exactly these: a single run names no playbook.
        done = {"run_id": started["run_id"], "status": "succeeded"}
        assert await finished(client, started["run_id"]) == done
        evidence = await call(client, "get_run_result", {"run_id": started["run_id"]})
        assert evidence["evidence_id"] == started["run_id"]
        assert schema_error(spec_schema("evidence"), evidence) is None

    drive(data_root, inputs_folder, body)


def test_a_repeated_idempotency_key_returns_the_original_run_and_only_for_the_same_request(
    data_root: Path, inputs_folder: Path
) -> None:
    async def body(client: Client) -> None:
        request: dict[str, Any] = {"adapter": "echo", "run_type": "echo", "inputs": {}}
        request["idempotency_key"] = "k-1"
        runs_before = set((data_root / "runs").glob("*"))

        first = await call(client, "start_run", request)
        second = await call(client, "start_run", request)

        assert second["run_id"] == first["run_id"]
        changed = request | {"run_type": "fail"}
        assert "k-1" in await error(client, "start_run", changed)
        await finished(client, first["run_id"])
        assert len(set((data_root / "runs").glob("*")) - runs_before) == 1

    drive(data_root, inputs_folder, body)


def test_rejected_requests_are_tool_errors_that_start_no_run(
    data_root: Path, inputs_folder: Path
) -> None:
    async def body(client: Client) -> None:
        runs_before = set((data_root / "runs").glob("*"))
        start = {"adapter": "echo", "run_type": "echo"}

        assert "unexpected" in await error(
            client, "start_run", start | {"inputs": {"unexpected": 1}}
        )
        assert "file" in await error(client, "start_run", start | {"inputs": {"file": 5}})
        assert "outside" in await error(client, "start_run", start | {"inputs": {"file": "../x"}})
        assert "nope" in await error(client, "start_run", start | {"adapter": "nope", "inputs": {}})
        assert "nope" in await error(
            client, "describe_run_type", {"adapter": "echo", "run_type": "nope"}
        )
        assert set((data_root / "runs").glob("*")) == runs_before
        for tool in ("get_run_status", "get_run_result"):
            assert await error(client, tool, {"run_id": f"run_{'b' * 32}"})
            assert await error(client, tool, {"run_id": "../../etc"})
        report = {"title": "t", "answer": "a"}
        assert "no run" in await error(client, "render_report", report | {"run_ids": ["../x"]})
        assert "title" in await error(
            client, "render_report", report | {"run_ids": [f"run_{'b' * 32}"], "title": ""}
        )

    drive(data_root, inputs_folder, body)


def test_a_running_run_has_no_result_yet(data_root: Path, inputs_folder: Path) -> None:
    async def body(client: Client) -> None:
        started = await call(
            client, "start_run", {"adapter": "echo", "run_type": "hang", "inputs": {}}
        )

        assert "not finished" in await error(
            client, "get_run_result", {"run_id": started["run_id"]}
        )
        assert (await finished(client, started["run_id"]))["status"] == "failed"

    drive(data_root, inputs_folder, body)


def test_gta_serve_answers_over_stdio(tmp_path: Path) -> None:
    async def main() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-c", "from hub.cli import app; app()", "serve", "--data-root", str(tmp_path)],
            cwd=str(ROOT),
        )
        async with Client(params) as client:
            assert {tool.name for tool in (await client.list_tools()).tools} == TOOLS
            parts = await call(client, "list_parts", {})
            built_in = sorted(p.parent.name for p in ROOT.glob("adapters/*/adapter.yaml"))
            assert [part["name"] for part in parts["parts"]] == built_in

    asyncio.run(main())
    assert (tmp_path / "my-inputs").is_dir()
