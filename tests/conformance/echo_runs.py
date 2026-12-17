"""Run the echo fixture adapter and read its Evidence."""

import base64
import urllib.parse
from pathlib import Path
from typing import Any

from hub.loader import Adapter
from hub.runner import Run, Runner

# Characters that URL- and base64-encoding both change, so each encoded form differs.
SECRET = "s3cr/t+key=&x"
# Every form the hub must remove: plain, URL- and base64-encoded.
ENCODED = [
    SECRET,
    urllib.parse.quote(SECRET, safe=""),
    urllib.parse.quote_plus(SECRET),
    base64.b64encode(SECRET.encode()).decode(),
]


def run_echo(
    echo: Adapter,
    data_root: Path,
    inputs_folder: Path,
    inputs: dict[str, Any],
    run_type: str = "echo",
    derived_from: tuple[str, ...] = (),
) -> Run:
    """Through `Runner.start`, the path an agent's `start_run` takes, then wait for it."""
    runner = Runner(data_root, inputs_folder)
    return runner.wait(runner.start(echo, run_type, inputs, derived_from))


def status(run: Run) -> str:
    return run.evidence["activity"]["status"]


def error(run: Run) -> str:
    return run.evidence["activity"].get("error", "")


def result(run: Run) -> dict[str, Any]:
    assert status(run) == "succeeded", error(run)
    return run.evidence["entity"]["normalized_result"]
