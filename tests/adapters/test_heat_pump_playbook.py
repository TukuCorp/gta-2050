"""The heat-pump-sizing playbook, run as a fixed chain on real TESPy over MCP (#9)."""

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from hub.loader import BUILT_IN, PLAYBOOKS
from hub.server import build_server
from scripts.record_playbook_run import chain_inputs
from tests.mcp_calls import call

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden" / "tespy"


def test_heat_pump_sizing_playbook_matches_golden_over_mcp(data_root: Path, tmp_path: Path) -> None:
    playbook = "heat-pump-sizing"
    inputs = chain_inputs(playbook, (PLAYBOOKS / f"{playbook}.md").read_text("utf-8"))
    golden = json.loads((GOLDEN / "heat_pump_design.result.json").read_text("utf-8"))

    async def body() -> None:
        async with Client(build_server(BUILT_IN, data_root, tmp_path)) as client:
            started = await call(client, "run_playbook", {"playbook": playbook, "inputs": inputs})
            chain: dict[str, Any] = {"status": "running"}
            deadline = time.monotonic() + 600
            while chain["status"] == "running" and time.monotonic() < deadline:
                await asyncio.sleep(0.5)
                status = await call(client, "get_run_status", {"run_id": started["run_id"]})
                chain = status["playbook"]
            assert chain["status"] == "succeeded", chain
            assert len(chain["run_ids"]) == 1
            rec = await call(client, "get_run_result", {"run_id": chain["run_ids"][0]})

            res = rec["entity"]["normalized_result"]
            assert rec["wasDerivedFrom"] == []
            assert rec["warnings"] == []
            for name, value in golden.items():
                if isinstance(value, str) or value is None:
                    assert res[name] == value, name
                else:
                    assert res[name] == pytest.approx(value, rel=1e-5, abs=1e-4), name  # pyright: ignore[reportUnknownMemberType]

    asyncio.run(body())
