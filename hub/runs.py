"""The run store: the one module that knows how runs are laid out under the data root.

A run lives in `runs/<run id>/`: the hub's `input.json`, the adapter's files, and the Evidence
record `evidence.json`, written last (spec/README.md, ADR 0012, ADR 0013).
"""

import hashlib
import json
import re
import secrets
from pathlib import Path
from typing import Any

from hub.loader import LoadError, is_link, read_regular, schema_error, spec_schema

RUN_ID = re.compile(r"run_[0-9a-f]{32}")
INPUT = "input.json"
RECORD = "evidence.json"
_HUB_FILES = {INPUT, RECORD}


class InputError(ValueError):
    """A tool's inputs are rejected; the message says why. No run folder or report is written."""


class RunError(Exception):
    """The adapter's environment or runtime is unusable."""


def new_run_id() -> str:
    """128 random bits, so another caller's run cannot be guessed (T3)."""
    return f"run_{secrets.token_hex(16)}"


def folder(run_id: str, data_root: Path) -> Path:
    return data_root / "runs" / run_id


def path(run_id: str, name: str) -> str:
    """A run file's path from the data root, as an Evidence record's `used` names it."""
    return f"runs/{run_id}/{name}"


def create(data_root: Path, inputs: dict[str, Any]) -> tuple[Path, dict[str, str]]:
    """A new run folder holding the staged inputs, and the `used` entry that records them."""
    run_id = new_run_id()
    run_folder = folder(run_id, data_root)
    run_folder.mkdir(parents=True)
    data = json.dumps(inputs).encode()
    (run_folder / INPUT).write_bytes(data)
    return run_folder, {
        "role": "inputs",
        "sha256": hashlib.sha256(data).hexdigest(),
        "media_type": "application/json",
        "path": path(run_id, INPUT),
    }


def read_file(field: str, file: Path) -> bytes:
    try:
        if is_link(file):
            raise InputError(f"{field}: {file.name} is a link, which is not allowed")
        return read_regular(file, file.name)
    except (OSError, LoadError) as exc:
        raise InputError(f"{field}: cannot read {file.name}: {exc}") from exc


def record(run_id: str, data_root: Path) -> dict[str, Any]:
    """A finished run's valid Evidence record; anything else is an InputError."""
    run_folder = folder(run_id, data_root)
    if not RUN_ID.fullmatch(run_id) or not run_folder.is_dir() or is_link(run_folder):
        raise InputError(f"there is no run {run_id}")
    try:
        evidence = json.loads(read_file(run_id, run_folder / RECORD))
    except ValueError as exc:  # InputError is a ValueError too: a run without its record
        raise InputError(f"run {run_id} has no valid Evidence record") from exc
    valid = not schema_error(spec_schema("evidence"), evidence)
    if not valid or evidence["evidence_id"] != run_id or evidence["activity"]["run_id"] != run_id:
        raise InputError(f"run {run_id} has no valid Evidence record")
    return evidence


def succeeded(run_id: str, data_root: Path) -> dict[str, Any]:
    """The Evidence record of an earlier run that succeeded; anything else is an InputError."""
    evidence = record(run_id, data_root)
    if evidence["activity"]["status"] != "succeeded":
        raise InputError(f"run {run_id} failed, so it has no result to build on")
    return evidence


def raw_file(field: str, run_folder: Path, raw: dict[str, str]) -> bytes:
    """A run's raw result, read and checked against the sha256 recorded for it."""
    shown = f"{run_folder.name}/{raw['path']}"
    if raw["path"].rstrip(".").lower() in _HUB_FILES:  # Windows drops trailing dots
        raise InputError(f"{field}: {shown} is one of the hub's own files, not a raw result")
    data = read_file(field, run_folder / raw["path"])
    if hashlib.sha256(data).hexdigest() != raw["sha256"]:
        raise InputError(f"{field}: {shown} does not match the sha256 its run recorded")
    return data


def raw_result(field: str, run_id: str, name: str, data_root: Path) -> bytes:
    """An earlier run's raw result, unchanged since its record named it."""
    recorded = succeeded(run_id, data_root)["entity"]["raw_result"]
    if name != recorded["path"]:
        raise InputError(f"{field}: only {run_id}/{recorded['path']} can be used")
    return raw_file(field, folder(run_id, data_root), recorded)


def write_record(run_folder: Path, evidence: dict[str, Any]) -> None:
    """Check the record, including what JSON Schema cannot compare, then write it last (T8)."""
    activity = evidence["activity"]
    problems = [schema_error(spec_schema("evidence"), evidence)]
    if evidence["evidence_id"] in evidence["wasDerivedFrom"]:
        problems.append("the run lists itself in its lineage")
    if activity["ended_at"] < activity["started_at"]:
        problems.append("the run ends before it starts")
    if any(problems):
        found = "; ".join(p for p in problems if p)
        raise ValueError(f"{activity['run_id']}: the hub built an invalid record: {found}")
    (run_folder / RECORD).write_text(json.dumps(evidence), encoding="utf-8")
