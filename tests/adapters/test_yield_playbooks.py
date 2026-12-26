"""The two yield-to-PPA playbooks, run as chains on the real engines by an MCP client (#9)."""

import asyncio
import json
import shutil
import subprocess
import sys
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
GOLDEN = ROOT / "tests" / "golden"


@pytest.mark.parametrize(
    ("playbook", "adapter", "run_type"),
    [
        ("solar-yield-ppa", "pvlib", "pv_yield"),
        ("wind-yield-ppa", "windpowerlib", "wind_yield"),
    ],
)
def test_a_yield_playbook_prices_the_golden_year_over_mcp(
    data_root: Path, tmp_path: Path, playbook: str, adapter: str, run_type: str
) -> None:
    script = [sys.executable, str(ROOT / "scripts" / "synthetic_weather.py")]
    subprocess.run([*script, str(tmp_path / "weather.epw")], check=True)
    shutil.copy(GOLDEN / "windpowerlib" / "wind_8760.csv", tmp_path)
    inputs = chain_inputs(playbook, (PLAYBOOKS / f"{playbook}.md").read_text("utf-8"))
    golden = json.loads((GOLDEN / adapter / f"{run_type}.result.json").read_text("utf-8"))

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
            plant, price = [
                await call(client, "get_run_result", {"run_id": run_id})
                for run_id in chain["run_ids"]
            ]

            made, priced = (r["entity"]["normalized_result"] for r in (plant, price))
            for name, value in golden.items():
                assert made[name] == pytest.approx(value, rel=1e-6), name  # pyright: ignore[reportUnknownMemberType]
            assert price["wasDerivedFrom"] == [chain["run_ids"][0]]
            # PySAM priced the hours the yield run made, before its own yearly degradation.
            year = priced["annual_generation_kwh"]
            assert year == pytest.approx(made["annual_generation_kwh"], rel=1e-4)  # pyright: ignore[reportUnknownMemberType]

    asyncio.run(body())
