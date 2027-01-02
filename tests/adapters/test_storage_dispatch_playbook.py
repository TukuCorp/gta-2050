"""The solar-storage-dispatch playbook, run as a fixed chain on real engines over MCP (#9)."""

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


def test_solar_storage_dispatch_playbook_matches_golden_over_mcp(
    data_root: Path, tmp_path: Path
) -> None:
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "synthetic_weather.py"),
            str(tmp_path / "weather.epw"),
        ],
        check=True,
    )
    shutil.copy(GOLDEN / "reopt-api" / "load_8760_kw.csv", tmp_path)
    shutil.copy(GOLDEN / "reopt-api" / "tou_rates_8760.csv", tmp_path)
    playbook = "solar-storage-dispatch"
    inputs = chain_inputs(playbook, (PLAYBOOKS / f"{playbook}.md").read_text("utf-8"))
    golden = json.loads(
        (GOLDEN / "oemof-solph" / "storage_dispatch.result.json").read_text("utf-8")
    )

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
            yield_rec, dispatch_rec = [
                await call(client, "get_run_result", {"run_id": run_id})
                for run_id in chain["run_ids"]
            ]

            yield_res = yield_rec["entity"]["normalized_result"]
            dispatch_res = dispatch_rec["entity"]["normalized_result"]
            assert dispatch_rec["wasDerivedFrom"] == [chain["run_ids"][0]]
            assert dispatch_res["annual_generation_kwh"] == pytest.approx(  # pyright: ignore[reportUnknownMemberType]
                yield_res["annual_generation_kwh"], rel=1e-4
            )
            for name, value in golden.items():
                if isinstance(value, str) or value is None:
                    assert dispatch_res[name] == value, name
                elif name == "self_consumption_ratio":
                    assert dispatch_res[name] == pytest.approx(value, abs=1e-4), name  # pyright: ignore[reportUnknownMemberType]
                else:
                    assert dispatch_res[name] == pytest.approx(value, rel=1e-5, abs=1e-2), name  # pyright: ignore[reportUnknownMemberType]

    asyncio.run(body())
