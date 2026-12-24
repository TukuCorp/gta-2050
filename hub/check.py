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
from hub.loader import SPEC, Adapter, View, record_pass, unchanged
from hub.report import draw
from hub.runner import Runner
from hub.runs import RECORD, InputError, RunError

EXAMPLES = "examples"


class CheckError(Exception):
    """The part failed the check; the message says where and why."""


def check(part: Adapter | View, data_root: Path) -> Path:
    """Run the part's examples, then record the pass in `data_root` and return where. Nothing is
    recorded unless every example succeeds."""
    if isinstance(part, View):
        _draw_examples(part)
    else:
        _run_examples(part)
    if not unchanged(part):
        raise CheckError("the folder changed during the check; run `gta check` again")
    manifest = part.manifest
    passed = {"name": manifest["name"], "version": manifest["version"], "passed": evidence.now()}
    try:
        return record_pass(part, data_root, passed)
    except OSError as exc:
        raise CheckError(
            f"every example passed, but the pass could not be recorded: {exc}"
        ) from exc


def _draw_examples(view: View) -> None:
    """A view gets the spec's example Evidence, one record of each flagship engine and a mod."""
    paths = sorted((SPEC / EXAMPLES).glob(f"*.{RECORD}"))
    try:
        draw(view.folder / "view.py", [json.loads(p.read_text(encoding="utf-8")) for p in paths])
    except RunError as exc:
        raise CheckError(str(exc)) from exc


def _run_examples(adapter: Adapter) -> None:
    """Each run type's example, in a scratch data root."""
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
