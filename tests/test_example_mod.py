"""The example mods in docs/examples/mods/ install, pass `gta check`, work through the MCP tools
and are named on the report's mod stamp (#87, #8, ADR 0009, ADR 0017, ADR 0031)."""

import asyncio
import json
import shutil
from pathlib import Path

from mcp import Client
from typer.testing import CliRunner

from hub.cli import app
from hub.loader import BUILT_IN, SPEC, load_adapter, load_view
from hub.server import build_server
from tests.hub.test_report import ANSWER, PYSAM, TITLE, example, seed
from tests.mcp_calls import call, finished

LCOE = SPEC.parent / "docs" / "examples" / "mods" / "lcoe"
CARDS = LCOE.with_name("result-cards")


def test_the_lcoe_mod_installs_checks_runs_and_is_stamped(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    installed = data_root / "mods" / "lcoe"
    shutil.copytree(LCOE, installed, ignore=shutil.ignore_patterns("__pycache__"))
    check = ["check", str(installed), "--data-root", str(data_root)]

    result = CliRunner().invoke(app, check)

    assert result.exit_code == 0, result.output
    example = json.loads((LCOE / "examples" / "lcoe.input.json").read_text(encoding="utf-8"))
    digest = load_adapter(installed).content_hash
    inputs_folder = tmp_path / "my-inputs"
    inputs_folder.mkdir()

    async def body(client: Client) -> None:
        parts = (await call(client, "list_parts", {}))["parts"]
        lcoe = next(p for p in parts if p["name"] == "lcoe")
        assert (lcoe["origin"], lcoe["status"]) == ("mod", "wrapped")
        start = {"adapter": "lcoe", "run_type": "lcoe", "inputs": example}
        run_id = (await call(client, "start_run", start))["run_id"]
        assert (await finished(client, run_id))["status"] == "succeeded"
        record = await call(client, "get_run_result", {"run_id": run_id})
        # The closed-form annuity, independent of the mod's year-by-year sum.
        rate, years = example["discount_rate"], example["life_years"]
        annuity = (1 - (1 + rate) ** -years) / rate
        cost = example["capital_cost"] + example["annual_operating_cost"] * annuity
        expected = cost / (example["annual_energy_kwh"] * annuity)
        lcoe_per_kwh = record["entity"]["normalized_result"]["lcoe_per_kwh"]
        assert abs(lcoe_per_kwh - expected) < 1e-9
        report = {"run_ids": [run_id], "title": "LCOE", "answer": "About 6.7 cents per kWh."}
        page = Path((await call(client, "render_report", report))["path"])
        html = page.read_text(encoding="utf-8")
        assert "Mods produced some of these numbers" in html
        assert digest in html

    async def main() -> None:
        async with Client(build_server(BUILT_IN, data_root, inputs_folder)) as client:
            await body(client)

    asyncio.run(main())


def test_the_result_cards_view_installs_checks_and_draws_a_report(tmp_path: Path) -> None:
    installed = tmp_path / "mods" / "result-cards"
    shutil.copytree(CARDS, installed, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("reopt-api", "pysam"):
        seed(tmp_path, example(name))

    result = CliRunner().invoke(app, ["check", str(installed), "--data-root", str(tmp_path)])

    assert result.exit_code == 0, result.output

    async def main() -> None:
        async with Client(build_server(BUILT_IN, tmp_path, tmp_path / "in")) as client:
            report = {"run_ids": [PYSAM], "title": TITLE, "answer": ANSWER, "view": "result-cards"}
            page = Path((await call(client, "render_report", report))["path"])
            html = page.read_text(encoding="utf-8")
            assert "&lt;article&gt;" in html and "<article>" not in html
            assert load_view(installed).content_hash in html

    asyncio.run(main())
