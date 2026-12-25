"""The grid N-1 playbook, run as a chain on the real engine by an MCP client (#9)."""

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from mcp import Client

from hub.loader import BUILT_IN
from hub.server import build_server
from tests.mcp_calls import call

ROOT = Path(__file__).resolve().parents[2]


def test_the_n1_playbook_runs_and_renders_over_mcp(data_root: Path) -> None:
    inputs_dir = ROOT / "tests" / "golden" / "pandapower-n1"
    example = json.loads((inputs_dir / "n1_security.input.json").read_text(encoding="utf-8"))
    expected = json.loads((inputs_dir / "n1_security.result.json").read_text(encoding="utf-8"))

    async def body() -> None:
        async with Client(build_server(BUILT_IN, data_root, inputs_dir)) as client:
            started = await call(
                client, "run_playbook", {"playbook": "grid-n1-security", "inputs": [example]}
            )
            deadline = time.monotonic() + 600
            chain: dict[str, Any] = {}
            while time.monotonic() < deadline:
                chain = (await call(client, "get_run_status", {"run_id": started["run_id"]}))[
                    "playbook"
                ]
                if chain["status"] != "running":
                    break
                await asyncio.sleep(0.5)
            assert chain.get("status") == "succeeded", chain
            [run_id] = chain["run_ids"]
            record = await call(client, "get_run_result", {"run_id": run_id})
            assert record["entity"]["normalized_result"] == expected
            rendered = await call(
                client,
                "render_report",
                {
                    "run_ids": [run_id],
                    "title": "Grid N-1 security on the synthetic 7-bus grid",
                    "answer": "Not N-1 secure: 6 of 8 line outages break a limit.",
                },
            )
            report_path = Path(rendered["path"])
            assert report_path.is_file()
            assert (Path(rendered["crate"]) / "ro-crate-metadata.json").is_file()
            assert "Grid N-1 security on the synthetic 7-bus grid" in report_path.read_text("utf-8")

    asyncio.run(body())
