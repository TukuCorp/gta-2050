"""Record a scripted run of one playbook over `gta serve`, for docs/examples/.

Usage: python -X utf8 scripts/record_playbook_run.py PLAYBOOK --inputs FOLDER --out FOLDER
A real MCP client starts the server over stdio, reads the playbook's prompt, runs its example
inputs as one fixed chain (ADR 0035) and renders one report. No AI agent takes part, so the
transcript shows that the playbook's inputs and chain work, not how an agent reads it.
"""

import argparse
import asyncio
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, cast

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = re.compile(r"```json (\S+) (\S+)\n(.*?)```", re.S)
SHOWN = 2000  # characters of a result the transcript keeps
POLL_SECONDS = 2


class Recorder:
    def __init__(self, client: Client, data_root: Path) -> None:
        self.client, self.data_root = client, data_root
        self.transcript: list[str] = []

    def _shown(self, value: Any, indent: int | None = None) -> str:
        text = json.dumps(value, indent=indent, ensure_ascii=False)
        root = json.dumps(str(self.data_root), ensure_ascii=False)[1:-1]
        return text.replace(root, "<data root>")

    async def ask(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = await self.client.call_tool(tool, arguments)
        if result.is_error or result.structured_content is None:
            raise RuntimeError(f"{tool}: {result.content}")
        return result.structured_content

    async def call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Ask, and keep the call and its result in the transcript."""
        body = await self.ask(tool, arguments)
        shown = self._shown(body)
        if len(shown) > SHOWN:
            shown = f"{shown[:SHOWN]}\n… ({len(shown) - SHOWN} more characters cut)"
        sent = self._shown(arguments, indent=1)
        self.transcript.append(
            f"### Call `{tool}`\n\n```\n{sent}\n```\n\n### Result\n\n```\n{shown}\n```\n"
        )
        return body

    async def run(self, playbook: str, inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Run the playbook's chain, wait for it and return each run's Evidence record."""
        started = await self.call("run_playbook", {"playbook": playbook, "inputs": inputs})
        run_id = {"run_id": started["run_id"]}
        while (await self.ask("get_run_status", run_id))["playbook"]["status"] == "running":
            await asyncio.sleep(POLL_SECONDS)
        chain = (await self.call("get_run_status", run_id))["playbook"]
        if chain["status"] != "succeeded":
            raise RuntimeError(f"{playbook} stopped: {chain['error']}")
        return [await self.call("get_run_result", {"run_id": r}) for r in chain["run_ids"]]


def answer(playbook: str, records: list[dict[str, Any]]) -> str:
    """The runs' single-value results. A script cannot draw the playbook's conclusion."""
    lines = [f"A script, not an AI agent, ran the {playbook} playbook on its example inputs."]
    for record in records:
        activity, result = record["activity"], dict(record["entity"]["normalized_result"])
        for name, group in list(result.items()):
            if isinstance(group, dict):
                nested = cast(dict[str, Any], group)
                result |= {f"{name}.{key}": value for key, value in nested.items()}
        values = [f"{k} = {v}" for k, v in result.items() if isinstance(v, (str, int, float))]
        lines.append(f"{activity['adapter']['name']} {activity['run_type']}: {', '.join(values)}")
    return "\n".join(lines)


def chain_inputs(playbook: str, text: str) -> list[dict[str, Any]]:
    """The example inputs in the playbook's text, without the fields its chain sets."""
    steps = json.loads((ROOT / "playbooks" / f"{playbook}.chain.json").read_text(encoding="utf-8"))
    inputs: list[dict[str, Any]] = []
    for step, (_, _, example) in zip(steps, EXAMPLE.findall(text), strict=True):
        own = step.get("fixed", {}) | step.get("from_previous", {})
        inputs.append({k: v for k, v in json.loads(example).items() if k not in own})
    return inputs


async def record(playbook: str, inputs: Path, data_root: Path) -> str:
    """Run the playbook in `data_root` and return the transcript."""
    serve = ["-X", "utf8", "-c", "from hub.cli import app; app()", "serve"]
    options = ["--data-root", str(data_root), "--inputs", str(inputs)]
    server = StdioServerParameters(command=sys.executable, args=serve + options, cwd=ROOT)
    async with Client(server) as client:
        recorder = Recorder(client, data_root)
        prompt = await client.get_prompt(playbook)
        text = "".join(getattr(message.content, "text", "") for message in prompt.messages)
        records = await recorder.run(playbook, chain_inputs(playbook, text))
        report = {
            "run_ids": [r["evidence_id"] for r in records],
            "title": text.splitlines()[0].removeprefix("# "),
            "answer": answer(playbook, records),
        }
        await recorder.call("render_report", report)
    head = f"# Transcript: a scripted run of the {playbook} playbook over `gta serve`\n\n"
    return head + "\n".join(recorder.transcript)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("playbook")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        data_root = Path(scratch).resolve()
        transcript = asyncio.run(record(args.playbook, args.inputs.resolve(), data_root))
        shutil.rmtree(args.out / "data", ignore_errors=True)  # an earlier recording
        # Raw results and staged inputs stay out: their hashes are in the Evidence.
        for path in data_root.glob("runs/*/evidence.json"):
            kept = args.out / "data" / path.relative_to(data_root)
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, kept)
        shutil.copytree(data_root / "reports", args.out / "data" / "reports")
    (args.out / "transcript.md").write_text(transcript, encoding="utf-8", newline="\n")
    print(f"recorded in {args.out}")


if __name__ == "__main__":
    main()
