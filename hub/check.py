"""`gta check`: the conformance check a mod passes before the hub runs it (ADR 0017).

Only a person runs it, from the command line; no MCP tool can (T9, T10).
"""

import json
import shutil
import stat
import tempfile
from pathlib import Path
from typing import Any, cast

from hub import evidence
from hub.loader import Adapter, record_pass, unchanged
from hub.runner import RunError, Runner
from hub.runs import InputError

EXAMPLES = "examples"


class CheckError(Exception):
    """The adapter failed the check; the message names the run type and why."""


def check(adapter: Adapter, data_root: Path) -> Path:
    """Run each run type's example in a scratch data root, then record the pass in `data_root`
    and return where. Nothing is recorded unless every example succeeds."""
    scratch = Path(tempfile.mkdtemp(prefix="gta-check-"))
    try:
        runner = Runner(scratch, adapter.folder / EXAMPLES, checking=True)
        for spec in adapter.manifest["run_types"]:
            _run_example(runner, adapter, spec["name"])
    finally:
        for path in scratch.rglob("*"):  # staged inputs are read-only, which blocks deletion
            if path.is_file() and not path.is_symlink():
                path.chmod(stat.S_IREAD | stat.S_IWRITE)
        shutil.rmtree(scratch, ignore_errors=True)
    if not unchanged(adapter):
        raise CheckError("the folder changed during the check; run `gta check` again")
    manifest = adapter.manifest
    passed = {"name": manifest["name"], "version": manifest["version"], "passed": evidence.now()}
    try:
        return record_pass(adapter, data_root, passed)
    except OSError as exc:
        raise CheckError(
            f"every example passed, but the pass could not be recorded: {exc}"
        ) from exc


def _run_example(runner: Runner, adapter: Adapter, run_type: str) -> None:
    example = f"{EXAMPLES}/{run_type}.input.json"
    try:
        inputs = json.loads((adapter.folder / example).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CheckError(f"{run_type}: no example input at {example}") from exc
    except (OSError, ValueError) as exc:
        raise CheckError(f"{run_type}: cannot read {example}: {exc}") from exc
    if not isinstance(inputs, dict):
        raise CheckError(f"{run_type}: {example} must hold a JSON object")
    try:
        started = runner.start(adapter, run_type, cast(dict[str, Any], inputs))
        activity = runner.wait(started).evidence["activity"]
    except (OSError, ValueError, InputError, RunError) as exc:
        raise CheckError(f"{run_type}: {exc}") from exc
    if activity["status"] != "succeeded":
        raise CheckError(f"{run_type}: the example run failed: {activity.get('error')}")
